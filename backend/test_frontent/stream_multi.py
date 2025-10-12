import cv2
import torch
import numpy as np
from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import eventlet
import time

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins="*")

MODEL_PATH = 'models/acc_detect4.pth'
FRAME_RATE_FOR_MODEL = 8
CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 20

ALL_STREAMS = [
    {"id": "cam1", "url": "https://strmr5.sha.maryland.gov/rtplive/a30072ac00a600250064d336c4235c0a/chunklist_w852268422.m3u8"},
    {"id": "cam2", "url": "https://strmr5.sha.maryland.gov/rtplive/f50078f800a600250064d336c4235c0a/chunklist_w1106858568.m3u8"},
    {"id": "cam3", "url": "https://strmr5.sha.maryland.gov/rtplive/0e016c1f00a400250064d336c4235c0a/chunklist_w1998042221.m3u8"},
    {"id": "cam4", "url": "https://strmr5.sha.maryland.gov/rtplive/6f01dd5800f700d700437a45351f0214/chunklist_w1697084866.m3u8"},
    {"id": "cam5", "url": "https://strmr3.sha.maryland.gov/rtplive/31017318000800e50063d336c4235c0a/chunklist_w1242585179.m3u8"},
    {"id": "cam6", "url": "https://strmr3.sha.maryland.gov/rtplive/c000e031002400b90055fa36c4235c0a/chunklist_w78076361.m3u8"}
]

latest_predictions = {stream['id']: "Initializing..." for stream in ALL_STREAMS}
client_pages = {}

import torch.nn as nn
from torchvision.models import resnet50
import torchvision.transforms as transforms
from PIL import Image

def define_model(num_classes=2):
    # defines the model architecture
    model = resnet50(weights=None)
    num_ftrs = model.fc.in_features
    model.fc = nn.Linear(num_ftrs, num_classes)
    return model

preprocess = transforms.Compose([
    transforms.Resize((180, 180)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
])
class_names = ['Accident', 'No Accident']
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = define_model(num_classes=len(class_names))
model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
model.to(device)
model.eval()

def prediction_worker(camera_id, video_path):
    """Continuously processes a video stream and updates its prediction data."""
    print(f"[INFO] Starting prediction worker for {camera_id}")
    cap = cv2.VideoCapture(video_path)
    consecutive_accident_frames = 0
    alert_sent = False
    last_accident_time = 0
    last_processed_time = time.time()
    frame_interval = 1 / FRAME_RATE_FOR_MODEL

    while True:
        ret, frame = cap.read()
        if not ret:
            print(f"[WARNING] Could not read frame for {camera_id}. Reconnecting...")
            cap.release()
            socketio.sleep(5)
            cap = cv2.VideoCapture(video_path)
            continue

        current_time = time.time()
        if (current_time - last_processed_time) > frame_interval:
            last_processed_time = current_time
            try:
                image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                input_tensor = preprocess(image).unsqueeze(0).to(device)
                with torch.no_grad():
                    output = model(input_tensor)
                
                probabilities = torch.nn.functional.softmax(output[0], dim=0)
                prediction_index = torch.argmax(probabilities).item()
                confidence = probabilities[prediction_index].item() * 100
                prediction_label = class_names[prediction_index]

                latest_predictions[camera_id] = f"{prediction_label} ({confidence:.2f}%)"

                # Emit real-time prediction to camera room
                socketio.emit('prediction', {
                    'camera_id': camera_id,
                    'label': prediction_label,
                    'confidence': round(confidence, 2),
                    'prediction_text': f"{prediction_label} ({confidence:.2f}%)"
                }, room=camera_id)

                is_high_confidence_accident = (prediction_label == 'Accident' and confidence > CONFIDENCE_THRESHOLD)
                if is_high_confidence_accident:
                    consecutive_accident_frames += 1
                else:
                    if alert_sent and (time.time() - last_accident_time) > 3.0:
                        socketio.emit('alert_status', {'camera_id': camera_id, 'status': 'clear'})
                        alert_sent = False
                    consecutive_accident_frames = 0

                if consecutive_accident_frames >= FRAME_THRESHOLD and not alert_sent:
                    socketio.emit('alert_status', {'camera_id': camera_id, 'status': 'accident_detected', 'confidence': f"{confidence:.2f}%"})
                    alert_sent = True
            except Exception as e:
                print(f"[ERROR] Error in prediction worker for {camera_id}: {e}")
                latest_predictions[camera_id] = "Error"
        socketio.sleep(0.01)

def live_prediction_emitter():
    """Periodically sends live prediction data to clients for their visible cameras."""
    print("[INFO] Starting live prediction emitter.")
    while True:
        active_clients = dict(client_pages)
        for sid, page_index in active_clients.items():
            streams_on_page = get_paged_streams(page_index)
            if not streams_on_page: continue

            predictions_to_send = {stream['id']: latest_predictions.get(stream['id'], "N/A") for stream in streams_on_page}
            
            socketio.emit('live_predictions', predictions_to_send, room=sid)
        socketio.sleep(1)

def get_paged_streams(page_index):
    # gets the streams for a specific page
    start_index = page_index * 2
    return ALL_STREAMS[start_index : start_index + 2]

def emit_page_data_for_client(sid):
    """Emits the full page structure and data to a specific client."""
    page_index = client_pages.get(sid, 0)
    num_pages = (len(ALL_STREAMS) + 1) // 2
    page_index = page_index % num_pages
    client_pages[sid] = page_index

    streams_to_display = get_paged_streams(page_index)
    predictions_to_send = {stream['id']: latest_predictions.get(stream['id'], "N/A") for stream in streams_to_display}

    socketio.emit('update_data', {
        'streams': streams_to_display,
        'predictions': predictions_to_send
    }, room=sid)

background_workers_started = False
def start_background_workers():
    # starts the background workers for video processing
    global background_workers_started
    if background_workers_started: return
    background_workers_started = True

    print("[INFO] Starting background prediction workers for all live cameras.")
    for stream in ALL_STREAMS:
        socketio.start_background_task(prediction_worker, stream['id'], stream['url'])
    socketio.start_background_task(live_prediction_emitter)

@app.route('/')
def index():
    # renders the main page
    start_background_workers()
    return render_template('stream_multi_index.html')

@socketio.on('connect')
def handle_connect():
    # handles new client connections
    from flask import request
    sid = request.sid
    client_pages[sid] = 0
    print(f"[INFO] Client connected: {sid}. Set to page 0.")
    emit('connection_response', {'status': 'connected', 'message': 'Successfully connected to server'})
    emit_page_data_for_client(sid)

@socketio.on('join_camera')
def handle_join_camera(data):
    """
    Client requests to join a specific camera and start receiving its updates
    Expected data: {'camera_id': 'cam1'}
    """
    try:
        camera_id = data.get('camera_id')

        if not camera_id:
            emit('error', {'message': 'Missing camera_id'})
            return

        # Find the camera in ALL_STREAMS
        camera = next((s for s in ALL_STREAMS if s['id'] == camera_id), None)

        if not camera:
            emit('error', {'message': f'Camera {camera_id} not found'})
            return

        print(f'[WEBSOCKET] Client {request.sid} joining camera {camera_id}')

        # Join the room for this camera
        join_room(camera_id)

        # Send video URL to client (the HLS stream URL)
        emit('video_url', {
            'camera_id': camera_id,
            'url': camera['url'],
            'type': 'hls'
        })

        # Send current prediction immediately
        current_prediction = latest_predictions.get(camera_id, 'Initializing...')
        emit('prediction', {
            'camera_id': camera_id,
            'prediction_text': current_prediction
        })

        emit('join_success', {
            'camera_id': camera_id,
            'message': f'Successfully joined camera {camera_id}'
        })

    except Exception as e:
        print(f'[ERROR] Error in join_camera: {e}')
        emit('error', {'message': str(e)})

@socketio.on('leave_camera')
def handle_leave_camera(data):
    """
    Client leaves a camera room
    Expected data: {'camera_id': 'cam1'}
    """
    try:
        camera_id = data.get('camera_id')

        if not camera_id:
            emit('error', {'message': 'Missing camera_id'})
            return

        print(f'[WEBSOCKET] Client {request.sid} leaving camera {camera_id}')
        leave_room(camera_id)

        emit('leave_success', {
            'camera_id': camera_id,
            'message': f'Successfully left camera {camera_id}'
        })

    except Exception as e:
        print(f'[ERROR] Error in leave_camera: {e}')
        emit('error', {'message': str(e)})

@socketio.on('get_next_page')
def handle_next_page():
    # handles request for the next page of streams
    from flask import request
    sid = request.sid
    if sid in client_pages:
        client_pages[sid] += 1
        print(f"[INFO] Client {sid} requested next page. New index: {client_pages[sid]}")
        emit_page_data_for_client(sid)

@socketio.on('get_previous_page')
def handle_previous_page():
    # handles request for the previous page of streams
    from flask import request
    sid = request.sid
    if sid in client_pages:
        client_pages[sid] -= 1
        if client_pages[sid] < 0:
            num_pages = (len(ALL_STREAMS) + 1) // 2
            client_pages[sid] = num_pages - 1
        print(f"[INFO] Client {sid} requested previous page. New index: {client_pages[sid]}")
        emit_page_data_for_client(sid)

@socketio.on('disconnect')
def handle_disconnect():
    # handles client disconnections
    from flask import request
    sid = request.sid
    if sid in client_pages:
        del client_pages[sid]
    print(f"[INFO] Client disconnected: {sid}")

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5004, debug=True)
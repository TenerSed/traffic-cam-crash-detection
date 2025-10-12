import cv2
import torch
from flask import Flask, render_template
from flask_socketio import SocketIO
import time

app = Flask(__name__)
socketio = SocketIO(app, async_mode='eventlet')

MODEL_PATH = 'models/acc_detect4.pth'
FRAME_RATE_FOR_MODEL = 4

CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 12

ALL_STREAMS = [
    {"id": "cam1", "url": "https://strmr5.sha.maryland.gov/rtplive/a30072ac00a600250064d336c4235c0a/chunklist_w852268422.m3u8"},
    {"id": "cam2", "url": "https://strmr5.sha.maryland.gov/rtplive/f50078f800a600250064d336c4235c0a/chunklist_w1106858568.m3u8"},
    {"id": "cam3", "url": "https://strmr5.sha.maryland.gov/rtplive/0e016c1f00a400250064d336c4235c0a/chunklist_w1998042221.m3u8"},
    {"id": "cam4", "url": "https://strmr5.sha.maryland.gov/rtplive/6f01dd5800f700d700437a45351f0214/chunklist_w1697084866.m3u8"},
    {"id": "cam5", "url": "https://strmr3.sha.maryland.gov/rtplive/31017318000800e50063d336c4235c0a/chunklist_w1242585179.m3u8"},
    {"id": "cam6", "url": "https://strmr3.sha.maryland.gov/rtplive/c000e031002400b90055fa36c4235c0a/chunklist_w78076361.m3u8"}
]

current_page_index = 0
latest_predictions = {stream['id']: "Initializing..." for stream in ALL_STREAMS}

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
    # continuously processes a video stream and updates its prediction data
    """Continuously processes a video stream and updates its prediction data."""
    print(f"[INFO] Starting prediction worker for {camera_id}")
    cap = cv2.VideoCapture(video_path)

    consecutive_accident_frames = 0
    alert_sent = False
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
                input_tensor = preprocess(image)
                input_batch = input_tensor.unsqueeze(0).to(device)
                
                with torch.no_grad():
                    output = model(input_batch)
                
                probabilities = torch.nn.functional.softmax(output[0], dim=0)
                prediction_index = torch.argmax(probabilities).item()
                confidence = probabilities[prediction_index].item() * 100
                prediction_label = class_names[prediction_index]

                latest_predictions[camera_id] = f"{prediction_label} ({confidence:.2f}%)"

                is_high_confidence_accident = (prediction_label == 'Accident' and confidence > CONFIDENCE_THRESHOLD)

                if is_high_confidence_accident:
                    consecutive_accident_frames += 1
                else:
                    if alert_sent:
                        socketio.emit('alert_status', {'camera_id': camera_id, 'status': 'clear'})
                        alert_sent = False
                    consecutive_accident_frames = 0

                if consecutive_accident_frames >= FRAME_THRESHOLD and not alert_sent:
                    socketio.emit('alert_status', {
                        'camera_id': camera_id, 
                        'status': 'accident_detected',
                        'confidence': f"{confidence:.2f}%"
                    })
                    alert_sent = True

            except Exception as e:
                print(f"[ERROR] Error in prediction worker for {camera_id}: {e}")
                latest_predictions[camera_id] = "Error"

        socketio.sleep(0.01)

def get_paged_streams(page_index):
    # returns the two streams for the current page
    """Returns the two streams for the current page."""
    start_index = page_index * 2
    if start_index >= len(ALL_STREAMS):
        return []
    return ALL_STREAMS[start_index : start_index + 2]

def emit_current_page_data():
    # emits the data for the currently visible page of cameras
    """Emits the data for the currently visible page of cameras."""
    global current_page_index
    
    num_pages = (len(ALL_STREAMS) + 1) // 2
    current_page_index = current_page_index % num_pages

    streams_to_display = get_paged_streams(current_page_index)
    
    # which predictions to send
    predictions_to_send = {
        stream['id']: latest_predictions.get(stream['id'], "N/A")
        for stream in streams_to_display
    }

    socketio.emit('update_data', {
        'streams': streams_to_display,
        'predictions': predictions_to_send
    })

@app.before_first_request
def start_background_workers():
    # starts the background workers for video processing
    print("[INFO] Starting background prediction workers for all cameras.")
    for stream in ALL_STREAMS:
        socketio.start_background_task(
            prediction_worker, 
            stream['id'], 
            stream['url']
        )

@app.route('/paged')
def paged_index():
    # renders the main page for the paged stream view
    """Renders the main page for the paged stream view."""
    return render_template('stream_paged_index.html')

@socketio.on('connect')
def handle_connect():
    # when a client connects, send them the first page of data
    """When a client connects, send them the first page of data."""
    print("[INFO] Client connected. Sending initial page data.")
    emit_current_page_data()

@socketio.on('get_next_page')
def handle_next_page():
    # cycles to the next page of cameras
    """Cycles to the next page of cameras."""
    global current_page_index
    current_page_index += 1
    print(f"[INFO] Client requested next page. New index: {current_page_index}")
    emit_current_page_data()

@socketio.on('get_previous_page')
def handle_previous_page():
    # cycles to the previous page of cameras
    """Cycles to the previous page of cameras."""
    global current_page_index
    current_page_index -= 1
    if current_page_index < 0:
        num_pages = (len(ALL_STREAMS) + 1) // 2
        current_page_index = num_pages - 1
    print(f"[INFO] Client requested previous page. New index: {current_page_index}")
    emit_current_page_data()

@socketio.on('disconnect')
def handle_disconnect():
    # handles client disconnections
    print("[INFO] Client disconnected.")


if __name__ == '__main__':
    print("Starting Flask-SocketIO server on port 5005.")
    socketio.run(app, host='0.0.0.0', port=5005, debug=True)

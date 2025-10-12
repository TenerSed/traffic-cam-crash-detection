import os
import cv2
import torch
import numpy as np
from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import threading
import eventlet
import time

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins="*")

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
MODEL_PATH = 'models/acc_detect4.pth'
FRAME_RATE_FOR_MODEL = 24

CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 12

# Store active camera sessions
# {camera_id: {'video_path': path, 'thread': thread, 'alert_sent': bool, 'consecutive_frames': int, 'stop': bool}}
camera_sessions = {}
camera_sessions_lock = threading.Lock()

import torch.nn as nn
from torchvision.models import resnet50
import torchvision.transforms as transforms
from PIL import Image

def define_model(num_classes=2):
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

def process_video_for_camera(camera_id, video_path):
    """
    Processes a video for a specific camera ID with stateful alerting and continuous prediction.
    Emits events to the camera's room.
    """
    print(f"[INFO] Starting processing for camera {camera_id}: {video_path}")
    cap = cv2.VideoCapture(video_path)

    with camera_sessions_lock:
        if camera_id not in camera_sessions:
            return
        camera_sessions[camera_id]['consecutive_frames'] = 0
        camera_sessions[camera_id]['alert_sent'] = False

    original_fps = cap.get(cv2.CAP_PROP_FPS)
    if original_fps > 0 and FRAME_RATE_FOR_MODEL > 0:
        frame_skip = int(original_fps / FRAME_RATE_FOR_MODEL)
    else:
        frame_skip = 1
    if frame_skip == 0:
        frame_skip = 1

    frame_count = 0
    while cap.isOpened():
        # Check if we should stop processing
        with camera_sessions_lock:
            if camera_id not in camera_sessions or camera_sessions[camera_id].get('stop', False):
                print(f"[INFO] Stopping processing for camera {camera_id}")
                break

        ret, frame = cap.read()
        if not ret:
            print(f"[INFO] End of video for camera {camera_id}")
            break

        if frame_count % frame_skip == 0:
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

                # Emit continuous prediction to the camera's room
                socketio.emit('prediction', {
                    'camera_id': camera_id,
                    'label': prediction_label,
                    'confidence': round(confidence, 2),
                    'prediction_text': f"{prediction_label} ({confidence:.2f}%)"
                }, room=camera_id)

                # Stateful alerting logic
                with camera_sessions_lock:
                    if camera_id not in camera_sessions:
                        break

                    session = camera_sessions[camera_id]
                    consecutive_accident_frames = session['consecutive_frames']
                    alert_sent = session['alert_sent']

                    is_high_confidence_accident = (
                        prediction_label == 'Accident' and
                        confidence > CONFIDENCE_THRESHOLD
                    )

                    if is_high_confidence_accident:
                        consecutive_accident_frames += 1
                    else:
                        if alert_sent:
                            socketio.emit('alert', {
                                'camera_id': camera_id,
                                'status': 'clear',
                                'alert': False
                            }, room=camera_id)
                            session['alert_sent'] = False
                        consecutive_accident_frames = 0

                    if consecutive_accident_frames >= FRAME_THRESHOLD and not alert_sent:
                        socketio.emit('alert', {
                            'camera_id': camera_id,
                            'status': 'accident_detected',
                            'alert': True,
                            'confidence': round(confidence, 2),
                            'message': f"ACCIDENT DETECTED with {confidence:.2f}% confidence"
                        }, room=camera_id)
                        session['alert_sent'] = True

                    session['consecutive_frames'] = consecutive_accident_frames

            except Exception as e:
                print(f"[ERROR] Error processing frame for camera {camera_id}: {e}")

        frame_count += 1
        socketio.sleep(0)

    cap.release()

    # Clear alert if one was sent
    with camera_sessions_lock:
        if camera_id in camera_sessions and camera_sessions[camera_id]['alert_sent']:
            socketio.emit('alert', {
                'camera_id': camera_id,
                'status': 'clear',
                'alert': False
            }, room=camera_id)

    print(f"[INFO] Finished processing camera {camera_id}")


# WebSocket Event Handlers

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print(f'[WEBSOCKET] Client connected123: {request.sid}')
    emit('connection_response', {'status': 'connected', 'message': 'Successfully connected to server'})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print(f'[WEBSOCKET] Client disconnected: {request.sid}')


@socketio.on('join_camera')
def handle_join_camera(data):
    """
    Client requests to join a camera room and start receiving updates
    Expected data: {'camera_id': 'camera_1', 'video_source': 'path/to/video.mp4' or 'rtsp://...'}
    """
    try:
        camera_id = data.get('camera_id')
        video_source = data.get('video_source')

        if not camera_id or not video_source:
            emit('error', {'message': 'Missing camera_id or video_source'})
            return

        print(f'[WEBSOCKET] Client {request.sid} joining camera {camera_id}')

        # Join the room for this camera
        join_room(camera_id)

        # Construct video feed URL
        video_url = f"http://{request.host}/api/video_feed/{camera_id}"

        # Send video URL to client
        emit('video_url', {
            'camera_id': camera_id,
            'url': video_url,
            'source': video_source
        })

        # Check if camera session already exists
        with camera_sessions_lock:
            if camera_id not in camera_sessions:
                # Create new session
                camera_sessions[camera_id] = {
                    'video_path': video_source,
                    'thread': None,
                    'alert_sent': False,
                    'consecutive_frames': 0,
                    'stop': False
                }

                # Start processing in background
                thread = socketio.start_background_task(process_video_for_camera, camera_id, video_source)
                camera_sessions[camera_id]['thread'] = thread

                print(f'[INFO] Started new session for camera {camera_id}')
            else:
                print(f'[INFO] Camera {camera_id} session already exists')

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
    Expected data: {'camera_id': 'camera_1'}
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


@socketio.on('stop_camera')
def handle_stop_camera(data):
    """
    Stop processing for a specific camera
    Expected data: {'camera_id': 'camera_1'}
    """
    try:
        camera_id = data.get('camera_id')

        if not camera_id:
            emit('error', {'message': 'Missing camera_id'})
            return

        with camera_sessions_lock:
            if camera_id in camera_sessions:
                camera_sessions[camera_id]['stop'] = True
                del camera_sessions[camera_id]
                print(f'[INFO] Stopped camera {camera_id}')
                emit('stop_success', {
                    'camera_id': camera_id,
                    'message': f'Successfully stopped camera {camera_id}'
                })
            else:
                emit('error', {'message': f'Camera {camera_id} not found'})

    except Exception as e:
        print(f'[ERROR] Error in stop_camera: {e}')
        emit('error', {'message': str(e)})


# REST API Endpoints

@app.route('/api/cameras', methods=['GET'])
def get_active_cameras():
    """Get list of active camera sessions"""
    with camera_sessions_lock:
        cameras = list(camera_sessions.keys())
    return jsonify({'cameras': cameras, 'count': len(cameras)})


@app.route('/api/upload', methods=['POST'])
def upload_video():
    """
    Handle video file uploads
    Returns: {'camera_id': 'generated_id', 'video_path': 'path/to/file'}
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400

    # Generate camera ID from filename
    camera_id = os.path.splitext(file.filename)[0]

    # Save file
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    relative_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    absolute_path = os.path.abspath(relative_path)
    file.save(absolute_path)

    return jsonify({
        'camera_id': camera_id,
        'video_path': absolute_path,
        'message': 'File uploaded successfully. Use join_camera WebSocket event to start processing.'
    })


@app.route('/api/video_feed/<camera_id>')
def video_feed(camera_id):
    """
    Video streaming endpoint for a specific camera
    """
    with camera_sessions_lock:
        if camera_id not in camera_sessions:
            return jsonify({'error': 'Camera not found'}), 404
        video_path = camera_sessions[camera_id]['video_path']

    def generate_frames():
        cap = cv2.VideoCapture(video_path)
        while cap.isOpened():
            with camera_sessions_lock:
                if camera_id not in camera_sessions or camera_sessions[camera_id].get('stop', False):
                    break

            ret, frame = cap.read()
            if not ret:
                break

            (flag, encodedImage) = cv2.imencode(".jpg", frame)
            if not flag:
                continue

            yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' +
                  bytearray(encodedImage) + b'\r\n')
            socketio.sleep(0)
        cap.release()

    from flask import Response
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'model_loaded': model is not None,
        'device': str(device),
        'active_cameras': len(camera_sessions)
    })


if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    print(f"[INFO] Server starting on http://0.0.0.0:5001")
    print(f"[INFO] Device: {device}")
    print(f"[INFO] Model: {MODEL_PATH}")
    socketio.run(app, host='0.0.0.0', port=5001, debug=True)

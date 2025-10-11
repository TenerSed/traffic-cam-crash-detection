import os
import cv2
import torch
import numpy as np
from flask import Flask, render_template, Response, request, redirect, url_for
from flask_socketio import SocketIO, emit
import threading
import eventlet
import time

app = Flask(__name__)
socketio = SocketIO(app, async_mode='eventlet')

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
MODEL_PATH = 'models/acc_detect3.pth'
FRAME_RATE_FOR_MODEL = 24

CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 12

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

def process_video(video_path):
    """Processes an uploaded video with stateful alerting and continuous prediction."""
    print(f"[INFO] Starting stateful processing for: {video_path}")
    cap = cv2.VideoCapture(video_path)

    consecutive_accident_frames = 0
    alert_sent = False

    original_fps = cap.get(cv2.CAP_PROP_FPS)
    if original_fps > 0 and FRAME_RATE_FOR_MODEL > 0:
        frame_skip = int(original_fps / FRAME_RATE_FOR_MODEL)
    else:
        frame_skip = 1
    if frame_skip == 0:
        frame_skip = 1

    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print("[INFO] End of video file.")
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

                # continuous prediction
                socketio.emit('prediction', {
                    'prediction': f"{prediction_label} ({confidence:.2f}%)"
                })

                # stateful alerting logic
                is_high_confidence_accident = (prediction_label == 'Accident' and confidence > CONFIDENCE_THRESHOLD)

                if is_high_confidence_accident:
                    consecutive_accident_frames += 1
                else:
                    if alert_sent:
                        socketio.emit('alert_status', {'status': 'clear'})
                        alert_sent = False
                    consecutive_accident_frames = 0

                if consecutive_accident_frames >= FRAME_THRESHOLD and not alert_sent:
                    socketio.emit('alert_status', {
                        'status': 'accident_detected',
                        'confidence': f"{confidence:.2f}%"
                    })
                    alert_sent = True

            except Exception as e:
                print(f"[ERROR] Error processing frame: {e}")

        frame_count += 1
        # pause thread
        socketio.sleep(0)

    cap.release()
    if alert_sent:
        socketio.emit('alert_status', {'status': 'clear'})
    print("[INFO] Finished processing video.")

def generate_frames(video_path):
    """
    A generator function that yields frames from the video file.
    This is used for streaming to the frontend.
    """
    cap = cv2.VideoCapture(video_path)
    while cap.isOpened():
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
@app.route('/')
def index():
    """Render the main page."""
    return render_template('index.html')
@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file uploads."""
    if 'file' not in request.files:
        return redirect(request.url)
    file = request.files['file']
    if file.filename == '':
        return redirect(request.url)
    if file:

        relative_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        absolute_path = os.path.abspath(relative_path)
        
        file.save(absolute_path)
        
        #concurrent threads
        socketio.start_background_task(process_video, absolute_path)
        
        return render_template('index.html', video_path=relative_path)
    return redirect(url_for('index'))
@app.route('/video_feed/<path:video_path>')
def video_feed(video_path):
    """Video streaming route."""
    absolute_path = os.path.abspath(video_path)
    return Response(generate_frames(absolute_path),
                    mimetype='multipart/x-mixed-replace; boundary=frame')
if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5001, debug=True)
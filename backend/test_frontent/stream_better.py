import cv2
import torch
from flask import Flask, render_template, Response, redirect, url_for
from flask_socketio import SocketIO
import time

app = Flask(__name__)
socketio = SocketIO(app, async_mode='eventlet')

MODEL_PATH = 'models/acc_detect4.pth'
FRAME_RATE_FOR_MODEL = 4

CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 12

#Streams extracted from https://chart.maryland.gov/TrafficCameras/GetTrafficCameras

LIVE_STREAMS = {
    "cam1": "https://strmr5.sha.maryland.gov/rtplive/a30072ac00a600250064d336c4235c0a/chunklist_w852268422.m3u8",
    "cam2": "https://strmr5.sha.maryland.gov/rtplive/f50078f800a600250064d336c4235c0a/chunklist_w1106858568.m3u8",
    "cam3": "https://strmr5.sha.maryland.gov/rtplive/0e016c1f00a400250064d336c4235c0a/chunklist_w1998042221.m3u8",
    "cam4": "https://strmr5.sha.maryland.gov/rtplive/6f01dd5800f700d700437a45351f0214/chunklist_w1697084866.m3u8",
#    "cam5": "https://strmr3.sha.maryland.gov/rtplive/31017318000800e50063d336c4235c0a/chunklist_w1242585179.m3u8",
    "cam6": "https://strmr3.sha.maryland.gov/rtplive/c000e031002400b90055fa36c4235c0a/chunklist_w78076361.m3u8"
}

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

def process_video(camera_id, video_path):
    # processes a video stream with stateful alerting and continuous prediction
    """Processes a video stream with stateful alerting and continuous prediction."""
    print(f"[INFO] Starting stateful processing for {camera_id} from: {video_path}")
    cap = cv2.VideoCapture(video_path)

    consecutive_accident_frames = 0
    alert_sent = False

    last_processed_time = time.time()
    frame_interval = 1 / FRAME_RATE_FOR_MODEL

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print(f"[INFO] End of stream for {camera_id}. Reconnecting...")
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

                socketio.emit('prediction', {
                    'camera_id': camera_id,
                    'prediction': f"{prediction_label} ({confidence:.2f}%)"
                })

                is_high_confidence_accident = (prediction_label == 'Accident' and confidence > CONFIDENCE_THRESHOLD)

                if is_high_confidence_accident:
                    consecutive_accident_frames += 1
                else:
                    if alert_sent:
                        socketio.emit('alert_status', {'camera_id': camera_id, 'status': 'clear'})
                        print(f"[ALERT_CLEAR] Alert for {camera_id} cleared.")
                        alert_sent = False
                    consecutive_accident_frames = 0

                if consecutive_accident_frames >= FRAME_THRESHOLD and not alert_sent:
                    socketio.emit('alert_status', {
                        'camera_id': camera_id, 
                        'status': 'accident_detected',
                        'confidence': f"{confidence:.2f}%"
                    })
                    print(f"[ALERT_SENT] Accident detected on {camera_id}!")
                    alert_sent = True

            except Exception as e:
                print(f"[ERROR] Error processing frame for {camera_id}: {e}")

        socketio.sleep(0)

    cap.release()
    print(f"[INFO] Finished processing video for {camera_id}.")

def generate_frames(video_path):
    # generates frames for the frontend video stream
    """Generates frames for the frontend video stream."""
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

stream_started = False

@app.route('/')
def index():
    # renders the main page
    return render_template('stream_better_index.html', streams=LIVE_STREAMS, stream_started=stream_started)

@app.route('/start_stream', methods=['POST'])
def start_stream():
    # starts the background tasks for all cameras
    global stream_started
    if not stream_started:
        print("[INFO] Start stream request received. Starting background tasks for all cameras.")
        for cam_id, url in LIVE_STREAMS.items():
            socketio.start_background_task(process_video, cam_id, url)
        stream_started = True
    return redirect(url_for('index'))

@app.route('/video_feed/<camera_id>')
def video_feed(camera_id):
    # video streaming route
    if camera_id not in LIVE_STREAMS:
        return "Camera not found", 404
    return Response(generate_frames(LIVE_STREAMS[camera_id]),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5003, debug=True)

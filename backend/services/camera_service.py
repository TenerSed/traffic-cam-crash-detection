"""
Camera processing service
Handles video processing for both uploaded videos and live streams
"""
import cv2
import threading
import time
from detection import detector
from config import (
    CONFIDENCE_THRESHOLD,
    FRAME_THRESHOLD,
    UPLOADED_VIDEO_FRAME_RATE,
    LIVE_STREAM_FRAME_RATE,
    LIVE_STREAMS
)


class CameraService:
    """Service for managing camera sessions and processing"""

    def __init__(self, socketio):
        self.socketio = socketio
        self.camera_sessions = {}  # {camera_id: session_data}
        self.sessions_lock = threading.Lock()
        self.live_streams_started = False

    def get_camera_type(self, camera_id):
        """Determine if camera is a live stream or uploaded video"""
        return 'live' if any(s['id'] == camera_id for s in LIVE_STREAMS) else 'uploaded'

    def get_camera_info(self, camera_id):
        """Get camera information"""
        # Check if it's a live stream
        for stream in LIVE_STREAMS:
            if stream['id'] == camera_id:
                return {
                    'id': camera_id,
                    'type': 'live',
                    'url': stream['url'],
                    'stream_type': 'hls'
                }

        # Check if it's an uploaded video session
        with self.sessions_lock:
            if camera_id in self.camera_sessions:
                session = self.camera_sessions[camera_id]
                return {
                    'id': camera_id,
                    'type': 'uploaded',
                    'url': session.get('video_path'),
                    'stream_type': 'file'
                }

        return None

    def start_camera_session(self, camera_id, video_source=None):
        """
        Start a new camera processing session

        Args:
            camera_id: Unique camera identifier
            video_source: Path or URL to video source (for uploaded videos)

        Returns:
            bool: True if session started successfully
        """
        with self.sessions_lock:
            if camera_id in self.camera_sessions:
                existing_thread = self.camera_sessions[camera_id].get('thread')
                if existing_thread and self._is_thread_alive(existing_thread):
                    print(f"[INFO] Camera {camera_id} session already exists")
                    return True

                # Clean up stale session data if the thread has stopped
                print(f"[INFO] Restarting camera session for {camera_id}")
                del self.camera_sessions[camera_id]

            camera_type = self.get_camera_type(camera_id)

            if camera_type == 'live':
                # Get URL from LIVE_STREAMS
                stream = next((s for s in LIVE_STREAMS if s['id'] == camera_id), None)
                if not stream:
                    print(f"[ERROR] Live stream {camera_id} not found in config")
                    return False
                video_source = stream['url']
                frame_rate = LIVE_STREAM_FRAME_RATE
            else:
                # Uploaded video
                if not video_source:
                    print(f"[ERROR] No video source provided for uploaded camera {camera_id}")
                    return False
                frame_rate = UPLOADED_VIDEO_FRAME_RATE

            # Create session
            self.camera_sessions[camera_id] = {
                'video_path': video_source,
                'camera_type': camera_type,
                'frame_rate': frame_rate,
                'thread': None,
                'alert_sent': False,
                'consecutive_frames': 0,
                'stop': False
            }

            # Start processing thread
            thread = self.socketio.start_background_task(
                self._process_camera,
                camera_id,
                video_source,
                frame_rate,
                camera_type
            )
            self.camera_sessions[camera_id]['thread'] = thread

            print(f"[INFO] Started {camera_type} camera session: {camera_id}")
            return True

    def stop_camera_session(self, camera_id):
        """Stop a camera processing session"""
        with self.sessions_lock:
            if camera_id in self.camera_sessions:
                self.camera_sessions[camera_id]['stop'] = True
                del self.camera_sessions[camera_id]
                print(f"[INFO] Stopped camera session: {camera_id}")
                return True
        return False

    def get_active_cameras(self):
        """Get list of active camera IDs"""
        with self.sessions_lock:
            return list(self.camera_sessions.keys())

    def start_all_live_streams(self):
        """Start processing for all predefined live streams"""
        if self.live_streams_started:
            return

        print("[INFO] Starting all live stream cameras...")
        for stream in LIVE_STREAMS:
            self.start_camera_session(stream['id'])

        self.live_streams_started = True

    def _process_camera(self, camera_id, video_path, frame_rate, camera_type):
        """
        Background task to process video frames for a camera

        Args:
            camera_id: Camera identifier
            video_path: Path or URL to video
            frame_rate: Target frame rate for processing
            camera_type: 'live' or 'uploaded'
        """
        print(f"[INFO] Processing started for {camera_type} camera: {camera_id}")

        cap = cv2.VideoCapture(video_path)
        last_processed_time = time.time()
        frame_interval = 1 / frame_rate

        # For uploaded videos, calculate frame skip
        if camera_type == 'uploaded':
            original_fps = cap.get(cv2.CAP_PROP_FPS)
            if original_fps > 0:
                frame_skip = max(1, int(original_fps / frame_rate))
            else:
                frame_skip = 1
            frame_count = 0

        while True:
            # Check if we should stop
            with self.sessions_lock:
                if camera_id not in self.camera_sessions or \
                   self.camera_sessions[camera_id].get('stop', False):
                    print(f"[INFO] Stopping processing for camera {camera_id}")
                    break

            ret, frame = cap.read()

            if not ret:
                if camera_type == 'live':
                    # Auto-reconnect for live streams
                    print(f"[WARNING] Lost connection to {camera_id}. Reconnecting...")
                    cap.release()
                    self.socketio.sleep(5)
                    cap = cv2.VideoCapture(video_path)
                    continue
                else:
                    # End of uploaded video
                    print(f"[INFO] End of video for camera {camera_id}")
                    break

            # Frame rate limiting
            if camera_type == 'live':
                current_time = time.time()
                if (current_time - last_processed_time) < frame_interval:
                    self.socketio.sleep(0.01)
                    continue
                last_processed_time = current_time
            else:
                # Frame skipping for uploaded videos
                if frame_count % frame_skip != 0:
                    frame_count += 1
                    continue
                frame_count += 1

            # Run prediction
            prediction = detector.predict(frame)

            # Emit prediction to camera room
            self.socketio.emit('prediction', {
                'camera_id': camera_id,
                'label': prediction['label'],
                'confidence': round(prediction['confidence'], 2),
                'prediction_text': f"{prediction['label']} ({prediction['confidence']:.2f}%)"
            }, room=camera_id)

            # Alert logic
            self._handle_alert_logic(camera_id, prediction)

            self.socketio.sleep(0)

        cap.release()

        # Clear alert on exit
        with self.sessions_lock:
            if camera_id in self.camera_sessions and \
               self.camera_sessions[camera_id].get('alert_sent'):
                self.socketio.emit('alert', {
                    'camera_id': camera_id,
                    'status': 'clear',
                    'alert': False
                }, room=camera_id)

            print(f"[INFO] Processing finished for camera {camera_id}")

    def _handle_alert_logic(self, camera_id, prediction):
        """Handle stateful alert logic for a camera"""
        with self.sessions_lock:
            if camera_id not in self.camera_sessions:
                return

            session = self.camera_sessions[camera_id]
            consecutive_frames = session['consecutive_frames']
            alert_sent = session['alert_sent']

            is_high_confidence_accident = (
                prediction['label'] == 'Accident' and
                prediction['confidence'] > CONFIDENCE_THRESHOLD
            )

            if is_high_confidence_accident:
                consecutive_frames += 1
            else:
                if alert_sent:
                    self.socketio.emit('alert', {
                        'camera_id': camera_id,
                        'status': 'clear',
                        'alert': False
                    }, room=camera_id)
                    session['alert_sent'] = False
                consecutive_frames = 0

            # Check if threshold met
            if consecutive_frames >= FRAME_THRESHOLD and not alert_sent:
                self.socketio.emit('alert', {
                    'camera_id': camera_id,
                    'status': 'accident_detected',
                    'alert': True,
                    'confidence': round(prediction['confidence'], 2),
                    'message': f"ACCIDENT DETECTED with {prediction['confidence']:.2f}% confidence"
                }, room=camera_id)
                session['alert_sent'] = True

            session['consecutive_frames'] = consecutive_frames

    @staticmethod
    def _is_thread_alive(thread):
        """Compatibility helper to determine if a background thread/greenlet is still running."""
        try:
            if hasattr(thread, "is_alive"):
                return thread.is_alive()
            if hasattr(thread, "isAlive"):
                return thread.isAlive()  # noqa: N802 - legacy threading API
            if hasattr(thread, "dead"):
                return not thread.dead
        except Exception:
            return False
        return False

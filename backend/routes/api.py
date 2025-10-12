"""
REST API routes for the accident detection backend
"""
import os
import cv2
from flask import Blueprint, request, jsonify, Response
from werkzeug.utils import secure_filename
from config import UPLOAD_FOLDER, LIVE_STREAMS
from detection import detector


def create_api_blueprint(camera_service, socketio):
    """Create and configure the API blueprint"""

    api = Blueprint('api', __name__, url_prefix='/api')

    @api.route('/health', methods=['GET'])
    def health_check():
        """Health check endpoint"""
        return jsonify({
            'status': 'healthy',
            'model_loaded': detector.model is not None,
            'device': str(detector.device),
            'active_cameras': len(camera_service.get_active_cameras())
        })

    @api.route('/cameras', methods=['GET'])
    def get_active_cameras():
        """Get list of active camera sessions"""
        cameras = camera_service.get_active_cameras()
        return jsonify({
            'cameras': cameras,
            'count': len(cameras)
        })

    @api.route('/cameras/live', methods=['GET'])
    def get_live_cameras():
        """Get list of available live stream cameras"""
        cameras = [
            {
                'id': stream['id'],
                'url': stream['url'],
                'type': 'live'
            }
            for stream in LIVE_STREAMS
        ]
        return jsonify({
            'cameras': cameras,
            'count': len(cameras)
        })

    @api.route('/upload', methods=['POST'])
    def upload_video():
        """
        Handle video file uploads

        Returns:
            {
                'camera_id': 'video_name',
                'video_path': '/path/to/file',
                'message': 'Success message'
            }
        """
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'Empty filename'}), 400

        # Secure the filename
        filename = secure_filename(file.filename)

        # Generate camera ID from filename (without extension)
        camera_id = os.path.splitext(filename)[0]

        # Save file
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        absolute_path = os.path.abspath(file_path)
        file.save(absolute_path)

        return jsonify({
            'camera_id': camera_id,
            'video_path': absolute_path,
            'message': 'File uploaded successfully. Use WebSocket join_camera event to start processing.'
        }), 201

    @api.route('/video_feed/<camera_id>')
    def video_feed(camera_id):
        """
        Video streaming endpoint for uploaded videos
        Returns MJPEG stream
        """
        camera_info = camera_service.get_camera_info(camera_id)

        if not camera_info:
            return jsonify({'error': 'Camera not found'}), 404

        if camera_info['type'] == 'live':
            return jsonify({
                'error': 'This endpoint is for uploaded videos. Live streams use HLS URLs directly.',
                'hls_url': camera_info['url']
            }), 400

        video_path = camera_info['url']

        def generate_frames():
            """Generator function for MJPEG stream"""
            cap = cv2.VideoCapture(video_path)

            while cap.isOpened():
                # Check if camera session still exists
                if camera_id not in camera_service.get_active_cameras():
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                # Encode frame as JPEG
                flag, encoded_image = cv2.imencode(".jpg", frame)
                if not flag:
                    continue

                # Yield frame in MJPEG format
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' +
                       bytearray(encoded_image) + b'\r\n')

                socketio.sleep(0)

            cap.release()

        return Response(
            generate_frames(),
            mimetype='multipart/x-mixed-replace; boundary=frame'
        )

    @api.route('/camera/<camera_id>/info', methods=['GET'])
    def get_camera_info(camera_id):
        """Get information about a specific camera"""
        camera_info = camera_service.get_camera_info(camera_id)

        if not camera_info:
            return jsonify({'error': 'Camera not found'}), 404

        return jsonify(camera_info)

    @api.route('/emergency-call', methods=['POST'])
    def emergency_call():
        """
        Initiate an AI-powered emergency dispatch call

        Request body:
        {
            "camera_id": "cam1",
            "location": "I-95 North @ MD-32",
            "confidence": 95.5,
            "timestamp": "2025-10-11 19:30:45",
            "dispatch_number": "+15551234567"
        }
        """
        from services.emergency_call_service import emergency_call_service

        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Validate required fields
        required_fields = ['camera_id', 'location', 'confidence', 'dispatch_number']
        missing_fields = [field for field in required_fields if field not in data]

        if missing_fields:
            return jsonify({
                'error': f'Missing required fields: {", ".join(missing_fields)}'
            }), 400

        # Validate dispatch number format
        dispatch_number = data['dispatch_number']
        if not dispatch_number.startswith('+') or len(dispatch_number) < 11:
            return jsonify({
                'error': 'Invalid phone number format. Must be in format +1XXXXXXXXXX'
            }), 400

        # Initiate emergency call
        try:
            result = emergency_call_service.initiate_emergency_call(
                crash_data=data,
                dispatch_number=dispatch_number
            )

            if result['success']:
                return jsonify(result), 200
            else:
                return jsonify(result), 500

        except Exception as e:
            print(f"[ERROR] Emergency call failed: {e}")
            return jsonify({
                'success': False,
                'error': str(e),
                'message': 'Emergency call service error'
            }), 500

    return api

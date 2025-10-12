"""
Main Flask application for accident detection backend
Unified server handling both live streams and uploaded videos
"""
import os
from flask import Flask
from flask_socketio import SocketIO
from flask_cors import CORS

# Import configuration
from config import (
    HOST, PORT, DEBUG,
    UPLOAD_FOLDER,
    CORS_ALLOWED_ORIGINS
)

# Import modules
from services import CameraService
from routes import create_api_blueprint, voice_bp
from sockets import register_socket_events


def create_app():
    """Application factory"""

    # Initialize Flask app
    app = Flask(__name__)

    # Configure CORS
    CORS(app, resources={r"/*": {"origins": CORS_ALLOWED_ORIGINS}})

    # Configure app
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
    app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

    # Initialize SocketIO
    socketio = SocketIO(
        app,
        async_mode='eventlet',
        cors_allowed_origins=CORS_ALLOWED_ORIGINS
    )

    # Initialize camera service
    camera_service = CameraService(socketio)

    # Register API routes
    api_blueprint = create_api_blueprint(camera_service, socketio)
    app.register_blueprint(api_blueprint)
    app.register_blueprint(voice_bp)

    # Register WebSocket events
    register_socket_events(socketio, camera_service)

    # Create upload folder if it doesn't exist
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    # Start live stream cameras on first request
    @app.before_request
    def start_live_streams():
        """Start all live stream cameras before first request"""
        camera_service.start_all_live_streams()

    return app, socketio


def main():
    """Main entry point"""
    app, socketio = create_app()

    print("=" * 60)
    print("Accident Detection Backend Server")
    print("=" * 60)
    print(f"Server starting on http://{HOST}:{PORT}")
    print(f"WebSocket endpoint: ws://{HOST}:{PORT}")
    print(f"API endpoint: http://{HOST}:{PORT}/api")
    print("=" * 60)

    # Run the server
    socketio.run(
        app,
        host=HOST,
        port=PORT,
        debug=DEBUG
    )


if __name__ == '__main__':
    main()

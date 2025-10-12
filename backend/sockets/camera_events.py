"""
WebSocket event handlers for camera operations
"""
from flask import request
from flask_socketio import emit, join_room, leave_room
from config import LIVE_STREAMS


def register_socket_events(socketio, camera_service):
    """Register all WebSocket event handlers"""

    @socketio.on('connect')
    def handle_connect():
        """Handle client connection"""
        print(f'[WEBSOCKET] Client connected: {request.sid}')
        emit('connection_response', {
            'status': 'connected',
            'message': 'Successfully connected to server'
        })

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection"""
        print(f'[WEBSOCKET] Client disconnected: {request.sid}')

    @socketio.on('join_camera')
    def handle_join_camera(data):
        """
        Client requests to join a specific camera and start receiving updates

        For live streams:
            data: {'camera_id': 'cam1'}

        For uploaded videos:
            data: {'camera_id': 'my_video', 'video_source': '/path/to/video.mp4'}
        """
        try:
            camera_id = data.get('camera_id')
            video_source = data.get('video_source')

            if not camera_id:
                emit('error', {'message': 'Missing camera_id'})
                return

            print(f'[WEBSOCKET] Client {request.sid} joining camera {camera_id}')

            # Check if it's a live stream or uploaded video
            camera_type = camera_service.get_camera_type(camera_id)

            if camera_type == 'live':
                # Live stream - find in config
                stream = next((s for s in LIVE_STREAMS if s['id'] == camera_id), None)
                if not stream:
                    emit('error', {'message': f'Live stream {camera_id} not found'})
                    return

                # Start session if not already running
                camera_service.start_camera_session(camera_id)

                # Join room
                join_room(camera_id)

                # Send video URL (HLS stream)
                emit('video_url', {
                    'camera_id': camera_id,
                    'url': stream['url'],
                    'type': 'hls'
                })

            else:
                # Uploaded video
                if not video_source:
                    existing_info = camera_service.get_camera_info(camera_id)
                    if existing_info and existing_info.get('url'):
                        video_source = existing_info['url']

                if not video_source:
                    emit('error', {'message': 'Missing video_source for uploaded video'})
                    return

                # Start session
                success = camera_service.start_camera_session(camera_id, video_source)
                if not success:
                    emit('error', {'message': f'Failed to start camera session for {camera_id}'})
                    return

                # Join room
                join_room(camera_id)

                # Send video feed URL (for HTTP streaming)
                emit('video_url', {
                    'camera_id': camera_id,
                    'url': f'/api/video_feed/{camera_id}',
                    'type': 'mjpeg'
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

    @socketio.on('stop_camera')
    def handle_stop_camera(data):
        """
        Stop processing for a specific camera (for uploaded videos)
        Expected data: {'camera_id': 'my_video'}
        """
        try:
            camera_id = data.get('camera_id')

            if not camera_id:
                emit('error', {'message': 'Missing camera_id'})
                return

            # Only allow stopping uploaded videos, not live streams
            camera_type = camera_service.get_camera_type(camera_id)
            if camera_type == 'live':
                emit('error', {'message': 'Cannot stop live stream cameras'})
                return

            success = camera_service.stop_camera_session(camera_id)
            if success:
                emit('stop_success', {
                    'camera_id': camera_id,
                    'message': f'Successfully stopped camera {camera_id}'
                })
            else:
                emit('error', {'message': f'Camera {camera_id} not found'})

        except Exception as e:
            print(f'[ERROR] Error in stop_camera: {e}')
            emit('error', {'message': str(e)})

    @socketio.on('get_available_cameras')
    def handle_get_available_cameras():
        """Get list of all available cameras (live streams)"""
        try:
            cameras = [
                {
                    'id': stream['id'],
                    'type': 'live',
                    'url': stream['url']
                }
                for stream in LIVE_STREAMS
            ]

            emit('available_cameras', {'cameras': cameras})

        except Exception as e:
            print(f'[ERROR] Error in get_available_cameras: {e}')
            emit('error', {'message': str(e)})

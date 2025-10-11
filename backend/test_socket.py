#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebSocket test client for the accident detection backend
Tests all socket events and displays real-time predictions
"""
import socketio
import time
import sys

# Create Socket.IO client
sio = socketio.Client()

# Event handlers
@sio.on('connect')
def on_connect():
    print(' Connected to server!')
    print('-' * 60)
    # Join a camera to start receiving predictions
    print('=� Joining camera: cam1...')
    sio.emit('join_camera', {'camera_id': 'cam1'})

@sio.on('disconnect')
def on_disconnect():
    print('L Disconnected from server')

@sio.on('connection_response')
def on_connection_response(data):
    print(f'= Connection Response: {data}')

@sio.on('video_url')
def on_video_url(data):
    print(f'=� Video URL Received:')
    print(f'   Camera ID: {data.get("camera_id")}')
    print(f'   URL: {data.get("url")}')
    print(f'   Type: {data.get("type")}')
    print('-' * 60)

@sio.on('prediction')
def on_prediction(data):
    camera_id = data.get('camera_id', 'unknown')
    label = data.get('label', 'N/A')
    confidence = data.get('confidence', 0)

    # Color code based on prediction
    icon = '=�' if label == 'No Accident' else '=4'
    print(f'{icon} [{camera_id}] {label} - {confidence}%')

@sio.on('alert')
def on_alert(data):
    if data.get('alert'):
        print('\n' + '=' * 60)
        print(f'=�=�=� ACCIDENT ALERT =�=�=�')
        print(f'Camera: {data.get("camera_id")}')
        print(f'Status: {data.get("status")}')
        print(f'Confidence: {data.get("confidence")}%')
        print(f'Message: {data.get("message")}')
        print('=' * 60 + '\n')
    else:
        print(f' Alert cleared for {data.get("camera_id")}')

@sio.on('join_success')
def on_join_success(data):
    print(f' Successfully joined camera: {data.get("camera_id")}')
    print(f'   Message: {data.get("message")}')
    print('-' * 60)
    print('=� Listening for predictions...\n')

@sio.on('error')
def on_error(data):
    print(f'L Error: {data.get("message")}')

@sio.on('available_cameras')
def on_available_cameras(data):
    print('\n=� Available Cameras:')
    for cam in data.get('cameras', []):
        print(f'   - {cam.get("id")} ({cam.get("type")})')
    print()

# Main test function
def main():
    server_url = 'http://localhost:5001'

    print('=' * 60)
    print('WebSocket Test Client')
    print('=' * 60)
    print(f'Connecting to: {server_url}')
    print()

    try:
        # Connect to server
        sio.connect(server_url)

        # Wait a bit for join to complete
        time.sleep(2)

        # Test: Get available cameras
        print('\n=� Requesting available cameras list...')
        sio.emit('get_available_cameras', {})

        # Listen for 30 seconds
        print('\n�  Listening for 30 seconds...')
        print('Press Ctrl+C to stop earlier\n')
        time.sleep(30)

        # Test: Leave camera
        print('\n=� Leaving camera: cam1...')
        sio.emit('leave_camera', {'camera_id': 'cam1'})
        time.sleep(1)

        # Disconnect
        print('\n=K Disconnecting...')
        sio.disconnect()

        print('\n Test completed successfully!')

    except KeyboardInterrupt:
        print('\n\n�  Interrupted by user')
        sio.disconnect()
        sys.exit(0)
    except Exception as e:
        print(f'\nL Error: {e}')
        sys.exit(1)

if __name__ == '__main__':
    main()

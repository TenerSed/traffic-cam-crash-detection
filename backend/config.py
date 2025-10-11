"""
Configuration settings for the accident detection backend
"""
import os

# Server Configuration
HOST = '0.0.0.0'
PORT = 5001
DEBUG = True

# Model Configuration
MODEL_PATH = 'detection/models/acc_detect4.pth'
CLASS_NAMES = ['Accident', 'No Accident']

# Processing Configuration
CONFIDENCE_THRESHOLD = 85.0
FRAME_THRESHOLD = 20  # Number of consecutive high-confidence frames to trigger alert

# Frame rates for different camera types
UPLOADED_VIDEO_FRAME_RATE = 24  # fps for uploaded videos
LIVE_STREAM_FRAME_RATE = 8      # fps for live streams

# File Upload Configuration
UPLOAD_FOLDER = 'uploads'
MAX_UPLOAD_SIZE = 500 * 1024 * 1024  # 500MB

# Predefined Live Streams (Maryland Traffic Cameras)
LIVE_STREAMS = [
    {"id": "cam1", "url": "https://strmr5.sha.maryland.gov/rtplive/a30072ac00a600250064d336c4235c0a/chunklist_w852268422.m3u8"},
    {"id": "cam2", "url": "https://strmr5.sha.maryland.gov/rtplive/f50078f800a600250064d336c4235c0a/chunklist_w1106858568.m3u8"},
    {"id": "cam3", "url": "https://strmr5.sha.maryland.gov/rtplive/0e016c1f00a400250064d336c4235c0a/chunklist_w1998042221.m3u8"},
    {"id": "cam4", "url": "https://strmr5.sha.maryland.gov/rtplive/6f01dd5800f700d700437a45351f0214/chunklist_w1697084866.m3u8"},
    {"id": "cam5", "url": "https://strmr3.sha.maryland.gov/rtplive/31017318000800e50063d336c4235c0a/chunklist_w1242585179.m3u8"},
    {"id": "cam6", "url": "https://strmr3.sha.maryland.gov/rtplive/c000e031002400b90055fa36c4235c0a/chunklist_w78076361.m3u8"}
]

# CORS Configuration
CORS_ALLOWED_ORIGINS = "*"

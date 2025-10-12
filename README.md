# Traffic Cam Crash Detection

This project is a full-stack application that uses computer vision to detect car crashes from traffic camera streams in real-time. It consists of a Python backend for video processing and a React frontend for monitoring and alerts.

## Overview

- **Backend:** A Flask server that processes video streams (both live and from files) using a PyTorch-based machine learning model to detect accidents. When a crash is detected, it sends a real-time alert to the frontend via WebSockets and can initiate an automated emergency call using Twilio.

- **Frontend:** A React-based web application that provides a user interface for monitoring camera feeds. It displays live video, highlights detected crashes, and logs all events.

## Features

- Real-time accident detection from multiple video sources.
- Support for both live HLS streams and uploaded video files.
- WebSocket-based communication for instant alerts.
- Automated emergency call initiation with Twilio, using `Gemini` to generate conversational scripts and `ElevenLabs` for realistic text-to-speech.
- A responsive and user-friendly web interface for monitoring.

## Getting Started

Please refer to the `README.md` files in the `frontend` and `backend` directories for detailed setup and usage instructions.

## File Descriptions

- **`.gitignore`**: Specifies which files and directories to ignore in Git version control.
- **`backend/`**: Contains the Flask application for video processing and accident detection.
  - **`app_new.py`**: The main entry point for the backend server.
  - **`detection/`**: Holds the accident detection model and related logic.
  - **`routes/`**: Defines the API and voice call routes.
  - **`services/`**: Contains business logic for camera management and emergency calls.
  - **`sockets/`**: Manages WebSocket event handlers.
- **`frontend/`**: Contains the React application for the user interface.
  - **`src/App.js`**: The main component of the frontend application.
  - **`src/pages/`**: Contains the different pages of the application.
  - **`src/components/`**: Contains reusable UI components.
  - **`src/services/`**: Manages communication with the backend.

## Agentic Code

This project was developed with the assistance of an AI agent. The agent was used for a variety of tasks, including:

- **Debugging:** Identifying and fixing bugs in both the frontend and backend code.
- **Understanding Documentation:** Parsing and summarizing documentation for libraries and APIs.
- **Writing READMEs:** Generating documentation for the project, including this README file.
- **Facilitating CSS/Styling:** Assisting with the creation and refinement of the user interface styling.

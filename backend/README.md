# Backend

This backend is a Flask application that uses a machine learning model to detect car crashes from video streams. It supports both live streams and uploaded videos, and uses WebSockets to send real-time updates to the frontend.

## Features

- **Accident Detection:** Utilizes a PyTorch-based ResNet50 model to identify accidents in video frames.
- **Live Stream and Video File Support:** Can process HLS live streams and uploaded video files (e.g., MP4, MOV).
- **Real-time Updates:** Uses Flask-SocketIO to push accident alerts and other events to connected clients.
- **REST API:** Provides endpoints to manage cameras, view stream information, and retrieve health status.
- **Emergency Voice Calls:** Integrates with Twilio to automatically place voice calls to emergency services when a crash is detected, using ElevenLabs for text-to-speech.

## Getting Started

### Prerequisites

- Python 3.8+
- `pip` for package management

### Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/your-repo-name.git
    cd your-repo-name/backend
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Set up environment variables:**
    Create a `.env` file in the `backend` directory and add the following, replacing the placeholder values:
    ```
    # Flask
    HOST=0.0.0.0
    PORT=5001
    DEBUG=True

    # Twilio
    TWILIO_ACCOUNT_SID=your_twilio_account_sid
    TWILIO_AUTH_TOKEN=your_twilio_auth_token
    TWILIO_PHONE_NUMBER=your_twilio_phone_number

    # ElevenLabs
    ELEVENLABS_API_KEY=your_elevenlabs_api_key

    # Google Generative AI (Gemini)
    GEMINI_API_KEY=your_google_api_key

    # ElevenLabs voice (get a Voice ID from elevenlabs.io/voice-lab)
    ELEVENLABS_VOICE_ID=your_elevenlabs_voice_id

    # The public URL of this server (for Twilio webhooks)
    PUBLIC_BASE_URL=http://your-ngrok-or-public-url.io
    ```

### Running the Server

To start the backend server, run:
```bash
python app_new.py
```
The server will be accessible at `http://localhost:5001`.

### Using ngrok for Twilio Webhooks

To allow Twilio to send requests to your local server, you need to expose it to the internet. `ngrok` is a great tool for this.

1.  **Install ngrok:** Follow the instructions at [ngrok.com](https://ngrok.com/download).

2.  **Run ngrok:** In a new terminal, run the following command to create a public tunnel to your local server:
    ```bash
    ngrok http 5001
    ```

3.  **Update your `.env` file:** Copy the "Forwarding" URL from the ngrok terminal (it should look something like `https://<random-string>.ngrok.io`) and paste it as the value for `PUBLIC_BASE_URL` in your `.env` file.

    ```
    PUBLIC_BASE_URL=https://<your-ngrok-url>.ngrok.io
    ```

4.  **Restart the backend server:** Stop and restart the Flask server to apply the new environment variable.

## File Descriptions

- **`app_new.py`**: The main entry point for the Flask application. It initializes the app, SocketIO, and registers blueprints and event handlers.
- **`config.py`**: Contains configuration variables for the application, such as host, port, and API keys.
- **`requirements.txt`**: A list of all the Python packages required for the backend.
- **`detection/accident_detector.py`**: A singleton class that loads the accident detection model and provides a prediction interface.
- **`routes/api.py`**: Defines the REST API endpoints for managing cameras, retrieving stream information, and handling file uploads.
- **`routes/voice.py`**: Handles the Twilio voice call logic, including generating TwiML responses and interacting with the emergency call service.
- **`sockets/camera_events.py`**: Manages WebSocket events for real-time communication with clients, such as joining and leaving camera rooms.
- **`services/camera_service.py`**: A service class that manages camera sessions, including starting, stopping, and processing video frames.
- **`services/emergency_call_service.py`**: A service that orchestrates the emergency call flow, from generating dispatcher scripts with Google's Generative AI to synthesizing speech with ElevenLabs and making calls with Twilio.

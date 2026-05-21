"""
Emergency Call Service
Handles AI-powered emergency dispatch calls using Twilio, ElevenLabs, and Gemini
"""
import os
from pathlib import Path
from uuid import uuid4
from dotenv import load_dotenv
import google.generativeai as genai
from twilio.rest import Client
from elevenlabs.client import ElevenLabs
from elevenlabs import save
from config import PUBLIC_BASE_URL, EMERGENCY_AUDIO_FOLDER

# Load environment variables
_SERVICE_DIR = Path(__file__).resolve().parent
_DEFAULT_ENV_PATH = _SERVICE_DIR.parent / ".env"
load_dotenv(_DEFAULT_ENV_PATH, override=False)


class EmergencyCallService:
    """Service for making AI-powered emergency dispatch calls"""

    def __init__(self):
        # Twilio credentials from environment
        self.twilio_account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.twilio_auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.twilio_phone_number = os.getenv('TWILIO_PHONE_NUMBER')
        if self.twilio_account_sid and self.twilio_auth_token:
            self.twilio_client = Client(self.twilio_account_sid, self.twilio_auth_token)
        else:
            self.twilio_client = None
            print("[WARNING] Twilio credentials not configured. Emergency calls are disabled.")

        # ElevenLabs credentials from environment
        self.elevenlabs_api_key = os.getenv('ELEVENLABS_API_KEY')
        self.elevenlabs_voice_id = os.getenv('ELEVENLABS_VOICE_ID')
        if not self.elevenlabs_voice_id:
            print("[WARNING] ELEVENLABS_VOICE_ID not set. TTS audio generation is disabled.")
        self.elevenlabs_model = os.getenv('ELEVENLABS_MODEL', 'eleven_turbo_v2')
        if self.elevenlabs_api_key:
            self.elevenlabs_client = ElevenLabs(api_key=self.elevenlabs_api_key)
        else:
            self.elevenlabs_client = None
            print("[WARNING] ELEVENLABS_API_KEY not configured. TTS audio generation is disabled.")

        # Gemini credentials from environment
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model_name = os.getenv('GEMINI_MODEL', 'models/gemini-2.5-flash-lite')
            self.gemini_model = genai.GenerativeModel(self.gemini_model_name)
        else:
            self.gemini_model = None
            print("[WARNING] GEMINI_API_KEY not configured. AI dispatcher scripts are disabled.")

        # Audio hosting configuration
        self.public_base_url = PUBLIC_BASE_URL
        self.emergency_audio_folder = EMERGENCY_AUDIO_FOLDER
        os.makedirs(self.emergency_audio_folder, exist_ok=True)

    def generate_emergency_script(self, crash_data):
        """Generate a short scripted exchange for one-way alerts."""
        prompt = f"""
You are scripting a short live phone call between the person answering the phone ("Responder")
and the AI dispatcher ("Dispatcher"). The Responder answers first, a bit surprised but calm.
Keep it to exactly three lines:

1. Responder greets after picking up (e.g., "Responder: Hello, this is ...").
2. Dispatcher immediately delivers the accident alert with the key facts below.
3. Responder confirms they are dispatching help or asks one quick follow-up question that the
   Dispatcher answers briefly in the same line.

Crash details to reference:
- Camera ID: {crash_data.get('camera_id', 'Unknown')}
- Location: {crash_data.get('location', 'Unknown location')}
- Detection Confidence: {crash_data.get('confidence', 0):.1f}%
- Time Detected: {crash_data.get('timestamp', 'Unknown time')}

Tone: urgent, professional, concise. Plain text only, each line prefixed with the speaker name.
"""

        try:
            if not self.gemini_model:
                raise RuntimeError("Gemini model not configured")
            response = self.gemini_model.generate_content(prompt)
            script = response.text.strip()
            print(f"[INFO] Generated emergency script: {script}")
            return script
        except Exception as e:
            print(f"[ERROR] Gemini API error: {e}")
            # Fallback conversation
            location = crash_data.get('location', 'unknown location')
            confidence = crash_data.get('confidence', 0)
            timestamp = crash_data.get('timestamp', 'just now')
            return (
                "Responder: Hello, this is dispatch, go ahead.\n"
                "Dispatcher: CrashWatch AI just detected a collision at "
                f"{location} (camera {crash_data.get('camera_id', 'unknown')}) with {confidence:.1f}% "
                f"confidence at {timestamp}. Requesting immediate response.\n"
                "Responder: Copy that, units are being notified now."
            )

    def generate_dispatcher_reply(self, crash_data, conversation_history, responder_utterance):
        """Generate the next dispatcher line based on conversation context."""
        history_lines = []
        for entry in conversation_history:
            speaker = "Responder" if entry.get('role') == 'responder' else "Dispatcher"
            history_lines.append(f"{speaker}: {entry.get('text', '').strip()}")

        history_block = "\n".join(history_lines) if history_lines else "<no prior context>"

        prompt = f"""
You are CrashWatch AI, coordinating with a human responder about a detected accident.
Produce the next line the dispatcher should say. Keep it concise (one or two sentences),
professional, and urgent but calm. Reference key crash details when relevant.

Crash details:
- Camera ID: {crash_data.get('camera_id', 'Unknown')}
- Location: {crash_data.get('location', 'Unknown location')}
- Confidence: {crash_data.get('confidence', 0):.1f}%
- Detected at: {crash_data.get('timestamp', 'Unknown time')}

Conversation so far:
{history_block}

Latest responder message:
Responder: {responder_utterance.strip() or '<silence>'}

Dispatcher reply (plain text, no speaker label):
"""

        try:
            if not self.gemini_model:
                raise RuntimeError("Gemini model not configured")
            response = self.gemini_model.generate_content(prompt)
            dispatcher_text = response.text.strip()
            print(f"[INFO] Dispatcher reply: {dispatcher_text}")
            return dispatcher_text
        except Exception as e:
            print(f"[ERROR] Gemini reply error: {e}")
            location = crash_data.get('location', 'the reported location')
            return (
                f"Understood. Confirming incident at {location}. Please proceed with dispatch and "
                "advise if additional units are needed."
            )

    def generate_speech_audio(self, script):
        """
        Use ElevenLabs to convert script to natural speech

        Args:
            script: Text script to convert

        Returns:
            str: Path to generated audio file
        """
        try:
            if not self.elevenlabs_client:
                raise RuntimeError("ElevenLabs client not configured")
            if not self.elevenlabs_voice_id:
                raise RuntimeError("ELEVENLABS_VOICE_ID not set")

            print(f"[INFO] Generating speech with ElevenLabs...")

            # Generate audio using ElevenLabs
            audio = self.elevenlabs_client.generate(
                text=script,
                voice=self.elevenlabs_voice_id,
                model=self.elevenlabs_model
            )

            filename = f"{uuid4().hex}.mp3"
            audio_path = os.path.join(self.emergency_audio_folder, filename)
            save(audio, audio_path)

            print(f"[INFO] Audio saved to {audio_path}")
            return audio_path

        except Exception as e:
            print(f"[ERROR] ElevenLabs API error: {e}")
            return None

    def make_emergency_call(self, dispatch_number, audio_file_path, crash_data, script=None):
        """
        Use Twilio to make the emergency call

        Args:
            dispatch_number: Phone number to call
            audio_file_path: Path to audio file to play
            crash_data: Original crash data for reference

        Returns:
            dict: Call status and details
        """
        try:
            if not self.twilio_client:
                raise RuntimeError("Twilio client not configured. Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN.")

            print(f"[INFO] Initiating Twilio call to {dispatch_number}...")

            if audio_file_path and os.path.exists(audio_file_path):
                if not self.public_base_url:
                    raise ValueError("PUBLIC_BASE_URL environment variable is not configured.")

                audio_filename = os.path.basename(audio_file_path)
                audio_url = f"{self.public_base_url.rstrip('/')}/api/emergency-call/audio/{audio_filename}"
                twiml_response = f'<Response><Play>{audio_url}</Play></Response>'
            else:
                if script is None:
                    script = self.generate_emergency_script(crash_data)
                twiml_response = f'<Response><Say voice="alice">{script}</Say></Response>'

            call = self.twilio_client.calls.create(
                twiml=twiml_response,
                to=dispatch_number,
                from_=self.twilio_phone_number
            )

            print(f"[INFO] Call initiated. SID: {call.sid}")

            return {
                'success': True,
                'call_sid': call.sid,
                'status': call.status,
                'to': dispatch_number,
                'message': 'Emergency call initiated successfully'
            }

        except Exception as e:
            print(f"[ERROR] Twilio call error: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': 'Failed to initiate emergency call'
            }

    def initiate_emergency_call(self, crash_data, dispatch_number):
        """
        Main method to orchestrate the full emergency call process

        Args:
            crash_data: Dictionary with crash information
            dispatch_number: Phone number to call for dispatch

        Returns:
            dict: Result of the emergency call attempt
        """
        print(f"[INFO] Starting emergency call process...")
        print(f"[INFO] Crash data: {crash_data}")
        print(f"[INFO] Dispatch number: {dispatch_number}")

        # Step 1: Generate emergency script with Gemini
        script = self.generate_emergency_script(crash_data)

        # Step 2: Generate speech audio with ElevenLabs
        audio_path = self.generate_speech_audio(script)

        # Step 3: Make call with Twilio
        result = self.make_emergency_call(dispatch_number, audio_path, crash_data, script=script)

        return result


# Singleton instance
emergency_call_service = EmergencyCallService()

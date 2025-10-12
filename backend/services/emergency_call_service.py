"""
Emergency Call Service
Handles AI-powered emergency dispatch calls using Twilio, ElevenLabs, and Gemini
"""
import os
from dotenv import load_dotenv
import google.generativeai as genai
from twilio.rest import Client
from elevenlabs.client import ElevenLabs
from elevenlabs import save

# Load environment variables
load_dotenv()


class EmergencyCallService:
    """Service for making AI-powered emergency dispatch calls"""

    def __init__(self):
        # Twilio credentials from environment
        self.twilio_account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.twilio_auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.twilio_phone_number = os.getenv('TWILIO_PHONE_NUMBER')
        self.twilio_client = Client(self.twilio_account_sid, self.twilio_auth_token)

        # ElevenLabs credentials from environment
        self.elevenlabs_api_key = os.getenv('ELEVENLABS_API_KEY')
        self.elevenlabs_voice_id = os.getenv('ELEVENLABS_VOICE_ID')
        self.elevenlabs_client = ElevenLabs(api_key=self.elevenlabs_api_key)

        # Gemini credentials from environment
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        genai.configure(api_key=self.gemini_api_key)
        self.gemini_model = genai.GenerativeModel('gemini-pro')

    def generate_emergency_script(self, crash_data):
        """
        Use Gemini to generate a natural emergency dispatch script

        Args:
            crash_data: Dictionary with camera_id, location, confidence, timestamp

        Returns:
            str: Generated emergency script
        """
        prompt = f"""
You are an AI emergency dispatcher reporting a traffic accident. Generate a brief, professional,
and urgent emergency dispatch message (2-3 sentences max) with the following details:

- Camera ID: {crash_data.get('camera_id', 'Unknown')}
- Location: {crash_data.get('location', 'Unknown location')}
- Detection Confidence: {crash_data.get('confidence', 0):.1f}%
- Time: {crash_data.get('timestamp', 'Unknown time')}

The message should:
1. Be clear and concise
2. State there's been a traffic accident detected
3. Provide the location
4. Mention it was detected by AI camera system
5. Sound professional and urgent but not panicked

Do not include any markdown, asterisks, or special formatting. Just plain text.
"""

        try:
            response = self.gemini_model.generate_content(prompt)
            script = response.text.strip()
            print(f"[INFO] Generated emergency script: {script}")
            return script
        except Exception as e:
            print(f"[ERROR] Gemini API error: {e}")
            # Fallback script
            return f"This is an automated emergency alert from CrashWatch AI. A traffic accident has been detected at {crash_data.get('location', 'unknown location')} with {crash_data.get('confidence', 0):.1f}% confidence. Please dispatch emergency services immediately."

    def generate_speech_audio(self, script):
        """
        Use ElevenLabs to convert script to natural speech

        Args:
            script: Text script to convert

        Returns:
            str: Path to generated audio file
        """
        try:
            print(f"[INFO] Generating speech with ElevenLabs...")

            # Generate audio using ElevenLabs
            audio = self.elevenlabs_client.generate(
                text=script,
                voice=self.elevenlabs_voice_id,
                model="eleven_monolingual_v1"
            )

            # Save audio to temporary file
            audio_path = "/tmp/emergency_call.mp3"
            save(audio, audio_path)

            print(f"[INFO] Audio saved to {audio_path}")
            return audio_path

        except Exception as e:
            print(f"[ERROR] ElevenLabs API error: {e}")
            return None

    def make_emergency_call(self, dispatch_number, audio_file_path, crash_data):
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
            print(f"[INFO] Initiating Twilio call to {dispatch_number}...")

            # For demo purposes, we need to host the audio file publicly
            # In production, you'd upload to S3/cloud storage
            # For now, we'll use TwiML with <Say> instead of <Play>

            # Generate script for TwiML
            script = self.generate_emergency_script(crash_data)

            call = self.twilio_client.calls.create(
                twiml=f'<Response><Say voice="alice">{script}</Say></Response>',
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
        # Note: For demo, we'll use Twilio's TTS for simplicity
        # In production, you'd host ElevenLabs audio on a public URL
        # audio_path = self.generate_speech_audio(script)

        # Step 3: Make call with Twilio
        result = self.make_emergency_call(dispatch_number, None, crash_data)

        return result


# Singleton instance
emergency_call_service = EmergencyCallService()

"""
Quick driver script for exercising the EmergencyCallService workflow locally.

Usage:
    python backend/scripts/test_emergency_call.py --phone +15555550100

Environment:
    Ensure the following env vars (or entries in a .env file) are set before running:
      - TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER
      - GEMINI_API_KEY
      - ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID   (optional if you only use Twilio TTS)
      - PUBLIC_BASE_URL  (must be a publicly accessible HTTPS URL to this backend)

    When experimenting, prefer Twilio's test credentials/verified numbers so no real calls are placed.
"""
import argparse
import os
import sys
from datetime import datetime

# Allow running from the repository root without installing the package
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from services.emergency_call_service import emergency_call_service  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(
        description="Exercise the EmergencyCallService workflow with sample crash data."
    )
    parser.add_argument(
        "--phone",
        required=True,
        help="Dispatch phone number to call (use Twilio test number/verified recipient).",
    )
    parser.add_argument(
        "--camera-id",
        default="demo_camera3",
        help="Camera identifier to include in the crash payload.",
    )
    parser.add_argument(
        "--location",
        default="I-40 @ Aviation Pkwy",
        help="Location string to include in the crash payload.",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=93.4,
        help="Confidence value to include in the crash payload.",
    )
    return parser.parse_args()


def build_crash_payload(camera_id: str, location: str, confidence: float) -> dict:
    """Construct a representative crash payload for testing."""
    return {
        "camera_id": camera_id,
        "location": location,
        "confidence": confidence,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def main():
    args = parse_args()
    crash_payload = build_crash_payload(args.camera_id, args.location, args.confidence)

    print("=== Emergency Call Service Test ===")
    print(f"Dispatch number : {args.phone}")
    print(f"Crash payload   : {crash_payload}")
    print("-----------------------------------")

    result = emergency_call_service.initiate_emergency_call(
        crash_data=crash_payload,
        dispatch_number=args.phone,
    )

    print("Result:")
    for key, value in result.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()

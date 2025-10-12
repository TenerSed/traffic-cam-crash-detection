"""Helper script to trigger an outbound test call via Twilio."""

import argparse
import os

from dotenv import load_dotenv
from twilio.rest import Client


def parse_args():
    parser = argparse.ArgumentParser(description="Place a test call to exercise the voice flow.")
    parser.add_argument("to", help="Destination phone number (E.164 format, e.g. +15551234567)")
    parser.add_argument(
        "--camera-id",
        default="demo_camera3",
        help="Camera ID to include in the webhook query parameters.",
    )
    parser.add_argument(
        "--location",
        default="I-40 @ Aviation Pkwy",
        help="Location string to include in the webhook query parameters.",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=93.4,
        help="Confidence value to include in the webhook query parameters.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_number = os.getenv("TWILIO_PHONE_NUMBER")
    public_base_url = os.getenv("PUBLIC_BASE_URL")

    if not all([account_sid, auth_token, twilio_number, public_base_url]):
        raise SystemExit("Missing Twilio credentials or PUBLIC_BASE_URL in backend/.env")

    client = Client(account_sid, auth_token)

    query = (
        f"camera_id={args.camera_id}&"
        f"location={args.location.replace(' ', '%20')}&"
        f"confidence={args.confidence}"
    )
    webhook_url = f"{public_base_url.rstrip('/')}/voice/answer?{query}"

    call = client.calls.create(
        to=args.to,
        from_=twilio_number,
        url=webhook_url,
    )

    print(f"Call initiated. SID: {call.sid}")


if __name__ == "__main__":
    main()

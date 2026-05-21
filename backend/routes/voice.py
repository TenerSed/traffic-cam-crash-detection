import os
from datetime import datetime
from urllib.parse import quote_plus
from flask import Blueprint, request, Response, url_for, jsonify
from twilio.twiml.voice_response import VoiceResponse, Gather
from services.emergency_call_service import emergency_call_service


voice_bp = Blueprint('voice', __name__, url_prefix='/voice')

_conversation_sessions = {}
_MAX_TURNS = 6


def _build_crash_payload(req):
    return {
        "camera_id": req.args.get('camera_id') or req.form.get('CameraSid') or 'demo_camera',
        "location": req.args.get('location') or "Unknown location",
        "confidence": float(req.args.get('confidence') or 90),
        "timestamp": req.args.get('timestamp') or req.form.get('Timestamp') or "Just now",
    }


def _init_session(call_sid, crash_data):
    _conversation_sessions[call_sid] = {
        "history": [],
        "crash_data": crash_data,
        "turns": 0,
    }


def _get_session(call_sid, crash_data=None):
    session = _conversation_sessions.get(call_sid)
    if session is None and crash_data:
        _init_session(call_sid, crash_data)
        session = _conversation_sessions.get(call_sid)
    return session


@voice_bp.route('/answer', methods=['GET', 'POST'])
def voice_answer():
    call_sid = request.form.get('CallSid') or request.args.get('CallSid')
    crash_data = _build_crash_payload(request)
    _init_session(call_sid, crash_data)

    response = VoiceResponse()
    session = _get_session(call_sid, crash_data)

    dispatcher_opening = emergency_call_service.generate_dispatcher_reply(
        crash_data=crash_data,
        conversation_history=[],
        responder_utterance=""
    )
    opening_audio_path = emergency_call_service.generate_speech_audio(dispatcher_opening)

    if session:
        session['history'].append({"role": "dispatcher", "text": dispatcher_opening})

    if opening_audio_path:
        filename = os.path.basename(opening_audio_path)
        audio_url = f"{emergency_call_service.public_base_url.rstrip('/')}/api/emergency-call/audio/{filename}" if emergency_call_service.public_base_url else None
        if audio_url:
            response.play(audio_url)
        else:
            response.say(dispatcher_opening)
    else:
        response.say(dispatcher_opening)

    gather = Gather(
        input='speech',
        action=url_for('voice.voice_process', _external=True),
        method='POST',
        speech_timeout='1',
        speech_model='default',
        language='en-US',
    )
    gather.say("Please state your status or request.")
    response.append(gather)
    response.pause(length=1)

    return Response(str(response), mimetype='text/xml')


@voice_bp.route('/process', methods=['GET', 'POST'])
def voice_process():
    data = request.form if request.method == 'POST' else request.args
    call_sid = data.get('CallSid')
    speech_result = (data.get('SpeechResult') or '').strip()

    session = _get_session(call_sid)
    if session is None:
        crash_data = _build_crash_payload(request)
        session = _get_session(call_sid, crash_data)

    crash_data = session['crash_data']
    history = session['history']

    if speech_result:
        history.append({"role": "responder", "text": speech_result})

    dispatcher_reply = emergency_call_service.generate_dispatcher_reply(
        crash_data=crash_data,
        conversation_history=history,
        responder_utterance=speech_result or ""
    )

    history.append({"role": "dispatcher", "text": dispatcher_reply})
    session['turns'] += 1

    audio_path = emergency_call_service.generate_speech_audio(dispatcher_reply)
    if not audio_path:
        dispatcher_reply = (
            "Unable to synthesize speech at the moment. Please dispatch units and acknowledge "
            "over radio."
        )
        audio_url = None
    else:
        filename = os.path.basename(audio_path)
        audio_url = (
            f"{emergency_call_service.public_base_url.rstrip('/')}/api/emergency-call/audio/{filename}"
            if emergency_call_service.public_base_url else None
        )

    response = VoiceResponse()

    if audio_url:
        response.play(audio_url)
    else:
        response.say(dispatcher_reply)

    if session['turns'] >= _MAX_TURNS:
        response.say("Thank you. Ending call now.")
        response.hangup()
        _conversation_sessions.pop(call_sid, None)
    else:
        gather = Gather(
            input='speech',
            action=url_for('voice.voice_process', _external=True),
            method='POST',
            speech_timeout='1',
            speech_model='default',
            language='en-US',
        )
        response.append(gather)

    return Response(str(response), mimetype='text/xml')


@voice_bp.route('/demo-call', methods=['POST'])
def trigger_demo_call():
    data = request.get_json(silent=True) or {}

    destination = data.get('destination')
    if not destination:
        return jsonify({'success': False, 'error': 'destination required'}), 400

    if not emergency_call_service.twilio_client:
        return jsonify({'success': False, 'error': 'Twilio credentials not configured'}), 500

    if not emergency_call_service.twilio_phone_number:
        return jsonify({'success': False, 'error': 'Twilio phone number not configured'}), 500

    if not emergency_call_service.public_base_url:
        return jsonify({'success': False, 'error': 'PUBLIC_BASE_URL not configured'}), 500

    camera_id = data.get('camera_id', 'demo_camera')
    location = data.get('location', 'Unknown location')
    confidence = data.get('confidence', 95)
    timestamp = data.get('timestamp') or datetime.utcnow().isoformat()

    query = (
        f"camera_id={quote_plus(str(camera_id))}&"
        f"location={quote_plus(str(location))}&"
        f"confidence={quote_plus(str(confidence))}&"
        f"timestamp={quote_plus(str(timestamp))}"
    )
    webhook_url = f"{emergency_call_service.public_base_url.rstrip('/')}/voice/answer?{query}"

    try:
        call = emergency_call_service.twilio_client.calls.create(
            to=destination,
            from_=emergency_call_service.twilio_phone_number,
            url=webhook_url,
        )
    except Exception as exc:
        return jsonify({'success': False, 'error': str(exc)}), 500

    return jsonify({'success': True, 'call_sid': call.sid})


@voice_bp.route('/complete', methods=['POST'])
def voice_complete():
    call_sid = request.form.get('CallSid')
    if call_sid in _conversation_sessions:
        _conversation_sessions.pop(call_sid, None)
    return ('', 204)

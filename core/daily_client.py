"""
Daily.co REST API — create rooms and meeting tokens.
Docs: https://docs.daily.co/reference/rest-api
Uses certifi for TLS roots (fixes macOS SSL: CERTIFICATE_VERIFY_FAILED with urllib).
"""
import json
import ssl
import urllib.error
import urllib.request
from urllib.parse import quote

import certifi
from django.conf import settings


def _ssl_context():
    return ssl.create_default_context(cafile=certifi.where())


DAILY_API_BASE = 'https://api.daily.co/v1'


def _api_key():
    return (getattr(settings, 'DAILY_API_KEY', None) or '').strip()


def _request(method, path, payload=None):
    key = _api_key()
    if not key:
        return None, 'DAILY_API_KEY is not set in .env'
    url = f'{DAILY_API_BASE}{path}'
    data = None
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
    }
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            body = resp.read().decode('utf-8')
            return json.loads(body) if body else {}, None
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8', errors='replace')
        try:
            err_json = json.loads(err_body)
            msg = err_json.get('error') or err_json.get('info') or err_body[:200]
        except json.JSONDecodeError:
            msg = err_body[:200] or str(e.code)
        return None, msg
    except Exception as e:
        return None, str(e)


def create_room(name):
    """
    POST /rooms — create a private room for W2W.
    name: unique room name (Daily allows letters, numbers, underscore, hyphen).
    """
    # Minimal Prebuilt UI — see https://docs.daily.co/reference/rest-api/rooms/create-room
    body = {
        'name': name,
        'privacy': 'private',
        'properties': {
            'enable_chat': False,
            'enable_shared_chat_history': False,
            'enable_people_ui': False,
            'enable_knocking': False,
            'enable_prejoin_ui': False,
            'enable_emoji_reactions': False,
            'enable_hand_raising': False,
            'enable_network_ui': False,
            'enable_pip_ui': False,
            'enable_video_processing_ui': False,
            'enable_noise_cancellation_ui': False,
            'enable_live_captions_ui': False,
            'enable_screenshare': False,
            'enable_breakout_rooms': False,
        },
    }
    return _request('POST', '/rooms', body)


def get_room(name):
    """GET /rooms/:name"""
    return _request('GET', f'/rooms/{quote(name, safe="")}')


def create_meeting_token(room_name, user_name, is_owner=False, django_user_id=None):
    """POST /meeting-tokens — token for join URL (?t=...) or Daily JS join({ token }).

    django_user_id: passed to Daily as user_id so peers can map participants to W2W accounts.
    """
    props = {
        'room_name': room_name,
        'user_name': user_name[:40] if user_name else 'Guest',
        'is_owner': bool(is_owner),
    }
    if django_user_id is not None:
        props['user_id'] = str(int(django_user_id))
    body = {'properties': props}
    return _request('POST', '/meeting-tokens', body)

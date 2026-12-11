"""
Translation and voice transcript via Gemini. GEMINI_API_KEY only.
"""
import re

from django.conf import settings


def translate_text(text, target_lang='English'):
    """Translate text to target language using Gemini. Returns translated string or None on error."""
    if not getattr(settings, 'GEMINI_API_KEY', None):
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-3.1-flash-lite-preview')
        prompt = f'Translate the following text into {target_lang}. Reply with only the translation, no explanation.\n\n{text[:4000]}'
        response = model.generate_content(prompt)
        return (response.text or '').strip()
    except Exception:
        return None


def chat_with_gemini(history, user_message):
    """
    Send user message to Gemini with conversation history. Returns (response_text, updated_history).
    history: list of dicts { 'role': 'user'|'model', 'content': str }
    """
    if not getattr(settings, 'GEMINI_API_KEY', None):
        return None, history
    try:
        import google.generativeai as genai
        genai.configure(api_key=settings.GEMINI_API_KEY)
        system_instruction = (
            'You are W2W, a friendly language practice partner. Keep replies conversational and helpful. '
            'Respond in the same language the user writes in, unless they ask for another language. Keep messages concise.'
        )
        model = genai.GenerativeModel('gemini-3.1-flash-lite-preview', system_instruction=system_instruction)
        # Build Gemini format: user/model alternation
        gemini_history = []
        for h in history:
            role = 'user' if h.get('role') == 'user' else 'model'
            gemini_history.append({'role': role, 'parts': [h.get('content', '')]})
        chat = model.start_chat(history=gemini_history)
        response = chat.send_message(user_message[:4000])
        response_text = (response.text or '').strip()
        new_history = history + [{'role': 'user', 'content': user_message}, {'role': 'model', 'content': response_text}]
        # Keep last 20 messages (10 exchanges) for context
        if len(new_history) > 20:
            new_history = new_history[-20:]
        return response_text, new_history
    except Exception:
        return None, history


def _has_script(text, script):
    if script == 'cjk':
        return any('\u4e00' <= ch <= '\u9fff' for ch in text)
    if script == 'hangul':
        return any(('\uac00' <= ch <= '\ud7af') or ('\u1100' <= ch <= '\u11ff') for ch in text)
    if script == 'hirakata':
        return any(('\u3040' <= ch <= '\u309f') or ('\u30a0' <= ch <= '\u30ff') for ch in text)
    if script == 'thai':
        return any('\u0e00' <= ch <= '\u0e7f' for ch in text)
    if script == 'latin':
        return bool(re.search(r'[A-Za-zÀ-ÖØ-öø-ÿ]', text))
    return False


def _matches_allowed_language_scripts(text, allowed_codes):
    if not text:
        return False
    codes = {str(c).strip().lower() for c in (allowed_codes or []) if str(c).strip()}
    if not codes:
        return True

    code_to_scripts = {
        'zh': {'cjk'},
        'ko': {'hangul'},
        'ja': {'hirakata', 'cjk'},
        'th': {'thai'},
        'en': {'latin'},
        'es': {'latin'},
        'fr': {'latin'},
        'de': {'latin'},
    }
    allowed_scripts = set()
    for code in codes:
        allowed_scripts.update(code_to_scripts.get(code, set()))
    if not allowed_scripts:
        return True

    # Accept text if it contains at least one allowed script.
    if any(_has_script(text, s) for s in allowed_scripts):
        return True

    # If room has no Latin languages, reject pure Latin hallucinations.
    has_latin = _has_script(text, 'latin')
    if has_latin and 'latin' not in allowed_scripts:
        return False
    return False


def transcript_audio(audio_file, allowed_languages=None, allowed_language_codes=None):
    """Transcribe audio using Gemini (multimodal). Returns transcript or None."""
    api_key = (getattr(settings, 'GEMINI_API_KEY', None) or '').strip()
    if not api_key:
        return None
    try:
        audio_file.seek(0)
        audio_bytes = audio_file.read()
        if not audio_bytes:
            return ''
        import base64
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-3.1-flash-lite-preview')
        lang_rule = ''
        if allowed_languages:
            langs = [str(x).strip() for x in allowed_languages if str(x).strip()]
            if langs:
                lang_rule = (
                    'Expected spoken languages in this conversation: '
                    + ', '.join(langs[:12])
                    + '. If audio contains other language noise, prioritize these languages.\n'
                )
        prompt = (
            'Transcribe the following audio.\n'
            'Automatically detect the spoken language (supports multilingual and code-switching).\n'
            + lang_rule +
            'Keep the transcript in the original spoken language. Do not translate.\n'
            'If the speech is unclear, very quiet, background-only, or confidence is low, reply exactly [silence].\n'
            'Never guess words. Never invent text.\n'
            'Reply with only the transcribed speech as text, nothing else. '
            'If the audio is silent, unclear, or not speech, reply with exactly: [silence]'
        )
        # Gemini inline_data expects bytes or base64; use base64 for reliability
        b64 = base64.b64encode(audio_bytes).decode('utf-8')
        response = model.generate_content([
            prompt,
            {'inline_data': {'mime_type': 'audio/webm', 'data': b64}},
        ])
        text = (response.text or '').strip()
        if text.lower() == '[silence]' or not text:
            return ''
        if not _matches_allowed_language_scripts(text, allowed_language_codes):
            return ''
        return text
    except Exception:
        return None

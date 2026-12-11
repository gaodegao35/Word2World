# Word2World (W2W)

A language-exchange web app where learners practise with real people. Its core feature, **W2W**, pairs you at random with a partner who speaks the language you are learning, starts a video or voice call, and shows a live transcript in both languages. Around it: a community feed, direct messages with translation, follows and notifications.

Built in March 2026 by a team of four for Carnegie Mellon's Web Application Development course. The course's original repository was removed when the term ended, so this is a clean copy of the final code without its history; the live demo is no longer online.

![The W2W screen with the Start matching button](docs/screenshots/w2w-match.png)

| Sign in | Community feed |
|---|---|
| ![Sign-in page with Google sign-in and a username form](docs/screenshots/sign-in.png) | ![Community feed with posts in several languages, filters and Translate buttons](docs/screenshots/community-feed.png) |

## How it works

1. **Sign up** with Google or a username, then finish onboarding: your native language, your level and the languages you are learning.
2. **Start matching** on the W2W screen. Choose whether you want to teach your language or learn one: a learner is paired with someone whose native language they are learning, and a conversation topic is suggested to start.
3. **Talk.** The call opens in a Daily.co video room, with live captions in the transcript panel. Without a Daily key, the app falls back to a voice chat with Gemini.
4. **After the call,** follow your partner to keep in touch.
5. **Community and Chat:** post in any language, filter the feed by language or by people you follow, and translate posts, comments and messages with one click.

## Gaode Gao's part

The other parts were built by three teammates. Gaode built the first version of the app (the first front end, then the move to Django with the Gemini API) and the W2W feature: random teach/learn matching, the Daily.co video room, the live and multi-language transcript, the follow-your-partner prompt after a call, and language levels.

## Run it locally

Requires Python 3.10+.

```sh
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your Gemini key; a Daily.co key enables real video calls
cp config.ini.sample config.ini # only needed for Google sign-in
export USE_SQLITE=1             # or run PostgreSQL with: docker compose up -d
python manage.py migrate
python manage.py load_dummy_data
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in as `alice` / `testpass123`, or create an account.

## Built with

Django (ASGI with Daphne), PostgreSQL or SQLite, HTML/CSS/JavaScript, Google Gemini (translation and the voice fallback), Daily.co (video rooms and live transcription), Google OAuth. Originally deployed on AWS EC2 behind Nginx.

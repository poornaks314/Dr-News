# Dr-News

Dr-News creates original, multilingual news bulletins from configured YouTube news sources. It uses available captions as factual reference material, Gemini to write original scripts and create symbolic illustrations, Google Cloud Text-to-Speech for narration, and locally rendered video cards. It does **not** download or reuse source footage or audio.

AI rewriting cannot guarantee copyright clearance, factual accuracy, or freedom from platform claims. Generated videos include source links and are uploaded as **private by default** so they can be reviewed before publication. The upload metadata marks the video as containing synthetic media; verify the disclosure in YouTube Studio. Do not set uploads to public until you have reviewed the content and obtained any required rights.

## Configure sources

Edit `config/sources.json`. Video URLs can be added directly; channel IDs make the daily workflow discover recent uploads from channel RSS feeds:

```json
{
  "channels": [
    { "name": "NDTV 24x7", "channel_id": "UCxxxxxxxxxxxxxxxxxxxxxx" }
  ],
  "videos": [
    "https://www.youtube.com/watch?v=VIDEO_ID"
  ]
}
```

Find a channel ID from its YouTube channel URL or page source. Channel names alone are not enough to discover uploads. Each run considers channel uploads from the last 48 hours and up to eight videos. It requires captions to be available, in any language; videos without usable captions cannot be processed. YouTube may limit automated caption access, and the workflow reports such failures rather than downloading media as a fallback.

## Run locally

Requirements: Python 3.12, FFmpeg/ffprobe, fontconfig, and Noto fonts for multilingual text rendering.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python dr_news.py --dry-run
```

Before a real run, configure:

- `GEMINI_API_KEY` — Google AI Studio API key.
- `GOOGLE_TTS_SERVICE_ACCOUNT_JSON` — JSON for a Google Cloud service account with Text-to-Speech access enabled.
- `YOUTUBE_OAUTH_TOKEN_JSON` — OAuth token JSON created by `scripts/authorize_youtube.py`.
- `TARGET_LANGUAGES` — comma-separated Google TTS language/locale codes; defaults to `en-US,hi-IN`.
- `YOUTUBE_PRIVACY_STATUS` — `private` by default; may be `unlisted` or `public`.
- `GEMINI_MODEL` — optional Gemini model; defaults to `gemini-2.5-flash`.
- `GEMINI_IMAGE_MODEL` — optional Gemini image model; defaults to `gemini-2.5-flash-image`.

Gemini image generation runs once per story per target language, and Gemini/TTS usage may incur API charges. Generated images are symbolic illustrations, not evidence of the events being reported.

To create the YouTube OAuth token, enable the YouTube Data API v3 in a Google Cloud project, create an OAuth client of type **Desktop app**, download its client-secret JSON, then run:

```sh
python scripts/authorize_youtube.py --client-secrets client_secret.json
```

Complete the browser consent flow with the Google account that owns the upload channel. Save the resulting `token.json` securely; it grants upload and read access to that channel. Never commit either credential file.

For unattended runs, configure the OAuth consent screen for production; refresh tokens for apps left in testing mode can expire after seven days. YouTube may also restrict uploads from unaudited API projects to private visibility.

## Run daily on GitHub

The workflow in `.github/workflows/daily-news.yml` runs daily at 03:30 UTC (09:00 India Standard Time) and can also be started manually from the Actions tab. Add the three credential values above as **repository Actions secrets**. Add `TARGET_LANGUAGES`, `YOUTUBE_PRIVACY_STATUS`, and optionally `GEMINI_MODEL` and `GEMINI_IMAGE_MODEL` as **Actions variables**. Keep the privacy status `private` until you have reviewed test uploads.

GitHub-hosted runners are ephemeral and need these secrets on every run. The workflow fails with an error if a source list, captions, credentials, rendering tool, or API call is unavailable. It checks the channel's latest 50 uploads for a source/language marker to avoid posting the same source set again.

## Copyright and accuracy

The generator uses captions as reference data and asks Gemini to produce original wording, but that does not itself grant rights to source material or make a report independently verified. Generated scripts or images can still contain errors or be too similar to a source. Review each private upload, verify its claims against primary sources, and follow applicable copyright, attribution, election/news, AI-disclosure, and YouTube policies before publication. The generated illustrations, rendered cards, and synthetic narration are new; no source logos, clips, or audio are embedded.

# MEDIAIQ AI

Privacy-first media analysis MVP. Development only; not deployed or production-ready.

## Scope
- Analyze user-provided image, audio, and video files they own or have permission to process.
- Extract OCR text from images/video frames and transcribe audio/video into a structured report.
- No scraping, login bypass, or third-party social-platform downloading.
- Local-first processing; no paid AI API is required for core extraction.

## Planned stack
Python, FastAPI, FFmpeg, Tesseract OCR, faster-whisper, and a responsive HTML/CSS/JavaScript interface.

## Run locally
Create a virtual environment, install `requirements.txt`, then run `uvicorn app:app --reload`. Open `http://127.0.0.1:8000`.

See `SECURITY.md` and `RESEARCH_NOTES.md` before processing sensitive media.

## Project status
This is an MVP under development. No production deployment or public launch is authorized. Real OCR/transcription quality, load handling, and security hardening must be validated before public use.
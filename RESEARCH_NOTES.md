# MEDIAIQ AI — research and implementation notes

## Architecture
- FastAPI handles upload validation and analysis requests.
- Pillow + Tesseract provide image/frame OCR.
- FFmpeg samples video frames (at most 12, one per 10 seconds).
- faster-whisper performs local CPU transcription.
- Plain HTML/CSS/JavaScript provides the mobile-friendly interface.

## Cost approach
The core design does not call a paid hosted AI API. Local model downloads and CPU/RAM usage are still real costs in bandwidth, storage and device/server resources. A small serverless edge runtime is not appropriate for long-running FFmpeg or Whisper jobs.

## Boundaries
- The app analyses media uploaded by the user; it does not fetch Instagram, TikTok, YouTube or arbitrary URLs.
- No claim of truth verification, identity recognition, copyright clearance or forensic authenticity is made.
- Optional LLM interpretation is deliberately not enabled in this MVP; add providers only after privacy, terms, licensing and cost review.

## Known gaps before production
1. Validate actual file signatures, not only filename extensions.
2. Add authentication, CSRF protection, quotas and request rate limiting.
3. Run FFmpeg/Whisper in isolated background workers with CPU, memory and time limits.
4. Add robust error reporting, progress updates and structured logging.
5. Add deployment-specific retention controls and security review.
6. Test with representative real media, large files, malformed files and mobile browsers.

## Test coverage
Automated tests currently cover health, homepage, unsupported extension rejection and empty-file rejection. They do not validate OCR accuracy, transcription accuracy, video extraction or production security.

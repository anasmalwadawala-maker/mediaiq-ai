# MEDIAIQ AI — Cloudflare Workers AI Whisper Prototype

**Status: experimental source only. Not deployed. Not connected to Pages. No secrets configured.**

## Scope

This isolated Worker prototype tests one task only: audio transcription through
`@cf/openai/whisper-large-v3-turbo`. It does not replace the existing FastAPI
pipeline, process video, perform OCR, or provide production-ready public access.

## Safety controls in this prototype

- Only `POST /api/transcribe` is handled.
- Requires an encrypted `BETA_API_TOKEN` Worker secret; fails closed if absent.
- Checks an exact `ALLOWED_ORIGIN` for browser CORS.
- Accepts a small allowlist of audio MIME types.
- Enforces an 8 MiB file limit after multipart parsing and checks Content-Length early.
- Returns `Cache-Control: no-store`.
- Does not log or return uploaded audio or provider error details.
- Does not persist audio or transcripts.
- Does not configure a production route, Pages project, DNS, or deployment.

The Content-Length check is only an early rejection. The Worker still parses
multipart data before checking the actual File size; production hardening must
include a tested streaming/body-size strategy and edge limits.

## Local setup (not yet executed)

1. Install Wrangler in a local development environment.
2. Bind Workers AI using the included `wrangler.toml`.
3. Set an encrypted `BETA_API_TOKEN` secret locally.
4. Set `ALLOWED_ORIGIN` to the local frontend origin.
5. Run Wrangler locally and send a short, non-sensitive audio sample.

Do not put tokens in Git, browser JavaScript, query strings, or committed config.

## API contract

Send multipart form data to `POST /api/transcribe`:

- Header: `X-Beta-Token: <local secret>`
- Field: `audio` containing an audio file.

Successful response includes `model`, `transcript`, and optional detected
language metadata. Treat model language metadata as provisional until verified
against actual inference responses.

## Required tests before integration

- Missing/invalid token returns 401; missing configured secret returns 503.
- Wrong browser origin is rejected; allowed origin receives CORS headers.
- Wrong method/path returns 405/404.
- Missing file, empty file, unsupported MIME type and oversized body are rejected.
- A valid short audio sample returns a non-empty transcript.
- Test Hindi, Urdu, English, Hinglish and Roman Urdu separately.
- Compare outputs against a human-checked reference transcript using normalized
  same-script WER. Measure transliteration separately; do not conflate WER with
  Romanization quality.
- Verify model limits, per-minute/neurons consumption and daily free quota from
  the live Cloudflare dashboard before any repeated inference.
- Verify error behavior when the free daily allocation is exhausted.
- Test Android browser uploads and shared mobile-network behavior.

## Known limitations

- This is a transcription-only proof of concept.
- The 8 MiB limit is deliberately conservative and may exclude longer audio.
- Byte-array conversion can increase memory use. Benchmark before raising limits.
- The code does not yet implement distributed quotas, abuse throttling, job
  polling, result expiry, or a privacy-consent UI.
- No actual model inference or test suite has been run from this branch yet.

## Approval boundary

Do not deploy, publish, connect a production Pages project, create DNS/routes,
activate ads, or incur paid usage without separate explicit approval.

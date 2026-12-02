# Security notes

- This MVP is intended for local/private development only. Do not expose it publicly as-is.
- Uploads are restricted by filename extension and a configurable byte limit, and basic image/container signatures are checked. This is not malware scanning, full file-format validation, or sandboxing; those remain production requirements.
- Run only behind authenticated access. Add authentication, CSRF protections, rate limits, quotas, isolated job workers, HTTPS, audit logging and retention controls before any public deployment.
- Never commit API keys, credentials, private media or user data.
- Uploaded files are written to a temporary directory and removed when the request ends. Temporary deletion is not a guarantee of secure erasure on every filesystem.
- FFmpeg and OCR/transcription dependencies process untrusted binary media; keep them patched and execute with least privilege and resource limits.
- Do not use this tool to bypass platform access controls, download content without permission, or analyse media without appropriate rights/consent.


## Request-abuse guardrails
- Website research currently has a process-local limit of five requests per client IP per 60-second window and rejects overlong URL input.
- This in-memory limiter is a development guardrail only. It is not shared across multiple workers/instances and can be reset on restart; production requires an edge or shared-store rate limiter, plus authentication/quotas.


## Media processing guardrails
- Image uploads have a configurable pixel-count ceiling (default 40 million pixels) before OCR.
- Audio/video uploads must pass a bounded `ffprobe` duration check; the default maximum duration is 900 seconds (15 minutes). The probe has a configurable timeout and fails closed if unavailable or unable to determine a finite duration.
- FFmpeg frame extraction has a configurable subprocess timeout (default 120 seconds).
- Whisper transcription is configured for CPU execution with a reduced beam size, two CPU threads and one worker per model instance.
- These limits reduce some resource-exhaustion risks but do not replace isolated workers, container/cgroup limits, concurrency controls, request-body streaming limits, malware scanning or authenticated access. Do not expose this MVP publicly.


## Upload and concurrency guardrails
- Upload bytes are copied from FastAPI's UploadFile into a temporary file in bounded 1 MiB chunks, with the configured byte limit enforced during the copy. Starlette may already have spooled multipart request data before the endpoint runs, so this does not eliminate all upload buffering; configure request-body limits at the reverse proxy/server too.
- Image validation reads the temporary file directly; non-image media signatures are checked from a short header rather than loading the full upload into application memory.
- Media analysis uses a process-local bounded semaphore (default one concurrent analysis, configurable with MAX_CONCURRENT_ANALYSES) and returns HTTP 503 with Retry-After when busy. This limit is per process, not shared across replicas, and is not a substitute for a dedicated isolated worker/job system.
- A Python thread/process running transcription is not safely terminated by an ordinary request timeout. Production should move FFmpeg/Whisper work into isolated worker processes or containers with hard CPU, memory, wall-clock and disk quotas.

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
- The API also rejects media requests whose declared Content-Length exceeds MAX_REQUEST_BODY_BYTES before FastAPI parses the multipart upload. This is defense in depth only: requests without a Content-Length (including chunked transfer) still require a hard body-size cap at the ASGI server or reverse proxy. Do not expose the service publicly until that edge/server limit is configured and tested.
- Image validation reads the temporary file directly; non-image media signatures are checked from a short header rather than loading the full upload into application memory.
- Media analysis uses a process-local bounded semaphore (default one concurrent analysis, configurable with MAX_CONCURRENT_ANALYSES) and returns HTTP 503 with Retry-After when busy. This limit is per process, not shared across replicas, and is not a substitute for a dedicated isolated worker/job system.
- A Python thread/process running transcription is not safely terminated by an ordinary request timeout. Production should move FFmpeg/Whisper work into isolated worker processes or containers with hard CPU, memory, wall-clock and disk quotas.


## Isolated worker implementation (development)
- Image OCR and audio/video transcription/frame extraction now run in a separate Python worker process launched with a fixed argument list and server-generated temporary paths.
- The API enforces a configurable worker wall-clock timeout (default 240 seconds); timeout handling kills the worker process group and waits for it to exit.
- On POSIX systems, the worker applies CPU-time, address-space, output-file-size and open-file descriptor limits before importing Pillow, Tesseract or faster-whisper. Defaults are configurable with WORKER_CPU_SECONDS, WORKER_MEMORY_BYTES and WORKER_FILE_BYTES.
- The worker currently requires POSIX resource limits. It is not a complete sandbox: network isolation, a dedicated non-root OS identity, container/cgroup enforcement, filesystem mount restrictions, shared admission control and production integration testing remain required.
- The worker uses a 6 GiB default virtual-address-space ceiling; actual compatibility with faster-whisper/CTranslate2 and deployment memory limits must be validated in the target runtime. Do not treat this as a verified production memory budget.

## Isolated worker implementation (development)
- Image OCR and audio/video transcription/frame extraction run in a separate Python worker process launched with a fixed argument list and server-generated temporary paths.
- The API enforces a configurable worker wall-clock timeout (default 240 seconds); timeout handling kills the worker process group and waits for it to exit.
- On POSIX systems, the worker applies CPU-time, address-space, output-file-size and open-file descriptor limits before importing Pillow, Tesseract or faster-whisper. Defaults are configurable with WORKER_CPU_SECONDS, WORKER_MEMORY_BYTES and WORKER_FILE_BYTES.
- The worker receives a restricted environment allowlist rather than inheriting arbitrary application environment variables. Returned OCR/transcript fields are truncated, and the API rejects worker output larger than 256 KiB.
- The worker currently requires POSIX resource limits. It is not a complete sandbox: network isolation, a dedicated non-root OS identity, container/cgroup enforcement, filesystem mount restrictions, shared admission control and production integration testing remain required.
- The default virtual-address-space ceiling is 6 GiB; actual compatibility with faster-whisper/CTranslate2 and target deployment memory limits must be validated. Do not treat this as a verified production memory budget.


## ffprobe helper isolation (development)
- Media duration probing now runs in a separate Python child process instead of executing ffprobe directly inside the API process.
- The helper applies POSIX CPU-time (5-second soft / 6-second hard), address-space (512 MiB), output-file-size (1 MiB) and open-file (32) limits before launching ffprobe. The parent retains its configurable wall-clock timeout.
- The helper passes only a minimal environment (PATH, locale, and an optional administrator-configured FFPROBE_PATH) and keeps the local-file protocol restriction.
- This is process separation plus resource limiting, not an OS security sandbox. The helper still runs under the same OS identity and can access files permitted to that identity. Network namespace isolation, non-root identity, restricted mounts and container/cgroup controls remain required before public deployment.

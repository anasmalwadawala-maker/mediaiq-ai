# Media worker isolation plan

## Current state
The current API performs OCR, Whisper transcription, FFmpeg probing and frame extraction inside the web application process. It has upload-size, media-duration and subprocess time limits, plus a process-local semaphore (default one concurrent analysis). These controls reduce risk but do not isolate CPU/memory use or safely terminate Python transcription work.

## Recommended next architecture
Use a dedicated one-job-at-a-time worker process initially. Keep FastAPI responsible for request validation, bounded upload staging, job admission and response formatting. The worker receives only a server-generated temporary file path and constrained job description; it must never accept an arbitrary filesystem path from the client.
1. Create a private per-job temporary directory with restrictive permissions and a generated job identifier.
2. Launch a separate worker executable using an argument list (never a shell command); pass only the staged file path, media kind and output location.
3. Apply worker-side OS resource limits before loading Pillow, FFmpeg or faster-whisper: CPU time and wall-clock timeout; memory ceiling; file-size and open-file limits; process-count limit where supported.
4. Run with a non-root account, no network access, read-only application files and write access only to that job directory.
5. Keep FFmpeg subprocess timeouts and cap extracted frame count and dimensions.
6. On timeout, terminate the worker process group, wait briefly, then force-kill and reap it. Delete the job directory in a finally/cleanup path.
7. Return bounded structured JSON; never return raw stack traces, local paths or tool stderr to clients.
8. Keep the admission semaphore in the API as an early queue/busy guard. A future multi-worker queue must use shared admission control rather than this process-local lock.
9. Add integration tests for worker success, invalid output, timeout termination, memory/CPU limit configuration, cleanup after failure and concurrent requests.
10. Run tests in the supported deployment OS/container image before enabling the worker path.

## Important platform notes
- POSIX resource limits are not portable to Windows and some limits differ between Linux distributions. The worker should detect unsupported limits and fail closed for public deployment.
- A subprocess timeout alone is not a memory limit. Container/cgroup limits are preferred for production.
- Network isolation must be enforced by the container/runtime, not merely by application code.
- A separate process is not automatically a secure sandbox. It still needs least privilege, patched dependencies, no credentials, filesystem restrictions and runtime resource limits.

## Rollout gates
- Keep the current in-process implementation as the development baseline until worker integration tests pass.
- Do not expose a public endpoint or deploy this MVP until worker isolation, authentication, shared rate limiting, reverse-proxy body limits, malware policy, retention controls and operational monitoring are implemented and reviewed.
- This plan is architecture guidance, not evidence that worker isolation is implemented or security-certified.

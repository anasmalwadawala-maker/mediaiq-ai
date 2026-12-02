# MEDIAIQ AI rootless media-worker proof of concept

This is an isolated development experiment. It does not replace the API's current worker path and is not a production deployment.

## What it does

- Builds a small image containing Python, FFmpeg, Tesseract, Pillow and the existing worker code.
- Runs the worker as UID/GID 65532, not as container root.
- Requires rootless Podman; the runner refuses Docker and any runtime not confirmed rootless.
- Disables container networking and makes the image filesystem read-only.
- Mounts the input file read-only and a dedicated temporary output directory separately.
- Drops Linux capabilities, enables no-new-privileges, and applies process, memory, CPU and temporary-filesystem limits.
- Keeps the existing Python POSIX resource limits active inside the container.
- Includes adversarial checks for read-only input, read-only root filesystem, unmounted host paths, blocked outbound networking and writable output.

The image intentionally does not install faster-whisper or download model weights. Image OCR and FFmpeg frame extraction can be tested without a model download. The audio/video transcription path is not validated by this proof of concept.

## Build

From the repository root, using a preconfigured rootless runtime:

```bash
podman build -f sandbox/Dockerfile -t mediaiq-worker:poc .
```

## Run a local image OCR test

Create a local PNG with readable text, then run:

```bash
MEDIAIQ_CONTAINER_RUNTIME=podman bash scripts/run_worker_sandbox.sh image ./sample.png ./sandbox-output
```

The runner uses `podman unshare chown` to grant the container UID access to the output directory, then restores the original host ownership when it exits.

The runner checks that Podman reports rootless mode before launching. The CI attack-test script verifies that input and root filesystems reject writes, unmounted host paths are not visible, outbound connections fail, and the explicit output mount remains writable. A separate CI check inspects cgroup memory, CPU and PID limits. The test makes one deliberately blocked outbound connection attempt to confirm network isolation; no successful connection or platform/API access is intended.

## Limits and caveats

- This is a proof of concept, not a claim that the entire MEDIAIQ application is sandboxed.
- Rootless containers reduce host privilege exposure but do not eliminate kernel/runtime vulnerabilities or all host data exposure.
- Bind-mounted output is made writable for the unprivileged container UID. Use only a newly-created, disposable output directory.
- Runtime support for cgroup memory/CPU/PID limits depends on the host's cgroup configuration. A successful container start alone does not prove every limit was enforced; inspect runtime configuration and test limits on the target host.
- The existing API does not launch this container yet. No production path has been changed.
- The container has no network, so it cannot download Whisper weights. Pre-cached model support is deliberately outside this OCR/frame-extraction test.
- Do not mount the Docker/Podman socket, home directory, credentials, application secrets or broad host directories.
- Only process media you own or have permission to analyze. Do not bypass platform access controls.

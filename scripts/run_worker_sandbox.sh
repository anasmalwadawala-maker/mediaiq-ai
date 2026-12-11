#!/usr/bin/env bash
set -euo pipefail

# Podman-only runner for an already-built local image.
# It never builds, pushes, publishes, or deploys an image.
runtime="${MEDIAIQ_CONTAINER_RUNTIME:-podman}"
image="${MEDIAIQ_SANDBOX_IMAGE:-mediaiq-worker:poc}"
kind="${1:-}"
source_arg="${2:-}"
output_arg="${3:-}"

if [[ "$kind" != "image" && "$kind" != "audio" && "$kind" != "video" ]]; then
  echo "Usage: $0 <image|audio|video> <local-media-file> <output-directory>" >&2
  exit 2
fi
if [[ -z "$source_arg" || -z "$output_arg" || ! -f "$source_arg" || ! -r "$source_arg" ]]; then
  echo "A readable local media file and output directory are required." >&2
  exit 2
fi
if [[ "$source_arg$output_arg" == *","* || "$source_arg$output_arg" == *$'\n'* ]]; then
  echo "Paths containing commas or newlines are not supported." >&2
  exit 2
fi
if [[ "$runtime" != "podman" ]] || ! command -v podman >/dev/null 2>&1; then
  echo "This proof of concept requires Podman." >&2
  exit 2
fi

rootless="$(podman info --format '{{.Host.Security.Rootless}}')"
if [[ "$rootless" != "true" ]]; then
  echo "Refusing to run: Podman is not confirmed rootless." >&2
  exit 3
fi

source_file="$(cd "$(dirname "$source_arg")" && pwd)/$(basename "$source_arg")"
mkdir -p "$output_arg"
output_dir="$(cd "$output_arg" && pwd)"
if [[ -n "$(find "$output_dir" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
  echo "Output directory must be empty and disposable." >&2
  exit 2
fi

# Map container UID 65532 to the corresponding subordinate host UID;
# avoid making the host output directory world-writable.
chmod 0700 "$output_dir"
podman unshare chown 65532:65532 "$output_dir"
# UID 0 inside the rootless user namespace maps back to the invoking host user.
trap 'podman unshare chown 0:0 "$output_dir" 2>/dev/null || true' EXIT

podman run --rm \
  --network none \
  --read-only \
  --user 65532:65532 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 1g \
  --cpus 1 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --mount "type=bind,source=$source_file,target=/input/media,ro" \
  --mount "type=bind,source=$output_dir,target=/output,rw" \
  --env WORKER_CPU_SECONDS=30 \
  --env WORKER_MEMORY_BYTES=805306368 \
  --env WORKER_FILE_BYTES=67108864 \
  --env FFMPEG_TIMEOUT_SECONDS=15 \
  "$image" --kind "$kind" --source /input/media --output-dir /output

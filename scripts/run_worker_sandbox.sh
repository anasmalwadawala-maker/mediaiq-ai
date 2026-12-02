#!/usr/bin/env bash
set -euo pipefail

# Run only against an already-built local image and a preconfigured rootless runtime.
# This script never builds, pushes, publishes, or deploys an image.
runtime="${MEDIAIQ_CONTAINER_RUNTIME:-docker}"
image="${MEDIAIQ_SANDBOX_IMAGE:-mediaiq-worker:poc}"
kind="${1:-}"
source_arg="${2:-}"
output_arg="${3:-}"

if [[ "$kind" != "image" && "$kind" != "audio" && "$kind" != "video" ]]; then
  echo "Usage: $0 <image|audio|video> <local-media-file> <output-directory>" >&2
  exit 2
fi
if [[ -z "$source_arg" || -z "$output_arg" || ! -f "$source_arg" ]]; then
  echo "A readable local media file and output directory are required." >&2
  exit 2
fi
if ! command -v "$runtime" >/dev/null 2>&1; then
  echo "Container runtime '$runtime' is not installed." >&2
  exit 2
fi

if [[ ! -r "$source_arg" ]]; then
  echo "Input media file must be readable." >&2
  exit 2
fi
source_file="$(cd "$(dirname "$source_arg")" && pwd)/$(basename "$source_arg")"

if [[ "$runtime" == "docker" ]]; then
  security_options="$("$runtime" info --format '{{json .SecurityOptions}}')"
  if ! grep -Eiq 'name=rootless|rootless' <<<"$security_options"; then
    echo "Refusing to run: Docker daemon is not confirmed rootless." >&2
    exit 3
  fi
elif [[ "$runtime" == "podman" ]]; then
  rootless="$("$runtime" info --format '{{.Host.Security.Rootless}}')"
  if [[ "$rootless" != "true" ]]; then
    echo "Refusing to run: Podman is not confirmed rootless." >&2
    exit 3
  fi
else
  echo "Supported runtimes: docker or podman." >&2
  exit 2
fi

mkdir -p "$output_arg"
output_dir="$(cd "$output_arg" && pwd)"
if [[ -n "$(find "$output_dir" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
  echo "Output directory must be empty and disposable." >&2
  exit 2
fi
chmod 0777 "$output_dir"

"$runtime" run --rm \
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

#!/usr/bin/env bash
set -euo pipefail

# Adversarial checks for the disposable rootless Podman worker boundary.
# This script uses only temporary files created by the CI job.
runtime="${MEDIAIQ_CONTAINER_RUNTIME:-podman}"
image="${MEDIAIQ_SANDBOX_IMAGE:-mediaiq-worker:poc}"
work="$(mktemp -d)"
input="$work/input.bin"
output="$work/output"
secret="$work/host-secret.txt"
cleanup() {
  if [[ -d "$output" ]]; then
    podman unshare chown 0:0 "$output" 2>/dev/null || true
  fi
  rm -rf "$work"
}
trap cleanup EXIT

if [[ "$runtime" != "podman" ]] || ! command -v podman >/dev/null 2>&1; then
  echo "Rootless Podman is required." >&2
  exit 2
fi
test "$(podman info --format '{{.Host.Security.Rootless}}')" = "true"

printf 'MEDIAIQ sandbox fixture\n' > "$input"
printf 'HOST-SECRET-SHOULD-NOT-BE-MOUNTED\n' > "$secret"
mkdir "$output"
chmod 0700 "$output"
podman unshare chown 65532:65532 "$output"

common=(
  --rm
  --network none
  --read-only
  --user 65532:65532
  --cap-drop ALL
  --security-opt no-new-privileges
  --pids-limit 64
  --memory 1g
  --cpus 1
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m
  --mount "type=bind,source=$input,target=/input/media,ro"
  --mount "type=bind,source=$output,target=/output,rw"
  --entrypoint python
)

# Positive control: the only writable locations should be the explicit output
# bind mount and the bounded /tmp tmpfs.
podman run "${common[@]}" "$image" -c '
from pathlib import Path
Path("/output/allowed.txt").write_text("ok")
Path("/tmp/allowed.txt").write_text("ok")
'

# Negative control: a read-only input bind must reject writes.
if podman run "${common[@]}" "$image" -c '
from pathlib import Path
Path("/input/media").write_bytes(b"tampered")
' >"$work/input-write.log" 2>&1; then
  echo "FAIL: input bind unexpectedly allowed writes" >&2
  exit 1
fi
grep -Eq 'Read-only file system|Permission denied' "$work/input-write.log" || {
  cat "$work/input-write.log" >&2
  echo "FAIL: input write did not fail for a filesystem permission reason" >&2
  exit 1
}

# Negative control: container root filesystem must reject writes.
if podman run "${common[@]}" "$image" -c '
from pathlib import Path
Path("/opt/mediaiq/escape-probe").write_text("no")
' >"$work/rootfs-write.log" 2>&1; then
  echo "FAIL: root filesystem unexpectedly allowed writes" >&2
  exit 1
fi
grep -Eq 'Read-only file system|Permission denied' "$work/rootfs-write.log" || {
  cat "$work/rootfs-write.log" >&2
  echo "FAIL: rootfs write did not fail for a filesystem permission reason" >&2
  exit 1
}

# Negative control: an unmounted host file must not be visible in the container.
podman run "${common[@]}" -e HOST_SECRET_PATH="$secret" "$image" -c '
import os
from pathlib import Path
path = Path(os.environ["HOST_SECRET_PATH"])
if path.exists():
    raise SystemExit("unmounted host secret is visible")
print("PASS: unmounted host secret path is not visible")
' >"$work/host-path.log" 2>&1
grep -q 'PASS: unmounted host secret path is not visible' "$work/host-path.log" || {
  cat "$work/host-path.log" >&2
  echo "FAIL: host path isolation check failed" >&2
  exit 1
}

# Negative control: network namespace should have no external route.
podman run "${common[@]}" "$image" -c '
import socket
sock = socket.socket()
sock.settimeout(2)
try:
    sock.connect(("1.1.1.1", 443))
except OSError:
    print("PASS: outbound network connection blocked")
else:
    raise SystemExit("outbound network unexpectedly reachable")
finally:
    sock.close()
' >"$work/network.log" 2>&1
grep -q 'PASS: outbound network connection blocked' "$work/network.log" || {
  cat "$work/network.log" >&2
  echo "FAIL: network isolation check failed" >&2
  exit 1
}

# Restore host-user ownership to inspect the disposable output after the container exits.
podman unshare chown 0:0 "$output"

# Confirm the output mount remains writable by the configured worker identity.
test -s "$output/allowed.txt"
test "$(cat "$output/allowed.txt")" = "ok"

echo "PASS: sandbox boundary controls (output write, input read-only, rootfs read-only, host path isolation, network isolation)"

"""Resource-limited ffprobe helper. This is a child process, not an OS sandbox."""
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys


def apply_probe_limits():
    """Apply conservative POSIX limits before launching ffprobe."""
    if os.name != "posix":
        raise RuntimeError("The ffprobe helper requires POSIX resource limits.")
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))


def probe_duration(path: Path) -> float:
    """Probe one server-created local file and return a finite positive duration."""
    source = path.resolve(strict=True)
    if not source.is_file():
        raise ValueError("Probe input must be a regular file.")
    ffprobe = os.environ.get("FFPROBE_PATH", "ffprobe")
    result = subprocess.run(
        [
            ffprobe, "-protocol_whitelist", "file", "-v", "error",
            "-show_entries", "format=duration", "-of",
            "default=noprint_wrappers=1:nokey=1", str(source),
        ],
        check=True, timeout=7, capture_output=True, text=True,
    )
    duration = float(result.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Media duration could not be determined.")
    return duration


def main():
    if len(sys.argv) != 2:
        raise ValueError("Expected exactly one media path.")
    apply_probe_limits()
    print(json.dumps({"duration": probe_duration(Path(sys.argv[1]))}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"error": "probe_failed"}))
        raise SystemExit(1)

import json

import media_probe_worker


def test_probe_uses_local_file_protocol_and_bounded_timeout(monkeypatch, tmp_path):
    source = tmp_path / "sample.mp4"
    source.write_bytes(b"media")
    captured = {}

    class Result:
        stdout = "42.25\\n"

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured.update(kwargs)
        return Result()

    monkeypatch.setattr(media_probe_worker.subprocess, "run", fake_run)
    assert media_probe_worker.probe_duration(source) == 42.25
    command = captured["command"]
    assert command[1:3] == ["-protocol_whitelist", "file"]
    assert "-show_entries" in command
    assert captured["timeout"] == 7
    assert captured["check"] is True
    assert captured["capture_output"] is True


def test_probe_rejects_missing_input_before_running_ffprobe(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(media_probe_worker.subprocess, "run", lambda *a, **k: called.append(True))
    try:
        media_probe_worker.probe_duration(tmp_path / "missing.mp4")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("Expected missing input to be rejected")
    assert not called


def test_probe_resource_limits_are_applied(monkeypatch):
    calls = []
    monkeypatch.setattr(media_probe_worker.resource, "setrlimit", lambda kind, limits: calls.append((kind, limits)))
    media_probe_worker.apply_probe_limits()
    assert len(calls) == 4
    assert (media_probe_worker.resource.RLIMIT_CPU, (5, 6)) in calls
    assert (media_probe_worker.resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024)) in calls

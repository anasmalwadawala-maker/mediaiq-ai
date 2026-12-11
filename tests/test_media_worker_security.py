from pathlib import Path

import media_worker


def test_video_ffmpeg_command_uses_local_file_protocol_only(monkeypatch, tmp_path):
    captured = {}

    monkeypatch.setattr(
        media_worker,
        "transcribe_audio_with_metadata",
        lambda source: {"transcript": "sample transcript", "language": "en"},
    )

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured.update(kwargs)
        return None

    monkeypatch.setattr(media_worker.subprocess, "run", fake_run)
    result = media_worker.run("video", tmp_path / "clip.mp4", tmp_path)

    command = captured["command"]
    index = command.index("-protocol_whitelist")
    assert command[index + 1] == "file"
    assert "-i" in command
    assert captured["timeout"] == 120
    assert result["transcript"] == "sample transcript"
    assert result["video_frames_sampled"] == 0


def test_video_ffmpeg_command_keeps_input_and_output_in_worker_directory(monkeypatch, tmp_path):
    captured = {}
    monkeypatch.setattr(
        media_worker,
        "transcribe_audio_with_metadata",
        lambda source: {"transcript": "", "language": "en"},
    )

    def fake_run(command, **kwargs):
        captured["command"] = command

    monkeypatch.setattr(media_worker.subprocess, "run", fake_run)
    media_worker.run("video", tmp_path / "upload.mp4", tmp_path)

    command = captured["command"]
    assert str(tmp_path / "upload.mp4") in command
    assert str(tmp_path / "frame-%02d.jpg") == command[-1]

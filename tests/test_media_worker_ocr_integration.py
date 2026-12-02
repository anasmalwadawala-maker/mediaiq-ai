"""Integration tests using real Pillow decoding and pytesseract subprocess handling."""
import struct
import zlib

import pytest
from PIL import Image, UnidentifiedImageError

import media_worker


def _png_chunk(kind, payload):
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def _write_png_header_only(path, width, height):
    # Pillow reads dimensions at Image.open(); pixel data remains lazy. This
    # fixture therefore tests the app's own pixel cap without allocating a
    # huge bitmap in the test runner.
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(b""))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(data)


def test_real_pillow_rejects_corrupt_image_before_tesseract(tmp_path, monkeypatch):
    path = tmp_path / "corrupt.png"
    path.write_bytes(b"not a PNG file")

    def unexpected_tesseract(*_args, **_kwargs):
        pytest.fail("Tesseract must not run for a corrupt image")

    import pytesseract
    monkeypatch.setattr(pytesseract, "image_to_string", unexpected_tesseract)

    with pytest.raises((UnidentifiedImageError, OSError)):
        media_worker.ocr_image(path)


def test_real_pillow_pixel_cap_rejects_oversized_png_before_tesseract(tmp_path, monkeypatch):
    path = tmp_path / "over-limit.png"
    _write_png_header_only(path, 8200, 5000)  # 41 million pixels

    def unexpected_tesseract(*_args, **_kwargs):
        pytest.fail("Tesseract must not run for an oversized image")

    import pytesseract
    monkeypatch.setattr(pytesseract, "image_to_string", unexpected_tesseract)

    with pytest.warns(Image.DecompressionBombWarning):
        with pytest.raises(ValueError, match="OCR safety limit"):
            media_worker.ocr_image(path)


@pytest.mark.skipif(__import__("os").name != "posix", reason="Uses a POSIX executable fixture")
def test_pytesseract_enforces_wall_clock_timeout_with_real_subprocess(tmp_path, monkeypatch):
    import os
    import pytesseract

    image_path = tmp_path / "valid.png"
    Image.new("RGB", (32, 32), "white").save(image_path)

    fake_tesseract = tmp_path / "slow-tesseract"
    fake_tesseract.write_text("#!/bin/sh\nsleep 3\n")
    fake_tesseract.chmod(0o755)

    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", str(fake_tesseract))
    monkeypatch.setattr(media_worker, "OCR_TIMEOUT_SECONDS", 1)

    with pytest.raises(RuntimeError, match="timeout"):
        media_worker.ocr_image(image_path)

import sys
import types

import pytest

import media_worker


class FakeImage:
    size = (640, 180)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def install_fakes(monkeypatch, image):
    calls = {}

    def fake_open(path):
        calls["path"] = path
        return image

    def fake_image_to_string(open_image, *, timeout):
        calls["image"] = open_image
        calls["timeout"] = timeout
        return "  MEDIAIQ  "

    pil_module = types.ModuleType("PIL")
    pil_module.Image = types.SimpleNamespace(open=fake_open)
    tesseract_module = types.ModuleType("pytesseract")
    tesseract_module.image_to_string = fake_image_to_string
    monkeypatch.setitem(sys.modules, "PIL", pil_module)
    monkeypatch.setitem(sys.modules, "pytesseract", tesseract_module)
    return calls


def test_ocr_image_sets_tesseract_wall_clock_timeout(monkeypatch, tmp_path):
    image_path = tmp_path / "fixture.png"
    image_path.write_bytes(b"fixture")
    image = FakeImage()
    calls = install_fakes(monkeypatch, image)

    assert media_worker.ocr_image(image_path) == "MEDIAIQ"
    assert calls["path"] == image_path
    assert calls["image"] is image
    assert calls["timeout"] == 20


def test_ocr_image_rejects_oversized_image_before_tesseract(monkeypatch, tmp_path):
    image_path = tmp_path / "oversized.png"
    image_path.write_bytes(b"fixture")

    class OversizedImage(FakeImage):
        size = (10_000, 5_000)

    calls = install_fakes(monkeypatch, OversizedImage())

    with pytest.raises(ValueError, match="OCR safety limit"):
        media_worker.ocr_image(image_path)

    assert "timeout" not in calls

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
        if isinstance(image, Exception):
            raise image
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
    return calls, tesseract_module


def test_ocr_image_sets_tesseract_wall_clock_timeout(monkeypatch, tmp_path):
    image_path = tmp_path / "fixture.png"
    image_path.write_bytes(b"fixture")
    image = FakeImage()
    calls, _ = install_fakes(monkeypatch, image)

    assert media_worker.ocr_image(image_path) == "MEDIAIQ"
    assert calls["path"] == image_path
    assert calls["image"] is image
    assert calls["timeout"] == 20


def test_ocr_image_rejects_oversized_image_before_tesseract(monkeypatch, tmp_path):
    image_path = tmp_path / "oversized.png"
    image_path.write_bytes(b"fixture")

    class OversizedImage(FakeImage):
        size = (10_000, 5_000)

    calls, _ = install_fakes(monkeypatch, OversizedImage())

    with pytest.raises(ValueError, match="OCR safety limit"):
        media_worker.ocr_image(image_path)

    assert "timeout" not in calls


@pytest.mark.parametrize("dimensions", [(0, 100), (100, 0), (-1, 100)])
def test_ocr_image_rejects_invalid_dimensions(monkeypatch, tmp_path, dimensions):
    image_path = tmp_path / "invalid-dimensions.png"
    image_path.write_bytes(b"fixture")

    class InvalidDimensionsImage(FakeImage):
        size = dimensions

    calls, _ = install_fakes(monkeypatch, InvalidDimensionsImage())

    with pytest.raises(ValueError, match="OCR safety limit"):
        media_worker.ocr_image(image_path)

    assert "timeout" not in calls


def test_ocr_image_fails_closed_for_corrupt_image(monkeypatch, tmp_path):
    image_path = tmp_path / "corrupt.png"
    image_path.write_bytes(b"not a real image")
    calls, _ = install_fakes(monkeypatch, OSError("cannot identify image file"))

    with pytest.raises(OSError, match="cannot identify image file"):
        media_worker.ocr_image(image_path)

    assert "timeout" not in calls


def test_ocr_image_propagates_tesseract_timeout(monkeypatch, tmp_path):
    image_path = tmp_path / "fixture.png"
    image_path.write_bytes(b"fixture")
    calls, tesseract_module = install_fakes(monkeypatch, FakeImage())

    class FakeTesseractTimeoutError(Exception):
        pass

    timeout_error = FakeTesseractTimeoutError("Tesseract timed out")

    def raise_timeout(_image, *, timeout):
        calls["timeout"] = timeout
        raise timeout_error

    tesseract_module.image_to_string = raise_timeout

    with pytest.raises(FakeTesseractTimeoutError, match="Tesseract timed out"):
        media_worker.ocr_image(image_path)

    assert calls["timeout"] == 20

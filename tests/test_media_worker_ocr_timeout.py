import sys
import types

import media_worker


def test_ocr_image_sets_tesseract_wall_clock_timeout(monkeypatch, tmp_path):
    image_path = tmp_path / "fixture.png"
    image_path.write_bytes(b"fixture")

    class FakeImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    calls = {}

    def fake_open(path):
        calls["path"] = path
        return FakeImage()

    def fake_image_to_string(image, *, timeout):
        calls["image"] = image
        calls["timeout"] = timeout
        return "  MEDIAIQ  "

    pil_module = types.ModuleType("PIL")
    pil_module.Image = types.SimpleNamespace(open=fake_open)
    tesseract_module = types.ModuleType("pytesseract")
    tesseract_module.image_to_string = fake_image_to_string
    monkeypatch.setitem(sys.modules, "PIL", pil_module)
    monkeypatch.setitem(sys.modules, "pytesseract", tesseract_module)

    assert media_worker.ocr_image(image_path) == "MEDIAIQ"
    assert calls["path"] == image_path
    assert calls["timeout"] == 20

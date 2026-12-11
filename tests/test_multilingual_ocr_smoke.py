"""Real Tesseract smoke tests using locally rendered Indic-script samples.

These verify that the configured language data can process script-bearing pixels.
They are smoke tests, not OCR accuracy benchmarks.
"""
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

import media_worker


@pytest.mark.parametrize(
    ("language", "font_name", "sample", "direction"),
    [
        ("hin", "NotoSansDevanagari-Regular.ttf", "नमस्ते दुनिया", "ltr"),
        ("guj", "NotoSansGujarati-Regular.ttf", "નમસ્તે દુનિયા", "ltr"),
        ("urd", "NotoNaskhArabic-Regular.ttf", "یہ ایک آزمائش ہے", "rtl"),
    ],
)
def test_real_tesseract_can_process_indic_script(
    language, font_name, sample, direction, tmp_path, monkeypatch
):
    font_path = Path("/usr/share/fonts/truetype/noto") / font_name
    if not font_path.is_file():
        pytest.skip(f"Test font unavailable: {font_name}")

    try:
        font = ImageFont.truetype(str(font_path), 82)
        image = Image.new("RGB", (1500, 240), "white")
        draw = ImageDraw.Draw(image)
        draw.text(
            (40, 55),
            sample,
            font=font,
            fill="black",
            direction=direction,
            language="ur" if language == "urd" else None,
        )
    except (ValueError, OSError) as exc:
        pytest.skip(f"Installed Pillow build cannot shape this script: {exc}")

    image_path = tmp_path / f"{language}-sample.png"
    image.save(image_path)
    monkeypatch.setenv("TESSERACT_LANGUAGES", language)

    recognized = media_worker.ocr_image(image_path)
    assert isinstance(recognized, str)
    normalized = " ".join(recognized.split())
    assert normalized == sample, (
        f"{language} OCR mismatch: expected {sample!r}, got {normalized!r}"
    )

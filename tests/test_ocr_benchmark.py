from pathlib import Path

import pytest

from ocr_benchmark import character_error_rate, edit_distance, normalized_text, safe_image_path


def test_edit_distance():
    assert edit_distance("કમળ", "કમળ") == 0
    assert edit_distance("cat", "cut") == 1


def test_character_error_rate():
    assert character_error_rate("ગુજરાતી લખાણ", "ગુજરાતી લખાણ") == 0
    assert character_error_rate("", "") == 0
    assert character_error_rate("abc", "axc") == pytest.approx(1 / 3)


def test_normalized_text():
    assert normalized_text("  ગુજરાતી\n  લખાણ ") == "ગુજરાતી લખાણ"


def test_safe_image_path_rejects_escape(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"fake")
    with pytest.raises(ValueError):
        safe_image_path(root, "../outside.png")


def test_safe_image_path_accepts_inside_image(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    image = root / "sample.png"
    image.write_bytes(b"not decoded by path validator")
    assert safe_image_path(root, "sample.png") == image.resolve()

"""Offline OCR benchmark harness; never downloads models or datasets."""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import time
from pathlib import Path

MAX_ROWS = 500
MAX_IMAGE_BYTES = 20 * 1024 * 1024
ALLOWED_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}


def edit_distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def normalized_text(value: str) -> str:
    return " ".join(value.strip().split())


def character_error_rate(reference: str, hypothesis: str) -> float:
    reference = normalized_text(reference)
    hypothesis = normalized_text(hypothesis)
    if not reference:
        return 0.0 if not hypothesis else 1.0
    return edit_distance(reference, hypothesis) / len(reference)


def safe_image_path(root: Path, relative: str) -> Path:
    base = root.resolve(strict=True)
    candidate = (base / relative).resolve(strict=True)
    if base not in candidate.parents or not candidate.is_file():
        raise ValueError("Manifest image path must resolve to a file inside the image directory.")
    if candidate.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ValueError("Unsupported image extension in manifest.")
    if candidate.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds the 20 MiB benchmark limit.")
    return candidate


def run_tesseract(image: Path, language: str, timeout: int = 30) -> tuple[str, float]:
    started = time.perf_counter()
    result = subprocess.run(
        ["tesseract", str(image), "stdout", "-l", language, "--psm", "7"],
        check=True, capture_output=True, text=True, timeout=timeout,
    )
    return normalized_text(result.stdout), time.perf_counter() - started


def run_benchmark(manifest: Path, image_root: Path, language: str) -> dict:
    if language not in {"guj", "eng", "hin", "urd"}:
        raise ValueError("Language must be one of: guj, eng, hin, urd.")
    rows = []
    with manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"image", "reference"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV must contain image and reference columns.")
        for row in reader:
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise ValueError("Benchmark is limited to 500 images per run.")
    if not rows:
        raise ValueError("Benchmark manifest contains no samples.")

    results = []
    for index, row in enumerate(rows, 1):
        image = safe_image_path(image_root, row["image"])
        hypothesis, seconds = run_tesseract(image, language)
        reference = normalized_text(row["reference"])
        results.append({
            "sample": index,
            "image": row["image"],
            "cer": character_error_rate(reference, hypothesis),
            "exact_match": hypothesis == reference,
            "empty_output": not hypothesis,
            "seconds": round(seconds, 4),
        })

    return {
        "engine": "tesseract",
        "language": language,
        "samples": len(results),
        "mean_cer": round(sum(x["cer"] for x in results) / len(results), 6),
        "exact_match_rate": round(sum(x["exact_match"] for x in results) / len(results), 6),
        "empty_output_rate": round(sum(x["empty_output"] for x in results) / len(results), 6),
        "mean_seconds_per_image": round(sum(x["seconds"] for x in results) / len(results), 4),
        "results": results,
        "limitations": [
            "This measures Tesseract only; Gujarati SVTR is not yet integrated or benchmarked.",
            "Results are meaningful only if references are verified and samples are held out by source.",
            "CPU, OS, Tesseract version and language-data versions should accompany published comparisons.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="CSV with image,reference columns")
    parser.add_argument("--images", type=Path, required=True, help="Directory containing benchmark images")
    parser.add_argument("--language", default="guj", choices=("guj", "eng", "hin", "urd"))
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.manifest, args.images, args.language), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

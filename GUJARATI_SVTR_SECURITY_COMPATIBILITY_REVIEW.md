# Gujarati SVTR model — pre-integration security and compatibility review

Review date: 2026-12-02
Model: https://huggingface.co/ftaxats/gujarati-ocr-svtr
Immutable repository revision inspected: 6202d148fa36e87739d7d85c4b6804f65c5a4a0c
MEDIAIQ branch: feat/huggingface-free-whisper-adapter

## Repository facts verified
- Public, ungated Hugging Face model repository at the inspected revision.
- Model metadata declares Apache-2.0 and Gujarati language.
- Repository metadata reports 9,159,918 bytes of storage.
- Files: README.md, gu_dict.txt, inference.yml, inference.json and inference.pdiparams.
- Recognition parameter file is approximately 9.16 MB; this is not the full runtime footprint.
- No Python source file is included in the model repository tree.
- No standalone LICENSE file is present in the listed tree. The Apache-2.0 metadata and README declaration are useful evidence, but legal review should verify the upstream licence and any PaddleOCR code/runtime terms before redistribution.

## Architecture and intended use
- SVTR-LCNet with MultiHead (CTC + SAR), according to the model card.
- Gujarati character dictionary includes vowel signs, conjunct-like character forms, punctuation and Gujarati digits.
- Expected recognition input is 3 x 48 x 384, with normalization to [-1, 1].
- Model card says it is intended for clean printed single-word Gujarati recognition; handwriting, complex layouts and low-quality scans are not recommended.
- The model card reports 88.8% training accuracy and normalized edit distance 0.977. These are author-reported training figures, not independent held-out test results.
- The README's example reports GPU setup and installs paddlepaddle-gpu; its sample code contains apparent formatting/incompleteness issues and is not suitable to copy directly into the service.

## Security and operational assessment
Status: NOT CLEARED FOR PRODUCTION; suitable only for a controlled offline evaluation after dependencies are reviewed.

1. Model artefacts are executable inference inputs. Treat inference.json and inference.pdiparams as untrusted until loaded only in a disposable sandbox with no secrets, restricted network, strict memory/CPU/time limits and pinned PaddlePaddle versions.
2. No repository Python source was supplied, so there is no custom Python source to audit here; however the Paddle runtime and model parser still require dependency and artefact review.
3. The example's GPU-only install and enable_use_gpu call conflict with the project's CPU-first / zero-cost requirement. Do not use that example unchanged.
4. The model is recognition-only. Full-page OCR also needs reliable Gujarati text detection, crop extraction, orientation correction and ordering. The README proposes PP-OCRv5 detection but does not establish a measured end-to-end pipeline.
5. The recognition model was trained for individual words. Do not assume it will accurately read full lines or paragraphs without line/word segmentation.
6. The README's stated 1248 FPS is GPU evaluation information and cannot be used as a CPU latency estimate.
7. The listed Apache-2.0 metadata should be confirmed against upstream project/licence provenance before redistribution. Keep model attribution and revision SHA in the model manifest.

## Compatibility checks required before any implementation
- Inspect the exact pinned PaddlePaddle CPU wheel, Python version support, platform support and transitive dependencies.
- Confirm inference.json input/output tensor names, dimensions, precision and predictor API compatibility with the selected Paddle release.
- Confirm that the parameter file and program config load successfully in a disposable CPU-only sandbox.
- Add an image pixel-count cap before decode; reject decompression bombs, malformed images, huge dimensions and unsupported formats.
- Limit per-request image count, pixel count, CPU time, memory, concurrency and temporary storage.
- Keep OCR in an isolated worker process, not in the web request process.
- Add a graceful fallback to Tesseract if the optional model cannot load.

## Benchmark plan
Use only licensed or user-provided images with ground-truth transcripts. Split by source/document so near-duplicate pages do not leak between tuning and test sets.

Test categories:
- Clean printed Gujarati single words (closest to the model's declared training task).
- Printed Gujarati lines and paragraphs with word/line detection.
- Gujarati numerals and punctuation.
- Different fonts, font sizes and scan resolutions.
- Blur, skew, compression and low contrast.
- Handwriting as an explicit out-of-scope/negative-control category, not a target for this model.

Compare Tesseract with Gujarati language data against SVTR recognition on identical crops. Measure CER, exact-word accuracy, empty-output rate, seconds per crop/page, peak RSS and model/runtime disk footprint. Report sample count and confidence intervals; do not compare author-reported training metrics to our held-out test results.

## Current decision
- Keep Tesseract as the production fallback.
- Gujarati SVTR is the first candidate for a small offline CPU compatibility experiment, not yet an approved production dependency.
- No model weights were downloaded, no inference was executed, and no benchmark result is claimed.
- No paid compute/API, production change, merge or public deployment was performed.
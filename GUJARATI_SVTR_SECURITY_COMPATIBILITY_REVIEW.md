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

## CPU runtime compatibility research addendum (2026-12-02)

### Official PaddlePaddle platform findings
- Current PaddlePaddle installation documentation lists Python 3.9–3.13 and 64-bit x86_64 as supported for the standard Linux desktop/server wheel; it explicitly says Linux ARM64 is not currently supported by that wheel. This matters because the hosted runner architecture must be confirmed before selecting a wheel.
- The official Linux install guide currently documents the CPU wheel command for PaddlePaddle 3.3.0. The PyPI release listing exposes a CPython 3.11 manylinux x86_64 wheel at approximately 194.8 MB. This is a substantial optional dependency and is not suitable for adding to the default application requirements without a measured need.
- Official inference API documentation describes loading a program file plus parameter file through `paddle.inference.Config`. However, the inspected Gujarati model's `inference.json` begins with a PIR program marker (`"magic":"pir"`) and version 4, rather than a demonstrated legacy `.pdmodel` pair. The exact compatibility path for this PIR export has not been confirmed against a specific Paddle CPU release.

### Model artefact inspection
- Re-listed the immutable model revision `6202d148fa36e87739d7d85c4b6804f65c5a4a0c`; the repository contains `inference.json` (165,038 bytes), `inference.pdiparams` (9,159,918 bytes), `inference.yml` (12,823 bytes), `gu_dict.txt` and README.
- Read the full `inference.yml`: it describes a recognition preprocessing path with BGR decode, resize to 3x48x384, padding, and CTC decoding using the Gujarati character dictionary. It does not provide a complete detector or page-layout pipeline.
- The PIR JSON is a large serialized program (165 KB); only its opening portion was inspected in this pass. No binary weights were downloaded or loaded.

### Decision after compatibility review
- **Do not integrate PaddlePaddle or SVTR into runtime requirements yet.** The documented CPU wheel is about 195 MB and architecture/PIR compatibility remains unproven. Keep Tesseract as the only active OCR backend.
- Next safe gate: in a disposable CI-only branch/job, confirm the runner architecture, install one exact pinned CPU wheel, run a minimal import/version/CPU predictor capability check, and then test whether this exact PIR export can be loaded. Do not download the model weights until the loader path and sandbox constraints are established. If PIR loading fails, stop rather than trying arbitrary versions.
- If the isolated compatibility check passes, add the model download as a separate opt-in evaluation step with a pinned revision and SHA-256 verification; do not add it to normal production startup.

### Sources consulted
- PaddlePaddle official installation guide: https://github.com/PaddlePaddle/docs/blob/develop/docs/install/index_en.rst
- PaddlePaddle official Linux pip guide: https://github.com/PaddlePaddle/docs/blob/develop/docs/install/pip/linux-pip_en.md
- Paddle Inference Python API model-loading reference: https://paddle-inference.readthedocs.io/en/master/api_reference/python_api_doc/Config/ModelConfig.html
- Hugging Face model revision: https://huggingface.co/ftaxats/gujarati-ocr-svtr/tree/6202d148fa36e87739d7d85c4b6804f65c5a4a0c

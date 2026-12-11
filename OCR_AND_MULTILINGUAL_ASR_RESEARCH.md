# MEDIAIQ AI — OCR and multilingual ASR research update

Date: 2026-12-02
Branch: feat/huggingface-free-whisper-adapter

## Executive result

Research only. No model weights were downloaded, no model inference was run, and no production code or dependencies were changed in this update.

## OCR comparison

### Existing baseline: Tesseract
- Already part of the current test workflow through the system package installation.
- Lightweight CPU OCR baseline.
- Requires language packs for target scripts; availability and quality must be tested per language.
- Keep as the fallback until a measured comparison proves a better option.

### PaddleOCR PP-OCRv5
- Model cards declare Apache-2.0.
- Strong general text detection candidates include PP-OCRv5 server/mobile detection models.
- Separate recognizers are script/language-specific. The repository surfaced English/Chinese, Devanagari and Arabic recognizers; do not treat one recognizer as universal.
- Devanagari mobile recognizer model card reports 84.96% full-line accuracy on its own evaluation.
- Arabic mobile recognizer model card reports 81.27% full-line accuracy on its own evaluation.
- These are model-card reported figures, not independent MEDIAIQ measurements.
- Mobile recognition model weights are small (about 7.8 MB Devanagari and 7.9 MB Arabic); this does not include runtime/dependencies or detection weights.
- Gujarati is not established by these PP-OCRv5 recognizer cards.

### Gujarati-specific candidate: ftaxats/gujarati-ocr-svtr
- Model card declares Apache-2.0 and language Gujarati.
- Recognition weights are about 9.2 MB; dictionary and inference configuration are also provided.
- PaddleOCR SVTR-LCNet architecture, 48x384 input.
- Model card reports 88.8% training accuracy and 0.977 normalized edit distance; the training accuracy is not a held-out independent test result.
- Model card explicitly says best for clean printed single-word Gujarati, not handwriting or complex full-page documents.
- Promising lightweight candidate for a controlled test, but requires proper detection/cropping and a representative held-out Gujarati set.

### Gujarati-specific candidate: umangchaudhari/gujarati-ocr
- Model card declares Apache-2.0.
- TrOCR / VisionEncoderDecoder architecture.
- Weights are approximately 1.34 GB; config specifies a large ViT encoder and 12-layer decoder.
- Model card claims 96.2% exact word accuracy and 1.35% CER on 10,090 scanned Gujarati word images. These figures are author-reported; test data and evaluation artifacts have not been independently inspected.
- Too large to select as the first low-cost CPU deployment candidate without measured memory/latency.

### Gujarati candidate: janmejaypandya/akshar-setu-gujarati-ocr
- Model card declares Apache-2.0 and says it is fine-tuned from bodhan-ai/indic-ocr.
- Repository is about 1.91 GB across revisions.
- README contains unfinished placeholders: framework/architecture details, dataset provenance and reproducible evaluation results are incomplete.
- Python inference files are present; partial source inspection found PIL image loading with Image.MAX_IMAGE_PIXELS = None, and a layout inference path defaulting to CUDA. This requires dedicated security/resource review before any execution.
- Not selected for integration.

## OCR decision

Keep Tesseract as the current fallback. For Gujarati, put ftaxats/gujarati-ocr-svtr first in the next isolated benchmark because its recognition weights are small and its inference configuration is inspectable. Test with a compatible text detector and compare against Tesseract with Gujarati language data. Do not claim superiority until CER/WER and latency are measured on the same held-out images.

PaddleOCR's general detection model and script-specific recognizers may be evaluated as optional modules, but avoid installing the full Paddle stack into the production worker until dependency size and CPU performance are measured.

## Multilingual ASR candidate review: SraVaani 1.0

Repository: https://huggingface.co/ARTPARK-IISc/SraVaani-1.0
- Model card declares MIT and lists Gujarati, Hindi and many other Indian languages; Urdu is explicitly not supported in this release.
- Model card describes a roughly 430M-parameter FastConformer hybrid TDT-CTC model, FP16 checkpoint around 900 MB.
- Repository metadata marks the model gated=auto; checkpoint access requires permission.
- Model card reports Gujarati average WER 19.0 and Hindi average WER 12.4 across listed evaluations. These are upstream reported results, not MEDIAIQ benchmarks.
- Model card demonstrates trust_remote_code=True.
- Custom Python files exist (configuration_sravaani.py, modeling_sravaani.py, processing_sravaani.py), but the connected source reader denied access to them. Therefore custom code has not been security-cleared.
- A community re-upload exists but contains about 7.18 GB across revisions and does not remove the upstream custom-code/access concerns.

Decision: research candidate only. Do not request gated access, download weights, run remote code or integrate until the source can be reviewed and access/licence conditions are confirmed.

## Recommended next test matrix

Use legally usable, held-out samples with verified transcripts / ground truth:
- OCR: printed Gujarati words and lines, full-page scans, low-resolution images, skewed/blurred examples; compare Tesseract, SVTR Gujarati, and (if feasible) Paddle detection + recognizer.
- ASR: English, Hindi and Gujarati first; Urdu only with a model that explicitly supports it. Compare faster-whisper baseline and candidate models only after source/access review.
- Metrics: OCR CER, word accuracy, ASR WER/CER, empty-output rate, seconds per input minute/page, peak RSS, model cache/download size.
- Record source, licence, split, revision SHA and sample count for every dataset.
- Never mix training examples into the evaluation split.

## Safety and release status

- No weights downloaded.
- No inference executed.
- No paid compute or paid APIs used.
- No production dependencies changed.
- No public deployment, merge or launch performed.
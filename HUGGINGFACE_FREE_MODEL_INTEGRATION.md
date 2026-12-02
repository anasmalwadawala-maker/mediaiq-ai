# Hugging Face free-model integration — Phase 1

## Implemented in this branch

- Added `transcription_backend.py`, a small adapter around the existing
  `faster-whisper` dependency.
- It uses local CPU inference with INT8 compute; no hosted inference endpoint,
  token, paid API, or GPU is required by the code path.
- Model selection is restricted to `tiny`, `base`, `small`, `medium`,
  and `large-v3`. The default remains `base` to preserve existing resource
  expectations.
- Language detection remains automatic.
- The adapter rejects arbitrary model IDs to avoid surprising downloads.
- Added mocked unit tests; tests do not download model weights or make network
  requests.

## Hugging Face model provenance

The faster-whisper project publishes CTranslate2 model weights on Hugging Face.
The inspected repositories include:

- `Systran/faster-whisper-base` — MIT metadata; public, ungated.
- `Systran/faster-whisper-small` — MIT metadata; public, ungated.

The model card and repository licence must be rechecked before redistribution.
This project downloads weights at runtime/cache time; it does not bundle them
into the source repository.

## Integration notes

The existing isolated worker already calls a local faster-whisper model. The
new adapter moves that responsibility into a separately testable module while
preserving the current default model and CPU settings. The worker should import
`transcribe_audio` from this adapter in the next integration step, followed by
a full regression run. No model is loaded during API startup.

## Not yet integrated / benchmarked

- IndicConformer (MIT model card, 600M parameters, 22 Indian languages):
  candidate for a later optional adapter. Its model card uses custom model code
  and additional NeMo/torchaudio dependencies; validate those dependencies,
  execution environment, memory use and quality before adding it.
- PaddleOCR v5: candidate to replace or complement Tesseract after a dependency,
  size, licence and accuracy benchmark.
- SmolVLM2: experimental video understanding candidate; not added to the
  runtime because its memory and compute requirements have not been measured.
- Social-platform URL ingestion: out of scope for this local-upload MVP. Only
  authorised user-provided media files and the existing restricted public
  website research flow are supported.

## Verification required

1. Run the repository's complete existing test suite plus
   `pytest -q tests/test_transcription_backend.py`.
2. Run a permitted short audio sample against `base` and `small`; record
   language, WER against a verified transcript, wall time, peak memory and
   model-cache size.
3. Do not claim quality or speed until measurements exist.
4. Keep all model downloads and inference local to the runtime. No paid
   Hugging Face compute or hosted inference is permitted without explicit
   approval.
5. Keep the app private/development-only. This branch must not be merged or
   deployed without a separate review and approval.

# Gujarati SVTR PIR and CPU Inference Follow-up

Date: 2026-12-02

## Scope and decision

Research-only note for `research/gujarati-svtr-cpu-compat`. No model weights were downloaded or executed. Do not add PaddlePaddle to runtime requirements, activate SVTR in production, or change the Tesseract fallback on the basis of this note.

## Confirmed application CI

GitHub Actions run #246 completed successfully. The existing application job installed FFmpeg and Gujarati Tesseract, installed Python requirements, verified the `guj` language pack, and ran `pytest -q`: 129 tests passed in 1.46 seconds.

This run checked the PR #2 merge ref and is not evidence that the separate Paddle CPU probe ran.

## Probe execution limitation

The GitHub connector's `fetch_commit_workflow_runs` wrapper only returns pull-request-triggered runs. It returned no run for the research-branch probe commits, so the actual push-triggered research workflow execution cannot be verified through that wrapper. Do not report the Paddle wheel/API probe as passed.

## PIR format research

The candidate Gujarati SVTR repository contains an `inference.json` PIR program and `inference.pdiparams` weights at a pinned revision. The earlier metadata review found the JSON header marked as PIR. Paddle's current inference documentation describes setting program and parameter file paths and creating a predictor; Paddle 3.0 release notes state that the executor supports loading JSON models under PIR.

This supports further investigation but does not prove this specific model loads or executes on PaddlePaddle 3.3.0 CPU. The documented generic Config API and a generic JSON/PIR capability are not a model-specific compatibility test.

## CPU risk

A reported PaddlePaddle 3.3.0 CPU inference issue describes a PIR-to-oneDNN conversion failure for certain model attributes. It is an issue report, not proof that this SVTR model is affected. It is sufficient reason to test the candidate model's actual `predictor.run()` on the target CPU runtime rather than relying on import/API checks alone.

## Next gated steps

1. Verify the isolated workflow actually executes and record the exact Paddle version, Python version, architecture, wheel install result, and API probe output.
2. If that passes, review the exact PIR JSON structure and model input/output metadata without executing model code.
3. Only after that review, separately approve a pinned-revision download with file-size and SHA-256 checks.
4. Load the candidate model in a disposable, resource-limited CI job and run a minimal synthetic input. Record predictor creation and `predictor.run()` separately.
5. Run real accuracy benchmarking only with a licensed held-out Gujarati image/transcript set. Do not claim accuracy from model-card training figures.
6. Keep Tesseract as the production OCR backend unless all compatibility, safety, latency, memory, and accuracy gates pass and production approval is separately granted.

## Sources

- Paddle 3.0 release notes: https://paddlepaddle-static.cdn.bcebos.com/documentation/docs/en/release_note_en.html
- Paddle Inference Python model configuration: https://paddle-inference.readthedocs.io/en/master/api_reference/python_api_doc/Config/ModelConfig.html
- Paddle Inference predictor API: https://paddle-inference.readthedocs.io/en/master/api_reference/python_api_doc/create_predictor.html
- PaddlePaddle issue #77340 (reported CPU PIR/oneDNN conversion failure): https://github.com/PaddlePaddle/Paddle/issues/77340
- Gujarati SVTR pinned model revision: https://huggingface.co/ftaxats/gujarati-ocr-svtr/tree/6202d148fa36e87739d7d85c4b6804f65c5a4a0c

# IndicConformer security and feasibility review

Review date: 2026-12-02

## Metadata inspected

Repository: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual

- Model card declares MIT.
- Hugging Face repository metadata marks it public but `gated=auto`; access must be checked at the time of use.
- Model card describes a 600M-parameter multilingual hybrid CTC/RNNT ASR model for 22 Indian languages, including Gujarati, Hindi and Urdu.
- Repository metadata reports approximately 2.55 GB of storage across revisions. This is not the exact download size of a pinned snapshot; inspect the selected revision and file sizes before any download.
- The repository contains Python implementation files (`model_onnx.py`, `model_onnx_1b_batched_rnnt.py`, `model_ts.py`) and ONNX assets.
- The model card's example uses Transformers `trust_remote_code=True`, plus PyTorch/torchaudio and ONNX Runtime dependencies. The example pins ONNX packages to 1.20.1.

## Security review result: NOT CLEARED

The Hugging Face repository text reader denied access to the Python source files for this connector token. Therefore the model's custom Python code has not been reviewed. We cannot assert that it is safe to execute.

Do not:
- call `AutoModel.from_pretrained(..., trust_remote_code=True)` on the live service;
- install model-specific packages into the production environment;
- download the full model into the worker;
- expose a model endpoint or enable this model for user uploads.

This is a deliberate hold, not a finding that the model is malicious.

## Resource and compatibility risks

- 600M parameters and multi-gigabyte repository storage are not a fit to assume for a small CPU worker.
- PyTorch, torchaudio, Transformers and ONNX Runtime may substantially increase image size and memory use.
- The model card lists both CPU/GPU ONNX runtime packages in one install example; do not blindly install both. Select and pin only the tested runtime for the target environment.
- The repository includes ONNX assets, but an ONNX-only inference route still requires inspection of model graph inputs/outputs, preprocessing, tokenizer assets, language routing, decoder implementation and licensing for all assets.
- Worker resource limits, model initialization time, concurrency, and audio duration limits must be measured before considering deployment.

## Recommended next steps

1. Keep the existing faster-whisper CPU adapter as the baseline; its current automated suite passed in GitHub Actions run 46886915112.
2. Request or obtain a source-readable snapshot of the IndicConformer Python files and review every imported module and subprocess/network/file operation.
3. Pin an immutable model revision and hash all code/config/weights before testing.
4. Prefer a minimal isolated ONNX Runtime prototype only after reviewing preprocessing and decoder code. Run it in a disposable sandbox with no secrets, restricted network and strict memory/time limits.
5. Benchmark a small licensed Gujarati/Hindi/Urdu/English set against faster-whisper, measuring WER, CER, wall time, peak RSS and disk footprint.
6. If source review, dependency audit or resource requirements cannot be satisfied, do not integrate this candidate.

## Current decision

Research only. No model files were downloaded, no custom code was executed, no paid compute was used, and no deployment or merge was performed.

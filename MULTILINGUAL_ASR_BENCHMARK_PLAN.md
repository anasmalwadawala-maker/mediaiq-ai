# MEDIAIQ AI — free multilingual speech benchmark plan

## Purpose

Measure transcription quality and resource use before choosing a default ASR backend. This is an evaluation plan, not a claim that any model has passed a benchmark.

## Candidate systems

| System | Role | Current status |
|---|---|---|
| faster-whisper `base` | Existing local CPU baseline | Adapter added; no live inference benchmark yet |
| faster-whisper `small` | Accuracy/latency comparison | Model selection supported; not benchmarked |
| AI4Bharat IndicConformer multilingual | Indian-language candidate (22 languages) | Research only; custom model code and runtime dependencies need security review |
| IndicConformer language-specific variants | Optional targeted fallback | Research only; validate each card and licence separately |

Do not enable Hugging Face remote code (`trust_remote_code=True`) until source files, dependency tree, model revision pinning and execution isolation have been reviewed.

## Dataset candidates and access constraints

- **Google FLEURS** — dataset card metadata reports CC-BY-4.0 and includes Gujarati (`guj`), Hindi (`hin`), Urdu (`urd`), and English (`eng`). Use only the selected language splits needed for evaluation, preserve attribution, and verify the dataset card and split availability at download time.
- **AI4Bharat IndicVoices** — dataset card metadata reports CC-BY-4.0, but repository access is marked `gated=auto`. Do not automate access or download until the current access terms and user eligibility are reviewed. It is not required for the first benchmark.
- **Mozilla Common Voice 17.0** — its current Hugging Face page says dataset access moved to Mozilla Data Collective. Do not use old Hugging Face download assumptions; obtain current access and terms from Mozilla before use.

No dataset has been downloaded as part of this research.

## First benchmark protocol

1. Select 30–50 short, licensed samples per language for Hindi, Gujarati, Urdu and English from an accessible FLEURS split, subject to current dataset availability and terms.
2. Pin dataset revision, split, sample IDs and model revisions. Keep a manifest with source URL, licence, attribution and SHA-256 hashes.
3. Create a verified reference transcript for each sample; review text normalization rules before scoring.
4. Run the same samples through `base` and `small` on the same CPU environment.
5. Record WER and CER by language, empty-output rate, processing seconds per audio minute, peak RSS memory and downloaded model-cache size.
6. Report confidence intervals or sample counts. Never combine language scores into one number without showing per-language results.
7. Repeat a small subset to check reproducibility.

## Acceptance and decision rules

- No quality claim without measured WER/CER and a reference transcript.
- No default-model change unless the quality gain and resource cost are both reported.
- If a language sample set is too small or unavailable, mark that language as not evaluated.
- Preserve uncertain, noisy or code-switched speech as a known limitation rather than silently guessing.
- Benchmark CPU-only first. No paid GPU, hosted inference endpoint or paid compute.

## Next technical checks

- Inspect IndicConformer model source and all pinned dependencies before considering custom code execution.
- Check model weight and dependency sizes against the worker memory/disk limits.
- Verify worker timeout behaviour when model initialization exceeds the process budget.
- Ensure model cache is writable only by the service account and never exposed to uploads.
- Run the full test suite after the adapter integration; mocked tests are not substitutes for model inference tests.

## Scope boundary

This benchmark concerns local audio transcription. It does not authorize public launch, paid services, social-platform scraping, bypassing login/access controls, or automatic downloads from private URLs. For unsupported social URLs, retain the safe user-upload/transcript fallback.

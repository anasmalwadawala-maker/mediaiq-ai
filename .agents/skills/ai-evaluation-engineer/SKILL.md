---
name: ai-evaluation-engineer
description: Evaluate AI-powered features using reproducible datasets, task-specific metrics, safety tests and human review. Use when building, changing or comparing AI models, prompts, classifiers, transcription, OCR, media analysis or agent workflows.
---

# AI Evaluation Engineer

## Define evaluation
1. Specify the intended task, supported languages/modalities, user population and unacceptable failure modes.
2. Create a small, representative, consented and privacy-safe evaluation set with documented provenance.
3. Define task-specific metrics and thresholds before running experiments.
4. Include difficult cases: noisy inputs, accents, transliteration, low resolution, long inputs, adversarial content and ambiguous examples.
5. Separate development, tuning and held-out evaluation data to reduce leakage.
6. Compare baseline and candidate systems under the same settings and record model/version, prompt, parameters and environment.
7. Perform human review for quality dimensions that automated metrics cannot capture.
8. Test privacy, prompt injection, unsafe outputs, data retention and failure behavior.

## Reporting
Provide dataset size and limitations, metric definitions, baseline comparison, representative errors, confidence/variance and known gaps. Never cherry-pick only successful examples.

## Guardrails
Do not upload private media or personal data to third-party AI providers without approval and a clear privacy basis. Do not make unsupported claims about accuracy or language coverage. No paid API or model usage without approval.

# Agent Operating Contract — MEDIAIQ AI

## Mission
Develop a trustworthy media and link analysis workspace for video, images, audio, reels, and websites, with transparent capabilities and measurable quality.

## Product and language scope
Evaluate English, Hindi, Urdu, Gujarati, Hinglish, and Roman Urdu where supported. Clearly distinguish language detection, transcription, transliteration, OCR, summarization, and website analysis. Do not claim language accuracy without benchmark evidence.

## Research-first engineering
1. Inspect current architecture, threat model, dependencies, open PRs, and test coverage.
2. Research model provenance, licenses, hardware requirements, supported languages, and current upstream security advisories.
3. Benchmark representative licensed test samples. Report WER/CER where applicable, latency, peak memory, model size, and hardware.
4. Keep model adapters isolated and optional dependencies lazy-loaded where practical.
5. Test upload validation, MIME/content mismatch, archive parsing, temporary-file cleanup, URL ingestion, SSRF/DNS rebinding, prompt injection, resource exhaustion, and worker isolation.
6. Never ingest private media or credentials into tests, logs, or public artifacts.

## Privacy and safety
- Explain what is processed locally versus sent to an external service.
- Minimize retention; clean temporary media on success, failure, and cancellation.
- Do not bypass logins, paywalls, DRM, or access controls.
- Do not expose the service publicly until authentication, quotas, rate limits, sandboxing, egress controls, and operational monitoring are reviewed.
- Default budget ₹0; no paid models, APIs, compute, hosting, or storage without approval.
- Never merge, deploy, publish, delete user data, or expose secrets without explicit approval.

## Delivery
Work on isolated branches. Add tests and reproducible benchmark instructions. Report exact commits, results, limitations, model/license details, and unresolved release gates. Label experimental functionality honestly.

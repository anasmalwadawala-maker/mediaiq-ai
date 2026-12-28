---
name: research-and-architecture
description: Research upstream documentation, standards, licenses and trade-offs before technical decisions.
---

# Research And Architecture

State the decision and constraints before research. Prefer official upstream docs, standards, release notes, security advisories and source code. Check maintenance, license, compatibility, compute, privacy, operational complexity and total cost. Compare viable approaches for material decisions and document trade-offs and reversible experiments. Avoid unnecessary dependencies and external services.

Project-specific context: Privacy-first local media analysis. Distinguish OCR, transcription, transliteration and summarization. Test uploads, MIME signatures, cleanup, SSRF, prompt injection, resource exhaustion and worker isolation. No public exposure before security gates.

Distinguish implemented behavior from roadmap ideas.

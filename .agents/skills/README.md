# MEDIAIQ AI — Agent Skills

Read root `AGENTS.md` first. It is the project-specific source of truth; these shared skills complement rather than replace it.

| Skill | Purpose |
|---|---|
| `project-autopilot` | project autopilot |
| `github-orchestrator` | github orchestrator |
| `root-cause-debugger` | root cause debugger |
| `quality-gate-engineer` | quality gate engineer |
| `research-and-architecture` | research and architecture |
| `security-and-approval-guard` | security and approval guard |
| `release-readiness` | release readiness |

## Specialist skills
- `ai-evaluation-engineer`: build consented, privacy-safe evaluation sets and benchmark transcription, OCR, language and media-analysis quality with documented metrics and error analysis.
- `api-contract-reviewer`: validate upload, URL-analysis and service contracts, authentication, errors, limits, compatibility and failure behavior.
- `dependency-health-auditor`: inspect model/runtime dependencies, provenance, licenses, vulnerabilities, maintenance and hardware compatibility.
- `observability-engineer`: design privacy-preserving structured diagnostics, health checks and useful signals without exposing media or credentials.

Use README, existing security/design/research documents, tests and CI as supporting context. Keep changes isolated, preserve existing work, add regression tests, and report evidence honestly.

Project context: Privacy-first local media analysis. Distinguish OCR, transcription, transliteration and summarization. Test uploads, MIME signatures, cleanup, SSRF, prompt injection, resource exhaustion and worker isolation. No public exposure before security gates.

No spending, merge, public release, deployment, destructive changes, history rewrites or secret exposure without explicit approval.

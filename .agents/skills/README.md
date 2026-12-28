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

Use README, existing security/design/research documents, tests and CI as supporting context. Keep changes isolated, preserve existing work, add regression tests, and report evidence honestly.

Project context: Privacy-first local media analysis. Distinguish OCR, transcription, transliteration and summarization. Test uploads, MIME signatures, cleanup, SSRF, prompt injection, resource exhaustion and worker isolation. No public exposure before security gates.

No spending, merge, public release, deployment, destructive changes, history rewrites or secret exposure without explicit approval.

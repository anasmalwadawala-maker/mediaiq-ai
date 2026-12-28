---
name: dependency-health-auditor
description: Review project dependencies for vulnerabilities, maintenance health, licensing, compatibility and unnecessary supply-chain risk. Use before adding, upgrading or shipping third-party packages, SDKs, plugins or actions.
---

# Dependency Health Auditor

## Review
1. Inventory direct and transitive dependencies, versions, sources and lockfiles.
2. Check official advisories and vulnerability databases for relevant affected versions.
3. Assess release recency, maintenance activity, issue response, ownership and project adoption without treating popularity as proof of safety.
4. Verify license and redistribution obligations for the intended product and distribution model.
5. Review provenance, package integrity, permissions, install scripts and transitive supply-chain exposure.
6. Check compatibility with language, platform, SDK, build tool and current dependency graph.
7. Compare built-in platform capabilities and existing packages before adding another dependency.

## Recommendation
Classify each dependency as keep, update, replace, remove or investigate. Include evidence, compatibility impact, migration risk and a tested upgrade path.

## Guardrails
Do not run untrusted install scripts or execute downloaded binaries casually. Do not add paid dependencies or services without approval. Do not claim a package is vulnerability-free; report the databases and date checked.

# Alternative free Python hosting review — MEDIAIQ AI

Reviewed: 2026-12-03
Scope: FastAPI + faster-whisper + ffmpeg + Tesseract; India-based personal account; strict ₹0 preference.
Status: research only. No account was created, no billing was enabled, and no service was deployed.

## Executive conclusion

No option found is both clearly zero-risk/no-billing and proven to host MEDIAIQ AI's full media-inference backend for a public beta.

Best technical candidate if the user accepts account verification and careful billing controls: Oracle Cloud Infrastructure (OCI) Always Free Ampere A1 VM. It offers a persistent VM allocation up to 2 OCPUs and 12 GB RAM equivalent, which is materially more suitable than serverless/free web dynos for a long-running Python media worker. However, OCI requires a credit/debit card for identity verification, capacity can be unavailable, and it is self-managed. It is not recommended if the user's rule means no card or billing profile at all.

Best low-operations prototype candidate: Render Free. It supports FastAPI but sleeps after 15 minutes idle, wakes slowly, may restart, has ephemeral filesystem, and is not suitable for dependable media inference.

Google Cloud Run has a meaningful request-based free tier but is not a guaranteed ₹0 host: billing account setup is required, usage beyond free allowances is billable, outbound networking/build/artifact costs can apply, and CPU-heavy Whisper inference can consume quota quickly. It scales to zero and is stateless.

PythonAnywhere free is not suitable: current free account docs specify 100 CPU seconds, 512 MiB disk, one web app/worker and one-month expiry. This is far below the needs of a local Whisper + media-processing backend.

Railway and Fly.io are not true ongoing free choices in the reviewed current material: Railway is credit-limited, and Fly.io has no general free tier for new accounts. Do not depend on either for a ₹0 beta.

## Comparison

| Provider | Free offer / limits | Technical fit | Main blockers | Verdict |
|---|---|---|---|---|
| OCI Always Free Ampere A1 | Up to 2 OCPUs + 12 GB RAM equivalent; persistent VM resources in home region | Best candidate for self-managed FastAPI, ffmpeg, Tesseract and CPU Whisper experiments; validate ARM64 wheels and performance | Card required for identity verification; home-region capacity shortage possible; VM administration/security burden; idle-resource policy must be checked | Conditional prototype candidate, not yet approved |
| Google Cloud Run | Request-based free tier: 2M requests, 180,000 vCPU-seconds, 360,000 GiB-seconds; 1 GB outbound transfer in North America | Can run a containerized FastAPI service and scale to zero; request timeout and memory configurable within product limits | Billing account; overage charges possible; free outbound transfer geography does not match India; build/artifact/networking may add charges; not ideal for long media jobs | Not strict ₹0-safe |
| Render Free | 750 instance-hours/workspace/month; sleeps after 15 idle minutes; restarts possible; no persistent disk; free workers unavailable | Simple FastAPI prototype; container/native Python | Cold starts, ephemeral model cache, memory/CPU constraints, no durable worker/disk; not production-grade | Prototype only |
| PythonAnywhere Beginner | 100 CPU seconds; 512 MiB disk; one web app/worker; one-month expiry | Simple lightweight Python web app | CPU/disk too small; restricted environment/networking; ASGI/media stack suitability not established | Reject for MEDIAIQ backend |
| Hugging Face Spaces | CPU Basic hardware catalogue lists 2 vCPU/16 GB at $0/min, but personal non-PRO account's compute-backed Gradio/Docker eligibility is plan-gated in current docs; ZeroGPU exception is specialized | Static frontend is possible; ZeroGPU may support a separate Gradio experiment | CPU Basic not verified available to this account; ZeroGPU is not a general FastAPI origin | Not primary backend |
| Railway / Fly.io | Credit/trial or paid usage rather than dependable ongoing free compute | Can run containers | Credits expire or billing applies | Reject for strict ₹0 plan |

## Cloud Run free-tier caution

Cloud Run's free tier is a usage discount, not a hard spending cap. Billing is aggregated by billing account, and overage is charged. The official pricing page also notes outbound internet data transfer is charged separately; its 1 GB free outbound allowance is for North America, not an India-region promise. Cloud Build and Artifact Registry are separate cost areas. Do not enable Cloud Run for this project unless billing is explicitly approved and budgets/alerts plus restrictive quotas are configured; budgets are alerts, not a hard stop.

## OCI technical validation plan (only if user approves account verification)

1. Confirm the user's existing OCI account status; do not create a duplicate account.
2. Review the exact home region and Always Free A1 availability. Do not upgrade to Pay As You Go.
3. Confirm the account can remain Free Tier and that no paid resources are selected.
4. Check OCI idle/reclamation rules and create restrictive compartment quotas before provisioning, if available.
5. Build a disposable ARM64 test image with Python, ffmpeg, Tesseract eng/hin/urd/guj and faster-whisper.
6. Run a short authorized sample using Whisper Base first; measure RAM, CPU, inference time, model-cache size and cold start.
7. Verify process isolation, non-root execution, upload limits, streaming body cap, timeouts, concurrency=1, cleanup, firewall and origin-only access.
8. Confirm no storage/network/egress charges or quota overages can occur under the intended configuration.
9. Delete the test VM if any paid risk or unexpected charge appears; do not proceed to public beta without separate approval.

## Recommended architecture if OCI passes

- Cloudflare Free: DNS, TLS, CDN for public static frontend, DDoS/edge protections.
- OCI A1: self-managed FastAPI origin and isolated media worker, with one analysis at a time.
- No paid GPU, hosted inference API, paid database, or paid object storage.
- Keep uploads temporary; no durable media storage by default.
- Cloudflare's edge request-body limit and origin streaming cap must both be enforced.
- Add an emergency stop procedure and monthly resource review.

## Official sources

- OCI Always Free resources and Ampere A1 limits: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- OCI India Free Tier FAQ; card verification and eligibility: https://www.oracle.com/in/cloud/free/faq/
- OCI Free Tier and trial/Always Free distinction: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm
- Google Cloud Run pricing and free tier: https://cloud.google.com/run/pricing
- Google Cloud Free Tier: https://cloud.google.com/free
- Render FastAPI free hosting and limits: https://render.com/hosting/fastapi
- PythonAnywhere Free Accounts Features: https://help.pythonanywhere.com/pages/FreeAccountsFeatures
- Hugging Face Spaces overview: https://huggingface.co/docs/hub/spaces-overview

## Decision boundary

Recommendation: do not deploy anywhere yet. If the user's strict ₹0 rule excludes entering a card or billing profile, reject OCI and Cloud Run as candidates and keep the project in private development / static demo mode. If the user accepts card verification but prohibits upgrading or paid usage, OCI A1 is the next candidate to inspect carefully. Any account creation, billing activation, resource provisioning, deployment, DNS change, or public launch requires separate explicit approval.
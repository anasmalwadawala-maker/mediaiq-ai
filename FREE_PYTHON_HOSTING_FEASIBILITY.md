# MEDIAIQ AI — Free Python Hosting Feasibility Review

Status: research only. No account, service, Space, DNS record, deployment, or paid resource has been created.
Date reviewed: 2026-12-03.
Constraint: ₹0 recurring and no card/overage exposure without separate approval.

## Executive conclusion

No verified always-on, production-suitable, guaranteed-₹0 Python host has been established for this workload. MEDIAIQ AI combines FastAPI, file uploads, ffmpeg/Tesseract and local faster-whisper inference. A free static host or Cloudflare Worker cannot run this workload. Free compute options sleep, restart, have strict resource/usage caps, or have account eligibility uncertainty.

Recommended approach: keep Cloudflare as the edge/security layer and treat the Python backend as a separate unresolved dependency. Do not configure production DNS or advertise a public beta until a free origin is proven with actual model inference and stress tests. For now, a static landing page can be hosted separately on Cloudflare Pages, but it must not imply the analysis API is available.

## Candidate comparison

| Candidate | Officially documented free characteristics | MEDIAIQ fit | Decision |
|---|---|---|---|
| Render Free Web Service | 750 instance-hours/workspace/month; service sleeps after 15 minutes idle and wakes in about a minute; free services may restart; no persistent disk; free service cannot scale beyond one instance. Render states free instances are for testing/hobby use, not production. | FastAPI can run, but model download/cold-start and memory constraints need testing. Ephemeral disk and sleep/restart behavior are poor for a media pipeline. | Best simple prototype candidate only; not beta-approved. |
| Hugging Face Spaces CPU Basic | Docs list CPU Basic as free with 2 vCPU, 16 GB RAM and 50 GB non-persistent disk, and say free hardware sleeps after inactivity. However, current docs also state that creating Gradio/Docker Spaces running on compute requires a paid plan in some contexts; eligibility and creation path must be confirmed in the user's account. | Hardware looks more promising on paper for CPU inference, but the user's earlier HF Jobs attempt returned HTTP 402 and did not create a job. That is not proof Spaces are unavailable, but no eligible free compute endpoint is verified. | Do not depend on it until dashboard confirms CPU Basic is genuinely available at ₹0 without card/credits. |
| Cloudflare Workers / Pages Functions | Workers Free: 100,000 requests/day, 10 ms CPU per request, 128 MB memory. Cloudflare Free zone request body maximum is 100 MB. Pages Functions use Workers quotas. | Not suitable for Python FastAPI + ffmpeg + Whisper inference. Good for static frontend and small edge logic only. | Frontend/edge only; not the model backend. |

## Why not use Workers for inference

Cloudflare Workers Free's 10 ms CPU and 128 MB memory limits are incompatible with loading local Whisper models and running ffmpeg/Tesseract processing. Do not port the inference worker into a Worker as a cost-saving shortcut.

## Render-specific risks

- Free web services sleep after 15 minutes without traffic and take roughly a minute to wake.
- Render may restart free services at any time.
- Free web services have no persistent disk; model cache and uploaded temporary files must be treated as ephemeral.
- Free instances cannot scale beyond one instance and do not support persistent disks or background workers.
- Render's free plan documents 750 instance-hours per workspace per month. Free bandwidth has limits and excess usage can be billed; check workspace settings and billing controls before use.
- The published free FastAPI service is suitable for a prototype, not a reliable public media-analysis service.

## Hugging Face-specific risks

- CPU Basic is listed as 2 vCPU, 16 GB RAM, 50 GB non-persistent disk and free in the Spaces hardware table.
- Free Spaces sleep after extended inactivity (the current Spaces docs describe a 48-hour idle pause for CPU Basic).
- Current docs distinguish free static Spaces from compute-backed Gradio/Docker Spaces and indicate account/subscription eligibility may apply. Confirm the actual create/upgrade path in the user's account before relying on it.
- A previous Hugging Face Jobs attempt returned HTTP 402; no job was created and no user audio was uploaded. Jobs are distinct from Spaces, so do not infer Spaces eligibility solely from that result.
- Model cache may be lost or need to be downloaded again after restart because disk is non-persistent.

## Required host acceptance tests

Any candidate must pass all of these while remaining at ₹0:

1. Account dashboard confirms the exact compute tier, free status, no card requirement and no automatic overage billing.
2. Deploy a private/non-public test environment first; do not connect the production domain.
3. Confirm Python 3.11, ffmpeg and required Tesseract language packs (eng, hin, urd, guj) can be installed.
4. Load the actual selected faster-whisper model (start with base; test large-v3-turbo only if memory/time allow). Record cold-start time, model download size, RAM peak, CPU time and disk use.
5. Run a representative 25–30 second user-authorized sample through the real pipeline. No mocks for this acceptance test.
6. Test a 90 MiB file and 95 MiB multipart body, plus chunked uploads; verify the edge and origin both reject oversize requests safely.
7. Test one analysis at a time, simultaneous upload attempts, timeout cleanup and restart recovery.
8. Verify no user media or transcripts are persisted unexpectedly and that logs do not contain sensitive content.
9. Verify monthly quotas, bandwidth, build minutes and billing/overage behavior.
10. Repeat after an idle sleep/restart to test model cache and cold start.

## Architecture recommendation

Phase A (zero-cost preparation): Cloudflare Pages for a static informational frontend only; do not present analysis as live. Keep API unavailable/disabled.

Phase B (private prototype): evaluate Render Free or Hugging Face CPU Basic only if the account confirms eligibility and the acceptance tests pass. Keep it private/unlinked from the public website.

Phase C (public beta): proceed only if the selected host can sustain real inference, upload limits, privacy controls and traffic while guaranteeing no unapproved charges. If no free host meets these conditions, keep the beta waitlist/demo-only or request a separate budget decision; do not silently switch to paid hosting.

## Official references

- Cloudflare Workers limits and 100 MB Free request-body limit: https://developers.cloudflare.com/workers/platform/limits/
- Render Free services and limitations: https://render.com/docs/free
- Render FastAPI hosting: https://render.com/hosting/fastapi
- Hugging Face Spaces overview/hardware/lifecycle: https://huggingface.co/docs/hub/spaces-overview
- Hugging Face manage Spaces and hardware eligibility: https://huggingface.co/docs/huggingface_hub/guides/manage-spaces

## Explicit non-actions

No account login, deployment, public URL, domain/DNS change, Worker/Pages project, paid compute, paid API, credit-card setup, PR merge, or public launch was performed.
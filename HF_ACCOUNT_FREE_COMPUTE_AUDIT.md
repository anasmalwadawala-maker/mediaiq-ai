# Hugging Face account and free-compute eligibility audit

Date: 2026-12-03
Repository: MEDIAIQ AI
Status: account inspection only; no Space created and no compute started.

## Account-side findings

- Hugging Face authentication is connected.
- Account is a personal account and is not on the PRO plan (`isPro=false`).
- The connected account currently has no listed Spaces.
- Live Spaces hardware catalog reports CPU Basic as 2 vCPU / 16 GB RAM / $0 per minute.
- Live catalog also lists ZeroGPU at $0 per minute, but ZeroGPU is a Gradio-focused GPU execution option, not a general Docker/FastAPI CPU host.

## Important current eligibility restriction

The current official Spaces documentation says Static Spaces are free for everyone, while compute-backed Gradio and Docker Spaces require PRO for personal accounts (Team/Enterprise for organizations). The stated exception is that free personal accounts in good standing may host up to two ZeroGPU Spaces. Thus CPU Basic showing a $0 hardware rate does NOT mean this non-PRO account can create a CPU Basic Gradio/Docker Space for free.

Account-specific conclusion: do not plan MEDIAIQ AI's FastAPI + faster-whisper + ffmpeg + Tesseract backend around Hugging Face CPU Basic on this account unless the account UI or Hugging Face support explicitly confirms eligibility without upgrade/payment.

## ZeroGPU suitability

ZeroGPU is not a drop-in replacement for this repository's Python backend. It is intended for supported Gradio/PyTorch GPU workloads, not an always-on general FastAPI/Docker origin. It may be useful for a separate experimental Gradio demo if account eligibility is satisfied, but it does not solve the full MEDIAIQ AI architecture or guarantee free public inference for all visitors.

## Next safe verification steps (manual, no creation)

1. Open https://huggingface.co/new-space while signed in.
2. Inspect the SDK choices and visibility options, but do not click Create.
3. If Gradio or Docker is marked PRO/upgrade-required, stop; do not upgrade or enter payment details.
4. If ZeroGPU is offered, inspect the account requirements and visitor quota; do not create a Space yet.
5. Confirm email verification/account standing only through the account's own settings; do not share tokens or screenshots containing secrets.

## MEDIAIQ AI recommendation

- Hugging Face Static Space: possible for a static frontend/demo only; it cannot run the FastAPI/Whisper backend.
- Hugging Face CPU Basic: listed as zero-cost hardware, but compute-backed Space creation is plan-gated for this non-PRO personal account according to current docs.
- Hugging Face ZeroGPU: possible separate Gradio/PyTorch experiment if eligible; not the primary FastAPI origin.
- Continue researching other free Python origins. Do not deploy, publish, create a Space, start a Job/Sandbox, enable billing, or change the account plan without separate approval.

## Official sources

- Spaces overview and account-plan restrictions: https://huggingface.co/docs/hub/spaces-overview
- Spaces hardware catalog: https://huggingface.co/pricing
- ZeroGPU hardware and eligibility: https://huggingface.co/docs/hub/spaces-gpus
- Account's Spaces page: https://huggingface.co/spaces

## Verification boundary

This audit checked the connected account identity/PRO status, live Spaces hardware catalog, and current owned-Space listing. It did not inspect the private Create Space form, verify email status, test a deployment, or run model inference. No inference endpoint is currently verified as available to this account at ₹0.
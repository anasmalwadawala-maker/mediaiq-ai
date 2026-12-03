# OCI Always Free onboarding and safety checklist — MEDIAIQ AI

Reviewed: 2026-12-03
User decision: card entry is acceptable strictly for identity verification; no account upgrade, no paid resources, no intentional paid usage.
Status: instructions only. No OCI account was created or accessed, no card details were collected, and no resources were provisioned.

## Before signing up

- Use only the user's existing Oracle account if one already exists. Oracle permits one Free Trial/Always Free account per person; do not create duplicate accounts.
- Use accurate personal/contact/billing information. Never send card number, CVV, OTP, password, or identity documents in ChatGPT.
- Oracle says it may place a temporary authorization hold for card verification; its India FAQ says the hold is typically released by the bank within 3–5 days and is not an actual charge.
- Oracle accepts credit cards and debit cards that function like credit cards; PIN-only, virtual, single-use and prepaid cards are not accepted.
- Select the home region carefully: Always Free compute must be provisioned in the selected home region and the home region cannot simply be changed later. Choose the closest available Indian region if offered, but capacity is not guaranteed.
- Oracle's signup offer may include US$300 trial credits for 30 days. Do not use trial-credit resources for this project; use only resources explicitly labelled Always Free.

## Sign-up boundary

1. Open Oracle's official India Free Tier page: https://www.oracle.com/in/cloud/free/ .
2. Sign in to an existing Oracle account if one exists; otherwise use the official signup flow once.
3. Choose a home region only after checking the available choices and understanding it is permanent for the tenancy.
4. Enter card information only on Oracle's own secure signup page, not in chat or a message.
5. If the bank displays a small authorization hold, verify with the bank that it is pending/temporary. Do not approve any separate purchase or paid subscription.
6. When the console opens, verify the account is still Free Tier. Do not click Upgrade, Pay As You Go, or any paid-plan conversion.
7. Stop and ask before creating any VM or other cloud resource. Account verification alone does not authorize provisioning or deployment.

## After account verification — inspect only

- Confirm the console banner/status identifies the account as Free Tier.
- Inspect Billing & Cost Management; do not activate Pay As You Go.
- Inspect Compute > Instances and the Always Free shape label; do not create an instance yet.
- Confirm home region and whether Ampere A1 capacity appears available.
- If any resource is not explicitly marked Always Free, do not create it.
- Do not create block volumes, public IPs, load balancers, NAT gateways, databases, backups, object storage, or other resources unless the official console marks them Always Free and they are part of an approved plan.

## Ampere A1 limits and risk

- Always Free Ampere A1 allowance: 1,500 OCPU-hours and 9,000 GB-hours per month, equivalent to a maximum combined 2 OCPUs and 12 GB RAM across A1 instances.
- Instances must be in the home region.
- Always Free capacity can be unavailable; an 'out of host capacity' error is not a reason to upgrade.
- Oracle can reclaim idle Always Free compute. Its published idle definition includes, over a 7-day period, 95th-percentile CPU utilization below 20%, network utilization below 20%, and (for A1) memory utilization below 20%. Therefore, this is not a guaranteed permanently available production host for an infrequently used beta.
- Do not run artificial workloads just to avoid reclamation. Respect provider policies.
- ARM64 compatibility must be checked for Python dependencies, ffmpeg, Tesseract and faster-whisper.

## MEDIAIQ AI deployment gate

Provisioning is a separate approval step. Before asking for it, prepare a resource plan that uses only A1 Always Free and verifies that every selected resource is marked Always Free. Set restrictive compartment quotas where available. Use no paid trial-credit resources, no paid GPU, no paid load balancer, no paid NAT gateway and no paid storage.

Before any public beta, test real Whisper Base inference, OCR language packs (eng/hin/urd/guj), upload/body limits, streaming chunked-request limits, timeouts, one-job concurrency, non-root worker isolation, cleanup, firewall/origin protection, monitoring and recovery. Public beta remains on hold until a separate launch approval.

## Official sources

- Oracle India Free Tier FAQ (card verification, temporary authorization, accepted card types, one-account rule): https://www.oracle.com/in/cloud/free/faq/
- Oracle Free Tier signup steps: https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/signingup_topic-Sign_Up_for_Free_Oracle_Cloud_Promotion.htm
- Oracle Always Free resources and A1 limits / idle reclamation: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Oracle Free Tier behavior after trial and upgrade boundary: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm

## Explicit non-actions

No account signup, card entry, OTP, resource provisioning, VM creation, code deployment, DNS change, paid upgrade, or public launch was performed.
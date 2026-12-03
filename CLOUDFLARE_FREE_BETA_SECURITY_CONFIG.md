# MEDIAIQ AI — Cloudflare Free Beta Security Configuration

Status: PREPARED ONLY — not deployed, published, or applied to a Cloudflare account.
Target: Cloudflare Free in front of a separate Python/FastAPI origin. Budget: ₹0.

## 1. Architecture
Use Cloudflare for public DNS, TLS, CDN, DDoS and edge security. Keep Python/FastAPI, Whisper and Tesseract on a separate compatible origin host.
Do not run Whisper inference inside a Cloudflare Worker: Workers Free currently has a 10 ms CPU limit per request and 128 MB memory. That is unsuitable for Python media processing and local Whisper models.
Request path: Browser → Cloudflare proxy → HTTPS origin → FastAPI → isolated media worker.
Do not assume the origin is protected by orange-cloud DNS alone. Prefer Cloudflare Tunnel only if the host can run and supervise cloudflared; otherwise restrict origin web traffic to Cloudflare IP ranges where supported.

## 2. Free-tier constraints
- Workers Free currently documents 100,000 requests/day, 10 ms CPU/request and 128 MB memory. This does not make the Python origin free.
- Cloudflare Free zone maximum incoming request body is 100 MB, including chunked requests.
- Repository defaults of 100 MB file + 1 MB multipart overhead exceed that edge limit. Configure MAX_UPLOAD_BYTES=94371840 (90 MiB) and MAX_REQUEST_BODY_BYTES=99614720 (95 MiB), then test multipart overhead.
- Pages Functions count against Workers Free daily request quota; static asset requests are free/unlimited.
- Free WAF rate limiting allows one rule per zone. Free rule expression fields are Path and Verified Bot, characteristic is IP, period is 10 seconds, and action is Block for 10 seconds.
- This is only a burst guard, not a globally strict quota. Confirm dashboard entitlements before beta.

## 3. Dashboard configuration — prepare, do not apply yet
### DNS
1. Add the chosen domain to Cloudflare Free.
2. Create DNS using the real origin hostname/IP from the hosting provider; never guess it.
3. Enable proxy (orange cloud) only after origin HTTPS works.
4. Do not expose origin IP in public docs.

### TLS
1. Use Full (strict) after the origin has a valid certificate for the hostname.
2. Enable Always Use HTTPS and TLS 1.3.
3. Set minimum TLS to 1.2 if available.
4. Test redirects, uploads and API responses before HSTS. Do not enable HSTS preload during beta.

### DDoS and bots
1. Keep automatic Cloudflare DDoS protection enabled.
2. Consider Bot Fight Mode only after testing Android/mobile API uploads. It can challenge API/mobile traffic and cannot be bypassed with custom-rule exceptions.
3. Do not enable Block AI Bots unless the owner explicitly wants to block AI crawlers from public marketing pages; it does not protect upload endpoints.

### Single Free rate-limit rule
- Name: MEDIAIQ API analyze burst guard
- Expression: http.request.uri.path eq "/api/analyze"
- Characteristic: IP (Free preset)
- Initial threshold: 5 requests
- Period: 10 seconds
- Action: Block
- Mitigation duration: 10 seconds
Treat this as a conservative starting burst threshold. Test users behind shared mobile/NAT IPs and adjust if legitimate users are blocked. Do not buy additional rules.

### Cache and origin
- Bypass cache for /api/*, uploads, analysis results and any response containing user media/private results.
- Cache only versioned static assets and public static pages.
- Never cache POST, authorization responses or errors containing user data.
- Restrict origin web access to Cloudflare IP ranges where supported; restrict SSH/admin access separately.
- If using Tunnel, ensure there is no alternate public listener and the tunnel service is securely supervised.

## 4. Application-side settings
Set these at the origin before connecting Cloudflare:

    MAX_UPLOAD_BYTES=94371840
    MAX_REQUEST_BODY_BYTES=99614720
    MAX_CONCURRENT_ANALYSES=1
    MAX_MEDIA_DURATION_SECONDS=900

Keep early Content-Length middleware and semaphore reservation. They are defense in depth, not substitutes for Cloudflare edge limits. The origin ASGI/server layer must also enforce a streaming body cap for direct/chunked requests.
Further requirements:
- Trust forwarded client-IP headers only from Cloudflare; never trust arbitrary client-supplied X-Forwarded-For.
- Configure trusted hosts and proxy headers for the actual topology.
- Bound request timeouts and worker subprocess timeouts.
- Use private non-executable temporary storage with restrictive permissions and cleanup on success, failure, timeout and cancellation.
- Keep media ephemeral. Never log upload contents, transcripts, tokens or signed URLs.
- Add CSP compatible with the actual UI, nosniff, frame-ancestors and referrer policy after testing.
- Disable debug mode and stack traces.
- Preserve SSRF protections and robots policy for public website research.

## 5. Distributed rate limiting
Current website-research throttling is process-local memory (five requests/IP/minute); it does not coordinate across workers/instances.
For a zero-cost first beta, retain it only as a per-process backstop and use the single Cloudflare rule for /api/analyze bursts. Add application quotas only after choosing the origin architecture. Do not describe an in-memory counter as global. Any shared free store requires separate review of quotas, privacy, retention, availability and failure mode.

## 6. Optional Turnstile
Cloudflare Turnstile has a free offering, but creating a widget alone does not protect the endpoint. If adopted, validate tokens server-side with Siteverify before expensive analysis. Keep secret keys only in origin environment variables; use separate dev/prod keys; validate hostname/action; reject missing, invalid, expired or replayed tokens. Test Android WebView and accessibility before making it mandatory.

## 7. Beta verification checklist
- [ ] Full (strict) HTTPS, no mixed content or redirect loops.
- [ ] Cloudflare proxy active; origin bypass blocked or mitigated.
- [ ] 100 MB Cloudflare edge cap tested for Content-Length and chunked uploads.
- [ ] 90 MiB file and 95 MiB body caps tested with multipart overhead.
- [ ] Oversized uploads rejected at edge/origin boundary before app multipart parsing.
- [ ] Rate-limit rule tested; mobile/NAT users not unfairly blocked.
- [ ] API and upload responses are not cached.
- [ ] Forwarded client IP cannot be spoofed directly to origin.
- [ ] Concurrent upload stress test confirms bounded memory/temp storage.
- [ ] Real Whisper inference, cold start, CPU/RAM/disk and multilingual accuracy measured on selected host.
- [ ] Privacy, retention/deletion, Terms, contact and beta feedback ready before separate publication approval.
- [ ] Actual origin cost confirmed ₹0; if card/overage billing is required, stop and seek approval.

## 8. Explicit non-actions
This plan does not create/configure a Cloudflare account, zone, DNS, secrets, Worker, Pages project or Tunnel. It does not change runtime settings, deploy, publish, merge, activate ads, collect uploads, or authorize paid services.

## Official references
- Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Pages Functions pricing: https://developers.cloudflare.com/pages/functions/pricing/
- WAF rate limiting: https://developers.cloudflare.com/waf/rate-limiting-rules/
- Bot Fight Mode: https://developers.cloudflare.com/bots/get-started/bot-fight-mode/
- Security settings: https://developers.cloudflare.com/security/settings/
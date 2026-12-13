# MEDIAIQ AI — Website Research Module (MVP specification)

## User goal
Allow a user to submit a public website URL and get a research brief based on the page's accessible content. This is a separate input mode alongside uploaded image, audio and video analysis.

## Planned user experience
1. Paste one public website URL.
2. MEDIAIQ validates the URL and explains whether the page can be accessed.
3. Retrieve only the requested page (not a full-site crawler in the first version).
4. Extract readable page text and metadata: page title, description, headings, canonical URL, publication/update date when clearly present.
5. Produce a structured research output:
   - concise page summary;
   - key claims and supporting page excerpts;
   - named entities and topics;
   - important dates/numbers found in the page;
   - limitations, missing context and possible bias;
   - source URL and retrieval timestamp.
6. Clearly distinguish what the page says from independently verified facts. The first version must not label claims as true or false without corroborating sources.

## Free-first implementation approach
- Start with a single-page public HTML reader using open-source libraries and the existing FastAPI application.
- No paid AI API or API key is required for extraction. A deterministic extractive summary can be used initially; optional AI interpretation must be a separate later decision after provider, privacy, license and cost review.
- Do not promise access to pages that require login, paywalls, CAPTCHA, JavaScript rendering, or block automated requests.
- Do not scrape social platforms or bypass access controls. Respect robots.txt, site terms, copyright, rate limits and publisher restrictions.
- Do not download whole websites in the MVP. Add multi-page crawling only after a separate scope and safety review.

## Mandatory security requirements before enabling server-side URL fetching
- Accept only absolute HTTP/HTTPS URLs; reject credentials in URLs and unusual ports.
- Resolve hostnames and reject loopback, private, link-local, multicast, reserved and cloud-metadata IP ranges for both IPv4 and IPv6.
- Prevent DNS rebinding and re-check every destination after DNS resolution.
- Disable automatic redirects; if redirects are supported later, validate every redirect target from scratch and cap redirect hops.
- Set strict connection/read timeouts, response-size limits, content-type allowlists and per-user request quotas.
- Do not execute page scripts, load subresources, render arbitrary HTML, or pass page content to shell commands.
- Parse HTML as untrusted input; strip scripts, styles, forms and hidden content. Escape all extracted text in the UI.
- Keep outbound fetching isolated from internal services and secrets. Log only minimal diagnostic metadata.
- Add tests for localhost/private IPs, IPv6, DNS rebinding cases, redirects to blocked addresses, oversized responses, non-HTML responses, malformed URLs and timeouts.

## Current implementation status
The public webpage endpoint and browser UI are implemented on the development branch. The separate public-source comparison endpoint supports two or three distinct hostnames. Both use the SSRF-conscious fetcher and robots checks. They are experimental and are not deployed or launched.


## Implemented source-attribution indicators (research signals, not a trust score)
The current extraction response exposes:
- author metadata when supplied by the page;
- publisher/site-name metadata when supplied;
- publication and update date metadata when supplied;
- canonical URL metadata when supplied.

Each indicator is explicitly described as unverified. Missing metadata is reported as missing, not as evidence that a page is false or unreliable. The MVP does not calculate a reliability score, infer author expertise, verify publisher ownership, establish editorial independence, validate dates, or fact-check claims. Numeric mentions and candidate claims remain extracted page content, not verified evidence.

## Current implementation status
- Single-page public URL extraction and multi-source text-overlap comparison are implemented behind SSRF-conscious fetching and robots checks.
- Source-attribution indicators are metadata-presence signals only.
- Comparison is limited to up to three distinct hostnames and does not establish source independence or factual corroboration.
- GitHub Actions tests and the single-page live smoke test must pass on the latest branch commit before this iteration is considered verified.
- The branch and draft pull request remain unmerged. No deployment or launch is authorized.


## Numeric evidence context
The extractor reports numeric mentions alongside the sentence in which each number appears. This preserves context for a human reviewer and helps compare statements across supplied sources. It does not normalize units, resolve time periods, determine whether numbers are comparable, detect statistical validity, or decide which figure is correct. Numbers remain publisher claims until checked against primary evidence.


## Duplicate-source overlap signals
The comparison endpoint reports pairs that expose the same canonical URL or have at least 90% Jaccard overlap between extracted content tokens. These are review signals only: they do not establish copying, syndication, common ownership, originality, editorial independence, or authority. A missing overlap signal does not establish independence.

## Reporting-period-aware numeric comparison
Numeric comparisons now require matching explicit metric, unit, and reporting period. Recognized periods include calendar years, fiscal years (for example FY 2024-25), quarters (for example Q1 2025), and named months (for example December 2025). Different periods are marked not directly comparable even when they fall in the same calendar year. Period labels are extracted from the same sentence as the number; missing or ambiguous period context does not produce a discrepancy flag. This remains a candidate comparison, not independent verification, and does not normalize currencies or establish equivalent accounting methods.

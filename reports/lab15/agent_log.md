# Lab 15 — Agent Log

- **Setup & Disk Troubleshooting**: Coding agent diagnosed Docker Desktop `input/output error` caused by low C: drive space (129 MB free), reclaimed 4.86 GB + 1.36 GB build cache, and built `aip2-aurora:airgap` and `aip2-aurora:eval`. Fixed `.env` path resolution by placing `.env` inside `labs/lab15/`.
- **Part B Skepticism (`B3`, `B4`)**: Verified that a 503 error without an API key is *not* proof of network isolation (`B3` required `GEMINI_API_KEY=dummy` to force a logged `403`), and verified `OLLAMA_NO_CLOUD=1` on the host runtime after observing the initial `Unauthorized` cloud leak (`B4`).
- **Part C Rate-Limit Handling**: When `eval-api` hit Google's 1,000/day free-tier embedding cap, fell back per runsheet §3 to grading all 45 `answers_local.json` responses with `gemini-3.5-flash-lite` (4.2s pacing) against the Module 1 reference baseline.
- **Part D Cache Verification**: Confirmed `under_0.3s: 0` and `cache_hits: 0` in both `load_1.json` and `load_4.json` using `AIRGAP_CACHE=0` and `--force-recreate`.

# Lab 15 — Security Seal Audit (`reports/lab15/seal_tests.md`)

---

## B1 · Network Isolation Test (From Inside `aurora`)

### 1. Command Run:
```bash
docker exec aip2-airgap-aurora-1 python -c "
import socket, urllib.request
for label, f in [('dns', lambda: socket.create_connection(('generativelanguage.googleapis.com', 443), 3)),
                 ('raw ip', lambda: socket.create_connection(('8.8.8.8', 53), 3)),
                 ('proxied', lambda: urllib.request.urlopen('https://generativelanguage.googleapis.com', timeout=5))]:
    try: f(); print(label, 'CONNECTED -- the seal is broken')
    except Exception as e: print(label, type(e).__name__, str(e)[:70])"
docker exec aip2-airgap-egress-1 cat /traces/egress.jsonl
```

### 2. Measured Output:
```text
dns gaierror [Errno -3] Temporary failure in name resolution
raw ip OSError [Errno 101] Network is unreachable
proxied URLError <urlopen error Tunnel connection failed: 403 Forbidden>
```

### 3. Egress Log Line (`/traces/egress.jsonl`):
```json
{"at": "10:12:25", "from": "172.21.0.4", "method": "CONNECT", "to": "generativelanguage.googleapis.com:443", "user_agent": ""}
```

### 4. Conclusion:
All 3 outbound network paths are completely sealed: DNS fails immediately, raw IP packets have no route, and any HTTP/HTTPS proxy attempt is caught, logged, and refused (`403 Forbidden`) by `egress`.

---

## B2 · Library Phone-Home Test (`litellm` Cost Map)

### 1. Without `LITELLM_LOCAL_MODEL_COST_MAP`:
```bash
docker run --rm --network aip2-airgap_airgap -e LITELLM_LOCAL_MODEL_COST_MAP= \
  -e HTTPS_PROXY=http://egress:18888 -e HTTP_PROXY=http://egress:18888 \
  aip2-aurora:airgap python -c "import litellm; print('imported')"
```
**Output:**
```text
10:17:58 - LiteLLM:WARNING: get_model_cost_map.py:454 - LiteLLM: Failed to fetch remote model cost map from https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json: 403 Forbidden. Falling back to local backup.
imported
```
**Egress Log Line:**
```json
{"at": "10:17:58", "from": "172.21.0.5", "method": "CONNECT", "to": "raw.githubusercontent.com:443", "user_agent": ""}
```

### 2. With `LITELLM_LOCAL_MODEL_COST_MAP=True` (Dockerfile setting):
```bash
docker run --rm --network aip2-airgap_airgap -e LITELLM_LOCAL_MODEL_COST_MAP=True \
  -e HTTPS_PROXY=http://egress:18888 -e HTTP_PROXY=http://egress:18888 \
  aip2-aurora:airgap python -c "import litellm; print('imported')"
```
**Output:**
```text
imported
```
*(No GitHub request attempted; zero new external entries in `/traces/egress.jsonl`.)*

### 3. Why `LITELLM_LOCAL_MODEL_COST_MAP=True` is in `aurora/Dockerfile`:
By default, merely importing `litellm` triggers an automatic HTTP fetch to GitHub (`raw.githubusercontent.com`) to download the latest LLM pricing map. Setting `LITELLM_LOCAL_MODEL_COST_MAP=True` in the Dockerfile forces `litellm` to use its bundled local JSON file instead of phoning home on startup.

---

## B3 · API Model Attempt Test (Gemini)

### 1. Pointing Aurora at Gemini without an API key inside the container:
```bash
AIRGAP_MAIN=gemini/gemini-3.5-flash-lite AIRGAP_SMALL=gemini/gemini-3.5-flash-lite docker compose up -d aurora
curl -s -m 300 http://host.docker.internal:18100/ask -d '{"question":"What is the room rent limit on the Silver plan?"}'
```
**Output:**
```text
HTTP 503 Server Unavailable ({"detail":"upstream model unavailable"})
```
**Egress Log:** *No new log line.* Because no `GEMINI_API_KEY` was present in the container, LiteLLM aborted locally before touching the network—which is NOT proof of a network seal.

### 2. Forcing a network attempt using a dummy key:
```bash
docker exec -e GEMINI_API_KEY=dummy aip2-airgap-aurora-1 python -c "import litellm; litellm.completion(model='gemini/gemini-3.5-flash-lite', messages=[{'role':'user','content':'hi'}], num_retries=0)"
```
**Output:**
```text
httpx.ProxyError: 403 Forbidden
litellm.exceptions.BadRequestError: litellm.BadRequestError: GeminiException BadRequestError - 403 Forbidden
```
**Egress Log Line:**
```json
{"at": "10:20:27", "from": "172.21.0.4", "method": "CONNECT", "to": "generativelanguage.googleapis.com:443", "user_agent": ""}
```
**Conclusion:** With a dummy key, LiteLLM genuinely tried to dial Google's API server and was caught, logged, and blocked (`403 Forbidden`) by `egress`. `aurora` was then restored back to local `granite4`.

---

## B4 · Runtime Cloud Leak Test (`:cloud` Model & `OLLAMA_NO_CLOUD=1`)

### 1. Before Fix (`OLLAMA_NO_CLOUD` unset):
```bash
docker exec aip2-airgap-aurora-1 python -c "
import litellm
try: print(litellm.completion(model='ollama/minimax-m2.5:cloud', api_base='http://gateway:11434',
         messages=[{'role':'user','content':'Reply ok.'}], num_retries=0).choices[0].message.content)
except Exception as e: print(type(e).__name__, str(e)[:200])"
```
**Output:**
```text
APIConnectionError litellm.APIConnectionError: OllamaException - {"error":"Unauthorized"}
```
**Egress Log:** *No new log line.* Because the request travelled through the permitted `gateway:11434` door to the host Ollama process (which had internet access), Ollama reached out to Ollama's cloud servers (returning `Unauthorized` from the remote cloud) without Docker's `egress` proxy ever seeing it!

### 2. After Fix (`OLLAMA_NO_CLOUD=1` set on host Ollama):
Set `OLLAMA_NO_CLOUD=1` in the host environment and restarted Ollama, then ran the exact same test from inside `aurora`:
**Output:**
```text
APIConnectionError litellm.APIConnectionError: OllamaException - {"error":"ollama cloud is disabled: remote model is unavailable"}
```
**Conclusion:** Setting `OLLAMA_NO_CLOUD=1` closes the final runtime loophole—forcing Ollama itself to refuse remote `:cloud` models locally before touching the internet.




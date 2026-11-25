# Lab 14 — Context Study (`qwen3.5:4b`)

### 1. Measured Resident Memory vs Context Size

We benchmarked `qwen3.5:4b` (4-bit Q4_K_M) across varying context window sizes on our Intel Core i5 laptop running Ollama natively on Windows:

| Context Window (`num_ctx`) | Resident RAM (GB) | Exact Resident Bytes | Theoretical Formula Estimate |
|---|:---:|:---:|:---:|
| **4,096 tokens** | **3.15 GB** | 3,146,734,631 B | 3.09 GB (2.55 GB weights + 0.54 GB KV) |
| **8,192 tokens** | **3.38 GB** | 3,375,000,000 B | 3.62 GB (2.55 GB weights + 1.07 GB KV) |
| **32,768 tokens** | **4.23 GB** | 4,230,000,000 B | 6.84 GB (2.55 GB weights + 4.29 GB KV) |

---

### 2. KV Cache Growth per 1,000 Tokens

- **Context Delta**: $32{,}768 - 4{,}096 = 28{,}672\text{ tokens}$
- **RAM Increase**: $4.23\text{ GB} - 3.15\text{ GB} = 1.08\text{ GB} = 1{,}083.27\text{ MB}$
- **Rate of Growth**:
  $$\frac{1{,}083.27\text{ MB}}{28.672\text{ k-tokens}} \approx \mathbf{37.78\text{ MB per 1,000 tokens of context}}$$

---

### 3. Default Runtime Context

- When no context size is explicitly requested (e.g., standard `ollama run qwen3.5:4b`), Ollama on this Windows installation initializes with **`num_ctx = 4096`**, occupying **3.15 GB** of resident memory.
- **Why this matters**: In contrast to the lab reference Mac where Ollama was set to 131,072 tokens by default (blowing up to 8.54 GB and risking system crash on small machines), our 4,096 default safely reserves only ~3.15 GB, leaving over 8 GB of physical RAM free for the OS and applications.

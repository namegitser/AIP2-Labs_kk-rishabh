# Lab 15 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| One door, two rules | Part A | T8 §5, T5 §7 |
| An internal network | Part A | T8 §6 |
| Egress: who tried, and who could | Part B | T8 §6, T7 §3 |
| A proof that fails for the wrong reason | Part B | T8 §6 |
| The seal ends at the runtime | Part B | T8 §6 |
| Grading outside the gap | Part C | T8 §7 |
| Paired comparison | Part C | T8 §3 |
| Over-refusal | Part C | Module 1 T3 |
| Sizing | Part D | T8 §4, §7 |

---

## One door, two rules

```
            you ──► gateway :18100 ──► aurora :8000                  (in)
                    aurora ──► gateway :11434 ──► Ollama on the host (out)
                    aurora ──► egress :18888 ──► refused, logged     (everything else)
```

`aurora` and `egress` are on `airgap`, a network with `internal: true`.
`gateway` is the only container on both `airgap` and `outside`, and its nginx
forwards exactly two things. There is no other path, in or out.

## An internal network

Docker gives an `internal` network no gateway: containers on it can talk to
each other and to nothing else. Measured from inside Aurora: DNS for outside
names fails (`Temporary failure in name resolution`), and even a raw IP is
`Network is unreachable`. A consequence: a container **only** on an internal
network cannot publish a port either, which is why the gateway is also the way
in.

## Egress: who tried, and who could

Two different guarantees:

| | Tells you | Misses |
|---|---|---|
| **Isolation** (`internal: true`) | nothing *could* leave the containers | who tried, and why |
| **The egress logger** (proxy variables → a proxy that logs and refuses) | who *tried*, with the destination | a program that ignores proxy variables (isolation stops that one) |

You need both. The logger is how the reference found `import litellm` fetching
its price list from `raw.githubusercontent.com` in its first minute. It falls
back silently, so nothing breaks and nobody would otherwise know.
`LITELLM_LOCAL_MODEL_COST_MAP=True` stops it: measured, zero attempts.

## A proof that fails for the wrong reason

Pointing Aurora at the Gemini API gave a 503: the seal works? The egress log was
empty. With no API key inside the container, the client failed **before** trying
the network, so the test showed only that there was no key. With a dummy key
the attempt appeared in the log and was refused. **A test proves what it
actually exercised, not what you meant it to.** Check that the failure happened
where you claim.

## The seal ends at the runtime

Ollama runs on your laptop, outside Docker, with your laptop's internet. The
gateway's one permitted door leads to it. Measured: a `:cloud` model requested
from **inside** the sealed container went through the gateway to Ollama, and on
to Ollama's cloud, which replied *"minimax-m2.5 was retired at 2026-07-31"*. The
egress log saw nothing, because the request used the allowed path.

Closing it is the runtime's job: `OLLAMA_NO_CLOUD` ("Disable Ollama cloud
features (remote inference and web search)", from `ollama serve --help`). The
general lesson for a partner's server: **list every process on the machine that
can reach the network**, not only the containers you wrote.

## Grading outside the gap

Module 1's evaluation needs a judge, and the strongest available is an API. So
the evaluation is split: answers are generated **inside** the gap (`eval-local`,
the same code path as the service), then graded **outside** (`eval-judge`), with
the same judge for the API arm. That is acceptable here because Aurora's corpus
is synthetic. For a real partner's data the answers could not leave, so the
judge must be local too, and you must measure how well a local judge agrees
with the API one (stretch 2) before trusting its scores.

## Paired comparison

Both stacks answered the same 45 questions, so compare them **question by
question**. Among the 40 answerable ones, count where local scored higher and
lower, and ignore ties. A **sign test** asks how likely a split that lopsided
would be if neither were better. Two-sided p for 1 against 8:
2 × (C(9,0) + C(9,1)) / 2⁹ = 2 × 10 / 512 ≈ **0.039**. That is fairly strong
evidence from few questions. A 3-against-4 split would be evidence of nothing.

## Over-refusal

Module 1 taught that refusing an unanswerable question is right, and refusing an
answerable one is a failure too, just a quieter one. The sealed stack declined
**7** answerable questions to the API's 3. Its faithfulness was *higher*
(0.956 vs 0.933): it said less, and what it said was supported. Cautious and
less useful are the same behaviour seen from two sides. Refusal precision
(0.417) is the metric that shows it.

## Sizing

From a measured rate to hardware:

1. **The rate you can sustain**, measured uncached: 600 questions/hour at one
   client on the reference machine. Four concurrent clients gave **385/hour**:
   a laptop runtime serves one generation at a time well and many badly. For
   real concurrency, a batching server (vLLM) is the tool; for a laptop, queue
   requests.
2. **The peak you must serve.** 2,000 a day is not 2,000/24 an hour. State an
   assumption (e.g. 15% of the day in the busiest hour: 300/hour) and why.
3. **Headroom.** At 600/hour against a 300/hour peak, one machine runs at 50%,
   and queueing keeps waits short. At 90% it would not.
4. **The alternative.** The API at Module 1's measured $0.0095 a question:
   **$19/day** for the same volume. Against it: the machine, power, and the
   person who keeps it running.

**Measure uncached.** Aurora caches model calls in a volume that survives
restarts. The reference's first load test reported 1.66 million questions an
hour.

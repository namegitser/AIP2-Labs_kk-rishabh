# Lab 22 Part B — the self-improving prompt (Gemini 3.5 Flash-Lite optimises itself)

Extractor and optimiser: `gemini/gemini-3.5-flash-lite` (not granite4 + qwen3.5:9b as the reference:
the local CPU would need hours). `--mode append --rounds 5 --seed 1`, Module 1 kit, `solutions.lab1_extract`.

| Run | Accepted | Dev: round 0 → best | Test: round 0 → best (95% CI) | Hinglish test (95% CI) |
|---|---|---|---|---|
| `--select dev` s1 | round 2 of 5 | 0.931 → 0.935 (+0.004 [−0.023, 0.029]; 8 better, 6 worse) | 0.932 → 0.924, **−0.008 [−0.026, 0.009]** | 0.897 → 0.809, **−0.088 [−0.154, −0.029]** (0 better, 6 worse) |
| `--select split` s1 | none of 5 | 0.933 (no change) | not scored (nothing accepted) | — |

**Noise floor.** Round 0 on dev was scored four times (two failed first attempts and two runs):
field 0.929, 0.935, 0.931, 0.933 — a spread of 0.006. The accepted gain (+0.004) is inside it.

**TODO 1 (critique prompt), defended.** The optimiser sees the fixed base prompt, the annotation
guidelines (so its rules can be checked against what the gold labels follow), per-field accuracy,
and 12 failing tickets freshly sampled each round with only the wrong fields. It is told which
fields it cannot move (escalate, policy_number, contains_pii, the schema) and to write general rules,
no ticket specifics, at most 8 rules under 150 words. **It ignored the length cap**: prompts grew
from 157-word base to 325–364 words.

**TODO 2 (acceptance), defended.** Field accuracy on the selection tickets must rise by at least
one field on one ticket (1/(8n) = 0.002 on 60 tickets); records may not fall by more than one ticket;
Hinglish field accuracy may not fall by more than 0.02. **What it did not catch:** the margin is
smaller than the measured noise floor (0.006), so it accepted a dev gain that was noise; and on dev
the accepted round did not lose Hinglish, but on test it lost 0.088. A margin of the noise floor
would have rejected round 2 and kept the base prompt.

**A learned rule that contradicts the annotation guide (read the rules):** rule 7, *"Never infer
the product from context or sum insured; it must be explicitly named in the current message"*,
and rule 4, *"Any standard question answerable via self-service … is strictly Urgency 1"*: test
urgency fell 0.775 → 0.725 and sentiment 0.817 → 0.783, while category rose 0.917 → 0.950.

**Cost.** dev run: 600 extractor + 5 optimiser calls, 1.19M input / 43k output tokens, 1.6 min;
split run: 360 + 5 calls, 0.72M / 27k tokens, 1.0 min. About $0.74 for both (Lab 17 price table).
Every production call now carries ~200 more words of rules (+≈30% prompt words).

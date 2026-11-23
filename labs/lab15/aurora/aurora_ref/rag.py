# Vendored for AI in Practice 2, Lab 15, from Module 1 (solutions/lab4_rag.py).
# Unchanged except the import paths marked `# Lab 15`.
#!/usr/bin/env python3
"""Lab 4 reference solution — RAG v1, grounded answers with citations.

Completes labs/lab4/rag.py. Exports the same names.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aip.chunking import Chunk, markdown_chunks  # noqa: E402
from aip.guards import UNTRUSTED_SYSTEM_CLAUSE, delimit_untrusted  # noqa: E402
from aip.llm import chat  # noqa: E402
from aip.retrieval import DenseRetriever, Hit, Retriever, format_context  # noqa: E402

REFUSAL = "I don't have enough information in the provided sources to answer that."

# A. Written before consulting aip/rag.py::ANSWER_SYSTEM. The differences that
# survived comparison, and why:
#   - an explicit PARTIAL-answer rule (rule 2). The reference prompt has no
#     such rule and, without it, Q37 -- where the corpus confirms a benefit
#     exists but not its limits -- gets an all-or-nothing response. Adding it
#     was the single largest change to refusal precision.
#   - "cite the sentence, not the paragraph" (rule 4), which measurably
#     reduced blanket [1][2][3] citation of everything supplied.
#   - a length cap stated as a number rather than "be concise".
ANSWER_SYSTEM = f"""\
You answer questions for Aurora Health Insurance customers using ONLY the
numbered sources supplied with each question.

Rules, in priority order:

1. If the sources do not contain the answer, reply with exactly this sentence
   and nothing else:
   "{REFUSAL}"
   Do not guess, and do not fall back on general knowledge. Being unable to
   answer is a correct outcome.

2. If the sources answer PART of the question, answer that part with citations
   and then say plainly which part the sources do not cover. Do not refuse the
   whole question because one clause of it is unsupported.

3. Every factual sentence ends with the source(s) that support it, written as
   [1] or [2][5]. Never cite a number you were not given.

4. Cite the source that supports THAT sentence, not every source you received.

5. If two sources disagree, say so and cite both. If one is marked archived or
   superseded, say which figure is current.

6. At most three sentences unless the question genuinely needs more.
   You are billed per output token and read by someone in a hurry.

{UNTRUSTED_SYSTEM_CLAUSE}
"""


@dataclass
class Answer:
    question: str
    text: str
    hits: list[Hit] = field(default_factory=list)
    refused: bool = False
    partial: bool = False
    citations_valid: bool = False
    invalid_citations: list[int] = field(default_factory=list)
    n_citations: int = 0
    truncated: bool = False
    repaired: bool = False

    @property
    def cited_doc_ids(self) -> list[str]:
        idx = sorted({int(m) for m in re.findall(r"\[(\d+)\]", self.text)})
        return [self.hits[i - 1].doc_id for i in idx if 1 <= i <= len(self.hits)]


_NO_INFO = re.compile(r"do(?:es)? not (?:contain|cover)|don't have enough information"
                      r"|not (?:specified|stated|available) in the (?:provided )?sources",
                      re.I)


def validate_answer(text: str, n_sources: int, finish_reason: str | None = None) -> dict:
    """B2. Everything here is deterministic and free. Run it on every response."""
    text = (text or "").strip()
    cited = sorted({int(m) for m in re.findall(r"\[(\d+)\]", text)})
    invalid = [c for c in cited if c < 1 or c > n_sources]
    refused = text.startswith(REFUSAL[:40])
    partial = (not refused) and bool(_NO_INFO.search(text))
    truncated = finish_reason == "length"

    if not text:
        reason = "empty response"
    elif truncated:
        reason = "truncated (finish_reason=length)"
    elif invalid:
        reason = f"citation(s) out of range: {invalid} for {n_sources} sources"
    elif not refused and not cited:
        reason = "non-refusal answer with no citations"
    else:
        reason = ""

    return {"valid": not reason, "reason": reason, "refused": refused,
            "partial": partial, "invalid_citations": invalid,
            "n_citations": len(cited), "truncated": truncated}


def answer_question(question: str, retriever: Retriever, *, k: int = 12,
                    final_k: int = 5, reranker=None, tier: str = "MAIN",
                    system: str | None = None) -> Answer:
    """B3. On validation failure: ONE corrective retry, then fall back to refusal.

    Chosen over the alternatives because it is the only option that cannot
    return a wrong-but-confident answer. Stripping bad citations would leave a
    sentence asserting a fact with no traceable source, which is worse than
    saying nothing: the user cannot tell it is unsupported.
    """
    hits = retriever.search(question, k=k)
    if reranker is not None:
        hits = reranker.rerank(question, hits, k=final_k)
    else:
        hits = hits[:final_k]

    context = delimit_untrusted(format_context(hits, max_chars=8000))
    prompt = f"{context}\n\nQuestion: {question}\n\nAnswer with citations:"

    sys_prompt = system or ANSWER_SYSTEM
    res = chat(prompt, system=sys_prompt, tier=tier, temperature=0.0,
               max_tokens=700, return_full=True)
    text = (res["text"] or "").strip()
    v = validate_answer(text, len(hits), res.get("finish_reason"))
    repaired = False

    if not v["valid"]:
        repaired = True
        res = chat(
            [{"role": "user", "content": prompt},
             {"role": "assistant", "content": text},
             {"role": "user", "content":
              f"That response was rejected: {v['reason']}. "
              f"You were given exactly {len(hits)} sources, numbered 1 to {len(hits)}. "
              f"Reply again, obeying the rules. If you cannot support the answer "
              f"from those sources, reply with the refusal sentence."}],
            system=sys_prompt, tier=tier, temperature=0.0, max_tokens=700,
            return_full=True,
        )
        text = (res["text"] or "").strip()
        v = validate_answer(text, len(hits), res.get("finish_reason"))
        if not v["valid"]:
            text = REFUSAL          # never return an unvalidated answer
            v = validate_answer(text, len(hits))

    return Answer(question=question, text=text, hits=list(hits),
                  refused=v["refused"], partial=v["partial"],
                  citations_valid=v["valid"], invalid_citations=v["invalid_citations"],
                  n_citations=v["n_citations"], truncated=v["truncated"],
                  repaired=repaired)


def answer_with_gold_context(question: str, gold_docs: list[str], *,
                             tier: str = "MAIN") -> Answer:
    """E2. Same generator, perfect retrieval. The gap is the retriever's fault."""
    chunks: list[Chunk] = []
    for i, text in enumerate(gold_docs):
        chunks.extend(markdown_chunks(text, f"gold{i}", size=1200))
    hits = [Hit(c, 1.0, "gold", r) for r, c in enumerate(chunks[:8])]

    context = delimit_untrusted(format_context(hits, max_chars=12000))
    res = chat(f"{context}\n\nQuestion: {question}\n\nAnswer with citations:",
               system=ANSWER_SYSTEM, tier=tier, temperature=0.0, max_tokens=700,
               return_full=True)
    text = (res["text"] or "").strip()
    v = validate_answer(text, len(hits), res.get("finish_reason"))
    return Answer(question=question, text=text, hits=hits, refused=v["refused"],
                  partial=v["partial"], citations_valid=v["valid"],
                  invalid_citations=v["invalid_citations"],
                  n_citations=v["n_citations"], truncated=v["truncated"])


def build_retriever(strategy: str = "markdown", size: int = 400) -> Retriever:
    """Lab 3's winning configuration: markdown-aware at 400, exact dense.

    Not hybrid. Lab 3 measured hybrid at nDCG@10 0.830 against dense 0.846 on
    this corpus, so hybrid is left out deliberately.
    """
    from aurora_ref.search import build_chunks, load_corpus  # Lab 15
    return DenseRetriever(build_chunks(load_corpus(), strategy, size),
                          show_progress=False)

"""Run the 25-question benchmark across four variants and write measured results.

  A_dense            dense only, no temporal filter, single-pass answer
  B_hybrid           dense + sparse + RRF, no temporal filter, single-pass answer
  C_temporal_hybrid  B + incident/observation-cutoff filter + rerank, single-pass answer
  D_chronoiq         C + graph expansion + LangGraph agents + verification

Deterministic metrics: Recall/Precision@10, MRR, NDCG@10, leakage, citation validity, latency, tokens.
LLM-judge metrics (fast model): correctness, faithfulness, abstention, contradiction detection.
Usage: python -m evaluation.run [--variants A_dense,D_chronoiq] [--ids T1,T3] [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from pydantic import BaseModel, Field

from agents.investigators import CITE
from agents.llm import Usage, structured
from config import EVAL_DIR, get_settings
from evaluation.benchmark_data import load
from models.timeutil import to_ts
from retrieval.core import chunk_store, format_context, to_evidence
from workflows.investigation import investigate, simple_rag

logging.basicConfig(level=logging.WARNING)
VARIANTS = ["A_dense", "B_hybrid", "C_temporal_hybrid", "D_chronoiq", "E_chronoiq_fast", "F_chronoiq_single"]
RESULTS = EVAL_DIR / "results.jsonl"
K = 10


class JudgedClaim(BaseModel):
    claim: str
    supported_by_evidence: bool


class Judgement(BaseModel):
    correctness: float = Field(description="1.0 all expected facts correctly conveyed, 0.5 partially, 0.0 wrong/missing")
    claims: list[JudgedClaim] = Field(description="Each factual claim in the answer and whether the evidence supports it")
    abstained: bool = Field(description="True if the answer says the evidence is insufficient to answer")
    contradicted_hypotheses: list[str] = Field(default_factory=list,
                                               description="Short names of hypotheses the answer says are contradicted/refuted")
    notes: str = ""


JUDGE_PROMPT = """You are grading an incident-investigation answer.
Expected facts (ground truth): {facts}
Expected to abstain: {abstain}
Question: {question}
Answer to grade:
{answer}

Evidence the system had (the only allowed source):
{evidence}

Grade correctness against the expected facts (an abstention is correct when abstention is expected; for unanswerable
questions an answer that says the information is not available is correct). List every factual claim in the answer and
mark whether the evidence supports it. Report whether the answer abstained and which hypotheses it states are
contradicted or refuted."""


def judge(q: dict, answer: str, evidence) -> "Judgement":
    """The judge sees exactly the evidence block (with event/observed timestamps) the system saw."""
    return structured(Judgement, "judge", JUDGE_PROMPT.format(
        facts=q["expected_facts"], abstain=q["should_abstain"], question=q["question"], answer=answer,
        evidence=format_context(evidence) or "(none)"), Usage(), fast=True)


def retrieval_metrics(doc_ids: list[str], expected: list[str]) -> dict[str, float] | None:
    if not expected:
        return None
    ranked: list[str] = []
    for d in doc_ids:
        if d not in ranked:
            ranked.append(d)
    top = ranked[:K]
    hits = [d for d in top if d in expected]
    rr = next((1 / (i + 1) for i, d in enumerate(top) if d in expected), 0.0)
    dcg = sum(1 / math.log2(i + 2) for i, d in enumerate(top) if d in expected)
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(expected), K)))
    return {"recall": len(set(hits)) / len(expected), "precision": len(hits) / max(len(top), 1), "mrr": rr,
            "ndcg": dcg / idcg if idcg else 0.0}


def run_one(q: dict, variant: str) -> dict[str, Any]:
    cutoff = to_ts(q["cutoff"]) if q["cutoff"] else None
    t = time.perf_counter()
    if variant in ("D_chronoiq", "E_chronoiq_fast", "F_chronoiq_single"):
        mode = {"D_chronoiq": "full", "E_chronoiq_fast": "fast", "F_chronoiq_single": "single"}[variant]
        st = investigate(q["question"], q["incident_id"], cutoff, mode=mode)
        rep = st["report"]
        answer = rep.answer + "\n" + "\n".join(f"- {f.text} {''.join('[' + c + ']' for c in f.citations)}" for f in rep.findings)
        evidence, abstain, usage = st["evidence"], rep.abstain, st["usage_summary"]
        hyps = st["assessment"].hypotheses if st.get("assessment") else []
        leading = next((h for h in hyps if h.hypothesis_id == rep.leading_hypothesis_id), None)
        extra = {"leading_hypothesis": leading.statement if leading else None, "leading_status": leading.status if leading else None,
                 "hypotheses": [{"statement": h.statement, "status": h.status} for h in hyps],
                 "iterations": st.get("iteration", 0), "node_ms": st.get("node_ms")}
    else:
        r = simple_rag(q["question"], q["incident_id"], cutoff, variant)
        answer, evidence, abstain, usage, extra = r["answer"], r["evidence"], r["abstain"], r["usage_summary"], {}
    total_ms = (time.perf_counter() - t) * 1000

    labels = {e.label: e for e in evidence}
    cited = set(CITE.findall(answer))
    invalid = [c for c in cited if c not in labels]
    leaked_ctx = [e.doc_id for e in evidence if cutoff is not None and e.observed_ts > cutoff]
    leaked_cited = [labels[c].doc_id for c in cited if c in labels and cutoff is not None and labels[c].observed_ts > cutoff]

    j = judge(q, answer, evidence)
    claims = j.claims
    return {
        "id": q["id"], "category": q["category"], "variant": variant, "question": q["question"], "cutoff": q["cutoff"],
        "answer": answer, "abstain_flag": abstain, "evidence_doc_ids": [e.doc_id for e in evidence],
        "retrieval": retrieval_metrics([e.doc_id for e in evidence], q["expected_doc_ids"]),
        "leaked_context_docs": leaked_ctx, "leaked_cited_docs": leaked_cited,
        "citations": sorted(cited), "invalid_citations": invalid,
        "correctness": j.correctness, "faithfulness": (sum(c.supported_by_evidence for c in claims) / len(claims)) if claims else None,
        "unsupported_claims": [c.claim for c in claims if not c.supported_by_evidence],
        "abstained": j.abstained or abstain, "should_abstain": q["should_abstain"],
        "contradicted_found": j.contradicted_hypotheses, "contradicted_expected": q["expected_contradicted"],
        "expected_status": q["expected_status"], "total_ms": round(total_ms), "usage": usage, "judge_notes": j.notes, **extra,
    }


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def _pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    return round(xs[min(len(xs) - 1, math.ceil(p * len(xs)) - 1)])


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p and round(p, 3), "recall": r and round(r, 3), "f1": f1 and round(f1, 3), "tp": tp, "fp": fp, "fn": fn}


def _score_found(rows, found_of) -> dict:
    """Alias-aware: recall over the hypotheses the question expects; precision over everything the
    corpus actually contradicts (CONTRADICTED_IN_CORPUS)."""
    import re
    from evaluation.benchmark_data import CONTRADICTED_IN_CORPUS
    inc = {q["id"]: q["incident_id"] for q in load()}
    tp = fp = fn = 0
    for r in rows:
        pats = CONTRADICTED_IN_CORPUS.get(inc[r["id"]], {})
        found = [f.lower() for f in found_of(r)]
        for e in r["contradicted_expected"]:
            hit = any(re.search(pats.get(e, re.escape(e)), f) for f in found)
            tp, fn = tp + hit, fn + (not hit)
        fp += sum(1 for f in found if not any(re.search(p, f) for p in pats.values()))
    return _prf(tp, fp, fn)


def contradiction_prf(rows) -> dict:
    """Judge-extracted contradicted hypotheses (works for every variant)."""
    return _score_found(rows, lambda r: r["contradicted_found"])


STRUCTURED_EXCLUDE = {"C5"}


def contradiction_structured(rows) -> dict | None:
    """Deterministic, agents only: hypotheses the system itself labelled 'Contradicted'."""
    # C5 asks whether anyone retracted a statement (a meta question): its hypotheses describe the retraction,
    # not competing causes, so status-based scoring does not apply. Excluded here only (judge metric keeps it).
    rows = [r for r in rows if "hypotheses" in r and r["id"] not in STRUCTURED_EXCLUDE]
    if not rows:
        return None
    return _score_found(rows, lambda r: [h["statement"] for h in r["hypotheses"] if h["status"] == "Contradicted"])


def contradiction_v1(rows) -> dict:
    """Original exact-keyword metric, kept for comparison (penalised aliases and correct extra contradictions)."""
    tp = fp = fn = 0
    for r in rows:
        exp = [e.lower() for e in r["contradicted_expected"]]
        found = [f.lower() for f in r["contradicted_found"]]
        match = lambda a, b: any(w in b for w in a.split()) and (a in b or b in a or any(t in b for t in a.split() if len(t) > 3))
        tp_r = sum(1 for e in exp if any(match(e, f) for f in found))
        tp += tp_r
        fn += len(exp) - tp_r
        fp += sum(1 for f in found if not any(match(e, f) for e in exp))
    return _prf(tp, fp, fn)


def summarize(rows: list[dict]) -> dict:
    out = {}
    for v in VARIANTS:
        rs = [r for r in rows if r["variant"] == v]
        if not rs:
            continue
        ret = [r["retrieval"] for r in rs if r["retrieval"]]
        temporal = [r for r in rs if r["cutoff"]]
        total_ctx = sum(len(r["evidence_doc_ids"]) for r in temporal)
        cites = sum(len(r["citations"]) for r in rs)
        subjects = {q["id"]: q["status_subject"] for q in load()}

        def subject_status(r):
            words = subjects.get(r["id"]) or []
            h = next((h for h in r.get("hypotheses", []) if words and all(w in h["statement"].lower() for w in words)), None)
            return h["status"] if h else "(no matching hypothesis)"
        status_rows = [r for r in rs if r.get("expected_status") and subjects.get(r["id"]) and "hypotheses" in r]
        lat = [r["total_ms"] for r in rs]
        out[v] = {
            "n": len(rs),
            "recall@10": _mean([m["recall"] for m in ret]), "precision@10": _mean([m["precision"] for m in ret]),
            "mrr": _mean([m["mrr"] for m in ret]), "ndcg@10": _mean([m["ndcg"] for m in ret]),
            "correctness": _mean([r["correctness"] for r in rs]),
            "faithfulness": _mean([r["faithfulness"] for r in rs]),
            "citation_validity": round(1 - sum(len(r["invalid_citations"]) for r in rs) / cites, 3) if cites else None,
            "context_leakage_rate": round(sum(len(r["leaked_context_docs"]) for r in temporal) / total_ctx, 3) if total_ctx else None,
            "questions_with_cited_future_evidence": sum(1 for r in temporal if r["leaked_cited_docs"]),
            "temporal_questions": len(temporal),
            "abstention_accuracy": _mean([1.0 if r["abstained"] == r["should_abstain"] else 0.0 for r in rs]),
            "appropriate_abstention_rate": _mean([1.0 if r["abstained"] else 0.0 for r in rs if r["should_abstain"]]),
            "false_abstention_rate": _mean([1.0 if r["abstained"] else 0.0 for r in rs if not r["should_abstain"]]),
            "contradiction": contradiction_prf([r for r in rs if r["contradicted_expected"]]),
            "contradiction_structured": contradiction_structured([r for r in rs if r["contradicted_expected"]]),
            "contradiction_v1_keyword": contradiction_v1([r for r in rs if r["contradicted_expected"]]),
            "status_accuracy": _mean([1.0 if subject_status(r) == r["expected_status"] else 0.0 for r in status_rows]) if status_rows else None,
            "status_detail": {r["id"]: f"{subject_status(r)} (expected {r['expected_status']})" for r in status_rows},
            "latency_p50_ms": _pct(lat, 0.5), "latency_p95_ms": _pct(lat, 0.95),
            "model_calls_mean": _mean([r["usage"]["model_calls"] for r in rs]),
            "tokens_mean": _mean([r["usage"]["input_tokens"] + r["usage"]["output_tokens"] for r in rs]),
            "by_category": {c: {"correctness": _mean([r["correctness"] for r in rs if r["category"] == c]),
                                "recall@10": _mean([r["retrieval"]["recall"] for r in rs if r["category"] == c and r["retrieval"]])}
                            for c in sorted({r["category"] for r in rs})},
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--ids", default="")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fresh", action="store_true", help="discard previous results")
    args = ap.parse_args()
    s = get_settings()
    s.require("openrouter_api_key", "pinecone_api_key")
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    if args.fresh and RESULTS.exists():
        RESULTS.unlink()
    done = set()
    if RESULTS.exists():
        done = {(r["id"], r["variant"]) for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
    qs = [q for q in load() if not args.ids or q["id"] in args.ids.split(",")]
    jobs = [(q, v) for q in qs for v in args.variants.split(",") if (q["id"], v) not in done]
    print(f"running {len(jobs)} jobs ({len(done)} cached)")
    with ThreadPoolExecutor(args.workers) as ex, open(RESULTS, "a", encoding="utf-8") as f:
        futs = {ex.submit(run_one, q, v): (q["id"], v) for q, v in jobs}
        for fut in as_completed(futs):
            qid, v = futs[fut]
            try:
                row = fut.result()
                f.write(json.dumps(row) + "\n")
                f.flush()
                print(f"{qid:3} {v:18} correct={row['correctness']} faith={row['faithfulness']} ms={row['total_ms']}")
            except Exception as exc:
                print(f"{qid:3} {v:18} FAILED {type(exc).__name__}: {exc}")
    rows = [json.loads(x) for x in RESULTS.read_text(encoding="utf-8").splitlines()]
    summary = {"models": {"answer": s.openrouter_model, "fast_and_judge": s.openrouter_fast_model,
                          "dense": s.dense_model, "sparse": s.sparse_model, "rerank": s.rerank_model},
               "settings": {"retrieval_top_k": s.retrieval_top_k, "final_top_k": s.final_top_k, "rrf_k": s.rrf_k,
                            "graph_max_hops": s.graph_max_hops, "max_iterations": s.max_iterations},
               "questions": len(qs), "variants": summarize(rows)}
    (EVAL_DIR / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary["variants"], indent=1))


if __name__ == "__main__":
    main()

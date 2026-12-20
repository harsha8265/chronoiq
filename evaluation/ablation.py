"""Retrieval-only ablation (no LLM): isolates each retrieval component on the 25 benchmark questions.

Every configuration uses the raw question as its only query, so planner query expansion is excluded.
Writes data/evaluation/ablation.json and ablation_report.md.
Usage: python -m evaluation.ablation
"""
from __future__ import annotations

import json
import time

from config import EVAL_DIR, get_settings
from evaluation.benchmark_data import load
from evaluation.run import retrieval_metrics
from models.timeutil import to_ts
from retrieval.core import RetrievalConfig, chunk_store, graph_expand, retrieve

CONFIGS = {
    "dense": RetrievalConfig(dense=True, sparse=False, temporal=False, graph=False, rerank=False),
    "sparse": RetrievalConfig(dense=False, sparse=True, temporal=False, graph=False, rerank=False),
    "hybrid_rrf": RetrievalConfig(dense=True, sparse=True, temporal=False, graph=False, rerank=False),
    "hybrid+temporal": RetrievalConfig(dense=True, sparse=True, temporal=True, graph=False, rerank=False),
    "hybrid+temporal+rerank": RetrievalConfig(dense=True, sparse=True, temporal=True, graph=False, rerank=True),
    "hybrid+temporal+graph": RetrievalConfig(dense=True, sparse=True, temporal=True, graph=True, rerank=False),
    "hybrid+temporal+graph+rerank": RetrievalConfig(dense=True, sparse=True, temporal=True, graph=True, rerank=True),
}


def graph_only(q: dict, cutoff: int | None) -> list[str]:
    """Pure graph retrieval: seeds are only the entities named in the question (no vector search)."""
    docs, _ = graph_expand([], q["question"], cutoff, q["incident_id"], get_settings().graph_max_hops, limit=10)
    return [d for d, _ in docs]


def main() -> None:
    store = chunk_store()
    qs = load()
    rows = []
    for q in qs:
        cutoff = to_ts(q["cutoff"]) if q["cutoff"] else None
        for name, cfg in CONFIGS.items():
            t = time.perf_counter()
            res = retrieve([q["question"]], q["incident_id"], cutoff, cfg)
            docs = [e.doc_id for e in res.evidence]
            rows.append({"id": q["id"], "category": q["category"], "config": name, "docs": docs,
                         "graph_docs": [e.doc_id for e in res.evidence if "graph" in e.methods],
                         "ms": round((time.perf_counter() - t) * 1000),
                         "leaked": [d for d in docs if cutoff and next(c for c in store.values() if c.doc_id == d).observed_ts > cutoff],
                         "metrics": retrieval_metrics(docs, q["expected_doc_ids"])})
        docs = graph_only(q, cutoff)
        rows.append({"id": q["id"], "category": q["category"], "config": "graph_only", "docs": docs, "graph_docs": docs,
                     "ms": 0, "leaked": [d for d in docs if cutoff and next(c for c in store.values() if c.doc_id == d).observed_ts > cutoff],
                     "metrics": retrieval_metrics(docs, q["expected_doc_ids"])})
        print(q["id"], "done")

    names = list(CONFIGS) + ["graph_only"]
    summary = {}
    for n in names:
        rs = [r for r in rows if r["config"] == n and r["metrics"]]
        temporal_ctx = [r for r in rows if r["config"] == n and next(q for q in qs if q["id"] == r["id"])["cutoff"]]
        summary[n] = {k: round(sum(r["metrics"][k] for r in rs) / len(rs), 3) for k in ("recall", "precision", "mrr", "ndcg")}
        summary[n]["leaked_docs_on_cutoff_questions"] = sum(len(r["leaked"]) for r in temporal_ctx)
        summary[n]["by_category_recall"] = {c: round(sum(r["metrics"]["recall"] for r in rs if r["category"] == c) /
                                                     max(1, len([r for r in rs if r["category"] == c])), 3)
                                            for c in sorted({r["category"] for r in rs})}

    # Per-question: when does graph expansion win / lose vs the same pipeline without it?
    gt = {q["id"]: set(q["expected_doc_ids"]) for q in qs}
    def per_q(a: str, b: str) -> list[dict]:
        out = []
        for q in qs:
            ra = next(r for r in rows if r["id"] == q["id"] and r["config"] == a)
            rb = next(r for r in rows if r["id"] == q["id"] and r["config"] == b)
            if not gt[q["id"]]:
                continue
            gained = sorted((set(rb["docs"]) - set(ra["docs"])) & gt[q["id"]])
            lost = sorted((set(ra["docs"]) - set(rb["docs"])) & gt[q["id"]])
            if gained or lost:
                out.append({"id": q["id"], "category": q["category"], "gained_relevant": gained, "lost_relevant": lost,
                            "graph_paths_used": rb["graph_docs"]})
        return out

    result = {"configs": summary, "graph_vs_no_graph_reranked": per_q("hybrid+temporal+rerank", "hybrid+temporal+graph+rerank"),
              "graph_vs_no_graph_unreranked": per_q("hybrid+temporal", "hybrid+temporal+graph"),
              "rerank_effect": per_q("hybrid+temporal+graph", "hybrid+temporal+graph+rerank"),
              "graph_only_vs_dense": per_q("dense", "graph_only"), "rows": rows}
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / f"ablation_top{get_settings().retrieval_top_k}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items()}, indent=1))
    for k in ("graph_vs_no_graph_reranked", "graph_vs_no_graph_unreranked", "rerank_effect", "graph_only_vs_dense"):
        print(k, json.dumps([{x: y for x, y in d.items() if x != "graph_paths_used"} for d in result[k]]))


if __name__ == "__main__":
    main()

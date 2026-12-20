"""Fixed-size vs document-aware chunking, same questions, same retrieval (hybrid + temporal + rerank).

Fixed-size: per incident scope, records are concatenated in observation order and cut into 128-token windows
(16 overlap) that ignore record boundaries. A window inherits observed_ts = MAX of the records it touches
(the only leak-free choice), which delays early evidence. Indexed in a separate namespace of the same indexes.
Usage: python -m evaluation.chunking_ablation
"""
from __future__ import annotations

import dataclasses
import json

from config import EVAL_DIR, get_settings
from evaluation.benchmark_data import load
from evaluation.run import retrieval_metrics
from ingestion import pinecone_indexer as P
from ingestion.processing import _ENC, clean_text, dedupe, load_documents
from models.timeutil import to_ts
from retrieval.core import build_filter, pinecone_search, rrf_fuse

WINDOW, OVERLAP = 128, 16
NAMESPACE = "chronoiq-fixed"


def fixed_chunks() -> dict[str, dict]:
    docs = dedupe(load_documents())
    out: dict[str, dict] = {}
    for scope in sorted({d.incident_id for d in docs}):
        ds = sorted((d for d in docs if d.incident_id == scope), key=lambda d: (d.observed_ts, d.doc_id))
        toks, owner = [], []
        for d in ds:
            t = _ENC.encode(clean_text(f"[{d.source_type} {d.source_id}] {d.title}\n{d.text}") + "\n")
            toks += t
            owner += [d] * len(t)
        i = n = 0
        while i < len(toks):
            span = owner[i:i + WINDOW]
            cid = f"FIX-{scope}-{n:03d}"
            out[cid] = {"_id": cid, "chunk_text": _ENC.decode(toks[i:i + WINDOW]), "incident_id": scope,
                        "doc_ids": sorted({d.doc_id for d in span}), "observed_ts": max(d.observed_ts for d in span),
                        "event_ts": min(d.event_ts for d in span)}
            n += 1
            if i + WINDOW >= len(toks):
                break
            i += WINDOW - OVERLAP
    return out


def search(chunks: dict, q: str, inc: str, cutoff: int | None, s) -> list[str]:
    flt = build_filter(inc, cutoff)
    rankings = {"dense": pinecone_search(s.dense_index, q, s.retrieval_top_k, flt, s),
                "sparse": pinecone_search(s.sparse_index, q, s.retrieval_top_k, flt, s)}
    fused = [c for c, *_ in rrf_fuse(rankings, s.rrf_k)][: s.retrieval_top_k + 8]
    res = P.client().inference.rerank(model=s.rerank_model, query=q, top_n=min(s.final_top_k, len(fused)),
                                      documents=[{"id": c, "text": chunks[c]["chunk_text"]} for c in fused],
                                      rank_fields=["text"], return_documents=False)
    return [fused[r.index] for r in res.data]


def main() -> None:
    s = dataclasses.replace(get_settings(), namespace=NAMESPACE)
    chunks = fixed_chunks()
    for name in (s.dense_index, s.sparse_index):
        idx = P.index(name)
        recs = [{k: v for k, v in c.items()} for c in chunks.values()]
        for i in range(0, len(recs), 90):
            idx.upsert_records(namespace=NAMESPACE, records=recs[i:i + 90])
    print("fixed chunks:", len(chunks), "freshness:", P.wait_until_searchable(list(chunks), s=s))

    rows = []
    for q in load():
        if not q["expected_doc_ids"]:
            continue
        cutoff = to_ts(q["cutoff"]) if q["cutoff"] else None
        hits = search(chunks, q["question"], q["incident_id"], cutoff, s)
        covered = [d for c in hits for d in chunks[c]["doc_ids"]]
        # Expected docs that exist at the cutoff but sit in a window whose observed_ts was pushed past it
        delayed = [d for d in q["expected_doc_ids"] if cutoff and
                   all(ch["observed_ts"] > cutoff for ch in chunks.values() if d in ch["doc_ids"])]
        rows.append({"id": q["id"], "category": q["category"], "hits": hits, "docs_covered": covered,
                     "metrics": retrieval_metrics(covered, q["expected_doc_ids"]),
                     "context_tokens": sum(len(_ENC.encode(chunks[c]["chunk_text"])) for c in hits),
                     "expected_docs_unavailable_due_to_window": delayed})
    n = len(rows)
    summary = {"fixed_size_128": {
        "chunks": len(chunks),
        "recall@10_doc_coverage": round(sum(r["metrics"]["recall"] for r in rows) / n, 3),
        "mrr": round(sum(r["metrics"]["mrr"] for r in rows) / n, 3),
        "mean_docs_per_chunk": round(sum(len(c["doc_ids"]) for c in chunks.values()) / len(chunks), 2),
        "mean_context_tokens": round(sum(r["context_tokens"] for r in rows) / n),
        "expected_docs_made_unavailable_at_cutoff": sum(len(r["expected_docs_unavailable_due_to_window"]) for r in rows)}}
    (EVAL_DIR / "chunking_ablation.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    print(json.dumps(summary, indent=1))
    print("unavailable:", [(r["id"], r["expected_docs_unavailable_due_to_window"]) for r in rows if r["expected_docs_unavailable_due_to_window"]])


if __name__ == "__main__":
    main()

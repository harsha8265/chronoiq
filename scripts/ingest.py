"""Generate data -> clean/chunk -> build graph -> create Pinecone indexes -> upsert -> verify.

Usage:
  python -m scripts.ingest            # full batch ingest (idempotent)
  python -m scripts.ingest --verify   # verification queries only
  python -m scripts.ingest --incremental DOC-024   # re-upsert one doc and measure freshness
"""
from __future__ import annotations

import argparse
import json
import logging
import time

from config import EVAL_DIR, get_settings
from ingestion import dataset_generator, graph_builder, processing
from ingestion import pinecone_indexer as P
from models.timeutil import to_ts
from retrieval.core import build_filter, chunk_store, pinecone_search

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


def verify() -> dict:
    s = get_settings()
    store = chunk_store()
    out: dict = {"dense_count": P.namespace_count(s.dense_index), "sparse_count": P.namespace_count(s.sparse_index),
                 "expected": len(store)}
    q = "What caused ERR_DB_042 after deployment v2.4.1?"
    out["dense_top5"] = pinecone_search(s.dense_index, q, 5, None, s)
    out["sparse_top5"] = pinecone_search(s.sparse_index, q, 5, None, s)
    out["incident_filter_ok"] = all(store[c].incident_id in ("INC-002", "GLOBAL") for c in
                                    pinecone_search(s.dense_index, "login failures 401", 10, build_filter("INC-002"), s))
    cutoff = to_ts("2026-12-15T10:25:00Z")
    hits = pinecone_search(s.dense_index, "orders-db connection pool cap reached", 20, build_filter("INC-001", cutoff), s)
    hits += pinecone_search(s.sparse_index, "orders-db connection pool cap reached", 20, build_filter("INC-001", cutoff), s)
    out["temporal_hits"] = len(hits)
    out["temporal_leaks"] = [c for c in hits if store[c].observed_ts > cutoff]
    out["DOC-019_hidden_at_1025"] = not any(c.startswith("DOC-019") for c in hits)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--incremental", nargs="*")
    args = ap.parse_args()
    if not args.verify and args.incremental is None:
        dataset_generator.main()
        chunks = processing.build_chunks()
        processing.save_chunks(chunks)
        graph_builder.save_graph(graph_builder.build_graph())
        chunk_store.cache_clear()
        print("indexes:", P.ensure_indexes())
        t = time.perf_counter()
        n = P.upsert_chunks(chunks)
        print(f"upserted {n} records to each index in {time.perf_counter() - t:.1f}s")
        fresh = P.wait_until_searchable([c.chunk_id for c in chunks])
        print("seconds until all records fetchable:", fresh)
    elif args.incremental is not None:
        ids = set(args.incremental)
        chunks = [c for c in processing.build_chunks() if c.doc_id in ids]
        P.upsert_chunks(chunks)
        fresh = P.wait_until_searchable([c.chunk_id for c in chunks])
        print("incremental freshness (s):", fresh)
        EVAL_DIR.mkdir(parents=True, exist_ok=True)
        (EVAL_DIR / "freshness.json").write_text(json.dumps({"docs": sorted(ids), "seconds": fresh}, indent=1))
    result = verify()
    print(json.dumps(result, indent=1))
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / "ingestion_verification.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()

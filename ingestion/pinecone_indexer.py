"""Pinecone integrated-embedding indexes (dense llama-text-embed-v2 + sparse pinecone-sparse-english-v0).

Both indexes receive the same records with the same `_id` (= chunk_id), so dense and sparse hits fuse
on a stable key. Upserts are idempotent: re-ingesting overwrites by id.
"""
from __future__ import annotations

import logging
import time
from functools import lru_cache

from pinecone import Pinecone

from config import Settings, get_settings
from models.core import Chunk

log = logging.getLogger("chronoiq.indexer")
BATCH = 90  # integrated upsert limit is 96 records per request


@lru_cache(maxsize=1)
def client() -> Pinecone:
    s = get_settings()
    s.require("pinecone_api_key")
    return Pinecone(api_key=s.pinecone_api_key)


def ensure_indexes(s: Settings | None = None) -> dict[str, str]:
    s = s or get_settings()
    pc = client()
    existing = {i["name"] for i in pc.list_indexes()}
    status = {}
    for name, model in ((s.dense_index, s.dense_model), (s.sparse_index, s.sparse_model)):
        if name in existing:
            status[name] = "exists"
            continue
        pc.create_index_for_model(name=name, cloud=s.pinecone_cloud, region=s.pinecone_region,
                                  embed={"model": model, "field_map": {"text": "chunk_text"}})
        status[name] = "created"
    for name in (s.dense_index, s.sparse_index):
        for _ in range(60):
            if pc.describe_index(name).status["ready"]:
                break
            time.sleep(2)
    return status


@lru_cache(maxsize=4)
def index(name: str):
    pc = client()
    return pc.Index(host=pc.describe_index(name).host)


def upsert_chunks(chunks: list[Chunk], s: Settings | None = None) -> int:
    s = s or get_settings()
    records = [c.pinecone_record() for c in chunks]
    for name in (s.dense_index, s.sparse_index):
        idx = index(name)
        for i in range(0, len(records), BATCH):
            for attempt in range(5):
                try:
                    idx.upsert_records(namespace=s.namespace, records=records[i:i + BATCH])
                    break
                except Exception as exc:  # rate limits on starter tier
                    if attempt == 4:
                        raise
                    log.warning("upsert retry %s on %s: %s", attempt + 1, name, type(exc).__name__)
                    time.sleep(2 ** attempt * 3)
    return len(records)


def namespace_count(name: str, s: Settings | None = None) -> int:
    s = s or get_settings()
    stats = index(name).describe_index_stats()
    ns = stats.namespaces.get(s.namespace) if stats.namespaces else None
    return int(ns.vector_count) if ns else 0


def wait_until_searchable(chunk_ids: list[str], timeout_s: float = 120, s: Settings | None = None) -> dict[str, float]:
    """Freshness check: seconds until every id is fetchable in both indexes."""
    s = s or get_settings()
    out = {}
    for name in (s.dense_index, s.sparse_index):
        t0 = time.perf_counter()
        idx = index(name)
        while time.perf_counter() - t0 < timeout_s:
            found = set()
            for i in range(0, len(chunk_ids), 100):
                found |= set(idx.fetch(ids=chunk_ids[i:i + 100], namespace=s.namespace).vectors.keys())
            if found >= set(chunk_ids):
                break
            time.sleep(1)
        out[name] = round(time.perf_counter() - t0, 2)
    return out

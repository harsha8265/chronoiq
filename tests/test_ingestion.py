import pytest

from ingestion.dataset_generator import generate
from ingestion.processing import build_chunks, chunk_document, clean_text, dedupe, split_tokens
from models.core import Document
from models.timeutil import iso, to_ts


def test_timestamp_normalisation_to_utc():
    assert iso(to_ts("2026-12-15T05:00:00-05:00")) == "2026-12-15T10:00:00Z"
    assert to_ts("2026-12-15T10:00:00") == to_ts("2026-12-15T10:00:00Z")


def test_observed_before_event_rejected():
    with pytest.raises(ValueError):
        Document(doc_id="X", source_type="slack", source_id="s", incident_id="I", title="t", text="x", author="a",
                 event_time="2026-12-15T10:00:00Z", observed_time="2026-12-15T09:00:00Z")


def test_dataset_is_deterministic_and_benchmark_free():
    d1, e1 = generate()
    d2, e2 = generate()
    assert [d.model_dump() for d in d1] == [d.model_dump() for d in d2]
    assert 50 <= len(d1) <= 100 and len({d.incident_id for d in d1} - {"GLOBAL"}) >= 3
    corpus = " ".join(d.text for d in d1).lower()
    assert "expected_doc_ids" not in corpus and "ground_truth" not in corpus


def test_clean_preserves_identifiers():
    out = clean_text("<b>ERR_DB_042</b> &amp; db.pool.max_size   v2.4.1\n\n\nSent from my phone")
    assert out == "ERR_DB_042 & db.pool.max_size v2.4.1"


def test_dedupe_drops_exact_duplicates():
    docs, _ = generate()
    assert len(dedupe(docs + [docs[0]])) == len(dedupe(docs))


def test_split_tokens_overlap_and_short_unit():
    assert split_tokens("short log line") == ["short log line"]
    long = " ".join(f"word{i}" for i in range(2000))
    parts = split_tokens(long, 200, 50)
    assert len(parts) > 1 and parts[0].split()[-1] in parts[1]


def test_chunks_carry_citation_metadata():
    chunks = build_chunks()
    c = next(c for c in chunks if c.doc_id == "DOC-019")
    rec = c.pinecone_record()
    assert rec["_id"] == "DOC-019#c0" and rec["observed_ts"] > rec["event_ts"]
    assert "[monitoring METRIC-BACKFILL-orders-db]" in rec["chunk_text"]


def test_long_document_chunking():
    docs, _ = generate()
    d = docs[0].model_copy(update={"text": "pool " * 1500})
    assert len(chunk_document(d)) >= 3

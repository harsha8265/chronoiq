"""Mandatory temporal regression tests: delayed observations must not leak before they are observable."""
import pytest

from ingestion.graph_builder import build_graph, eligible_subgraph
from models.timeutil import to_ts
from retrieval.core import (TemporalLeakError, build_filter, chunk_store, graph_expand, to_evidence,
                            validate_temporal)

AT_1025 = to_ts("2026-12-15T10:25:00Z")
AT_1040 = to_ts("2026-12-15T10:40:00Z")


def test_pinecone_filter_shape():
    f = build_filter("INC-001", AT_1025)
    assert f == {"$and": [{"incident_id": {"$in": ["INC-001", "GLOBAL"]}}, {"observed_ts": {"$lte": AT_1025}}]}
    assert build_filter(None, None) is None


def test_delayed_observation_excluded_from_retrieval():
    # DOC-019: event 10:00, observed 10:35. Must not be usable at 10:25.
    store = chunk_store()
    ev = [to_evidence(store["DOC-019#c0"]), to_evidence(store["DOC-013#c0"])]
    kept = validate_temporal(ev, AT_1025)
    assert [e.doc_id for e in kept] == ["DOC-013"]
    with pytest.raises(TemporalLeakError):
        validate_temporal(ev, AT_1025, strict=True)
    assert len(validate_temporal(ev, AT_1040)) == 2


def test_graph_cutoff_excludes_delayed_nodes_and_edges():
    sub = eligible_subgraph(build_graph(), AT_1025)
    assert "doc:DOC-019" not in sub and "doc:DOC-011" not in sub
    assert "evt:EVT-002" not in sub  # config push known only at 10:38
    for *_, a in sub.edges(data=True):
        assert a["observed_ts"] <= AT_1025


def test_inferred_edge_waits_for_all_sources():
    g = build_graph()
    edge = g.get_edge_data("evt:EVT-002", "evt:EVT-005")["POSSIBLY_CAUSED"]
    assert edge["kind"] == "inference" and edge["observed_ts"] == to_ts("2026-12-15T10:38:00Z")
    assert not eligible_subgraph(g, AT_1025).has_edge("evt:EVT-002", "evt:EVT-005")
    assert eligible_subgraph(g, AT_1040).has_edge("evt:EVT-002", "evt:EVT-005")


def test_graph_expansion_respects_cutoff():
    docs_early, edges = graph_expand(["DOC-013", "DOC-014"], "orders-db pool ERR_DB_042", AT_1025, "INC-001")
    assert "DOC-019" not in [d for d, _ in docs_early] and "DOC-011" not in [d for d, _ in docs_early]
    assert all(e["observed_ts"] <= AT_1025 for e in edges)
    docs_late, _ = graph_expand(["DOC-013", "DOC-014"], "orders-db pool ERR_DB_042", AT_1040, "INC-001", limit=20)
    assert "DOC-019" in [d for d, _ in docs_late]


def test_graph_edges_have_provenance():
    for *_, a in build_graph().edges(data=True):
        assert a["source_docs"] and a["provenance"] and a["kind"] in {"fact", "inference"}


def test_timeline_respects_cutoff():
    from agents.investigators import timeline
    rows = timeline("INC-001", AT_1025, set())
    ids = {r["event_id"] for r in rows}
    assert "EVT-004" not in ids and "EVT-002" not in ids and "EVT-008" in ids

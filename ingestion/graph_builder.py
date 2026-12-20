"""Temporal knowledge graph (NetworkX MultiDiGraph).

Every node and edge carries `observed_ts`: the earliest moment it could have been known.
Edges also carry `source_docs`, `provenance` (rule name) and `kind` ("fact" or "inference").
An edge derived from several documents is only available once ALL of them are observed
(observed_ts = max of its sources). No benchmark labels or root-cause answers are used.
"""
from __future__ import annotations

import json
import re
from itertools import combinations

import networkx as nx

from config import GRAPH_DIR
from ingestion.processing import dedupe, load_documents, load_events
from models.core import Document, Event

CAUSE_EVENT_TYPES = {"configuration_change", "deployment"}
EFFECT_EVENT_TYPES = {"alert", "error", "customer_report"}
CAUSAL_WINDOW_S = 3 * 3600


def entity_type(name: str) -> str:
    if re.fullmatch(r"(ERR|AUTH|PAY)_[A-Z0-9_]+", name):
        return "ErrorCode"
    if re.fullmatch(r"v\d+\.\d+\.\d+|CFG-\d+|KEYROT-\d+", name):
        return "Deployment"
    if "." in name or name in {"jwks"} or name.startswith("k-20"):
        return "Configuration"
    if name.endswith(("-service", "-gateway", "-db", "-replica")) or name in {"waf"}:
        return "Service"
    return "Entity"


def _add_edge(g: nx.MultiDiGraph, u: str, v: str, rel: str, docs: list[Document] | list[str], provenance: str,
              kind: str = "fact", doc_index: dict[str, Document] | None = None) -> None:
    ids = [d if isinstance(d, str) else d.doc_id for d in docs]
    idx = doc_index or {}
    ts = max(idx[i].observed_ts if i in idx else g.nodes[f"doc:{i}"]["observed_ts"] for i in ids)
    g.add_edge(u, v, key=rel, rel=rel, source_docs=ids, observed_ts=ts, provenance=provenance, kind=kind)


def _node(g: nx.MultiDiGraph, nid: str, ntype: str, label: str, observed_ts: int, **attrs) -> None:
    if nid in g:
        g.nodes[nid]["observed_ts"] = min(g.nodes[nid]["observed_ts"], observed_ts)
    else:
        g.add_node(nid, ntype=ntype, label=label, observed_ts=observed_ts, **attrs)


def build_graph(docs: list[Document] | None = None, events: list[Event] | None = None) -> nx.MultiDiGraph:
    docs = docs if docs is not None else dedupe(load_documents())
    events = events if events is not None else load_events()
    idx = {d.doc_id: d for d in docs}
    g = nx.MultiDiGraph()

    for d in docs:
        dn = f"doc:{d.doc_id}"
        _node(g, dn, "Document", f"{d.source_id}", d.observed_ts, doc_id=d.doc_id, incident_id=d.incident_id,
              source_type=d.source_type)
        _node(g, f"person:{d.author}", "Person", d.author, d.observed_ts)
        _add_edge(g, f"person:{d.author}", dn, "AUTHORED", [d], "document.author", doc_index=idx)
        if d.incident_id != "GLOBAL":
            _node(g, f"incident:{d.incident_id}", "Incident", d.incident_id, d.observed_ts)
            _add_edge(g, dn, f"incident:{d.incident_id}", "REPORTED_IN", [d], "document.incident_id", doc_index=idx)
        for ent in d.entities:
            en = f"ent:{ent}"
            _node(g, en, entity_type(ent), ent, d.observed_ts)
            _add_edge(g, dn, en, "MENTIONS", [d], "document.entities", doc_index=idx)
        if d.supersedes:
            _add_edge(g, dn, f"doc:{d.supersedes}", "SUPERSEDES", [d], "document.supersedes", doc_index=idx)
        # DEPENDS_ON facts parsed from architecture records: "X DEPENDS_ON a, b and c."
        if d.source_type == "adr":
            for m in re.finditer(r"([\w-]+) DEPENDS_ON ([^.]+)\.", d.text.replace("\n", " ")):
                src = m.group(1)
                for tgt in re.split(r",\s*|\s+and\s+", m.group(2)):
                    tgt = tgt.replace("the external ", "").replace(" gateway", "-gateway").strip().lower()
                    tgt = "payflow-gateway" if tgt.startswith("payflow") else tgt
                    if tgt:
                        _node(g, f"ent:{tgt}", "Service", tgt, d.observed_ts)
                        _node(g, f"ent:{src}", "Service", src, d.observed_ts)
                        _add_edge(g, f"ent:{src}", f"ent:{tgt}", "DEPENDS_ON", [d], "adr.depends_on_parser", doc_index=idx)

    for e in events:
        en = f"evt:{e.event_id}"
        _node(g, en, "Event", e.content, e.observed_ts, event_type=e.event_type, event_ts=e.event_ts,
              incident_id=e.incident_id, status=e.status, doc_id=e.source_document_id)
        _add_edge(g, en, f"doc:{e.source_document_id}", "REPORTED_IN", [e.source_document_id], "event.source", doc_index=idx)
        _node(g, f"ent:{e.entity}", entity_type(e.entity), e.entity, e.observed_ts)
        _add_edge(g, en, f"ent:{e.entity}", "AFFECTS", [e.source_document_id], "event.entity", doc_index=idx)
        prop = e.attributes.get("property")
        if prop:
            _node(g, f"ent:{prop}", "Configuration", prop, e.observed_ts)
            _add_edge(g, en, f"ent:{prop}", "MODIFIES", [e.source_document_id], "event.attributes.property", doc_index=idx)
        if e.event_type == "deployment" and e.attributes.get("version"):
            vn = f"ent:{e.attributes['version']}"
            _node(g, vn, "Deployment", e.attributes["version"], e.observed_ts)
            _add_edge(g, vn, f"ent:{e.entity}", "DEPLOYED_IN", [e.source_document_id], "event.deployment", doc_index=idx)
        if e.event_type == "hypothesis_stated":
            hn = f"hyp:{e.attributes['hypothesis']}"
            _node(g, hn, "Hypothesis", e.attributes["hypothesis"], e.observed_ts, origin="human claim")
            _add_edge(g, f"doc:{e.source_document_id}", hn, "PROPOSES", [e.source_document_id], "event.hypothesis_stated", doc_index=idx)

    # PRECEDED (fact) and POSSIBLY_CAUSED (rule-based inference) within each incident
    by_inc: dict[str, list[Event]] = {}
    for e in events:
        by_inc.setdefault(e.incident_id, []).append(e)
    for inc_events in by_inc.values():
        ordered = sorted(inc_events, key=lambda x: (x.event_ts, x.event_id))
        for a, b in zip(ordered, ordered[1:]):
            _add_edge(g, f"evt:{a.event_id}", f"evt:{b.event_id}", "PRECEDED",
                      [a.source_document_id, b.source_document_id], "event_time order", doc_index=idx)
        for a, b in combinations(ordered, 2):
            if (a.event_type in CAUSE_EVENT_TYPES and b.event_type in EFFECT_EVENT_TYPES
                    and 0 < b.event_ts - a.event_ts <= CAUSAL_WINDOW_S and a.entity == b.entity):
                _add_edge(g, f"evt:{a.event_id}", f"evt:{b.event_id}", "POSSIBLY_CAUSED",
                          [a.source_document_id, b.source_document_id],
                          "rule: change on same entity within 3h before alert/error", kind="inference", doc_index=idx)
    return g


def eligible_subgraph(g: nx.MultiDiGraph, cutoff_ts: int | None) -> nx.MultiDiGraph:
    """Nodes and edges observable at cutoff. Edges require both endpoints to be eligible too."""
    if cutoff_ts is None:
        return g
    sub = nx.MultiDiGraph()
    sub.add_nodes_from((n, a) for n, a in g.nodes(data=True) if a["observed_ts"] <= cutoff_ts)
    sub.add_edges_from((u, v, k, a) for u, v, k, a in g.edges(keys=True, data=True)
                       if a["observed_ts"] <= cutoff_ts and u in sub and v in sub)
    return sub


def save_graph(g: nx.MultiDiGraph) -> None:
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    data = nx.node_link_data(g, edges="edges")
    (GRAPH_DIR / "graph.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


if __name__ == "__main__":
    graph = build_graph()
    save_graph(graph)
    types: dict[str, int] = {}
    for _, a in graph.nodes(data=True):
        types[a["ntype"]] = types.get(a["ntype"], 0) + 1
    rels: dict[str, int] = {}
    for *_, a in graph.edges(data=True):
        rels[a["rel"]] = rels.get(a["rel"], 0) + 1
    print(json.dumps({"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(), "node_types": types, "edge_types": rels}, indent=1))

r"""LangGraph investigation workflow and the simpler RAG variants used for comparison.

START -> plan -> retrieve -> timeline -> hypothesize -> assess -> critic --(more evidence & budget left)--> retrieve
                                                                         \-> report -> verify -> END
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, TypedDict

from langsmith import traceable
from langgraph.graph import END, START, StateGraph

from agents import investigators as A
from agents.llm import Usage
from config import get_settings
from models.core import Evidence
from models.timeutil import iso
from retrieval.core import RetrievalConfig, retrieve, validate_temporal

log = logging.getLogger("chronoiq.workflow")


class InvestigationState(TypedDict, total=False):
    investigation_id: str
    question: str
    incident_id: str | None
    cutoff_ts: int | None
    objectives: list[str]
    queries: list[str]
    evidence: list[Evidence]
    graph_paths: dict[str, str]
    candidates: int
    timeline: list[dict]
    hypotheses: A.HypothesisSet
    assessment: A.Assessment
    critique: A.Critique
    iteration: int
    report: A.Report
    citations: dict
    grounding: A.Grounding | None
    node_ms: dict[str, float]
    usage: Usage
    retrieval_cfg: RetrievalConfig


def _timed(name: str):
    def deco(fn):
        def wrapper(state: InvestigationState) -> dict:
            t = time.perf_counter()
            out = fn(state)
            ms = (time.perf_counter() - t) * 1000
            node_ms = dict(state.get("node_ms", {}))
            node_ms[name] = node_ms.get(name, 0) + ms
            out["node_ms"] = node_ms
            log.info("node=%s investigation=%s ms=%d", name, state["investigation_id"], ms)
            return out
        return wrapper
    return deco


@_timed("plan")
def n_plan(s: InvestigationState) -> dict:
    p = A.plan(s["question"], s["incident_id"], s["cutoff_ts"], s["usage"])
    return {"objectives": p.objectives, "queries": p.search_queries, "iteration": 0}


@_timed("retrieve")
def n_retrieve(s: InvestigationState) -> dict:
    queries = s["queries"]
    if s.get("iteration", 0) > 0 and s.get("critique"):
        queries = [s["question"]] + s["critique"].additional_queries[:3]
    res = retrieve(queries, s["incident_id"], s["cutoff_ts"], s.get("retrieval_cfg") or RetrievalConfig())
    merged: list[Evidence] = list(s.get("evidence", []))
    have = {e.chunk_id for e in merged}
    for e in res.evidence:
        if e.chunk_id not in have:
            merged.append(e)
    for i, e in enumerate(merged, start=1):
        e.label = f"E{i:02d}"
    return {"evidence": validate_temporal(merged, s["cutoff_ts"], strict=True),
            "graph_paths": {**s.get("graph_paths", {}), **res.graph_paths},
            "candidates": s.get("candidates", 0) + res.candidates}


@_timed("timeline")
def n_timeline(s: InvestigationState) -> dict:
    return {"timeline": A.timeline(s["incident_id"], s["cutoff_ts"], {e.doc_id for e in s["evidence"]})}


@_timed("hypothesize")
def n_hypothesize(s: InvestigationState) -> dict:
    return {"hypotheses": A.hypothesize(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"],
                                        A.timeline_text(s["timeline"]), s["usage"])}


@_timed("assess")
def n_assess(s: InvestigationState) -> dict:
    if not s["hypotheses"].hypotheses:
        return {"assessment": A.Assessment(hypotheses=[])}
    return {"assessment": A.assess(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"], s["hypotheses"], s["usage"])}


@_timed("critic")
def n_critic(s: InvestigationState) -> dict:
    c = A.critique(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"], s["assessment"], s["usage"])
    return {"critique": c}


def route_after_critic(s: InvestigationState) -> str:
    c = s.get("critique")
    if c and c.needs_more_evidence and c.additional_queries and s.get("iteration", 0) < get_settings().max_iterations:
        return "more"
    return "report"


@_timed("bump")
def n_bump(s: InvestigationState) -> dict:
    return {"iteration": s.get("iteration", 0) + 1}


@_timed("report")
def n_report(s: InvestigationState) -> dict:
    if not s["evidence"]:
        rep = A.Report(answer="No evidence was available at this observation cutoff, so the question cannot be answered.",
                       abstain=True, evidence_gaps=["No eligible evidence retrieved"])
        return {"report": rep}
    return {"report": A.report(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"], s["assessment"],
                               s.get("critique"), A.timeline_text(s["timeline"]), s["usage"])}


@_timed("verify")
def n_verify(s: InvestigationState) -> dict:
    rep = s["report"]
    cites = A.verify_citations(rep, s["evidence"], s["cutoff_ts"])
    grounding = A.ground(rep, s["evidence"], s["usage"]) if cites["cited"] else None
    if grounding:
        bad = {v.claim_number for v in grounding.verdicts if not v.supported}
        for i, f in enumerate(rep.findings, start=1):
            if i in bad and not f.text.startswith("[UNVERIFIED]"):
                f.text = "[UNVERIFIED] " + f.text
    return {"citations": cites, "grounding": grounding, "report": rep}


@_timed("analyze")
def n_analyze(s: InvestigationState) -> dict:
    a = A.analyze(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"], A.timeline_text(s["timeline"]), s["usage"])
    return {"assessment": a, "hypotheses": A.HypothesisSet(hypotheses=[])}


@_timed("verify")
def n_verify_fast(s: InvestigationState) -> dict:
    return {"citations": A.verify_citations(s["report"], s["evidence"], s["cutoff_ts"]), "grounding": None}


def build_fast_workflow():
    """3 model calls: plan -> retrieve -> timeline -> analyze -> report -> deterministic citation checks."""
    g = StateGraph(InvestigationState)
    for name, fn in [("plan", n_plan), ("retrieve", n_retrieve), ("timeline", n_timeline), ("analyze", n_analyze),
                     ("report", n_report), ("verify", n_verify_fast)]:
        g.add_node(name, fn)
    for a, b in [(START, "plan"), ("plan", "retrieve"), ("retrieve", "timeline"), ("timeline", "analyze"),
                 ("analyze", "report"), ("report", "verify"), ("verify", END)]:
        g.add_edge(a, b)
    return g.compile()


@_timed("plan")
def n_rule_plan(s: InvestigationState) -> dict:
    return {"objectives": [], "queries": A.rule_plan(s["question"]), "iteration": 0}


@_timed("investigate")
def n_investigate_once(s: InvestigationState) -> dict:
    if not s["evidence"]:
        rep = A.Report(answer="No evidence was available at this observation cutoff, so the question cannot be answered.",
                       abstain=True, evidence_gaps=["No eligible evidence retrieved"])
        return {"assessment": A.Assessment(hypotheses=[]), "report": rep, "hypotheses": A.HypothesisSet(hypotheses=[])}
    out = A.investigate_once(s["question"], s["incident_id"], s["cutoff_ts"], s["evidence"],
                             A.timeline_text(s["timeline"]), s["usage"])
    return {"assessment": A.Assessment(hypotheses=out.hypotheses), "report": out.report,
            "hypotheses": A.HypothesisSet(hypotheses=[])}


def build_single_workflow():
    """1 model call: rule-based plan -> retrieve -> timeline -> investigate (assess + report) -> citation checks."""
    g = StateGraph(InvestigationState)
    for name, fn in [("plan", n_rule_plan), ("retrieve", n_retrieve), ("timeline", n_timeline),
                     ("investigate", n_investigate_once), ("verify", n_verify_fast)]:
        g.add_node(name, fn)
    for a, b in [(START, "plan"), ("plan", "retrieve"), ("retrieve", "timeline"), ("timeline", "investigate"),
                 ("investigate", "verify"), ("verify", END)]:
        g.add_edge(a, b)
    return g.compile()


def build_workflow():
    g = StateGraph(InvestigationState)
    for name, fn in [("plan", n_plan), ("retrieve", n_retrieve), ("timeline", n_timeline), ("hypothesize", n_hypothesize),
                     ("assess", n_assess), ("critic", n_critic), ("bump", n_bump), ("report", n_report), ("verify", n_verify)]:
        g.add_node(name, fn)
    g.add_edge(START, "plan")
    g.add_edge("plan", "retrieve")
    g.add_edge("retrieve", "timeline")
    g.add_edge("timeline", "hypothesize")
    g.add_edge("hypothesize", "assess")
    g.add_edge("assess", "critic")
    g.add_conditional_edges("critic", route_after_critic, {"more": "bump", "report": "report"})
    g.add_edge("bump", "retrieve")
    g.add_edge("report", "verify")
    g.add_edge("verify", END)
    return g.compile()


_WORKFLOW = None
_FAST = None
_SINGLE = None


def investigate(question: str, incident_id: str | None, cutoff_ts: int | None,
                retrieval_cfg: RetrievalConfig | None = None, mode: str = "full") -> dict[str, Any]:
    global _WORKFLOW, _FAST, _SINGLE
    if mode == "single":
        _SINGLE = _SINGLE or build_single_workflow()
        wf = _SINGLE
    elif mode == "fast":
        _FAST = _FAST or build_fast_workflow()
        wf = _FAST
    else:
        _WORKFLOW = _WORKFLOW or build_workflow()
        wf = _WORKFLOW
    usage = Usage()
    t = time.perf_counter()
    state = wf.invoke({"investigation_id": uuid.uuid4().hex[:8], "question": question, "incident_id": incident_id,
                              "cutoff_ts": cutoff_ts, "usage": usage, "node_ms": {},
                              "retrieval_cfg": retrieval_cfg or RetrievalConfig()},
                             {"recursion_limit": 40, "run_name": f"chronoiq_investigation_{mode}",
                              "tags": ["chronoiq", mode, incident_id or "all", "hindsight" if cutoff_ts is None else "time-machine"],
                              "metadata": {"incident_id": incident_id, "cutoff": iso(cutoff_ts) if cutoff_ts else None,
                                           "question": question}})
    state["total_ms"] = (time.perf_counter() - t) * 1000
    state["mode"] = mode
    state["usage_summary"] = usage.summary
    return state


# ----------------------------------------------------------------------------- comparison variants (A-C)
VARIANTS = {
    "A_dense": RetrievalConfig(dense=True, sparse=False, temporal=False, graph=False, rerank=False),
    "B_hybrid": RetrievalConfig(dense=True, sparse=True, temporal=False, graph=False, rerank=False),
    "C_temporal_hybrid": RetrievalConfig(dense=True, sparse=True, temporal=True, graph=False, rerank=True),
}


@traceable(name="simple_rag")
def simple_rag(question: str, incident_id: str | None, cutoff_ts: int | None, variant: str) -> dict[str, Any]:
    """Single-pass retrieve-then-answer. Same answer model and context budget as ChronoIQ's report."""
    usage = Usage()
    t = time.perf_counter()
    res = retrieve([question], incident_id, cutoff_ts, VARIANTS[variant])
    t_ret = (time.perf_counter() - t) * 1000
    ans = A.baseline_answer(question, res.evidence, usage, cutoff_ts, incident_id) if res.evidence else \
        A.BaselineAnswer(answer="No evidence retrieved.", abstain=True)
    return {"answer": ans.answer, "abstain": ans.abstain, "evidence": res.evidence, "retrieval_ms": t_ret,
            "total_ms": (time.perf_counter() - t) * 1000, "usage_summary": usage.summary}

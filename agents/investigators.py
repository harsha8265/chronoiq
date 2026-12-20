"""Specialised investigation agents (planner, timeline, hypothesis, evidence, critic, report, grounding)."""
from __future__ import annotations

from langsmith import traceable

import re
from typing import Literal

from pydantic import BaseModel, Field

from agents.llm import Usage, structured
from ingestion.processing import load_events
from models.core import Event, Evidence, Hypothesis
from models.timeutil import iso
from retrieval.core import format_context

CITE = re.compile(r"\[(E\d{2})\]")


# ----------------------------------------------------------------------------- schemas
class Plan(BaseModel):
    objectives: list[str]
    search_queries: list[str] = Field(description="2-4 retrieval queries")
    entities: list[str] = Field(default_factory=list)


class CandidateHypothesis(BaseModel):
    hypothesis_id: str = Field(description="H1, H2, ...")
    statement: str
    motivating_evidence: list[str] = Field(default_factory=list)


class HypothesisSet(BaseModel):
    hypotheses: list[CandidateHypothesis]


class Assessment(BaseModel):
    hypotheses: list[Hypothesis]


class Critique(BaseModel):
    issues: list[str] = Field(default_factory=list)
    needs_more_evidence: bool
    additional_queries: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    text: str
    citations: list[str] = Field(description="Evidence ids such as E01")
    kind: Literal["fact", "claim", "inference"]


class Report(BaseModel):
    answer: str
    findings: list[Finding] = Field(default_factory=list)
    leading_hypothesis_id: str | None = None
    evidence_gaps: list[str] = Field(default_factory=list)
    uncertainty: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    abstain: bool = False


class ClaimVerdict(BaseModel):
    claim_number: int
    supported: bool
    reason: str = ""


class Grounding(BaseModel):
    verdicts: list[ClaimVerdict]


class BaselineAnswer(BaseModel):
    answer: str
    abstain: bool = False


# ----------------------------------------------------------------------------- helpers
def header(question: str, incident_id: str | None, cutoff_ts: int | None) -> str:
    cutoff = iso(cutoff_ts) if cutoff_ts else "none (full hindsight)"
    return f"Question: {question}\nIncident scope: {incident_id or 'all'}\nObservation cutoff: {cutoff}\n"


# ----------------------------------------------------------------------------- agents
def plan(question: str, incident_id: str | None, cutoff_ts: int | None, usage: Usage) -> Plan:
    p = structured(Plan, "planner", header(question, incident_id, cutoff_ts), usage, fast=True)
    queries = [question] + [q for q in p.search_queries if q.strip() and q.strip() != question]
    p.search_queries = queries[:4]
    return p


@traceable(name="timeline_reconstruction")
def timeline(incident_id: str | None, cutoff_ts: int | None, retrieved_doc_ids: set[str]) -> list[dict]:
    """Deterministic: only structured events observable at the cutoff. Never invents timestamps."""
    events: list[Event] = load_events()
    rows = []
    for e in sorted(events, key=lambda x: (x.event_ts, x.event_id)):
        if incident_id and e.incident_id != incident_id:
            continue
        if cutoff_ts is not None and e.observed_ts > cutoff_ts:
            continue
        rows.append({"event_id": e.event_id, "event_time": e.event_time, "observed_time": e.observed_time,
                     "event_type": e.event_type, "entity": e.entity, "content": e.content, "status": e.status,
                     "source_id": e.source_id, "doc_id": e.source_document_id,
                     "delayed_min": round((e.observed_ts - e.event_ts) / 60),
                     "retrieved": e.source_document_id in retrieved_doc_ids})
    return rows


def timeline_text(rows: list[dict]) -> str:
    return "\n".join(f"- event {r['event_time']} (known {r['observed_time']}) [{r['status']}] {r['entity']}: {r['content']}"
                     for r in rows) or "- (no structured events available at this cutoff)"


def hypothesize(question, incident_id, cutoff_ts, evidence: list[Evidence], tl: str, usage: Usage) -> HypothesisSet:
    user = f"{header(question, incident_id, cutoff_ts)}\nTimeline of observable events:\n{tl}\n\nEvidence:\n{format_context(evidence)}"
    return structured(HypothesisSet, "hypothesis", user, usage)


def assess(question, incident_id, cutoff_ts, evidence, hyps: HypothesisSet, usage: Usage) -> Assessment:
    listing = "\n".join(f"{h.hypothesis_id}: {h.statement}" for h in hyps.hypotheses)
    user = f"{header(question, incident_id, cutoff_ts)}\nCandidate hypotheses:\n{listing}\n\nEvidence:\n{format_context(evidence)}"
    return structured(Assessment, "evidence", user, usage)


def analyze(question, incident_id, cutoff_ts, evidence, tl: str, usage: Usage) -> Assessment:
    """Fast mode: hypothesis generation and evidence assessment in a single call."""
    user = f"{header(question, incident_id, cutoff_ts)}\nTimeline of observable events:\n{tl}\n\nEvidence:\n{format_context(evidence)}"
    return structured(Assessment, "analyst", user, usage)


IDENT = re.compile(r"\b(?:[A-Z]+_[A-Z0-9_]+|v\d+\.\d+\.\d+|[A-Z]+-\d+|PR #?\d+|[a-z]+(?:\.[a-z_]+)+|[a-z]+(?:-[a-z]+)*-(?:service|gateway|db))\b")


def rule_plan(question: str) -> list[str]:
    """Deterministic query plan (no LLM): the question, plus an exact-identifier query for sparse matching."""
    idents = list(dict.fromkeys(IDENT.findall(question)))
    return [question] + ([" ".join(idents)] if idents else [])


class Investigation(BaseModel):
    hypotheses: list[Hypothesis]
    report: Report


def investigate_once(question, incident_id, cutoff_ts, evidence, tl: str, usage: Usage) -> Investigation:
    """Single-call mode: hypothesis assessment and final report in one structured response."""
    user = f"{header(question, incident_id, cutoff_ts)}\nTimeline of observable events:\n{tl}\n\nEvidence:\n{format_context(evidence)}"
    return structured(Investigation, "investigator", user, usage)


def critique(question, incident_id, cutoff_ts, evidence, assessment: Assessment, usage: Usage) -> Critique:
    user = (f"{header(question, incident_id, cutoff_ts)}\nAssessment:\n{assessment.model_dump_json(indent=1)}\n\n"
            f"Evidence:\n{format_context(evidence)}")
    return structured(Critique, "critic", user, usage, fast=True)


def report(question, incident_id, cutoff_ts, evidence, assessment: Assessment, crit: Critique | None, tl: str,
           usage: Usage) -> Report:
    user = (f"{header(question, incident_id, cutoff_ts)}\nTimeline:\n{tl}\n\nHypothesis assessment:\n"
            f"{assessment.model_dump_json(indent=1)}\n\nCritic issues: {crit.issues if crit else []}\n\n"
            f"Evidence:\n{format_context(evidence)}")
    return structured(Report, "report", user, usage)


@traceable(name="verify_citations")
def verify_citations(rep: Report, evidence: list[Evidence], cutoff_ts: int | None) -> dict:
    """Syntactic verification: every cited id exists, was retrieved and is temporally eligible."""
    by_label = {e.label: e for e in evidence}
    cited = set(CITE.findall(rep.answer)) | {c for f in rep.findings for c in f.citations}
    invalid = sorted(c for c in cited if c not in by_label)
    future = sorted(c for c in cited if c in by_label and cutoff_ts is not None and by_label[c].observed_ts > cutoff_ts)
    return {"cited": sorted(cited), "invalid": invalid, "future": future,
            "valid": not invalid and not future, "uncited_findings": [f.text for f in rep.findings if not f.citations]}


def ground(rep: Report, evidence: list[Evidence], usage: Usage) -> Grounding | None:
    """Semantic verification with an LLM judge: does the cited text support each finding?"""
    if not rep.findings:
        return None
    by_label = {e.label: e for e in evidence}
    lines = []
    for i, f in enumerate(rep.findings, start=1):
        texts = "\n".join(f"  [{c}] {by_label[c].text}" for c in f.citations if c in by_label) or "  (no valid citations)"
        lines.append(f"Claim {i}: {f.text}\nCited evidence:\n{texts}")
    return structured(Grounding, "grounding", "\n\n".join(lines), usage, fast=True)


def baseline_answer(question: str, evidence: list[Evidence], usage: Usage, cutoff_ts: int | None = None,
                    incident_id: str | None = None) -> BaselineAnswer:
    user = f"{header(question, incident_id, cutoff_ts)}\nEvidence:\n{format_context(evidence)}"
    return structured(BaselineAnswer, "baseline_answer", user, usage)

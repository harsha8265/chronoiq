"""Workflow tests with mocked agents (no network)."""
import pytest

import workflows.investigation as W
from agents import investigators as A
from models.core import Evidence, Hypothesis
from retrieval.core import RetrievalResult


@pytest.fixture
def mocked(monkeypatch):
    calls = {"retrieve": 0}

    def fake_retrieve(queries, inc, cutoff, cfg=None, s=None):
        calls["retrieve"] += 1
        e = Evidence(chunk_id=f"C{calls['retrieve']}", doc_id="DOC-013", source_type="monitoring", source_id="A",
                     title="t", text="pool 20/20 ERR_DB_042", event_ts=1, observed_ts=1, incident_id="INC-001")
        return RetrievalResult([e], 1)

    monkeypatch.setattr(W, "retrieve", fake_retrieve)
    monkeypatch.setattr(A, "plan", lambda q, i, c, u: A.Plan(objectives=["o"], search_queries=[q]))
    monkeypatch.setattr(A, "hypothesize", lambda *a: A.HypothesisSet(hypotheses=[A.CandidateHypothesis(hypothesis_id="H1", statement="pool")]))
    monkeypatch.setattr(A, "assess", lambda *a: A.Assessment(hypotheses=[Hypothesis(hypothesis_id="H1", statement="pool", status="Partially supported", supporting=["E01"])]))
    monkeypatch.setattr(A, "critique", lambda *a: A.Critique(needs_more_evidence=True, additional_queries=["more"]))
    monkeypatch.setattr(A, "report", lambda *a: A.Report(answer="Pool exhausted [E01]", findings=[A.Finding(text="pool", citations=["E01"], kind="fact")]))
    monkeypatch.setattr(A, "ground", lambda *a: A.Grounding(verdicts=[A.ClaimVerdict(claim_number=1, supported=False)]))
    W._WORKFLOW = None
    return calls


def test_iteration_limit_enforced(mocked):
    out = W.investigate("why?", "INC-001", 10**10)
    assert mocked["retrieve"] == 1 + W.get_settings().max_iterations
    assert out["iteration"] == W.get_settings().max_iterations
    assert len(out["evidence"]) == mocked["retrieve"]  # merged, deduplicated by chunk id


def test_unverified_claims_marked(mocked):
    out = W.investigate("why?", "INC-001", 10**10)
    assert out["citations"]["valid"] and out["report"].findings[0].text.startswith("[UNVERIFIED]")


def test_insufficient_evidence_abstains(monkeypatch, mocked):
    monkeypatch.setattr(W, "retrieve", lambda *a, **k: RetrievalResult([], 0))
    monkeypatch.setattr(A, "hypothesize", lambda *a: A.HypothesisSet(hypotheses=[]))
    monkeypatch.setattr(A, "critique", lambda *a: A.Critique(needs_more_evidence=False))
    out = W.investigate("unknown?", "INC-001", 0)
    assert out["report"].abstain and out["evidence"] == []


def test_config_validation(monkeypatch):
    from config import Settings
    monkeypatch.setenv("RETRIEVAL_TOP_K", "0")
    with pytest.raises(ValueError):
        Settings()


def test_fast_mode_uses_single_analysis_call(mocked, monkeypatch):
    called = {"analyze": 0}

    def fake_analyze(*a):
        called["analyze"] += 1
        return A.Assessment(hypotheses=[Hypothesis(hypothesis_id="H1", statement="pool", status="Partially supported", supporting=["E01"])])

    monkeypatch.setattr(A, "analyze", fake_analyze)
    monkeypatch.setattr(A, "critique", lambda *a: (_ for _ in ()).throw(AssertionError("critic must not run in fast mode")))
    out = W.investigate("why?", "INC-001", 10**10, mode="fast")
    assert called["analyze"] == 1 and mocked["retrieve"] == 1 and out["citations"]["valid"] and out["grounding"] is None


def test_single_mode_makes_one_model_call(mocked, monkeypatch):
    monkeypatch.setattr(A, "plan", lambda *a: (_ for _ in ()).throw(AssertionError("no LLM planner in single mode")))
    calls = {"n": 0}

    def fake_once(*a):
        calls["n"] += 1
        return A.Investigation(hypotheses=[Hypothesis(hypothesis_id="H1", statement="pool", status="Partially supported", supporting=["E01"])],
                               report=A.Report(answer="Pool exhausted [E01]", leading_hypothesis_id="H1"))

    monkeypatch.setattr(A, "investigate_once", fake_once)
    out = W.investigate("What caused ERR_DB_042 after v2.4.1?", "INC-001", 10**10, mode="single")
    assert calls["n"] == 1 and out["queries"] == ["What caused ERR_DB_042 after v2.4.1?", "ERR_DB_042 v2.4.1"]
    assert out["citations"]["valid"] and out["report"].leading_hypothesis_id == "H1"

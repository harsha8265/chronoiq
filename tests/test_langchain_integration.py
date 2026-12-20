"""LangChain primitives: retriever interface, LCEL prompt, text splitter."""
import retrieval.core as R
from agents.llm import _TEMPLATE
from models.core import Evidence
from retrieval.core import RetrievalResult
from retrieval.langchain_retriever import ChronoIQRetriever


def test_retriever_returns_documents_with_citation_metadata(monkeypatch):
    seen = {}

    def fake_retrieve(queries, inc, cutoff, cfg):
        seen.update(queries=queries, inc=inc, cutoff=cutoff, temporal=cfg.temporal)
        e = Evidence(label="E01", chunk_id="DOC-013#c0", doc_id="DOC-013", source_type="monitoring", source_id="ALERT-5501",
                     title="t", text="pool 20/20", event_ts=1, observed_ts=2, incident_id="INC-001", methods=["dense"])
        return RetrievalResult([e], 1)

    import retrieval.langchain_retriever as LR
    monkeypatch.setattr(LR, "retrieve", fake_retrieve)
    docs = ChronoIQRetriever(incident_id="INC-001", cutoff_ts=123).invoke("why?")
    assert seen == {"queries": ["why?"], "inc": "INC-001", "cutoff": 123, "temporal": True}
    assert docs[0].page_content == "pool 20/20" and docs[0].metadata["label"] == "E01" and docs[0].metadata["observed_ts"] == 2


def test_lcel_template_sends_identical_messages():
    msgs = _TEMPLATE.invoke({"system": "rules {not a var}", "user": "Q <evidence>{x}</evidence>"}).to_messages()
    assert [m.type for m in msgs] == ["system", "human"]
    assert msgs[0].content == "rules {not a var}" and msgs[1].content == "Q <evidence>{x}</evidence>"

"""LangChain BaseRetriever interface over ChronoIQ's hybrid temporal retriever.

Lets the temporal retriever plug into any LangChain chain or agent: it returns LangChain `Document`s whose
metadata carries the citation label, source, timestamps and retrieval methods. The observation cutoff is a
field of the retriever, so it cannot be bypassed by the caller's query.
"""
from __future__ import annotations

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from retrieval.core import RetrievalConfig, retrieve


class ChronoIQRetriever(BaseRetriever):
    incident_id: str | None = None
    cutoff_ts: int | None = None
    extra_queries: list[str] = []
    dense: bool = True
    sparse: bool = True
    temporal: bool = True
    graph: bool = True
    rerank: bool = True

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        cfg = RetrievalConfig(self.dense, self.sparse, self.temporal, self.graph, self.rerank)
        res = retrieve([query, *self.extra_queries], self.incident_id, self.cutoff_ts, cfg)
        return [Document(page_content=e.text, id=e.chunk_id,
                         metadata={"label": e.label, "chunk_id": e.chunk_id, "doc_id": e.doc_id,
                                   "source_type": e.source_type, "source_id": e.source_id, "title": e.title,
                                   "event_ts": e.event_ts, "observed_ts": e.observed_ts, "incident_id": e.incident_id,
                                   "methods": e.methods, "rrf_score": e.rrf_score, "rerank_score": e.rerank_score})
                for e in res.evidence]

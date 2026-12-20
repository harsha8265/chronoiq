"""Pydantic models shared by ingestion, retrieval, agents and the UI."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from models.timeutil import iso, parse_utc, to_ts

SourceType = Literal[
    "slack", "jira", "github_pr", "deployment", "monitoring", "log", "adr", "incident_report", "config_audit"
]


class Document(BaseModel):
    """A raw source record. event_time = when it happened; observed_time = when it became available."""

    doc_id: str
    source_type: SourceType
    source_id: str
    incident_id: str  # incident scope, or "GLOBAL" for org-wide records
    title: str
    text: str
    author: str
    event_time: str
    observed_time: str
    entities: list[str] = Field(default_factory=list)
    supersedes: str | None = None  # doc_id of a statement this record corrects

    @field_validator("event_time", "observed_time")
    @classmethod
    def _normalise(cls, v: str) -> str:
        return iso(to_ts(v))

    @model_validator(mode="after")
    def _observed_not_before_event(self) -> "Document":
        if to_ts(self.observed_time) < to_ts(self.event_time):
            raise ValueError(f"{self.doc_id}: observed_time precedes event_time")
        return self

    @property
    def event_ts(self) -> int:
        return to_ts(self.event_time)

    @property
    def observed_ts(self) -> int:
        return to_ts(self.observed_time)


class Event(BaseModel):
    event_id: str
    incident_id: str
    event_type: str
    event_time: str
    observed_time: str
    entity: str
    source_type: str
    source_id: str
    source_document_id: str
    content: str
    status: Literal["observed", "claim", "correction"] = "observed"
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_time", "observed_time")
    @classmethod
    def _normalise(cls, v: str) -> str:
        return iso(int(parse_utc(v).timestamp()))

    @property
    def event_ts(self) -> int:
        return to_ts(self.event_time)

    @property
    def observed_ts(self) -> int:
        return to_ts(self.observed_time)


class Chunk(BaseModel):
    chunk_id: str
    doc_id: str
    text: str
    incident_id: str
    source_type: str
    source_id: str
    title: str
    author: str
    entities: list[str]
    event_ts: int
    observed_ts: int

    def pinecone_record(self) -> dict[str, Any]:
        return {
            "_id": self.chunk_id,
            "chunk_text": self.text,
            "doc_id": self.doc_id,
            "incident_id": self.incident_id,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "title": self.title,
            "author": self.author,
            "entities": self.entities or ["none"],
            "event_ts": self.event_ts,
            "observed_ts": self.observed_ts,
        }


class Evidence(BaseModel):
    """A retrieved, temporally validated chunk with a stable citation label such as E01."""

    label: str = ""
    chunk_id: str
    doc_id: str
    source_type: str
    source_id: str
    title: str
    text: str
    event_ts: int
    observed_ts: int
    incident_id: str
    methods: list[str] = Field(default_factory=list)  # dense / sparse / graph
    ranks: dict[str, int] = Field(default_factory=dict)
    rrf_score: float = 0.0
    rerank_score: float | None = None


HypothesisStatus = Literal["Strongly supported", "Partially supported", "Contradicted", "Insufficient evidence"]


class Hypothesis(BaseModel):
    hypothesis_id: str = Field(description="Short id such as H1")
    statement: str
    status: HypothesisStatus
    supporting: list[str] = Field(default_factory=list, description="Evidence labels such as E01")
    contradicting: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    reasoning: str = ""

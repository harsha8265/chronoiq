"""Central configuration loaded from environment variables (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
GRAPH_DIR = DATA / "graph"
EVAL_DIR = DATA / "evaluation"
PROMPTS_DIR = ROOT / "agents" / "prompts"


def _int(name: str, default: int) -> int:
    value = int(os.getenv(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY", ""))
    openrouter_model: str = field(default_factory=lambda: os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-5.5"))
    openrouter_fast_model: str = field(default_factory=lambda: os.getenv("OPENROUTER_FAST_MODEL", "anthropic/claude-haiku-5.5"))
    openrouter_base_url: str = field(default_factory=lambda: os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"))
    pinecone_api_key: str = field(default_factory=lambda: os.getenv("PINECONE_API_KEY", ""))
    pinecone_cloud: str = field(default_factory=lambda: os.getenv("PINECONE_CLOUD", "aws"))
    pinecone_region: str = field(default_factory=lambda: os.getenv("PINECONE_REGION", "us-east-1"))
    dense_index: str = field(default_factory=lambda: os.getenv("PINECONE_DENSE_INDEX", "chronoiq-dense"))
    sparse_index: str = field(default_factory=lambda: os.getenv("PINECONE_SPARSE_INDEX", "chronoiq-sparse"))
    namespace: str = field(default_factory=lambda: os.getenv("PINECONE_NAMESPACE", "chronoiq-dev"))
    dense_model: str = field(default_factory=lambda: os.getenv("PINECONE_DENSE_MODEL", "llama-text-embed-v2"))
    sparse_model: str = field(default_factory=lambda: os.getenv("PINECONE_SPARSE_MODEL", "pinecone-sparse-english-v0"))
    rerank_model: str = field(default_factory=lambda: os.getenv("PINECONE_RERANK_MODEL", "bge-reranker-v2-m3"))
    retrieval_top_k: int = field(default_factory=lambda: _int("RETRIEVAL_TOP_K", 20))
    final_top_k: int = field(default_factory=lambda: _int("FINAL_CONTEXT_TOP_K", 10))
    rrf_k: int = field(default_factory=lambda: _int("RRF_K", 60))
    graph_max_hops: int = field(default_factory=lambda: _int("GRAPH_MAX_HOPS", 2))
    max_iterations: int = field(default_factory=lambda: _int("MAX_INVESTIGATION_ITERATIONS", 2))

    def require(self, *names: str) -> None:
        missing = [n for n in names if not getattr(self, n)]
        if missing:
            raise RuntimeError(f"Missing configuration: {', '.join(missing)}. Set them in .env")


def get_settings() -> Settings:
    return Settings()

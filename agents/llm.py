"""OpenRouter chat model wrapper with structured (Pydantic) output and usage accounting."""
from __future__ import annotations

import logging
import time
from functools import lru_cache
from typing import TypeVar

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from openai import RateLimitError
from pydantic import BaseModel

from config import PROMPTS_DIR, get_settings

log = logging.getLogger("chronoiq.llm")
T = TypeVar("T", bound=BaseModel)
_TEMPLATE = ChatPromptTemplate.from_messages([("system", "{system}"), ("human", "{user}")])


@lru_cache(maxsize=None)
def prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


@lru_cache(maxsize=4)
def chat(fast: bool = False) -> ChatOpenAI:
    s = get_settings()
    s.require("openrouter_api_key")
    return ChatOpenAI(model=s.openrouter_fast_model if fast else s.openrouter_model, api_key=s.openrouter_api_key,
                      base_url=s.openrouter_base_url, temperature=0, max_tokens=6000, timeout=90, max_retries=2)


class Usage:
    """Mutable per-investigation counter of model calls, tokens and latency."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def add(self, node: str, model: str, ms: float, raw) -> None:
        um = getattr(raw, "usage_metadata", None) or {}
        self.calls.append({"node": node, "model": model, "ms": round(ms), "input_tokens": um.get("input_tokens", 0),
                           "output_tokens": um.get("output_tokens", 0)})

    @property
    def summary(self) -> dict:
        return {"model_calls": len(self.calls),
                "input_tokens": sum(c["input_tokens"] for c in self.calls),
                "output_tokens": sum(c["output_tokens"] for c in self.calls),
                "llm_ms": sum(c["ms"] for c in self.calls)}


def structured(schema: type[T], role: str, user: str, usage: Usage | None = None, fast: bool = False) -> T:
    model = chat(fast)
    # LCEL chain: prompt template -> chat model with Pydantic structured output.
    chain = _TEMPLATE | model.with_structured_output(schema, method="json_schema", include_raw=True)
    sys = prompt("shared_rules") + "\n\n" + prompt(role)
    t = time.perf_counter()
    for attempt in range(8):
        try:
            out = chain.invoke({"system": sys, "user": user}, {"run_name": role})
            break
        except RateLimitError:
            if attempt == 7:
                raise
            wait = min(60, 8 * (attempt + 1))
            log.warning("rate limited on %s, retrying in %ss", role, wait)
            time.sleep(wait)
    ms = (time.perf_counter() - t) * 1000  # includes any rate-limit waits
    if usage is not None:
        usage.add(role, model.model_name, ms, out["raw"])
    log.info("llm node=%s model=%s ms=%d", role, model.model_name, ms)
    if out.get("parsed") is None:
        raise RuntimeError(f"{role}: structured output failed to parse: {out.get('parsing_error')}")
    return out["parsed"]

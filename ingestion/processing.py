"""Load -> clean -> chunk. Short records stay whole; long records split ~500 tokens / 50 overlap."""
from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

import tiktoken

from config import PROCESSED, RAW
from models.core import Chunk, Document, Event

_ENC = tiktoken.get_encoding("cl100k_base")
CHUNK_TOKENS = 500
OVERLAP_TOKENS = 50
BOILERPLATE = [
    re.compile(r"^\s*(sent from my \w+|--\s*$|this message is confidential.*)$", re.I | re.M),
]


def load_documents(path: Path = RAW / "documents.jsonl") -> list[Document]:
    with open(path, encoding="utf-8") as f:
        return [Document.model_validate_json(line) for line in f if line.strip()]


def load_events(path: Path = RAW / "events.jsonl") -> list[Event]:
    with open(path, encoding="utf-8") as f:
        return [Event.model_validate_json(line) for line in f if line.strip()]


def clean_text(text: str) -> str:
    """Decode entities, strip markup and boilerplate, normalise whitespace.
    Technical identifiers (ERR_DB_042, v2.4.1, db.pool.max_size) are left untouched."""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    for pat in BOILERPLATE:
        text = pat.sub("", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    return text.strip()


def dedupe(docs: list[Document]) -> list[Document]:
    seen: set[str] = set()
    out = []
    for d in docs:
        h = hashlib.sha1(clean_text(d.text).lower().encode()).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        out.append(d)
    return out


def n_tokens(text: str) -> int:
    return len(_ENC.encode(text))


def split_tokens(text: str, size: int = CHUNK_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[str]:
    """Records within the budget stay whole (event-level units). Longer records are split with LangChain's
    RecursiveCharacterTextSplitter measured in cl100k tokens, preferring paragraph/line/sentence boundaries."""
    if size <= overlap:
        raise ValueError("chunk size must exceed overlap")
    if n_tokens(text) <= size:
        return [text]
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base", chunk_size=size, chunk_overlap=overlap, separators=["\n\n", "\n", ". ", " ", ""])
    return splitter.split_text(text)


def chunk_document(doc: Document, size: int = CHUNK_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[Chunk]:
    """Document-aware chunking: a title header is prepended so every chunk carries its source context."""
    body = clean_text(doc.text)
    header = f"[{doc.source_type} {doc.source_id}] {doc.title}\n"
    return [
        Chunk(chunk_id=f"{doc.doc_id}#c{i}", doc_id=doc.doc_id, text=header + piece, incident_id=doc.incident_id,
              source_type=doc.source_type, source_id=doc.source_id, title=doc.title, author=doc.author,
              entities=doc.entities, event_ts=doc.event_ts, observed_ts=doc.observed_ts)
        for i, piece in enumerate(split_tokens(body, size, overlap))
    ]


def build_chunks(docs: list[Document] | None = None) -> list[Chunk]:
    docs = dedupe(docs if docs is not None else load_documents())
    return [c for d in docs for c in chunk_document(d)]


def save_chunks(chunks: list[Chunk], path: Path = PROCESSED / "chunks.jsonl") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(c.model_dump_json() + "\n")


def load_chunks(path: Path = PROCESSED / "chunks.jsonl") -> dict[str, Chunk]:
    with open(path, encoding="utf-8") as f:
        return {c.chunk_id: c for c in (Chunk.model_validate_json(x) for x in f if x.strip())}


if __name__ == "__main__":
    chunks = build_chunks()
    save_chunks(chunks)
    sizes = [n_tokens(c.text) for c in chunks]
    print(json.dumps({"chunks": len(chunks), "max_tokens": max(sizes), "mean_tokens": round(sum(sizes) / len(sizes), 1)}))

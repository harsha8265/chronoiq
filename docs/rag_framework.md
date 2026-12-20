# ChronoIQ — The Gen Academy RAG Framework

## One-liner (handout template)

> **My RAG app helps** engineering and incident-response teams **answer** "what happened, why, and what was known at time T?" questions about production incidents **from** ~60 time-versioned operational records (Slack, Jira, GitHub PRs, deployment, monitoring, log, ADR and incident-report records across 3 synthetic incidents) **in** a Streamlit investigation dashboard **with 95% faithfulness**, zero future-evidence leakage and a 20-second P95 latency ceiling.

Project one-liner (as briefed):

> ChronoIQ helps engineering and incident response teams investigate production incidents using time-versioned operational logs, Jira tickets, GitHub pull requests, deployment records and team communications through an interactive investigation dashboard, targeting 95% answer faithfulness and zero future-evidence leakage.

The percentages are **design targets**. Measured values are in `data/evaluation/evaluation_report.md`.

## Framework

| Field | Fill in (1–2 sentences) |
|---|---|
| **Use case** | Incident commanders and SREs ask "what happened, why, and what was known at time T?" about a production incident. Answers appear in a Streamlit investigation dashboard. |
| **Corpus** | 60 synthetic English JSONL records across 3 incidents (15 Slack, 6 Jira, 2 PRs, 5 deployments, 16 monitoring, 8 logs, 3 ADRs, 2 config audits, 3 incident reports). Facts come from the config service, deploy system and monitoring, which own the source of truth; Slack is treated as human claims only. |
| **Ingestion + cleaning** | A batch loader validates each record with Pydantic and normalises timestamps to UTC. Cleaning decodes entities, strips markup and boilerplate, and drops exact duplicates while keeping identifiers like `ERR_DB_042` and `v2.4.1` intact. |
| **Ingestion + freshness** | Idempotent upserts keyed on deterministic chunk ids, run as a batch or on demand for single documents. Freshness SLA is 60s; measured time to searchable is about 0.3s. |
| **Chunking + embedding** | One record per chunk with a source header (records over 500 tokens split 500/50), so every chunk keeps one exact observation time; fixed 128-token windows scored lower and hid valid evidence. Pinecone `llama-text-embed-v2` handles the short, jargon-heavy records semantically, and `pinecone-sparse-english-v0` catches exact identifiers. |
| **Retrieve** | Pinecone serverless hybrid: dense + sparse top-20 plus 2-hop knowledge-graph proximity, fused with Reciprocal Rank Fusion and filtered by incident and `observed_ts ≤ cutoff`. Reranked with `bge-reranker-v2-m3` to a top-10 context. |

## Detailed decisions

| Field | Decision |
|---|---|
| **Use case** | Engineers and incident commanders ask "what happened, why, and what did we know at time T?" about a production incident, in a Streamlit investigation dashboard (the LangGraph workflow is also callable as a Python API). |
| **Corpus** | 60 **synthetic** English records for a fictional e-commerce company (Northwind Market), across 3 incidents: 15 Slack messages, 6 Jira tickets, 2 GitHub PRs, 5 deployment records, 16 monitoring alerts/reports, 8 log excerpts, 3 ADRs, 2 config-audit/feature-flag records, 3 incident reports. Formats are JSONL text plus metadata. Assumed sources of truth: the config service for config values, the deploy system for releases, Prometheus/synthetics for metrics, Jira for tickets and ADRs for architecture. Slack holds human claims, not facts. |
| **Ingestion + cleaning** | A batch loader reads JSONL. Cleaning decodes HTML entities, strips markup and boilerplate (signatures, confidentiality footers) and normalises whitespace, and leaves technical identifiers (ERR_DB_042, v2.4.1, db.pool.max_size) unchanged. Exact-duplicate records are dropped by content hash (1 of 60 was dropped). All timestamps are normalised to UTC ISO strings plus integer Unix seconds. |
| **Ingestion + freshness** | Batch ingest plus on-demand incremental re-ingest (`python -m scripts.ingest --incremental DOC-ID`). Upserts are idempotent and keyed on deterministic chunk ids (`DOC-019#c0`). Freshness SLA target: searchable within 60s. Measured: all 59 records were fetchable in both indexes about 0.3s after upsert. |
| **Chunking + embedding** | Document-aware chunking: each record (a log excerpt, message, alert or ticket) is one retrieval unit, prefixed with a `[source_type source_id] title` header. Records over 500 tokens are split into 500-token windows with 50-token overlap (no record in this corpus exceeds 267 tokens). Dense: Pinecone-hosted `llama-text-embed-v2` (1024-d, long context), which suits short, jargon-heavy operational text. Sparse: `pinecone-sparse-english-v0`, for exact error codes, ticket ids, versions and config keys. |
| **Retrieve** | Two Pinecone serverless indexes with integrated embedding. Dense and sparse top-20 per query, for each of up to 4 planner queries. Reciprocal Rank Fusion (k=60) over three ranked lists: dense, sparse and 2-hop graph proximity from the NetworkX temporal knowledge graph (seeded by the top vector hits and the entities named in the question). `bge-reranker-v2-m3` rerank down to the final top 10. Every Pinecone query carries `incident_id ∈ {incident, GLOBAL}` and `observed_ts ≤ cutoff`. |
| **Latency** | Targets: simple RAG P95 < 10s (measured 6–7.5s); investigation P95 < 20s (met by single-call mode: 10.8s; fast mode 24s and full mode 90s miss it). |
| **Faithfulness** | Target ≥ 95%. Every finding must cite evidence ids. Citations are verified deterministically (the id exists, was retrieved and is temporally eligible). Semantic grounding is checked by an LLM verifier, and failing findings are labelled `[UNVERIFIED]`. |
| **"I don't know" path** | Designed first. With no eligible evidence the workflow returns an explicit inconclusive report without calling the model. Every prompt requires an explicit abstention when evidence is insufficient. Hypotheses use categorical statuses (Strongly supported / Partially supported / Contradicted / Insufficient evidence), never numeric confidence. |

## Why these choices

- **Hybrid retrieval is necessary here.** Operational evidence is dominated by identifiers. Dense retrieval finds "connection exhaustion" when asked about "timeouts", and sparse retrieval finds `ERR_DB_042` and `PR #482` exactly.
- **Event-level chunks.** Splitting a 3-line log excerpt or a Slack message destroys its meaning, and merging several records into one chunk mixes observation times. One record per chunk keeps every chunk's `observed_ts` exact, which is what makes temporal filtering correct.
- **Two time dimensions.** `event_time` is when something happened. `observed_time` is when the organisation could know it. Filtering uses `observed_time`, so a metrics backfill describing 10:00 but ingested at 10:35 is invisible at 10:25.

# ChronoIQ: Temporal Hybrid GraphRAG Investigation Engine

*Every event has a story. Every conclusion needs evidence.*

The Gen Academy, Week 2: Build Your RAG Application · Track 2 (LangChain + LangGraph) · Use case: own design (scoped with the Part 1 framework)

## 1. Executive summary

ChronoIQ investigates production incidents with retrieval-augmented generation. It adds one constraint that ordinary RAG ignores: **time of knowledge**. Every record carries an *event time* (when something happened) and an *observation time* (when the organisation could know it). An investigator can rewind to any moment and ask "what did we know then?", and ChronoIQ guarantees that no later evidence enters retrieval, the knowledge graph, the timeline or the report.

The system uses Pinecone dense and sparse retrieval with Reciprocal Rank Fusion, a NetworkX temporal knowledge graph, reranking, a LangGraph multi-agent investigation (planner, hypotheses, evidence assessment, critic, report, verification) and a Streamlit dashboard with a "Knowledge Time Machine" slider.

On a 25-question benchmark against three simpler RAG variants:
- **Temporal filtering removes hindsight leakage.** On the time-cutoff questions, 57–60% of the dense and hybrid baselines' context was future evidence, and they cited it in all 4 such questions. The temporal variants had 0%.
- **The full agentic pipeline did not beat simple temporal hybrid RAG on answer correctness** (0.88 vs 0.97), and it was about 12× slower (P95 91s). Its added value is structured hypothesis statuses, contradiction tracking and verified citations, not raw accuracy. This report documents that result rather than hiding it.

## 2. Problem

During an incident, early explanations are often wrong. In the primary scenario, an engineer blamed the payment gateway at 10:25, and the real trigger (a config change at 09:00) only surfaced at 10:38, when a batched audit export arrived. Post-incident reviews, audits and blameless retros need to ask *what was knowable when*, but standard RAG answers every question with full hindsight, so it quietly rewrites history. A RAG system that is right only because it read the postmortem is not an investigator.

**Target users:** incident commanders, SREs and on-call engineers during and after incidents. The engine itself is domain-agnostic: legal, compliance and financial investigations share the "what was known when" structure.

## 3. One-liner

> ChronoIQ helps engineering and incident response teams investigate production incidents using time-versioned operational logs, Jira tickets, GitHub pull requests, deployment records and team communications through an interactive investigation dashboard, targeting 95% answer faithfulness and zero future-evidence leakage.

(Targets, not claims. The measured values are in section 9.)

## 4. RAG framework (completed)

See `docs/rag_framework.md` for the full table. Summary:

| Field | Decision |
|---|---|
| Use case | Incident "what / why / what was known at T" questions, in a Streamlit dashboard |
| Corpus | 60 synthetic English records, 3 incidents, 9 source types (Slack, Jira, PRs, deployments, monitoring, logs, ADRs, config audits, incident reports) |
| Ingestion + cleaning | Entity decoding, markup and boilerplate stripping, whitespace normalisation, hash dedupe (1 duplicate dropped), UTC normalisation. Identifiers are preserved |
| Freshness | Idempotent upserts keyed on deterministic chunk ids, plus incremental re-ingest. Measured: searchable about 0.3s after upsert (SLA 60s) |
| Chunking + embedding | One record = one chunk, with a source header. Records over 500 tokens are split 500/50. `llama-text-embed-v2` (dense) and `pinecone-sparse-english-v0` (sparse) |
| Retrieve | Pinecone dense top-20 + sparse top-20 per query → RRF (k=60) → 2-hop graph expansion → `bge-reranker-v2-m3` → top 10, with incident and observation-time filters |
| Latency | Targets: RAG P95 < 10s (met: 6–7.5s), full investigation P95 < 20s (**missed**: 91s) |
| Faithfulness | Target 95% (met at 0.950 under judge v2) |
| Refusal path | Explicit "insufficient evidence" report, no numeric confidence, `[UNVERIFIED]` labels on findings that fail grounding |

## 5. Dataset

The data is synthetic, built for a fictional company (Northwind Market), and generated deterministically by `ingestion/dataset_generator.py` (seed 20261215). It contains three hand-written incident narratives plus 22 seeded distractors:

- **INC-001 checkout outage.** The DB pool was cut from 100 to 20 at 09:00 (the audit export only arrived at 10:38), and the v2.4.1 deployment added retries at 10:00. Includes a wrong payment-gateway theory with a later correction, a metrics backfill that only became observable at 10:35, and a prompt-injection Slack message.
- **INC-002 login failures.** The JWT key was rotated without the 24h JWKS pre-publication required by ADR-014. Includes a wrong DDoS theory, retracted later, and an unrelated database VACUUM at the same time.
- **INC-003 inventory oversell.** A feature flag enabled an async reservation path. The root cause is **deliberately left unconfirmed**: traces are missing for 6 of the 14 orders.

**Source-of-truth assumptions.** The config service is authoritative for config values. The deploy system is authoritative for releases. Prometheus and synthetics are authoritative for metrics. ADRs hold architecture facts. Slack holds human claims, not facts. Incident reports are authoritative only from their publication time.

**Ground truth** for the 25 benchmark questions lives in `evaluation/benchmark_data.py`. It is never indexed and never shown to the agents.

## 6. Architecture

```mermaid
flowchart LR
  Q[question + incident + cutoff] --> P[Planner]
  P --> R[Dense + Sparse Pinecone<br/>filter: observed_ts ≤ cutoff]
  R --> F[RRF] --> G[2-hop graph expansion<br/>eligible subgraph only] --> RR[Rerank] --> V[Temporal validation]
  V --> T[Timeline] --> H[Hypotheses] --> E[Evidence assessment] --> C{Critic}
  C -- more evidence, ≤2 loops --> R
  C --> Rep[Report] --> Ver[Citation + grounding verification] --> UI[Streamlit dashboard]
```

**Stack:** Python 3.11, LangGraph 1.3, LangChain (langchain-openai via OpenRouter), Pydantic 2, Pinecone serverless (integrated embedding and rerank), NetworkX, Streamlit, Plotly, PyVis, LangSmith tracing, Pytest. **Models:** `anthropic/claude-sonnet-5.5` for hypothesis, evidence and report. `anthropic/claude-haiku-5.5` for planner, critic, grounding verifier and evaluation judge.

**Temporal guarantees:** the cutoff is enforced in the Pinecone filter, in the eligible subgraph (an edge exists only once *all* of its source documents are observed), in the deterministic timeline, in a strict final validation that raises on leakage, and in citation verification. See `docs/architecture.md`.

**Knowledge graph:** 150 nodes and 371 edges. Node types: Service, Configuration, Deployment, ErrorCode, Incident, Event, Document, Person, Hypothesis (human-stated). Edges: DEPENDS_ON (parsed from ADR text), MENTIONS, REPORTED_IN, AFFECTS, MODIFIES, DEPLOYED_IN, PRECEDED, SUPERSEDES, PROPOSES, and rule-inferred POSSIBLY_CAUSED. Each edge has source documents, an observation time, provenance and a fact/inference flag. Example: the inferred edge "config change → pool alert" becomes visible only at 10:38, while "v2.4.1 deploy → alert" is visible from 10:12. This reproduces how the real investigation was misled.

**Context assembly and safety:** evidence gets stable labels (E01…E10) and is wrapped in `<evidence>` tags declared as untrusted data. Instruction-like text is flagged. The injection record DOC-060 was retrieved in live runs and treated as data.

**Citation verification:** every cited id is checked deterministically (it exists, was retrieved and is temporally eligible). A Haiku verifier then checks whether the cited text supports each finding. Findings that fail are labelled `[UNVERIFIED]` in the report instead of being silently dropped.

## 7. Frontend

The Streamlit dashboard has:
- An incident selector, example questions, the **Knowledge Time Machine** (cutoff slider, full-hindsight toggle, available-evidence counter) and an investigate button.
- **Summary:** leading hypothesis, status, support and contradiction counts, latency, findings labelled fact, claim or inference, gaps, next steps, verification results and an execution trace.
- **Timeline:** Plotly, event time versus observation time, delayed knowledge drawn dashed, the cutoff line, and status colours.
- **Hypotheses:** each hypothesis with supporting, contradicting and missing evidence.
- **Evidence explorer:** retrieval method, ranks, RRF and rerank scores, timestamps and graph path.
- **Knowledge graph:** PyVis view of the eligible subgraph, with inferred edges dashed and provenance on hover.
- **4-way RAG comparison**, flagging future evidence.
- **Evaluation dashboard**, built from the saved results.

## 8. Evaluation methodology

There are 25 questions: 5 direct, 5 temporal, 5 multi-hop, 5 contradiction and 5 unanswerable. Each was run through four variants with the same corpus, answer model and context budget (10 chunks):

| Variant | Retrieval | Generation |
|---|---|---|
| A Dense | dense only, no filters | single answer call |
| B Hybrid | dense + sparse + RRF, no filters | single answer call |
| C Temporal hybrid | B + incident/cutoff filters + rerank | single answer call |
| D ChronoIQ | C + graph expansion + planner queries + critic loop | LangGraph agents + verification |

**Deterministic metrics:** Recall@10, Precision@10, MRR, NDCG@10 (document level), context leakage, citation validity, latency and token counts. **LLM judge (Haiku):** correctness against the ground-truth facts, per-claim faithfulness against exactly the evidence the system saw, abstention and contradiction mentions. D's status accuracy is the status assigned to the hypothesis the question asks about.

## 9. Results

Results are the measured values from `data/evaluation/summary.json` (judge v2):

| metric | A Dense | B Hybrid | C Temporal hybrid | D ChronoIQ |
|---|---|---|---|---|
| Recall@10 | 0.873 | 0.857 | 0.952 | 0.952 |
| MRR | 0.762 | 0.678 | 0.762 | 0.762 |
| NDCG@10 | 0.725 | 0.676 | 0.774 | 0.774 |
| Correctness | 0.940 | 0.930 | **0.970** | 0.880 |
| Faithfulness | 0.975 | 0.982 | **0.986** | 0.950 |
| Citation validity | 1.000 | 1.000 | 1.000 | 1.000 |
| **Future-evidence share of context** (4 cutoff questions) | **0.575** | **0.600** | 0.000 | 0.000 |
| Cutoff questions citing future evidence | 4 / 4 | 4 / 4 | 0 / 4 | 0 / 4 |
| Appropriate abstention (5 unanswerable) | 1.00 | 1.00 | 1.00 | 1.00 |
| False abstention | 0.00 | 0.00 | 0.00 | 0.00 |
| Contradiction F1 | 0.800 | 0.933 | 0.800 | 0.824 |
| Hypothesis status accuracy (8 questions) | n/a | n/a | n/a | 0.750 |
| Latency P50 / P95 | 3.7s / 7.5s | 4.3s / 6.0s | 4.6s / 7.5s | 61.4s / 90.7s |
| Model calls / tokens per question | 1 / 3.3k | 1 / 3.3k | 1 / 3.3k | 8.8 / 42.5k |

**Targets (D):** Recall@10 ≥ 0.90 ✅ · faithfulness ≥ 0.95 ✅ (0.950, at the boundary) · citation validity ✅ · zero leakage ✅ · abstention ≥ 0.90 ✅ · status accuracy ≥ 0.90 ❌ (0.75) · contradiction F1 ≥ 0.85 ❌ (0.82) · P95 ≤ 20s ❌ (91s).

## 10. Retrieval quality and failure analysis

- **Temporal filtering is the decisive component.** Without it, dense and hybrid retrieval happily surfaced the postmortem, the 11:30 correction and the 10:38 audit export for "what was known at 10:25?". The answers then cited them, which is exactly the hindsight leakage ChronoIQ exists to prevent. Temporal filtering also *improved* recall (0.95 vs 0.86–0.87), because scoping to the incident removed distractors from other days.
- **Hybrid alone did not beat dense here.** B had a lower MRR than A. The corpus is small and every record carries a descriptive title, so sparse matching added noise as often as precision. Sparse search still earned its place on identifier queries (ERR_DB_042, PR #482) in manual inspection.
- **Graph expansion gave no measurable retrieval gain** (C = D on recall@10). With 10-chunk budgets, the reranker usually keeps the documents dense and sparse already found. The graph's value in this build is explanatory (paths, provenance, the dashboard view), not recall.
- **Agentic investigation cost more than it returned on this benchmark.** D's lower correctness mostly came from *hedging*. For example, on M1 it called the gateway "probably healthy" even though a health report was available, and on C2 it said traffic data was "not in evidence" when a traffic report had been retrieved. The critic and evidence agents push towards caution, and the judge penalises missing expected facts.
- **Status failures.**
  - **T4:** at 14:15 the system rated the DDoS theory *Contradicted*, while the ground truth expects *Insufficient evidence* because the traffic report arrived at 14:20. Its reasoning used available evidence (signature errors, not login failures), so it was not leakage, but it over-reached.
  - **M3:** it rated v2.4.1's contributing role *Strongly supported* where the ground truth says *Partially supported*.
- **Ground-truth subtlety found during evaluation:** the 10:18 log already says "pool max 20". The pool reduction *was* inferable before the audit export, so ChronoIQ correctly led with it at 10:25 in live runs. The original ground truth said otherwise and was corrected before any benchmark run.

## 11. Experiments and iterations (actual)

1. **Structured output.** LangChain `function_calling` forces `tool_choice`, which Sonnet 5.5 rejects ("type tool/any not supported"). Switched to `json_schema` mode.
2. **Rate limits.** In the first benchmark pass, 55 of 100 jobs failed on OpenRouter's new-account limit of 20 requests per minute. Added retry with backoff and resumable runs.
3. **Token cap.** One structured response hit `max_tokens=3000` and was truncated. Raised the cap to 6000.
4. **Metric bug.** Status accuracy first compared against the *leading* hypothesis, which gave 0.125. Fixed to score the asked-about hypothesis, which gave 0.75.
5. **Judge bug.** Judge v1 saw evidence without timestamps, so correct time claims were graded unsupported for every variant. All 100 answers were re-graded with identical evidence (v1 results are kept in `results_judge_v1.jsonl`). D correctness moved from 0.94 to 0.88 between judge versions. That swing is the judge-noise floor for this benchmark.
6. **LangSmith.** The key returned 403 on the default endpoint. Setting `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com` and an agent address (`LANGSMITH_AGENT_ID=chronoiq`, `LANGSMITH_AGENT_ENVIRONMENT=local`) fixed it. One investigation produced 181 spans.

## 12. Learnings

- Time-awareness is a **retrieval** property, not a prompting property. Telling the A and B baselines the cutoff in the prompt did not stop them using future evidence they had been handed.
- Agent pipelines need to earn their latency. Here a 1-call temporal RAG matched or beat a 9-call agent graph on correctness. The agent graph's value is auditability (statuses, contradictions, verified citations), and that should be measured separately from accuracy.
- Evaluation harnesses have bugs too. Two of the biggest number changes in this project came from fixing the measurement, not the system.
- On short operational records, chunking is mostly about **not merging** records. Merging would mix observation times and break temporal filtering.

## 13. How AI coding tools were used

ChronoIQ was built with **Claude Code** (Anthropic's AI coding agent) running in the VS Code extension, with direct access to the local repository and terminal.

- **Scaffolding:** environment inspection, virtual environment, repository layout, VS Code launch configs and dependency installation.
- **Implementation:** dataset generator, models, ingestion, retrieval, graph, LangGraph workflow, prompts and the Streamlit UI. It checked SDK signatures (Pinecone 11) and the OpenRouter model catalogue before writing integration code.
- **Debugging:** isolated the Sonnet `tool_choice` 400 with direct API calls, diagnosed the 429 rate limits, the truncated output and the LangSmith 403 endpoint issue.
- **Testing:** wrote 24 offline pytest tests, including the mandatory delayed-observation regression for retrieval, graph and timeline, and ran live Pinecone and OpenRouter validations.
- **Evaluation:** benchmark design, runner, metrics and report generator. It also found and corrected its own ground-truth error and two harness bugs.
- **Documentation:** this report, the framework, the architecture docs and the demo script.

The human owner directed scope, chose the Python version and repository location, supplied credentials and approved creating the Pinecone resources. Commits are authored by the project owner.

## 14. Limitations

- The corpus is small (60 records), synthetic and written by the builder, and the benchmark has n = 25. Results are indicative only.
- The LLM judge is noisy (±0.06 correctness between judge versions).
- Full investigations take 61s at P50 and 91s at P95, versus a 20s target. P95 includes rate-limit waits.
- Graph edges come from rules and synthetic entity annotations. There is no learned extraction.
- Isolated ablations (graph only, rerank only, chunking strategies) were not run. D bundles several changes, so its result cannot be attributed to any single component.

## 15. Future enhancements

- A "fast investigation" mode: merge the hypothesis and evidence agents, run the critic only when the evidence assessment contains contradictions, and stream partial results.
- Ablations for rerank, graph and planner queries, plus a fixed-size versus document-aware chunking comparison on a corpus with long documents.
- LLM-based event extraction to build the graph from raw text, and confidence-free "what changed since T" diffs.
- Live connectors (Slack, Jira, GitHub, PagerDuty) with real observation timestamps from ingestion time.

## 16. Local setup

See `README.md`. In short: create a Python 3.11 venv, `pip install -r requirements.txt`, set the keys in `.env`, then run `python -m scripts.ingest`, `streamlit run app.py`, `python -m evaluation.run` and `pytest -q`.

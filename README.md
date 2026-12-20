# ChronoIQ: Temporal Hybrid GraphRAG Investigation Engine

*Every event has a story. Every conclusion needs evidence.*

**🎥 [Demo video (5 min)](https://drive.google.com/file/d/1hpQI1CHkz9tvjeyER8fDnvKSiL7Xsk-N/view?usp=drive_link)** · **📄 [Project documentation (Google Doc)](https://docs.google.com/document/d/19C1HX5aOynoXFkK3t9aS4WdU-IpmQ0Ui3jQLU_eXjXw/edit?usp=drive_link)**

ChronoIQ is an evidence-grounded investigation engine for production incidents. It reconstructs what happened, weighs competing hypotheses against supporting and contradicting evidence, and answers **"what was known at time T?"** without hindsight. Evidence that was not yet observable at the chosen cutoff can't enter retrieval, the graph, the timeline or the final report.

## How it differs from normal RAG

| Normal RAG | ChronoIQ |
|---|---|
| Uses every document it can find | Uses only documents **observable at the cutoff**: `event_time` and `observed_time` are tracked separately |
| Dense similarity only | Dense + sparse (Pinecone) + 2-hop temporal-graph proximity, fused with Reciprocal Rank Fusion → rerank |
| Generates one answer | LangGraph agents: planner → timeline → hypotheses → evidence assessment → critic (bounded loop) → report → verification |
| Citations are decorative | Citations are verified to exist, to have been retrieved and to be temporally eligible, and are then checked semantically. Unsupported findings are labelled `[UNVERIFIED]` |
| Confident guesses | Categorical hypothesis status and explicit "insufficient evidence" answers |

## Features

- **Knowledge Time Machine:** slide the observation cutoff, and retrieval, graph and timeline change live.
- An interactive Plotly timeline showing event time versus observation time, with delayed knowledge drawn as dashed lines.
- Hypothesis comparison, an evidence explorer (retrieval method, ranks, timestamps), and a PyVis graph that shows provenance and marks inferred edges.
- A four-way RAG comparison (dense / hybrid / temporal hybrid / ChronoIQ) and an evaluation dashboard built from saved, measured results.
- A **Chat** tab: a conversational front end over the same RAG system, with cited sources and the Time Machine cutoff applied.
- LangChain primitives: a `BaseRetriever` over the hybrid temporal pipeline, LCEL chains for every agent call, and `RecursiveCharacterTextSplitter` for long records.

**Full project write-up (single document):** [docs/ChronoIQ_submission.md](docs/ChronoIQ_submission.md): report, RAG framework, architecture, prompts, evaluation validity, results and demo outline.

Details: [docs/architecture.md](docs/architecture.md) · [docs/rag_framework.md](docs/rag_framework.md) · [docs/demo_script.md](docs/demo_script.md) · [evaluation report](data/evaluation/evaluation_report.md) · [evaluation validity](docs/evaluation_validity.md)

## Architecture

![ChronoIQ architecture](docs/images/architecture.png)

![Investigation modes](docs/images/workflow.png)

## Technology stack

Python 3.11 · LangGraph · LangChain (langchain-openai through OpenRouter) · Pydantic · Pinecone serverless with integrated `llama-text-embed-v2`, `pinecone-sparse-english-v0` and `bge-reranker-v2-m3` · NetworkX · Streamlit · Plotly · PyVis · Pytest. Default models: `anthropic/claude-sonnet-5.5` for reasoning and `anthropic/claude-haiku-5.5` for planner, critic, verifier and judge. Both can be changed in `.env`.

## Setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then set OPENROUTER_API_KEY and PINECONE_API_KEY
```

On macOS or Linux, use `python3.11 -m venv .venv && source .venv/bin/activate`.

## Run

```powershell
python -m ingestion.dataset_generator   # regenerate the synthetic corpus (deterministic)
python -m scripts.ingest                 # chunk, build graph, create Pinecone indexes, upsert, verify
streamlit run app.py                     # dashboard at http://localhost:8501
python -m evaluation.run --fresh         # 25 questions x 4 variants (calls Pinecone + OpenRouter)
python -m evaluation.report              # writes data/evaluation/evaluation_report.md
python -m scripts.build_submission       # rebuilds docs/ChronoIQ_submission.md from the docs and results
pytest -q                                # offline unit tests (no API keys needed)
```

In VS Code, use the launch configurations **ChronoIQ: Streamlit / Ingest / Evaluate / Pytest**.

## Data

All data is **synthetic**: a fictional company, people, vendor and tickets. There are three incidents: a checkout DB-pool outage, a JWT key-rotation login failure, and an inventory oversell whose root cause is deliberately left unconfirmed. They include misleading human assumptions, corrections, delayed observations, distractors and one prompt-injection message. Benchmark ground truth is kept in `evaluation/benchmark_data.py` and is never indexed.

## Known limitations

- Three investigation modes: single-call (default, P95 10.8s, meets every evaluation target), fast (24s) and full critic loop (90s). Simple temporal hybrid RAG (variant C) is the most accurate on plain answers (0.97) at about 5s.
- Several prompt rules and metric definitions were refined after seeing benchmark results (documented in the report). Hold-out questions are needed to rule out overfitting.
- The graph improves recall only when vector candidates are scarce (+0.10 at top-5, neutral at top-20). See the ablations in the evaluation report.
- The corpus is small (60 documents) and synthetic, and it was written by the system's builder, so the benchmark is indicative only.
- Graph relationships come from rules and synthetic annotations (entities, events), not from learned extraction.
- Correctness, faithfulness and abstention are graded by an LLM judge, which is noisy.
- Timestamps in the dashboard are UTC only.

## License

MIT. See [LICENSE](LICENSE).

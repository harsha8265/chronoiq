# ChronoIQ: 5-minute demo script

**Before recording**
- Run `streamlit run app.py` and choose a wide window.
- Pre-run one investigation (INC-001 at 10:25) so the first view isn't spent waiting on 60–100s of agent calls. Live runs take about 1 minute, so trim the waits in editing or narrate over them.
- Open `data/evaluation/evaluation_report.md` and one LangSmith trace in browser tabs.
- Close `.env`. Never show keys on screen.

| Time | Show | Say (approx.) |
|---|---|---|
| 0:00–0:30 **Problem** | Title slide or README | "During an incident the first explanation is often wrong. Here an engineer blamed the payment gateway at 10:25, and the real cause, a config change at 9:00, only surfaced at 10:38. Normal RAG answers with full hindsight: it reads the postmortem and rewrites history. For retros, audits and on-call reviews we need *what was known when*." |
| 0:30–1:00 **ChronoIQ** | Dashboard header, sidebar | "ChronoIQ is a temporal hybrid GraphRAG investigator. Every record has an event time and an observation time. The Knowledge Time Machine lets me rewind, and nothing observed after the cutoff can enter retrieval, the graph, the timeline or the report." |
| 1:00–1:40 **Architecture** | `docs/architecture.md` diagram | "Pinecone dense llama-text-embed-v2 plus sparse retrieval, fused with Reciprocal Rank Fusion, expanded two hops through a NetworkX temporal knowledge graph, reranked, then validated by a deterministic time check. A LangGraph workflow plans, builds the timeline, generates competing hypotheses, assesses supporting and contradicting evidence, runs a critic that can trigger more retrieval at most twice, writes the report and verifies every citation." |
| 1:40–2:20 **Live at 10:25** | INC-001, cutoff 10:25, "Why did checkout fail…", Summary tab, then Hypotheses tab | "At 10:25 the gateway theory is only a human claim. in my test run ChronoIQ marked it *Insufficient evidence*. It notices the 10:18 log says 'pool max 20' and PR #482, but says the rollout time is unconfirmed." Point at *Available evidence* (13/26 at 10:25). |
| 2:20–2:50 **Leakage proof** | Timeline tab | "Hidden events are not plotted. The metrics backfill describing 10:00 was only ingested at 10:35, so it isn't here. The dashed lines show knowledge that arrived late." |
| 2:50–3:20 **Move the cutoff forward** | Slide to 10:40, re-run, then full hindsight | "At 10:36 the gateway health check arrives, and the gateway theory becomes *Contradicted*. At 10:40 the config audit is in, and the inferred edge from the config change to the alert appears in the graph, dashed because it is an inference, not proof." Show the Knowledge graph tab and hover an edge for provenance. Show the Evidence tab and one citation. |
| 3:20–4:15 **Evaluation** | Evaluation tab, then the report | "25 questions, four architectures. Dense and hybrid RAG put 57–60% future evidence into context on cutoff questions, and cited it in all four. Temporal variants: zero. Honest result: simple temporal hybrid RAG was as accurate as the full agent pipeline (0.97 vs 0.88 correctness) at a twelfth of the latency. The agent pipeline's value is structured hypotheses and verified citations, and its P95 of 91 seconds misses my 20-second target. Status accuracy is 0.75 and contradiction F1 is 0.82, both under target." |
| 4:15–4:40 **AI-assisted development** | LangSmith trace, git log | "I built this with Claude Code in VS Code. It scaffolded the repo, wrote the pipeline and 24 tests, and debugged a model tool-choice incompatibility, rate limits and a LangSmith endpoint issue. It also caught two bugs in my own evaluation harness and a ground-truth error. Here is a 181-span LangSmith trace of one investigation." |
| 4:40–5:00 **Close** | Dashboard | "Key ideas: time-of-knowledge as a retrieval filter, provenance on every graph edge, and an honest benchmark. Next: a faster single-pass investigation mode, ablations, and live connectors." |

**Checklist:** the real app only, no hardcoded answers · cutoff demonstrated at 10:25 and later · citations and graph inspected · evaluation numbers read from the saved results · under 5:00.

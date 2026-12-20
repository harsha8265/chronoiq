# Why the ChronoIQ evaluation is valid, and where it isn't

This document explains what the ChronoIQ evaluation measures, why those measurements can be trusted, and what they cannot support. Every number comes from the saved files in `data/evaluation/`, which the report generator reads directly. No result was typed in by hand.

## 1. What the evaluation has to show

ChronoIQ makes four claims. Each is tied to a metric that tests it directly:

| Claim | Metric | How it's computed |
|---|---|---|
| It never uses evidence that was unknowable at the cutoff | **Context leakage rate**, and cutoff questions that cite future evidence | Deterministic: compares each chunk's `observed_ts` with the cutoff |
| It finds the right evidence | **Recall@10, MRR, NDCG@10** | Deterministic: compares retrieved document ids with hand-labelled relevant ids |
| Its answers are grounded and correct | **Faithfulness, correctness, citation validity** | Citation validity is deterministic. Faithfulness and correctness use an LLM judge |
| It reasons about competing explanations and knows when to stop | **Hypothesis status accuracy, contradiction F1, appropriate and false abstention** | Status and structured contradiction F1 are deterministic, read from the agents' own outputs. Judge-based contradiction F1 and abstention use the LLM judge |

The handout's rule, "faithfulness, not just relevance", is covered by scoring every factual claim in an answer against the exact evidence the system saw. Its emphasis on the "I don't know" path is covered by 5 unanswerable questions and a separate false-abstention rate on the 20 answerable ones. A system that refused everything would score 0 on correctness for those 20.

## 2. Why the comparisons are fair

- **Same inputs everywhere.** All six variants use the same 60-record corpus, the same Pinecone indexes, the same 25 questions, the same answer model (`claude-sonnet-5.5`) and the same 10-chunk context budget. Only the component being tested changes.
- **The baselines got a fair chance.** Variants A and B (no temporal filter) were *told* the cutoff in their prompt. Their leakage therefore shows that prompting alone doesn't prevent hindsight. They weren't set up to fail.
- **Progressive variants isolate components.** A → B adds sparse retrieval and fusion, B → C adds temporal filtering and reranking, and C → D/E/F adds agents. The retrieval ablation then isolates each retrieval component with **no LLM in the loop** (section 4).
- **Ground truth is kept apart from the system.** Benchmark answers live in `evaluation/benchmark_data.py`. They are never indexed, never shown to agents, and never placed in the graph. The corpus contains no root-cause labels: the only "answers" are the documents an investigator would really have, such as the postmortem, which itself only becomes available at its publication time.
- **The benchmark is hard in the right ways.** It includes misleading human claims, later corrections, delayed observations, irrelevant records from other services, an unrelated event at the same time, an incident whose cause is deliberately unconfirmed, and a prompt-injection message.

## 3. Why the measurements are reliable

- **The headline claim doesn't depend on the LLM judge.** Leakage is computed from timestamps alone. A and B put 57–60% future evidence into context and cited it on 4 of 4 cutoff questions, while C–F had 0%. That gap is far too large to be noise, and no grader opinion is involved.
- **Retrieval metrics are deterministic and repeatable.** The dataset generator is seeded and produced byte-identical output on two runs. Ablation runs use no LLM.
- **Judge noise was measured, not assumed.** All 100 first-pass answers were graded twice: v1 without timestamps, v2 with the same timestamped evidence the systems saw. Correctness moved by up to **0.06** between judge versions. Any judge-based difference smaller than that, which includes most differences between agent variants, should be treated as a tie.
- **The judge sees what the system saw.** In v2 the judge receives the identical evidence block, including event and observation times. It can't penalise a correct time claim, and it can't reward knowledge the system didn't have.
- **A deterministic check backs up the judge where possible.** Contradiction detection is scored both by the judge and directly from the agents' own `Contradicted` labels. The two agree within one question.
- **Failures were inspected by hand, not just counted.** Every metric change below came from reading individual rows: the C4 answers, the U3 answer, the contradiction "false positives".

## 4. The ablations test causes, not just outcomes

The handout says RAG systems fail at chunking and retrieval. Both were tested directly:

| Question | Experiment | Result |
|---|---|---|
| Does temporal filtering help or only restrict? | hybrid vs hybrid + temporal | Leakage 24 → 0, and recall *rose* 0.857 → 0.897 |
| What does reranking contribute? | with vs without rerank | +0.055 recall at top-20 |
| When does the graph beat vector search? | graph on/off at top-20 and top-5, plus graph-only | Neutral at top-20; +0.10 recall at top-5 (6 wins, 0 losses); graph-only 0.15 |
| Does chunking strategy matter? | document-aware vs fixed 128-token windows | 0.952 vs 0.873 recall, and fixed windows **hid 2 valid documents** at the cutoff |

The chunking result is a mechanism, not just a score. A window that mixes records must take the latest record's observation time, so it hides earlier evidence. That explains *why* the design works.

## 5. Ledger of every change made after seeing results

These are the most important threats to validity, so all of them are listed with their effect:

| # | Change | Why | Applied to | Effect on ChronoIQ |
|---|---|---|---|---|
| 1 | Ground truth for "root cause at 10:25" corrected | Evidence available at 10:25 *did* hint at the cause | All variants, **before any benchmark run** | Neutral (made the test harder, not easier) |
| 2 | Status metric scores the asked-about hypothesis, not the leading one | The metric compared the wrong hypothesis (0.125) | All agent variants | Raised (0.125 → 0.75) |
| 3 | Judge v2 sees timestamps | Correct time claims were marked unsupported | **All 100 answers re-graded** | Mixed: D correctness *fell* 0.94 → 0.88 |
| 4 | C4 status keywords disambiguated | Matched "VACUUM was unrelated" instead of "VACUUM contributed" | All agent variants | Raised one question |
| 5 | Contradiction metric v2 (aliases; precision checked against everything the corpus contradicts) | Aliases and correct extra findings were counted as errors | **All variants**, baselines included | Raised every variant (A: 0.80 → 0.92) |
| 6 | Status-discipline prompt rule | T4 and M3 over-claimed | D, E, F (re-run in full) | Raised status accuracy; may be overfit |
| 7 | Abstention prompt rule | U3 answered correctly but didn't flag an abstention | F (re-run on all 25 to check false abstentions) | Raised abstention 0.8 → 1.0; may be overfit |
| 8 | Top-5 ablation setting | Top-20 showed no graph effect | Retrieval ablation only | Both settings reported |
| 9 | Injection prompt rule | "Solar flare" hypothesis appeared | E, F (partial run) | **No effect, reverted**, partial results archived |

The safeguards:
- **Metric fixes (2–5) were applied to every variant.** Change 5 raised the baselines as much as ChronoIQ.
- **The original numbers are still reported** next to the corrected ones (`contradiction_v1_keyword`, `judge_v1`, `D_before_fixes`, `F_before_abstention_rule`).
- **One change made ChronoIQ look worse** (3), and one experiment that failed was reported, not hidden (9).
- **Prompt rules 6 and 7 are the real overfitting risk.** They were written after seeing specific failing questions, so the metrics they raised are flagged as possibly overfit wherever they appear.

## 6. What the evidence supports, and how strongly

| Strength | Claim | Why |
|---|---|---|
| **Strong** | Temporal filtering at retrieval time eliminates hindsight leakage, and prompting alone does not | Deterministic metric, very large effect (57–60% vs 0%), consistent across all cutoff questions |
| **Strong** | Document-aware chunking beats fixed windows for time-aware retrieval | Deterministic metrics plus a clear mechanism (window observation time hides evidence) |
| **Moderate** | Reranking is the largest retrieval gain; the graph helps only when candidates are scarce | Deterministic, but n = 25 and the top-5 setting was chosen after the top-20 result |
| **Moderate** | Single-call mode cuts P95 latency from about 90s to about 11s while keeping retrieval and grounding quality | Latency is measured directly; quality differences are within judge noise |
| **Weak** | Single-call mode "meets every target" | Two contributing prompt rules were tuned on this benchmark; needs hold-out questions |
| **Not supported** | ChronoIQ's agents answer more accurately than simple temporal RAG | Variant C has the highest correctness (0.97); agent differences are within judge noise. The agents' measured value is structure (statuses, contradictions, verified citations), not accuracy |

## 7. Limits that remain

- **Small, synthetic, self-written benchmark.** n = 25 questions over 60 records written by the builder. One question equals 0.04 correctness. The results show the method works and identify the mechanisms involved; they don't measure production accuracy.
- **No hold-out set.** The next step is 15–20 new questions written by someone else, run once with no further tuning.
- **One judge model, Haiku**, from the same family as the answer model, so shared biases are possible. A second judge from another model family would reduce this.
- **Latency was measured on a rate-limited account**, so P95 for the slow modes includes retry waits. Single-call P95 (10.8s) came from a run with no failed requests, though silent retries cannot be fully ruled out.

## 8. How a reviewer can check this

```powershell
pytest -q                               # 27 offline tests incl. temporal leakage regressions
python -m evaluation.ablation           # deterministic retrieval ablation (no LLM)
python -m evaluation.report             # regenerates the report from saved results
```

The raw per-question rows are in `data/evaluation/results.jsonl`. They include each answer, the retrieved document ids, the leaked document ids, the citations and the judge's notes, so any number in the report can be traced back to individual answers.

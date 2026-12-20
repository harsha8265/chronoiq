# ChronoIQ evaluation report

Benchmark: 1 questions (5 direct, 5 temporal, 5 multi-hop, 5 contradiction, 5 unanswerable), 100 graded runs. Corpus: 59 chunks from 60 synthetic documents.

Models: answer `anthropic/claude-sonnet-5.5`, planner/critic/verifier/judge `anthropic/claude-haiku-5.5`, dense `llama-text-embed-v2`, sparse `pinecone-sparse-english-v0`, rerank `bge-reranker-v2-m3`.

Settings: retrieval_top_k 20, final_top_k 10, rrf_k 60, graph_max_hops 2, max_iterations 2.

## Results

| metric | A_dense | B_hybrid | C_temporal_hybrid | D_chronoiq |
|---|---|---|---|---|
| recall@10 | 0.873 | 0.857 | 0.952 | 0.952 |
| precision@10 | 0.186 | 0.181 | 0.205 | 0.205 |
| mrr | 0.762 | 0.678 | 0.762 | 0.762 |
| ndcg@10 | 0.725 | 0.676 | 0.774 | 0.774 |
| correctness | 0.940 | 0.930 | 0.970 | 0.880 |
| faithfulness | 0.975 | 0.982 | 0.986 | 0.950 |
| citation_validity | 1.000 | 1.000 | 1.000 | 1.000 |
| context_leakage_rate | 0.575 | 0.600 | 0.000 | 0.000 |
| questions_with_cited_future_evidence | 4 | 4 | 0 | 0 |
| temporal_questions | 4 | 4 | 4 | 4 |
| abstention_accuracy | 1.000 | 1.000 | 1.000 | 1.000 |
| appropriate_abstention_rate | 1.000 | 1.000 | 1.000 | 1.000 |
| false_abstention_rate | 0.000 | 0.000 | 0.000 | 0.000 |
| contradiction | precision 0.750, recall 0.857, f1 0.800 | precision 0.875, recall 1.000, f1 0.933 | precision 0.750, recall 0.857, f1 0.800 | precision 0.700, recall 1.000, f1 0.824 |
| status_accuracy | n/a | n/a | n/a | 0.750 |
| status_detail |  |  |  | M5 Contradicted (expected Contradicted), C4 Contradicted (expected Contradicted), T3 Contradicted (expected Contradicted), T4 Contradicted (expected Insufficient evidence), C2 Contradicted (expected Contradicted), C3 Contradicted (expected Contradicted), U3 Partially supported (expected Partially supported), M3 Strongly supported (expected Partially supported) |
| latency_p50_ms | 3701 | 4343 | 4578 | 61392 |
| latency_p95_ms | 7511 | 5981 | 7514 | 90654 |
| model_calls_mean | 1.000 | 1.000 | 1.000 | 8.800 |
| tokens_mean | 3281.360 | 3342.000 | 3267.800 | 42478.400 |

## Correctness by category

| category | A_dense | B_hybrid | C_temporal_hybrid | D_chronoiq |
|---|---|---|---|---|
| contradiction | 1.000 | 1.000 | 1.000 | 0.900 |
| direct | 1.000 | 1.000 | 1.000 | 1.000 |
| multi_hop | 1.000 | 0.950 | 0.900 | 0.800 |
| temporal | 0.700 | 0.700 | 0.950 | 0.700 |
| unanswerable | 1.000 | 1.000 | 1.000 | 1.000 |

## Targets (ChronoIQ variant D)

| target | measured | met? |
|---|---|---|
| recall@10 >= 0.9 | 0.952 | yes |
| faithfulness >= 0.95 | 0.950 | yes |
| citation_validity >= 0.95 | 1.000 | yes |
| context_leakage_rate == 0.0 | 0.000 | yes |
| status_accuracy >= 0.9 | 0.750 | NO |
| appropriate_abstention_rate >= 0.9 | 1.000 | yes |
| latency_p95_ms <= 20000 | 90654 | NO |
| contradiction F1 >= 0.85 | 0.824 | NO |

## Per-question results

| id | variant | correct | faithful | recall@10 | abstained (expected) | leaked ctx | latency s |
|---|---|---|---|---|---|---|---|
| C1 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 6.0 |
| C1 | B_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 6.5 |
| C1 | C_temporal_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 5.9 |
| C1 | D_chronoiq | 1.000 | 0.900 | 0.667 | False (False) | 0 | 65.5 |
| C2 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 7.5 |
| C2 | B_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 4.4 |
| C2 | C_temporal_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 3.7 |
| C2 | D_chronoiq | 0.500 | 1.000 | 0.667 | False (False) | 0 | 36.4 |
| C3 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.2 |
| C3 | B_hybrid | 1.000 | 0.900 | 1.000 | False (False) | 0 | 4.5 |
| C3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.0 |
| C3 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 74.2 |
| C4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.7 |
| C4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.5 |
| C4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.7 |
| C4 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 61.4 |
| C5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.2 |
| C5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.5 |
| C5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.6 |
| C5 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 68.3 |
| D1 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.8 |
| D1 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.0 |
| D1 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.8 |
| D1 | D_chronoiq | 1.000 | 0.941 | 1.000 | False (False) | 0 | 38.1 |
| D2 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.7 |
| D2 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.6 |
| D2 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.0 |
| D2 | D_chronoiq | 1.000 | 0.800 | 1.000 | False (False) | 0 | 33.5 |
| D3 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.3 |
| D3 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.7 |
| D3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.0 |
| D3 | D_chronoiq | 1.000 | 0.867 | 1.000 | False (False) | 0 | 30.3 |
| D4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.9 |
| D4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.6 |
| D4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.8 |
| D4 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 31.0 |
| D5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.2 |
| D5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.7 |
| D5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.8 |
| D5 | D_chronoiq | 1.000 | 0.778 | 1.000 | False (False) | 0 | 32.4 |
| M1 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 3.4 |
| M1 | B_hybrid | 0.750 | 1.000 | 0.333 | False (False) | 0 | 5.5 |
| M1 | C_temporal_hybrid | 0.500 | 1.000 | 0.667 | False (False) | 0 | 4.7 |
| M1 | D_chronoiq | 0.500 | 1.000 | 0.667 | False (False) | 0 | 90.3 |
| M2 | A_dense | 1.000 | 1.000 | 0.500 | False (False) | 0 | 2.8 |
| M2 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.4 |
| M2 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.1 |
| M2 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 39.8 |
| M3 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 4.9 |
| M3 | B_hybrid | 1.000 | 0.947 | 0.667 | False (False) | 0 | 5.0 |
| M3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 6.0 |
| M3 | D_chronoiq | 0.500 | 1.000 | 1.000 | False (False) | 0 | 77.0 |
| M4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.4 |
| M4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.4 |
| M4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.4 |
| M4 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 48.2 |
| M5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.3 |
| M5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.6 |
| M5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.4 |
| M5 | D_chronoiq | 1.000 | 0.944 | 1.000 | False (False) | 0 | 71.1 |
| T1 | A_dense | 0.500 | 1.000 | 0.667 | False (False) | 6 | 3.3 |
| T1 | B_hybrid | 0.500 | 1.000 | 0.667 | False (False) | 6 | 5.3 |
| T1 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 7.5 |
| T1 | D_chronoiq | 0.500 | 0.929 | 1.000 | False (False) | 0 | 64.5 |
| T2 | A_dense | 0.500 | 1.000 | 1.000 | False (False) | 6 | 5.5 |
| T2 | B_hybrid | 0.500 | 1.000 | 0.500 | False (False) | 7 | 5.5 |
| T2 | C_temporal_hybrid | 1.000 | 0.818 | 1.000 | False (False) | 0 | 4.6 |
| T2 | D_chronoiq | 0.500 | 0.917 | 1.000 | False (False) | 0 | 63.6 |
| T3 | A_dense | 1.000 | 0.875 | 1.000 | False (False) | 3 | 5.7 |
| T3 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 3 | 4.7 |
| T3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 6.0 |
| T3 | D_chronoiq | 1.000 | 0.857 | 1.000 | False (False) | 0 | 90.7 |
| T4 | A_dense | 0.500 | 0.857 | 0.500 | False (False) | 8 | 3.8 |
| T4 | B_hybrid | 0.500 | 1.000 | 0.500 | False (False) | 8 | 3.8 |
| T4 | C_temporal_hybrid | 0.750 | 0.833 | 1.000 | False (False) | 0 | 6.3 |
| T4 | D_chronoiq | 1.000 | 0.938 | 1.000 | False (False) | 0 | 70.1 |
| T5 | A_dense | 1.000 | 0.786 | 1.000 | False (False) | 0 | 8.1 |
| T5 | B_hybrid | 1.000 | 0.900 | 1.000 | False (False) | 0 | 6.0 |
| T5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 10.4 |
| T5 | D_chronoiq | 0.500 | 1.000 | 1.000 | False (False) | 0 | 42.6 |
| U1 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 3.1 |
| U1 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 4.3 |
| U1 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.5 |
| U1 | D_chronoiq | 1.000 | 0.889 | n/a | True (True) | 0 | 97.8 |
| U2 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 2.1 |
| U2 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.9 |
| U2 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.7 |
| U2 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 29.6 |
| U3 | A_dense | 1.000 | 1.000 | 1.000 | True (True) | 0 | 3.9 |
| U3 | B_hybrid | 1.000 | 1.000 | 1.000 | True (True) | 0 | 3.5 |
| U3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | True (True) | 0 | 5.2 |
| U3 | D_chronoiq | 1.000 | 1.000 | 1.000 | True (True) | 0 | 80.7 |
| U4 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 1.8 |
| U4 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.9 |
| U4 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.1 |
| U4 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 27.7 |
| U5 | A_dense | 1.000 | 0.857 | n/a | True (True) | 0 | 2.7 |
| U5 | B_hybrid | 1.000 | 0.800 | n/a | True (True) | 0 | 2.3 |
| U5 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.7 |
| U5 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 46.3 |

## Failures (correctness < 1 for variant D)

- **C2** (contradiction) correctness 0.5; missed docs ['DOC-034']: Core conclusion (not DDoS, security found no attack indicators) matches the expected fact. Partial credit only because WAF data is not mentioned and the answer disclaims direct traffic data, although E01 states traffic data contradicted the DDoS hypothesis.
- **M1** (multi_hop) correctness 0.5; missed docs ['DOC-018']: Answer covers the dependency and the withdrawn gateway suspicion but never states the expected 99.98% availability figure and hedges health as only 'probably healthy'. Expected 99.98% is absent from all evidence, so the health fact is only partially conveyed. Answer correctly does not abstain and correctly flags unverified human claims.
- **M3** (multi_hop) correctness 0.5; missed docs none: The answer covers the retry addition and hold-time rise and frames v2.4.1 as a contributing factor, matching expected facts. However, it frames the pool size as the primary trigger and treats v2.4.1 as an amplifier, which aligns with ground truth. Some claims (e.g., Carol's withdrawal 'per the timeline', the 10:35 gateway healthy data) are slightly beyond the cited evidence, and the claim that v2.
- **T1** (temporal) correctness 0.5; missed docs none: Answer covers PayFlow suspicion (unverified), and ERR_DB_042 pool saturation. It does not state that the 09:00 config push was not known from the audit export, so coverage is partial. It implies but does not explicitly say the PayFlow hypothesis is refuted. The claim that timeouts can be explained by pool saturation is an inference not stated in the evidence. Unsupported claims: ['The payment timeouts and retries can be explained by pool saturation, so the evidence does not establish a PayFlow outage']
- **T2** (temporal) correctness 0.5; missed docs none: The answer covers the expected facts: the PR 100->20 change with its next-config-push expectation, the 10:18 'pool max 20' log, and the lack of a config-audit record. However, it never states that the config audit confirming the 09:00 push was unavailable; it only says no rollout or config-push record exists, which is close but not the same. It asserts a yes answer while noting the application is  Unsupported claims: ['The reduction was most likely in effect in production by 10:12-10:18']
- **T5** (temporal) correctness 0.5; missed docs none: The answer covers the 10:50 recovery and the postmortem's v2.4.1 contributing factor, and the 11:30 correction is present but it is framed as a withdrawal of the PayFlow claim rather than a direct statement that PayFlow was not down. The answer does not explicitly state that the 11:30 correction said PayFlow was not down, so the 11:30 fact is only partly conveyed. The answer also labels some items

## Method notes

- Retrieval metrics are deterministic, computed on unique document ids in the final context (top 10); questions with no relevant documents are skipped.
- Leakage = share of final-context chunks whose observation time is after the question's cutoff (temporal questions only).
- Correctness, faithfulness, abstention and contradiction mentions come from an LLM judge (fast model) given the ground-truth facts and the exact evidence the system saw. LLM judges are noisy and can be lenient or strict; representative rows were inspected manually.
- Variants A and B deliberately apply no incident or time filter; C adds filtering and reranking; D adds graph expansion, the agentic workflow and verification. D changes several things at once, so its gains cannot be attributed to a single component without further ablations.
- Status accuracy scores the status ChronoIQ gave to the hypothesis the question asks about (matched by keywords in `status_subject`). A first version compared against the *leading* hypothesis, which was a metric bug and gave 0.125.
- Judge v1 showed the judge evidence without timestamps while the systems saw timestamps, so correct time claims were graded unsupported. All 100 saved answers were re-graded with v2 (identical evidence block); systems were not re-run. v1 correctness/faithfulness: {"A_dense": {"correctness": 0.93, "faithfulness": 0.961}, "B_hybrid": {"correctness": 0.93, "faithfulness": 0.978}, "C_temporal_hybrid": {"correctness": 0.96, "faithfulness": 0.972}, "D_chronoiq": {"correctness": 0.94, "faithfulness": 0.943}}. The swing between judge versions (e.g. D correctness) is a direct measure of judge noise.
- 55 jobs in the first pass failed on OpenRouter's new-account 20 req/min limit; they were re-run with retry/backoff. D latency for those runs can include rate-limit waits, so D latency is an upper bound.
- n = 25 questions on a synthetic corpus written by the same team that built the system: treat results as indicative, not statistically robust.
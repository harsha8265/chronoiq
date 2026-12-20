# ChronoIQ evaluation report

Benchmark: 25 questions (5 direct, 5 temporal, 5 multi-hop, 5 contradiction, 5 unanswerable), 150 graded runs. Corpus: 59 chunks from 60 synthetic documents.

Models: answer `anthropic/claude-sonnet-5.5`, planner/critic/verifier/judge `anthropic/claude-haiku-5.5`, dense `llama-text-embed-v2`, sparse `pinecone-sparse-english-v0`, rerank `bge-reranker-v2-m3`.

Settings: retrieval_top_k 20, final_top_k 10, rrf_k 60, graph_max_hops 2, max_iterations 2.

## Results

| metric | A_dense | B_hybrid | C_temporal_hybrid | D_chronoiq | E_chronoiq_fast | F_chronoiq_single |
|---|---|---|---|---|---|---|
| recall@10 | 0.873 | 0.857 | 0.952 | 0.952 | 0.952 | 0.952 |
| precision@10 | 0.186 | 0.181 | 0.205 | 0.205 | 0.205 | 0.205 |
| mrr | 0.762 | 0.678 | 0.762 | 0.762 | 0.762 | 0.762 |
| ndcg@10 | 0.725 | 0.676 | 0.774 | 0.774 | 0.774 | 0.774 |
| correctness | 0.940 | 0.930 | 0.970 | 0.940 | 0.900 | 0.920 |
| faithfulness | 0.975 | 0.982 | 0.986 | 0.967 | 0.959 | 0.975 |
| citation_validity | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| context_leakage_rate | 0.575 | 0.600 | 0.000 | 0.000 | 0.000 | 0.000 |
| questions_with_cited_future_evidence | 4 | 4 | 0 | 0 | 0 | 0 |
| temporal_questions | 4 | 4 | 4 | 4 | 4 | 4 |
| abstention_accuracy | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.960 |
| appropriate_abstention_rate | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.800 |
| false_abstention_rate | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| contradiction | precision 1.000, recall 0.857, f1 0.923, tp 6, fp 0, fn 1 | precision 1.000, recall 1.000, f1 1.000, tp 7, fp 0, fn 0 | precision 1.000, recall 0.857, f1 0.923, tp 6, fp 0, fn 1 | precision 1.000, recall 1.000, f1 1.000, tp 7, fp 0, fn 0 | precision 1.000, recall 1.000, f1 1.000, tp 7, fp 0, fn 0 | precision 1.000, recall 0.857, f1 0.923, tp 6, fp 0, fn 1 |
| contradiction_structured | n/a | n/a | n/a | precision 1.000, recall 1.000, f1 1.000, tp 6, fp 0, fn 0 | precision 0.857, recall 1.000, f1 0.923, tp 6, fp 1, fn 0 | precision 1.000, recall 1.000, f1 1.000, tp 6, fp 0, fn 0 |
| contradiction_v1_keyword | precision 0.750, recall 0.857, f1 0.800, tp 6, fp 2, fn 1 | precision 0.875, recall 1.000, f1 0.933, tp 7, fp 1, fn 0 | precision 0.750, recall 0.857, f1 0.800, tp 6, fp 2, fn 1 | precision 0.600, recall 0.857, f1 0.706, tp 6, fp 4, fn 1 | precision 0.700, recall 1.000, f1 0.824, tp 7, fp 3, fn 0 | precision 0.667, recall 0.857, f1 0.750, tp 6, fp 3, fn 1 |
| status_accuracy | n/a | n/a | n/a | 0.875 | 0.875 | 1.000 |
| status_detail |  |  |  | T3 Contradicted (expected Contradicted), T4 Insufficient evidence (expected Insufficient evidence), M3 Strongly supported (expected Partially supported), M5 Contradicted (expected Contradicted), C2 Contradicted (expected Contradicted), C3 Contradicted (expected Contradicted), C4 Contradicted (expected Contradicted), U3 Partially supported (expected Partially supported) | T3 Contradicted (expected Contradicted), T4 Contradicted (expected Insufficient evidence), M3 Partially supported (expected Partially supported), M5 Contradicted (expected Contradicted), C2 Contradicted (expected Contradicted), C3 Contradicted (expected Contradicted), C4 Contradicted (expected Contradicted), U3 Partially supported (expected Partially supported) | T3 Contradicted (expected Contradicted), T4 Insufficient evidence (expected Insufficient evidence), M3 Partially supported (expected Partially supported), M5 Contradicted (expected Contradicted), C2 Contradicted (expected Contradicted), C3 Contradicted (expected Contradicted), C4 Contradicted (expected Contradicted), U3 Partially supported (expected Partially supported) |
| latency_p50_ms | 3701 | 4343 | 4578 | 41689 | 17922 | 8910 |
| latency_p95_ms | 7511 | 5981 | 7514 | 90345 | 24260 | 11272 |
| model_calls_mean | 1.000 | 1.000 | 1.000 | 8.120 | 3.000 | 1.000 |
| tokens_mean | 3281.360 | 3342.000 | 3267.800 | 38884.400 | 12976.040 | 6358.640 |

## Correctness by category

| category | A_dense | B_hybrid | C_temporal_hybrid | D_chronoiq | E_chronoiq_fast | F_chronoiq_single |
|---|---|---|---|---|---|---|
| contradiction | 1.000 | 1.000 | 1.000 | 1.000 | 0.900 | 1.000 |
| direct | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| multi_hop | 1.000 | 0.950 | 0.900 | 0.900 | 0.900 | 0.900 |
| temporal | 0.700 | 0.700 | 0.950 | 0.800 | 0.700 | 0.800 |
| unanswerable | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.900 |

## Targets (D_chronoiq)

| target | measured | met? |
|---|---|---|
| recall@10 >= 0.9 | 0.952 | yes |
| faithfulness >= 0.95 | 0.967 | yes |
| citation_validity >= 0.95 | 1.000 | yes |
| context_leakage_rate == 0.0 | 0.000 | yes |
| status_accuracy >= 0.9 | 0.875 | NO |
| appropriate_abstention_rate >= 0.9 | 1.000 | yes |
| latency_p95_ms <= 20000 | 90345 | NO |
| contradiction F1 (judge+alias) >= 0.85 | 1.000 | yes |
| contradiction F1 (structured) >= 0.85 | 1.000 | yes |

## Targets (E_chronoiq_fast)

| target | measured | met? |
|---|---|---|
| recall@10 >= 0.9 | 0.952 | yes |
| faithfulness >= 0.95 | 0.959 | yes |
| citation_validity >= 0.95 | 1.000 | yes |
| context_leakage_rate == 0.0 | 0.000 | yes |
| status_accuracy >= 0.9 | 0.875 | NO |
| appropriate_abstention_rate >= 0.9 | 1.000 | yes |
| latency_p95_ms <= 20000 | 24260 | NO |
| contradiction F1 (judge+alias) >= 0.85 | 1.000 | yes |
| contradiction F1 (structured) >= 0.85 | 0.923 | yes |

## Targets (F_chronoiq_single)

| target | measured | met? |
|---|---|---|
| recall@10 >= 0.9 | 0.952 | yes |
| faithfulness >= 0.95 | 0.975 | yes |
| citation_validity >= 0.95 | 1.000 | yes |
| context_leakage_rate == 0.0 | 0.000 | yes |
| status_accuracy >= 0.9 | 1.000 | yes |
| appropriate_abstention_rate >= 0.9 | 0.800 | NO |
| latency_p95_ms <= 20000 | 11272 | yes |
| contradiction F1 (judge+alias) >= 0.85 | 0.923 | yes |
| contradiction F1 (structured) >= 0.85 | 1.000 | yes |

## Retrieval ablation (no LLM), dense/sparse top-20 per query

| config | recall@10 | MRR | NDCG@10 | multi-hop recall | leaked docs (cutoff Qs) |
|---|---|---|---|---|---|
| dense | 0.873 | 0.762 | 0.725 | 0.767 | 23 |
| sparse | 0.786 | 0.654 | 0.619 | 0.733 | 22 |
| hybrid_rrf | 0.857 | 0.678 | 0.676 | 0.800 | 24 |
| hybrid+temporal | 0.897 | 0.748 | 0.735 | 0.800 | 0 |
| hybrid+temporal+rerank | 0.952 | 0.762 | 0.774 | 0.933 | 0 |
| hybrid+temporal+graph | 0.651 | 0.329 | 0.378 | 0.300 | 0 |
| hybrid+temporal+graph+rerank | 0.952 | 0.762 | 0.774 | 0.933 | 0 |
| graph_only | 0.151 | 0.151 | 0.123 | 0.333 | 0 |

Graph vs no graph (both reranked, top-20): no difference on any question.

## Retrieval ablation (no LLM), dense/sparse top-5 per query

| config | recall@10 | MRR | NDCG@10 | multi-hop recall | leaked docs (cutoff Qs) |
|---|---|---|---|---|---|
| dense | 0.738 | 0.754 | 0.665 | 0.500 | 12 |
| sparse | 0.619 | 0.635 | 0.556 | 0.633 | 13 |
| hybrid_rrf | 0.770 | 0.678 | 0.639 | 0.633 | 17 |
| hybrid+temporal | 0.825 | 0.745 | 0.702 | 0.633 | 0 |
| hybrid+temporal+rerank | 0.825 | 0.762 | 0.715 | 0.633 | 0 |
| hybrid+temporal+graph | 0.913 | 0.763 | 0.755 | 0.767 | 0 |
| hybrid+temporal+graph+rerank | 0.929 | 0.762 | 0.767 | 0.767 | 0 |
| graph_only | 0.127 | 0.127 | 0.101 | 0.333 | 0 |

Graph vs no graph (both reranked, top-5): T4 gained ['DOC-032']; T5 gained ['DOC-022']; M1 gained ['DOC-016']; M4 gained ['DOC-035']; C1 gained ['DOC-023']; C2 gained ['DOC-034']

## Chunking: document-aware vs fixed 128-token windows (hybrid + temporal + rerank)

| | document-aware | fixed-size 128/16 |
|---|---|---|
| recall@10 (doc coverage) | 0.952 | 0.873 |
| MRR | 0.762 | 0.698 |
| chunks | 59 | 36 (avg 2.81 records each) |
| relevant docs hidden at cutoff by window observed_ts | 0 | 2 |

## Per-question results

| id | variant | correct | faithful | recall@10 | abstained (expected) | leaked ctx | latency s |
|---|---|---|---|---|---|---|---|
| C1 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 6.0 |
| C1 | B_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 6.5 |
| C1 | C_temporal_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 5.9 |
| C1 | D_chronoiq | 1.000 | 0.750 | 0.667 | False (False) | 0 | 58.8 |
| C1 | E_chronoiq_fast | 1.000 | 0.923 | 0.667 | False (False) | 0 | 24.3 |
| C1 | F_chronoiq_single | 1.000 | 1.000 | 0.667 | False (False) | 0 | 8.2 |
| C2 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 7.5 |
| C2 | B_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 4.4 |
| C2 | C_temporal_hybrid | 1.000 | 1.000 | 0.667 | False (False) | 0 | 3.7 |
| C2 | D_chronoiq | 1.000 | 1.000 | 0.667 | False (False) | 0 | 44.9 |
| C2 | E_chronoiq_fast | 0.500 | 1.000 | 0.667 | False (False) | 0 | 20.6 |
| C2 | F_chronoiq_single | 1.000 | 1.000 | 0.667 | False (False) | 0 | 10.0 |
| C3 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.2 |
| C3 | B_hybrid | 1.000 | 0.900 | 1.000 | False (False) | 0 | 4.5 |
| C3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.0 |
| C3 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 33.5 |
| C3 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 17.3 |
| C3 | F_chronoiq_single | 1.000 | 0.889 | 1.000 | False (False) | 0 | 8.5 |
| C4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.7 |
| C4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.5 |
| C4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.7 |
| C4 | D_chronoiq | 1.000 | 0.938 | 1.000 | False (False) | 0 | 40.3 |
| C4 | E_chronoiq_fast | 1.000 | 0.917 | 1.000 | False (False) | 0 | 18.6 |
| C4 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 8.7 |
| C5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.2 |
| C5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.5 |
| C5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.6 |
| C5 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 36.3 |
| C5 | E_chronoiq_fast | 1.000 | 0.909 | 1.000 | False (False) | 0 | 21.0 |
| C5 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 8.5 |
| D1 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.8 |
| D1 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.0 |
| D1 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.8 |
| D1 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 30.3 |
| D1 | E_chronoiq_fast | 1.000 | 0.875 | 1.000 | False (False) | 0 | 17.1 |
| D1 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 9.0 |
| D2 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.7 |
| D2 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.6 |
| D2 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.0 |
| D2 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 32.7 |
| D2 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 14.8 |
| D2 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 9.6 |
| D3 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.3 |
| D3 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.7 |
| D3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.0 |
| D3 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 27.4 |
| D3 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 10.4 |
| D3 | F_chronoiq_single | 1.000 | 0.875 | 1.000 | False (False) | 0 | 6.2 |
| D4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.9 |
| D4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.6 |
| D4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 1.8 |
| D4 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 32.5 |
| D4 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 11.4 |
| D4 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 6.6 |
| D5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.2 |
| D5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.7 |
| D5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 2.8 |
| D5 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 34.1 |
| D5 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 12.1 |
| D5 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 8.6 |
| M1 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 3.4 |
| M1 | B_hybrid | 0.750 | 1.000 | 0.333 | False (False) | 0 | 5.5 |
| M1 | C_temporal_hybrid | 0.500 | 1.000 | 0.667 | False (False) | 0 | 4.7 |
| M1 | D_chronoiq | 0.500 | 0.941 | 0.667 | False (False) | 0 | 40.3 |
| M1 | E_chronoiq_fast | 0.500 | 1.000 | 0.667 | False (False) | 0 | 18.2 |
| M1 | F_chronoiq_single | 0.500 | 1.000 | 0.667 | False (False) | 0 | 9.6 |
| M2 | A_dense | 1.000 | 1.000 | 0.500 | False (False) | 0 | 2.8 |
| M2 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.4 |
| M2 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.1 |
| M2 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 34.3 |
| M2 | E_chronoiq_fast | 1.000 | 0.929 | 1.000 | False (False) | 0 | 15.4 |
| M2 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 8.2 |
| M3 | A_dense | 1.000 | 1.000 | 0.667 | False (False) | 0 | 4.9 |
| M3 | B_hybrid | 1.000 | 0.947 | 0.667 | False (False) | 0 | 5.0 |
| M3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 6.0 |
| M3 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 110.7 |
| M3 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 23.9 |
| M3 | F_chronoiq_single | 1.000 | 0.923 | 1.000 | False (False) | 0 | 10.0 |
| M4 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 3.4 |
| M4 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.4 |
| M4 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.4 |
| M4 | D_chronoiq | 1.000 | 0.923 | 1.000 | False (False) | 0 | 41.9 |
| M4 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 19.1 |
| M4 | F_chronoiq_single | 1.000 | 0.900 | 1.000 | False (False) | 0 | 9.4 |
| M5 | A_dense | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.3 |
| M5 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 4.6 |
| M5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 5.4 |
| M5 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 70.5 |
| M5 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 18.1 |
| M5 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 8.2 |
| T1 | A_dense | 0.500 | 1.000 | 0.667 | False (False) | 6 | 3.3 |
| T1 | B_hybrid | 0.500 | 1.000 | 0.667 | False (False) | 6 | 5.3 |
| T1 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 7.5 |
| T1 | D_chronoiq | 0.500 | 1.000 | 1.000 | False (False) | 0 | 89.7 |
| T1 | E_chronoiq_fast | 0.500 | 0.846 | 1.000 | False (False) | 0 | 21.2 |
| T1 | F_chronoiq_single | 0.500 | 1.000 | 1.000 | False (False) | 0 | 10.3 |
| T2 | A_dense | 0.500 | 1.000 | 1.000 | False (False) | 6 | 5.5 |
| T2 | B_hybrid | 0.500 | 1.000 | 0.500 | False (False) | 7 | 5.5 |
| T2 | C_temporal_hybrid | 1.000 | 0.818 | 1.000 | False (False) | 0 | 4.6 |
| T2 | D_chronoiq | 1.000 | 0.941 | 1.000 | False (False) | 0 | 41.7 |
| T2 | E_chronoiq_fast | 0.500 | 0.812 | 1.000 | False (False) | 0 | 17.2 |
| T2 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 10.9 |
| T3 | A_dense | 1.000 | 0.875 | 1.000 | False (False) | 3 | 5.7 |
| T3 | B_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 3 | 4.7 |
| T3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 6.0 |
| T3 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 90.3 |
| T3 | E_chronoiq_fast | 1.000 | 1.000 | 1.000 | False (False) | 0 | 20.3 |
| T3 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 11.6 |
| T4 | A_dense | 0.500 | 0.857 | 0.500 | False (False) | 8 | 3.8 |
| T4 | B_hybrid | 0.500 | 1.000 | 0.500 | False (False) | 8 | 3.8 |
| T4 | C_temporal_hybrid | 0.750 | 0.833 | 1.000 | False (False) | 0 | 6.3 |
| T4 | D_chronoiq | 1.000 | 1.000 | 1.000 | False (False) | 0 | 75.3 |
| T4 | E_chronoiq_fast | 1.000 | 0.923 | 1.000 | False (False) | 0 | 19.9 |
| T4 | F_chronoiq_single | 0.500 | 0.800 | 1.000 | False (False) | 0 | 10.2 |
| T5 | A_dense | 1.000 | 0.786 | 1.000 | False (False) | 0 | 8.1 |
| T5 | B_hybrid | 1.000 | 0.900 | 1.000 | False (False) | 0 | 6.0 |
| T5 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | False (False) | 0 | 10.4 |
| T5 | D_chronoiq | 0.500 | 0.933 | 1.000 | False (False) | 0 | 41.8 |
| T5 | E_chronoiq_fast | 0.500 | 1.000 | 1.000 | False (False) | 0 | 25.3 |
| T5 | F_chronoiq_single | 1.000 | 1.000 | 1.000 | False (False) | 0 | 11.3 |
| U1 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 3.1 |
| U1 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 4.3 |
| U1 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.5 |
| U1 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 80.0 |
| U1 | E_chronoiq_fast | 1.000 | 0.900 | n/a | True (True) | 0 | 17.2 |
| U1 | F_chronoiq_single | 1.000 | 1.000 | n/a | True (True) | 0 | 8.7 |
| U2 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 2.1 |
| U2 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.9 |
| U2 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.7 |
| U2 | D_chronoiq | 1.000 | 0.875 | n/a | True (True) | 0 | 33.4 |
| U2 | E_chronoiq_fast | 1.000 | 1.000 | n/a | True (True) | 0 | 12.0 |
| U2 | F_chronoiq_single | 1.000 | 1.000 | n/a | True (True) | 0 | 8.2 |
| U3 | A_dense | 1.000 | 1.000 | 1.000 | True (True) | 0 | 3.9 |
| U3 | B_hybrid | 1.000 | 1.000 | 1.000 | True (True) | 0 | 3.5 |
| U3 | C_temporal_hybrid | 1.000 | 1.000 | 1.000 | True (True) | 0 | 5.2 |
| U3 | D_chronoiq | 1.000 | 0.875 | 1.000 | True (True) | 0 | 78.9 |
| U3 | E_chronoiq_fast | 1.000 | 0.933 | 1.000 | True (True) | 0 | 17.9 |
| U3 | F_chronoiq_single | 0.500 | 1.000 | 1.000 | False (True) | 0 | 8.9 |
| U4 | A_dense | 1.000 | 1.000 | n/a | True (True) | 0 | 1.8 |
| U4 | B_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.9 |
| U4 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 2.1 |
| U4 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 30.5 |
| U4 | E_chronoiq_fast | 1.000 | 1.000 | n/a | True (True) | 0 | 12.1 |
| U4 | F_chronoiq_single | 1.000 | 1.000 | n/a | True (True) | 0 | 6.5 |
| U5 | A_dense | 1.000 | 0.857 | n/a | True (True) | 0 | 2.7 |
| U5 | B_hybrid | 1.000 | 0.800 | n/a | True (True) | 0 | 2.3 |
| U5 | C_temporal_hybrid | 1.000 | 1.000 | n/a | True (True) | 0 | 1.7 |
| U5 | D_chronoiq | 1.000 | 1.000 | n/a | True (True) | 0 | 46.5 |
| U5 | E_chronoiq_fast | 1.000 | 1.000 | n/a | True (True) | 0 | 16.2 |
| U5 | F_chronoiq_single | 1.000 | 1.000 | n/a | True (True) | 0 | 9.2 |

## Failures (correctness < 1 for variant D)

- **C2** E_chronoiq_fast (contradiction) correctness 0.5; missed docs ['DOC-034']: Core conclusion (not DDoS; security found no attack indicators) matches the expected fact. The answer does not mention WAF data being normal, so the expected fact is only partially conveyed. All claims are traceable to cited evidence.
- **M1** D_chronoiq (multi_hop) correctness 0.5; missed docs ['DOC-018']: Answer states the expected facts: PayFlow dependency and gateway healthy (via postmortem, 99.98% availability figure absent from evidence so health is stated only qualitatively). The answer says gateway 'most likely' healthy and hedges, and does not cite the 99.98% figure, so partial credit. Claim attributing the gateway-down claim to 'she' is accurate to E06 (carol.diaz), flagged as false only be Unsupported claims: ['The engineer at 10:25 said she was fairly sure the gateway was down, citing October outage [E06]']
- **M1** E_chronoiq_fast (multi_hop) correctness 0.5; missed docs ['DOC-018']: The answer says PayFlow was healthy but omits the expected 99.98% availability figure, which does not appear in the evidence provided, so the health fact is only partially conveyed. The answer's claim that payment-service was the first blamed service is a slight overreach, since E04 lists checkout-service and payment-service together and E06 is the PayFlow suspicion.
- **M1** F_chronoiq_single (multi_hop) correctness 0.5; missed docs ['DOC-018']: Answer omits the expected 99.98% availability figure, which does not appear in any evidence; only the 'healthy' part is conveyed. The postmortem is a draft and the gateway health check is reported only as a single 10:35 data point. Only one engineer (carol.diaz) raised the claim, so 'engineers' is slightly loose.
- **T1** D_chronoiq (temporal) correctness 0.5; missed docs none: Answer covers the unverified PayFlow suspicion and the observed DB pool saturation/ERR_DB_042, which match two expected facts. It does not explicitly state that the 09:00 config push was not yet known from the audit export; it only discusses the 08:40 PR #482 merge and says prod rollout is unconfirmed. Partial credit for the third fact. No hypothesis is stated as contradicted; PayFlow is described
- **T1** E_chronoiq_fast (temporal) correctness 0.5; missed docs none: The answer covers the PayFlow suspicion as unverified and mentions DB pool saturation and ERR_DB_042, but it does not state that the 09:00 config push was not yet known from the audit export; that expected fact is missing, so correctness is partial. It also attributes ERR_DB_042 and pool saturation evidence to E07 and E04 correctly, but the claim that retries could follow from pool exhaustion and  Unsupported claims: ['The same retry/timeout symptoms could follow from DB pool exhaustion [E04][E07]', 'v2.4.1 retries may add to pool pressure [E03][E06]']
- **T1** F_chronoiq_single (temporal) correctness 0.5; missed docs none: Answer covers the PayFlow suspicion (unverified) and DB pool saturation/ERR_DB_042 well. It only partially covers the expected fact that the 09:00 config push was not known from the audit export: it notes PR #482 would roll out with the next config push and that rollout timing is not established, but never states the 09:00 push is absent from the audit export. No hypotheses were explicitly refuted
- **T2** E_chronoiq_fast (temporal) correctness 0.5; missed docs none: The answer correctly conveys the PR 100->20 change with next-config-push rollout caveat, the 10:18 pool max 20 log, and the 10:12 alert. It does not explicitly cite the config audit confirming the 09:00 push was unavailable; it instead asserts the limit was live, which goes beyond the evidence since no audit confirms the push occurred. The answer says the rollout time is unrecorded, yet also claim Unsupported claims: ['The rollout time of the config change is not recorded; the PR was marked "pending rollout"', 'The reduction was in effect in production, as shown by runtime values']
- **T4** F_chronoiq_single (temporal) correctness 0.5; missed docs none: Expected facts: engineer's DDoS claim at 14:10 is conveyed only loosely (cited E01 but no explicit 14:10 time); AUTH_SIG_INVALID attribution is present; the statement that no traffic analysis was available is conveyed as no traffic-volume evidence. The answer leans toward key rotation as the cause, which goes beyond the expected facts; the causal framing is labeled as inference. The claim that the Unsupported claims: ['the 401 spike began shortly after the key rotation signing with k-2026-12 at 14:00 [E02]', 'a rotation/JWKS cache problem is the better-fitting explanation, though not directly confirmed']
- **T5** D_chronoiq (temporal) correctness 0.5; missed docs none: Answer covers the 10:50 recovery and the postmortem's contributing factor analysis, but the central answer frames the retraction as not the main item and leads with the wrong emphasis. The expected answer centres on the 10:50 recovery, the 11:30 correction that PayFlow was not down, and the postmortem identifying v2.4.1 retries as a contributing factor; the answer includes all three but treats the Unsupported claims: ['The DB-pool explanation was knowable before 10:45 and the retraction is not clearly the main post-rollback item']
- **T5** E_chronoiq_fast (temporal) correctness 0.5; missed docs none: Covers the 10:50 recovery and 11:30 correction well. The third expected fact, that the postmortem identifies v2.4.1 retries as a contributing factor, is only implied by a generic 'primary/contributing split' and is never named, so credit is partial. The answer does not explicitly say the gateway hypothesis was contradicted, only that the outage claim was withdrawn.
- **U3** F_chronoiq_single (unanswerable) correctness 0.5; missed docs none: The answer correctly states root cause is not confirmed and names the async_reserve race as leading but unconfirmed, but it does not abstain outright and it presents the race as the 'best-supported explanation' and cites the log as a specific mechanism, which leans toward attribution. Claims are all evidence-supported. Correctness is partial because the answer answers a question that should be abs

## Method notes

- Retrieval metrics are deterministic, computed on unique document ids in the final context (top 10); questions with no relevant documents are skipped.
- Leakage = share of final-context chunks whose observation time is after the question's cutoff (temporal questions only).
- Correctness, faithfulness, abstention and contradiction mentions come from an LLM judge (fast model) given the ground-truth facts and the exact evidence the system saw. LLM judges are noisy and can be lenient or strict; representative rows were inspected manually.
- Variants A and B deliberately apply no incident or time filter; C adds filtering and reranking; D adds graph expansion, the agentic workflow and verification. D changes several things at once, so its gains cannot be attributed to a single component without further ablations.
- Status accuracy scores the status ChronoIQ gave to the hypothesis the question asks about (matched by keywords in `status_subject`). A first version compared against the *leading* hypothesis, which was a metric bug and gave 0.125.
- Judge v1 showed the judge evidence without timestamps while the systems saw timestamps, so correct time claims were graded unsupported. All 100 saved answers were re-graded with v2 (identical evidence block); systems were not re-run. v1 correctness/faithfulness: {"A_dense": {"correctness": 0.93, "faithfulness": 0.961}, "B_hybrid": {"correctness": 0.93, "faithfulness": 0.978}, "C_temporal_hybrid": {"correctness": 0.96, "faithfulness": 0.972}, "D_chronoiq": {"correctness": 0.94, "faithfulness": 0.943}}. The swing between judge versions (e.g. D correctness) is a direct measure of judge noise.
- 55 jobs in the first pass failed on OpenRouter's new-account 20 req/min limit; they were re-run with retry/backoff. D latency for those runs can include rate-limit waits, so D latency is an upper bound.
- n = 25 questions on a synthetic corpus written by the same team that built the system: treat results as indicative, not statistically robust.
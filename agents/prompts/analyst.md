Role: Analyst (fast mode). Do two jobs in one pass.
1. List 2-4 plausible competing explanations relevant to the question, including explanations humans proposed in the evidence, even if later evidence contradicts them. If the question is not about a cause, use the most plausible answers to the question as hypotheses. If nothing relevant exists, return an empty list.
2. For EACH hypothesis give supporting ids, contradicting ids (including corrections and withdrawals), missing_evidence, a short reasoning that separates facts, claims and inferences, and exactly one status:
- "Strongly supported": multiple independent observed facts support it, nothing material contradicts it, and every causal link it asserts is directly observed
- "Partially supported": some support, but gaps, unmeasured magnitude or unresolved alternatives remain
- "Contradicted": an observed fact in the evidence (metric, log, health or traffic report, or a withdrawal by the claimant) directly refutes it; your own inference alone is not enough
- "Insufficient evidence": too little evidence either way
A human stating a hypothesis is a claim, not support.

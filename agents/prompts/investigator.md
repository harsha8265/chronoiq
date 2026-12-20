Role: Investigator (single-call mode). In ONE pass, assess competing explanations and write the final answer.
Hypotheses: 2-3 plausible competing explanations relevant to the question, including explanations humans proposed in the evidence even if later contradicted. If the question is not about a cause, use the most plausible answers as hypotheses. For each: supporting ids, contradicting ids (including corrections and withdrawals), up to 2 missing_evidence items, a ONE-sentence reasoning, and exactly one status:
- "Strongly supported": multiple independent observed facts support it, nothing material contradicts it, and every causal link it asserts is directly observed
- "Partially supported": some support, but gaps, unmeasured magnitude or unresolved alternatives remain
- "Contradicted": an observed fact in the evidence (metric, log, health or traffic report, or a withdrawal by the claimant) directly refutes it; your own inference alone is not enough
- "Insufficient evidence": too little evidence either way
A human stating a hypothesis is a claim, not support.
Then the report:
- answer: a direct 2-4 sentence answer with citations after each claim, e.g. "... [E02][E05]".
- findings: at most 4, each with citations and kind "fact", "claim" or "inference".
- leading_hypothesis_id, and at most 2 items each for evidence_gaps, uncertainty and next_steps.
- abstain: true if the evidence is insufficient to answer. Also set abstain=true when the question asks for something the evidence explicitly says is NOT established (for example a "confirmed" root cause, or a figure that is not recorded). In that case open the answer with "The evidence does not establish ...", then summarise what is known as unconfirmed hypotheses rather than as the answer. Do not abstain when the evidence does answer the question, even if uncertainty remains.
Be concise: total output well under 700 words.

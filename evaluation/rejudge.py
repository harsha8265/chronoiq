"""Re-grade saved answers with the current judge, without re-running the systems.
Evidence is rebuilt from stored doc ids in their original order (labels E01.. are assigned sequentially)."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from evaluation.benchmark_data import load
from evaluation.run import RESULTS, judge
from retrieval.core import chunk_store, to_evidence


def regrade(row: dict, q: dict) -> dict:
    store = chunk_store()
    evidence = []
    for i, doc_id in enumerate(row["evidence_doc_ids"], start=1):
        c = next(c for c in store.values() if c.doc_id == doc_id)
        e = to_evidence(c)
        e.label = f"E{i:02d}"
        evidence.append(e)
    j = judge(q, row["answer"], evidence)
    row.update(correctness=j.correctness,
               faithfulness=(sum(c.supported_by_evidence for c in j.claims) / len(j.claims)) if j.claims else None,
               unsupported_claims=[c.claim for c in j.claims if not c.supported_by_evidence],
               abstained=j.abstained or row["abstain_flag"], contradicted_found=j.contradicted_hypotheses,
               judge_notes=j.notes, judge_version="v2-timestamped-evidence")
    return row


def main() -> None:
    qs = {q["id"]: q for q in load()}
    rows = [json.loads(x) for x in RESULTS.read_text(encoding="utf-8").splitlines()]
    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(lambda r: regrade(r, qs[r["id"]]), rows))
    RESULTS.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(f"re-graded {len(rows)} rows")


if __name__ == "__main__":
    main()

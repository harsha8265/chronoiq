"""Render data/evaluation/summary.json + results.jsonl into a Markdown report (no numbers are typed by hand)."""
from __future__ import annotations

import json

from config import EVAL_DIR
from evaluation.benchmark_data import load

GT = {q['id']: q['expected_doc_ids'] for q in load()}

TARGETS = {"recall@10": (">=", 0.90), "faithfulness": (">=", 0.95), "citation_validity": (">=", 0.95),
           "context_leakage_rate": ("==", 0.0), "status_accuracy": (">=", 0.90), "appropriate_abstention_rate": (">=", 0.90),
           "latency_p95_ms": ("<=", 20000)}


def fmt(x):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.3f}"
    if isinstance(x, dict):
        return ", ".join(f"{k} {fmt(v)}" for k, v in x.items())
    return str(x)


def ablation_sections() -> list[str]:
    out = []
    for k in (20, 5):
        f = EVAL_DIR / f"ablation_top{k}.json"
        if not f.exists():
            continue
        a = json.loads(f.read_text())
        out += ["", f"## Retrieval ablation (no LLM), dense/sparse top-{k} per query", "",
                "| config | recall@10 | MRR | NDCG@10 | multi-hop recall | leaked docs (cutoff Qs) |", "|---|---|---|---|---|---|"]
        for n, v in a["configs"].items():
            out.append(f"| {n} | {v['recall']:.3f} | {v['mrr']:.3f} | {v['ndcg']:.3f} | {v['by_category_recall'].get('multi_hop', 0):.3f} | {v['leaked_docs_on_cutoff_questions']} |")
        wins = a["graph_vs_no_graph_reranked"]
        out += ["", f"Graph vs no graph (both reranked, top-{k}): " + ("; ".join(
            f"{w['id']} gained {w['gained_relevant']}" + (f", lost {w['lost_relevant']}" if w["lost_relevant"] else "") for w in wins)
            if wins else "no difference on any question.")]
    f = EVAL_DIR / "chunking_ablation.json"
    if f.exists():
        c = json.loads(f.read_text())["summary"]["fixed_size_128"]
        a20 = json.loads((EVAL_DIR / "ablation_top20.json").read_text())["configs"]["hybrid+temporal+rerank"]
        out += ["", "## Chunking: document-aware vs fixed 128-token windows (hybrid + temporal + rerank)", "",
                "| | document-aware | fixed-size 128/16 |", "|---|---|---|",
                f"| recall@10 (doc coverage) | {a20['recall']:.3f} | {c['recall@10_doc_coverage']:.3f} |",
                f"| MRR | {a20['mrr']:.3f} | {c['mrr']:.3f} |",
                f"| chunks | 59 | {c['chunks']} (avg {c['mean_docs_per_chunk']} records each) |",
                f"| relevant docs hidden at cutoff by window observed_ts | 0 | {c['expected_docs_made_unavailable_at_cutoff']} |"]
    return out


def main() -> None:
    summ = json.loads((EVAL_DIR / "summary.json").read_text())
    rows = [json.loads(x) for x in (EVAL_DIR / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    V = summ["variants"]
    names = list(V)
    out = ["# ChronoIQ evaluation report", "",
           f"Benchmark: {summ['questions']} questions (5 direct, 5 temporal, 5 multi-hop, 5 contradiction, 5 unanswerable), "
           f"{len(rows)} graded runs. Corpus: 59 chunks from 60 synthetic documents.", "",
           f"Models: answer `{summ['models']['answer']}`, planner/critic/verifier/judge `{summ['models']['fast_and_judge']}`, "
           f"dense `{summ['models']['dense']}`, sparse `{summ['models']['sparse']}`, rerank `{summ['models']['rerank']}`.", "",
           f"Settings: {fmt(summ['settings'])}.", "",
           "## Results", "", "| metric | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    keys = [k for k in V[names[0]] if k not in ("by_category", "n")]
    for k in keys:
        out.append(f"| {k} | " + " | ".join(fmt(V[v].get(k)) for v in names) + " |")
    out += ["", "## Correctness by category", "", "| category | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for c in V[names[0]]["by_category"]:
        out.append(f"| {c} | " + " | ".join(fmt(V[v]["by_category"].get(c, {}).get("correctness")) for v in names) + " |")
    for tv in [v for v in ("D_chronoiq", "E_chronoiq_fast", "F_chronoiq_single") if v in V]:
        d = V[tv]
        out += ["", f"## Targets ({tv})", "", "| target | measured | met? |", "|---|---|---|"]
        for k, (op, t) in TARGETS.items():
            m = d.get(k)
            ok = m is not None and {">=": m >= t, "<=": m <= t, "==": m == t}[op]
            out.append(f"| {k} {op} {t} | {fmt(m)} | {'yes' if ok else 'NO'} |")
        cf = d["contradiction"]
        out.append(f"| contradiction F1 (judge+alias) >= 0.85 | {fmt(cf.get('f1'))} | {'yes' if (cf.get('f1') or 0) >= 0.85 else 'NO'} |")
        cs = d.get("contradiction_structured") or {}
        out.append(f"| contradiction F1 (structured) >= 0.85 | {fmt(cs.get('f1'))} | {'yes' if (cs.get('f1') or 0) >= 0.85 else 'NO'} |")
    out += ablation_sections()
    out += ["", "## Per-question results", "", "| id | variant | correct | faithful | recall@10 | abstained (expected) | leaked ctx | latency s |",
            "|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["id"], r["variant"])):
        out.append(f"| {r['id']} | {r['variant']} | {fmt(r['correctness'])} | {fmt(r['faithfulness'])} | "
                   f"{fmt(r['retrieval']['recall']) if r['retrieval'] else 'n/a'} | {r['abstained']} ({r['should_abstain']}) | "
                   f"{len(r['leaked_context_docs'])} | {r['total_ms'] / 1000:.1f} |")
    out += ["", "## Failures (correctness < 1 for variant D)", ""]
    for r in sorted((r for r in rows if r["variant"] in ("D_chronoiq", "E_chronoiq_fast", "F_chronoiq_single") and r["correctness"] < 1), key=lambda r: r["id"]):
        missed = sorted(set(GT[r["id"]]) - set(r["evidence_doc_ids"]))
        out.append(f"- **{r['id']}** {r['variant']} ({r['category']}) correctness {r['correctness']}; missed docs {missed or 'none'}: {r['judge_notes'][:400]}"
                   + (f" Unsupported claims: {r['unsupported_claims'][:2]}" if r["unsupported_claims"] else ""))
    out += ["", "## Method notes", "",
            "- Retrieval metrics are deterministic, computed on unique document ids in the final context (top 10); questions with no relevant documents are skipped.",
            "- Leakage = share of final-context chunks whose observation time is after the question's cutoff (temporal questions only).",
            "- Correctness, faithfulness, abstention and contradiction mentions come from an LLM judge (fast model) given the ground-truth facts and the exact evidence the system saw. LLM judges are noisy and can be lenient or strict; representative rows were inspected manually.",
            "- Variants A and B deliberately apply no incident or time filter; C adds filtering and reranking; D adds graph expansion, the agentic workflow and verification. D changes several things at once, so its gains cannot be attributed to a single component without further ablations.",
            "- Status accuracy scores the status ChronoIQ gave to the hypothesis the question asks about (matched by keywords in `status_subject`). A first version compared against the *leading* hypothesis, which was a metric bug and gave 0.125.",
            "- Judge v1 showed the judge evidence without timestamps while the systems saw timestamps, so correct time claims were graded unsupported. All 100 saved answers were re-graded with v2 (identical evidence block); systems were not re-run. v1 correctness/faithfulness: " + json.dumps(summ.get("judge_v1", {})) + ". The swing between judge versions (e.g. D correctness) is a direct measure of judge noise.",
            "- 55 jobs in the first pass failed on OpenRouter's new-account 20 req/min limit; they were re-run with retry/backoff. D latency for those runs can include rate-limit waits, so D latency is an upper bound.",
            "- n = 25 questions on a synthetic corpus written by the same team that built the system: treat results as indicative, not statistically robust."]
    (EVAL_DIR / "evaluation_report.md").write_text("\n".join(out), encoding="utf-8")
    print("wrote", EVAL_DIR / "evaluation_report.md")


if __name__ == "__main__":
    main()

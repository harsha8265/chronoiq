"""Build ONE self-contained Markdown file for pasting into Google Docs: docs/ChronoIQ_submission.md.

Sources: project_report_body.md, rag_framework.md, architecture.md, evaluation_validity.md, demo_script.md, the agent
prompts and the generated evaluation report. Mermaid diagrams become plain-text flowcharts (Google Docs cannot render
Mermaid), the full RAG framework is inlined, and architecture details are included as an appendix.
"""
import re

from config import EVAL_DIR, PROMPTS_DIR, ROOT

DOCS = ROOT / "docs"
PIPELINE = """```text
Question + incident + observation cutoff
  -> Query plan (planner model, or rule-based: question + exact identifiers)
  -> Pinecone dense search + sparse search      [filter: incident scope AND observed_ts <= cutoff]
  -> 2-hop graph proximity ranking              [only nodes/edges observable at the cutoff]
  -> Reciprocal Rank Fusion (dense, sparse, graph) -> rerank (bge-reranker-v2-m3)
  -> Deterministic temporal validation          [rejects any chunk observed after the cutoff]
  -> Evidence E01..E10 -> timeline -> hypotheses + evidence assessment
  -> (full mode only: critic, up to 2 extra retrieval rounds)
  -> Report -> citation verification (+ LLM grounding in full mode) -> Streamlit dashboard
```"""
MODES = """```text
Full mode (~8 calls):   plan -> retrieve -> timeline -> hypotheses -> assessment -> critic -(more evidence?)-> retrieve
                                                                                        \\-> report -> grounding check
Fast mode (3 calls):    plan -> retrieve -> timeline -> analyst (hypotheses + assessment) -> report -> citation checks
Single-call (1 call):   rule-based plan -> retrieve -> timeline -> investigator (assessment + report) -> citation checks
```"""


def section(text: str, title: str) -> str:
    """Return the body of a '## title' section (without its heading), up to the next '## '."""
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1).strip() if m else ""


def demote(text: str) -> str:
    return re.sub(r"^(#{2,5}) ", lambda m: "#" + m.group(1) + " ", text, flags=re.M)


def main() -> None:
    body = (DOCS / "project_report_body.md").read_text(encoding="utf-8")
    body = re.sub(r"```mermaid.*?```", PIPELINE, body, count=1, flags=re.S)
    fw = (DOCS / "rag_framework.md").read_text(encoding="utf-8")
    framework = (section(body, "4. RAG framework (completed)") + "\n\n### Detailed decisions\n\n" + section(fw, "Detailed decisions")
                 + "\n\n### Why these choices\n\n" + section(fw, "Why these choices"))
    body = re.sub(r"(## 4\. RAG framework \(completed\)\n).*?(?=^## 5\.)", lambda m: m.group(1) + "\n" + framework + "\n\n",
                  body, flags=re.S | re.M)
    body = body.replace("See `docs/architecture.md`.", "See Appendix A.")

    arch = (DOCS / "architecture.md").read_text(encoding="utf-8")
    parts = [body.rstrip(), "\n\n## Appendix A: Architecture details\n\n### Investigation modes\n\n" + MODES]
    for t in ("Hindsight-free guarantees", "Knowledge graph schema", "Prompt-injection defence"):
        parts.append(f"\n\n### {t}\n\n" + section(arch, t))
    parts.append("\n\n## Appendix B: Agent prompts (verbatim)\n\nEvery agent's system prompt is `shared_rules` followed by its role prompt.\n")
    for name in ["shared_rules", "planner", "hypothesis", "evidence", "critic", "report", "grounding",
                 "analyst", "investigator", "baseline_answer", "judge"]:
        parts.append(f"\n### {name}\n\n```text\n{(PROMPTS_DIR / f'{name}.md').read_text(encoding='utf-8').strip()}\n```\n")
    val = (DOCS / "evaluation_validity.md").read_text(encoding="utf-8").split("\n", 1)[1]
    parts.append("\n\n## Appendix C: Evaluation validity\n" + demote(val))
    rep = (EVAL_DIR / "evaluation_report.md").read_text(encoding="utf-8").split("\n", 1)[1]
    parts.append("\n\n## Appendix D: Full evaluation results (generated)\n" + demote(rep))
    demo = (DOCS / "demo_script.md").read_text(encoding="utf-8").split("\n", 1)[1]
    parts.append("\n\n## Appendix E: Demo video outline (5 minutes)\n" + demote(demo))
    out = "".join(parts)
    assert "```mermaid" not in out
    (DOCS / "ChronoIQ_submission.md").write_text(out, encoding="utf-8")
    print(f"wrote docs/ChronoIQ_submission.md ({len(out.split())} words)")


if __name__ == "__main__":
    main()

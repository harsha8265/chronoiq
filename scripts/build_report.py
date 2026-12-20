"""Assemble docs/project_report.md = report body + verbatim agent prompts + evaluation report."""
from config import EVAL_DIR, PROMPTS_DIR, ROOT

ORDER = ["shared_rules", "planner", "hypothesis", "evidence", "critic", "report", "grounding", "baseline_answer", "judge"]


def main() -> None:
    parts = [(ROOT / "docs" / "project_report_body.md").read_text(encoding="utf-8"),
             "\n## Appendix A: Agent prompts (verbatim from agents/prompts/)\n",
             "Every agent's system prompt is `shared_rules` followed by its role prompt.\n"]
    for name in ORDER:
        parts.append(f"\n### {name}\n\n```text\n{(PROMPTS_DIR / f'{name}.md').read_text(encoding='utf-8').strip()}\n```\n")
    val = ROOT / "docs" / "evaluation_validity.md"
    if val.exists():
        parts.append("\n## Appendix B: Evaluation validity\n\n" + val.read_text(encoding="utf-8").split("\n", 1)[1])
    rep = EVAL_DIR / "evaluation_report.md"
    if rep.exists():
        parts.append("\n## Appendix C: Evaluation report (generated)\n\n" + rep.read_text(encoding="utf-8").replace("# ChronoIQ evaluation report", "", 1))
    (ROOT / "docs" / "project_report.md").write_text("\n".join(parts), encoding="utf-8")
    print("wrote docs/project_report.md")


if __name__ == "__main__":
    main()

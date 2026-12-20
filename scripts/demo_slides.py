"""Explainer slides for the demo video (HTML, 1600x900): the problem, the fix, and the investigation modes."""
from __future__ import annotations

from pathlib import Path

BLUE, ORANGE, GREEN, RED, GREY, INK = "#257de0", "#f47230", "#00a888", "#d6336c", "#9aa0a6", "#191919"

BASE = """<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box} body{margin:0;width:1600px;height:900px;font-family:'Segoe UI',Arial,sans-serif;color:#191919;background:#fff;position:relative;overflow:hidden}
h1{position:absolute;left:70px;top:40px;margin:0;font-size:40px} .sub{position:absolute;left:72px;top:100px;font-size:21px;color:#555}
.axis{position:absolute;left:90px;right:90px;top:452px;height:4px;background:#c9cdd2;border-radius:2px}
.dot{position:absolute;width:20px;height:20px;border-radius:50%;top:444px;margin-left:-10px;border:3px solid #fff;box-shadow:0 0 0 2px #c9cdd2}
.card{position:absolute;width:176px;margin-left:-88px;padding:10px 12px;border-radius:10px;font-size:15px;line-height:1.3;background:#f6f8fa;border:2px solid #dfe3e8}
.card b{display:block;font-size:17px;margin-bottom:3px} .up{top:250px} .down{top:500px}
.stem{position:absolute;width:2px;background:#c9cdd2;margin-left:-1px}
.tag{display:inline-block;margin-top:6px;padding:2px 8px;border-radius:9px;font-size:12.5px;font-weight:600;color:#fff}
.box{position:absolute;border-radius:14px;padding:18px 22px;font-size:20px;line-height:1.4}
.muted{opacity:.28} .cut{position:absolute;top:175px;height:560px;width:4px;background:@@BLUE@@;margin-left:-2px}
.cutlbl{position:absolute;top:150px;margin-left:-70px;width:140px;text-align:center;font-weight:700;color:@@BLUE@@;font-size:18px}
.shade{position:absolute;top:175px;height:560px;right:40px;background:repeating-linear-gradient(135deg,#f1f3f5 0 14px,#fff 14px 28px);border-left:2px dashed @@BLUE@@}
.shadelbl{position:absolute;top:190px;font-size:18px;font-weight:600;color:#666}
/* keeps the screen recorder capturing fresh frames on an otherwise static slide */
@keyframes tick{from{opacity:.98}to{opacity:1}} body::after{content:"";position:absolute;right:0;bottom:0;width:2px;height:2px;background:#fff;animation:tick .5s infinite alternate}
</style></head><body>@@BODY@@</body></html>"""

def render(body: str) -> str:
    return BASE.replace("@@BLUE@@", BLUE).replace("@@BODY@@", body)


# x positions (px) of incident events, left to right
EVENTS = [
    (150, "09:00", "Config change", "pool size 100 → 20", "up", RED),
    (340, "10:00", "Deploy v2.4.1", "adds payment retries", "down", GREY),
    (530, "10:12", "Pool alert", "DB connections 20/20", "up", ORANGE),
    (720, "10:25", "Engineer: “gateway is down”", "a guess (claim)", "down", ORANGE),
    (910, "10:35", "Gateway health", "normal, 99.98% up", "up", GREEN),
    (1100, "10:38", "Audit export arrives", "reveals the 09:00 change", "down", GREEN),
    (1290, "10:45", "Rollback", "checkout recovers 10:50", "up", GREEN),
    (1450, "next day", "Postmortem", "full explanation", "down", GREEN),
]


def timeline(muted_after: int | None = None, show_known: bool = False, leak: tuple[str, ...] = ()) -> str:
    out = ['<div class="axis"></div>']
    for x, t, title, sub, pos, color in EVENTS:
        cls = "muted" if muted_after is not None and x > muted_after else ""
        style = ""
        if show_known and t == "09:00":
            style = f";border:2px dashed {RED};background:#fff"
        if t in leak:
            style = f";border:3px solid {RED};background:#fff4f6"
        stem_top, stem_h = (382, 62) if pos == "up" else (466, 34)
        out.append(f'<div class="stem {cls}" style="left:{x}px;top:{stem_top}px;height:{stem_h}px"></div>')
        out.append(f'<div class="dot {cls}" style="left:{x}px;background:{color}"></div>')
        extra = ""
        if show_known and t == "09:00":
            extra = f'<span class="tag" style="background:{RED}">happened, but unknown until 10:38</span>'
        if t in leak:
            extra = f'<span class="tag" style="background:{RED}">read by normal RAG at 10:25 ✗</span>'
        out.append(f'<div class="card {pos} {cls}" style="left:{x}px{style}"><b>{t} · {title}</b>{sub}<br>{extra}</div>')
    return "".join(out)


def problem() -> str:
    body = f"""<h1>The problem: RAG answers with hindsight</h1>
<div class="sub">Checkout outage · what did the team actually know at 10:25?</div>
{timeline(leak=("10:38", "next day"))}
<div class="box" style="left:70px;top:672px;width:560px;background:#fff4f6;border:2px solid {RED}">
<b>Question at 10:25:</b> “Why is checkout failing?”<br>
Normal RAG searches <u>everything</u>, including the 10:38 audit and the next-day postmortem.</div>
<div class="box" style="left:660px;top:672px;width:560px;background:#fff4f6;border:2px solid {RED}">
<b>Answer:</b> “The 09:00 config change caused it.”<br>
Correct today, but <b>nobody could know that at 10:25</b>. It rewrites history.</div>
<div class="box" style="left:1250px;top:672px;width:280px;background:{RED};color:#fff;text-align:center">
<span style="font-size:44px;font-weight:700">~60%</span><br>of plain RAG's context was future evidence</div>"""
    return render(body)


def fix() -> str:
    body = f"""<h1>The fix: answer only from what was known at the time</h1>
<div class="sub">Every record has two timestamps: <b>when it happened</b> and <b>when it became known</b>. Pick a cutoff; later records are filtered out.</div>
<div class="shade" style="left:815px"></div><div class="shadelbl" style="left:840px">not yet known at 10:25 → filtered out of search, graph, timeline and citations</div>
{timeline(muted_after=815, show_known=True)}
<div class="cut" style="left:815px"></div><div class="cutlbl" style="left:815px">cutoff 10:25</div>
<div class="box" style="left:70px;top:640px;width:1460px;background:#ecf8f4;border:2px solid {GREEN}">
<b>ChronoIQ at 10:25:</b> “The gateway outage is only an engineer's unverified claim. The evidence available now points to the
database connection pool hitting its limit of 20. When that limit was changed isn't confirmed yet.” &nbsp;·&nbsp; every claim cited, nothing from the future</div>"""
    return render(body)


def modes() -> str:
    def col(x, title, color, calls, secs, what, when, steps):
        chips = "".join(f'<span style="display:inline-block;margin:4px 6px 0 0;padding:6px 10px;border-radius:8px;'
                        f'background:#fff;border:1.5px solid {color};font-size:15px">{s}</span>' for s in steps)
        return (f'<div class="box" style="left:{x}px;top:160px;width:470px;height:440px;background:#f8f9fb;border:3px solid {color}">'
                f'<div style="font-size:30px;font-weight:700;color:{color}">{title}</div>'
                f'<div style="font-size:22px;margin:10px 0 14px"><b>{calls}</b> · about <b>{secs}</b></div>'
                f'<div style="margin-bottom:14px">{what}</div><div style="margin-bottom:16px">{chips}</div>'
                f'<div style="font-size:18px;color:#444"><b>Use it when:</b> {when}</div></div>')
    body = f"""<h1>Three ways to run an investigation</h1>
<div class="sub">Same retrieval and the same time cutoff in every mode. They differ in how many AI steps analyse the evidence.</div>
{col(70, "Single-call (default)", GREEN, "1 model call", "10 seconds",
     "One AI step reads the evidence, weighs each explanation and writes the cited report.",
     "you want a fast, cited answer. In tests it was as accurate as full mode.",
     ["Search", "Timeline", "Analyse + report", "Check citations"])}
{col(565, "Fast", ORANGE, "3 model calls", "20 seconds",
     "A planner writes better searches, one AI step analyses, another writes the report.",
     "questions are vague and benefit from planned searches.",
     ["Plan", "Search", "Timeline", "Analyse", "Report", "Check citations"])}
{col(1060, "Full", BLUE, "~8 model calls", "40–90 seconds",
     "Works like a team of specialists. A critic can send it back for more evidence, and a final fact-check verifies every claim.",
     "you need the most thorough, audited investigation.",
     ["Plan", "Search", "Timeline", "Hypotheses", "Evidence review", "Critic ↺ more search", "Report", "Fact-check"])}
<div class="box" style="left:70px;top:640px;width:1460px;background:#f2f4f7;border:2px solid #dfe3e8;font-size:19px">
<b>Measured on the 25-question benchmark:</b> single-call 0.94 correctness, P95 11s &nbsp;·&nbsp; fast 0.90, P95 24s
&nbsp;·&nbsp; full 0.94, P95 90s. All three: zero future evidence and 100% valid citations.</div>"""
    return render(body)


def write_all(folder: Path) -> dict[str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in (("problem", problem), ("fix", fix), ("modes", modes)):
        p = folder / f"{name}.html"
        p.write_text(fn(), encoding="utf-8")
        out[name] = p.resolve().as_uri()
    return out


if __name__ == "__main__":
    print(write_all(Path(__file__).resolve().parents[1] / "demo" / "slides"))

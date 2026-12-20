"""Record a narrated demo video of the live ChronoIQ app.

Playwright drives Chrome (headless) through the real dashboard and GitHub, recording the screen.
Windows text-to-speech narrates each segment. Audio clips are placed at each segment's recorded
start time and merged with the video into demo/chronoiq_demo.mp4.

Usage (the app must be running):  python -m scripts.record_demo --url http://localhost:8503
Note: the narration voice is synthetic (Windows SAPI or Microsoft neural via edge-tts), not the project owner's voice.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

from config import ROOT
from scripts.demo_slides import write_all

OUT = ROOT / "demo"
REPO = "https://github.com/harsha8265/chronoiq"
VOICE, RATE, SR = "Microsoft David Desktop", 1, 22050
EDGE_RATE = "+22%"  # neural voices speak more slowly; keeps the video under 5 minutes

NARRATION = [
    ("problem", "Hi, this is ChronoIQ, my Week 2 RAG project. Here is the problem. In this checkout outage, a "
                "configuration change at 9 AM caused the failure, but nobody could see it until an audit export arrived "
                "at 10:38. At 10:25, the on call engineer guessed that the payment gateway was down. If you ask normal "
                "RAG what was known at 10:25, it also reads the audit export and the next day's postmortem, and answers "
                "with hindsight. In my benchmark, about 60 percent of plain RAG's context was future evidence."),
    ("fix", "ChronoIQ fixes this by giving every record two timestamps: when it happened, and when it became known. "
            "You pick a cutoff, and anything that became known later is filtered out of search, the knowledge graph, "
            "the timeline, and the citations. So at 10:25, ChronoIQ only sees what the team saw. It treats the gateway "
            "theory as an unverified claim, and points to evidence that was already there: the database connection "
            "pool hitting its limit."),
    ("architecture", "Under the hood, Pinecone dense and sparse search and a temporal knowledge graph are fused and "
                     "reranked, behind a LangChain retriever that enforces the cutoff. A LangGraph workflow then "
                     "analyses the evidence and writes a cited report."),
    ("modes", "That analysis can run in three modes. Single call, the default, does the whole analysis and report in "
              "one model call, in about ten seconds. Full mode works like a team of specialists: a planner, separate "
              "steps for hypotheses and evidence, a critic that can send it back for more evidence, and a final fact "
              "check. It takes up to a minute and a half. Fast mode sits in between. In my tests, single call was as "
              "accurate as full mode, and much faster, so it's the default."),
    ("time_machine", "This is the dashboard. The Knowledge Time Machine sets the cutoff. At 10:25, only 13 of the 26 "
                     "records for this incident exist. The mode selector is set to single call. Let's investigate."),
    ("investigate", "This retrieves live from Pinecone and makes one model call. At 10:25, connection pool exhaustion "
                    "is the best supported explanation, and the payment gateway outage is treated only as an "
                    "engineer's unverified claim. Every finding is labelled as a fact, a claim, or an inference, "
                    "and carries citations."),
    ("hypotheses_timeline", "Here are the competing hypotheses, with supporting and contradicting evidence. On the "
                            "timeline, events that were not yet known are hidden. The metrics backfill describing "
                            "10 AM only arrived at 10:35, so it is not shown."),
    ("evidence", "In the evidence explorer, every source shows how it was retrieved, and when it became known. All "
                 "of them are before the cutoff."),
    ("cutoff_forward", "Now I move the cutoff to 10:40 and run it again. The gateway health check and the config "
                       "audit are now known, and the conclusion updates. The knowledge graph shows the inferred link "
                       "from the configuration change to the pool alert, dashed, because it is an inference, not proof."),
    ("chat", "The same system also works as a chat. Back at 10:25, I ask whether the payment gateway was responsible. "
             "It answers only from evidence known at that moment, and lists its sources."),
    ("tracing", "Every investigation is traced in LangSmith. This view is built from the LangSmith trace of that chat "
                "question, pulled through the LangSmith API. It shows each LangGraph step, the Pinecone searches, "
                "graph ranking, reranking, and the single model call, which took most of the time. That is exactly "
                "what tracing told me, and why I built the single call mode."),
    ("evaluation", "For evaluation, I built a 25 question benchmark and compared six variants. The temporal variants "
                   "had zero future evidence. Reranking was the largest retrieval gain, the graph adds 10 points of "
                   "recall when candidates are scarce, and fixed size chunking hid valid evidence. Single call mode "
                   "meets every target I set. The honest caveat: some fixes were tuned on this same benchmark."),
    ("ai_tools", "I built this with Claude Code in VS Code. It scaffolded the repository, wrote the pipeline and 29 "
                 "tests, and debugged a model tool choice error, rate limits, and a LangSmith endpoint issue. It also "
                 "caught a graph bug, and bugs in my own evaluation harness, and I reviewed and committed every change myself."),
    ("close", "That's ChronoIQ: answers that only use what was known at the time. Thanks for watching."),
]


def synthesize_edge(clips: Path, voice: str) -> None:
    """Microsoft online neural voice via edge-tts (sends the narration text to Microsoft's service)."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    exe = Path(sys.executable).with_name("edge-tts.exe")
    for name, text in NARRATION:
        mp3 = clips / f"{name}.mp3"
        subprocess.run([str(exe), "--voice", voice, f"--rate={EDGE_RATE}", "--text", text, "--write-media", str(mp3)], check=True)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR),
                        "-sample_fmt", "s16", str(clips / f"{name}.wav")], check=True)


def synthesize(clips: Path, voice: str = VOICE) -> dict[str, float]:
    """Render each narration segment to a WAV; return durations in seconds.
    Voices like 'en-IN-PrabhatNeural' use edge-tts (online); others use local Windows SAPI."""
    clips.mkdir(parents=True, exist_ok=True)
    for f in clips.glob("*.*"):
        f.unlink()
    for name, text in NARRATION:
        (clips / f"{name}.txt").write_text(text, encoding="utf-8")
    if voice.endswith("Neural"):
        synthesize_edge(clips, voice)
        return _durations(clips)
    ps = f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice('{voice}'); $s.Rate = {RATE}
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo({SR}, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
Get-ChildItem '{clips}' -Filter *.txt | ForEach-Object {{
  $s.SetOutputToWaveFile(($_.FullName -replace '\\.txt$', '.wav'), $fmt)
  $s.Speak([IO.File]::ReadAllText($_.FullName))
}}
$s.SetOutputToNull()
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    return _durations(clips)


def _durations(clips: Path) -> dict[str, float]:
    out = {}
    for name, _ in NARRATION:
        with wave.open(str(clips / f"{name}.wav")) as w:
            out[name] = w.getnframes() / w.getframerate()
    return out


HIDE = ("Runnable", "ChatPromptTemplate", "PydanticOutputParser", "JsonOutputParser", "RunnableLambda")
COLORS = {"chain": "#257de0", "retriever": "#f47230", "llm": "#00a888", "tool": "#6a4ce2", "parser": "#999999"}


def build_trace_view(path: Path) -> str:
    """Render the latest single-call investigation trace (fetched from the LangSmith API) as a waterfall page."""
    import html
    import warnings
    warnings.filterwarnings("ignore")
    from langsmith import Client
    client = Client()
    root = None
    for _ in range(20):  # wait for the trace to finish ingesting
        roots = [r for r in client.list_runs(project_name="chronoiq-local", is_root=True, limit=10)
                 if r.name.startswith("chronoiq_investigation") and r.end_time]
        if roots:
            root = roots[0]
            runs = list(client.list_runs(trace_id=root.trace_id))
            if len(runs) > 5 and all(r.end_time for r in runs):
                break
        time.sleep(1.5)
    byid = {r.id: r for r in runs}

    def depth(r):
        d = 0
        while r.parent_run_id in byid:
            r, d = byid[r.parent_run_id], d + 1
        return d

    t0, t1 = root.start_time, root.end_time
    total = (t1 - t0).total_seconds()
    shown = sorted((r for r in runs if not r.name.startswith(HIDE)), key=lambda r: (r.start_time, depth(r)))
    rows = []
    for r in shown:
        st, du = (r.start_time - t0).total_seconds(), ((r.end_time or t1) - r.start_time).total_seconds()
        tok = getattr(r, "total_tokens", None)
        extra = f" · {tok:,} tokens" if tok else ""
        rows.append(f'<tr><td style="padding-left:{depth(r) * 18 + 8}px">{html.escape(r.name)}</td>'
                    f'<td class="t">{r.run_type}</td><td class="bar"><div style="margin-left:{st / total * 100:.2f}%;'
                    f'width:{max(du / total * 100, 0.4):.2f}%;background:{COLORS.get(r.run_type, "#999")}"></div></td>'
                    f'<td class="d">{du:.2f}s{extra}</td></tr>')
    meta = root.extra.get("metadata", {}) if root.extra else {}
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:28px 40px;color:#191919}} h1{{font-size:22px;margin:0}}
.sub{{color:#555;margin:6px 0 18px}} table{{border-collapse:collapse;width:100%;font-size:13.5px}}
td{{padding:4px 8px;border-bottom:1px solid #eee;white-space:nowrap}} td.t{{color:#666;width:70px}}
td.d{{width:190px;text-align:right;color:#333}} td.bar{{width:52%}} td.bar div{{height:12px;border-radius:3px}}
.legend span{{display:inline-block;margin-right:16px}} .legend i{{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:5px;vertical-align:-1px}}
</style></head><body>
<h1>LangSmith trace · {html.escape(root.name)}</h1>
<div class="sub">Data fetched from the LangSmith API (project chronoiq-local) · {len(runs)} spans ({len(shown)} shown, generic runnables hidden)
 · total {total:.1f}s · incident {html.escape(str(meta.get('incident_id')))} · cutoff {html.escape(str(meta.get('cutoff')))} · tags {html.escape(', '.join(root.tags or []))}</div>
<div class="sub legend">{''.join(f'<span><i style="background:{c}"></i>{k}</span>' for k, c in COLORS.items())}</div>
<table>{''.join(rows)}</table></body></html>"""
    path.write_text(page, encoding="utf-8")
    return path.resolve().as_uri()


class Director:
    """Runs each segment for at least as long as its narration and records its start time."""

    def __init__(self, page: Page, durations: dict[str, float], t0: float):
        self.page, self.durations, self.t0, self.starts = page, durations, t0, {}

    def segment(self, name: str, actions) -> None:
        start = time.perf_counter()
        self.starts[name] = start - self.t0
        actions(self.page)
        remaining = self.durations[name] + 0.8 - (time.perf_counter() - start)
        if remaining > 0:
            self.page.wait_for_timeout(int(remaining * 1000))
        print(f"{name:20} start {self.starts[name]:6.1f}s  narration {self.durations[name]:5.1f}s")


def smooth_scroll(page: Page, total: int, steps: int = 12, pause: int = 120) -> None:
    for _ in range(steps):
        page.mouse.wheel(0, total / steps)
        page.wait_for_timeout(pause)


def run(url: str, shots: Path, voice: str = VOICE) -> tuple[Path, dict[str, float]]:
    clips = OUT / "clips"
    durations = synthesize(clips, voice)
    vid_dir = OUT / "raw"
    shutil.rmtree(vid_dir, ignore_errors=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=str(vid_dir),
                                  record_video_size={"width": 1600, "height": 900})
        page = ctx.new_page()
        t0 = time.perf_counter()
        d = Director(page, durations, t0)
        page.mouse.move(800, 450)

        slides = write_all(OUT / "slides")

        def problem(pg):
            pg.goto(slides["problem"], wait_until="load")
            pg.wait_for_timeout(400)
            pg.mouse.move(820, 460)
            pg.mouse.move(800, 450)

        def fix(pg):
            pg.goto(slides["fix"], wait_until="load")
            pg.wait_for_timeout(400)
            pg.mouse.move(820, 460)
            pg.mouse.move(800, 450)

        def modes(pg):
            pg.goto(slides["modes"], wait_until="load")
            pg.wait_for_timeout(400)
            pg.mouse.move(820, 460)
            pg.mouse.move(800, 450)

        def architecture(pg):
            pg.goto(REPO, wait_until="domcontentloaded")
            pg.wait_for_timeout(1200)
            pg.locator("article img[alt='ChronoIQ architecture']").first.scroll_into_view_if_needed()
            pg.wait_for_timeout(int(durations["architecture"] * 450))
            pg.locator("article img[alt='Investigation modes']").first.scroll_into_view_if_needed()

        def time_machine(pg):
            pg.goto(url, wait_until="domcontentloaded")
            pg.get_by_role("button", name="Investigate / re-run").wait_for(timeout=60000)
            pg.wait_for_timeout(1500)
            dismiss = pg.get_by_role("button", name="Don't show again")
            if dismiss.count():
                dismiss.first.click()
            pg.get_by_text("Knowledge Time Machine").first.hover()
            pg.wait_for_timeout(int(durations["time_machine"] * 550))
            pg.get_by_text("Single-call (1 model call)").first.hover()

        def investigate(pg):
            pg.get_by_role("button", name="Investigate / re-run").click()
            pg.get_by_text("Investigation complete").wait_for(timeout=180000)
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(shots / "1_summary_1025.png"))
            smooth_scroll(pg, 500, pause=250)

        def hypotheses_timeline(pg):
            pg.mouse.wheel(0, -2000)
            pg.get_by_role("tab", name="Hypotheses").click()
            pg.wait_for_timeout(int(durations["hypotheses_timeline"] * 400))
            pg.screenshot(path=str(shots / "2_hypotheses_1025.png"))
            pg.get_by_role("tab", name="Timeline").click()
            pg.wait_for_timeout(2500)
            pg.screenshot(path=str(shots / "3_timeline_1025.png"))

        def evidence(pg):
            pg.get_by_role("tab", name="Evidence").click()
            pg.wait_for_timeout(800)
            exp = pg.locator("[data-testid='stExpander'] summary")
            if exp.count():
                exp.first.click()
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(shots / "4_evidence_1025.png"))

        def cutoff_forward(pg):
            slider = pg.get_by_role("slider").first
            slider.focus()
            for _ in range(15):
                slider.press("ArrowRight")
                pg.wait_for_timeout(60)
            pg.wait_for_timeout(700)
            pg.get_by_role("button", name="Investigate / re-run").click()
            pg.get_by_text("Investigation complete").wait_for(timeout=180000)
            pg.get_by_role("tab", name="Hypotheses").click()
            pg.wait_for_timeout(2500)
            pg.screenshot(path=str(shots / "5_hypotheses_1040.png"))
            pg.get_by_role("tab", name="Knowledge graph").click()
            pg.wait_for_timeout(4000)
            pg.screenshot(path=str(shots / "6_graph_1040.png"))

        def chat(pg):
            slider = pg.get_by_role("slider").first
            slider.focus()
            for _ in range(15):
                slider.press("ArrowLeft")
                pg.wait_for_timeout(60)
            pg.get_by_role("tab", name="Chat").click()
            box = pg.get_by_test_id("stChatInputTextArea")
            box.click()
            box.press_sequentially("Was the payment gateway responsible for the checkout timeouts?", delay=35)
            box.press("Enter")
            pg.get_by_text("as of 2026-12-15T10:25:00Z").wait_for(timeout=180000)
            pg.wait_for_timeout(800)
            src = pg.get_by_text("sources", exact=False)
            if src.count():
                src.last.click()
            pg.wait_for_timeout(1000)
            pg.screenshot(path=str(shots / "7_chat_1025.png"))

        def tracing(pg):
            uri = build_trace_view(OUT / "trace_view.html")
            pg.goto(uri, wait_until="load")
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(shots / "9_trace.png"))
            smooth_scroll(pg, 400, pause=300)

        def evaluation(pg):
            pg.goto(url, wait_until="domcontentloaded")
            pg.get_by_role("button", name="Investigate / re-run").wait_for(timeout=60000)
            pg.wait_for_timeout(1200)
            pg.get_by_role("tab", name="Evaluation").click()
            pg.wait_for_timeout(int(durations["evaluation"] * 450))
            pg.screenshot(path=str(shots / "8_evaluation.png"))
            smooth_scroll(pg, 700, pause=300)

        def ai_tools(pg):
            pg.goto(f"{REPO}/commits/main", wait_until="domcontentloaded")
            pg.wait_for_timeout(2000)
            smooth_scroll(pg, 600, pause=400)

        def close(pg):
            pg.goto(REPO, wait_until="domcontentloaded")
            pg.wait_for_timeout(1500)

        for name, fn in [("problem", problem), ("fix", fix), ("architecture", architecture), ("modes", modes),
                         ("time_machine", time_machine),
                         ("investigate", investigate), ("hypotheses_timeline", hypotheses_timeline),
                         ("evidence", evidence), ("cutoff_forward", cutoff_forward), ("chat", chat),
                         ("tracing", tracing), ("evaluation", evaluation), ("ai_tools", ai_tools), ("close", close)]:
            d.segment(name, fn)
        video_path = Path(page.video.path())
        ctx.close()
        browser.close()
    return video_path, d.starts


def build_audio(starts: dict[str, float], total_s: float) -> Path:
    clips, out = OUT / "clips", OUT / "narration.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        written = 0
        for name, _ in NARRATION:
            target = int(starts[name] * SR)
            if target > written:
                w.writeframes(b"\x00\x00" * (target - written))
                written = target
            with wave.open(str(clips / f"{name}.wav")) as c:
                frames = c.readframes(c.getnframes())
            w.writeframes(frames)
            written += len(frames) // 2
        end = int(total_s * SR)
        if end > written:
            w.writeframes(b"\x00\x00" * (end - written))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8503")
    ap.add_argument("--voice", default=VOICE, help="e.g. 'Microsoft David Desktop' (local) or 'en-IN-PrabhatNeural' (online)")
    args = ap.parse_args()
    shots = OUT / "checks"
    shots.mkdir(parents=True, exist_ok=True)
    video, starts = run(args.url, shots, args.voice)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    probe = subprocess.run([ff, "-i", str(video)], capture_output=True, text=True).stderr
    dur = probe.split("Duration: ")[1].split(",")[0]
    h, m, s = dur.split(":")
    total = int(h) * 3600 + int(m) * 60 + float(s)
    audio = build_audio(starts, total)
    final = OUT / "chronoiq_demo.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "160k", "-movflags", "+faststart", str(final)], check=True)
    print(f"video {total:.1f}s -> {final}")


if __name__ == "__main__":
    main()

"""ChronoIQ - Streamlit investigation dashboard.  Run: streamlit run app.py"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from config import EVAL_DIR, get_settings
from ingestion.graph_builder import eligible_subgraph
from ingestion.processing import load_events
from models.timeutil import hhmm, iso, to_ts
from retrieval.core import chunk_store, knowledge_graph

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
st.set_page_config(page_title="ChronoIQ", page_icon="⏱", layout="wide")

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]  # validated categorical slots 1-6, fixed order
STATUS_COLOR = {"observed": "#257de0", "claim": "#f47230", "correction": "#6a4ce2"}
STATUS_BADGE = {"Strongly supported": "🟢", "Partially supported": "🟡", "Contradicted": "🔴", "Insufficient evidence": "⚪"}

INCIDENTS = {
    "INC-001": ("Checkout outage", "2026-12-15T08:30:00Z", "2026-12-16T10:00:00Z", "2026-12-15T10:25:00Z",
                ["Why did checkout fail, and what evidence supports or contradicts each explanation?",
                 "What caused ERR_DB_042 after deployment v2.4.1?",
                 "Was the payment gateway responsible for the checkout timeouts?"]),
    "INC-002": ("Login failures", "2026-12-08T13:00:00Z", "2026-12-09T11:00:00Z", "2026-12-08T14:15:00Z",
                ["Why were logged-in users receiving 401 errors?", "Was the login incident caused by a DDoS attack?"]),
    "INC-003": ("Inventory oversell", "2026-12-17T07:30:00Z", "2026-12-18T13:00:00Z", "2026-12-17T09:55:00Z",
                ["Why were out-of-stock items sold?", "Is the root cause of the oversells confirmed?"]),
}

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; max-width: 1400px;}
.ciq-title {font-size: 1.9rem; font-weight: 700; margin-bottom: 0;}
.ciq-tag {color: #666; margin-top: 0;}
.ciq-card {border: 1px solid rgba(128,128,128,.25); border-radius: 10px; padding: .8rem 1rem; margin-bottom: .6rem;}
.ciq-ev {font-family: ui-monospace, Consolas, monospace; font-size: .85rem; white-space: pre-wrap;}
.ciq-pill {display:inline-block; padding: 1px 8px; border-radius: 10px; font-size: .75rem; margin-right: 4px;
           border: 1px solid rgba(128,128,128,.4);}
</style>""", unsafe_allow_html=True)
st.markdown('<p class="ciq-title">⏱ ChronoIQ</p><p class="ciq-tag">Every event has a story. Every conclusion needs evidence. '
            '— Temporal hybrid GraphRAG investigation engine</p>', unsafe_allow_html=True)

# ----------------------------------------------------------------------------- sidebar: input + time machine
with st.sidebar:
    st.header("Investigation")
    inc = st.selectbox("Incident", list(INCIDENTS), format_func=lambda k: f"{k} · {INCIDENTS[k][0]}")
    name, start, end, demo_cut, examples = INCIDENTS[inc]
    ex = st.selectbox("Example questions", ["(custom)"] + examples, index=1)
    question = st.text_area("Question", value=ex if ex != "(custom)" else "", height=90)

    st.header("Knowledge Time Machine")
    full = st.toggle("Full hindsight (no cutoff)", value=False)
    s_dt, e_dt = (datetime.fromisoformat(x.replace("Z", "+00:00")) for x in (start, end))
    default_dt = datetime.fromisoformat(demo_cut.replace("Z", "+00:00"))
    cut_dt = st.slider("Observation cutoff (UTC)", min_value=s_dt, max_value=e_dt, value=default_dt,
                       step=timedelta(minutes=1), format="MM-DD HH:mm", disabled=full)
    cutoff_ts = None if full else int(cut_dt.replace(tzinfo=timezone.utc).timestamp())
    store = chunk_store()
    scope = [c for c in store.values() if c.incident_id in (inc, "GLOBAL")]
    avail = [c for c in scope if cutoff_ts is None or c.observed_ts <= cutoff_ts]
    c1, c2 = st.columns(2)
    c1.metric("Available evidence", f"{len(avail)}/{len(scope)}")
    c2.metric("Cutoff", "none" if full else hhmm(cutoff_ts))
    mode_label = st.radio("Investigation mode", ["Single-call (1 model call)", "Fast (3 calls)", "Full (critic loop + grounding)"],
                          index=0, help="Single-call: rule-based query plan + one combined analysis/report call. "
                                        "Full: planner, hypotheses, evidence, critic loop, report and LLM grounding.")
    fast = {"S": "single", "F": "fast"}.get(mode_label[0], "full")
    run = st.button("🔎 Investigate / re-run", type="primary", width="stretch")

s = get_settings()
if not (s.openrouter_api_key and s.pinecone_api_key):
    st.warning("OPENROUTER_API_KEY and PINECONE_API_KEY must be set in .env to run live investigations. "
               "Timeline, graph and evaluation views still work offline.")

key = (inc, question.strip(), cutoff_ts, fast)
if run:
    if not question.strip():
        st.error("Enter a question.")
    else:
        from workflows.investigation import investigate
        with st.status("Investigating… plan → hybrid retrieval → graph → timeline → hypotheses → evidence → critic → report → verify",
                       expanded=False) as status:
            try:
                st.session_state["result"] = investigate(question.strip(), inc, cutoff_ts, mode=fast)
                st.session_state["result_key"] = key
                status.update(label="Investigation complete", state="complete")
            except Exception as exc:  # surface API/config failures without crashing the app
                status.update(label="Investigation failed", state="error")
                st.error(f"{type(exc).__name__}: {exc}")

res = st.session_state.get("result")
stale = res is not None and st.session_state.get("result_key") != key
if stale:
    st.info("Inputs changed since the last run — press **Investigate / re-run** to retrieve again at this cutoff.")

tabs = st.tabs(["Summary", "Timeline", "Hypotheses", "Evidence", "Knowledge graph", "RAG comparison", "Evaluation", "Chat"])

# ----------------------------------------------------------------------------- summary
with tabs[0]:
    if not res:
        st.caption("Run an investigation to see results. Each run performs live Pinecone retrieval and LLM analysis at the selected cutoff.")
    else:
        rep, hyps = res["report"], (res["assessment"].hypotheses if res.get("assessment") else [])
        lead = next((h for h in hyps if h.hypothesis_id == rep.leading_hypothesis_id), None)
        m = st.columns(5)
        m[0].metric("Leading hypothesis status", (STATUS_BADGE.get(lead.status, "") + " " + lead.status) if lead else "—")
        m[1].metric("Supporting evidence", len(lead.supporting) if lead else 0)
        m[2].metric("Contradicting evidence", len(lead.contradicting) if lead else 0)
        m[3].metric("Evidence used", len(res["evidence"]))
        m[4].metric("Latency", f"{res['total_ms'] / 1000:.1f}s")
        if rep.abstain:
            st.warning("**Inconclusive** — the available evidence does not support a conclusion.")
        if lead:
            st.markdown(f"**Leading hypothesis:** {lead.statement}")
        st.markdown(f"#### Answer (as of {'full hindsight' if res['cutoff_ts'] is None else iso(res['cutoff_ts'])})")
        st.markdown(rep.answer)
        cols = st.columns(2)
        with cols[0]:
            st.markdown("**Findings**")
            for f in rep.findings:
                st.markdown(f"- <span class='ciq-pill'>{f.kind}</span> {f.text} {' '.join('['+c+']' for c in f.citations)}",
                            unsafe_allow_html=True)
        with cols[1]:
            for title, items in (("Evidence gaps", rep.evidence_gaps), ("Remaining uncertainty", rep.uncertainty),
                                 ("Recommended next steps", rep.next_steps)):
                if items:
                    st.markdown(f"**{title}**\n" + "\n".join(f"- {x}" for x in items))
        cv = res.get("citations", {})
        g = res.get("grounding")
        unsupported = sum(1 for v in g.verdicts if not v.supported) if g else 0
        st.markdown(f"**Verification:** citations {'✅ all valid & temporally eligible' if cv.get('valid') else '❌ ' + str(cv)} · "
                    f"semantic grounding: {len(rep.findings) - unsupported}/{len(rep.findings)} findings supported")
        with st.expander("Execution trace"):
            st.json({"investigation_id": res["investigation_id"], "iterations": res.get("iteration"),
                     "queries": res.get("queries"), "candidates": res.get("candidates"),
                     "node_ms": {k: round(v) for k, v in res.get("node_ms", {}).items()},
                     "usage": res.get("usage_summary"), "critic": res["critique"].model_dump() if res.get("critique") else None})

# ----------------------------------------------------------------------------- timeline
with tabs[1]:
    events = [e for e in load_events() if e.incident_id == inc]
    shown = [e for e in events if cutoff_ts is None or e.observed_ts <= cutoff_ts]
    hidden = len(events) - len(shown)
    retrieved = {e.doc_id for e in res["evidence"]} if res and not stale else set()
    st.caption(f"{len(shown)} events observable at this cutoff · {hidden} hidden (not yet observed). "
               "Markers sit at **event time**; a dashed line runs to **observation time** where knowledge arrived late.")
    if shown:
        fig = go.Figure()
        for status, color in STATUS_COLOR.items():
            rows = [e for e in shown if e.status == status]
            if not rows:
                continue
            fig.add_trace(go.Scatter(
                x=[datetime.fromtimestamp(e.event_ts, timezone.utc) for e in rows], y=[e.entity for e in rows],
                mode="markers", name=status, marker=dict(size=13, color=color, line=dict(width=2, color="white"),
                                                         symbol=["diamond" if e.source_document_id in retrieved else "circle" for e in rows]),
                customdata=[[e.content, e.event_time, e.observed_time, e.source_id, e.event_type] for e in rows],
                hovertemplate="<b>%{customdata[0]}</b><br>event: %{customdata[1]}<br>observed: %{customdata[2]}"
                              "<br>source: %{customdata[3]} (%{customdata[4]})<extra>%{fullData.name}</extra>"))
        for e in shown:
            if e.observed_ts - e.event_ts >= 300:
                fig.add_trace(go.Scatter(x=[datetime.fromtimestamp(t, timezone.utc) for t in (e.event_ts, e.observed_ts)],
                                         y=[e.entity, e.entity], mode="lines", line=dict(dash="dot", width=2, color="#999"),
                                         hoverinfo="skip", showlegend=False))
        if cutoff_ts:
            fig.add_vline(x=datetime.fromtimestamp(cutoff_ts, timezone.utc), line=dict(color="#e24d8b", width=2, dash="dash"))
            fig.add_annotation(x=datetime.fromtimestamp(cutoff_ts, timezone.utc), y=1.06, yref="paper", text="cutoff",
                               showarrow=False, font=dict(color="#e24d8b"))
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=-0.15),
                          xaxis=dict(title="event time (UTC)", gridcolor="rgba(128,128,128,.15)"),
                          yaxis=dict(gridcolor="rgba(128,128,128,.15)"), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
        st.caption("◆ = source document was retrieved in the last investigation · status: observed fact / human claim / correction")
        st.dataframe(pd.DataFrame([{"event time": e.event_time, "observed": e.observed_time, "delay (min)":
                                    round((e.observed_ts - e.event_ts) / 60), "status": e.status, "entity": e.entity,
                                    "event": e.content, "source": e.source_id} for e in shown]),
                     hide_index=True, width="stretch")

# ----------------------------------------------------------------------------- hypotheses
with tabs[2]:
    if not res or not res.get("assessment"):
        st.caption("Run an investigation.")
    else:
        lead_id = res["report"].leading_hypothesis_id
        by_label = {e.label: e for e in res["evidence"]}
        for h in res["assessment"].hypotheses:
            with st.container(border=True):
                st.markdown(f"**{h.hypothesis_id}{' · LEADING' if h.hypothesis_id == lead_id else ''}** — {h.statement}")
                st.markdown(f"{STATUS_BADGE.get(h.status, '')} **{h.status}**")
                c = st.columns(3)
                for col, title, labels in ((c[0], "Supporting", h.supporting), (c[1], "Contradicting", h.contradicting)):
                    col.markdown(f"*{title}*")
                    for l in labels:
                        e = by_label.get(l)
                        col.markdown(f"- `{l}` {e.source_id if e else '(unknown id)'}")
                c[2].markdown("*Missing / unresolved*")
                for m_ in h.missing_evidence:
                    c[2].markdown(f"- {m_}")
                if h.reasoning:
                    st.caption(h.reasoning)

# ----------------------------------------------------------------------------- evidence
with tabs[3]:
    if not res:
        st.caption("Run an investigation.")
    else:
        rep = res["report"]
        cited = set(res.get("citations", {}).get("cited", []))
        for e in res["evidence"]:
            with st.expander(f"[{e.label}] {e.source_type} · {e.source_id} — {e.title}" + ("  ✓ cited" if e.label in cited else "")):
                st.markdown(" ".join(f"<span class='ciq-pill'>{m}</span>" for m in e.methods) +
                            f" event {iso(e.event_ts)} · observed {iso(e.observed_ts)} · RRF {e.rrf_score}"
                            f"{' · rerank ' + str(e.rerank_score) if e.rerank_score is not None else ''} · ranks {e.ranks}",
                            unsafe_allow_html=True)
                if e.doc_id in res.get("graph_paths", {}):
                    st.caption("graph path: " + res["graph_paths"][e.doc_id])
                st.markdown(f"<div class='ciq-ev'>{e.text}</div>", unsafe_allow_html=True)
        st.caption("Scores are rank-fusion / reranker relevance scores, not probabilities.")

# ----------------------------------------------------------------------------- graph
with tabs[4]:
    from pyvis.network import Network
    g = eligible_subgraph(knowledge_graph(), cutoff_ts)
    keep_docs = {f"doc:{d}" for d in ({e.doc_id for e in res["evidence"]} if res and not stale else set())}
    inc_nodes = {n for n, a in g.nodes(data=True) if a.get("incident_id") == inc or n == f"incident:{inc}"}
    show_all = st.toggle("Show all eligible incident nodes (otherwise: retrieved evidence neighbourhood)", value=not keep_docs)
    focus = inc_nodes if show_all else keep_docs
    nodes = set(focus)
    for n in list(focus):
        if n in g:
            nodes |= {m for m in g.successors(n) if g.nodes[m]["ntype"] != "Person"}
            nodes |= {m for m in g.predecessors(n) if g.nodes[m]["ntype"] in {"Event"}}
    palette = {"Document": "#9aa5b1", "Event": "#257de0", "Service": "#00b894", "Configuration": "#f2a600",
               "Deployment": "#f47230", "ErrorCode": "#e24d8b", "Hypothesis": "#6a4ce2", "Incident": "#191919", "Entity": "#9aa5b1"}
    net = Network(height="620px", width="100%", directed=True, bgcolor="#ffffff", cdn_resources="in_line")
    net.barnes_hut(gravity=-6000, spring_length=120)
    for n in nodes:
        a = g.nodes[n]
        net.add_node(n, label=a["label"][:34], color=palette.get(a["ntype"], "#999"), shape="box" if a["ntype"] == "Document" else "dot",
                     title=f"{a['ntype']}: {a['label']}\nobserved {iso(a['observed_ts'])}", size=14)
    n_edges = 0
    for u, v, a in g.edges(data=True):
        if u in nodes and v in nodes and a["rel"] not in {"AUTHORED"}:
            inferred = a["kind"] == "inference"
            net.add_edge(u, v, label=a["rel"], dashes=inferred, color="#e24d8b" if inferred else "#b0b0b0",
                         width=3 if inferred else 1, title=f"{a['rel']} ({a['kind']})\nsources: {', '.join(a['source_docs'])}"
                         f"\nobserved {iso(a['observed_ts'])}\nprovenance: {a['provenance']}", font={"size": 9})
            n_edges += 1
    st.caption(f"{len(nodes)} nodes · {n_edges} edges eligible at this cutoff (full graph: {knowledge_graph().number_of_nodes()} nodes). "
               "Pink dashed = rule-inferred POSSIBLY_CAUSED (not proof). Hover nodes/edges for provenance.")
    components.html(net.generate_html(), height=640, scrolling=False)

# ----------------------------------------------------------------------------- comparison
with tabs[5]:
    st.caption("Runs the same question through four architectures with the same answer model and context budget.")
    if st.button("Run 4-way comparison for this question/cutoff"):
        from workflows.investigation import investigate, simple_rag
        out = {}
        prog = st.progress(0.0)
        for i, v in enumerate(["A_dense", "B_hybrid", "C_temporal_hybrid"]):
            try:
                out[v] = simple_rag(question.strip(), inc, cutoff_ts, v)
            except Exception as exc:
                out[v] = {"error": str(exc)}
            prog.progress((i + 1) / 4)
        r = st.session_state["result"] if res and not stale else investigate(question.strip(), inc, cutoff_ts)
        out["D_chronoiq"] = {"answer": r["report"].answer, "evidence": r["evidence"], "total_ms": r["total_ms"]}
        prog.progress(1.0)
        st.session_state["comparison"] = out
    comp = st.session_state.get("comparison")
    if comp:
        cols = st.columns(4)
        for col, (v, r) in zip(cols, comp.items()):
            with col:
                st.markdown(f"**{v}**")
                if "error" in r:
                    st.error(r["error"])
                    continue
                leaks = [e for e in r["evidence"] if cutoff_ts is not None and e.observed_ts > cutoff_ts]
                st.metric("Latency", f"{r['total_ms'] / 1000:.1f}s")
                st.metric("Future-evidence in context", len(leaks), delta=None)
                st.markdown(r["answer"])
                with st.expander(f"{len(r['evidence'])} evidence"):
                    for e in r["evidence"]:
                        st.markdown(f"- `{e.label}` {e.source_id}" + (" ⚠️ **future**" if e in leaks else ""))

# ----------------------------------------------------------------------------- evaluation
with tabs[6]:
    path = EVAL_DIR / "summary.json"
    if not path.exists():
        st.caption("No saved evaluation yet. Run `python -m evaluation.run` and `python -m evaluation.report`.")
    else:
        summ = json.loads(path.read_text())
        V = summ["variants"]
        names = list(V)
        st.caption(f"Measured on {summ['questions']} benchmark questions · answer model {summ['models']['answer']} · "
                   f"judge {summ['models']['fast_and_judge']}. Values are from data/evaluation/summary.json.")
        metrics = ["recall@10", "mrr", "correctness", "faithfulness", "abstention_accuracy"]
        fig = go.Figure()
        for i, v in enumerate(names):
            fig.add_trace(go.Bar(name=v, x=metrics, y=[V[v][m] for m in metrics], marker_color=SERIES[i],
                                 hovertemplate=f"{v}<br>%{{x}}: %{{y:.2f}}<extra></extra>"))
        fig.update_layout(barmode="group", height=380, yaxis=dict(range=[0, 1.05], gridcolor="rgba(128,128,128,.15)"),
                          bargap=0.25, bargroupgap=0.08, legend=dict(orientation="h", y=-0.15),
                          margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
        c = st.columns(2)
        with c[0]:
            fig2 = go.Figure(go.Bar(x=names, y=[V[v]["context_leakage_rate"] or 0 for v in names], marker_color=SERIES[:len(names)],
                                    hovertemplate="%{x}: %{y:.1%}<extra></extra>"))
            fig2.update_layout(title="Future-evidence leakage in context (temporal questions)", height=300,
                               yaxis=dict(tickformat=".0%", gridcolor="rgba(128,128,128,.15)"), margin=dict(l=10, r=10, t=40, b=10),
                               plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, width="stretch")
        with c[1]:
            fig3 = go.Figure(go.Bar(x=names, y=[V[v]["latency_p95_ms"] / 1000 for v in names], marker_color=SERIES[:len(names)],
                                    hovertemplate="%{x}: %{y:.1f}s<extra></extra>"))
            fig3.update_layout(title="P95 end-to-end latency (s)", height=300, margin=dict(l=10, r=10, t=40, b=10),
                               yaxis=dict(gridcolor="rgba(128,128,128,.15)"), plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3, width="stretch")
        table = pd.DataFrame({v: {k: (json.dumps(x) if isinstance(x, dict) else x) for k, x in V[v].items() if k != "by_category"}
                              for v in names})
        st.dataframe(table.astype(str), width="stretch")
        rp = EVAL_DIR / "evaluation_report.md"
        if rp.exists():
            with st.expander("Full evaluation report"):
                st.markdown(rp.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- chat (conversational front end)
with tabs[7]:
    st.caption("Conversational front end over the same RAG system (single-call mode). Every answer is retrieved live "
               "within the selected incident and observation cutoff, with inspectable citations.")
    history = st.session_state.setdefault("chat", [])
    if st.button("Clear conversation"):
        history.clear()
    for turn in history:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])
            if turn.get("sources"):
                with st.expander(f"{len(turn['sources'])} sources"):
                    for src in turn["sources"]:
                        st.markdown(src)
    prompt_text = st.chat_input("Ask about the selected incident…")
    if prompt_text:
        history.append({"role": "user", "content": prompt_text})
        prev = [t["content"] for t in history[:-1] if t["role"] == "user"][-1:]
        q = f"{prev[0]} Follow-up question: {prompt_text}" if prev else prompt_text
        from workflows.investigation import investigate
        try:
            with st.spinner("Retrieving evidence and answering…"):
                r = investigate(q, inc, cutoff_ts, mode="single")
            rep = r["report"]
            cited = set(r.get("citations", {}).get("cited", []))
            note = "\n\n*Inconclusive: the evidence does not establish an answer.*" if rep.abstain else ""
            sources = [f"- `{e.label}` {e.source_type} **{e.source_id}** · observed {iso(e.observed_ts)}"
                       for e in r["evidence"] if e.label in cited]
            history.append({"role": "assistant", "content": rep.answer + note +
                            f"\n\n*as of {'full hindsight' if cutoff_ts is None else iso(cutoff_ts)} · "
                            f"{r['total_ms'] / 1000:.1f}s*", "sources": sources})
        except Exception as exc:
            history.append({"role": "assistant", "content": f"Sorry, that failed: {type(exc).__name__}: {exc}"})
        st.rerun()

import html
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from charts import build_charts
from cleaning import apply_fixes, build_suggestions
from health import _is_num, health_report
from insights import answer_question, auto_insights, suggested_questions
from loader import load_csv

st.set_page_config(page_title="DataCare", page_icon="🧹", layout="wide",
                   initial_sidebar_state="collapsed")

INK, TEAL, MINT, AMBER, SLATE = "#14303A", "#0E6B6B", "#2E9E7E", "#D9972B", "#5A6E78"
NAV = ["Overview", "Health", "Clean", "Charts"]
SAMPLE = Path(__file__).parent / "sample_data" / "broken_sales.csv"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;12..96,800&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root {--ink:#14303A; --teal:#0E6B6B; --mint:#2E9E7E; --amber:#D9972B; --line:#DCE4E8; --paper:#F4F7F8; --slate:#5A6E78;}
.stApp {background:var(--paper); color:var(--ink);}
.stApp p, .stApp label, .stApp li, .stApp input, .stApp textarea {font-family:'IBM Plex Sans', system-ui, sans-serif;}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {font-family:'Bricolage Grotesque', 'IBM Plex Sans', sans-serif; color:var(--ink); letter-spacing:-0.02em;}
#MainMenu, footer, .stDeployButton, [data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] {display:none !important;}
header[data-testid="stHeader"] {background:transparent;}
.block-container {max-width:1180px; padding-top:1rem; padding-bottom:5rem;}

/* top bar */
.st-key-topbar {background:var(--ink); border-radius:12px; padding:.55rem 1rem; margin-bottom:.6rem;}
.st-key-topbar [data-testid="stMarkdownContainer"] {margin-bottom:0 !important;}
.brandmark {display:flex; align-items:center; gap:.65rem;}
.brandmark .name {font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:1.25rem; color:#fff; line-height:1.1; letter-spacing:-0.01em;}
.brandmark > div {min-width:0;}
.brandmark .file {font-family:'IBM Plex Mono', monospace; font-size:.72rem; color:#9FB8BF; line-height:1.3; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%;}
.st-key-topbar [data-testid="stRadioGroup"] {gap:.15rem; justify-content:center;}
.st-key-topbar [data-testid="stRadioOption"] {background:transparent; border-radius:8px; padding:6px 16px; margin:0; cursor:pointer;}
.st-key-topbar [data-testid="stRadioOption"] > div > div:first-child {display:none;}
.st-key-topbar [data-testid="stRadioOption"] p {color:#B8CDD3 !important; font-weight:500;}
.st-key-topbar [data-testid="stRadioOption"]:hover {background:rgba(255,255,255,.08);}
.st-key-topbar [data-testid="stRadioOption"]:has(input:checked) {box-shadow:inset 0 -2px 0 #7FE0C8; border-radius:8px 8px 0 0;}
.st-key-topbar [data-testid="stRadioOption"]:has(input:checked) p {color:#fff !important; font-weight:600;}
.st-key-topbar .stButton > button {border-radius:8px; font-weight:600; white-space:nowrap;}
.st-key-topbar .stButton > button[kind="primary"] {background:#7FE0C8; border:none;}
.st-key-topbar .stButton > button[kind="primary"] p {color:#0B2A33 !important;}
.st-key-topbar .stButton > button[kind="primary"]:hover {background:#9BEBD7;}
.st-key-topbar .stButton > button[kind="secondary"] {background:transparent; border:1px solid rgba(255,255,255,.3);}
.st-key-topbar .stButton > button[kind="secondary"] p {color:#D6E4E8 !important;}
.st-key-topbar .stButton > button[kind="secondary"]:hover {border-color:#7FE0C8;}

/* panels and stats */
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:10px; border:1px solid var(--line); background:#fff; box-shadow:none;}
.stat {background:#fff; border:1px solid var(--line); border-radius:10px; padding:14px 18px; margin-bottom:12px; box-sizing:border-box;}
.stat .label {color:var(--slate); font-size:.84rem;}
.stat .value {font-family:'Bricolage Grotesque', sans-serif; font-weight:700; color:var(--ink); font-size:1.9rem; line-height:1.2;}
.stat .value.good {color:var(--mint);} .stat .value.warn {color:#B97A12;}
.stat .note {color:var(--slate); font-size:.8rem; min-height:1.3em;}
.sec-title {font-family:'Bricolage Grotesque', sans-serif; font-size:1.3rem; font-weight:700; color:var(--ink); margin:.7rem 0 .1rem 0; letter-spacing:-0.01em;}
.sec-sub {color:var(--slate); margin-bottom:.8rem; max-width:62ch;}
.verdict {font-family:'Bricolage Grotesque', sans-serif; font-weight:700; font-size:1.15rem; text-align:center; margin-top:-.4rem; padding-bottom:.9rem;}
.verdict small {display:block; font-family:'IBM Plex Sans', sans-serif; font-weight:400; font-size:.85rem; color:var(--slate);}
.find {background:#fff; border:1px solid var(--line); border-left:3px solid var(--teal); border-radius:8px; padding:10px 14px; margin-bottom:8px;}
.find.warn {border-left-color:var(--amber);} .find.good {border-left-color:var(--mint);}
.find .ftitle {font-weight:600; font-size:.92rem; color:var(--ink);}
.find .ftext {color:#44595F; font-size:.9rem; line-height:1.5; max-width:75ch;}

/* landing */
.hero-h {font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:3.1rem; line-height:1.05; letter-spacing:-0.03em; color:var(--ink); margin:1.2rem 0 .8rem 0;}
.hero-p {color:#44595F; font-size:1.08rem; line-height:1.55; max-width:48ch; margin-bottom:1.1rem;}
.ledger {background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin-top:1.2rem; font-family:'IBM Plex Mono', monospace;}
.ledger .lhead {font-size:.78rem; color:var(--slate); padding-bottom:10px; border-bottom:1px solid var(--line);}
.ledger .lscore {display:flex; align-items:baseline; gap:.8rem; padding:14px 0 10px 0; font-family:'Bricolage Grotesque', sans-serif;}
.ledger .from {font-size:1.5rem; color:#9AA9B0; text-decoration:line-through; font-weight:500;}
.ledger .to {font-size:3rem; font-weight:800; color:var(--mint); line-height:1;}
.ledger .what {font-family:'IBM Plex Sans', sans-serif; font-size:.85rem; color:var(--slate);}
.ledger .lrow {display:flex; gap:.7rem; font-size:.82rem; padding:6px 0; border-top:1px dashed #E6ECEF; color:#2A4651;}
.ledger .op {width:1rem; font-weight:500; text-align:center;}
.ledger .op.m {color:#B5493A;} .ledger .op.c {color:#B97A12;} .ledger .op.p {color:var(--mint);}
.steps {display:grid; grid-template-columns:repeat(3,1fr); gap:28px; margin:2.2rem 0 1rem 0; border-top:1px solid var(--line); padding-top:1.3rem;}
.steps .n {font-family:'IBM Plex Mono', monospace; color:var(--teal); font-size:.85rem; font-weight:500;}
.steps .t {font-family:'Bricolage Grotesque', sans-serif; font-weight:700; font-size:1.15rem; margin:.15rem 0;}
.steps .d {color:#44595F; font-size:.92rem; line-height:1.5;}
.stack {color:var(--slate); font-size:.85rem; margin-top:1.2rem;}
.stack span {display:inline-block; border:1px solid var(--line); background:#fff; border-radius:6px; padding:2px 10px; margin:0 6px 6px 0; color:#2A4651; font-family:'IBM Plex Mono', monospace; font-size:.78rem;}
.foot {color:var(--slate); font-size:.85rem; margin-top:2rem; padding-top:1rem; border-top:1px solid var(--line);}
.foot a {color:var(--teal);}
[data-testid="stFileUploader"] section {border:1.5px dashed #8FB0B4; border-radius:10px; background:#fff; padding:1.6rem 1rem;}

.loading {text-align:center; padding:8rem 0; color:var(--slate); font-family:'Bricolage Grotesque', sans-serif; font-size:1.25rem;}
/* buttons */
.stButton > button {border-radius:8px; font-weight:600; border:1px solid var(--line); background:#fff; color:var(--ink);}
.stButton > button:hover {border-color:var(--teal); color:var(--teal);}
.stButton > button[kind="primary"], button[data-testid="stBaseButton-primary"] {background:var(--teal); border:none; color:#fff;}
.stButton > button[kind="primary"]:hover {background:#0B5757; color:#fff;}
.st-key-suggest .stButton {width:100%;}
.st-key-suggest .stButton > button {width:100%; justify-content:flex-start; text-align:left; font-weight:500; padding:.45rem .8rem;}
[data-testid="stChatMessage"] {background:#fff; border:1px solid var(--line); border-radius:10px;}
[data-testid="stChatInput"] {max-width:1020px; margin-left:auto; margin-right:auto;}
[data-testid="stChatMessageAvatarUser"] {background:#5A6E78 !important;}
[data-testid="stChatMessageAvatarAssistant"] {background:#0E6B6B !important;}
.st-key-suggest .stButton > button {min-height:3.1rem; height:100%;}
.stCode, code {font-family:'IBM Plex Mono', monospace !important;}
</style>
""", unsafe_allow_html=True)


# ====================================================== helpers
class _Upload(io.BytesIO):
    """Lets the sample file go through the same loader as an uploaded file."""
    def __init__(self, data, name):
        super().__init__(data)
        self.name, self.size = name, len(data)


def esc(x):
    return html.escape(str(x))


def card(label, value, note="", tone=""):
    cls = f"value {tone}" if tone else "value"
    st.markdown(f'<div class="stat"><div class="label">{esc(label)}</div>'
                f'<div class="{cls}">{value}</div><div class="note">{esc(note)}</div></div>',
                unsafe_allow_html=True)


def section(title, sub=""):
    h = f'<div class="sec-title">{esc(title)}</div>'
    if sub:
        h += f'<div class="sec-sub">{esc(sub)}</div>'
    st.markdown(h, unsafe_allow_html=True)


def style(fig, height=320, top=40):
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF", height=height,
                      margin=dict(l=10, r=10, t=top, b=10), font=dict(color=INK, family="IBM Plex Sans, sans-serif"))
    fig.update_xaxes(gridcolor="#EDF1F3", linecolor="#DCE4E8")
    fig.update_yaxes(gridcolor="#EDF1F3", linecolor="#DCE4E8")
    return fig


def goto(label):
    st.session_state["nav"] = label
    st.session_state["view"] = "main"


def open_ai():
    st.session_state["view"] = "ai"


def back_to_dashboard():
    st.session_state["view"] = "main"


def new_file():
    for k in list(st.session_state.keys()):
        del st.session_state[k]


def clear_choices():
    for k in list(st.session_state.keys()):
        if k.startswith(("chk_", "opt_")):
            del st.session_state[k]


def load_into_state(df, name):
    clear_choices()
    st.session_state.update(df_original=df, df=df.copy(), file_key=(name, len(df), df.shape[1]),
                            filename=name, change_log=[], chat=[], view="main", last_nav=NAV[0],
                            df_version=st.session_state.get("df_version", 0) + 1)


def _key():
    return (st.session_state.file_key, st.session_state.df_version)


def get_report():
    if st.session_state.get("rep_key") != _key():
        st.session_state.rep = health_report(st.session_state.df)
        st.session_state.rep_key = _key()
    return st.session_state.rep


def get_insights():
    if st.session_state.get("ins_key") != _key():
        st.session_state.ins = auto_insights(st.session_state.df, get_report())
        st.session_state.ins_key = _key()
    return st.session_state.ins


def get_charts():
    if st.session_state.get("charts_key") != _key():
        st.session_state.charts = build_charts(st.session_state.df)
        st.session_state.charts_key = _key()
    return st.session_state.charts


def get_api_key():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        return None


def count_issues(r):
    return (int((r["missing"].missing > 0).any()) + int(r["duplicates"]["count"] > 0)
            + len(r["num_text"]) + len(r["date_text"])
            + len(r["empty"]) + len(r["constant"]) + len(r["outliers"]))


LOGO = ('<svg width="30" height="30" viewBox="0 0 30 30"><rect width="30" height="30" rx="8" fill="#1F4A55"/>'
        '<path d="M8 10h14M8 15h14M8 20h8" stroke="#7FE0C8" stroke-width="2.2" stroke-linecap="round" fill="none"/></svg>')


# ====================================================== landing (before a file is loaded)
def _enter_app(slot):
    """Replace the landing page with a short message before switching, so no old elements are left behind."""
    slot.markdown('<div class="loading">Preparing your data</div>', unsafe_allow_html=True)
    st.rerun()


def landing():
    slot = st.empty()
    with slot.container():
        left, right = st.columns([1.15, 1], gap="large")
        with left:
            st.markdown(f'<div class="brandmark" style="margin-top:.4rem">{LOGO}'
                        f'<div class="name" style="color:{INK}">DataCare</div></div>', unsafe_allow_html=True)
            st.markdown('<div class="hero-h">Clean a CSV, then ask it questions.</div>'
                        '<div class="hero-p">DataCare scores your file, fixes problems only when you approve each one, '
                        'and answers questions about the data using SQL.</div>', unsafe_allow_html=True)
            file = st.file_uploader("Upload a CSV", type=["csv"], label_visibility="collapsed", key="uploader")
            st.caption("CSV up to 50 MB. The file stays in your browser session and is never saved.")
            if file is not None:
                try:
                    df = load_csv(file)
                except ValueError as e:
                    st.warning(str(e))
                else:
                    load_into_state(df, file.name)
                    _enter_app(slot)
            if SAMPLE.exists():
                if st.button("Try the sample file"):
                    try:
                        df = load_csv(_Upload(SAMPLE.read_bytes(), SAMPLE.name))
                    except ValueError as e:
                        st.warning(str(e))
                    else:
                        load_into_state(df, SAMPLE.name)
                        _enter_app(slot)
        with right:
            st.markdown(
                '<div class="ledger">'
                '<div class="lhead">Change log, built-in sample file</div>'
                '<div class="lscore"><span class="from">42</span><span class="to">100</span>'
                '<span class="what">health score, before and after cleaning</span></div>'
                '<div class="lrow"><span class="op m">−</span><span>20 duplicate rows removed</span></div>'
                '<div class="lrow"><span class="op c">~</span><span>price converted from text to numbers</span></div>'
                '<div class="lrow"><span class="op c">~</span><span>order_date converted from text to dates</span></div>'
                '<div class="lrow"><span class="op m">−</span><span>2 empty or constant columns dropped</span></div>'
                '<div class="lrow"><span class="op p">+</span><span>blank regions filled with "Unknown"</span></div>'
                '<div class="lrow"><span class="op p">+</span><span>26 blank quantities filled with the median</span></div>'
                '</div>', unsafe_allow_html=True)

        st.markdown(
            '<div class="steps">'
            '<div><div class="n">1</div><div class="t">Check</div><div class="d">Every file gets a health score out of 100, '
            'with a plain list of what is wrong: blanks, duplicates, wrong types and unusual values.</div></div>'
            '<div><div class="n">2</div><div class="t">Clean</div><div class="d">Tick the fixes you agree with. '
            'Nothing changes until you apply them, and every change is written to a log you can download.</div></div>'
            '<div><div class="n">3</div><div class="t">Ask</div><div class="d">Type a question. An AI writes the SQL, '
            'a database runs it on your data, and you see the query next to the answer.</div></div>'
            '</div>'
            '<div class="stack">Built with <span>pandas</span><span>DuckDB</span><span>Gemini API</span>'
            '<span>Plotly</span><span>Streamlit</span></div>'
            '<div class="foot">Built by <a href="https://github.com/Sujal1458" target="_blank">Sujal Jain</a>, '
            'final-year B.Tech CSE. The AI sees column names, a few example values and your question, never the whole file.</div>',
            unsafe_allow_html=True)


# ====================================================== top bar (after a file is loaded)
def app_header():
    df = st.session_state.df
    in_ai = st.session_state.view == "ai"
    with st.container(key="topbar"):
        a, b, c = st.columns([2.6, 3.9, 2.5], vertical_alignment="center")
        with a:
            st.markdown(f'<div class="brandmark">{LOGO}<div><div class="name">DataCare</div>'
                        f'<div class="file" title="{len(df):,} rows, {df.shape[1]} columns">{esc(st.session_state.filename)}, {len(df):,} rows</div>'
                        f'</div></div>', unsafe_allow_html=True)
        with b:
            if in_ai:
                st.markdown("<div style='text-align:center;font-weight:600;color:#fff;"
                            "font-family:Bricolage Grotesque,sans-serif;font-size:1.05rem'>Ask AI</div>",
                            unsafe_allow_html=True)
            else:
                st.session_state.setdefault("nav", st.session_state.get("last_nav", NAV[0]))
                st.radio("Navigate", NAV, horizontal=True, key="nav", label_visibility="collapsed")
                st.session_state.last_nav = st.session_state.nav
        with c:
            x, y = st.columns(2)
            with x:
                if in_ai:
                    st.button("Back to data", on_click=back_to_dashboard, key="btn_back")
                else:
                    st.button("Ask AI", on_click=open_ai, type="primary", key="btn_ai")
            with y:
                st.button("New file", on_click=new_file, key="btn_new")


# ====================================================== pages
def finding(i):
    tone = i["tone"] if i["tone"] in ("good", "warn") else ""
    st.markdown(f'<div class="find {tone}"><div class="ftitle">{esc(i["title"])}</div>'
                f'<div class="ftext">{esc(i["text"])}</div></div>', unsafe_allow_html=True)


def gauge(score, height=190):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number={"font": {"size": 46, "color": INK}},
        gauge={"axis": {"range": [0, 100], "tickcolor": "#9FB1B9"},
               "bar": {"color": MINT if score >= 75 else AMBER, "thickness": 0.32},
               "bgcolor": "#EEF3F5", "borderwidth": 0}))
    fig = style(fig, height)
    fig.update_layout(margin=dict(l=24, r=24, t=16, b=0))
    return fig


def verdict_html(score, n_issues):
    ready = score >= 75
    return (f'<div class="verdict" style="color:{MINT if ready else "#B97A12"}">'
            f'{"Ready to analyse" if ready else "Needs cleaning first"}'
            f'<small>{n_issues} thing{"s" if n_issues != 1 else ""} worth a look</small></div>')


def stat_row(r):
    ov, dup = r["overview"], r["duplicates"]
    a, b, c, d = st.columns(4)
    with a: card("Rows", f"{ov['rows']:,}", "records in this file")
    with b: card("Columns", ov["cols"], f"{ov['numeric']} numeric, {ov['text']} text")
    with c: card("Blank cells", f"{ov['missing_pct']}%", "of all cells")
    with d: card("Duplicate rows", f"{dup['count']:,}", f"{dup['pct']}% of rows")


def data_preview(df):
    total = len(df)
    default = total if total <= 2000 else 500
    st.session_state["preview_n"] = int(min(max(st.session_state.get("preview_n", default), 1), total))
    section("Data preview", "Scroll inside the table. Click a column heading to sort.")
    a, b, c = st.columns([1.2, 1, 4], vertical_alignment="bottom")
    with a:
        n = st.number_input("Rows to show", min_value=1, max_value=total, step=50, key="preview_n")
    with b:
        st.button("Show all rows", on_click=lambda: st.session_state.update(preview_n=total), key="preview_all")
    with c:
        st.caption(f"Showing {n:,} of {total:,} rows")
    st.dataframe(df.head(int(n)), height=440)


def page_overview():
    df = st.session_state.df
    r = get_report()
    score, n_issues = r["score"], count_issues(r)
    ready = score >= 75

    stat_row(r)

    left, right = st.columns([1, 2.1], gap="large")
    with left:
        with st.container(border=True):
            st.plotly_chart(gauge(score), key="ov_gauge")
            st.markdown(verdict_html(score, n_issues), unsafe_allow_html=True)
        section("Next step")
        with st.container(border=True):
            if ready:
                st.markdown("**Your data is in good shape.**")
                st.caption("See how it looks in charts, or start asking questions.")
                st.button("See the charts", on_click=goto, args=("Charts",), type="primary", key="go_charts")
            else:
                st.markdown("**Clean the data first.**")
                st.caption("You approve each fix, and every change is logged.")
                st.button("Start cleaning", on_click=goto, args=("Clean",), type="primary", key="go_clean")
            st.button("Open the health report", on_click=goto, args=("Health",), key="go_health")
            st.button("Ask a question", on_click=open_ai, key="go_ai")
    with right:
        section("What we found", "Written automatically from your data.")
        for i in get_insights():
            finding(i)

    data_preview(df)


def page_health():
    r = get_report()
    dup = r["duplicates"]
    n_issues = count_issues(r)
    section("Health report", f"We found {n_issues} thing{'s' if n_issues != 1 else ''} worth a look.")

    stat_row(r)

    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True, height=330):
            st.plotly_chart(gauge(r["score"], 230), key="health_gauge")
            st.markdown(verdict_html(r["score"], n_issues), unsafe_allow_html=True)
    with right:
        with st.container(border=True, height=330):
            st.markdown("**How the score is calculated**")
            st.caption("It starts at 100. Each check can take away points, up to a limit.")
            st.dataframe(pd.DataFrame({"Check": list(r["score_parts"].keys()),
                                       "Points lost": list(r["score_parts"].values())}), hide_index=True)

    section("Missing values")
    mm = r["missing"][r["missing"].missing > 0]
    if mm.empty:
        st.success("No missing values.")
    else:
        fig = px.bar(mm, x="column", y="missing_pct", color="severity",
                     color_discrete_map={"Low": "#A9C5C9", "Medium": AMBER, "High": "#B5493A"},
                     labels={"missing_pct": "Missing (%)", "column": ""})
        st.plotly_chart(style(fig), key="health_missing")
        st.dataframe(mm, hide_index=True)

    section("Duplicate rows")
    if dup["count"] == 0:
        st.success("No duplicate rows.")
    else:
        st.write(f"{dup['count']:,} rows repeat an earlier row. Examples:")
        st.dataframe(dup["examples"])

    section("Wrong data types")
    types = r["num_text"] + r["date_text"]
    if not types:
        st.success("All columns look correctly typed.")
    else:
        st.dataframe(pd.DataFrame(types), hide_index=True)

    section("Empty or constant columns")
    if not (r["empty"] or r["constant"]):
        st.success("No empty or constant columns.")
    else:
        if r["empty"]: st.write("Completely empty: " + ", ".join(r["empty"]))
        if r["constant"]: st.write("Same value in every row: " + ", ".join(r["constant"]))

    section("Outliers")
    if not r["outliers"]:
        st.success("No clear outliers.")
    else:
        st.dataframe(pd.DataFrame(r["outliers"]), hide_index=True)

    st.write("")
    st.button("Continue to cleaning", on_click=goto, args=("Clean",), type="primary", key="health_next")


def start_score():
    key = st.session_state.get("file_key")
    if st.session_state.get("score_key") != key:
        st.session_state.score_start = health_report(st.session_state.df_original)["score"]
        st.session_state.score_key = key
    return st.session_state.score_start


def page_clean():
    df = st.session_state.df
    r = get_report()
    suggestions = build_suggestions(df, r)
    n_orig = len(st.session_state["df_original"])
    section("Clean your data", "Tick the fixes you agree with. Nothing changes until you apply them.")

    a, b, c = st.columns(3)
    with a: card("Score at upload", start_score(), "when you uploaded the file")
    with b: card("Score now", r["score"], "after your applied fixes", tone="good" if r["score"] >= 75 else "warn")
    with c: card("Rows now", f"{len(df):,}", f"{n_orig:,} at upload")

    msg = st.session_state.pop("last_msg", None)
    if msg:
        st.success(msg)

    if not suggestions:
        st.success("Nothing left to fix. Your data looks tidy.")
    else:
        st.write(f"**{len(suggestions)}** suggested fix{'es' if len(suggestions) != 1 else ''}:")
        selections = []
        for s in suggestions:
            with st.container(border=True):
                left, right = st.columns([3, 2])
                with left:
                    on = st.checkbox(s["title"], value=s["default_on"], key="chk_" + s["id"])
                    st.caption(s["detail"])
                with right:
                    opt = st.selectbox("Action", s["options"],
                                       index=s["options"].index(s["default"]),
                                       key="opt_" + s["id"], label_visibility="collapsed",
                                       disabled=len(s["options"]) == 1)
            selections.append((s, on, opt))

        if st.button("Apply approved fixes", type="primary"):
            chosen = [{"kind": s["kind"], "column": s["column"], "option": o}
                      for s, on, o in selections if on]
            if not chosen:
                st.warning("Tick at least one fix first.")
            else:
                new_df, log = apply_fixes(df, chosen)
                if not log:
                    st.info("No changes were needed for the options you chose.")
                else:
                    start = len(st.session_state.change_log)
                    for i, e in enumerate(log, 1):
                        e["step"] = start + i
                    st.session_state.change_log += log
                    st.session_state.df = new_df
                    st.session_state.df_version += 1
                    st.session_state.last_msg = f"Applied {len(log)} fix{'es' if len(log) != 1 else ''}."
                    st.rerun()

    section("Change log")
    log = st.session_state.change_log
    if not log:
        st.caption("No changes yet. Applied fixes are recorded here.")
    else:
        st.dataframe(pd.DataFrame(log)[["step", "action", "column", "rows_affected", "detail"]],
                     hide_index=True)

    section("Download or start over")
    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button("Download cleaned CSV", df.to_csv(index=False).encode("utf-8"),
                           file_name=f"cleaned_{st.session_state['filename']}", mime="text/csv")
    with d2:
        if log:
            st.download_button("Download change log",
                               pd.DataFrame(log).to_csv(index=False).encode("utf-8"),
                               file_name="change_log.csv", mime="text/csv")
    with d3:
        if st.button("Reset to original"):
            st.session_state.df = st.session_state.df_original.copy()
            st.session_state.change_log = []
            st.session_state.df_version += 1
            clear_choices()
            st.session_state.last_msg = "Back to your original data."
            st.rerun()

    st.write("")
    st.button("Continue to charts", on_click=goto, args=("Charts",), type="primary", key="clean_next")


def show_grid(items, prefix, height=330):
    for i in range(0, len(items), 2):
        cols = st.columns(2)
        for col_box, (name, fig) in zip(cols, items[i:i + 2]):
            with col_box:
                st.plotly_chart(style(fig, height), key=f"{prefix}_{name}")


def page_charts():
    charts = get_charts()
    section("Charts", "Drawn automatically from your current data. Clean first for better charts.")
    if not any(charts.values()):
        st.info("We couldn't find columns that make good charts. Try cleaning the data first.")
        return
    if charts["time"]:
        section("Trend over time")
        st.plotly_chart(style(charts["time"][0][1], 340), key="time_chart")
    else:
        st.caption("No date column found, so there is no trend chart. "
                   "If dates are stored as text, convert them in Clean.")
    if charts["hist"]:
        section("Numbers")
        show_grid(charts["hist"], "hist")
    if charts["bar"]:
        section("Categories")
        show_grid(charts["bar"], "bar")
    if charts["heatmap"]:
        section("Relationships")
        st.plotly_chart(style(charts["heatmap"][0][1], 420), key="heatmap_chart")
        st.caption("Closer to 1: two columns rise together. Closer to -1: one rises as the other falls. "
                   "Near 0: no clear link. A link is not a cause.")
    st.write("")
    st.button("Ask a question about this data", on_click=open_ai, type="primary", key="charts_next")


# ---------- Ask AI (its own page)
def ask_this(q):
    st.session_state["pending_q"] = q


def show_result(t, idx):
    if t.shape == (1, 1):
        card("Result", f"{t.iloc[0, 0]:,}" if isinstance(t.iloc[0, 0], (int, float)) else esc(t.iloc[0, 0]))
        return
    if t.shape[1] == 2 and 1 < len(t) <= 30 and _is_num(t.iloc[:, 1]):
        fig = px.bar(t, x=t.columns[0], y=t.columns[1], color_discrete_sequence=[TEAL])
        st.plotly_chart(style(fig, 280, top=10), key=f"res_{idx}")
    st.dataframe(t, hide_index=True)


def suggestion_grid(df):
    qs = suggested_questions(df)
    api_key = get_api_key()
    with st.container(key="suggest"):
        for start in range(0, len(qs), 3):
            cols = st.columns(3)
            for col, j in zip(cols, range(start, min(start + 3, len(qs)))):
                with col:
                    st.button(qs[j], key=f"sugg_{j}", on_click=ask_this, args=(qs[j],), disabled=not api_key)


def columns_table(df):
    types = []
    for c in df.columns:
        s = df[c]
        kind = "date" if pd.api.types.is_datetime64_any_dtype(s) else ("number" if _is_num(s) else "text")
        types.append({"Column": c, "Type": kind})
    st.dataframe(pd.DataFrame(types), hide_index=True, height=min(60 + 35 * len(types), 320))


def page_ai():
    df = st.session_state.df
    api_key = get_api_key()
    chat = st.session_state.chat

    typed = st.chat_input("Ask a question about your data", disabled=not api_key)
    q = typed or st.session_state.pop("pending_q", None)
    if q and api_key:
        chat.append({"role": "user", "content": q})
        with st.spinner("Writing the query"):
            res = answer_question(df, q, api_key, [i["text"] for i in get_insights()])
        chat.append({"role": "assistant", **res})

    section("Ask AI", "Calculations run as SQL on your data. Other questions are answered from a summary of it.")
    if not api_key:
        st.info("The AI is switched off because no API key was found. "
                "Add GEMINI_API_KEY to .streamlit/secrets.toml.")

    if not chat:
        st.markdown("**Try one of these**")
        suggestion_grid(df)
        st.caption("Works for totals, averages, top lists, groups and trends, and for questions like "
                   "\"what stands out?\" or \"what should I clean first?\". "
                   "It can't predict the future or prove why something happened.")
    else:
        with st.expander("Suggested questions"):
            suggestion_grid(df)
    with st.expander("Your columns"):
        columns_table(df)

    for i, m in enumerate(chat):
        with st.chat_message(m["role"]):
            if m["role"] == "user":
                st.write(m["content"])
                continue
            st.markdown(m["text"])
            if m.get("table") is not None:
                show_result(m["table"], i)
            if m.get("sql"):
                with st.expander("The SQL that ran"):
                    st.code(m["sql"], language="sql")
            if m.get("table") is not None:
                st.caption("Calculated by the database from your data, not guessed by the AI.")
            elif m.get("mode") == "answer":
                if m.get("bad"):
                    st.warning("This answer uses number(s) that are not in your data summary: "
                               + ", ".join(f"{b:g}" for b in m["bad"]) + ". Please double-check them.")
                else:
                    st.caption("Written by AI from a summary of your data. Every number in it matches that summary.")
            if m.get("err") and m.get("table") is None:
                with st.expander("Technical details"):
                    st.code(m["err"])
    if chat:
        st.button("Clear conversation", on_click=lambda: st.session_state.update(chat=[]))


# ====================================================== run
PAGES = {"Overview": page_overview, "Health": page_health, "Clean": page_clean, "Charts": page_charts}

if "df" not in st.session_state:
    landing()
else:
    st.session_state.setdefault("view", "main")
    app_header()
    if st.session_state.view == "ai":
        page_ai()
    else:
        PAGES.get(st.session_state.get("nav", NAV[0]), page_overview)()
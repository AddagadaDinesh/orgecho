"""OrgEcho - Streamlit app.  Run:  streamlit run app.py"""
from datetime import date
import html
import os
import re

import pandas as pd
import streamlit as st

from orgmemory import (
    COMPANY, ask_org, check_decision_with_memory, check_decision_without_memory,
    get_hindsight, get_llm, load_all_decisions, recall_precedents, record_outcome,
)

st.set_page_config(
    page_title="OrgEcho",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def clients():
    return get_llm()


@st.cache_data
def get_all_decisions(_mtimes: tuple[float, float, float]) -> list:
    return load_all_decisions()


llm = clients()


# ---------- Callbacks ----------
def set_proposal(text: str) -> None:
    st.session_state["proposal"] = text


def set_question(text: str) -> None:
    st.session_state["question"] = text


# ---------- UI Helpers ----------
def parse_verdict(md_text: str) -> tuple[str | None, str | None, str]:
    """Extract Verdict and Risk level lines from LLM markdown."""
    verdict = None
    risk = None
    remaining = []
    for line in md_text.splitlines():
        clean = re.sub(r"[*_`#]", "", line).strip()
        m_v = re.match(r"^Verdict\s*:\s*(.+)$", clean, re.IGNORECASE)
        if m_v and verdict is None:
            verdict = m_v.group(1).strip()
            continue
        m_r = re.match(r"^Risk\s*level\s*:\s*(.+)$", clean, re.IGNORECASE)
        if m_r and risk is None:
            risk = m_r.group(1).strip()
            continue
        remaining.append(line)
    return verdict, risk, "\n".join(remaining).strip()


def _badge_tone(kind: str, value: str) -> str:
    val = value.upper().strip()
    if kind == "verdict":
        if "PROCEED WITH CHANGES" in val:
            return "amber"
        if "RECONSIDER" in val:
            return "red"
        if "PROCEED" in val:
            return "green"
    else:
        if "LOW" in val:
            return "green"
        if "MEDIUM" in val:
            return "amber"
        if "HIGH" in val:
            return "red"
    return "neutral"


def render_verdict_badges(verdict: str | None, risk: str | None) -> None:
    """Render Verdict and Risk level as coloured pill badges."""
    if not verdict and not risk:
        return
    pills = ['<div class="oe-pill-row">']
    if verdict:
        tone = _badge_tone("verdict", verdict)
        pills.append(
            f'<span class="oe-pill oe-pill-{tone}">Verdict: {html.escape(verdict.upper())}</span>'
        )
    if risk:
        tone = _badge_tone("risk", risk)
        pills.append(
            f'<span class="oe-pill oe-pill-{tone}">Risk level: {html.escape(risk.title())}</span>'
        )
    pills.append("</div>")
    st.markdown("".join(pills), unsafe_allow_html=True)


def render_decision_result(md_text: str, title: str, badge_label: str, is_memory: bool, card_key: str) -> None:
    """Render a decision analysis result inside a white card."""
    verdict, risk, body = parse_verdict(md_text)
    with st.container(border=False, key=card_key):
        tag_cls = "oe-src-mem" if is_memory else "oe-src-plain"
        st.markdown(
            f'<div class="oe-res-hdr">'
            f'<span class="oe-res-title">{html.escape(title)}</span>'
            f'<span class="oe-src-tag {tag_cls}">{html.escape(badge_label)}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        render_verdict_badges(verdict, risk)
        if body:
            st.markdown(body)


def render_recent_evidence(precedents: list) -> None:
    """Render recalled memory items as a Recent-files style list of white row cards."""
    square_colors = ["#2F6FE4", "#6C63FF", "#08A0B5", "#E26FA0", "#F2994A", "#27AE60", "#9B51E0", "#EB5757"]
    rows_html = ['<div class="oe-recent-list">']
    for idx, p in enumerate(precedents):
        color = square_colors[idx % len(square_colors)]
        when = html.escape(p.get("when") or "undated")
        text = html.escape(p.get("text") or "")
        rows_html.append(
            '<div class="oe-recent-row">'
            f'  <div class="oe-recent-sq" style="background:{color};">📄</div>'
            '  <div class="oe-recent-meta">'
            f'    <div class="oe-recent-date">{when}</div>'
            f'    <div class="oe-recent-text">{text}</div>'
            "  </div>"
            "</div>"
        )
    rows_html.append("</div>")
    st.markdown("".join(rows_html), unsafe_allow_html=True)


def style_result_cell(val: str) -> str:
    palette = {
        "success": "color: #16794C; background-color: #E6F7EE; font-weight: 600;",
        "mixed": "color: #9A5B00; background-color: #FFF4E0; font-weight: 600;",
        "failure": "color: #B42318; background-color: #FEECEB; font-weight: 600;",
    }
    return palette.get(str(val).strip().lower(), "")


def style_source_cell(val: str) -> str:
    if str(val).startswith("🆕"):
        return "color: #2F6FE4; background-color: #E8F1FF; font-weight: 700;"
    return "color: #5C6F91;"


# ---------- Global CSS ----------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Work+Sans:wght@400;500;600;700&display=swap');

html, body, .stApp, [data-testid="stAppViewContainer"],
[data-testid="stSidebar"], .stMarkdown, button, input, textarea, select, label {
    font-family: 'Work Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}

/* Preserve Streamlit material icons */
[data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
    font-family: 'Material Symbols Rounded', 'Material Icons' !important;
}

/* Transparent compact header; keep expand-sidebar button accessible */
[data-testid="stHeader"] {
    background: transparent !important;
    height: 2.5rem !important;
    min-height: 2.5rem !important;
    pointer-events: none !important;
}
[data-testid="stToolbar"] {
    background: transparent !important;
    pointer-events: none !important;
}

/* Hide only unwanted toolbar items, menu, footer, and Deploy button */
#MainMenu,
footer,
[data-testid="stToolbarActions"],
[data-testid="stMainMenu"],
[data-testid="stAppDeployButton"],
[data-testid="stDeployButton"],
.stDeployButton,
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {
    display: none !important;
}

/* Expand-sidebar button (visible when sidebar is collapsed) */
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    pointer-events: auto !important;
    align-items: center !important;
    justify-content: center !important;
    z-index: 999999 !important;
    background: #0A2E6E !important;
    color: #FFFFFF !important;
    border-radius: 10px !important;
    width: 36px !important;
    height: 36px !important;
    box-shadow: 0 2px 8px rgba(10, 46, 110, 0.28) !important;
}
[data-testid="stExpandSidebarButton"] span,
[data-testid="stExpandSidebarButton"] svg,
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
}

/* Collapse button inside the dark navy sidebar */
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapseButton"] span,
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"] {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
}

/* Page background & spacing */
.stApp, [data-testid="stAppViewContainer"] {
    background-color: #EEF3FB !important;
    color: #0B2A5B !important;
}
.block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 1280px !important;
    padding: 1.5rem 2rem 3rem 2rem !important;
}

/* Dark Navy Sidebar Dashboard Menu */
[data-testid="stSidebar"] {
    background-color: #0A2E6E !important;
    border-right: none !important;
}
[data-testid="stSidebar"] > div:first-child {
    padding: 1.35rem 1rem 1.25rem 1rem !important;
}
[data-testid="stSidebar"] * {
    color: #FFFFFF !important;
}
.oe-sb-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.35rem 0.45rem 1.35rem 0.45rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}
.oe-sb-logo {
    width: 42px;
    height: 42px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.16);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.3rem;
    flex-shrink: 0;
}
.oe-sb-name {
    font-size: 1.2rem;
    font-weight: 700;
    color: #FFFFFF;
    line-height: 1.15;
}
.oe-sb-sub {
    font-size: 0.75rem;
    color: rgba(255, 255, 255, 0.72) !important;
    margin-top: 0.1rem;
}

/* Sidebar radio styled as menu (no circles) */
[data-testid="stSidebar"] [data-testid="stRadio"] > label {
    display: none !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 0.5rem;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] {
    background: transparent !important;
    border-radius: 10px !important;
    padding: 0.7rem 0.9rem !important;
    margin: 0 !important;
    width: 100% !important;
    cursor: pointer !important;
    transition: background 0.15s ease !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
    display: none !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:hover {
    background: rgba(255, 255, 255, 0.08) !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
    background: #06235A !important;
    font-weight: 600 !important;
    box-shadow: inset 3px 0 0 #2F6FE4 !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] p {
    font-size: 0.94rem !important;
    color: #FFFFFF !important;
    margin: 0 !important;
}
.oe-sb-footer {
    margin-top: 2.5rem;
    padding: 0.9rem 0.5rem 0 0.5rem;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
    font-size: 0.76rem;
    color: rgba(255, 255, 255, 0.68) !important;
}

/* Search-style top bar */
.oe-topbar {
    background: #FFFFFF;
    border-radius: 14px;
    box-shadow: 0 2px 8px rgba(11, 42, 91, 0.06);
    padding: 14px 20px;
    margin-bottom: 1.25rem;
    display: flex;
    align-items: center;
    gap: 0.75rem;
}
.oe-topbar-icon {
    color: #6B7C9D;
    font-size: 1rem;
}
.oe-topbar-title {
    font-size: 1.05rem;
    font-weight: 700;
    color: #0B2A5B;
}
.oe-topbar-org {
    margin-left: auto;
    font-size: 0.8rem;
    font-weight: 500;
    color: #5C6F91;
    background: #EEF3FB;
    padding: 0.3rem 0.75rem;
    border-radius: 999px;
}

/* Section titles */
.oe-sec-title {
    font-size: 18px;
    font-weight: 700;
    color: #0B2A5B;
    margin: 0 0 0.75rem 0;
}
.oe-card-title {
    font-size: 16px;
    font-weight: 700;
    color: #0B2A5B;
    margin: 0 0 0.65rem 0;
}

/* Department colourful tiles (4 per row) */
.oe-dept-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.4rem;
}
@media (max-width: 900px) {
    .oe-dept-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
.oe-tile {
    border-radius: 14px;
    padding: 15px 16px;
    color: #FFFFFF;
    box-shadow: 0 3px 10px rgba(11, 42, 91, 0.10);
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
}
.oe-tile-icon {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.92);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.95rem;
}
.oe-tile-name {
    font-size: 0.95rem;
    font-weight: 700;
    color: #FFFFFF;
    line-height: 1.2;
}
.oe-tile-sub {
    font-size: 0.78rem;
    font-weight: 500;
    color: rgba(255, 255, 255, 0.88);
}

/* White cards */
.st-key-dc_input_card,
.st-key-card_without_memory,
.st-key-card_with_memory,
.st-key-evidence_card,
.st-key-dc_memory_status,
.st-key-dc_patterns_card,
.st-key-dc_scenarios_card,
.st-key-ask_card,
.st-key-ask_answer_card,
.st-key-history_table_card,
[data-testid="stForm"] {
    background: #FFFFFF !important;
    border-radius: 14px !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(11, 42, 91, 0.06) !important;
    padding: 18px !important;
    margin-bottom: 1rem !important;
}

/* Inputs inside light cards */
textarea, input[type="text"], [data-baseweb="select"] > div {
    background-color: #F7FAFF !important;
    border: 1px solid #DCE5F4 !important;
    border-radius: 10px !important;
    color: #0B2A5B !important;
}
textarea:focus, input[type="text"]:focus {
    border-color: #2F6FE4 !important;
    box-shadow: 0 0 0 2px rgba(47, 111, 228, 0.16) !important;
}

/* Default & Primary Buttons: solid #2F6FE4, white text, radius 10px */
button[kind="primary"],
button[data-testid="stBaseButton-primary"],
[data-testid="stFormSubmitButton"] button {
    background-color: #2F6FE4 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.2rem !important;
    box-shadow: 0 2px 6px rgba(47, 111, 228, 0.25) !important;
}
button[kind="primary"]:hover:not(:disabled),
button[data-testid="stBaseButton-primary"]:hover:not(:disabled),
[data-testid="stFormSubmitButton"] button:hover:not(:disabled) {
    background-color: #225BC4 !important;
}
button[kind="primary"]:disabled,
button[data-testid="stBaseButton-primary"]:disabled {
    opacity: 0.5 !important;
}

/* Pastel Repeated Pattern buttons */
.st-key-pattern_0 button,
.st-key-pattern_1 button,
.st-key-pattern_2 button,
.st-key-pattern_3 button,
.st-key-pattern_4 button {
    border: none !important;
    border-radius: 10px !important;
    color: #0B2A5B !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 0.65rem 0.9rem !important;
}
.st-key-pattern_0 button { background-color: #E3F6F8 !important; border-left: 4px solid #08A0B5 !important; }
.st-key-pattern_1 button { background-color: #EFECFF !important; border-left: 4px solid #6C63FF !important; }
.st-key-pattern_2 button { background-color: #FDEBF3 !important; border-left: 4px solid #E26FA0 !important; }
.st-key-pattern_3 button { background-color: #E8F1FF !important; border-left: 4px solid #2F6FE4 !important; }
.st-key-pattern_4 button { background-color: #FFF4E0 !important; border-left: 4px solid #F2994A !important; }
.st-key-pattern_0 button:hover,
.st-key-pattern_1 button:hover,
.st-key-pattern_2 button:hover,
.st-key-pattern_3 button:hover,
.st-key-pattern_4 button:hover {
    filter: brightness(0.97);
}
.st-key-pattern_0 button p,
.st-key-pattern_1 button p,
.st-key-pattern_2 button p,
.st-key-pattern_3 button p,
.st-key-pattern_4 button p {
    color: #0B2A5B !important;
    text-align: left !important;
    white-space: normal !important;
}

/* Try a scenario small buttons */
.st-key-dc_scenarios_card button[kind="secondary"],
.st-key-dc_scenarios_card button[data-testid="stBaseButton-secondary"] {
    background-color: #F3F7FD !important;
    border: 1px solid #E1EAF8 !important;
    border-radius: 10px !important;
    color: #0B2A5B !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 0.55rem 0.8rem !important;
    line-height: 1.35 !important;
}
.st-key-dc_scenarios_card button[kind="secondary"]:hover,
.st-key-dc_scenarios_card button[data-testid="stBaseButton-secondary"]:hover {
    background-color: #E7F0FD !important;
    border-color: #2F6FE4 !important;
}
.st-key-dc_scenarios_card button p {
    color: #0B2A5B !important;
    text-align: left !important;
    white-space: normal !important;
}

/* Ask OrgEcho quick-question buttons */
.st-key-ask_card button[kind="secondary"],
.st-key-ask_card button[data-testid="stBaseButton-secondary"] {
    background-color: #F4F7FD !important;
    border: 1px solid #DCE6F7 !important;
    border-radius: 10px !important;
    color: #0B2A5B !important;
    font-size: 0.88rem !important;
    font-weight: 500 !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 0.75rem 0.95rem !important;
    min-height: 62px !important;
}
.st-key-ask_card button[kind="secondary"]:hover,
.st-key-ask_card button[data-testid="stBaseButton-secondary"]:hover {
    background-color: #E9F1FE !important;
    border-color: #2F6FE4 !important;
}
.st-key-ask_card button p {
    color: #0B2A5B !important;
    text-align: left !important;
    white-space: normal !important;
}

/* Decision result headers & pill badges */
.oe-res-hdr {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding-bottom: 0.65rem;
    margin-bottom: 0.75rem;
    border-bottom: 1px solid #EEF3FB;
}
.oe-res-title {
    font-size: 1rem;
    font-weight: 700;
    color: #0B2A5B;
}
.oe-src-tag {
    margin-left: auto;
    font-size: 0.73rem;
    font-weight: 600;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
}
.oe-src-plain {
    background: #F1F4F9;
    color: #5C6F91;
}
.oe-src-mem {
    background: #E8F1FF;
    color: #2F6FE4;
}
.oe-pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.85rem;
}
.oe-pill {
    display: inline-block;
    padding: 0.34rem 0.85rem;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.01em;
}
.oe-pill-green { background: #E6F7EE; color: #16794C; }
.oe-pill-amber { background: #FFF4E0; color: #9A5B00; }
.oe-pill-red { background: #FEECEB; color: #B42318; }
.oe-pill-neutral { background: #EFF3FA; color: #0B2A5B; }

/* Recent-files style Evidence list */
.oe-recent-list {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
}
.oe-recent-row {
    display: flex;
    align-items: flex-start;
    gap: 0.8rem;
    background: #F8FAFE;
    border-radius: 12px;
    padding: 0.75rem 0.9rem;
}
.oe-recent-sq {
    width: 32px;
    height: 32px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.9rem;
    flex-shrink: 0;
    color: #FFFFFF;
}
.oe-recent-meta {
    flex: 1;
    min-width: 0;
}
.oe-recent-date {
    font-size: 0.75rem;
    font-weight: 700;
    color: #2F6FE4;
    margin-bottom: 0.15rem;
}
.oe-recent-text {
    font-size: 0.86rem;
    line-height: 1.45;
    color: #253B63;
}

/* Memory status progress bar */
.oe-mem-big {
    font-size: 1.35rem;
    font-weight: 700;
    color: #0B2A5B;
    margin-bottom: 0.55rem;
}
.oe-bar-track {
    width: 100%;
    height: 10px;
    border-radius: 999px;
    background: #EEF3FB;
    overflow: hidden;
    display: flex;
    margin-bottom: 0.55rem;
}
.oe-bar-fail { background: #EB5757; height: 100%; }
.oe-bar-mixed { background: #F2994A; height: 100%; }
.oe-bar-succ { background: #27AE60; height: 100%; }
.oe-bar-legend {
    display: flex;
    justify-content: space-between;
    font-size: 0.76rem;
    color: #5C6F91;
    margin-bottom: 0.45rem;
}
.oe-mem-since {
    font-size: 0.78rem;
    font-weight: 600;
    color: #2F6FE4;
}

/* Record Outcome green success card */
.oe-success-card {
    background: #E6F7EE;
    border-radius: 14px;
    padding: 16px 18px;
    color: #16794C;
    box-shadow: 0 2px 8px rgba(11, 42, 91, 0.06);
    margin-top: 0.5rem;
    font-weight: 600;
}
.oe-success-sub {
    font-size: 0.8rem;
    font-weight: 500;
    margin-top: 0.2rem;
    color: #1E6B47;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------- Load Data & Stats ----------
_decision_mtimes = tuple(
    os.path.getmtime(p) if os.path.exists(p) else 0.0
    for p in ("data/decisions.json", "data/new_joinee_decisions.json", "data/recorded_decisions.json")
)
decisions_data = get_all_decisions(_decision_mtimes)
df_decisions = pd.DataFrame(decisions_data)
total_decisions = len(df_decisions)
total_departments = int(df_decisions["department"].nunique())
min_year = df_decisions["date"].min()[:4]
years_covered = f"{min_year}–{df_decisions['date'].max()[:4]}"
success_count = int((df_decisions["result"] == "success").sum())
failure_count = int((df_decisions["result"] == "failure").sum())
mixed_count = int((df_decisions["result"] == "mixed").sum())


# ---------- Sidebar Navigation ----------
PAGES = [
    "🔍 Decision Check",
    "💬 Ask OrgEcho",
    "📝 Record Outcome",
    "📚 Decision History",
]

with st.sidebar:
    st.markdown(
        f"""
<div class="oe-sb-brand">
    <div class="oe-sb-logo">🧠</div>
    <div>
        <div class="oe-sb-name">OrgEcho</div>
        <div class="oe-sb-sub">{html.escape(COMPANY)}</div>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )
    selected_page = st.radio(
        "Navigation",
        PAGES,
        key="nav_page",
        label_visibility="collapsed",
    )
    st.markdown(
        '<div class="oe-sb-footer">Powered by Hindsight agent memory</div>',
        unsafe_allow_html=True,
    )


# ---------- Top Search-Style Bar + Departments Section (all pages) ----------
st.markdown(
    f"""
<div class="oe-topbar">
    <span class="oe-topbar-icon">🔎</span>
    <span class="oe-topbar-title">{html.escape(selected_page)}</span>
    <span class="oe-topbar-org">{html.escape(COMPANY)}</span>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown('<div class="oe-sec-title">Departments</div>', unsafe_allow_html=True)

DEPT_PALETTE = [
    ("#6C63FF", "⚙️"),
    ("#08A0B5", "💳"),
    ("#E26FA0", "🤝"),
    ("#2F6FE4", "👥"),
    ("#F2994A", "🚀"),
    ("#27AE60", "🚚"),
    ("#9B51E0", "🎧"),
    ("#EB5757", "📣"),
]
dept_counts = df_decisions["department"].value_counts()
dept_tiles = ['<div class="oe-dept-grid">']
for idx, (dept_name, count) in enumerate(dept_counts.items()):
    bg_color, icon = DEPT_PALETTE[idx % len(DEPT_PALETTE)]
    dept_tiles.append(
        f'<div class="oe-tile" style="background:{bg_color};">'
        f'  <div class="oe-tile-icon">{icon}</div>'
        f'  <div class="oe-tile-name">{html.escape(dept_name)}</div>'
        f'  <div class="oe-tile-sub">{int(count)} decisions</div>'
        f"</div>"
    )
dept_tiles.append("</div>")
st.markdown("".join(dept_tiles), unsafe_allow_html=True)


# ---------- Page 1: Decision Check ----------
if selected_page == "🔍 Decision Check":
    main_col, right_col = st.columns([0.65, 0.35], gap="large")

    with main_col:
        st.markdown('<div class="oe-sec-title">Decision Check</div>', unsafe_allow_html=True)
        with st.container(border=False, key="dc_input_card"):
            proposal = st.text_area(
                "Describe the decision you are about to make",
                key="proposal",
                height=100,
                placeholder="e.g. Switch our payroll provider to a cheaper vendor to save 25%",
            )
            c_tog, c_chk = st.columns([1, 1.5])
            with c_tog:
                memory_on = st.toggle("Memory ON (use Hindsight)", value=True, key="memory_on")
            with c_chk:
                compare = st.checkbox("Show side-by-side: without memory vs with memory", key="compare")
            check_clicked = st.button(
                "Check decision",
                type="primary",
                disabled=not proposal,
                key="check_decision_btn",
            )

        if check_clicked:
            if compare:
                left, right = st.columns(2, gap="medium")
                with left:
                    with st.spinner("Asking a stateless LLM ..."):
                        without_res = check_decision_without_memory(llm, proposal)
                    render_decision_result(
                        without_res, "Without memory", "Stateless LLM", False, "card_without_memory"
                    )
                with right:
                    with st.spinner("Recalling past decisions ..."):
                        try:
                            with get_hindsight() as hs:
                                precedents = recall_precedents(hs, proposal)
                        except Exception as e:
                            precedents = []
                            st.error(f"Recall failed: {e}")
                        else:
                            with_res = check_decision_with_memory(llm, proposal, precedents)
                            render_decision_result(
                                with_res, "With Hindsight memory", "Grounded in history", True, "card_with_memory"
                            )
                st.session_state["last_precedents"] = precedents
            elif memory_on:
                try:
                    with st.spinner("Recalling past decisions from Hindsight ..."):
                        with get_hindsight() as hs:
                            precedents = recall_precedents(hs, proposal)
                except Exception as e:
                    precedents = []
                    st.error(f"Recall failed: {e}")
                else:
                    with st.spinner("Analysing ..."):
                        with_res = check_decision_with_memory(llm, proposal, precedents)
                    render_decision_result(
                        with_res, "With Hindsight memory", "Grounded in history", True, "card_with_memory"
                    )
                st.session_state["last_precedents"] = precedents
            else:
                with st.spinner("Thinking without memory ..."):
                    without_res = check_decision_without_memory(llm, proposal)
                render_decision_result(
                    without_res, "Without memory", "Stateless LLM", False, "card_without_memory"
                )
                st.session_state["last_precedents"] = []

        if st.session_state.get("last_precedents"):
            with st.container(border=False, key="evidence_card"):
                st.markdown(
                    f'<div class="oe-card-title">🔎 Evidence recalled from memory '
                    f'({len(st.session_state["last_precedents"])} items)</div>',
                    unsafe_allow_html=True,
                )
                render_recent_evidence(st.session_state["last_precedents"])

    with right_col:
        fail_pct = round((failure_count / total_decisions) * 100, 1) if total_decisions else 0
        mixed_pct = round((mixed_count / total_decisions) * 100, 1) if total_decisions else 0
        succ_pct = max(0.0, round(100 - fail_pct - mixed_pct, 1))

        with st.container(border=False, key="dc_memory_status"):
            st.markdown('<div class="oe-card-title">Memory status</div>', unsafe_allow_html=True)
            st.markdown(
                f"""
<div class="oe-mem-big">{total_decisions} decisions remembered</div>
<div class="oe-bar-track">
    <div class="oe-bar-fail" style="width:{fail_pct}%;"></div>
    <div class="oe-bar-mixed" style="width:{mixed_pct}%;"></div>
    <div class="oe-bar-succ" style="width:{succ_pct}%;"></div>
</div>
<div class="oe-bar-legend">
    <span>🔴 {failure_count} failures</span>
    <span>🟡 {mixed_count} mixed</span>
    <span>🟢 {success_count} successes</span>
</div>
<div class="oe-mem-since">Since {html.escape(min_year)}</div>
""",
                unsafe_allow_html=True,
            )

        PATTERNS = [
            (
                "Engineers moved billing to microservices in one go and caused two outages",
                "I'm new to the engineering team. Should we move a whole service to microservices in one release?",
            ),
            (
                "Support agents couldn't explain a new feature because nobody trained them",
                "I'm new to the product team. Can we ship a feature now and train sales and support later?",
            ),
            (
                "Developers waited 23 minutes per build after moving to a cheaper CI tool",
                "I'm a new DevOps engineer. Should we move our CI pipeline to a cheaper self-hosted tool?",
            ),
            (
                "More bugs reached production after the QA team was cut",
                "I'm a new developer. Can we release with only developer-written tests and a smaller QA team?",
            ),
            (
                "Senior engineers resigned over an office rule nobody asked them about",
                "I'm a new team lead. Can I set a 5-day office rule for my engineers without asking them first?",
            ),
        ]
        with st.container(border=False, key="dc_patterns_card"):
            st.markdown('<div class="oe-card-title">What past employees faced</div>', unsafe_allow_html=True)
            for idx, (label, example_text) in enumerate(PATTERNS):
                st.button(
                    label,
                    key=f"pattern_{idx}",
                    on_click=set_proposal,
                    args=(example_text,),
                    width="stretch",
                )

        EXAMPLES = [
            "I'm new here. Can I replace our paid monitoring tool with a free open-source one?",
            "I'm new here. Is it okay to skip the pilot and release the app to all users to meet a deadline?",
            "I'm new here. How much notice should we give customers before shutting down an old app?",
            "I'm new here. Should I migrate the database all at once or one region at a time?",
            "I'm new here. Should I put my new feature behind a feature flag before releasing it?",
        ]
        with st.container(border=False, key="dc_scenarios_card"):
            st.markdown('<div class="oe-card-title">What new employees should ask</div>', unsafe_allow_html=True)
            for idx, ex in enumerate(EXAMPLES):
                st.button(
                    ex,
                    key=f"scenario_{idx}",
                    on_click=set_proposal,
                    args=(ex,),
                    width="stretch",
                )


# ---------- Page 2: Ask OrgEcho ----------
elif selected_page == "💬 Ask OrgEcho":
    st.markdown('<div class="oe-sec-title">Ask a question about the whole organisation</div>', unsafe_allow_html=True)
    quick = [
        "What mistakes did past engineering teams make that a new employee should know about?",
        "What should a new employee ask before switching to a cheaper tool?",
        "What should a new developer check before releasing a feature here?",
        "Which past decisions worked well that new employees should follow?",
    ]
    with st.container(border=False, key="ask_card"):
        st.caption("Uses Hindsight `reflect`, which reasons across every department's history.")
        r1 = st.columns(2, gap="medium")
        for i in range(2):
            r1[i].button(quick[i], key=f"q{i}", on_click=set_question, args=(quick[i],), width="stretch")
        r2 = st.columns(2, gap="medium")
        for i in range(2, 4):
            r2[i - 2].button(quick[i], key=f"q{i}", on_click=set_question, args=(quick[i],), width="stretch")

        question = st.text_input("Your question", key="question")
        ask_clicked = st.button("Ask", type="primary", disabled=not question, key="ask_btn")

    if ask_clicked:
        with st.spinner("Reflecting over organisational memory ..."):
            try:
                with get_hindsight() as hs:
                    answer = ask_org(hs, question)
            except Exception as e:
                st.error(f"Reflect failed: {e}")
            else:
                with st.container(border=False, key="ask_answer_card"):
                    st.markdown(answer)


# ---------- Page 3: Record Outcome ----------
elif selected_page == "📝 Record Outcome":
    st.markdown('<div class="oe-sec-title">Teach OrgEcho what happened</div>', unsafe_allow_html=True)
    st.caption("Every outcome you record is retained in Hindsight. The next Decision Check uses it.")
    with st.form("record"):
        c1, c2, c3 = st.columns(3)
        dept = c1.selectbox(
            "Department",
            ["Engineering", "Product", "Sales", "Marketing",
             "Finance", "HR", "Operations", "Customer Support"],
        )
        owner = c2.text_input("Decision owner", "")
        d_date = c3.date_input("Decision date", value=date.today())
        decision = st.text_area("What was decided?", height=76)
        rationale = st.text_area("Why?", height=76)
        outcome = st.text_area("What actually happened?", height=76)
        result = st.radio("Result", ["success", "mixed", "failure"], horizontal=True)
        submitted = st.form_submit_button("Save to memory", type="primary")
    if submitted:
        if not (decision and outcome):
            st.warning("Please fill in at least the decision and what happened.")
        else:
            with st.spinner("Retaining in Hindsight ..."):
                try:
                    with get_hindsight() as hs:
                        new_id = record_outcome(
                            hs, dept, owner or "Unknown", decision, rationale,
                            outcome, result, d_date.isoformat(),
                        )
                except Exception as e:
                    st.error(f"Retain failed: {e}")
                else:
                    get_all_decisions.clear()
                    st.session_state["last_recorded_id"] = new_id
                    st.rerun()

    if saved_id := st.session_state.pop("last_recorded_id", None):
        st.markdown(
            f"""
<div class="oe-success-card">
    ✓ Saved to memory - OrgEcho will use this in future checks
    <div class="oe-success-sub">Record ID: {html.escape(saved_id)}</div>
</div>
""",
            unsafe_allow_html=True,
        )


# ---------- Page 4: Decision History ----------
elif selected_page == "📚 Decision History":
    st.markdown('<div class="oe-sec-title">Decision history loaded into memory</div>', unsafe_allow_html=True)
    hist_tiles = f"""
<div class="oe-dept-grid">
    <div class="oe-tile" style="background:#2F6FE4;">
        <div class="oe-tile-icon">📁</div>
        <div class="oe-tile-name">{total_decisions}</div>
        <div class="oe-tile-sub">Decisions remembered</div>
    </div>
    <div class="oe-tile" style="background:#6C63FF;">
        <div class="oe-tile-icon">🏢</div>
        <div class="oe-tile-name">{total_departments}</div>
        <div class="oe-tile-sub">Departments</div>
    </div>
    <div class="oe-tile" style="background:#EB5757;">
        <div class="oe-tile-icon">⚠️</div>
        <div class="oe-tile-name">{failure_count}</div>
        <div class="oe-tile-sub">Failures recorded</div>
    </div>
    <div class="oe-tile" style="background:#08A0B5;">
        <div class="oe-tile-icon">📅</div>
        <div class="oe-tile-name">{html.escape(years_covered)}</div>
        <div class="oe-tile-sub">Years covered</div>
    </div>
</div>
"""
    st.markdown(hist_tiles, unsafe_allow_html=True)

    with st.container(border=False, key="history_table_card"):
        dept_filter = st.multiselect(
            "Filter by department",
            sorted(df_decisions["department"].unique()),
            key="dept_filter",
        )
        view = df_decisions[df_decisions["department"].isin(dept_filter)].copy() if dept_filter else df_decisions.copy()
        if "source" in view.columns:
            view["source"] = view["source"].apply(lambda s: "🆕 New" if s == "recorded" else "Initial")
        else:
            view["source"] = "Initial"
        view_sorted = view[["date", "source", "department", "decision", "outcome", "result"]].sort_values(
            ["date", "source"], ascending=[False, False]
        )
        styled_view = (
            view_sorted.style
            .map(style_result_cell, subset=["result"])
            .map(style_source_cell, subset=["source"])
        )
        st.dataframe(
            styled_view,
            width="stretch",
            hide_index=True,
            column_config={
                "date": st.column_config.TextColumn("Date", width="small"),
                "source": st.column_config.TextColumn("Source", width="small"),
                "department": st.column_config.TextColumn("Department", width="medium"),
                "decision": st.column_config.TextColumn("Decision", width="large"),
                "outcome": st.column_config.TextColumn("Outcome", width="large"),
                "result": st.column_config.TextColumn("Result", width="small"),
            },
        )

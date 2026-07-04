"""Recall — Streamlit second-brain powered by Cognee Cloud."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import uuid as _uuid_mod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

# Make the src/ package importable when launched from the recall/ root
sys.path.insert(0, str(Path(__file__).parent / "src"))

from recall.cognee_client import CogneeClient

# ── Page config (must be the first Streamlit call) ────────────────────────────
st.set_page_config(
    page_title="Recall",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ── Global box model ────────────────────────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; }

/* ═══════════════════════════════════════════════════════════════════════════
   DESIGN TOKENS
   ═══════════════════════════════════════════════════════════════════════════ */
:root {
    --bg:          #0A0710;
    --bg-elev:     #0D0A14;
    --surface:     #16121F;
    --surface-2:   #1E1830;
    --border:      #2A2140;
    --accent:      #8B3DFF;
    --accent-2:    #A855F7;
    --accent-glow: rgba(139, 61, 255, 0.35);
    --text:        #F5F3FA;
    --text-muted:  #9C93B0;
    --success:     #34D399;
    --danger:      #F0506E;

    /* Shared radii */
    --r-panel:  16px;   /* large panels / column cards      */
    --r-card:   12px;   /* inner cards, expanders, messages */
    --r-input:  10px;   /* inputs, selects, buttons         */
    --r-pill:   999px;  /* session badge, fully rounded     */
}

/* ═══════════════════════════════════════════════════════════════════════════
   TYPOGRAPHY
   ═══════════════════════════════════════════════════════════════════════════ */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   APP BACKGROUND
   ═══════════════════════════════════════════════════════════════════════════ */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background-color: var(--bg) !important;
}

/* Hero radial violet glow — fixed behind everything (z-index: -1) */
[data-testid="stMain"]::before {
    content: '';
    position: fixed;
    top: -300px;
    left: 50%;
    transform: translateX(-50%);
    width: 1000px;
    height: 600px;
    background: radial-gradient(ellipse at center,
        rgba(139, 61, 255, 0.09) 0%,
        transparent 68%);
    pointer-events: none;
    z-index: -1;   /* behind all card borders */
}

/* Main content container — generous top gap so column headings are never
   clipped by the toolbar or the panel-card top edge */
.block-container {
    padding-top: 3.5rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    max-width: 100% !important;
    overflow: visible !important;   /* never clip heading ascenders */
}

/* ═══════════════════════════════════════════════════════════════════════════
   SIDEBAR
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, var(--bg-elev) 0%, var(--surface) 100%) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] li,
[data-testid="stSidebar"] div,
[data-testid="stSidebar"] label {
    color: var(--text-muted) !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4 {
    color: var(--text) !important;
}
[data-testid="stSidebar"] h2 {
    text-shadow: 0 0 28px rgba(139, 61, 255, 0.50);
}

/* ── Sidebar sub-panel cards ─────────────────────────────────────────────
   Each logical group (session, dataset, remember, forget) gets a card.
   We target the stSidebar stVerticalBlock to wrap evenly. */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlock"] {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-panel) !important;
    padding: 14px 16px !important;
    margin-bottom: 12px !important;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.30) !important;
}

/* Remove stray underlines/borders from markdown headings inside sidebar.
   The artifact is a border-bottom that can appear on the element itself,
   its ::after pseudo-element, or the stMarkdownContainer / stHeadingWithActionElements
   wrapper that Streamlit renders around every markdown heading. */
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4 {
    border-bottom: none !important;
    border-top: none !important;
    padding-bottom: 0 !important;
    margin-bottom: 4px !important;
}
/* Kill ::after / ::before pseudo-elements that some themes render as rule lines */
[data-testid="stSidebar"] h2::after,
[data-testid="stSidebar"] h3::after,
[data-testid="stSidebar"] h4::after,
[data-testid="stSidebar"] h2::before,
[data-testid="stSidebar"] h3::before,
[data-testid="stSidebar"] h4::before {
    display: none !important;
    content: none !important;
}
/* Kill border on Streamlit's heading wrapper elements */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    border-bottom: none !important;
    border-top: none !important;
}
[data-testid="stSidebar"] [data-testid="stHeadingWithActionElements"],
[data-testid="stSidebar"] [data-testid="StyledLinkIconContainer"] {
    border-bottom: none !important;
    text-decoration: none !important;
}

/* Section dividers: deliberate 1px rule, not accidental underline */
[data-testid="stSidebar"] hr {
    border: none !important;
    border-top: 1px solid var(--border) !important;
    margin: 16px 0 !important;
}

/* Sidebar section label (PANEL-LABEL class) */
.panel-label {
    font-size: 0.65rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.10em;
    color: var(--text-muted);
    margin-bottom: 8px;
    /* no border-bottom — heading only, not a divider */
    border-bottom: none !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   MAIN COLUMN PANEL CARDS
   Only the two outer columns (Recall | Graph) get card treatment.
   Uses strict child combinators (>) all the way from .block-container so
   inner sub-columns (title_c/mode_c, gh_col/gr_col, ds_hdr_col/ds_ref_col)
   are NOT matched and remain transparent inside their parent card.
   Two variants cover Streamlit's optional extra wrapper div.
   ═══════════════════════════════════════════════════════════════════════════ */
.block-container > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"],
.block-container > div > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"] {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-panel) !important;
    padding: 20px 22px !important;
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.40) !important;
    position: relative;
    z-index: 1;
    overflow: visible !important;
}

/* Explicit reset: inner sub-columns must be transparent, no border/padding.
   Belt-and-suspenders guard against any other selector accidentally re-applying
   card treatment to stVerticalBlock elements inside a card column. */
.block-container > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"] [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"],
.block-container > div > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"] [data-testid="stHorizontalBlock"] > [data-testid="stVerticalBlock"] {
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 0 !important;
    box-shadow: none !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   INPUTS  (text input, textarea)
   ═══════════════════════════════════════════════════════════════════════════ */
.stTextInput input,
.stTextArea textarea {
    background: var(--bg-elev) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-input) !important;
    color: var(--text) !important;
    caret-color: var(--accent) !important;
    transition: border-color 0.15s, box-shadow 0.15s;
}
.stTextInput input:focus,
.stTextArea textarea:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px var(--accent-glow) !important;
    outline: none !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   SELECTBOX
   ═══════════════════════════════════════════════════════════════════════════ */
[data-baseweb="select"] > div:first-child {
    background: var(--bg-elev) !important;
    border-color: var(--border) !important;
    border-radius: var(--r-input) !important;
    color: var(--text) !important;
}
[data-baseweb="select"]:focus-within > div:first-child {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px var(--accent-glow) !important;
}
[data-baseweb="popover"] [data-baseweb="menu"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-card) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   BUTTONS  — no-wrap at EVERY layer: wrapper, <button>, inner <p>/<span>
   Streamlit renders label text inside a <p> inside the <button> element;
   if white-space is only on the outer wrapper the inner <p> still wraps.
   ═══════════════════════════════════════════════════════════════════════════ */
/* Layer 1: the <button> element and data-testid wrappers */
[data-testid="baseButton-primary"],
[data-testid="baseButton-secondary"],
.stButton button,
.stButton > button {
    white-space: nowrap !important;
    min-width: 80px !important;
    padding-left: 16px !important;
    padding-right: 16px !important;
    border-radius: var(--r-input) !important;
    transition: opacity 0.15s, border-color 0.15s, color 0.15s, box-shadow 0.15s !important;
}
/* Layer 2: the inner <p> (Streamlit wraps label text in a <p> block) */
.stButton button p,
[data-testid="baseButton-primary"] p,
[data-testid="baseButton-secondary"] p {
    white-space: nowrap !important;
    margin: 0 !important;       /* block margins can force artificial line breaks */
    line-height: 1.25 !important;
}

/* Primary (action) */
[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%) !important;
    color: #fff !important;
    border: none !important;
    font-weight: 600 !important;
    box-shadow: 0 2px 10px var(--accent-glow) !important;
}
[data-testid="baseButton-primary"]:hover {
    opacity: 0.88 !important;
    box-shadow: 0 4px 22px var(--accent-glow) !important;
}
[data-testid="baseButton-primary"]:disabled {
    opacity: 0.32 !important;
}

/* Secondary / ghost */
[data-testid="baseButton-secondary"] {
    background: transparent !important;
    border: 1px solid var(--border) !important;
    color: var(--text-muted) !important;
}
[data-testid="baseButton-secondary"]:hover {
    border-color: var(--accent) !important;
    color: var(--text) !important;
    box-shadow: 0 0 0 1px var(--accent-glow) !important;
}
[data-testid="baseButton-secondary"]:disabled {
    opacity: 0.32 !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   CHAT MESSAGES  — inner cards inside the Recall panel (surface-2 so they
   lift off the surface background without merging with it)
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stChatMessage"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-card) !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.30) !important;
    margin-bottom: 10px !important;
}
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li {
    color: var(--text) !important;
}
[data-testid="stChatMessage"] code {
    background: var(--bg-elev) !important;
    color: var(--accent-2) !important;
    border-radius: 4px !important;
    padding: 1px 5px !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   SCROLLABLE CHAT CONTAINER  — wraps all the messages
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--bg-elev) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-panel) !important;
    /* no extra shadow — it's inside a panel card */
}

/* ═══════════════════════════════════════════════════════════════════════════
   AGRAPH / IFRAME CONTAINMENT
   The agraph component renders into an <iframe>. Without constraints the
   iframe width ignores the card boundary. Force it to stay within the card.
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stIFrame"] {
    max-width: 100% !important;
    width: 100% !important;
    overflow: hidden !important;
    border-radius: var(--r-card) !important;
}
[data-testid="stIFrame"] > iframe {
    max-width: 100% !important;
    width: 100% !important;
    display: block !important;   /* remove inline baseline gap */
}

/* ═══════════════════════════════════════════════════════════════════════════
   SELECTBOX / INPUT MIN-WIDTH RESET
   Prevent the search-mode selectbox inside the mode_c sub-column from
   expanding wider than its column, which would push it outside the card.
   ═══════════════════════════════════════════════════════════════════════════ */
.stSelectbox,
[data-baseweb="select"] {
    min-width: 0 !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   SIDEBAR BUTTONS IN NARROW COLUMNS
   The ↻ dataset-refresh button lives in a ratio-1 column ([5,1] split).
   Without this it overflows its column because buttons carry a large
   default min-width. Let sidebar sub-column buttons shrink to fit.
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton button {
    min-width: unset !important;
    width: 100% !important;
    padding-left: 6px !important;
    padding-right: 6px !important;
}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton button p {
    white-space: nowrap !important;
    margin: 0 !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   EXPANDERS  (show memory used, danger zone, etc.)
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stExpander"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-card) !important;
    margin-top: 6px !important;
}
[data-testid="stExpander"] summary {
    border-radius: var(--r-card) !important;
    padding: 10px 14px !important;
}
[data-testid="stExpander"] summary span {
    color: var(--text-muted) !important;
}
[data-testid="stExpander"] summary:hover span {
    color: var(--text) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   TABS  — spacing, active underline, margin below row
   ═══════════════════════════════════════════════════════════════════════════ */
[data-baseweb="tab-list"] {
    background: transparent !important;
    border-bottom: 1px solid var(--border) !important;
    padding: 0 2px;
    gap: 8px;                    /* gap between tab labels */
    margin-bottom: 14px !important;  /* space below tab row before graph */
}
[data-baseweb="tab"] {
    background: transparent !important;
    color: var(--text-muted) !important;
    border-bottom: 2px solid transparent !important;
    padding-bottom: 8px !important;  /* breathing room above underline */
    transition: color 0.15s;
}
[data-baseweb="tab"]:hover {
    color: var(--text) !important;
}
[aria-selected="true"][data-baseweb="tab"] {
    color: var(--accent) !important;
    border-bottom: 2px solid var(--accent) !important;
    background: transparent !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   STATUS WIDGET  (staged ingest progress bars)
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stStatusWidget"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-card) !important;
    color: var(--text) !important;
    margin-top: 8px !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   ALERT / INFO / ERROR
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stAlertContainer"] {
    background: var(--surface-2) !important;
    border-radius: var(--r-card) !important;
    border-left-color: var(--accent) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   TOAST
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stToast"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-card) !important;
    color: var(--text) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   CHECKBOX
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stCheckbox"] span {
    color: var(--text-muted) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   FILE UPLOADER
   ═══════════════════════════════════════════════════════════════════════════ */
[data-testid="stFileUploaderDropzone"] {
    background: var(--surface-2) !important;
    border: 1px dashed var(--border) !important;
    border-radius: var(--r-input) !important;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 1px var(--accent-glow) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   CAPTIONS / MUTED TEXT
   ═══════════════════════════════════════════════════════════════════════════ */
.stCaption p,
[data-testid="stCaptionContainer"] p {
    color: var(--text-muted) !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   DIVIDERS  — remove accidental browser default; deliberate only via <hr>
   ═══════════════════════════════════════════════════════════════════════════ */
hr {
    border: none !important;
    border-top: 1px solid var(--border) !important;
    margin: 16px 0 !important;
}

/* ═══════════════════════════════════════════════════════════════════════════
   SCROLLBAR
   ═══════════════════════════════════════════════════════════════════════════ */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--accent); }

/* ═══════════════════════════════════════════════════════════════════════════
   CUSTOM UTILITY CLASSES  (injected via st.markdown HTML strings)
   ═══════════════════════════════════════════════════════════════════════════ */

/* Session badge — fully rounded pill */
.session-badge {
    display: inline-block;
    background: linear-gradient(135deg,
        rgba(139, 61, 255, 0.22) 0%,
        rgba(168, 85, 247, 0.15) 100%);
    border: 1px solid rgba(139, 61, 255, 0.45);
    color: var(--accent-2) !important;
    padding: 3px 14px;
    border-radius: var(--r-pill);
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.03em;
    word-break: break-all;
    white-space: nowrap;
}

/* Section label (uppercase eyebrow above each sidebar group) */
.panel-label {
    font-size: 0.65rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.10em;
    color: var(--text-muted);
    margin-bottom: 8px;
    border-bottom: none !important;
}

/* Column section headers */
.col-header {
    font-size: 1.2rem;
    font-weight: 700;
    line-height: 1.5;     /* prevent ascender clipping on tight containers */
    color: var(--text);
    margin-top: 2px;      /* small top buffer inside the card */
    margin-bottom: 2px;
    overflow: visible;
}
.col-subhead {
    font-size: 0.8rem;
    color: var(--text-muted);
    margin-top: 0;
    margin-bottom: 12px;  /* space between header row and chat card */
}

/* Graph legend dots */
.fw-dot {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    margin-right: 4px;
    vertical-align: middle;
}

/* Danger zone text */
.danger-note {
    color: var(--danger) !important;
    font-size: 0.78rem;
}
</style>
"""
st.markdown(_CSS, unsafe_allow_html=True)


# ── Client singleton ──────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="Connecting to Cognee Cloud...")
def _get_client() -> CogneeClient | None:
    try:
        return CogneeClient()
    except EnvironmentError as exc:
        st.error(f"Environment error: {exc}")
        return None
    except Exception as exc:
        st.error(f"Could not initialise Cognee client: {exc}")
        return None


# ── Session-state helpers ─────────────────────────────────────────────────────
def _init_state() -> None:
    defaults: dict[str, Any] = {
        "active_session_id": "session-1",
        "active_dataset": None,
        "search_mode": "GRAPH_COMPLETION",
        "chat_histories": {},   # {session_id: [msg_dict, ...]}
        "datasets_cache": None,
        "graph_cache": {},      # {"{dataset}_{version}": graph_dict}
        "html_cache": {},       # {"{dataset}_{version}": html_str}
        "graph_version": 0,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _chat_history(session_id: str) -> list[dict]:
    if session_id not in st.session_state.chat_histories:
        st.session_state.chat_histories[session_id] = []
    return st.session_state.chat_histories[session_id]


def _load_datasets(client: CogneeClient, force: bool = False) -> list[dict]:
    if st.session_state.datasets_cache is None or force:
        try:
            st.session_state.datasets_cache = client.list_datasets()
        except Exception as exc:
            st.error(f"Could not load datasets: {exc}")
            st.session_state.datasets_cache = []
    return st.session_state.datasets_cache or []


# ── Formatting helpers ────────────────────────────────────────────────────────
def _relative_date(dt_str: str | None) -> str:
    if not dt_str:
        return "?"
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        days = (datetime.now(timezone.utc) - dt).days
        if days == 0:
            return "today"
        if days == 1:
            return "yesterday"
        if days < 7:
            return f"{days}d ago"
        if days < 30:
            return f"{days // 7}w ago"
        return f"{days // 30}mo ago"
    except Exception:
        return dt_str[:10] if len(dt_str) >= 10 else dt_str


def _node_color(props: Any) -> str:
    """Map feedback_weight [0–1] to a palette color: muted violet-grey -> accent -> magenta."""
    try:
        fw = float(props.get("feedback_weight", 0.5)) if isinstance(props, dict) else 0.5
    except (TypeError, ValueError):
        fw = 0.5
    fw = max(0.0, min(1.0, fw))
    if fw < 0.4:
        return "#4A3F6B"   # muted violet-grey — low usage
    if fw < 0.65:
        return "#8B3DFF"   # accent violet      — normal
    return "#E879F9"       # bright magenta     — highly rated


def _node_size(props: Any) -> int:
    try:
        fw = float(props.get("feedback_weight", 0.5)) if isinstance(props, dict) else 0.5
    except (TypeError, ValueError):
        fw = 0.5
    return int(12 + max(0.0, min(1.0, fw)) * 20)


# ── Answer display sanitiser ──────────────────────────────────────────────────
def _sanitize_answer(text: str) -> str:
    """
    Prepare a Cognee answer string for st.markdown().

    1. Escapes bare '$' as '\\$' so dollar amounts like "$2,400" don't trigger
       Streamlit's LaTeX parser (which would render them as italics or raw TeX).
    2. Protects valid **bold** and *italic* spans, then escapes any remaining
       lone '*' that would produce unintended emphasis or stray bullets, then
       restores the protected spans.  Leading "* item" list bullets are also
       preserved so structured answers keep their formatting.
    """
    # 1. Dollar signs — unconditional: graph RAG answers never contain LaTeX.
    text = text.replace("$", r"\$")

    # 2. Stray asterisks — protect valid emphasis, escape the rest.
    #    \x00 cannot appear in JSON-decoded strings, so it's a safe sentinel.
    saved: list[str] = []

    def _save(m: re.Match) -> str:  # type: ignore[type-arg]
        saved.append(m.group(0))
        return f"\x00{len(saved) - 1}\x00"

    # Protect **bold** (non-space-adjacent boundaries, within a single line)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", _save, text)
    # Protect *italic* (not adjacent to another *, same boundary rules)
    text = re.sub(r"(?<!\*)\*(?=\S)(?!\*)(.+?)(?<=\S)(?<!\*)\*(?!\*)", _save, text)
    # Escape all remaining bare *
    text = text.replace("*", r"\*")
    # Restore markdown list bullets: leading "  \* item" → "  * item"
    text = re.sub(r"^([ \t]*)\\\*( )", r"\1*\2", text, flags=re.MULTILINE)
    # Restore protected bold / italic spans
    for i, span in enumerate(saved):
        text = text.replace(f"\x00{i}\x00", span)

    return text


# ── Graph data fetching ───────────────────────────────────────────────────────
def _fetch_graph(client: CogneeClient, dataset: str | None) -> dict:
    if not dataset:
        return {}
    key = f"{dataset}_{st.session_state.graph_version}"
    if key not in st.session_state.graph_cache:
        try:
            result = client.visualize([dataset])
            st.session_state.graph_cache[key] = result.get(dataset, {})
        except Exception as exc:
            st.session_state.graph_cache[key] = {"error": str(exc)}
    return st.session_state.graph_cache.get(key, {})


def _fetch_html(client: CogneeClient, dataset: str | None) -> str:
    if not dataset:
        return ""
    key = f"{dataset}_{st.session_state.graph_version}"
    if key not in st.session_state.html_cache:
        try:
            st.session_state.html_cache[key] = client.visualize_html(dataset)
        except Exception as exc:
            st.session_state.html_cache[key] = f"<p style='color:red'>Error: {exc}</p>"
    return st.session_state.html_cache.get(key, "")


# ── App entry point ───────────────────────────────────────────────────────────
def main() -> None:
    client = _get_client()
    if client is None:
        st.info(
            "Add `COGNEE_API_KEY`, `COGNEE_BASE_URL`, and `COGNEE_TENANT_ID` "
            "to a `.env` file in this directory, then restart."
        )
        st.stop()

    _init_state()

    datasets = _load_datasets(client)

    # Seed active_dataset from list on first load
    if not st.session_state.active_dataset and datasets:
        st.session_state.active_dataset = datasets[0]["name"]

    active_session: str = st.session_state.active_session_id
    active_dataset: str | None = st.session_state.active_dataset
    search_mode: str = st.session_state.search_mode

    # ── Process chat submission before rendering (so history is current) ───
    if prompt := st.chat_input("Ask your second brain...", key="recall_chat"):
        history = _chat_history(active_session)
        history.append({"role": "user", "content": prompt})

        if not active_dataset:
            history.append({
                "role": "assistant",
                "content": "No dataset selected. Choose or create one in the sidebar first.",
                "results": [],
                "rated": False,
            })
        else:
            with st.spinner(f"Searching '{active_dataset}' with {search_mode}..."):
                try:
                    result = client.search(
                        prompt,
                        search_type=search_mode,
                        datasets=[active_dataset],
                        save_interaction=True,
                        session_id=active_session,
                    )
                    answer = result.get("answer") or "No results found for that query."
                    history.append({
                        "role": "assistant",
                        "content": answer,
                        "results": result.get("results", []),
                        "rated": False,
                    })
                except Exception as exc:
                    history.append({
                        "role": "assistant",
                        "content": f"Search failed: {exc}",
                        "results": [],
                        "rated": False,
                    })

    # ── SIDEBAR ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## 🧠 Recall")
        st.markdown(
            "<p style='color:#64748b;margin-top:-0.6rem;font-size:0.85rem;'>"
            "A second brain that never forgets</p>",
            unsafe_allow_html=True,
        )
        st.divider()

        # Session control
        st.markdown("<p class='panel-label'>Session</p>", unsafe_allow_html=True)
        typed_session = st.text_input(
            "session_id",
            value=active_session,
            label_visibility="collapsed",
            placeholder="session-1",
            key="session_text_input",
        )
        if typed_session and typed_session != active_session:
            st.session_state.active_session_id = typed_session
            active_session = typed_session
            st.rerun()

        badge_col, btn_col = st.columns([3, 2])
        with badge_col:
            st.markdown(
                f"<span class='session-badge'>{active_session}</span>",
                unsafe_allow_html=True,
            )
        with btn_col:
            if st.button("New session", use_container_width=True, key="new_session_btn", type="primary"):
                new_id = f"session-{_uuid_mod.uuid4().hex[:6]}"
                st.session_state.active_session_id = new_id
                st.rerun()

        st.divider()

        # Dataset selector
        ds_hdr_col, ds_ref_col = st.columns([5, 1])
        with ds_hdr_col:
            st.markdown("<p class='panel-label'>Dataset</p>", unsafe_allow_html=True)
        with ds_ref_col:
            if st.button("↻", help="Refresh dataset list", key="refresh_ds_btn"):
                _load_datasets(client, force=True)
                st.rerun()

        if datasets:
            ds_names = [ds["name"] for ds in datasets]
            ds_labels = [
                f"{ds['name']}  ({_relative_date(ds.get('createdAt'))})"
                for ds in datasets
            ]
            cur_idx = ds_names.index(active_dataset) if active_dataset in ds_names else 0
            chosen_label = st.selectbox(
                "dataset",
                options=ds_labels,
                index=cur_idx,
                label_visibility="collapsed",
                key="dataset_select",
            )
            chosen_name = ds_names[ds_labels.index(chosen_label)]
            if chosen_name != active_dataset:
                st.session_state.active_dataset = chosen_name
                active_dataset = chosen_name
                st.rerun()
        else:
            st.caption("No datasets yet — ingest text below to create one.")

        st.divider()

        # Ingest: raw text
        st.markdown("<p class='panel-label'>Remember</p>", unsafe_allow_html=True)
        ingest_text = st.text_area(
            "text_to_remember",
            height=110,
            placeholder="Paste text, facts, or notes here...",
            label_visibility="collapsed",
            key="ingest_textarea",
        )
        remember_disabled = not (active_dataset and ingest_text.strip())
        if st.button(
            "Remember",
            use_container_width=True,
            disabled=remember_disabled,
            key="remember_text_btn",
            type="primary",
        ):
            with st.status("Remembering...", expanded=True) as status:
                try:
                    st.write("Stage 1/2 — adding to dataset...")
                    add_result = client.add_text(ingest_text.strip(), active_dataset)
                    di_list = add_result.get("data_ingestion_info") or []
                    data_id = next(
                        (e.get("data_id") for e in di_list if e and e.get("data_id")),
                        add_result.get("dataset_id", "ok"),
                    )
                    st.write(f"Added — data_id: {data_id}")

                    st.write("Stage 2/2 — building knowledge graph...")
                    client.cognify([active_dataset])

                    status.update(label="Memory updated!", state="complete")
                    st.toast("Remembered!", icon="🧠")
                    _load_datasets(client, force=True)
                    st.session_state.graph_version += 1
                except Exception as exc:
                    status.update(label="Failed", state="error")
                    st.error(f"Ingest error: {exc}")

        # Ingest: file upload
        uploaded = st.file_uploader(
            "or upload a file",
            type=["txt", "md", "pdf"],
            label_visibility="collapsed",
            key="file_uploader",
        )
        if uploaded is not None:
            file_btn_disabled = not active_dataset
            if st.button(
                f"Remember \"{uploaded.name}\"",
                use_container_width=True,
                disabled=file_btn_disabled,
                key="remember_file_btn",
                type="primary",
            ):
                suffix = Path(uploaded.name).suffix or ".txt"
                tmp_path: str | None = None
                try:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                        tmp.write(uploaded.read())
                        tmp_path = tmp.name

                    with st.status(f"Remembering '{uploaded.name}'...", expanded=True) as fstatus:
                        st.write("Stage 1/2 — uploading file...")
                        client.add_file(tmp_path, active_dataset)
                        st.write("Stage 2/2 — building knowledge graph...")
                        client.cognify([active_dataset])
                        fstatus.update(label="File remembered!", state="complete")
                        st.toast(f"Remembered '{uploaded.name}'!", icon="🧠")
                        st.session_state.graph_version += 1
                except Exception as exc:
                    st.error(f"File ingest error: {exc}")
                finally:
                    if tmp_path:
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass

        st.divider()

        # Forget panel
        with st.expander("Danger zone: forget datasets"):
            st.markdown(
                "<p class='danger-note'>Deletion is permanent and cannot be undone.</p>",
                unsafe_allow_html=True,
            )
            if not datasets:
                st.caption("No datasets to delete.")
            for ds in datasets:
                ds_name = ds["name"]
                c_name, c_check, c_btn = st.columns([3, 2, 2])
                with c_name:
                    st.markdown(
                        f"<span style='font-size:0.82rem;'>{ds_name}</span>",
                        unsafe_allow_html=True,
                    )
                with c_check:
                    confirmed = st.checkbox(
                        "confirm",
                        key=f"confirm_{ds['id']}",
                        label_visibility="collapsed",
                        help=f"Tick to unlock deletion of '{ds_name}'",
                    )
                with c_btn:
                    if st.button(
                        "Forget",
                        key=f"forget_{ds['id']}",
                        disabled=not confirmed,
                        type="secondary",
                    ):
                        try:
                            client.delete_dataset(ds_name)
                            st.toast(f"Deleted '{ds_name}'", icon="🗑️")
                            if active_dataset == ds_name:
                                st.session_state.active_dataset = None
                            _load_datasets(client, force=True)
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Delete failed: {exc}")

    # ── MAIN COLUMNS ──────────────────────────────────────────────────────────
    left_col, right_col = st.columns([55, 45])

    # ── LEFT: Recall chat ─────────────────────────────────────────────────────
    with left_col:
        title_c, mode_c = st.columns([3, 2])
        with title_c:
            st.markdown("<p class='col-header'>Recall</p>", unsafe_allow_html=True)
            if active_dataset:
                st.markdown(
                    f"<p class='col-subhead'>searching <b>{active_dataset}</b> "
                    f"&nbsp;·&nbsp; session <code>{active_session}</code></p>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    "<p class='col-subhead'>Select a dataset in the sidebar to begin.</p>",
                    unsafe_allow_html=True,
                )
        with mode_c:
            _modes = ["GRAPH_COMPLETION", "RAG_COMPLETION", "CHUNKS"]
            chosen_mode = st.selectbox(
                "Search mode",
                options=_modes,
                index=_modes.index(search_mode),
                key="search_mode_select",
                help=(
                    "GRAPH_COMPLETION: knowledge-graph reasoning. "
                    "RAG_COMPLETION: vector retrieval + LLM. "
                    "CHUNKS: raw text chunks only."
                ),
            )
            if chosen_mode != search_mode:
                st.session_state.search_mode = chosen_mode
                search_mode = chosen_mode

        # Chat message history
        history = _chat_history(active_session)
        chat_box = st.container(height=530)
        with chat_box:
            if not history:
                st.markdown(
                    "<div style='text-align:center;color:#9C93B0;padding:4rem 0 2rem;'>"
                    "<div style='font-size:2.5rem;filter:drop-shadow(0 0 18px rgba(139,61,255,0.55));'>🧠</div>"
                    "<p style='margin-top:0.5rem;'>Ask anything — Recall searches your graph memory.</p>"
                    "</div>",
                    unsafe_allow_html=True,
                )
            for i, msg in enumerate(history):
                with st.chat_message(msg["role"]):
                    if msg["role"] == "assistant":
                        st.markdown(_sanitize_answer(msg["content"]))
                    else:
                        st.markdown(msg["content"])

                    if msg["role"] == "assistant":
                        raw = msg.get("results", [])
                        if raw:
                            with st.expander("Show what memory was used"):
                                for item in raw:
                                    if isinstance(item, dict) and "search_result" in item:
                                        for s in item["search_result"]:
                                            st.markdown(f"- {s}")
                                    else:
                                        st.json(item)

                        # Feedback buttons — disabled after one click per message
                        rated = msg.get("rated", False)
                        if not rated:
                            fb1, fb2, _spacer = st.columns([1, 1, 10])
                            with fb1:
                                if st.button(
                                    "👍",
                                    key=f"up_{active_session}_{i}",
                                    help="This answer was helpful",
                                ):
                                    try:
                                        client.record_feedback_for_answer("up")
                                        history[i]["rated"] = True
                                        st.toast("Thanks! Graph weights updated.", icon="👍")
                                        st.session_state.graph_version += 1
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"Feedback error: {exc}")
                            with fb2:
                                if st.button(
                                    "👎",
                                    key=f"down_{active_session}_{i}",
                                    help="This answer was not helpful",
                                ):
                                    try:
                                        client.record_feedback_for_answer("down")
                                        history[i]["rated"] = True
                                        st.toast("Noted. We'll improve.", icon="👎")
                                        st.session_state.graph_version += 1
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"Feedback error: {exc}")
                        else:
                            st.caption("Rated ✓")

    # ── RIGHT: The Graph ──────────────────────────────────────────────────────
    with right_col:
        gh_col, gr_col = st.columns([5, 1])
        with gh_col:
            st.markdown("<p class='col-header'>The Graph</p>", unsafe_allow_html=True)
            if active_dataset:
                st.markdown(
                    f"<p class='col-subhead'><b>{active_dataset}</b></p>",
                    unsafe_allow_html=True,
                )
        with gr_col:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Refresh", key="graph_refresh_btn", use_container_width=True):
                st.session_state.graph_version += 1
                st.rerun()

        tab_interactive, tab_rich = st.tabs(["Interactive", "Rich (D3)"])

        # ── Tab 1: streamlit-agraph ───────────────────────────────────────────
        with tab_interactive:
            if not active_dataset:
                st.info("Select a dataset in the sidebar to view its graph.")
            else:
                graph_data = _fetch_graph(client, active_dataset)

                if "error" in graph_data:
                    st.error(f"Graph load error: {graph_data['error']}")
                elif not graph_data or not graph_data.get("nodes"):
                    st.info(
                        "No graph data yet. Ingest text and cognify the dataset "
                        "to see the knowledge graph here."
                    )
                    st.markdown(
                        "<div style='text-align:center;font-size:3rem;color:#9C93B0;padding:1.5rem 0;'>"
                        "🕸️</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    from streamlit_agraph import agraph, Node, Edge, Config

                    nodes_raw = graph_data.get("nodes", [])
                    edges_raw = graph_data.get("edges", [])

                    ag_nodes: list[Node] = []
                    for n in nodes_raw:
                        props = n.get("properties", {})
                        lbl = n.get("label") or n.get("id") or "?"
                        # Strip generated UUID suffixes (e.g. "Entity_abc123")
                        if "_" in lbl and len(lbl) > 24:
                            lbl = lbl.rsplit("_", 1)[0]
                        fw = float(props.get("feedback_weight", 0.5)) if isinstance(props, dict) else 0.5
                        imp = float(props.get("importance_weight", 0.5)) if isinstance(props, dict) else 0.5
                        ag_nodes.append(
                            Node(
                                id=n["id"],
                                label=lbl[:28],
                                size=_node_size(props),
                                color=_node_color(props),
                                title=(
                                    f"type: {n.get('type', '?')}\n"
                                    f"feedback_weight: {fw:.2f}\n"
                                    f"importance: {imp:.2f}"
                                ),
                            )
                        )

                    ag_edges: list[Edge] = []
                    for e in edges_raw:
                        ag_edges.append(
                            Edge(
                                source=e["source"],
                                target=e["target"],
                                label=e.get("label", ""),
                            )
                        )

                    config = Config(
                        width=500,
                        height=500,
                        directed=True,
                        physics=True,
                        hierarchical=False,
                        nodeHighlightBehavior=True,
                        highlightColor="#E879F9",
                        collapsible=False,
                        node={"font": {"color": "#F5F3FA", "size": 13}},
                        edge={
                            "color": {"color": "#2A2140", "highlight": "#8B3DFF"},
                            "font": {"color": "#9C93B0", "size": 11},
                            "smooth": {"type": "curvedCW", "roundness": 0.15},
                        },
                    )
                    agraph(nodes=ag_nodes, edges=ag_edges, config=config)

                    st.markdown(
                        "<p style='font-size:0.72rem;color:#9C93B0;margin-top:0.25rem;'>"
                        "<span class='fw-dot' style='background:#4A3F6B'></span>low &nbsp;"
                        "<span class='fw-dot' style='background:#8B3DFF'></span>normal &nbsp;"
                        "<span class='fw-dot' style='background:#E879F9'></span>highly rated "
                        "&#8212; size + colour reflect <b>feedback_weight</b>; rate answers 👍 to grow it."
                        "</p>",
                        unsafe_allow_html=True,
                    )

        # ── Tab 2: D3 HTML embed ──────────────────────────────────────────────
        with tab_rich:
            if not active_dataset:
                st.info("Select a dataset to view the D3 visualization.")
            else:
                with st.spinner("Loading D3 visualization..."):
                    html_content = _fetch_html(client, active_dataset)

                if html_content and not html_content.startswith("<p style='color:red"):
                    components.html(html_content, height=600, scrolling=True)
                elif html_content.startswith("<p style='color:red"):
                    st.error(html_content.replace("<p style='color:red'>", "").replace("</p>", ""))
                else:
                    st.info("No visualization available. Ingest and cognify some data first.")


main()

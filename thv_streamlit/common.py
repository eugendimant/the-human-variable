import os
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION').read_text().strip()
FORMAT_NAME = {'choice': 'Pick one', 'causal': 'Find the cause', 'multi': 'Pick two', 'estimate': 'Estimate', 'forecast': 'Forecast',
               'rank': 'Rank', 'allocate': 'Allocate', 'delegate': 'Delegate'}

def secret(name: str, default: str = '') -> str:
    try:
        v = st.secrets.get(name)
        if v: return str(v)
    except Exception:
        pass
    return os.environ.get(name, default)

@st.cache_resource
def store():
    for k in ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'THV_INSTRUCTOR_PASSCODE', 'GEMINI_RPM', 'GEMINI_RPD', 'TUTOR_PER_CLIENT_DAY', 'GEMINI_MODELS'):
        v = secret(k)
        if v: os.environ.setdefault(k, v)
    from server.classroom import Store
    d = Path(secret('THV_DATA_DIR', str(ROOT / 'server' / 'data'))); d.mkdir(parents=True, exist_ok=True)
    return Store(d / 'classroom.sqlite3')

@st.cache_resource
def tutor():
    store()  # copies secrets into the environment first
    from server.tutor import Tutor
    d = Path(secret('THV_DATA_DIR', str(ROOT / 'server' / 'data')))
    return Tutor(str(d / 'tutor_cache.sqlite3'))

STYLE = """<style>
html, body, [class*="css"], .stMarkdown, .stButton button, input, textarea { font-family: 'Schibsted Grotesk', ui-sans-serif, system-ui, sans-serif; }
.stApp { background: #eceff3; color: #14203a; }
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], footer { display: none !important; }   /* one top bar only: ours (owner, 2026-11-30) */
h1 { font-weight: 800; letter-spacing: -0.035em; }
.stMarkdown p { font-size: 17px; line-height: 1.5; }
.stButton button, .stFormSubmitButton button, .stDownloadButton button { border-radius: 999px; border: 1.5px solid #14203a; background: #fff; color: #14203a; font-weight: 700; padding: .45rem 1.1rem; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] { background: #14203a; color: #fff; }
.stButton button:hover { border-color: #2f54eb; color: #2f54eb; }
.stButton button[kind="primary"]:hover, .stFormSubmitButton button:hover { background: #1f3cc2; border-color: #1f3cc2; color: #fff; }   /* white on blue keeps 6:1 (audit 34) */
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stSidebarNav"] { display: none !important; }   /* no menu of internal pages: students use the links above, the instructor page asks for its passcode (owner, 2026-11-18) */
.thv-links { display: flex; justify-content: space-between; align-items: center; gap: 16px; min-height: 2.4rem; padding: 0 1rem; margin: 0 0 .6rem; background: #fff; border-bottom: 1px solid #cbd3dd; font: 600 14px/1.2 'Schibsted Grotesk', ui-sans-serif, system-ui, sans-serif; }
.thv-links nav { display: flex; gap: 18px; flex-wrap: wrap; }
.thv-links a { color: #14203a; text-decoration: none; }
.thv-links a:hover { color: #2f54eb; }
.thv-links .thv-ver { color: #5b6678; font-weight: 500; font-size: 12px; font-variant-numeric: tabular-nums; }
.block-container { padding-top: 1.2rem; max-width: 1180px; }
h1, h2, h3 { letter-spacing: -0.02em; }
.thv-code { font-size: 64px; font-weight: 800; letter-spacing: .12em; color: #14203a; line-height: 1; }
.thv-claim { background: #e2e7ed; padding: 12px 16px; border-radius: 10px; font-size: 18px; }
.thv-ev { color: #7d5200; font-weight: 700; }
</style>"""

LINKS = f'<div class="thv-links"><nav><a href="./" target="_self">Play</a><a href="join" target="_self">Join a class</a><a href="tutor" target="_self">Ask the tutor</a><a href="teach" target="_self">Admin</a></nav><span class="thv-ver" title="Version of this app">v{VERSION}</span></div>'

def style(): st.markdown(STYLE + LINKS, unsafe_allow_html=True)

# Same option order as the projector console and the phone page (src/classroom.js order()):
# FNV-1a hash of the decision id and session code seeds a mulberry32 shuffle.
_M = 0xFFFFFFFF
def _fnv(s: str) -> int:
    h = 2166136261
    for ch in s: h = ((h ^ ord(ch)) * 16777619) & _M
    return h
def _imul(a: int, b: int) -> int: return (a * b) & _M
def _rng(seed: int):
    x = seed & _M
    def nxt():
        nonlocal x
        x = (x + 0x6D2B79F5) & _M; t = x
        t = _imul(t ^ (t >> 15), t | 1)
        t = (t ^ ((t + _imul(t ^ (t >> 7), t | 61)) & _M)) & _M
        return ((t ^ (t >> 14)) & _M) / 4294967296
    return nxt
def _shuffle(n: int, seed: int) -> list:
    a = list(range(n)); r = _rng(seed)
    for i in range(n - 1, 0, -1):
        j = int(r() * (i + 1)); a[i], a[j] = a[j], a[i]
    return a

def rank_order(cid: str, n: int, code: str) -> list:
    """Starting order of a rank item on the phones (src/app.js resetCard with the room seed)."""
    return _shuffle(n, _fnv(cid + str(_fnv(code))))

def option_order(cid: str, n: int, code: str) -> list:
    """Indices 0..n-1 in the room's shared display order."""
    a = list(range(n)); r = _rng(_fnv(cid + '-' + str(_fnv(code))))
    for i in range(n - 1, 0, -1):
        j = int(r() * (i + 1)); a[i], a[j] = a[j], a[i]
    return a

def embed(html: str, height: int = 900):
    """st.iframe on current Streamlit; components.html on older releases."""
    if hasattr(st, 'iframe'): return st.iframe(html, height=height)
    import streamlit.components.v1 as components
    return components.html(html, height=height, scrolling=True)

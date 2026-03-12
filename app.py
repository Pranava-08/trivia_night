import streamlit as st
import json
import time
from pathlib import Path
from sympy import latex as sym_latex, simplify
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations,
    implicit_multiplication_application, convert_xor,
)

# ── Page config ────────────────────────────────────────────────
st.set_page_config(
    page_title="Snakes and Ladders",
    page_icon="🎯",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── Mode config ────────────────────────────────────────────────
MODES = {
    "mcq_timer": {
        "label":    "MCQ Eliminator",
        "icon":     "💀",
        "desc":     "Multiple choice<br>Timer per question<br>Answer revealed on timeout",
        "file":     "questions_mcq_timer.json",
        "is_mcq":   True,
        "has_timer": True,
        "timer_s":  60,
    },
    "text_timer": {
        "label":    "Questions",
        "icon":     "🎯",
        "desc":     "Type your answer<br>Timer per question<br>Math keyboard available",
        "file":     "questions_text_timer.json",
        "is_mcq":   False,
        "has_timer": True,
        "timer_s":  60,
    },
    "mcq_notimer": {
        "label":    "Final MCQ",
        "icon":     "🔥",
        "desc":     "Multiple choice<br>No timer<br>Score as high as you can",
        "file":     "questions_mcq_notimer.json",
        "is_mcq":   True,
        "has_timer": False,
        "timer_s":  None,
    },
    "text_notimer": {
        "label":    "Final Questions",
        "icon":     "🏆",
        "desc":     "Type your answer<br>No timer<br>Math keyboard available",
        "file":     "questions_text_notimer.json",
        "is_mcq":   False,
        "has_timer": False,
        "timer_s":  None,
    },
}

# ── Load questions ─────────────────────────────────────────────
@st.cache_data
def load_qs(filename):
    p = Path(filename)
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)

ALL_QS = {mid: load_qs(cfg["file"]) for mid, cfg in MODES.items()}

# ── Session state ──────────────────────────────────────────────
def init_state():
    defaults = {
        "app_state":        "start",
        "mode":             "mcq_timer",
        "countdown_start":  None,
        "question_start":   None,
        "q_index":          0,
        "question_list":    [],
        "final_time":       None,
        "submitted_answer": "",
        "is_correct":       False,
        "score":            0,
        "math_input":       "",
        "use_math_kb":      False,
        "kb_second":        False,
        "kb_tab":           "calc",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

def hard_reset():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    init_state()

def advance_to_next():
    qs      = st.session_state.question_list
    new_idx = st.session_state.q_index + 1
    st.session_state.math_input  = ""
    st.session_state.use_math_kb = False
    if new_idx < len(qs):
        st.session_state.q_index         = new_idx
        st.session_state.countdown_start = time.time()
        st.session_state.app_state       = "countdown"
    else:
        st.session_state.app_state = "final_score"
    st.rerun()

# ── CSS ────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700&family=Outfit:wght@300;400;500;600&display=swap');
  :root {
    --cream:      #FBF8F3;
    --parchment:  #F3EDE0;
    --navy:       #1B2340;
    --gold:       #C9922A;
    --gold-light: #E8B84B;
    --rust:       #C0442B;
    --sage:       #4A7062;
    --text:       #252525;
    --muted:      #7A7469;
    --border:     #DDD5C4;
  }
  html, body, [class*="css"] { font-family: 'Outfit', sans-serif !important; }
  .stApp {
    background-color: var(--cream) !important;
    background-image:
      radial-gradient(circle at 15% 15%, rgba(201,146,42,0.06) 0%, transparent 55%),
      radial-gradient(circle at 85% 80%, rgba(27,35,64,0.05) 0%, transparent 55%);
  }
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding: 3rem 1.5rem 4rem !important; max-width: 720px !important; }

  /* ── Card ── */
  .trivia-card {
    background: white; border: 1px solid var(--border);
    border-radius: 12px; padding: 2.5rem 2.5rem 2rem;
    box-shadow: 0 4px 24px rgba(27,35,64,0.07), 0 1px 4px rgba(27,35,64,0.04);
    position: relative; overflow: hidden;
  }
  .trivia-card::before {
    content:''; position:absolute; top:0; left:0; right:0; height:4px;
    background: linear-gradient(90deg, var(--gold), var(--gold-light), var(--gold));
  }

  /* ── Typography ── */
  .trivia-title {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 3.2rem !important; font-weight: 700 !important;
    color: var(--navy) !important; line-height: 1.1 !important; margin: 0 !important;
  }
  .trivia-subtitle { font-size:0.95rem; color:var(--muted); letter-spacing:0.12em; text-transform:uppercase; margin-top:0.4rem; font-weight:500; }
  .divider { width:48px; height:2px; background:var(--gold); margin:1.5rem 0; border-radius:2px; }

  /* ── Countdown ── */
  .countdown-ring {
    display:flex; align-items:center; justify-content:center;
    width:160px; height:160px; border-radius:50%;
    border:5px solid var(--parchment);
    box-shadow: 0 0 0 2px var(--gold), 0 8px 32px rgba(201,146,42,0.15);
    margin:1.5rem auto;
  }
  .countdown-num { font-family:'Cormorant Garamond',serif; font-size:5rem; font-weight:700; color:var(--navy); line-height:1; }
  .countdown-go  { font-family:'Cormorant Garamond',serif; font-size:3.2rem; font-weight:700; line-height:1; letter-spacing:0.05em; }
  @keyframes shimmer { 0%,100%{color:var(--sage);} 50%{color:var(--gold);} }
  .countdown-go { animation: shimmer 0.8s ease infinite; }

  /* ── Timer ── */
  .timer-label { display:flex; justify-content:space-between; font-size:0.78rem; color:var(--muted); letter-spacing:0.08em; text-transform:uppercase; font-weight:500; margin-bottom:0.4rem; }
  .timer-bar-wrap { background:var(--parchment); border-radius:4px; height:6px; margin-bottom:1.75rem; overflow:hidden; }

  /* ── Badges ── */
  .q-badge { display:inline-block; background:var(--navy); color:var(--gold-light); font-size:0.7rem; font-weight:600; letter-spacing:0.12em; text-transform:uppercase; padding:0.3rem 0.75rem; border-radius:20px; margin-bottom:0.75rem; }

  /* ── Force dark text everywhere ── */
  .stMarkdown, .stMarkdown p, .stMarkdown span,
  .stMarkdown li, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4 { color:#1B2340 !important; }
  .katex, .katex * { color:#1B2340 !important; }
  .katex-display, .katex-display * { color:#1B2340 !important; }

  /* ── Question box ── */
  #q-box-marker + div {
    background: white !important; border: 1.5px solid var(--border) !important;
    border-radius: 8px !important; padding: 0.9rem 1rem 0.75rem !important; margin-bottom: 1.25rem !important;
  }
  #q-box-marker + div p, #q-box-marker + div span,
  #q-box-marker + div .katex, #q-box-marker + div .katex * {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 1.55rem !important; font-weight: 600 !important;
    color: #1B2340 !important; line-height: 1.4 !important;
  }

  /* ── MCQ options ── */
  .mcq-letter {
    display:inline-flex; align-items:center; justify-content:center;
    width:24px; height:24px; border-radius:50%;
    background:var(--navy); color:var(--gold-light);
    font-size:0.7rem; font-weight:700; flex-shrink:0; margin-bottom:0.35rem;
  }
  div[data-testid="column"] .stMarkdown p,
  div[data-testid="column"] .stMarkdown span,
  div[data-testid="column"] .stMarkdown .katex,
  div[data-testid="column"] .stMarkdown .katex * {
    font-size:1rem !important; color:var(--navy) !important; margin:0 0 0.35rem 0 !important; font-weight:500;
  }
  div[data-testid="column"] .stButton > button {
    background:var(--navy) !important; color:white !important; border:none !important;
    font-size:0.78rem !important; letter-spacing:0.06em !important; text-transform:uppercase !important;
    padding:0.45rem 0.5rem !important; font-weight:600 !important; margin-bottom:1rem !important;
    box-shadow:0 2px 6px rgba(27,35,64,0.15) !important;
  }
  div[data-testid="column"] .stButton > button:hover {
    background:var(--gold) !important; color:var(--navy) !important; transform:translateY(-1px) !important;
  }

  /* ── Nav buttons ── */
  .stButton > button {
    background:var(--navy) !important; color:white !important;
    border:none !important; border-radius:6px !important;
    font-family:'Outfit',sans-serif !important; font-size:0.9rem !important;
    font-weight:500 !important; letter-spacing:0.06em !important; text-transform:uppercase !important;
    padding:0.7rem 2.2rem !important; transition:all 0.18s ease !important;
    box-shadow:0 2px 8px rgba(27,35,64,0.18) !important;
  }
  .stButton > button:hover {
    background:var(--gold) !important; color:var(--navy) !important;
    transform:translateY(-2px) !important; box-shadow:0 6px 16px rgba(201,146,42,0.25) !important;
  }
  .stButton > button:active { transform:translateY(0) !important; }
  .reset-btn > button {
    background:transparent !important; color:var(--muted) !important;
    border:1.5px solid var(--border) !important; box-shadow:none !important; font-size:0.8rem !important;
  }
  .reset-btn > button:hover {
    background:var(--parchment) !important; color:var(--navy) !important;
    border-color:var(--navy) !important; transform:none !important; box-shadow:none !important;
  }

  /* ── Text input ── */
  .stTextInput > div > div > input {
    border:1.5px solid var(--border) !important; border-radius:6px !important;
    background:white !important; font-family:'Outfit',sans-serif !important;
    font-size:1rem !important; padding:0.7rem 0.9rem !important; color:var(--text) !important;
  }
  .stTextInput > div > div > input:focus { border-color:var(--gold) !important; box-shadow:0 0 0 3px rgba(201,146,42,0.12) !important; }
  .stTextInput label { font-size:0.8rem !important; letter-spacing:0.1em !important; text-transform:uppercase !important; color:var(--muted) !important; font-weight:500 !important; }

  /* ── Answer reveals ── */
  .answer-reveal {
    background:var(--parchment); border-left:3px solid var(--gold);
    padding:0.75rem 1rem; border-radius:0 6px 6px 0; margin:0.75rem 0; font-size:0.95rem;
  }
  .result-time { font-family:'Cormorant Garamond',serif; font-size:4rem; font-weight:700; line-height:1; text-align:center; }
  .result-label { text-align:center; font-size:0.85rem; letter-spacing:0.12em; text-transform:uppercase; color:var(--muted); margin-top:0.3rem; font-weight:500; }
  .timeout-msg { text-align:center; color:var(--rust); font-weight:600; font-size:1.1rem; letter-spacing:0.05em; padding:0.5rem 0; }
  .score-big { font-family:'Cormorant Garamond',serif; font-size:5rem; font-weight:700; text-align:center; line-height:1; }

  /* ── Correct answer reveal ── */
  .correct-reveal { background:#EEF4F1; border:1.5px solid #4A7062; border-radius:8px; padding:0.6rem 0.9rem 0.25rem; margin:0.5rem 0 0.75rem; }
  .correct-reveal-label { font-size:0.8rem; font-weight:700; color:#4A7062; text-transform:uppercase; letter-spacing:0.08em; margin-bottom:0.2rem; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ────────────────────────────────────────────────────
def timer_html(secs_left, total):
    pct = max(0, secs_left / total * 100)
    bar = "#4A7062" if pct > 60 else ("#C9922A" if pct > 30 else "#C0442B")
    urgent = 'style="color:#C0442B;font-weight:700;"' if pct <= 30 else ""
    return (
        f'<div class="timer-label"><span>Time remaining</span><span {urgent}>{secs_left}s</span></div>'
        f'<div class="timer-bar-wrap"><div style="height:100%;width:{pct}%;background:{bar};border-radius:4px;transition:width 0.5s linear;"></div></div>'
    )

def show_correct_answer(answer_str: str):
    st.markdown(
        '<div class="correct-reveal"><div class="correct-reveal-label">✓ Correct answer</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(answer_str)

def spacer(h="1rem"):
    st.markdown(f"<div style='height:{h}'></div>", unsafe_allow_html=True)

def flash_and_confetti(is_correct):
    color = "rgba(74,176,90,0.55)" if is_correct else "rgba(192,68,43,0.45)"
    confetti = """
    const end = Date.now() + 2800;
    const colors = ['#4AB650','#72D478','#C9E84B','#fff','#E8F84B'];
    (function frame(){
      confetti({particleCount:6,angle:60,spread:65,origin:{x:0},colors});
      confetti({particleCount:6,angle:120,spread:65,origin:{x:1},colors});
      if(Date.now()<end) requestAnimationFrame(frame);
    })();""" if is_correct else ""
    st.markdown(
        f'<script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.2/dist/confetti.browser.min.js"></script>'
        f'<div id="flash-overlay" style="position:fixed;inset:0;z-index:9999;pointer-events:none;'
        f'background:{color};animation:flashFade 0.9s ease-out forwards;"></div>'
        f'<style>@keyframes flashFade{{0%{{opacity:1}}60%{{opacity:0.6}}100%{{opacity:0}}}}</style>'
        f'<script>setTimeout(function(){{{confetti}}},80);</script>',
        unsafe_allow_html=True,
    )

# ── Sympy ──────────────────────────────────────────────────────
_TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor,)

def sympy_equal(a: str, b: str) -> bool:
    try:
        return simplify(parse_expr(a, transformations=_TRANSFORMS) - parse_expr(b, transformations=_TRANSFORMS)) == 0
    except Exception:
        return a.strip().lower() == b.strip().lower()

def check_answer(user: str, correct: str) -> bool:
    if not user.strip():
        return False
    u, c = user.strip().strip("$"), correct.strip().strip("$")
    return sympy_equal(u, c) or u.lower() == c.lower()

def expr_to_latex(s: str) -> str:
    try:
        return sym_latex(parse_expr(s.strip(), transformations=_TRANSFORMS))
    except Exception:
        return s

# ── Math keyboard ──────────────────────────────────────────────
def render_math_keyboard(idx: int):
    expr   = st.session_state.math_input
    second = st.session_state.get("kb_second", False)
    tab    = st.session_state.get("kb_tab", "calc")

    placeholder = "<span style='color:#666;'>Enter expression…</span>"
    st.markdown(
        '<div style="background:#1a1a2e;border-radius:10px 10px 0 0;padding:0.75rem 1rem 0.5rem;'
        'font-family:monospace;font-size:1.05rem;color:#E8B84B;min-height:2.8rem;text-align:right;letter-spacing:0.03em;">'
        + (expr if expr else placeholder) + '</div>',
        unsafe_allow_html=True,
    )
    if expr:
        try:
            st.latex(expr_to_latex(expr))
        except Exception:
            pass

    TABS = [("calc","🔢 Calc"), ("trig","📐 Trig"), ("letters","🔤 Letters")]
    tab_cols = st.columns(3)
    for tc, (tid, tlabel) in zip(tab_cols, TABS):
        with tc:
            s = "background:#E8B84B;color:#1a1a2e;" if tab == tid else "background:#16213e;color:#e0e0e0;"
            st.markdown(
                f'<div style="{s}text-align:center;padding:0.4rem;border-radius:6px;font-size:0.8rem;font-weight:700;margin-bottom:0.3rem;">{tlabel}</div>',
                unsafe_allow_html=True,
            )
            if st.button(tlabel, key=f"tab_{tid}_{idx}", use_container_width=True):
                st.session_state.kb_tab = tid
                st.rerun()

    st.markdown("""
    <style>
    .calc-kb .stButton > button {
      background:#16213e !important; color:#e0e0e0 !important; border:1px solid #0f3460 !important;
      border-radius:6px !important; font-size:0.82rem !important; font-weight:600 !important;
      text-transform:none !important; letter-spacing:0 !important; padding:0.5rem 0.1rem !important;
      box-shadow:0 2px 4px rgba(0,0,0,0.3) !important; min-height:40px !important;
    }
    .calc-kb .stButton > button:hover { background:#0f3460 !important; color:#E8B84B !important; }
    .calc-accent .stButton > button { background:#E8B84B !important; color:#1a1a2e !important; border-color:#c9922a !important; }
    .calc-accent .stButton > button:hover { background:#c9922a !important; color:white !important; }
    .calc-red .stButton > button { background:#c0442b !important; color:white !important; border-color:#9a3522 !important; }
    [data-testid="column"] button[kind="secondary"] { display:none; }
    </style>
    <div class="calc-kb">
    """, unsafe_allow_html=True)

    def kb_btn(label, token, ks="", accent=False, red=False):
        wc = "calc-accent" if accent else ("calc-red" if red else "")
        if wc: st.markdown(f'<div class="{wc}">', unsafe_allow_html=True)
        pressed = st.button(label, key=f"kb_{idx}_{ks or label}", use_container_width=True)
        if wc: st.markdown("</div>", unsafe_allow_html=True)
        if pressed:
            if   token == "__clear__": st.session_state.math_input = ""
            elif token == "__back__":  st.session_state.math_input = st.session_state.math_input[:-1]
            elif token == "__2nd__":   st.session_state.kb_second = not second
            else:                      st.session_state.math_input += token
            st.rerun()

    if tab == "calc":
        ROWS = [
            [("2ⁿᵈ","__2nd__"),("π","pi"),("e","E"),("C","__clear__"),("⌫","__back__")],
            [("x³","**3"),("x!","factorial("),("⌈x⌉","ceiling("),("⌊x⌋","floor("),("mod","%")] if second else
            [("x²","**2"),("¹/x","1/("),    ("|x|","Abs("),      ("exp","exp("),    ("mod","%")],
            [("√x","sqrt("),("(","("),(")",")"),("n!","factorial("),("÷","/")] if second else
            [("ⁿ√x","nthroot("),("(","("),(")",")"),("n!","factorial("),("÷","/")],
            [("xʸ","**"),("7","7"),("8","8"),("9","9"),("×","*")],
            [("10ˣ","10**"),("4","4"),("5","5"),("6","6"),("−","-")],
            [("log","log("),("1","1"),("2","2"),("3","3"),("+","+")],
            [("ln","ln("),  ("+/-","(-1)*("),("0","0"),(".","."),(  "x","x")],
        ]
        for row in ROWS:
            cols = st.columns(len(row))
            for col, (label, token) in zip(cols, row):
                with col:
                    kb_btn(label, token, label+token,
                           accent=(token=="__clear__") or (token=="__2nd__" and second),
                           red=(token=="__back__"))

    elif tab == "trig":
        for section, rows in [
            ("Standard",      [[("sin(","sin("),("cos(","cos("),("tan(","tan(")],[("csc(","csc("),("sec(","sec("),("cot(","cot(")]]),
            ("Inverse (Arc)", [[("arcsin(","asin("),("arccos(","acos("),("arctan(","atan(")],[("arccsc(","acsc("),("arcsec(","asec("),("arccot(","acot(")]]),
            ("Hyperbolic",    [[("sinh(","sinh("),("cosh(","cosh("),("tanh(","tanh(")],[("arcsinh(","asinh("),("arccosh(","acosh("),("arctanh(","atanh(")]]),
        ]:
            st.markdown(f'<p style="color:#888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;margin:0.6rem 0 0.2rem;">{section}</p>', unsafe_allow_html=True)
            for row in rows:
                cols = st.columns(3)
                for col, (label, token) in zip(cols, row):
                    with col: kb_btn(label, token, "trig_"+label)
        st.markdown('<p style="color:#888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;margin:0.6rem 0 0.2rem;">Extras</p>', unsafe_allow_html=True)
        cols = st.columns(4)
        for col, (label, token) in zip(cols, [("π","pi"),("e","E"),("(","("),(")",")") ]):
            with col: kb_btn(label, token, "trig_extra_"+label)

    elif tab == "letters":
        st.markdown('<p style="color:#888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;margin:0.5rem 0 0.2rem;">Lowercase</p>', unsafe_allow_html=True)
        for r in range(0, 26, 6):
            cols = st.columns(6)
            for col, ch in zip(cols, list("abcdefghijklmnopqrstuvwxyz")[r:r+6]):
                with col: kb_btn(ch, ch, "letter_"+ch)
        st.markdown('<p style="color:#888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;margin:0.75rem 0 0.2rem;">Punctuation</p>', unsafe_allow_html=True)
        cols = st.columns(9)
        for col, (label, token) in zip(cols, [("(","("), (")",")")  ,("+","+"),(  "−","-"),("×","*"),("÷","/"),(".","."),(  ",",","),("_","_")]):
            with col: kb_btn(label, token, "punct_"+label)

    st.markdown('<div style="height:0.5rem;"></div>', unsafe_allow_html=True)
    bc1, bc2, _ = st.columns([1,1,3])
    with bc1:
        st.markdown('<div class="calc-red">', unsafe_allow_html=True)
        if st.button("⌫ Back", key=f"kb_back_bot_{idx}", use_container_width=True):
            st.session_state.math_input = st.session_state.math_input[:-1]
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    with bc2:
        st.markdown('<div class="calc-accent">', unsafe_allow_html=True)
        if st.button("C Clear", key=f"kb_clear_bot_{idx}", use_container_width=True):
            st.session_state.math_input = ""
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
#  STATE MACHINE
# ══════════════════════════════════════════════════════════════
state   = st.session_state.app_state
mode    = st.session_state.mode
mode_cfg = MODES.get(mode, MODES["mcq_timer"])


# ── START ──────────────────────────────────────────────────────
if state == "start":
    st.markdown('<div class="trivia-card">', unsafe_allow_html=True)
    st.markdown(
        '<p class="trivia-subtitle">✦ Welcome to</p>'
        '<h1 class="trivia-title">Snakes and Ladders</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown('<p style="color:var(--muted);font-size:0.9rem;margin-bottom:0.75rem;">Select a round to play:</p>', unsafe_allow_html=True)

    # ── 2×2 mode grid ─────────────────────────────────────────
    mode_keys = list(MODES.keys())
    row1_keys = mode_keys[:2]
    row2_keys = mode_keys[2:]

    for row_keys in [row1_keys, row2_keys]:
        cols = st.columns(2)
        for col, mid in zip(cols, row_keys):
            cfg      = MODES[mid]
            selected = st.session_state.mode == mid
            border   = "#C9922A" if selected else "#DDD5C4"
            bg       = "#FBF5E8" if selected else "white"
            nc       = "#C9922A" if selected else "#1B2340"
            tick     = " ✓"     if selected else ""
            qs_count = len(ALL_QS[mid])
            qs_info  = f"{qs_count} questions" if qs_count else "⚠️ no file found"
            font_cg  = "font-family:'Cormorant Garamond',serif;"
            with col:
                st.markdown(
                    f'<div style="border:2px solid {border};border-radius:10px;padding:1rem 0.9rem;'
                    f'background:{bg};min-height:130px;">'
                    f'<div style="font-size:1.6rem;line-height:1;margin-bottom:0.3rem;">{cfg["icon"]}</div>'
                    f'<div style="{font_cg}font-size:1rem;font-weight:700;color:{nc};margin-bottom:0.25rem;">{cfg["label"]}{tick}</div>'
                    f'<div style="font-size:0.72rem;color:var(--muted);line-height:1.6;">{cfg["desc"]}</div>'
                    f'<div style="font-size:0.7rem;color:var(--muted);margin-top:0.4rem;font-style:italic;">{qs_info}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                spacer("0.3rem")
                if not selected:
                    if st.button("Select", key=f"sel_{mid}", use_container_width=True):
                        st.session_state.mode = mid
                        st.rerun()
        spacer("0.5rem")

    spacer("0.5rem")
    col_start, _ = st.columns([1, 2])
    with col_start:
        if st.button("▶  Start", use_container_width=True):
            qs_list = ALL_QS[st.session_state.mode].copy()
            if not qs_list:
                st.error(f"No questions found — add `{MODES[st.session_state.mode]['file']}` to the app folder.")
                st.stop()
            st.session_state.question_list   = qs_list
            st.session_state.q_index         = 0
            st.session_state.score           = 0
            st.session_state.countdown_start = time.time()
            st.session_state.app_state       = "countdown"
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


# ── COUNTDOWN ─────────────────────────────────────────────────
elif state == "countdown":
    elapsed   = time.time() - st.session_state.countdown_start
    remaining = 3 - int(elapsed)
    q_num     = st.session_state.q_index + 1
    total     = len(st.session_state.question_list)

    st.markdown('<div class="trivia-card" style="text-align:center;">', unsafe_allow_html=True)
    st.markdown(
        f'<p class="trivia-subtitle" style="text-align:center;">Question {q_num} of {total} — Get ready…</p>',
        unsafe_allow_html=True,
    )
    if remaining > 0:
        st.markdown(f'<div class="countdown-ring"><span class="countdown-num">{remaining}</span></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="countdown-ring"><span class="countdown-go">GO!</span></div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    if remaining > 0:
        time.sleep(1)
        st.rerun()
    else:
        time.sleep(0.7)
        st.session_state.question_start = time.time()
        st.session_state.app_state      = "question"
        st.rerun()


# ── QUESTION ───────────────────────────────────────────────────
elif state == "question":
    qs        = st.session_state.question_list
    idx       = st.session_state.q_index
    q_data    = qs[idx]
    is_mcq    = mode_cfg["is_mcq"]
    has_timer = mode_cfg["has_timer"]
    more_qs   = idx + 1 < len(qs)

    # Timer calculation (only when mode has a timer)
    if has_timer:
        t_dur     = mode_cfg["timer_s"]
        elapsed   = time.time() - st.session_state.question_start
        secs_left = max(0, t_dur - int(elapsed))
        timed_out = (secs_left == 0)
    else:
        t_dur = secs_left = None
        timed_out = False

    st.markdown('<div class="trivia-card">', unsafe_allow_html=True)
    st.markdown(f'<span class="q-badge">Question {idx+1} / {len(qs)}</span>', unsafe_allow_html=True)

    if has_timer:
        st.markdown(timer_html(secs_left, t_dur), unsafe_allow_html=True)

    st.markdown('<div id="q-box-marker"></div>', unsafe_allow_html=True)
    st.markdown(q_data["question"])

    # ── Timed out ─────────────────────────────────────────────
    if timed_out:
        st.markdown(
            '<div id="flash-overlay" style="position:fixed;inset:0;z-index:9999;pointer-events:none;'
            'background:rgba(192,68,43,0.45);animation:flashFade 0.9s ease-out forwards;"></div>'
            '<style>@keyframes flashFade{0%{opacity:1}60%{opacity:0.6}100%{opacity:0}}</style>',
            unsafe_allow_html=True,
        )
        st.markdown('<p class="timeout-msg">⏰  Time\'s up!</p>', unsafe_allow_html=True)
        show_correct_answer(q_data["answer"])
        spacer("0.5rem")
        col_btn, _ = st.columns([1, 3])
        with col_btn:
            if st.button("Next  →" if more_qs else "See Results", use_container_width=True):
                advance_to_next()
        st.markdown("</div>", unsafe_allow_html=True)

    # ── MCQ options ───────────────────────────────────────────
    elif is_mcq:
        st.markdown("</div>", unsafe_allow_html=True)
        options = q_data.get("options", [])
        letters = ["A", "B", "C", "D"]
        col1, col2 = st.columns(2)
        for i, opt in enumerate(options[:4]):
            col = col1 if i % 2 == 0 else col2
            with col:
                st.markdown(
                    f'<div style="background:white;border:1.5px solid #DDD5C4;'
                    f'border-radius:8px;padding:0.6rem 0.9rem 0.3rem;">'
                    f'<span class="mcq-letter">{letters[i]}</span></div>',
                    unsafe_allow_html=True,
                )
                st.markdown(opt)
                if st.button(f"Select {letters[i]}", key=f"opt_{idx}_{i}", use_container_width=True):
                    is_correct = check_answer(opt, q_data["answer"])
                    st.session_state.final_time       = secs_left
                    st.session_state.submitted_answer = opt
                    st.session_state.is_correct       = is_correct
                    if is_correct:
                        st.session_state.score += 1
                    st.session_state.app_state = "result"
                    st.rerun()
        if has_timer:
            time.sleep(1)
            st.rerun()

    # ── Text input ────────────────────────────────────────────
    else:
        use_kb    = st.session_state.use_math_kb
        tog_label = "✕ Hide Math Keyboard" if use_kb else "🧮 Math Keyboard"
        if st.button(tog_label, key=f"kb_toggle_{idx}"):
            st.session_state.use_math_kb = not use_kb
            st.session_state.math_input  = ""
            st.rerun()
        spacer("0.5rem")

        if use_kb:
            render_math_keyboard(idx)
            answer = st.session_state.math_input
            spacer("0.5rem")
            col_sub, _ = st.columns([1, 3])
            with col_sub:
                if st.button("Submit  ✓", key=f"sub_kb_{idx}", use_container_width=True):
                    is_correct = check_answer(answer, q_data["answer"])
                    st.session_state.final_time       = secs_left
                    st.session_state.submitted_answer = answer
                    st.session_state.is_correct       = is_correct
                    st.session_state.math_input       = ""
                    st.session_state.use_math_kb      = False
                    if is_correct:
                        st.session_state.score += 1
                    st.session_state.app_state = "result"
                    st.rerun()
        else:
            answer = st.text_input("Your answer", key=f"ans_{idx}", placeholder="Type your answer here…")
            spacer("0.25rem")
            col_sub, _ = st.columns([1, 3])
            with col_sub:
                if st.button("Submit  ✓", key=f"sub_txt_{idx}", use_container_width=True):
                    is_correct = check_answer(answer, q_data["answer"])
                    st.session_state.final_time       = secs_left
                    st.session_state.submitted_answer = answer
                    st.session_state.is_correct       = is_correct
                    if is_correct:
                        st.session_state.score += 1
                    st.session_state.app_state = "result"
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)
        if has_timer:
            time.sleep(1)
            st.rerun()


# ── RESULT ─────────────────────────────────────────────────────
elif state == "result":
    idx        = st.session_state.q_index
    qs         = st.session_state.question_list
    q_data     = qs[idx]
    final_t    = st.session_state.final_time
    user_ans   = st.session_state.submitted_answer
    is_correct = st.session_state.is_correct
    more_qs    = idx + 1 < len(qs)

    flash_and_confetti(is_correct)

    accent    = "#4AB650" if is_correct else "#C0442B"
    msg       = "Correct!" if is_correct else "Not quite!"
    msg_color = "#2E7D35"  if is_correct else "#C0442B"
    icon      = "✓"        if is_correct else "✗"
    font_cg   = "font-family:'Cormorant Garamond',serif;"

    st.markdown(f'<div class="trivia-card" style="border-top:4px solid {accent};">', unsafe_allow_html=True)
    st.markdown(
        f'<div style="text-align:center;padding:0.5rem 0 1rem;">'
        f'<div style="font-size:3rem;line-height:1;margin-bottom:0.3rem;">{icon}</div>'
        f'<div style="{font_cg}font-size:2.2rem;font-weight:700;color:{msg_color};">{msg}</div></div>',
        unsafe_allow_html=True,
    )

    if final_t and final_t > 0:
        st.markdown(
            f'<div class="result-time" style="color:{accent};">{final_t}s</div>'
            f'<p class="result-label">Time remaining</p>',
            unsafe_allow_html=True,
        )

    if mode_cfg["is_mcq"]:
        st.markdown(
            f'<p style="text-align:center;font-size:0.85rem;color:var(--muted);'
            f'letter-spacing:0.06em;text-transform:uppercase;font-weight:500;margin-top:0.5rem;">'
            f'Score: {st.session_state.score} / {idx + 1}</p>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="divider" style="margin:1.25rem auto;"></div>', unsafe_allow_html=True)

    st.markdown(
        '<p style="font-size:0.85rem;color:var(--muted);letter-spacing:0.06em;'
        'text-transform:uppercase;font-weight:500;margin-bottom:0.4rem;">Question</p>',
        unsafe_allow_html=True,
    )
    st.markdown(q_data["question"])

    if user_ans:
        ub  = "#4AB650" if is_correct else "#C0442B"
        ubg = "#F0FAF1" if is_correct else "#FDF1EF"
        ul  = "Your answer ✓" if is_correct else "Your answer ✗"
        uc  = "#2E7D35"       if is_correct else "#C0442B"
        st.markdown(
            f'<div class="answer-reveal" style="border-color:{ub};background:{ubg};">'
            f'<strong style="color:{uc};">{ul}:</strong></div>',
            unsafe_allow_html=True,
        )
        st.markdown(user_ans)

    if not is_correct:
        show_correct_answer(q_data["answer"])

    spacer("1rem")
    if not more_qs:
        st.markdown('<p style="text-align:center;color:var(--gold);font-weight:600;">🎉 All questions complete!</p>', unsafe_allow_html=True)

    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        st.markdown('<div class="reset-btn">', unsafe_allow_html=True)
        if st.button("↩  Reset", key="reset_btn", use_container_width=True):
            hard_reset()
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    with col2:
        if more_qs:
            if st.button("Next  →", key="next_btn", use_container_width=True):
                advance_to_next()
        else:
            if st.button("Results →", key="res_btn", use_container_width=True):
                st.session_state.app_state = "final_score"
                st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


# ── FINAL SCORE ────────────────────────────────────────────────
elif state == "final_score":
    total = len(st.session_state.question_list)
    score = st.session_state.score
    pct   = score / total if total else 0

    if   pct == 1.0: emoji, headline, color = "🏆", "Perfect score!", "#C9922A"
    elif pct >= 0.7: emoji, headline, color = "🎉", "Great job!",     "#4A7062"
    elif pct >= 0.4: emoji, headline, color = "👍", "Good effort!",   "#263060"
    else:            emoji, headline, color = "📚", "Keep practising!", "#C0442B"

    if pct == 1.0:
        flash_and_confetti(True)

    font_cg = "font-family:'Cormorant Garamond',serif;"
    st.markdown(f'<div class="trivia-card" style="text-align:center;border-top:4px solid {color};">', unsafe_allow_html=True)
    st.markdown(
        f'<div style="font-size:3.5rem;margin-bottom:0.5rem;">{emoji}</div>'
        f'<div style="{font_cg}font-size:2.2rem;font-weight:700;color:{color};">{headline}</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="divider" style="margin:1.25rem auto;"></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="score-big" style="color:{color};">{score}'
        f'<span style="font-size:2.5rem;color:var(--muted);font-weight:400;"> / {total}</span></div>'
        f'<p class="result-label">Correct answers</p>',
        unsafe_allow_html=True,
    )
    spacer("0.75rem")
    st.markdown(
        f'<p style="color:var(--muted);font-size:0.85rem;">Round: <strong style="color:var(--navy);">{mode_cfg["icon"]} {mode_cfg["label"]}</strong></p>',
        unsafe_allow_html=True,
    )
    spacer("1.25rem")
    _, mid_col, _ = st.columns([1, 1, 1])
    with mid_col:
        if st.button("▶  Play Again", key="play_again_fs", use_container_width=True):
            hard_reset()
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

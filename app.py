import streamlit as st
import json
import time
from pathlib import Path
from sympy import latex as sym_latex, simplify, sympify
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations,
    implicit_multiplication_application, convert_xor,
)

# ── Page config ────────────────────────────────────────────────
st.set_page_config(
    page_title="Trivia Night",
    page_icon="🎯",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── Load questions ─────────────────────────────────────────────
@st.cache_data
def load_qs(filename):
    p = Path(filename)
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)

classic_qs    = load_qs("questions.json")
eliminator_qs = load_qs("questions_eliminator.json")
finalround_qs = load_qs("questions_finalround.json")

# ── Session state ──────────────────────────────────────────────
def init_state():
    defaults = {
        "app_state":        "start",    # start|countdown|question|result|final_score
        "mode":             "classic",  # classic|eliminator|final_round
        "countdown_start":  None,
        "question_start":   None,
        "q_index":          0,
        "question_list":    [],
        "final_time":       None,
        "submitted_answer": "",
        "is_correct":       False,
        "score":            0,
        "math_input":       "",         # expression built by math keyboard
        "use_math_kb":      False,      # toggle math keyboard
        "kb_second":        False,      # 2nd function mode
        "kb_tab":           "calc",     # calc | trig | letters
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

def hard_reset():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    init_state()

def get_timer():
    """Timer duration in seconds — fixed 30s for all modes."""
    return 60

def advance_to_next():
    qs      = st.session_state.question_list
    new_idx = st.session_state.q_index + 1
    st.session_state.math_input  = ""
    st.session_state.use_math_kb = False
    if new_idx < len(qs):
        st.session_state.q_index        = new_idx
        st.session_state.countdown_start = time.time()
        st.session_state.app_state      = "countdown"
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
  .block-container { padding: 3rem 1.5rem 4rem !important; max-width: 680px !important; }

  /* ── Card ── */
  .trivia-card {
    background: white; border: 1px solid var(--border);
    border-radius: 12px; padding: 2.5rem 2.5rem 2rem;
    box-shadow: 0 4px 24px rgba(27,35,64,0.07), 0 1px 4px rgba(27,35,64,0.04);
    position: relative; overflow: hidden;
  }
  .trivia-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 4px;
    background: linear-gradient(90deg, var(--gold), var(--gold-light), var(--gold));
  }

  /* ── Typography ── */
  .trivia-title {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 3.2rem !important; font-weight: 700 !important;
    color: var(--navy) !important; line-height: 1.1 !important; margin: 0 !important;
  }
  .trivia-subtitle {
    font-size: 0.95rem; color: var(--muted);
    letter-spacing: 0.12em; text-transform: uppercase; margin-top: 0.4rem; font-weight: 500;
  }
  .divider { width: 48px; height: 2px; background: var(--gold); margin: 1.5rem 0; border-radius: 2px; }

  /* ── Countdown ── */
  .countdown-ring {
    display: flex; align-items: center; justify-content: center;
    width: 160px; height: 160px; border-radius: 50%;
    border: 5px solid var(--parchment);
    box-shadow: 0 0 0 2px var(--gold), 0 8px 32px rgba(201,146,42,0.15);
    margin: 1.5rem auto;
  }
  .countdown-num { font-family: 'Cormorant Garamond', serif; font-size: 5rem; font-weight: 700; color: var(--navy); line-height: 1; }
  .countdown-go  { font-family: 'Cormorant Garamond', serif; font-size: 3.2rem; font-weight: 700; line-height: 1; letter-spacing: 0.05em; }
  @keyframes shimmer { 0%,100% { color: var(--sage); } 50% { color: var(--gold); } }
  .countdown-go { animation: shimmer 0.8s ease infinite; }

  /* ── Timer ── */
  .timer-label { display: flex; justify-content: space-between; font-size: 0.78rem; color: var(--muted); letter-spacing: 0.08em; text-transform: uppercase; font-weight: 500; margin-bottom: 0.4rem; }
  .timer-bar-wrap { background: var(--parchment); border-radius: 4px; height: 6px; margin-bottom: 1.75rem; overflow: hidden; }

  /* ── Badge ── */
  .q-badge { display: inline-block; background: var(--navy); color: var(--gold-light); font-size: 0.7rem; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase; padding: 0.3rem 0.75rem; border-radius: 20px; margin-bottom: 0.75rem; }
  .timer-badge { display: inline-block; background: var(--rust); color: white; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase; padding: 0.3rem 0.75rem; border-radius: 20px; margin-left: 0.4rem; }

  /* ── Force dark text everywhere so nothing is invisible ── */
  .stMarkdown, .stMarkdown p, .stMarkdown span,
  .stMarkdown li, .stMarkdown h1, .stMarkdown h2,
  .stMarkdown h3, .stMarkdown h4 {
    color: #1B2340 !important;
  }
  .katex, .katex * { color: #1B2340 !important; }
  .katex-display, .katex-display * { color: #1B2340 !important; }

  /* ── Question box (via marker sibling) ── */
  #q-box-marker + div {
    background: white !important;
    border: 1.5px solid var(--border) !important;
    border-radius: 8px !important;
    padding: 0.9rem 1rem 0.75rem !important;
    margin-bottom: 1.25rem !important;
  }
  #q-box-marker + div p,
  #q-box-marker + div span,
  #q-box-marker + div .katex,
  #q-box-marker + div .katex * {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 1.55rem !important;
    font-weight: 600 !important;
    color: #1B2340 !important;
    line-height: 1.4 !important;
  }

  /* ── MCQ option cards ── */
  .mcq-option-label {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.15rem;
  }
  .mcq-letter {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px; height: 24px;
    border-radius: 50%;
    background: var(--navy);
    color: var(--gold-light);
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0;
    flex-shrink: 0;
  }
  /* Style the markdown text inside option blocks */
  div[data-testid="column"] .stMarkdown p,
  div[data-testid="column"] .stMarkdown span,
  div[data-testid="column"] .stMarkdown .katex,
  div[data-testid="column"] .stMarkdown .katex * {
    font-size: 1rem !important;
    color: var(--navy) !important;
    margin: 0 0 0.35rem 0 !important;
    font-weight: 500;
  }
  /* Select buttons for MCQ */
  div[data-testid="column"] .stButton > button {
    background: var(--navy) !important;
    color: white !important;
    border: none !important;
    font-size: 0.78rem !important;
    letter-spacing: 0.06em !important;
    text-transform: uppercase !important;
    padding: 0.45rem 0.5rem !important;
    font-weight: 600 !important;
    margin-bottom: 1rem !important;
    box-shadow: 0 2px 6px rgba(27,35,64,0.15) !important;
  }
  div[data-testid="column"] .stButton > button:hover {
    background: var(--gold) !important;
    color: var(--navy) !important;
    transform: translateY(-1px) !important;
  }

  /* ── Lives ── */
  .lives-bar { display: flex; gap: 0.4rem; align-items: center; margin-bottom: 1rem; }
  .heart { font-size: 1.3rem; }
  .heart.lost { filter: grayscale(1); opacity: 0.3; }
  .lives-label { font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; font-weight: 500; margin-left: 0.4rem; }

  /* ── MCQ option buttons (preceded by #mcq-marker) ── */
  #mcq-marker + div .stButton > button,
  #mcq-marker ~ div .stButton > button {
    background: white !important;
    color: var(--navy) !important;
    border: 2px solid var(--border) !important;
    font-size: 0.95rem !important;
    text-transform: none !important;
    letter-spacing: 0.01em !important;
    padding: 0.9rem 1rem !important;
    min-height: 62px;
    box-shadow: none !important;
    font-weight: 500 !important;
  }
  #mcq-marker + div .stButton > button:hover,
  #mcq-marker ~ div .stButton > button:hover {
    background: var(--navy) !important;
    color: white !important;
    border-color: var(--navy) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 4px 14px rgba(27,35,64,0.15) !important;
  }

  /* ── Nav / all other buttons ── */
  .stButton > button {
    background: var(--navy) !important; color: white !important;
    border: none !important; border-radius: 6px !important;
    font-family: 'Outfit', sans-serif !important;
    font-size: 0.9rem !important; font-weight: 500 !important;
    letter-spacing: 0.06em !important; text-transform: uppercase !important;
    padding: 0.7rem 2.2rem !important; transition: all 0.18s ease !important;
    box-shadow: 0 2px 8px rgba(27,35,64,0.18) !important;
  }
  .stButton > button:hover {
    background: var(--gold) !important; color: var(--navy) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 16px rgba(201,146,42,0.25) !important;
  }
  .stButton > button:active { transform: translateY(0) !important; }

  /* Reset button */
  .reset-btn > button {
    background: transparent !important; color: var(--muted) !important;
    border: 1.5px solid var(--border) !important; box-shadow: none !important; font-size: 0.8rem !important;
  }
  .reset-btn > button:hover {
    background: var(--parchment) !important; color: var(--navy) !important;
    border-color: var(--navy) !important; transform: none !important; box-shadow: none !important;
  }

  /* ── Text input ── */
  .stTextInput > div > div > input {
    border: 1.5px solid var(--border) !important; border-radius: 6px !important;
    background: white !important; font-family: 'Outfit', sans-serif !important;
    font-size: 1rem !important; padding: 0.7rem 0.9rem !important; color: var(--text) !important;
    transition: border-color 0.15s, box-shadow 0.15s !important;
  }
  .stTextInput > div > div > input:focus {
    border-color: var(--gold) !important; box-shadow: 0 0 0 3px rgba(201,146,42,0.12) !important;
  }
  .stTextInput label { font-size: 0.8rem !important; letter-spacing: 0.1em !important; text-transform: uppercase !important; color: var(--muted) !important; font-weight: 500 !important; }

  /* ── Answer reveals ── */
  .answer-reveal {
    background: var(--parchment); border-left: 3px solid var(--gold);
    padding: 0.75rem 1rem; border-radius: 0 6px 6px 0;
    margin: 0.75rem 0; font-size: 0.95rem; color: var(--text);
  }
  .answer-reveal strong { color: var(--navy); font-weight: 600; }

  /* ── Result ── */
  .result-time { font-family: 'Cormorant Garamond', serif; font-size: 4rem; font-weight: 700; line-height: 1; text-align: center; }
  .result-label { text-align: center; font-size: 0.85rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin-top: 0.3rem; font-weight: 500; }
  .timeout-msg { text-align: center; color: var(--rust); font-weight: 600; font-size: 1.1rem; letter-spacing: 0.05em; padding: 0.5rem 0; }

  /* ── Game over ── */
  .game-over-skull { font-size: 5rem; text-align: center; line-height: 1; margin-bottom: 0.5rem; }
  @keyframes pulse { 0%,100% { transform: scale(1); } 50% { transform: scale(1.08); } }
  .game-over-skull { animation: pulse 1s ease infinite; }

  /* ── Score big ── */
  .score-big { font-family: 'Cormorant Garamond', serif; font-size: 5rem; font-weight: 700; text-align: center; line-height: 1; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ────────────────────────────────────────────────────
def timer_html(secs_left, total):
    pct = max(0, secs_left / total * 100)
    bar = "#4A7062" if pct > 60 else ("#C9922A" if pct > 30 else "#C0442B")
    urgent = 'style="color:#C0442B;font-weight:700;"' if pct <= 30 else ""
    return (
        f'<div class="timer-label"><span>Time remaining</span>'
        f'<span {urgent}>{secs_left}s</span></div>'
        f'<div class="timer-bar-wrap">'
        f'<div style="height:100%;width:{pct}%;background:{bar};border-radius:4px;transition:width 0.5s linear;"></div>'
        f'</div>'
    )

def lives_html(lives):
    hearts = "".join(
        '<span class="heart">❤️</span>' if i < lives else '<span class="heart lost">❤️</span>'
        for i in range(3)
    )
    return f'<div class="lives-bar">{hearts}<span class="lives-label">{lives} / 3 lives</span></div>'

def spacer(h="1rem"):
    st.markdown(f"<div style='height:{h}'></div>", unsafe_allow_html=True)

def flash_and_confetti(is_correct):
    color    = "rgba(74,176,90,0.55)" if is_correct else "rgba(192,68,43,0.45)"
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

# ── Sympy answer comparison ────────────────────────────────────
_TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor,)

def sympy_equal(user_str: str, correct_str: str) -> bool:
    """Compare two math expressions symbolically. Falls back to string match."""
    try:
        u = parse_expr(user_str.strip(),   transformations=_TRANSFORMS)
        c = parse_expr(correct_str.strip(), transformations=_TRANSFORMS)
        return simplify(u - c) == 0
    except Exception:
        return user_str.strip().lower() == correct_str.strip().lower()

def check_answer(user_str: str, correct_str: str) -> bool:
    """Try sympy first, then plain string comparison."""
    if not user_str.strip():
        return False
    # strip surrounding $ from answer if present (LaTeX in JSON)
    clean_correct = correct_str.strip().strip("$")
    clean_user    = user_str.strip().strip("$")
    if sympy_equal(clean_user, clean_correct):
        return True
    return clean_user.lower() == clean_correct.lower()

def expr_to_latex(expr_str: str) -> str:
    """Convert a sympy expression string to LaTeX for preview."""
    try:
        e = parse_expr(expr_str.strip(), transformations=_TRANSFORMS)
        return sym_latex(e)
    except Exception:
        return expr_str  # show raw if unparseable

# ── Math keyboard ──────────────────────────────────────────────
def render_math_keyboard(idx: int):
    """Render calculator-style math keyboard with tabs for Calc / Trig / Letters."""
    expr   = st.session_state.math_input
    second = st.session_state.get("kb_second", False)
    tab    = st.session_state.get("kb_tab", "calc")   # calc | trig | letters

    # ── Expression display ────────────────────────────────────
    placeholder = "<span style='color:#666;'>Enter expression…</span>"
    expr_display = expr if expr else placeholder
    st.markdown(
        '<div style="background:#1a1a2e;border-radius:10px 10px 0 0;padding:0.75rem 1rem 0.5rem;'
        'font-family:monospace;font-size:1.05rem;color:#E8B84B;min-height:2.8rem;'
        'text-align:right;letter-spacing:0.03em;">'
        + expr_display + '</div>',
        unsafe_allow_html=True,
    )
    if expr:
        try:
            st.latex(expr_to_latex(expr))
        except Exception:
            pass

    # ── Tab bar ───────────────────────────────────────────────
    TABS = [("calc","🔢 Calc"), ("trig","📐 Trig"), ("letters","🔤 Letters")]
    tab_cols = st.columns(len(TABS))
    for tc, (tid, tlabel) in zip(tab_cols, TABS):
        with tc:
            active_style = "background:#E8B84B;color:#1a1a2e;" if tab == tid else "background:#16213e;color:#e0e0e0;"
            st.markdown(
                f'<div style="{active_style}text-align:center;padding:0.4rem;border-radius:6px;'
                f'font-size:0.8rem;font-weight:700;cursor:pointer;margin-bottom:0.3rem;">{tlabel}</div>',
                unsafe_allow_html=True,
            )
            if st.button(tlabel, key=f"tab_{tid}_{idx}", use_container_width=True):
                st.session_state.kb_tab = tid
                st.rerun()

    # ── Shared button CSS ─────────────────────────────────────
    st.markdown("""
    <style>
    .calc-kb .stButton > button {
      background: #16213e !important;
      color: #e0e0e0 !important;
      border: 1px solid #0f3460 !important;
      border-radius: 6px !important;
      font-size: 0.82rem !important;
      font-weight: 600 !important;
      text-transform: none !important;
      letter-spacing: 0 !important;
      padding: 0.5rem 0.1rem !important;
      box-shadow: 0 2px 4px rgba(0,0,0,0.3) !important;
      transition: all 0.1s !important;
      min-height: 40px !important;
    }
    .calc-kb .stButton > button:hover {
      background: #0f3460 !important;
      color: #E8B84B !important;
      transform: translateY(-1px) !important;
    }
    /* accent keys: C, ⌫, = */
    .calc-accent .stButton > button {
      background: #E8B84B !important;
      color: #1a1a2e !important;
      border-color: #c9922a !important;
    }
    .calc-accent .stButton > button:hover {
      background: #c9922a !important;
      color: white !important;
    }
    .calc-red .stButton > button {
      background: #c0442b !important;
      color: white !important;
      border-color: #9a3522 !important;
    }
    /* Tab buttons — hide label, show only via HTML above */
    [data-testid="column"] button[kind="secondary"] { display:none; }
    </style>
    <div class="calc-kb">
    """, unsafe_allow_html=True)

    def kb_btn(label, token, key_suffix="", accent=False, red=False):
        """Render one keyboard button and handle its press."""
        wrap_class = "calc-accent" if accent else ("calc-red" if red else "")
        if wrap_class:
            st.markdown(f'<div class="{wrap_class}">', unsafe_allow_html=True)
        pressed = st.button(label, key=f"kb_{idx}_{key_suffix or label}", use_container_width=True)
        if wrap_class:
            st.markdown("</div>", unsafe_allow_html=True)
        if pressed:
            if   token == "__clear__": st.session_state.math_input = ""
            elif token == "__back__":  st.session_state.math_input = st.session_state.math_input[:-1]
            elif token == "__2nd__":   st.session_state.kb_second = not second
            else:                      st.session_state.math_input += token
            st.rerun()

    # ══ CALCULATOR TAB ════════════════════════════════════════
    if tab == "calc":
        ROW1 = [("2ⁿᵈ","__2nd__"),("π","pi"),("e","E"),("C","__clear__"),("⌫","__back__")]

        ROW2_N = [("x²","**2"),("¹/x","1/("),  ("|x|","Abs("), ("exp","exp("), ("mod","%")]
        ROW2_S = [("x³","**3"),("x!","factorial("),(  "⌈x⌉","ceiling("),("⌊x⌋","floor("),("mod","%")]

        ROW3_N = [("ⁿ√x","nthroot("),("(","("),(")",")"),("n!","factorial("),("÷","/")]
        ROW3_S = [("√x","sqrt("),    ("(","("),(")",")"),("n!","factorial("),("÷","/")]

        ROW4   = [("xʸ","**"),("7","7"),("8","8"),("9","9"),("×","*")]
        ROW5   = [("10ˣ","10**"),("4","4"),("5","5"),("6","6"),("−","-")]
        ROW6   = [("log","log("),("1","1"),("2","2"),("3","3"),("+","+")]
        ROW7   = [("ln","ln("),  ("+/-","(-1)*("),("0","0"),(".","."),(  "x","x")]

        ROWS = [ROW1, ROW2_S if second else ROW2_N, ROW3_S if second else ROW3_N,
                ROW4, ROW5, ROW6, ROW7]

        for row in ROWS:
            cols = st.columns(len(row))
            for col, (label, token) in zip(cols, row):
                with col:
                    is_accent = token in ("__clear__",)
                    is_red    = token == "__back__"
                    is_2nd    = token == "__2nd__"
                    kb_btn(label, token, label+token,
                           accent=is_accent or (is_2nd and second),
                           red=is_red)

    # ══ TRIG TAB ══════════════════════════════════════════════
    elif tab == "trig":
        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.5rem 0 0.25rem;">Standard</p>',
            unsafe_allow_html=True,
        )
        TRIG_STD = [
            [("sin(","sin("),  ("cos(","cos("),  ("tan(","tan(")],
            [("csc(","csc("),  ("sec(","sec("),  ("cot(","cot(")],
        ]
        for row in TRIG_STD:
            cols = st.columns(3)
            for col, (label, token) in zip(cols, row):
                with col:
                    kb_btn(label, token, "trig_"+label)

        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.75rem 0 0.25rem;">Inverse (Arc)</p>',
            unsafe_allow_html=True,
        )
        TRIG_INV = [
            [("arcsin(","asin("), ("arccos(","acos("), ("arctan(","atan(")],
            [("arccsc(","acsc("), ("arcsec(","asec("), ("arccot(","acot(")],
        ]
        for row in TRIG_INV:
            cols = st.columns(3)
            for col, (label, token) in zip(cols, row):
                with col:
                    kb_btn(label, token, "trig_"+label)

        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.75rem 0 0.25rem;">Hyperbolic</p>',
            unsafe_allow_html=True,
        )
        TRIG_HYP = [
            [("sinh(","sinh("), ("cosh(","cosh("), ("tanh(","tanh(")],
            [("arcsinh(","asinh("),("arccosh(","acosh("),("arctanh(","atanh(")],
        ]
        for row in TRIG_HYP:
            cols = st.columns(3)
            for col, (label, token) in zip(cols, row):
                with col:
                    kb_btn(label, token, "trig_"+label)

        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.75rem 0 0.25rem;">Extras</p>',
            unsafe_allow_html=True,
        )
        EXTRAS = [("π","pi"), ("e","E"), ("(","("), (")",")")  ]
        cols = st.columns(len(EXTRAS))
        for col, (label, token) in zip(cols, EXTRAS):
            with col:
                kb_btn(label, token, "trig_extra_"+label)

    # ══ LETTERS TAB ═══════════════════════════════════════════
    elif tab == "letters":
        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.5rem 0 0.25rem;">Lowercase</p>',
            unsafe_allow_html=True,
        )
        LETTERS = list("abcdefghijklmnopqrstuvwxyz")
        # Render in rows of 6
        for row_start in range(0, len(LETTERS), 6):
            row_letters = LETTERS[row_start:row_start+6]
            cols = st.columns(len(row_letters))
            for col, ch in zip(cols, row_letters):
                with col:
                    kb_btn(ch, ch, "letter_"+ch)

        st.markdown(
            '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
            'letter-spacing:0.1em;margin:0.75rem 0 0.25rem;">Uppercase</p>',
            unsafe_allow_html=True,
        )
        # UPPER = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        # for row_start in range(0, len(UPPER), 6):
        #     row_letters = UPPER[row_start:row_start+6]
        #     cols = st.columns(len(row_letters))
        #     for col, ch in zip(cols, row_letters):
        #         with col:
        #             kb_btn(ch, ch, "upper_"+ch)

        # st.markdown(
        #     '<p style="color:#888;font-size:0.75rem;text-transform:uppercase;'
        #     'letter-spacing:0.1em;margin:0.75rem 0 0.25rem;">Punctuation</p>',
        #     unsafe_allow_html=True,
        # )
        PUNCT = [("(","("), (")",")")  , ("+","+"), ("−","-"), ("×","*"),
                 ("÷","/"), ("=","="), (".","."), (",",","), ("_","_")]
        cols = st.columns(len(PUNCT))
        for col, (label, token) in zip(cols, PUNCT):
            with col:
                kb_btn(label, token, "punct_"+label)

    # ── Shared bottom row: Clear + Backspace ──────────────────
    st.markdown('<div style="height:0.5rem;"></div>', unsafe_allow_html=True)
    bc1, bc2, _ = st.columns([1, 1, 3])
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

    st.markdown("</div>", unsafe_allow_html=True)  # close calc-kb




# ══════════════════════════════════════════════════════════════
#  STATE MACHINE
# ══════════════════════════════════════════════════════════════

state = st.session_state.app_state
mode  = st.session_state.mode


# ── START ──────────────────────────────────────────────────────
if state == "start":
    st.markdown('<div class="trivia-card">', unsafe_allow_html=True)

    st.markdown(
        '<p class="trivia-subtitle">✦ Welcome to</p>'
        '<h1 class="trivia-title">Trivia Night</h1>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:var(--muted);font-size:0.9rem;margin-bottom:0.5rem;">Select a mode to play:</p>',
        unsafe_allow_html=True,
    )

    # Mode cards
    modes_info = [
        ("classic",     "🎯", "Classic",
         "Text answers<br>30s per question<br>All questions"),
        ("eliminator",  "💀", "Eliminator",
         "Multiple choice<br>Wrong answer revealed<br>30s per question"),
        ("final_round", "🔥", "Final Round",
         "Multiple choice<br>Score as high as you can<br>30s per question"),
    ]
    cols = st.columns(3)
    for col, (mid, icon, name, desc) in zip(cols, modes_info):
        selected = st.session_state.mode == mid
        border   = "#C9922A" if selected else "#DDD5C4"
        bg       = "#FBF5E8" if selected else "white"
        nc       = "#C9922A" if selected else "#1B2340"
        tick     = " ✓"     if selected else ""
        with col:
            font_cg = "font-family:'Cormorant Garamond',serif;"
            st.markdown(
                f'<div style="border:2px solid {border};border-radius:10px;padding:1rem 0.75rem;'
                f'text-align:center;background:{bg};min-height:145px;">'
                f'<div style="font-size:1.8rem;line-height:1;">{icon}</div>'
                f'<div style="{font_cg}font-size:1.05rem;font-weight:700;'
                f'color:{nc};margin:0.35rem 0 0.3rem;">{name}{tick}</div>'
                f'<div style="font-size:0.72rem;color:var(--muted);line-height:1.6;">{desc}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            spacer("0.4rem")
            if not selected:
                if st.button("Select", key=f"sel_{mid}", use_container_width=True):
                    st.session_state.mode = mid
                    st.rerun()

    spacer("1.25rem")

    mode_qs_map = {
        "classic":    (classic_qs,    "questions.json"),
        "eliminator": (eliminator_qs, "questions_eliminator.json"),
        "final_round":(finalround_qs, "questions_finalround.json"),
    }
    qs_src, qs_file = mode_qs_map[st.session_state.mode]
    if qs_src:
        st.markdown(
            f'<p style="color:var(--muted);font-size:0.88rem;line-height:1.7;">'
            f'{len(qs_src)} questions loaded from <code>{qs_file}</code>. '
            f'Math questions support $LaTeX$ notation.</p>',
            unsafe_allow_html=True,
        )
    else:
        st.warning(f"⚠️  `{qs_file}` not found — place it in the same folder as this script.")

    spacer("0.75rem")
    col_start, _ = st.columns([1, 2])
    with col_start:
        if st.button("▶  Start", use_container_width=True):
            qs_map = {
                "classic":     classic_qs,
                "eliminator":  eliminator_qs,
                "final_round": finalround_qs,
            }
            qs_list = qs_map[st.session_state.mode].copy()
            if not qs_list:
                st.error("No questions found — check your JSON file.")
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
    t_dur     = get_timer()

    st.markdown('<div class="trivia-card" style="text-align:center;">', unsafe_allow_html=True)
    st.markdown(
        f'<p class="trivia-subtitle" style="text-align:center;">'
        f'Question {q_num} of {total} — Get ready…</p>',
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
    t_dur     = get_timer()
    elapsed   = time.time() - st.session_state.question_start
    secs_left = max(0, t_dur - int(elapsed))
    timed_out = (secs_left == 0)
    is_mcq    = mode in ("eliminator", "final_round")
    more_qs   = idx + 1 < len(qs)

    # ── Card header (always rendered) ─────────────────────────
    st.markdown('<div class="trivia-card">', unsafe_allow_html=True)

    header = f'<span class="q-badge">Question {idx+1} / {len(qs)}</span>'
    st.markdown(header, unsafe_allow_html=True)

    st.markdown(timer_html(secs_left, t_dur), unsafe_allow_html=True)
    # CSS marker targets the next sibling so the question renders inside the styled box
    st.markdown('<div id="q-box-marker"></div>', unsafe_allow_html=True)
    st.markdown(q_data["question"])

    # ── Timed out ──────────────────────────────────────────────
    if timed_out:
        # Red flash
        st.markdown(
            '<div id="flash-overlay" style="position:fixed;inset:0;z-index:9999;pointer-events:none;'
            'background:rgba(192,68,43,0.45);animation:flashFade 0.9s ease-out forwards;"></div>'
            '<style>@keyframes flashFade{0%{opacity:1}60%{opacity:0.6}100%{opacity:0}}</style>',
            unsafe_allow_html=True,
        )
        st.markdown('<p class="timeout-msg">⏰  Time\'s up!</p>', unsafe_allow_html=True)
        # Show the correct answer
        st.markdown(
            '<div style="background:#EEF4F1;border:1.5px solid #4A7062;border-radius:8px;'
            'padding:0.6rem 0.9rem;margin:0.5rem 0 0.75rem;">'
            '<strong style="color:#4A7062;">✓ Correct answer:</strong></div>',
            unsafe_allow_html=True,
        )
        st.markdown(q_data["answer"])
        spacer("0.5rem")
        btn_lbl = "Next  →" if more_qs else "See Results"

        col_btn, _ = st.columns([1, 3])
        with col_btn:
            if st.button(btn_lbl, use_container_width=True):
                advance_to_next()

        st.markdown("</div>", unsafe_allow_html=True)

    # ── MCQ options ────────────────────────────────────────────
    elif is_mcq:
        st.markdown("</div>", unsafe_allow_html=True)  # close card before options

        options = q_data.get("options", [])
        letters = ["A", "B", "C", "D"]
        col1, col2 = st.columns(2)
        for i, opt in enumerate(options[:4]):
            col = col1 if i % 2 == 0 else col2
            with col:
                # Letter badge
                st.markdown(
                    f'<div style="background:white;border:1.5px solid #DDD5C4;'
                    f'border-radius:8px;padding:0.6rem 0.9rem 0.3rem;">'
                    f'<span class="mcq-letter">{letters[i]}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                # Option text — st.markdown so $LaTeX$ renders properly
                st.markdown(opt)
                if st.button(f"Select {letters[i]}", key=f"opt_{idx}_{i}", use_container_width=True):
                    is_correct  = check_answer(opt, q_data["answer"])
                    st.session_state.final_time       = secs_left
                    st.session_state.submitted_answer = opt
                    st.session_state.is_correct       = is_correct
                    if is_correct:
                        st.session_state.score += 1
                    st.session_state.app_state = "result"
                    st.rerun()

        # Tick timer every second (button state survives rerun)
        time.sleep(1)
        st.rerun()

    # ── Classic text input + optional math keyboard ───────────
    else:
        # Toggle between plain text and math keyboard
        use_kb = st.session_state.use_math_kb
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
    icon      = "✓"       if is_correct else "✗"
    msg       = "Correct!" if is_correct else "Not quite!"
    msg_color = "#2E7D35"  if is_correct else "#C0442B"

    st.markdown(f'<div class="trivia-card" style="border-top:4px solid {accent};">', unsafe_allow_html=True)

    font_cg = "font-family:'Cormorant Garamond',serif;"
    st.markdown(
        f'<div style="text-align:center;padding:0.5rem 0 1rem;">'
        f'<div style="font-size:3rem;line-height:1;margin-bottom:0.3rem;">{icon}</div>'
        f'<div style="{font_cg}font-size:2.2rem;'
        f'font-weight:700;color:{msg_color};">{msg}</div></div>',
        unsafe_allow_html=True,
    )

    if final_t and final_t > 0:
        st.markdown(
            f'<div class="result-time" style="color:{accent};">{final_t}s</div>'
            f'<p class="result-label">Time remaining</p>',
            unsafe_allow_html=True,
        )

    if mode in ("eliminator", "final_round"):
        st.markdown(
            f'<p style="text-align:center;font-size:0.85rem;color:var(--muted);'
            f'letter-spacing:0.06em;text-transform:uppercase;font-weight:500;margin-top:0.5rem;">'
            f'Score: {st.session_state.score} / {idx + 1}</p>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="divider" style="margin:1.25rem auto;"></div>', unsafe_allow_html=True)

    font_cg = "font-family:'Cormorant Garamond',serif;"
    q_text  = q_data["question"]
    st.markdown(
        '<p style="font-size:0.85rem;color:var(--muted);letter-spacing:0.06em;'
        'text-transform:uppercase;font-weight:500;margin-bottom:0.4rem;">Question</p>',
        unsafe_allow_html=True,
    )
    st.markdown(q_text)   # renders LaTeX

    if user_ans:
        ub = "#4AB650" if is_correct else "#C0442B"
        ubg= "#F0FAF1" if is_correct else "#FDF1EF"
        ul = "Your answer ✓" if is_correct else "Your answer ✗"
        uc = "#2E7D35"       if is_correct else "#C0442B"
        st.markdown(
            f'<div class="answer-reveal" style="border-color:{ub};background:{ubg};">'
            f'<strong style="color:{uc};">{ul}:</strong> {user_ans}</div>',
            unsafe_allow_html=True,
        )

    if not is_correct:
        st.markdown(
            f'<div class="answer-reveal" style="border-color:var(--sage);background:#EEF4F1;">'
            f'<strong style="color:var(--sage);">✓ Correct answer:</strong> {q_data["answer"]}</div>',
            unsafe_allow_html=True,
        )

    spacer("1rem")
    if not more_qs:
        st.markdown(
            '<p style="text-align:center;color:var(--gold);font-weight:600;">🎉 All questions complete!</p>',
            unsafe_allow_html=True,
        )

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

    if pct == 1.0:
        emoji, headline, color = "🏆", "Perfect score!", "#C9922A"
        flash_and_confetti(True)
    elif pct >= 0.7:
        emoji, headline, color = "🎉", "Great job!", "#4A7062"
    elif pct >= 0.4:
        emoji, headline, color = "👍", "Good effort!", "#263060"
    else:
        emoji, headline, color = "📚", "Keep practising!", "#C0442B"

    font_cg = "font-family:'Cormorant Garamond',serif;"
    st.markdown(f'<div class="trivia-card" style="text-align:center;border-top:4px solid {color};">', unsafe_allow_html=True)
    st.markdown(
        f'<div style="font-size:3.5rem;margin-bottom:0.5rem;">{emoji}</div>'
        f'<div style="{font_cg}font-size:2.2rem;'
        f'font-weight:700;color:{color};">{headline}</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="divider" style="margin:1.25rem auto;"></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="score-big" style="color:{color};">{score}'
        f'<span style="font-size:2.5rem;color:var(--muted);font-weight:400;"> / {total}</span></div>'
        f'<p class="result-label">Correct answers</p>',
        unsafe_allow_html=True,
    )
    spacer("1.75rem")
    _, mid_col, _ = st.columns([1, 1, 1])
    with mid_col:
        if st.button("▶  Play Again", key="play_again_fs", use_container_width=True):
            hard_reset()
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

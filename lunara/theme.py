"""Brand tokens, logo and global CSS. Colors are defined once as tokens."""

TOKENS = {
    "bg": "#100D19", "bg2": "#191426", "purple": "#8060C9", "lavender": "#BCA8EF",
    "silver": "#E6E0F2", "white": "#F8F6FC", "muted": "#A7A0B6",
    "success": "#65C99A", "warning": "#E9B76A", "error": "#E77989",
}

LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{size}" height="{size}" aria-hidden="true">
  <defs>
    <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#E6E0F2"/><stop offset=".5" stop-color="#BCA8EF"/><stop offset="1" stop-color="#8060C9"/>
    </linearGradient>
  </defs>
  <path d="M32 4 L54 20 L48 52 L32 60 L16 52 L10 20 Z" fill="url(#lg)" opacity=".92"/>
  <path d="M32 4 L32 60 M10 20 L54 20 M10 20 L32 32 L54 20 M16 52 L32 32 L48 52" stroke="#100D19" stroke-opacity=".28" stroke-width="1" fill="none"/>
  <path d="M38 17 A15 15 0 1 0 47 40 A12 12 0 1 1 38 17 Z" fill="#F8F6FC" opacity=".95"/>
</svg>"""


def logo_html(size: int = 36, wordmark: bool = True) -> str:
    word = (
        '<div class="lunara-word"><span class="lunara-name">LUNARA</span>'
        '<span class="lunara-ai">AI</span></div>' if wordmark else ""
    )
    return f'<div class="lunara-logo">{LOGO_SVG.format(size=size)}{word}</div>'


HERO_MOON_SVG = """<svg viewBox="0 0 200 200" width="100%" height="100%" aria-hidden="true" focusable="false">
  <defs>
    <linearGradient id="hm" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#E6E0F2"/><stop offset=".45" stop-color="#BCA8EF"/><stop offset="1" stop-color="#8060C9"/>
    </linearGradient>
    <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#BCA8EF" stop-opacity="0"/><stop offset=".5" stop-color="#F8F6FC" stop-opacity=".55"/>
      <stop offset="1" stop-color="#BCA8EF" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="glow" cx=".5" cy=".5" r=".5">
      <stop offset="0" stop-color="#8060C9" stop-opacity=".45"/><stop offset="1" stop-color="#8060C9" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <circle cx="100" cy="100" r="96" fill="url(#glow)"/>
  <g class="lm-crystal">
    <path d="M100 22 L164 66 L146 150 L100 178 L54 150 L36 66 Z" fill="url(#hm)" opacity=".94"/>
    <path d="M100 22 L100 178 M36 66 L164 66 M36 66 L100 104 L164 66 M54 150 L100 104 L146 150"
          stroke="#100D19" stroke-opacity=".3" stroke-width="1.2" fill="none"/>
    <path d="M118 52 A46 46 0 1 0 146 124 A38 38 0 1 1 118 52 Z" fill="#F8F6FC" opacity=".95"/>
    <rect class="lm-sheen" x="-120" y="0" width="90" height="200" fill="url(#sheen)"/>
  </g>
</svg>"""


def hero_html(title: str, subtitle: str, eyebrow: str = "LUNARA AI") -> str:
    return (
        '<section class="hero-stage" aria-labelledby="hero-title">'
        '<div class="hero-copy">'
        f'<div class="eyebrow">{eyebrow}</div>'
        f'<h1 id="hero-title" class="hero-title">{title}</h1>'
        f'<p class="hero-sub">{subtitle}</p>'
        '</div>'
        f'<div class="hero-visual" role="img" aria-label="Animated moonstone crystal">{HERO_MOON_SVG}</div>'
        '</section>'
    )


def favicon_svg() -> str:
    return LOGO_SVG.format(size=64)


CSS = """
:root {
  --bg:#100D19; --bg2:#191426; --bg3:#221C33; --line:rgba(188,168,239,.14);
  --purple:#8060C9; --lavender:#BCA8EF; --silver:#E6E0F2; --white:#F8F6FC; --muted:#A7A0B6;
  --success:#65C99A; --warning:#E9B76A; --error:#E77989;
  --radius:14px;
}
html, body, [data-testid="stApp"] { background: var(--bg) !important; color: var(--silver); }
[data-testid="stApp"] {
  background:
    radial-gradient(1200px 500px at 85% -10%, rgba(128,96,201,.16), transparent 60%),
    radial-gradient(900px 500px at -10% 110%, rgba(188,168,239,.08), transparent 60%),
    var(--bg) !important;
}
#MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stAppDeployButton"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; padding-bottom: 4rem; max-width: 1180px; }
h1, h2, h3, h4 { color: var(--white) !important; font-family: Georgia, "Iowan Old Style", "Palatino Linotype", serif; letter-spacing: .2px; }
h1 { font-size: 2rem !important; font-weight: 500 !important; }
h2 { font-size: 1.45rem !important; font-weight: 500 !important; }
h3 { font-size: 1.12rem !important; font-weight: 500 !important; }
p, li, label, .stMarkdown { color: var(--silver); line-height: 1.6; }
.muted { color: var(--muted); font-size: .92rem; }
.eyebrow { color: var(--lavender); text-transform: uppercase; letter-spacing: 2px; font-size: .72rem; }

/* sidebar */
[data-testid="stSidebar"] { background: var(--bg2) !important; border-right: 1px solid var(--line); }
[data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }
.lunara-logo { display:flex; align-items:center; gap:12px; }
.lunara-word { display:flex; align-items:baseline; gap:6px; }
.lunara-name { font-family: Georgia, serif; letter-spacing: 5px; color: var(--white); font-size: 1.05rem; }
.lunara-ai { font-size: .6rem; letter-spacing: 2px; color: var(--bg); background: var(--lavender);
  padding: 2px 6px; border-radius: 6px; font-weight: 600; }
div[role="radiogroup"] > label { padding: 8px 12px; border-radius: 10px; margin: 2px 0; }
div[role="radiogroup"] > label:hover { background: rgba(128,96,201,.12); }
div[role="radiogroup"] > label p { color: var(--silver) !important; font-size: .95rem; }

/* cards */
.card { background: linear-gradient(180deg, rgba(34,28,51,.85), rgba(25,20,38,.85));
  border: 1px solid var(--line); border-radius: var(--radius); padding: 1.1rem 1.25rem; margin-bottom: .8rem;
  transition: border-color .2s ease; }
.card:hover { border-color: rgba(188,168,239,.32); }
.stat { font-family: Georgia, serif; font-size: 1.9rem; color: var(--white); }
.stat-label { color: var(--muted); font-size: .8rem; text-transform: uppercase; letter-spacing: 1.2px; }
.iridescent { height: 2px; border-radius: 2px; margin: 1rem 0 1.4rem 0;
  background: linear-gradient(90deg, rgba(188,168,239,0), #BCA8EF 30%, #E6E0F2 50%, #8060C9 75%, rgba(128,96,201,0)); }
.hero-title { font-size: 2.6rem; line-height: 1.12; color: var(--white); font-family: Georgia, serif; font-weight: 400; margin: .4rem 0 .8rem; }
.quote { border-left: 2px solid var(--lavender); padding: .5rem .9rem; background: rgba(188,168,239,.06);
  border-radius: 0 10px 10px 0; color: var(--silver); font-style: italic; margin: .5rem 0; }
.tag { display:inline-block; font-size:.72rem; letter-spacing:1px; text-transform:uppercase; padding:3px 9px;
  border-radius: 999px; border:1px solid var(--line); color: var(--lavender); margin-right:6px; }
.tag.ok { color: var(--success); border-color: rgba(101,201,154,.4); }
.tag.warn { color: var(--warning); border-color: rgba(233,183,106,.4); }
.tag.err { color: var(--error); border-color: rgba(231,121,137,.4); }
.ai-label { color: var(--lavender); font-size:.72rem; text-transform:uppercase; letter-spacing:1.4px; margin-bottom:.2rem; }
.doc-title { color: var(--white); font-family: Georgia, serif; font-size: 1.05rem; }
.badge-note { color: var(--muted); font-size:.82rem; }

/* buttons */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  background: transparent; color: var(--lavender); border: 1px solid rgba(188,168,239,.35);
  border-radius: 10px; padding: .45rem 1rem; transition: all .2s ease; font-weight: 500; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: var(--lavender); color: var(--white);
  background: rgba(128,96,201,.14); }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"] {
  background: linear-gradient(135deg, #8060C9, #6A4DB5); color: var(--white); border-color: transparent; }
.stButton > button:disabled { opacity: .4; }

/* tabs */
button[data-baseweb="tab"] { color: var(--muted) !important; font-size: .95rem; }
button[data-baseweb="tab"][aria-selected="true"] { color: var(--white) !important; }
div[data-baseweb="tab-highlight"] { background: var(--lavender) !important; }

/* inputs */
textarea, input, [data-baseweb="select"] > div, [data-baseweb="input"] > div {
  background: var(--bg2) !important; color: var(--white) !important; border-color: var(--line) !important; }
[data-testid="stFileUploaderDropzone"] { background: rgba(25,20,38,.7); border: 1px dashed rgba(188,168,239,.35);
  border-radius: var(--radius); }
[data-testid="stExpander"] { background: rgba(25,20,38,.6); border: 1px solid var(--line) !important; border-radius: var(--radius); }
[data-testid="stChatMessage"] { background: transparent; }
div[data-testid="stAlert"] { border-radius: 12px; }
.stProgress > div > div > div > div { background: linear-gradient(90deg, #8060C9, #BCA8EF); }

/* hero stage */
.hero-stage { display:grid; grid-template-columns: 1.25fr .75fr; gap: 2rem; align-items:center;
  padding: 1.5rem 0 .5rem 0; }
.hero-copy .hero-title { font-size: clamp(2.1rem, 4vw, 3.2rem); margin-top: .3rem; }
.hero-sub { color: var(--muted); font-size: 1.08rem; max-width: 520px; line-height: 1.6; }
.hero-visual { width: min(100%, 300px); aspect-ratio: 1 / 1; justify-self: end; }
.hero-visual { overflow: hidden; border-radius: 50%; }
.hero-visual svg { overflow: hidden; display:block; }
.lm-crystal { animation: lm-float 9s ease-in-out infinite; transform-origin: 100px 100px; }
.lm-sheen { animation: lm-sheen 6s ease-in-out infinite; }
@keyframes lm-float { 0%,100% { transform: translateY(0) rotate(0deg); } 50% { transform: translateY(-6px) rotate(2deg); } }
@keyframes lm-sheen { 0% { transform: translateX(0); } 60%,100% { transform: translateX(330px); } }
@media (max-width: 768px) {
  .hero-stage { grid-template-columns: 1fr; gap: 1rem; }
  .hero-visual { width: 140px; justify-self: start; }
}

/* card grid (library) */
.doc-card { position: relative; min-height: 150px; }
.doc-card .doc-meta { color: var(--muted); font-size: .84rem; margin: .35rem 0 .7rem 0; }
.doc-card .doc-index { position:absolute; right:16px; top:14px; font-family: Georgia, serif;
  color: rgba(188,168,239,.55); font-size: .9rem; }
.filter-label { color: var(--muted); font-size: .78rem; text-transform: uppercase; letter-spacing: 1.4px; }

/* project-style header (workspace) */
.project-head { border:1px solid var(--line); border-radius: 18px; padding: 1.3rem 1.4rem; margin-bottom: 1.1rem;
  background: radial-gradient(600px 180px at 100% 0%, rgba(128,96,201,.18), transparent 70%), var(--bg2); }
.project-head .doc-title { font-size: 1.6rem; margin: .2rem 0 .4rem 0; }
.meta-grid { display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: .8rem; margin-top: 1rem; }
.meta-grid div { border-top: 1px solid var(--line); padding-top: .55rem; }
.meta-grid .k { color: var(--muted); font-size: .72rem; text-transform: uppercase; letter-spacing: 1.2px; }
.meta-grid .v { color: var(--white); font-size: .95rem; word-break: break-word; }
@media (max-width: 768px) { .meta-grid { grid-template-columns: repeat(2, minmax(0,1fr)); } }

/* accessibility */
:focus-visible { outline: 2px solid var(--lavender) !important; outline-offset: 2px; border-radius: 8px; }
.skip-link { position:absolute; left:-999px; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.001ms !important; animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important; scroll-behavior: auto !important; }
  .lm-crystal, .lm-sheen { animation: none !important; }
  .lm-sheen { opacity: 0; }
}

/* mobile */
@media (max-width: 768px) {
  .block-container { padding: 1rem .9rem 3rem .9rem !important; }
  .hero-title { font-size: 1.9rem; }
  h1 { font-size: 1.55rem !important; line-height: 1.15; }
  [data-testid="column"] { min-width: 100% !important; flex: 1 1 100% !important; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: .6rem !important; }
  /* Touch targets: at least 44px tall, full width for primary actions */
  .stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
    min-height: 44px; width: 100%; }
  /* Stop iOS zooming into inputs: 16px minimum */
  input, textarea, [data-baseweb="select"] div { font-size: 16px !important; }
  /* Long quotes and file names wrap instead of overflowing */
  .stMarkdown p, .stMarkdown li, .stMarkdown blockquote { overflow-wrap: anywhere; }
  /* Wide tables and dataframes scroll sideways inside their own box, not the page */
  [data-testid="stDataFrame"], [data-testid="stTable"], .stMarkdown table {
    display: block; max-width: 100%; overflow-x: auto; }
  .project-head { padding: 1rem; }
  .project-head .doc-title { font-size: 1.3rem; }
}
@media (max-width: 480px) {
  h1 { font-size: 1.35rem !important; }
  .meta-grid { grid-template-columns: minmax(0,1fr); }
}
html, body { overflow-x: hidden; }
"""

# ---- v14 UI upgrade: sharper contrast, modern sans type, crisper surfaces ----
CSS += """
@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap");
:root { --text-hi:#FFFFFF; --text-body:#EDE9F7; --text-soft:#CFC8E0; --panel:#1C1730; --panel-line:rgba(188,168,239,.22); }
html, body, [data-testid="stApp"], .stMarkdown, p, li, label, input, textarea, button {
  font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif !important; }
[data-testid="stApp"] { font-size: 16px; -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility; }
p, li, label, .stMarkdown, .stMarkdown p { color: var(--text-body) !important; font-size: 1rem !important; line-height: 1.65 !important; }
h1, h2, h3, h4, .hero-title, .doc-title, .lunara-name, .stat { color: var(--text-hi) !important; font-family: Inter, system-ui, sans-serif !important; font-weight: 700 !important; letter-spacing: -.01em !important; }
h1 { font-size: 2.1rem !important; }
h2 { font-size: 1.5rem !important; }
h3 { font-size: 1.2rem !important; }
.muted, .hero-sub, .stat-label, .doc-card .doc-meta, .badge-note, .filter-label, .meta-grid .k, small, [data-testid="stCaptionContainer"] { color: var(--text-soft) !important; opacity: 1 !important; font-size: .95rem !important; }
.eyebrow, .ai-label, .tag { color: #D9CCFF !important; font-weight: 600 !important; }
.hero-title { font-size: clamp(2.2rem, 4.2vw, 3.4rem) !important; line-height: 1.08 !important; }
.hero-sub { font-size: 1.15rem !important; color: var(--text-soft) !important; }
.card, .project-head, [data-testid="stExpander"], [data-testid="stFileUploaderDropzone"] {
  background: var(--panel) !important; border: 1px solid var(--panel-line) !important;
  box-shadow: 0 1px 0 rgba(255,255,255,.04) inset, 0 12px 30px -18px rgba(0,0,0,.6) !important; }
.card:hover { border-color: rgba(188,168,239,.5) !important; }
.quote { color: var(--text-body) !important; font-style: normal !important; font-size: 1rem !important; background: rgba(188,168,239,.10) !important; border-left: 3px solid #BCA8EF !important; }
.stat { font-size: 2rem !important; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  font-size: 1rem !important; font-weight: 600 !important; color: var(--text-hi) !important;
  border: 1px solid rgba(188,168,239,.55) !important; background: rgba(128,96,201,.18) !important; min-height: 42px; }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: #8F6FE0 !important; border-color: #8F6FE0 !important; color: #FFFFFF !important; box-shadow: 0 8px 20px -10px rgba(128,96,201,.9); }
.stButton > button:hover { background: rgba(128,96,201,.35) !important; border-color: #D9CCFF !important; }
textarea, input, [data-baseweb="select"] > div, [data-baseweb="input"] > div {
  font-size: 1rem !important; color: #FFFFFF !important; background: #120E1F !important; border: 1px solid rgba(188,168,239,.35) !important; }
textarea::placeholder, input::placeholder { color: #A9A1BD !important; opacity: 1 !important; }
button[data-baseweb="tab"] { font-size: 1rem !important; font-weight: 600 !important; color: #CFC8E0 !important; }
button[data-baseweb="tab"][aria-selected="true"] { color: #FFFFFF !important; }
div[role="radiogroup"] > label p { color: #FFFFFF !important; font-size: 1rem !important; font-weight: 500 !important; }
[data-testid="stSidebar"] { background: #15102A !important; }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label { color: #EDE9F7 !important; }
.lunara-name { font-size: 1.15rem !important; letter-spacing: 4px !important; }
.hero-visual { box-shadow: 0 0 80px -20px rgba(128,96,201,.7); }
@media (max-width: 768px) {
  p, li, label, .stMarkdown p { font-size: 1.02rem !important; }
  .hero-sub { font-size: 1.05rem !important; }
}
"""

# ---- v21: 3D-style depth for app cards and buttons ----
CSS += """
.card, [data-testid="stExpander"] {
  transform-style: preserve-3d; transition: transform .35s cubic-bezier(.2,.7,.2,1), box-shadow .35s ease, border-color .35s ease !important; }
.card:hover {
  transform: perspective(900px) translateY(-4px) rotateX(2deg);
  box-shadow: 0 22px 40px -18px rgba(128,96,201,.55), 0 0 0 1px rgba(188,168,239,.35) inset !important; }
.stat { text-shadow: 0 2px 14px rgba(128,96,201,.45); }
.stButton > button { transition: transform .2s ease, box-shadow .2s ease, background .2s ease !important; }
.stButton > button:hover { transform: translateY(-2px); box-shadow: 0 10px 22px -10px rgba(128,96,201,.9); }
.hero-visual, .project-head { box-shadow: 0 30px 60px -30px rgba(128,96,201,.55); }
"""

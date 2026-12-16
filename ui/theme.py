"""CYBER-FORGE visual theme. Put this file, app.py and hero.jpg together in the ui folder."""
import base64
import html
from pathlib import Path

import streamlit as st

HERE = Path(__file__).parent
ASPECT = 0.8           # hero.jpg width / height
EYE_X, EYE_Y = 45.8, 25.0   # eye centre as % of the image. Nudge these if the glow is off.

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Anton&family=Rajdhani:wght@500;700&display=swap');
.stApp{background-color:#02080a;background-image:linear-gradient(90deg,rgba(2,8,6,.97) 0%,rgba(2,8,6,.88) 38%,rgba(2,8,6,.35) 70%,rgba(2,8,6,.08) 100%),__BG__;background-position:0 0,right top;background-size:100% 100%,auto 100vh;background-repeat:no-repeat;background-attachment:fixed}
header[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container{max-width:min(960px,64vw);margin-left:3vw;padding-top:1.2rem}
@media(max-width:900px){.block-container{max-width:100%;margin:0}.stApp{background-position:0 0,center top}}
.stApp,.stMarkdown,p,li,label,span{color:#d1fae5}
h2,h3{font-family:Rajdhani,sans-serif;letter-spacing:1px;color:#e8fff1}
.eyes{position:fixed;left:__EYEL__;top:__EYET__;width:22vh;height:9vh;transform:translate(-50%,-50%);background:radial-gradient(closest-side,rgba(74,222,128,.6),transparent);mix-blend-mode:screen;animation:pulse 3s ease-in-out infinite;pointer-events:none;z-index:1}
@keyframes pulse{0%,100%{opacity:.3}50%{opacity:1}}
.scan{position:fixed;left:0;right:0;height:140px;top:-140px;background:linear-gradient(transparent,rgba(34,197,94,.11),transparent);animation:sweep 6s linear infinite;pointer-events:none;z-index:1}
@keyframes sweep{to{top:100vh}}
.hero h1{font-family:Anton,Impact,'Arial Narrow',sans-serif;font-weight:400;font-size:clamp(54px,9.5vw,148px);line-height:.92;margin:0;letter-spacing:2px;color:transparent;-webkit-text-stroke:2px #22c55e;text-shadow:0 0 30px rgba(34,197,94,.4);animation:rise .9s ease-out}
.hero h1 b{color:#e8fff1;-webkit-text-stroke:0;font-weight:400}
@keyframes rise{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.hero p{font-family:Rajdhani,sans-serif;font-size:19px;color:#9fc7ad;margin:6px 0 14px}
.ticker{overflow:hidden;white-space:nowrap;border-top:1px solid rgba(34,197,94,.35);border-bottom:1px solid rgba(34,197,94,.35);background:rgba(3,14,8,.7);padding:7px 0;font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#4ade80}
.ticker div{display:inline-block;padding-left:100%;animation:tick 45s linear infinite}
@keyframes tick{to{transform:translateX(-100%)}}
.badges{display:flex;gap:18px;flex-wrap:wrap;align-items:center;margin:20px 0}
.badge{width:116px;height:116px;border-radius:50%;border:2px solid #22c55e;display:flex;flex-direction:column;align-items:center;justify-content:center;background:rgba(3,14,8,.72);box-shadow:0 0 24px rgba(34,197,94,.3);font-family:Rajdhani,sans-serif}
.badge b{font-size:34px;line-height:1;color:#86efac}
.badge span{font-size:12px;color:#9fc7ad;margin-top:3px}
.badge.hot{background:#22c55e}.badge.hot b,.badge.hot span{color:#02130a}
.stage{font-family:Rajdhani,sans-serif;font-weight:700;font-size:17px;color:#86efac;border:1px solid #22c55e;border-radius:999px;padding:8px 18px;background:rgba(3,14,8,.72);animation:glow 1.6s ease-in-out infinite}
@keyframes glow{50%{box-shadow:0 0 20px rgba(34,197,94,.7)}}
[data-testid="stGraphVizChart"]{background:rgba(3,14,8,.55);border:1px solid rgba(34,197,94,.25);border-radius:14px;padding:8px}
[data-testid="stExpander"]{background:rgba(3,14,8,.6);border:1px solid rgba(34,197,94,.25);border-radius:14px}
[data-testid="stAlert"]{background:rgba(3,14,8,.7);border:1px solid rgba(34,197,94,.3)}
section[data-testid="stSidebar"]{background:rgba(2,8,6,.9);border-right:1px solid rgba(34,197,94,.25)}
.stButton>button,.stDownloadButton>button{background:rgba(3,14,8,.8);color:#d1fae5;border:1px solid #22c55e;border-radius:999px;font-family:Rajdhani,sans-serif;font-weight:700;letter-spacing:1px}
.stButton>button:hover,.stDownloadButton>button:hover{box-shadow:0 0 18px rgba(34,197,94,.6);color:#fff;border-color:#86efac}
.stButton>button[kind="primary"],button[data-testid="baseButton-primary"]{background:#22c55e;color:#02130a}
@media(prefers-reduced-motion:reduce){.eyes,.scan,.stage,.ticker div{animation:none}}
</style><div class="eyes"></div><div class="scan"></div>"""


@st.cache_resource
def _hero_b64():
    p = HERE / "hero.jpg"
    return base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def inject():
    img = _hero_b64()
    bg = f"url(data:image/jpeg;base64,{img})" if img else "none"
    w = ASPECT * 100
    eye_l = f"calc(100vw - {w:.1f}vh + {EYE_X / 100 * w:.2f}vh)"
    css = CSS.replace("__BG__", bg).replace("__EYEL__", eye_l).replace("__EYET__", f"{EYE_Y}vh")
    st.markdown(css, unsafe_allow_html=True)


def hero():
    st.markdown('<div class="hero"><h1>CYBER<br><b>FORGE</b></h1>'
                '<p>A local AI swarm that investigates, contains and heals a hospital cyberattack.</p></div>',
                unsafe_allow_html=True)


def ticker(lines):
    text = "     //     ".join(html.escape(l) for l in lines) or "Standing by"
    st.markdown(f'<div class="ticker"><div>{text}</div></div>', unsafe_allow_html=True)


def badges(events, agents, findings, severity, stage):
    sev = f"{severity}/5" if severity else "-"
    st.markdown(
        '<div class="badges">'
        f'<div class="badge"><b>{events}</b><span>events</span></div>'
        f'<div class="badge hot"><b>{agents}</b><span>agents</span></div>'
        f'<div class="badge"><b>{findings}</b><span>findings</span></div>'
        f'<div class="badge"><b>{sev}</b><span>severity</span></div>'
        f'<div class="stage">{html.escape(str(stage))}</div></div>', unsafe_allow_html=True)


def make_dot(tree):
    q = lambda s: str(s).replace('"', "'")
    out = ['digraph G { rankdir=TB; bgcolor="transparent";',
           'node [shape=box, style="rounded,filled", fontname="Helvetica", fontcolor="#d1fae5", color="#22c55e", fillcolor="#06210f"];',
           'edge [color="#1f9d55"];']
    kids = {q(c) for _, c, _ in tree}
    seen = set()
    for parent, child, task in tree:
        p, c = q(parent), q(child)
        if p == "root":
            out.append(f'"{c}" [label="BRAIN", fillcolor="#22c55e", fontcolor="#02130a", fontsize=16];')
            continue
        if p not in kids and p not in seen:
            seen.add(p)
            out.append(f'"{p}"; "brain" -> "{p}";')
        fill = "#b45309" if c.startswith("SCALE") else ("#14532d" if "@" in c else "#06210f")
        out.append(f'"{c}" [fillcolor="{fill}"];')
        out.append(f'"{p}" -> "{c}" [label="{q(task)[:22]}", fontsize=9, fontcolor="#6b9a7c"];')
    out.append("}")
    return "\n".join(out)

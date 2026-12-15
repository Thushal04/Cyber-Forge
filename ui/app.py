"""CYBER-FORGE Commander local dashboard."""
from __future__ import annotations

import math
import sys
import threading
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

st.set_page_config(page_title="CYBER-FORGE Commander", page_icon="🛡️", layout="wide")

st.markdown("""
<style>
    .stApp { background: radial-gradient(circle at 78% 0%, #172554 0, #0b1220 36%, #070b14 78%); }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #0d1628 0%, #09111f 100%); border-right: 1px solid #23304a; }
    h1, h2, h3 { letter-spacing: -0.035em; text-wrap: balance; }
    p, li { text-wrap: pretty; }
    [data-testid="stMetric"] { background: rgba(15, 23, 42, .82); border: 1px solid #26354f; border-radius: 16px; padding: 1rem 1.1rem; box-shadow: 0 12px 28px rgba(0,0,0,.16); }
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
    [data-testid="stMetricValue"] { font-size: 1.55rem; }
    .hero { padding: 1.3rem 1.5rem; border: 1px solid #2c4264; border-radius: 20px; background: linear-gradient(120deg, rgba(30, 58, 138, .42), rgba(15, 23, 42, .72)); box-shadow: 0 16px 40px rgba(0,0,0,.18); margin-bottom: 1.2rem; }
    .hero h1 { margin: 0; font-size: 2.25rem; }
    .hero p { margin: .35rem 0 0; color: #cbd5e1; }
    .helper-card { border-left: 3px solid #38bdf8; border-radius: 8px; background: rgba(14, 116, 144, .14); padding: .85rem 1rem; margin: .8rem 0 1rem; color: #dbeafe; }
    [data-testid="stTabs"] button { min-height: 44px; font-weight: 600; }
    [data-testid="stButton"] button, [data-testid="stDownloadButton"] button { min-height: 44px; border-radius: 10px; transition-property: transform, background-color, box-shadow; transition-duration: 150ms; transition-timing-function: ease-out; }
    [data-testid="stButton"] button:active, [data-testid="stDownloadButton"] button:active { transform: scale(.98); }
    [data-testid="stExpander"] { border: 1px solid #26354f; border-radius: 12px; background: rgba(15, 23, 42, .62); }
</style>
""", unsafe_allow_html=True)


def new_job(logs, mode):
    return {"tree": [], "memory": [], "actions": [], "report": "", "redteam": {},
            "stage": "Starting", "done": False, "error": None, "mode": mode,
            "events": len(logs.splitlines()), "lock": threading.Lock()}


def mock_run(logs, severity, job):
    def tree(parent, child, task):
        with job["lock"]:
            job["tree"].append((parent, child, task))

    def finding(role, node, text):
        with job["lock"]:
            job["memory"].append({"role": role, "node": node, "finding": text})

    job["stage"] = "Investigating"
    for role, task in [("Log-Forensics", "find entry point"), ("Network-Agent", "trace lateral movement"),
                       ("Code-Audit", "find exploited bug")]:
        tree("Brain", role, task)
    workers = min(max(math.ceil(job["events"] / 150), severity * 2), 9)
    tree("Log-Forensics", f"SCALE UP x{workers}", f"{job['events']} events")
    for i in range(workers):
        tree(f"SCALE UP x{workers}", f"worker-{i + 1}@ASUS-GPU", "log chunk")
    finding("Log-Forensics", "worker-1", "SQL injection followed by a web-shell upload on WEB-PORTAL.")
    finding("Network-Agent", "Network-Agent", "Lateral movement to HIS-DB01 and PACS-SRV using svc_backup2.")
    finding("Code-Audit", "Code-Audit", "CWE-89: unsanitised SQL in /patient/search.")
    for role, task in [("Verifier", "cross-check findings"), ("Containment", "propose isolation"),
                       ("Patch-Builder", "write fix"), ("Red-Team-Verifier", "re-attack patched app"),
                       ("Comms-Agent", "write incident report")]:
        tree("Brain", role, task)
    job["actions"] = ["Isolate WEB-PORTAL, HIS-DB01 and PACS-SRV from the network",
                      "Block IP 185.220.101.47 at the firewall", "Disable account svc_backup2",
                      "Deploy the verified parameterised-query patch"]
    job["redteam"] = {"before": "BREACHED", "after": "BLOCKED", "patch": "demo patch"}
    job["report"] = """# Incident Report\n\n## Summary\nA simulated ransomware incident began with SQL injection against WEB-PORTAL, then moved laterally across the network.\n\n## Root Cause\n**CWE-89 (SQL Injection)** in `/patient/search`.\n\n## Red-Team Verification\n- Original application: **BREACHED**\n- Patched application: **BLOCKED**\n"""


def live_run(logs, job):
    from engine import engine as eng
    stop = threading.Event()

    def mirror():
        while not stop.is_set():
            with job["lock"]:
                job["tree"][:] = list(eng.tree)
                job["memory"][:] = list(eng.memory)
                job["actions"][:] = list(eng.actions)
                job["redteam"] = dict(eng.redteam)
                job["stage"] = eng.status.get("stage", "Running")
            time.sleep(0.25)

    threading.Thread(target=mirror, daemon=True).start()
    try:
        job["report"] = eng.respond(logs)
    finally:
        stop.set()
        with job["lock"]:
            job["tree"][:] = list(eng.tree)
            job["memory"][:] = list(eng.memory)
            job["actions"][:] = list(eng.actions)
            job["redteam"] = dict(eng.redteam)
            job["stage"] = eng.status.get("stage", "Done")


def run(job, logs, severity, mode):
    try:
        (live_run if mode == "Live engine" else lambda a, b: mock_run(a, severity, b))(logs, job)
    except Exception as exc:
        job["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        job["done"] = True


def dot(tree):
    lines = ['digraph G { rankdir=TB; bgcolor="transparent";',
             'node [shape=box style="rounded,filled" fontname="Arial" fontcolor="white"];',
             'edge [color="#64748b" fontcolor="#cbd5e1"];', '"Brain" [fillcolor="#dc2626"];']
    for parent, child, task in tree:
        parent, child = str(parent).replace('"', "'"), str(child).replace('"', "'")
        color = "#f97316" if child.startswith("SCALE") else ("#059669" if "@" in child else "#2563eb")
        lines += [f'"{child}" [fillcolor="{color}"];', f'"{parent}" -> "{child}" [label="{str(task)[:28]}"];']
    return "\n".join(lines + ["}"])


st.sidebar.title("🛡️ CYBER-FORGE")
st.sidebar.caption("Local AI incident-response swarm")
mode = st.sidebar.radio("Run mode", ["Live engine", "Demo mode"], index=0,
                        help="Live engine uses local Ollama. Demo mode is a presentation fallback.")
count = st.sidebar.select_slider("Attack intensity", [100, 500, 5000], value=100,
                               format_func=lambda n: f"{n:,} events")
severity = st.sidebar.slider("Initial severity", 1, 5, 4)
uploaded = st.sidebar.file_uploader("Use a different log file", type=["txt", "log"])
if st.sidebar.button("🚨 Launch incident simulation", type="primary", use_container_width=True):
    try:
        logs = uploaded.getvalue().decode("utf-8", errors="replace") if uploaded else (DATA / f"attack_logs_{count}.txt").read_text(encoding="utf-8")
    except FileNotFoundError:
        st.error(f"Missing data/attack_logs_{count}.txt")
        st.stop()
    st.session_state.job = new_job(logs, mode)
    st.session_state.approval = None
    threading.Thread(target=run, args=(st.session_state.job, logs, severity, mode), daemon=True).start()
if st.sidebar.button("Reset dashboard", use_container_width=True):
    st.session_state.clear()
    st.rerun()
st.sidebar.divider()
st.sidebar.caption("Containment controls are simulated. They do not change external systems.")

job = st.session_state.get("job")
if not job:
    st.markdown("""<div class="hero"><h1>🛡️ CYBER-FORGE Commander</h1><p>See a local AI incident-response team investigate, verify a safe patch, and prepare a human-reviewed containment plan.</p></div>""", unsafe_allow_html=True)
    st.info("Select an attack intensity, then click **Launch incident simulation**.")
    st.stop()

with job["lock"]:
    tree, memory, actions, redteam = list(job["tree"]), list(job["memory"]), list(job["actions"]), dict(job["redteam"])
state = "Error" if job["error"] else ("Ready for approval" if job["done"] else job["stage"])
st.markdown(f"""<div class="hero"><h1>🛡️ CYBER-FORGE Commander</h1><p><b>{job['mode']}</b> · A local sandbox demonstration — it analyses supplied logs and does not protect the computer in real time.</p></div>""", unsafe_allow_html=True)
cols = st.columns(4)
cols[0].metric("Events", f"{job['events']:,}")
cols[1].metric("AI agents", len({child for _, child, _ in tree}))
cols[2].metric("Evidence signals", len(memory))
cols[3].metric("Current status", state)

if job["error"]:
    st.error(f"Engine error: {job['error']}")
    st.info("Install the project requirements and make sure Ollama is running, or choose Demo mode.")
    st.stop()

tab1, tab2, tab3 = st.tabs(["Command centre", "Shared memory", "Incident report"])
with tab1:
    st.markdown("""<div class="helper-card"><b>How to read this screen:</b> the Brain delegates analysis to specialist agents, checks their evidence, builds a patch, and then the Red-Team Verifier tests whether the original app can still be exploited.</div>""", unsafe_allow_html=True)
    graph, verify = st.columns([3, 2])
    with graph:
        st.subheader("Live agent tree")
        st.graphviz_chart(dot(tree), use_container_width=True)
    with verify:
        st.subheader("Patch verification — the proof")
        if redteam:
            a, b = st.columns(2)
            a.metric("Original app", redteam.get("before", "PENDING"))
            b.metric("Patched app", redteam.get("after", "PENDING"))
            if redteam.get("before") == "BREACHED" and redteam.get("after") == "BLOCKED":
                st.success(f"Patch verified: {redteam.get('patch', 'verified patch')}")
        else:
            st.info("Waiting for red-team verification...")
        st.subheader("Recommended next actions")
        for action in actions:
            st.write(f"• {action}")
with tab2:
    st.markdown("""<div class="helper-card"><b>Shared memory</b> is the evidence the agents pass to one another. It helps the final report stay grounded in the supplied logs.</div>""", unsafe_allow_html=True)
    if not memory:
        st.info("Agents are still collecting evidence.")
    for item in memory:
        with st.expander(f"{item['role']} · {item['node']}"):
            st.write(item["finding"])
with tab3:
    st.subheader("Human approval gate")
    st.caption("This is a decision rehearsal: approving actions changes only the dashboard, not your computer or network.")
    if not job["done"]:
        st.info("Analysis is running. Approval will unlock when the report is ready.")
    elif st.session_state.get("approval") is None:
        chosen = [action for i, action in enumerate(actions)
                  if st.checkbox(action, value=True, key=f"action_{i}")]
        approve, reject = st.columns(2)
        if approve.button("Approve selected actions", type="primary", use_container_width=True):
            st.session_state.approval = ("approved", chosen)
            st.rerun()
        if reject.button("Reject containment plan", use_container_width=True):
            st.session_state.approval = ("rejected", [])
            st.rerun()
    elif st.session_state.approval[0] == "approved":
        st.success(f"Approved {len(st.session_state.approval[1])} simulated containment action(s).")
    else:
        st.error("Containment plan rejected. No simulated action was approved.")
    if job["report"]:
        st.subheader("Final incident report")
        st.markdown(job["report"])
        st.download_button("Download Markdown report", job["report"], "cyber_forge_incident_report.md", "text/markdown")

if not job["done"]:
    time.sleep(0.5)
    st.rerun()

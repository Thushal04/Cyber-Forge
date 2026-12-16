"""CYBER-FORGE Commander UI. Run from the repo root:  streamlit run ui/app_new.py
Needs ui/theme.py and ui/hero.jpg next to this file."""
import math
import sys
import threading
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import theme  # noqa: E402

st.set_page_config(page_title="CYBER-FORGE Commander", page_icon="🛡️", layout="wide")
theme.inject()
# ---------------------------------------------------------------- intro video (plays once per session)
INTRO = """<style>
.intro{position:fixed;inset:0;z-index:99999;background:#000;pointer-events:none;animation:introfade .9s ease 6.2s forwards}
.intro video{width:100%;height:100%;object-fit:cover}
@keyframes introfade{to{opacity:0;visibility:hidden}}
</style><div class="intro"><video autoplay muted playsinline preload="auto"><source src="app/static/intro.mp4" type="video/mp4"></video></div>"""
if not st.session_state.get("intro_done") and (Path(__file__).parent / "static" / "intro.mp4").exists():
    st.session_state.intro_done = True
    st.markdown(INTRO, unsafe_allow_html=True)


# ---------------------------------------------------------------- mock engine
def mock_respond(logs, job):
    def add(p, c, t):
        with job["lock"]:
            job["tree"].append((p, c, t))

    def find(role, node, text):
        with job["lock"]:
            job["memory"].append({"role": role, "finding": text, "node": node})

    n = len(logs.splitlines())
    job["stage"] = "Brain triaging"
    time.sleep(1)
    add("root", "brain", "Suspected ransomware")
    job["severity"] = 4
    job["stage"] = "Investigating"
    for r in ["Log-Forensics Agent", "Network Agent", "Code-Audit Agent"]:
        add("brain", r, "investigate")
        time.sleep(0.6)
    w = min(max(math.ceil(n / 150), 8), 9)
    sc = f"SCALE UP: {w} workers"
    add("brain", sc, f"{n} events")
    for i in range(w):
        add(sc, f"worker-{i + 1}@{['ASUS', 'Intel', 'Ryzen'][i % 3]}", "log chunk")
        time.sleep(0.4)
    find("Log-Forensics", "worker-1", "Brute force on WEB-PORTAL from 185.220.101.47, then admin login")
    find("Network", "network", "Lateral movement to HIS-DB01 and PACS-SRV via svc_backup2")
    find("Code-Audit", "code-audit", "Unsanitised SQL query in /patient/search (CWE-89)")
    job["stage"] = "Verifier checking"
    add("brain", "Verifier Agent", "cross-check")
    time.sleep(1)
    add("brain", "Containment Agent", "propose isolation")
    job["plan"] = ("1. Isolate HIS-DB01 and PACS-SRV\n2. Block IP 185.220.101.47\n3. Disable account svc_backup2")
    job["stage"] = "Awaiting approval"
    job["awaiting"] = True
    job["event"].wait()
    job["awaiting"] = False
    job["stage"] = "Building patch"
    add("brain", "Patch-Builder Agent", "write fix")
    time.sleep(1)
    job["patch"] = "cur.execute('SELECT * FROM patients WHERE id = ?', (pid,))"
    add("brain", "Comms Agent", "incident report")
    time.sleep(1)
    job["report"] = ("### Incident report (mock)\n**Root cause:** SQL injection in `/patient/search`\n\n"
                     f"**Containment approved by human:** {job.get('decision')}")
    job["stage"] = "Done"


# ---------------------------------------------------------------- real engine
def real_respond(logs, job):
    from engine import engine as eng

    if job["host"]:
        for node in [eng.BRAIN_NODE] + list(eng.WORKER_NODES):
            if "localhost" in node["host"] or "127.0.0.1" in node["host"]:
                node["host"] = job["host"]
    job["on_decision"] = eng.approve
    stop = threading.Event()

    def copy_state():
        with job["lock"]:
            job["tree"][:] = list(eng.tree)
            job["memory"][:] = list(eng.memory)
            job["stage"] = eng.status.get("stage", "")
            job["severity"] = eng.status.get("severity", 0)
            job["plan"] = eng.status.get("containment_plan", "")
            job["awaiting"] = eng.status.get("approval") == "pending"

    def mirror():
        while not stop.is_set():
            copy_state()
            time.sleep(0.4)

    threading.Thread(target=mirror, daemon=True).start()
    try:
        job["report"] = eng.run_incident(logs, str(ROOT / "data" / "vulnerable_app.py"))
    finally:
        stop.set()
        copy_state()
        job["awaiting"] = False
    try:
        job["patch"] = Path(eng.PATCH_OUT).read_text()
    except Exception:
        pass


def run_job(job, logs, use_mock):
    try:
        (mock_respond if use_mock else real_respond)(logs, job)
    except Exception as e:
        job["error"] = f"{type(e).__name__}: {e}"
    job["done"] = True


def load_logs(size, uploaded):
    if uploaded is not None:
        return uploaded.getvalue().decode("utf-8", errors="ignore")
    p = ROOT / "data" / f"attack_logs_{size}.txt"
    if p.exists():
        return p.read_text()
    return "\n".join(f"2026-12-15 02:00:{i % 60:02d} INFO HOST-{i % 9} system: ok" for i in range(size))


# ---------------------------------------------------------------- sidebar
job = st.session_state.get("job")
running = bool(job) and not job["done"]
st.sidebar.title("🛡️ CYBER-FORGE")
use_mock = st.sidebar.checkbox("Use mock engine", value=True, help="Untick to use engine/engine.py")
size = st.sidebar.select_slider("Attack intensity (events)", options=[100, 500, 5000], value=100)
host = st.sidebar.text_input("Ollama server (ASUS)", placeholder="http://192.168.x.x:11434",
                             help="Leave empty to use the host written in engine.py")
uploaded = st.sidebar.file_uploader("...or upload a log file", type=["txt", "log"])
start = st.sidebar.button("🚨 Launch attack simulation", type="primary", use_container_width=True, disabled=running)

if start:
    logs = load_logs(size, uploaded)
    ev = threading.Event()
    alerts = [l for l in logs.splitlines() if " ALERT " in l or " CRITICAL " in l][:30]
    job = {"tree": [], "memory": [], "stage": "Starting", "severity": 0, "plan": "", "awaiting": False,
           "decision": None, "report": "", "patch": "", "done": False, "error": None,
           "lock": threading.Lock(), "events": len(logs.splitlines()), "host": host.strip(),
           "event": ev, "ticker": alerts}
    job["on_decision"] = lambda d: ev.set()
    st.session_state.job = job
    threading.Thread(target=run_job, args=(job, logs, use_mock), daemon=True).start()

# ---------------------------------------------------------------- main
theme.hero()
if not job:
    theme.ticker(["Standing by for incident data"])
    st.info("Pick an attack intensity in the sidebar and click **Launch attack simulation**.")
    st.stop()

with job["lock"]:
    tree, memory = list(job["tree"]), list(job["memory"])
theme.ticker(job["ticker"] or ["Standing by"])
theme.badges(job["events"], len({c for _, c, _ in tree}), len(memory), job["severity"], job["stage"])

st.subheader("Live agent tree")
st.graphviz_chart(theme.make_dot(tree), use_container_width=True)
st.subheader("Agent findings")
if not memory:
    st.write("Waiting for agents...")
for m in memory:
    with st.expander(f"{m['role']}  ·  {m['node']}"):
        st.write(m["finding"])

if job["error"]:
    st.error(f"Engine error: {job['error']}")
    st.stop()

if job["awaiting"] and not job["done"]:
    st.subheader("⚠️ Containment plan: human approval required")
    st.markdown(job["plan"])
    c1, c2 = st.columns(2)
    if c1.button("✅ Approve", type="primary"):
        job["decision"], job["awaiting"] = True, False
        job["on_decision"](True)
        st.rerun()
    if c2.button("❌ Reject"):
        job["decision"], job["awaiting"] = False, False
        job["on_decision"](False)
        st.rerun()
    st.stop()

if not job["done"]:
    time.sleep(0.8)
    st.rerun()

if job["decision"] is False:
    st.warning("Containment was rejected by the human operator.")
else:
    st.success("Containment approved by human operator (simulated execution).")
if job["patch"]:
    with st.expander("🩹 Patch written by the Patch-Builder agent"):
        st.code(job["patch"], language="python")
st.subheader("Final incident report")
st.markdown(job["report"])
st.download_button("Download report", job["report"], file_name="incident_report.md")

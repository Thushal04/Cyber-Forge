import math
import random
import threading
import time

import streamlit as st

st.set_page_config(page_title="CYBER-FORGE Commander", page_icon="🛡️", layout="wide")


# ---------------------------------------------------------------- mock engine
def mock_respond(logs, severity, job):
    def add(parent, child, task):
        with job["lock"]:
            job["tree"].append((parent, child, task))

    def find(role, node, text):
        with job["lock"]:
            job["memory"].append({"role": role, "finding": text, "node": node})

    n_events = len(logs.splitlines())
    time.sleep(1)
    for role, task in [
        ("Log-Forensics", "find entry point"),
        ("Network-Agent", "trace lateral movement"),
        ("Code-Audit", "find exploited bug"),
    ]:
        add("Brain", role, task)
        time.sleep(0.6)

    workers = min(max(math.ceil(n_events / 150), severity * 2), 9)
    add("Log-Forensics", f"SCALE UP x{workers}", f"{n_events} events")
    time.sleep(0.6)
    nodes = ["ASUS-GPU", "Intel-laptop", "Ryzen-laptop"]
    for i in range(workers):
        add(f"SCALE UP x{workers}", f"worker-{i + 1}@{nodes[i % 3]}", "log chunk")
        time.sleep(0.4)

    find("Log-Forensics", "worker-1", "Brute force on WEB-PORTAL from 185.220.101.47, then admin login")
    find("Log-Forensics", "worker-2", "SQL injection + shell.php upload on WEB-PORTAL")
    find("Network-Agent", "Network-Agent", "Lateral movement WEB-PORTAL -> HIS-DB01, PACS-SRV via svc_backup2")
    find("Code-Audit", "Code-Audit", "Unsanitised SQL query in /patient/search (CWE-89)")
    time.sleep(1)

    for role, task in [("Patch-Builder", "write fix"), ("Verifier", "cross-check findings"),
                       ("Comms-Agent", "write incident report")]:
        add("Brain", role, task)
        time.sleep(0.6)

    job["actions"] = [
        "Isolate HIS-DB01 and PACS-SRV from the network",
        "Block IP 185.220.101.47 at the firewall",
        "Disable account svc_backup2",
        "Deploy parameterised-query patch to WEB-PORTAL",
    ]
    job["report"] = (
        "### Incident Report\n"
        "**Severity:** CRITICAL (ransomware)\n\n"
        "**Timeline**\n"
        "1. Brute-force then admin login on WEB-PORTAL\n"
        "2. SQL injection and web shell upload\n"
        "3. New admin account svc_backup2 created on AD-DC01\n"
        "4. Lateral movement to HIS-DB01 and PACS-SRV\n"
        "5. Backups deleted, 6,500 files encrypted, 2.3GB exfiltrated\n\n"
        "**Root cause:** SQL injection in `/patient/search`\n\n"
        "**Status:** patch verified in sandbox. Awaiting human approval for containment."
    )


def real_respond(logs, severity, job):
    from engine import engine as eng

    stop = threading.Event()

    def mirror():
        while not stop.is_set():
            with job["lock"]:
                job["tree"][:] = list(eng.tree)
                job["memory"][:] = list(eng.memory)
            time.sleep(0.4)

    threading.Thread(target=mirror, daemon=True).start()
    try:
        job["report"] = eng.respond(logs)
    finally:
        stop.set()
        with job["lock"]:
            job["tree"][:] = list(eng.tree)
            job["memory"][:] = list(eng.memory)
    job["actions"] = getattr(eng, "actions", [
        "Isolate affected hosts", "Block attacker IP", "Disable compromised accounts"])


def run_job(job, logs, severity, use_mock):
    try:
        (mock_respond if use_mock else real_respond)(logs, severity, job)
    except Exception as e:
        job["error"] = str(e)
    job["done"] = True


# ---------------------------------------------------------------- helpers
def make_dot(tree):
    lines = ['digraph G { rankdir=TB; bgcolor="transparent";',
             'node [shape=box, style="rounded,filled", fontname="Helvetica", fontcolor="white", color="#2d3748"];',
             'edge [color="#718096"];',
             '"Brain" [fillcolor="#e53e3e", fontsize=16];']
    for parent, child, task in tree:
        p, c = str(parent).replace('"', "'"), str(child).replace('"', "'")
        color = "#dd6b20" if c.startswith("SCALE") else ("#2b6cb0" if "@" not in c else "#2f855a")
        lines.append(f'"{c}" [fillcolor="{color}"];')
        lines.append(f'"{p}" -> "{c}" [label="{str(task)[:22]}", fontsize=9, fontcolor="#a0aec0"];')
    lines.append("}")
    return "\n".join(lines)


def path_choice_size(p):
    digits = "".join(ch for ch in p if ch.isdigit())
    return int(digits) if digits else 500


def load_logs(path_choice, uploaded):
    if uploaded is not None:
        return uploaded.getvalue().decode("utf-8", errors="ignore")
    try:
        with open(path_choice, "r") as f:
            return f.read()
    except FileNotFoundError:
        return "\n".join(f"2026-12-15 02:00:{i % 60:02d} INFO HOST-{i % 9} system: ok"
                         for i in range(path_choice_size(path_choice)))


# ---------------------------------------------------------------- sidebar
st.sidebar.title("🛡️ CYBER-FORGE")
st.sidebar.caption("Sovereign offline AI defense swarm")
use_mock = st.sidebar.checkbox("Use mock engine", value=True,
                               help="Untick when the real engine is ready")
size = st.sidebar.select_slider("Attack intensity (events)", options=[100, 500, 5000], value=500)
severity = st.sidebar.slider("Severity (Brain triage)", 1, 5, 4)
uploaded = st.sidebar.file_uploader("...or upload your own log file", type=["txt", "log"])
start = st.sidebar.button("🚨 Launch attack simulation", type="primary", use_container_width=True)

# ---------------------------------------------------------------- main
st.title("CYBER-FORGE Commander")
st.caption("A Brain model spawns specialist AI agents as the attack grows. Fully local, no data leaves the building.")

if start:
    logs = load_logs(f"data/attack_logs_{size}.txt", uploaded)
    job = {"tree": [], "memory": [], "actions": [], "report": "", "done": False,
           "error": None, "lock": threading.Lock(), "events": len(logs.splitlines()),
           "t0": time.time()}
    st.session_state.job = job
    st.session_state.approved = False
    threading.Thread(target=run_job, args=(job, logs, severity, use_mock), daemon=True).start()

job = st.session_state.get("job")

if not job:
    st.info("Pick an attack intensity in the sidebar and click **Launch attack simulation**.")
    st.stop()

m1, m2, m3, m4 = st.columns(4)
col_graph, col_find = st.columns([3, 2])
col_graph.subheader("Live agent tree")
col_find.subheader("Agent findings (shared memory)")
ph_metrics = (m1.empty(), m2.empty(), m3.empty(), m4.empty())
ph_graph = col_graph.empty()
ph_find = col_find.empty()


def draw():
    with job["lock"]:
        tree, memory = list(job["tree"]), list(job["memory"])
    agents = len({c for _, c, _ in tree})
    ph_metrics[0].metric("Events", job["events"])
    ph_metrics[1].metric("Agents spawned", agents)
    ph_metrics[2].metric("Findings", len(memory))
    ph_metrics[3].metric("Status", "Done" if job["done"] else "Running")
    ph_graph.graphviz_chart(make_dot(tree), use_container_width=True)
    with ph_find.container():
        if not memory:
            st.write("Waiting for agents...")
        for m in memory:
            st.markdown(f"**{m['role']}** `{m['node']}`  \n{m['finding']}")


while not job["done"]:
    draw()
    time.sleep(0.6)
draw()

if job["error"]:
    st.error(f"Engine error: {job['error']}")
    st.stop()

st.divider()
st.subheader("⚠️ Containment plan: human approval required")
chosen = [a for a in job["actions"] if st.checkbox(a, value=True, key=f"act_{a}")]
c1, c2 = st.columns(2)
if c1.button("✅ Approve selected actions", type="primary"):
    st.session_state.approved = True
if c2.button("❌ Reject"):
    st.session_state.approved = False

if st.session_state.get("approved"):
    st.success(f"Approved {len(chosen)} action(s). Executing in sandbox (simulated).")
    st.subheader("Final incident report")
    st.markdown(job["report"])
    st.download_button("Download report", job["report"], file_name="incident_report.md")
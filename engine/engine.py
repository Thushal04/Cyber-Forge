"""CYBER-FORGE engine (Person 1). Lives in engine/engine.py
UI contract: tree, memory, actions (lists), redteam (dict), status (dict),
respond(logs) -> report string, baseline(logs) -> single-model answer."""
import json, math, os, re, socket, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import ollama

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CODE_PATH = os.path.join(DATA, "vulnerable_app.py")
PATCH_OUT = os.path.join(DATA, "patched_by_agent.py")
FALLBACK_PATCH = os.path.join(DATA, "vulnerable_app_patched.py")
EXPLOIT = os.path.join(DATA, "exploit.py")

# ---- CONFIG: add your teammates' laptops here once tested ----
BRAIN_NODE = {"name": "ASUS-GPU", "host": "http://localhost:11434", "model": "llama3.2:3b"}
WORKER_NODES = [
    {"name": "ASUS-GPU", "host": "http://localhost:11434", "model": "llama3.2:3b"},
    # {"name": "Intel-laptop", "host": "http://192.168.x.x:11434", "model": "llama3.2:1b"},
    # {"name": "Ryzen-laptop", "host": "http://192.168.x.x:11434", "model": "llama3.2:1b"},
]
CHUNK_LINES = 150
MIN_CHUNK = 20
MAX_WORKERS = 9
NUM_CTX = 8192            # context window for every call (same value = no model reloads)
MAX_PROMPT_LINES = 150    # most log lines a single worker prompt may carry
BASELINE_CHARS = 20000    # what a single model gets to read in the "one AI" comparison

tree, memory, actions = [], [], []
redteam = {}
status = {"stage": "idle", "approval": None, "severity": 4}
lock = threading.Lock()
_approval_event = threading.Event()


def log_tree(parent, child, task):
    with lock:
        tree.append((parent, child, task))
    print(f"[tree] {parent} -> {child} ({task})", flush=True)


def add_memory(role, node, text):
    with lock:
        memory.append({"role": role, "finding": text, "node": node})


def ask(node, prompt):
    """One model call, retried once (a GPU hiccup should not kill the demo)."""
    last = None
    for _ in range(2):
        try:
            r = ollama.Client(host=node["host"], timeout=300).chat(
                model=node["model"], messages=[{"role": "user", "content": prompt}],
                options={"num_ctx": NUM_CTX})
            return r["message"]["content"]
        except Exception as e:
            last = e
            time.sleep(3)
    raise last


def parse_json(text, fallback):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0))
    except Exception:
        return fallback


# ---------- Log helpers (plain Python, no model) ----------
EXTERNAL_SRC = re.compile(r"src=(?!10\.)\d{1,3}(?:\.\d{1,3}){3}")


def level(line):
    p = line.split()
    return p[2] if len(p) > 2 else ""


def is_key(line):
    """ALERT / CRITICAL lines, plus anything coming from an external address."""
    return level(line) in ("ALERT", "CRITICAL") or bool(EXTERNAL_SRC.search(line))


def is_interesting(line):
    """Everything except routine INFO noise."""
    return level(line) != "INFO" or bool(EXTERNAL_SRC.search(line))


def key_lines(logs):
    return [l for l in logs.splitlines() if is_key(l)]


def fmt_timeline(evidence):
    out = []
    for l in evidence.splitlines():
        p = l.split(" ", 3)
        out.append(f"* **{p[1]}** `{p[2]}` {p[3]}" if len(p) == 4 else "* " + l)
    return "\n".join(out)


# ---------- Brain ----------
def triage(logs):
    status["stage"] = "Brain triaging"
    sample = "\n".join(key_lines(logs)[:40]) or logs[:3000]
    out = ask(BRAIN_NODE, 'You are an incident commander. Reply ONLY with JSON '
              '{"severity": 1-5, "summary": "..."}.\nAlerts:\n' + sample)
    result = parse_json(out, {"severity": 4})
    try:
        status["severity"] = max(1, min(5, int(result.get("severity", 4))))
    except Exception:
        status["severity"] = 4
    return result


def decide_scale(n_events, severity):
    return min(max(math.ceil(n_events / CHUNK_LINES), severity * 2), MAX_WORKERS)


# ---------- Agents ----------
def _chunk_worker(role, persona, chunk, i, parent):
    node = WORKER_NODES[i % len(WORKER_NODES)]
    name = f"worker-{i + 1}@{node['name']}"
    log_tree(parent, name, "log chunk")
    lines = [l for l in chunk if is_interesting(l)][:MAX_PROMPT_LINES]
    if not lines:
        out = "No suspicious events in this chunk."
    else:
        prompt = (f"You are a {persona}. From these logs, list ONLY suspicious events and the "
                  "likely attack steps, in 3-5 short bullets:\n" + "\n".join(lines))
        try:
            out = ask(node, prompt)
        except Exception:                       # remote laptop down? fall back to local
            out = ask(WORKER_NODES[0], prompt)
    add_memory(role, name, out)
    return out


def scale_and_run(role, persona, logs):
    lines = logs.splitlines()
    n = decide_scale(len(lines), status["severity"])
    n = max(1, min(n, len(lines) // MIN_CHUNK))
    size = math.ceil(len(lines) / n)
    chunks = [lines[i:i + size] for i in range(0, len(lines), size)]
    scale_node = f"SCALE UP x{len(chunks)}"
    log_tree(role, scale_node, f"{len(lines)} events")
    with ThreadPoolExecutor(max_workers=len(chunks)) as ex:
        results = list(ex.map(
            lambda a: _chunk_worker(role, persona, a[1], a[0], scale_node), enumerate(chunks)))
    results = [r for r in results if not r.startswith("No suspicious")] or results[:1]
    return ask(BRAIN_NODE, f"Merge these {role} findings into one short list of bullets:\n"
               + "\n---\n".join(results))


def network_agent(logs):
    key = key_lines(logs)
    warn = [l for l in logs.splitlines() if level(l) == "WARN" and l not in key]
    out = ask(WORKER_NODES[0], "You are a network analyst. From these alerts, identify the attacker IP, "
              "lateral movement between hosts, and data exfiltration. 3-5 short bullets:\n"
              + "\n".join((key + warn[:60])[:MAX_PROMPT_LINES]))
    add_memory("Network-Agent", "Network-Agent", out)
    return out


def code_audit(code_path):
    code = open(code_path, encoding="utf-8").read()
    out = ask(WORKER_NODES[0], "You are a code security auditor. Name the vulnerability, give the CWE "
              "and quote the exact vulnerable line. Be short.\n\n" + code)
    add_memory("Code-Audit", "Code-Audit", out)
    return out, code


def patch_builder(code, audit):
    out = ask(BRAIN_NODE, "Fix the SQL injection in this Flask app using a parameterized query. Keep every "
              "route and the app.run line unchanged. Return ONLY the full corrected Python file inside "
              "one ```python block.\n\nAUDIT:\n" + audit + "\n\nCODE:\n" + code)
    m = re.search(r"```python\n(.*?)```", out, re.S)
    fixed = m.group(1) if m else out
    with open(PATCH_OUT, "w", encoding="utf-8") as f:
        f.write(fixed)
    add_memory("Patch-Builder", "Patch-Builder", f"Fixed code written to {os.path.basename(PATCH_OUT)}")


# ---------- Red-team verifier: re-attack the app, before and after the patch ----------
def _port_open():
    try:
        socket.create_connection(("127.0.0.1", 5000), timeout=0.5).close()
        return True
    except OSError:
        return False


def _attack(app_path):
    """Start an app, wait until it answers, run exploit.py, return BREACHED / BLOCKED / ERROR."""
    if _port_open():
        print("[red-team] port 5000 is already in use; stop the other app first", flush=True)
        return "ERROR"
    db = os.path.join(DATA, "hospital.db")
    try:
        if os.path.exists(db):
            os.remove(db)
    except OSError:
        pass
    # Never set Werkzeug's internal reloader variables: that crashes Flask with
    # KeyError: 'WERKZEUG_SERVER_FD'. Flask manages them itself in debug mode.
    env = os.environ.copy()
    env.pop("WERKZEUG_RUN_MAIN", None)
    env.pop("WERKZEUG_SERVER_FD", None)
    proc = subprocess.Popen([sys.executable, app_path], cwd=DATA, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    try:
        up = False
        for _ in range(20):
            if proc.poll() is not None:
                break
            if _port_open():
                up = True
                break
            time.sleep(0.5)
        if not up:
            err = proc.stderr.read() if proc.poll() is not None else "timed out"
            print(f"[red-team] app did not start: {err[-300:]}", flush=True)
            return "ERROR"
        r = subprocess.run([sys.executable, EXPLOIT], cwd=DATA,
                           capture_output=True, text=True, timeout=30)
        if "BREACHED" in r.stdout:
            return "BREACHED"
        if "BLOCKED" in r.stdout:
            return "BLOCKED"
        print(f"[red-team] exploit output: {r.stdout[-200:]} {r.stderr[-300:]}", flush=True)
        return "ERROR"
    except Exception as e:
        print(f"[red-team] {e}", flush=True)
        return "ERROR"
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        time.sleep(1)


def red_team():
    log_tree("Brain", "Red-Team-Verifier", "re-attack patched app")
    before = _attack(CODE_PATH)
    after = _attack(PATCH_OUT)
    used = "AI-generated patch"
    if after != "BLOCKED" and os.path.exists(FALLBACK_PATCH):
        after = _attack(FALLBACK_PATCH)
        used = "backup patch (AI patch did not hold)"
    redteam.update(before=before, after=after, patch=used)
    add_memory("Red-Team-Verifier", "Red-Team-Verifier",
               f"Exploit against original app: {before}. Exploit against patched app: {after} ({used}).")
    return before, after, used


def build_actions(evidence):
    """Containment actions built from the real evidence, not from model guesses."""
    hosts, ips, accts = [], set(), []
    for l in evidence.splitlines():
        p = l.split()
        if len(p) > 3 and p[3] not in hosts:
            hosts.append(p[3])
        ips.update(ip for ip in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", l)
                   if not ip.startswith("10."))
        for a in re.findall(r"\bsvc_\w+", l):
            if a not in accts:
                accts.append(a)
    out = []
    if hosts:
        out.append("Isolate from the network: " + ", ".join(hosts))
    out += [f"Block IP {ip} at the firewall" for ip in sorted(ips)]
    out += [f"Disable account {a}" for a in accts]
    out.append("Deploy the verified patch to the vulnerable web application")
    return out


# ---------- Optional true approval gate (UI calls approve) ----------
def approve(decision: bool):
    status["approval"] = bool(decision)
    _approval_event.set()


def _wait_for_approval():
    status["stage"] = "Waiting for human approval"
    status["approval"] = "pending"
    _approval_event.clear()
    _approval_event.wait()
    return status["approval"] is True


# ---------- Main pipeline ----------
def run_incident(logs, code_path=CODE_PATH, require_approval=False):
    tree.clear(); memory.clear(); actions.clear(); redteam.clear()
    status.update(stage="Brain triaging", approval=None)
    triage(logs)
    # Ground truth: the real alert lines, so agents can't invent facts
    evidence = "\n".join(key_lines(logs))[:6000]

    status["stage"] = "Investigating"
    log_tree("Brain", "Log-Forensics", "find entry point")
    log_tree("Brain", "Network-Agent", "trace lateral movement")
    log_tree("Brain", "Code-Audit", "find exploited bug")
    with ThreadPoolExecutor() as ex:
        f_log = ex.submit(scale_and_run, "Log-Forensics", "log forensics analyst", logs)
        f_net = ex.submit(network_agent, logs)
        f_code = ex.submit(code_audit, code_path)
        log_f, net_f = f_log.result(), f_net.result()
        audit, code = f_code.result()

    status["stage"] = "Verifying"
    log_tree("Brain", "Verifier", "cross-check findings")
    verified = ask(BRAIN_NODE,
                   "You are a verifier. Below is the EVIDENCE (real alert lines) and agent findings. "
                   "Keep ONLY findings supported by the evidence. Delete anything not in the evidence. "
                   "Output short bullets.\n\nEVIDENCE:\n" + evidence +
                   "\n\nLOG FINDINGS:\n" + log_f + "\n\nNETWORK FINDINGS:\n" + net_f +
                   "\n\nCODE FINDINGS:\n" + audit)
    add_memory("Verifier", "Verifier", verified)

    status["stage"] = "Containment plan"
    log_tree("Brain", "Containment", "propose isolation")
    actions.extend(build_actions(evidence))
    approved = _wait_for_approval() if require_approval else None

    status["stage"] = "Building patch"
    log_tree("Brain", "Patch-Builder", "write fix")
    patch_builder(code, audit)

    status["stage"] = "Red-team verifying patch"
    try:
        red_team()
    except Exception as e:
        add_memory("Red-Team-Verifier", "Red-Team-Verifier", f"Could not complete: {e}")

    status["stage"] = "Writing report"
    log_tree("Brain", "Comms-Agent", "write incident report")
    summary = ask(BRAIN_NODE,
                  "Write 2-3 plain sentences summarising this incident for management. No headings, no "
                  "bullets. Use ONLY hosts, IPs and accounts that appear in the EVIDENCE. Name the external "
                  "IP only as the source of the web-portal attack and the data transfer. Do not invent "
                  "anything.\n\nEVIDENCE:\n" + evidence + "\n\nVERIFIED FINDINGS:\n" + verified)
    summary = summary.split("## Timeline")[0].strip()
    summary = re.sub(r"^#+\s*Summary\s*", "", summary, flags=re.I).strip()
    narrative = "## Summary\n" + summary + "\n\n## Timeline\n" + fmt_timeline(evidence)
    hosts = sorted(set(re.findall(r"\b[A-Z]+(?:-[A-Z0-9]+)+\b", evidence)))
    ips = sorted({ip for ip in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", evidence)
                  if not ip.startswith("10.")})
    accts = sorted(set(re.findall(r"\bsvc_\w+", evidence)))
    if redteam:
        patch_section = (f"- Exploit against the original app: **{redteam['before']}**\n"
                         f"- Exploit against the patched app: **{redteam['after']}**\n"
                         f"- Patch used: {redteam['patch']}\n")
    else:
        patch_section = "- Patch generated; automated re-attack could not be completed.\n"
    vuln_line = next((l.strip() for l in code.splitlines()
                      if "SELECT" in l and ("+" in l or "{" in l or "%" in l)), "")
    cwe = "CWE-89 (SQL Injection)" if ("sql" in audit.lower() or "SELECT" in vuln_line) else "Vulnerability"
    root_cause = (f"**{cwe}** in `/patient/search`: user input is placed directly into the SQL query.\n\n"
                  f"```python\n{vuln_line}\n```") if vuln_line else audit.strip()
    contain = "\n".join(f"{i + 1}. {a}" for i, a in enumerate(actions))
    contain += ("\n\nStatus: approved by a human." if approved else
                "\n\nStatus: PROPOSED, awaiting human approval.")
    report = (
        "# Incident Report: Ransomware on Hospital Network\n"
        "**Date:** 2026-12-15  |  **Severity:** CRITICAL\n\n"
        + narrative.strip() + "\n\n"
        "## Affected Systems\n" + ", ".join(hosts) + "\n\n"
        "## Attacker Indicators\n- External IP: " + (", ".join(ips) or "none found") +
        "\n- Compromised or created accounts: " + (", ".join(accts) or "none found") + "\n\n"
        "## Root Cause (Code-Audit Agent)\n" + root_cause + "\n\n"
        "## Containment (human approval required)\n" + contain + "\n\n"
        "## Patch and Red-Team Verification\n" + patch_section
    )
    status["stage"] = "Done"
    return report


def respond(logs):
    """What the Streamlit UI calls."""
    return run_incident(logs)


def baseline(logs):
    """The 'why one AI fails' comparison: ONE small model, no swarm, reads what fits in its window."""
    return ask(WORKER_NODES[0], "You are a security analyst. Write an incident report (summary, timeline, "
               "affected systems, root cause, containment) for these logs:\n" + logs[:BASELINE_CHARS])


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else os.path.join(DATA, "attack_logs_100.txt")
    text = open(path, encoding="utf-8").read()
    if "--baseline" in sys.argv:
        print(baseline(text))
    else:
        print(respond(text))
        print("\nRED-TEAM RESULT:", redteam)
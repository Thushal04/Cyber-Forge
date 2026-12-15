import json, math, re, threading, itertools
from concurrent.futures import ThreadPoolExecutor
import ollama

# ---- CONFIG: change hosts to your laptops' IPs ----
BRAIN_NODE = {"host": "http://localhost:11434", "model": "llama3.1:8b"}
WORKER_NODES = [
    {"host": "http://localhost:11434", "model": "llama3.2:3b"},   # ASUS (GPU)
    # {"host": "http://192.168.x.x:11434", "model": "llama3.2:1b"},  # Intel laptop
    # {"host": "http://192.168.x.x:11434", "model": "llama3.2:1b"},  # Ryzen laptop
]
CHUNK_LINES = 150
MAX_WORKERS = 9
PATCH_OUT = "patched_by_agent.py"

tree, memory = [], []
status = {"stage": "idle", "approval": None, "severity": 0}
lock = threading.Lock()
_nodes = itertools.cycle(WORKER_NODES)
_approval_event = threading.Event()


def log_tree(parent, child, task):
    with lock:
        tree.append((parent, child, task))


def ask(node, prompt):
    client = ollama.Client(host=node["host"])
    r = client.chat(model=node["model"], messages=[{"role": "user", "content": prompt}])
    return r["message"]["content"]


def parse_json(text, fallback):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0))
    except Exception:
        return fallback


def triage(logs):
    status["stage"] = "Brain triaging"
    alerts = [l for l in logs.splitlines() if len(l.split()) > 2 and l.split()[2] in ("ALERT", "CRITICAL")]
    sample = "\n".join(alerts[:40]) or logs[:3000]
    out = ask(BRAIN_NODE,
              'You are an incident commander. Reply ONLY with JSON {"severity": 1-5, "summary": "..."}.\n'
              "Alerts:\n" + sample)
    result = parse_json(out, {"severity": 4, "summary": "Suspected multi-stage attack"})
    try:
        status["severity"] = int(result.get("severity", 4))
    except Exception:
        status["severity"] = 4
    return result


def decide_scale(n_events, severity):
    return min(max(math.ceil(n_events / CHUNK_LINES), severity * 2), MAX_WORKERS)


def _chunk_worker(role, chunk, parent):
    node = next(_nodes)
    name = f"{role}@{node['host'].split('//')[1].split(':')[0]}#{len(tree)}"
    log_tree(parent, name, f"{len(chunk)} lines")
    out = ask(node, f"You are a {role}. List only the suspicious events and likely attack steps:\n" + "\n".join(chunk))
    with lock:
        memory.append({"role": role, "finding": out, "node": name})
    return out


def scale_and_run(role, logs, parent):
    lines = logs.splitlines()
    n = decide_scale(len(lines), status["severity"])
    size = math.ceil(len(lines) / n)
    chunks = [lines[i:i + size] for i in range(0, len(lines), size)]
    log_tree("brain", f"SCALE UP: {len(chunks)} {role} workers", f"{len(lines)} events")
    with ThreadPoolExecutor(max_workers=len(chunks)) as ex:
        results = list(ex.map(lambda c: _chunk_worker(role, c, role), chunks))
    return ask(BRAIN_NODE, f"Merge these {role} findings into one concise list:\n" + "\n---\n".join(results))


def code_audit(code_path):
    code = open(code_path).read()
    log_tree("brain", "Code-Audit Agent", code_path)
    out = ask(WORKER_NODES[0], "You are a code security auditor. Find the vulnerability and quote the exact "
              "vulnerable line. Be short.\n\n" + code)
    with lock:
        memory.append({"role": "Code-Audit", "finding": out, "node": "code-audit"})
    return out, code


def patch_builder(code, audit):
    log_tree("brain", "Patch-Builder Agent", "write fixed code")
    out = ask(BRAIN_NODE, "Fix the vulnerability in this Flask app. Return ONLY the full corrected Python file "
              "inside one ```python block, nothing else.\n\nAUDIT:\n" + audit + "\n\nCODE:\n" + code)
    m = re.search(r"```python\n(.*?)```", out, re.S)
    fixed = m.group(1) if m else out
    open(PATCH_OUT, "w").write(fixed)
    with lock:
        memory.append({"role": "Patch-Builder", "finding": f"Wrote {PATCH_OUT}", "node": "patch"})
    return fixed


def approve(decision: bool):
    status["approval"] = bool(decision)
    _approval_event.set()


def wait_for_approval(plan_text):
    status["stage"] = "Waiting for human approval"
    status["approval"] = "pending"
    status["containment_plan"] = plan_text
    _approval_event.clear()
    _approval_event.wait()
    return status["approval"] is True


def run_incident(logs, code_path="vulnerable_app.py"):
    tree.clear(); memory.clear()
    t = triage(logs)
    log_tree("root", "brain", t.get("summary", ""))

    status["stage"] = "Investigating (parallel agents)"
    with ThreadPoolExecutor() as ex:
        f_log = ex.submit(scale_and_run, "Log-Forensics Agent", logs, "brain")
        f_net = ex.submit(scale_and_run, "Network Agent (lateral movement, bad IPs)", logs, "brain")
        f_code = ex.submit(code_audit, code_path)
        log_f, net_f = f_log.result(), f_net.result()
        audit, code = f_code.result()

    status["stage"] = "Verifier cross-checking"
    log_tree("brain", "Verifier Agent", "cross-check findings")
    findings = f"LOG:\n{log_f}\n\nNETWORK:\n{net_f}\n\nCODE:\n{audit}"
    verified = ask(BRAIN_NODE, "Cross-check these findings. Remove claims not supported by evidence and "
                   "note any contradictions:\n" + findings)

    status["stage"] = "Containment plan"
    log_tree("brain", "Containment Agent", "propose isolation")
    plan = ask(BRAIN_NODE, "Propose a short numbered containment plan (hosts to isolate, IPs to block, "
               "accounts to disable) based on:\n" + verified)
    approved = wait_for_approval(plan)

    status["stage"] = "Building patch"
    patch_builder(code, audit)

    status["stage"] = "Writing report"
    log_tree("brain", "Comms Agent", "incident report")
    report = ask(BRAIN_NODE, "Write an incident report with: summary, timeline, affected systems, root cause, "
                 f"containment (human approved: {approved}), patch applied, next steps.\n\n" + verified + "\n\nPLAN:\n" + plan)
    status["stage"] = "Done"
    return report


if __name__ == "__main__":
    import sys
    logs = open(sys.argv[1] if len(sys.argv) > 1 else "attack_logs_500.txt").read()

    def auto():
        while status["approval"] != "pending":
            pass
        approve(True)

    threading.Thread(target=auto, daemon=True).start()
    print(run_incident(logs))
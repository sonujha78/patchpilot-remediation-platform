import json, os, re, subprocess
from pathlib import Path
from typing import TypedDict
import psycopg, requests
from langgraph.graph import StateGraph, START, END

SERVICES = ["catalog", "orders", "notifications"]
IMAGE = "python:3.12-slim-bookworm"

class State(TypedDict, total=False):
    findings: list
    ok: bool
    log: str

def run(*cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr

def must(*cmd):
    code, out = run(*cmd)
    if code:
        raise RuntimeError(out[-2000:])
    return out

def ask(prompt):
    r = requests.post("http://127.0.0.1:11434/api/generate", timeout=600,
        json={"model": os.getenv("MODEL", "qwen2.5:3b"), "prompt": prompt, "stream": False})
    r.raise_for_status()
    return r.json()["response"].strip()

def in_python(service, script, *args):
    return ("docker", "run", "--rm", "-e", "PYTHONDONTWRITEBYTECODE=1",
            "-v", f"{Path.cwd()}:/repo:ro", "-w", f"/repo/services/{service}",
            IMAGE, "sh", "-c", script, "sh", *args)

def triage(state):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        rows = db.execute("SELECT service, package, fixed_in, cve FROM findings "
                          "WHERE priority='P1' AND fixed_in <> ''").fetchall()
    print(f"Triage: {len(rows)} P1 findings, {len({r[3] for r in rows})} unique CVEs")
    return {"findings": rows, "ok": bool(rows)}

def patch(state):
    os_pkgs = sorted({p for _, p, fix, _ in state["findings"] if "deb" in fix})
    if os_pkgs:
        df = Path("services/Dockerfile")
        line = ("RUN apt-get update && apt-get install -y --only-upgrade "
                f"{' '.join(os_pkgs)} && rm -rf /var/lib/apt/lists/*")
        if line not in df.read_text():
            df.write_text(df.read_text().replace("WORKDIR /app", f"{line}\nWORKDIR /app"))
    for s in SERVICES:
        specs = sorted({f"{p}>={fix.split(',')[0]}" for svc, p, fix, _ in state["findings"]
                        if svc == s and "deb" not in fix})
        if not specs:
            continue
        out = must(*in_python(s, 'pip install -q -r requirements.txt && '
                   'pip install -q -U fastapi "$@" && pip freeze', *specs))
        names = {"fastapi"} | {spec.split(">=")[0] for spec in specs}
        pins = [l for l in out.splitlines() if l.split("==")[0].lower() in names]
        req = Path(f"services/{s}/requirements.txt")
        keep = [l for l in req.read_text().splitlines() if l.split("==")[0] not in names]
        req.write_text("\n".join(pins + keep) + "\n")
        print(f"Patcher: {s} -> {pins}")
    return {}

def test(state):
    for s in SERVICES:
        code, out = run(*in_python(s, "pip install -q -r requirements.txt -r /repo/requirements-dev.txt "
                                      "&& python -m pytest -q -p no:cacheprovider"))
        print(f"Test {s}: {'pass' if code == 0 else 'FAIL'}")
        if code:
            return {"ok": False, "log": out[-3000:]}
    return {"ok": True}

def verify(state):
    for s in SERVICES:
        must("docker", "build", "-f", "services/Dockerfile", "-t", f"patchpilot-{s}:latest", f"services/{s}")
    must("bash", "platform/scan.sh")
    left = []
    for s, pkg, _, cve in state["findings"]:
        for m in json.loads(Path(f"reports/{s}.vulns.json").read_text())["matches"]:
            ids = [m["vulnerability"]["id"]] + [r["id"] for r in m.get("relatedVulnerabilities", [])]
            if cve in ids and m["artifact"]["name"] == pkg:
                left.append(f"{s}:{pkg}:{cve}")
    print(f"Verify: {len(left)} P1 findings remain")
    return {"ok": not left, "log": "\n".join(left)}

def analyse(state):
    print(state["log"])
    print("\nAnalyst:", ask("Explain this failure and suggest a fix in 5 lines:\n" + state["log"]))
    return {}

def open_pr(state):
    facts = "\n".join(f"- {s}: {p} {cve}, fixed in {fix}" for s, p, fix, cve in state["findings"])
    body = (ask("Summarise this security patch for a pull request in 4 lines. Use only these facts:\n" + facts)
            + "\n\n" + facts + "\n\nVerified: tests passed and rescan is clean for these findings.")
    branch = "fix/p1-" + re.sub(r"\D", "", must("date", "+%F-%H%M"))
    must("git", "switch", "-c", branch)
    must("git", "commit", "-am", "fix: remediate P1 vulnerabilities")
    must("git", "push", "-u", "origin", branch)
    print(must("gh", "pr", "create", "--base", "main", "--head", branch,
               "--title", "fix: remediate P1 vulnerabilities", "--body", body))
    return {}

g = StateGraph(State)
for f in (triage, patch, test, verify, analyse, open_pr):
    g.add_node(f.__name__, f)
g.add_edge(START, "triage")
g.add_conditional_edges("triage", lambda s: "patch" if s["ok"] else END)
g.add_edge("patch", "test")
g.add_conditional_edges("test", lambda s: "verify" if s["ok"] else "analyse")
g.add_conditional_edges("verify", lambda s: "open_pr" if s["ok"] else "analyse")
g.add_edge("analyse", END)
g.add_edge("open_pr", END)

if __name__ == "__main__":
    if must("git", "status", "--porcelain").strip():
        raise SystemExit("Commit or discard local changes first")
    g.compile().invoke({})

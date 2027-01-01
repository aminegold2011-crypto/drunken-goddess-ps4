import subprocess, os, sys

REPO = r"C:\dgps4-a45\repo"

def git(*args, check=True, binary=False):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=not binary)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr}")
    if binary:
        return r.stdout
    return r.stdout.strip() if isinstance(r.stdout, str) else r.stdout.decode("utf-8", "replace").strip()

P87 = git("rev-parse", "origin/agent-50/p87")
CAND = git("rev-parse", "origin/agent-2/p95")
MAIN = git("rev-parse", "origin/main")

helpers = {
    "agent-1": "origin/agent-1/help-p87",
    "agent-11": "origin/agent-11/help-p87",
    "agent-39": "origin/agent-39/help-p87",
    "agent-41": "origin/agent-41/help-p87",
    "agent-43": "origin/agent-43/help-p87",
    "agent-57": "origin/agent-57/help-p87",
}

for name, ref in helpers.items():
    tip = git("rev-parse", ref)
    mb = git("merge-base", ref, P87)
    print(f"\n=== {name} {ref} tip={tip[:10]} merge-base(p87)={mb[:10]} ===")
    log = git("log", "--oneline", f"{mb}..{tip}")
    print("commits since merge-base:")
    for l in log.splitlines():
        print("   ", l[:160])
    ns = git("diff", "--name-status", f"{mb}..{tip}")
    rows = [l.split("\t") for l in ns.splitlines() if l.strip()]
    print(f"changed files since merge-base: {len(rows)}")
    for row in rows:
        status = row[0]
        path = row[-1]
        # blob at helper tip
        def blob(ref, p):
            r = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", "--quiet", f"{ref}:{p}"], capture_output=True, text=True)
            return r.stdout.strip() if r.returncode == 0 else None
        hb = blob(ref, path)
        pb = blob(P87, path)
        cb = blob(CAND, path)
        if pb is None:
            state = "MISSING_IN_P87_HEAD"
        elif hb == pb:
            state = "IDENTICAL_IN_P87_HEAD"
        else:
            state = "DIFFERS_IN_P87_HEAD"
        cstate = ""
        if cb is None:
            cstate = "cand:MISSING"
        elif cb == hb:
            cstate = "cand:IDENTICAL"
        elif cb == pb:
            cstate = "cand:==p87head"
        else:
            cstate = "cand:DIFFERS"
        print(f"  {status:2s} {path}  h={hb[:10] if hb else None} p87={pb[:10] if pb else None} {state} {cstate}")

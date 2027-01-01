import subprocess, sys, os, json

REPO = r"C:\dgps4-a45\repo"

def git(*args, check=True):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr}")
    return r.stdout.strip()

def is_anc(a, b):
    return subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", a, b]).returncode == 0

P87 = git("rev-parse", "origin/agent-50/p87")
CAND = git("rev-parse", "origin/agent-2/p95")
MAIN = git("rev-parse", "origin/main")
print("P87 ", P87)
print("CAND", CAND)
print("MAIN", MAIN)

refs = git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin").splitlines()
for r in refs:
    short = r.replace("origin/", "")
    if "p87" in short.lower() and not short.startswith("helpers/") and not short.startswith("done/"):
        tip = git("rev-parse", r + "^{commit}")
        ahead = git("rev-list", "--count", f"{P87}..{tip}")
        subj = git("show", "-s", "--format=%ci %s", tip)
        print(f"BR {short:36s} tip={tip[:10]} aheadP87={ahead:>3s} ancCand={is_anc(tip,CAND)} ancP87={is_anc(tip,P87)} ancMain={is_anc(tip,MAIN)} :: {subj[:100]}")

print("---- helpers/p87 marker refs ----")
for r in refs:
    if r.startswith("origin/helpers/p87/") or r.startswith("origin/done/p87"):
        tip = git("rev-parse", r + "^{commit}")
        subj = git("show", "-s", "--format=%s", tip)
        print(f"MK {r.replace('origin/',''):32s} tip={tip[:10]} ancCand={is_anc(tip,CAND)} ancP87={is_anc(tip,P87)} :: {subj[:100]}")

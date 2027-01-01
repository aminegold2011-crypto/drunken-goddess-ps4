import subprocess, os, sys, hashlib, json

REPO = r"C:\dgps4-a45\repo"
def git(*args, binary=False):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=not binary)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr if binary else r.stderr.decode('utf-8','replace')}")
    if binary:
        return r.stdout
    return r.stdout.strip() if isinstance(r.stdout, str) else r.stdout.decode("utf-8", "replace").strip()

def blob(ref, path):
    r = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", "--quiet", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None

def blob_bytes(ref, path):
    r = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{ref}:{path}"], capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout

P87 = git("rev-parse", "origin/agent-50/p87")
CAND = git("rev-parse", "origin/agent-2/p95")
SRC = git("rev-parse", "5ad3c14a")
TAG = git("rev-parse", "35e15dee")
MAIN = git("rev-parse", "origin/main")
P16 = git("rev-parse", "7fbce423")

base = git("merge-base", P87, MAIN)
print("p87 slice base (merge-base with main):", base[:10])
commits = git("log", "--reverse", "--format=%H|%ci|%s", f"{base}..{P87}").splitlines()
print(f"p87 owner branch commits since base: {len(commits)}")
for c in commits:
    h, d, s = c.split("|", 2)
    print(f"  {h[:10]} {d} {s[:100]}")

# Files changed across the whole p87 branch (net)
ns = git("diff", "--name-status", f"{base}..{P87}").splitlines()
print(f"\np87 net changed files vs base: {len(ns)}")
for l in ns:
    print("  ", l)

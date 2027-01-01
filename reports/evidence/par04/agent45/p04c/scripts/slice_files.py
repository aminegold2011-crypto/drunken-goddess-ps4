import subprocess, os, sys, hashlib, json

REPO = r"C:\dgps4-a45\repo"
def git(*args, binary=False):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=not binary)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr}")
    if binary:
        return r.stdout
    return r.stdout.strip()

def blob(ref, path):
    r = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", "--quiet", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None

def sha256_blob(ref, path):
    r = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{ref}:{path}"], capture_output=True)
    if r.returncode != 0:
        return None, None
    return hashlib.sha256(r.stdout).hexdigest(), len(r.stdout)

P87 = git("rev-parse", "origin/agent-50/p87")
CAND = git("rev-parse", "origin/agent-2/p95")
SRC = git("rev-parse", "5ad3c14a")
TAG = git("rev-parse", "35e15dee")
MAIN = git("rev-parse", "origin/main")
P16 = git("rev-parse", "7fbce423")
P16BASE = git("rev-parse", "c108c543e0")

ns = git("diff", "--name-status", f"{P16BASE}..{P87}").splitlines()
files = []
for l in ns:
    parts = l.split("\t")
    files.append((parts[0], parts[-1]))
print(f"p87 slice (c108c543e0..385fbe40) changed files: {len(files)}")
refs = [("P87", P87), ("SRC5ad", SRC), ("CAND2c5", CAND), ("MAINeb3", MAIN), ("TAG35e", TAG), ("P167fb", P16)]
for st, p in files:
    row = []
    same = True
    base_blob = blob(P87, p)
    for name, ref in refs[1:]:
        b = blob(ref, p)
        if b is None:
            row.append(f"{name}=MISSING")
            same = False
        elif b == base_blob:
            row.append(f"{name}=same")
        else:
            row.append(f"{name}=DIFF")
            same = False
    flag = "" if same else "   <<<"
    print(f"{st} {p}{flag}")
    if not same:
        print("      " + " ".join(row))

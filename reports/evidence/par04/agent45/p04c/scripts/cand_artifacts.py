import subprocess, os, sys, hashlib, re

REPO = r"C:\dgps4-a45\repo"
def git(*args):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr.decode('utf-8','replace')}")
    return r.stdout

CAND = git("rev-parse", "origin/agent-2/p95").decode().strip()
ls = git("ls-tree", "-r", "-l", CAND).decode("utf-8", "replace").splitlines()
pat = re.compile(r"(p87|fam_runtime|fam_level|p16_agent12_fam|p16_agent15_fam|p16_agent37_fam|p16_agent59_fam|p87_agent|test_fam|r15_full_round|p16_agent15_fam_vectors)", re.I)
rows = []
for l in ls:
    meta, path = l.split("\t", 1)
    mode, typ, sha, size = meta.split()
    if pat.search(path):
        rows.append((path, sha, int(size) if size != "-" else -1))
print(f"p87/fam-related files in candidate {CAND[:10]}: {len(rows)}")
for path, sha, size in rows:
    b = git("cat-file", "blob", sha)
    h = hashlib.sha256(b).hexdigest()
    mark = ""
    if sha.startswith("cd39ced1"): mark += " [blob cd39ced1]"
    if path.endswith("r15_full_round_trace.txt"): mark += " [r15 golden]"
    print(f"{size:>9d} {h[:16]} blob={sha[:10]} {path}{mark}")

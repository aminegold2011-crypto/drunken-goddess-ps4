import subprocess, json, hashlib

REPO = r"C:\dgps4-a45\repo"
def git_bytes(spec):
    r = subprocess.run(["git", "-C", REPO, "cat-file", "blob", spec], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"{spec}: {r.stderr}")
    return r.stdout

SRC = "5ad3c14a"
CAND = "2c594d427ecd8ce812937b0572227aa940326d69"
P87 = "385fbe40a29e99262612b801a440b06528920ec8"
for p in ["data/gameplay/levels.json", "data/gameplay/fam_rules.json", "data/gameplay/skill_items.json", "data/gameplay/index.json"]:
    print("\n==", p)
    for ref in [P87, SRC, CAND]:
        b = git_bytes(f"{ref}:{p}")
        print(f"  {ref[:8]} size={len(b)} sha256={hashlib.sha256(b).hexdigest()[:16]} blob={subprocess.run(['git','-C',REPO,'rev-parse',f'{ref}:{p}'],capture_output=True,text=True).stdout.strip()[:10]}")
    a = json.loads(git_bytes(f"{SRC}:{p}"))
    b = json.loads(git_bytes(f"{CAND}:{p}"))
    print("  top keys:", sorted(a.keys()))
    for k in sorted(set(a) | set(b)):
        sa = json.dumps(a.get(k), sort_keys=True)
        sb = json.dumps(b.get(k), sort_keys=True)
        if sa != sb:
            print(f"  DIFF key '{k}': src={sa[:160]} cand={sb[:160]}")
        else:
            print(f"  same key '{k}'")
    # source refs
    for k in ("source", "sources"):
        if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
            for sk in sorted(set(a[k]) | set(b[k])):
                if a[k].get(sk) != b[k].get(sk):
                    print(f"    source.{sk}: {a[k].get(sk)} -> {b[k].get(sk)}")

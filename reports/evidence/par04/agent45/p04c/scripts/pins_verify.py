import subprocess, os, sys, hashlib, json

REPO = r"C:\dgps4-a45\repo"
def git(*args):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr.decode('utf-8','replace')}")
    return r.stdout

def rev(ref): return git("rev-parse", ref).decode().strip()
def blob_bytes(ref, path):
    r = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{ref}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None

REFS = {
    "P87": rev("origin/agent-50/p87"),
    "CAND": rev("origin/agent-2/p95"),
    "SRC5ad": rev("5ad3c14a"),
    "CAND_prev_4bf": rev("4bf6eace"),
    "CAND_prev_393": rev("393df311"),
    "P167fb": rev("7fbce423"),
    "TAG": rev("35e15dee"),
    "MAIN": rev("origin/main"),
}

claims = [
    ("analysis/gameplay/p87_fam_level_conformance.json", 121741, "4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414"),
    ("analysis/gameplay/p87_agent11_level_cost_disasm.json", 101826, "f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572"),
    ("analysis/gameplay/p87_agent39_level_cost_native.json", 258555, "8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515"),
    ("analysis/gameplay/p87_agent57_level_cost_native.json", 2641758, "22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3"),
    ("analysis/gameplay/p87_agent43_level_state_vectors.json", 261672, "f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a"),
    ("analysis/gameplay/p87_agent1_state_contract_evidence.json", 12867, "64f06b25825cf7fed07a9739fa53dab0b513205a6ab02e1bf47976050a28c289"),
]

print("== Report claimed artifact hashes vs blobs ==")
for path, csize, csha in claims:
    print(f"\n{path}\n  claimed size={csize} sha256={csha}")
    for name, ref in REFS.items():
        b = blob_bytes(ref, path)
        if b is None:
            print(f"  {name:14s} MISSING")
            continue
        s = hashlib.sha256(b).hexdigest()
        ok = "MATCH" if (s == csha and len(b) == csize) else ("sha-only" if s == csha else "DIFF")
        print(f"  {name:14s} size={len(b):>9d} sha256={s} {ok} blob={git('rev-parse', f'{ref}:{path}').decode().strip()[:10]}")

import subprocess, hashlib, json, re

REPO = r"C:\dgps4-a45\repo"

def git(*args, binary=False):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True)
    if r.returncode != 0:
        return None if binary else None
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")

def blob(ref, path):
    return git("cat-file", "blob", f"{ref}:{path}", binary=True)

def blob_id(ref, path):
    out = git("rev-parse", f"{ref}:{path}")
    return out.strip() if out else None

refs = {
    "p87head": "385fbe40a29e99262612b801a440b06528920ec8",
    "5ad": "5ad3c14af19980e608cbaf7f840f82773c52d967",
    "cand": "2c594d427ecd8ce812937b0572227aa940326d69",
    "393": "393df311",
    "4bf": "4bf6eace",
    "7fb": "7fbce423",
    "tag": "35e15dee",
    "main": "origin/main",
    "a900": "a900566a",
    "534": "534cdf28",
}

# slice list
slice_files = []
for line in open(r"C:\dgps4-a45\work\par04_a45\slice_files.txt", encoding="utf-8"):
    m = re.match(r"^[AM] (.+?)\s+<<<\s*$", line)
    if m:
        slice_files.append(m.group(1))
print("slice files:", len(slice_files))

def status_pair(a, b, files):
    same, diff, missing_a, missing_b = [], [], [], []
    for f in files:
        ia = blob_id(a, f)
        ib = blob_id(b, f)
        if ia is None and ib is None:
            missing_a.append(f)
        elif ia is None:
            missing_a.append(f)
        elif ib is None:
            missing_b.append(f)
        elif ia == ib:
            same.append(f)
        else:
            diff.append(f)
    return {"same": len(same), "diff": len(diff), "missing_a": len(missing_a), "missing_b": len(missing_b),
            "same_files": same, "diff_files": diff, "missing_a_files": missing_a, "missing_b_files": missing_b}

print("\n=== slice pairwise status ===")
for target in ("p87head", "5ad", "cand", "393", "4bf", "7fb", "tag", "main", "a900"):
    s = status_pair(refs["cand"], refs[target], slice_files)
    print(f"cand vs {target:6s}: same={s['same']} diff={s['diff']} missing_in_target={s['missing_b']} missing_in_cand={s['missing_a']}")

print("\n=== 5ad vs cand full diff ===")
d = git("diff", "--name-status", "5ad3c14a", "2c594d42")
lines = [l for l in d.splitlines() if l.strip()]
print("changed files:", len(lines))
intersect = [f for f in slice_files if any(l.split("\t", 1)[1] == f for l in lines)]
print("intersection with 59-file p87 slice:", len(intersect), intersect)
print("5ad p87 files identical to cand:", status_pair("5ad3c14a", "2c594d42", slice_files)["same"], "/", len(slice_files))

print("\n=== p87 head vs cand slice ===")
sp = status_pair("385fbe40", "2c594d42", slice_files)
print(f"same={sp['same']} diff={sp['diff']} missing_only_in_cand={len(sp['missing_b_files'])}")
print("DIFF vs p87 head files:")
for f in sp['diff_files']:
    print("  ", f)

print("\n=== added vs modified in slice (git diff --name-status c108c543e0 385fbe40) ===")
ns = git("diff", "--name-status", "c108c543e0", "385fbe40")
adds, mods = [], []
for line in ns.splitlines():
    parts = line.split("\t")
    if len(parts) == 2:
        if parts[0] == "A": adds.append(parts[1])
        elif parts[0] == "M": mods.append(parts[1])
print("A:", len(adds), "M:", len(mods))
for name, group in (("added", adds), ("modified", mods)):
    for target in ("5ad", "cand", "tag", "main"):
        s = status_pair("385fbe40", refs[target], group)
        print(f"  {name:8s} p87head vs {target:4s}: same={s['same']} diff={s['diff']} missing={s['missing_b']}")

print("\n=== tag vs cand full tree count ===")
d = git("diff", "--name-status", "35e15dee", "2c594d42")
print("tag..cand changed files:", len([l for l in d.splitlines() if l.strip()]))
s = status_pair("35e15dee", "2c594d42", slice_files)
print(f"tag vs cand slice: same={s['same']} diff={s['diff']} missing_in_tag={s['missing_a']} missing_in_cand={s['missing_b']}")

print("\n=== r15 trace stats ===")
for name in ("a900", "p87head", "534", "5ad", "cand", "7fb", "tag", "main"):
    ref = refs[name]
    b = blob(ref, "analysis/gameplay/r15_full_round_trace.txt")
    if b is None:
        print(f"{name:8s} MISSING"); continue
    txt = b.decode("utf-8", "replace")
    lines = txt.splitlines()
    # entries: lines starting with digits? inspect
    entry_lines = [l for l in lines if re.match(r"^\d+\|", l)]
    print(f"{name:8s} bytes={len(b)} sha256={hashlib.sha256(b).hexdigest()} short={hashlib.sha256(b).hexdigest()[:16]} lines={len(lines)} digit_pipe={len(entry_lines)} blob={blob_id(ref,'analysis/gameplay/r15_full_round_trace.txt')[:12]}")

print("\n=== trace first/last lines candidate ===")
b = blob(refs["cand"], "analysis/gameplay/r15_full_round_trace.txt").decode()
ls = b.splitlines()
print("first 2:", ls[:2])
print("last 2:", ls[-2:])

print("\n=== parentage / ancestry ===")
for name in ("p87head", "5ad", "cand", "393", "4bf", "7fb", "tag", "main"):
    ref = refs[name]
    out = git("show", "-s", "--format=%H%n%P%n%ci%n%s", ref)
    print(f"--- {name}: {out.strip()}")

def anc(a, b):
    return subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", a, b]).returncode == 0
for relation in [("p87head","5ad"),("p87head","cand"),("5ad","cand"),("5ad","tag"),("p87head","tag"),("p87head","main"),("cand","main"),("7fb","cand"),("tag","cand"),("393","cand"),("534","5ad")]:
    print(f"is {relation[0]} ancestor of {relation[1]}? {anc(refs[relation[0]], refs[relation[1]])}")

print("\n=== 534 merge parents diff vs p87head trace ===")
print("534 parents:", git("show", "-s", "--format=%P", "534cdf28").strip())

print("\n=== candidate tool pin search ===")
for f in ["tools/gameplay/p87_fam_level_conformance.py","tools/gameplay/p87_agent43_level_state_vectors.py","tools/rev/p87_agent57_level_cost_native.py","tools/gameplay/p87_agent1_state_contract_verify.py","tools/gameplay/p87_agent41_verify.py","tools/rev/p87_agent39_level_cost_native.py","tools/rev/p87_agent11_level_cost_probe.py"]:
    b = blob(refs["cand"], f)
    if b is None:
        print(f, "MISSING"); continue
    t = b.decode("utf-8", "replace")
    hits = []
    for m in re.finditer(r"[0-9a-f]{64}", t):
        h = m.group(0)
        if h in ("a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c",):
            line = t.count("\n", 0, m.start()) + 1
            hits.append((line, h[:12]))
    print(f, "old-levels-hash hits:", hits)

print("\n=== current candidate hashes of pinned files ===")
for rel in ["data/gameplay/levels.json","src/gameplay/fam_skill_runtime.cpp","src/gameplay/fam_skill_runtime.h","src/gameplay/fam_skill_runtime_data.inc","tools/gameplay/fam_runtime_model.py","analysis/gameplay/fam_runtime_recovered.json","CMakeLists.txt","src/gameplay/CMakeLists.txt","src/gameplay/main_game_session.cpp","src/gameplay/main_game_session.h","tests/gameplay/CMakeLists.txt","src/gameplay/p87_agent43_fam_level_state.cpp","src/gameplay/p87_agent43_fam_level_state.h"]:
    b = blob(refs["cand"], rel)
    print(f"{rel}: {hashlib.sha256(b).hexdigest() if b else 'MISSING'}")

"""Verify candidate overlay applies cleanly and reproduces the verified merged tree."""
import subprocess, shutil, json, hashlib, sys
from pathlib import Path

WORK = Path(r"C:\dgps4-a41\work\tam24")
REPO = Path(r"C:\dgps4-a41\repo")
CAND = REPO / "taming" / "wave3" / "candidate"
OVL = CAND / "taming-overrides"
TEST = WORK / "cand_apply_test"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

if TEST.exists():
    shutil.rmtree(TEST)
proj = TEST / "UnityProject"
proj.mkdir(parents=True)
out_manifest = TEST / "overlay-manifest.json"
r = subprocess.run([sys.executable, str(CAND / "scripts" / "taming" / "apply_taming_overlay.py"),
                    str(OVL), str(proj), "--manifest", str(out_manifest)], capture_output=True, text=True)
print("apply rc", r.returncode)
print(r.stdout[-800:])
print(r.stderr[-800:])
assert r.returncode == 0
om = json.loads(out_manifest.read_text(encoding="utf-8"))
print({k: om.get(k) for k in ("total_files", "total_bytes", "deleted", "already_missing") if k in om}, sorted(om.keys())[:12])

# all Assembly-CSharp .cs applied
applied_cs = sorted((proj / "Assets" / "Scripts" / "Assembly-CSharp").rglob("*.cs"))
print("applied Assembly-CSharp .cs:", len(applied_cs))
# all applied files hash-match overlay
mism = []
for p in sorted((OVL / "Assets").rglob("*")):
    if p.is_file():
        rel = p.relative_to(OVL)
        q = proj / rel
        if not q.exists() or sha(q) != sha(p):
            mism.append(rel.as_posix())
print("applied hash mismatches vs overlay:", len(mism), mism[:5])

# apply applied Assembly-CSharp .cs onto baseline_wave3 copy and compare to merged_tree
bt = TEST / "baseline_plus_candidate"
shutil.copytree(Path(r"C:\taming\baseline_wave3"), bt)
for p in applied_cs:
    rel = p.relative_to(proj / "Assets" / "Scripts" / "Assembly-CSharp")
    dst = bt / rel
    assert dst.exists(), rel
    dst.write_bytes(p.read_bytes())
mt = WORK / "final_verify" / "merged_tree"
diff_cs = []
for p in sorted(bt.rglob("*.cs")):
    rel = p.relative_to(bt)
    q = mt / rel
    if p.read_bytes() != q.read_bytes():
        diff_cs.append(rel.as_posix())
print("baseline+candidate vs verified merged_tree .cs diffs:", len(diff_cs), diff_cs[:5])
res = {"apply_rc": r.returncode, "overlay_files": len(om.get("files", om.get("applied", []))) if isinstance(om.get("files", om.get("applied", [])), list) else om.get("total_files"),
       "stdout_tail": r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "",
       "applied_cs": len(applied_cs), "applied_hash_mismatches": mism,
       "baseline_plus_candidate_vs_merged_tree_cs_diffs": diff_cs,
       "identical_to_verified_merged_tree": not diff_cs and not mism}
(TEST / "verify_candidate.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))

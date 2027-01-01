"""Single-file compile of helper-only OptionButtons.cs over baseline_wave3."""
import json, shutil, subprocess, sys, hashlib
from pathlib import Path
WORK = Path(r"C:\dgps4-a41\work\tam24")
BASE = Path(r"C:\taming\baseline_wave3")
COMPILE = Path(r"C:\taming\tools\compile_real.py")
OUT = WORK / "final_verify"
REL = "OptionButtons.cs"
FINAL = json.loads((WORK / "final_overrides.json").read_text(encoding="utf-8"))
rec = [r for r in FINAL if r["rel"] == REL][0]

def norm(js, src_name):
    for key in ("per_file_errors", "per_file_markers"):
        fixed = {}
        for k, v in js.get(key, {}).items():
            kk = k.replace("\\", "/")
            if kk.startswith(src_name + "/"): kk = kk[len(src_name) + 1:]
            elif "/" + src_name + "/" in kk: kk = kk.split("/" + src_name + "/", 1)[1]
            fixed[kk] = v
        js[key] = fixed
    return js

tree = OUT / "opt_solo_tree"
if tree.exists(): shutil.rmtree(tree)
shutil.copytree(BASE, tree)
(tree / REL).write_bytes(Path(rec["canonical_path"]).read_bytes())
js = OUT / "opt_solo.json"; log = OUT / "opt_solo.log"
r = subprocess.run([sys.executable, str(COMPILE), "--src", str(tree), "--log", str(log), "--json", str(js)], capture_output=True, text=True)
assert js.exists(), (r.stdout, r.stderr)
d = norm(json.loads(js.read_text(encoding="utf-8")), tree.name)
base = norm(json.loads((WORK / "baseline_check.json").read_text(encoding="utf-8")), "baseline_check")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
hard = {}
for p in tree.rglob("*.cs"):
    t = p.read_text(encoding="utf-8", errors="replace")
    c = sum(t.count(m) for m in HARD)
    if c: hard[p.relative_to(tree).as_posix()] = c
srcs = sorted(p.relative_to(BASE).as_posix() for p in BASE.rglob("*.cs"))
be, bm = base["per_file_errors"], base["per_file_markers"]
ae, am = d["per_file_errors"], d["per_file_markers"]
reg_e = [k for k in srcs if k != REL and ae.get(k, 0) > be.get(k, 0)]
reg_m = [k for k in srcs if k != REL and am.get(k, 0) > bm.get(k, 0)]
res = {
    "rel": REL, "task": rec["task"], "sha256": rec["sha256"], "bytes": rec["bytes"],
    "before": {"errors": be.get(REL, 0), "markers": bm.get(REL, 0), "hard": 0},
    "after": {"errors": ae.get(REL, 0), "markers": am.get(REL, 0), "hard": hard.get(REL, 0)},
    "tree_after": {"errors": d["errors"], "files_with_errors": d["files_with_errors"],
                   "markers_total": sum(am.values()), "hard_total": sum(hard.values())},
    "non_target_error_regressions": reg_e, "non_target_marker_regressions": reg_m,
    "clean_solo": ae.get(REL, 0) == 0 and am.get(REL, 0) == 0 and hard.get(REL, 0) == 0 and not reg_e and not reg_m and sum(hard.values()) == 0,
}
(OUT / "opt_solo_result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))

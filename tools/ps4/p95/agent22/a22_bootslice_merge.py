import json, os, shutil, subprocess
from pathlib import Path
P95 = Path(r"C:/dgps4-a22/work/p95")
EXTRACT = P95 / "merge_extract" / "uroot"
CLI = Path(r"C:/dgps4-a22/work/p93/bootslice_tool/dg_boot_slice_cli_a25.exe")
POS_OUT = P95 / "bootslice_pos"
NEG_ROOT = P95 / "bootslice_neg_uroot"
NEG_OUT = P95 / "bootslice_neg"
BOOT = [
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
]
def run(args, out_dir):
    if out_dir.exists(): shutil.rmtree(out_dir)
    r = subprocess.run([str(CLI)] + args, capture_output=True, text=True, timeout=600)
    sp = out_dir / "summary.json"
    s = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r, s
r, s = run(["--repo-root", str(EXTRACT), "--output-dir", str(POS_OUT), "--fresh", "--max-ticks", "12000", "--emit-golden", str(POS_OUT / "golden_emitted.txt")], POS_OUT)
print("POS rc=", r.returncode, "stdout_tail=", (r.stdout or "")[-300:].replace("\n"," | "))
if s: print("POS summary=", {k:s.get(k) for k in ("ok","reached_title","final_phase","phase","ticks","trace_hash","error","logo_uri") if k in s})
# negative control hardlink copy minus 3 boot pins
if NEG_ROOT.exists(): shutil.rmtree(NEG_ROOT)
NEG_ROOT.mkdir(parents=True)
n=0
for p in EXTRACT.rglob("*"):
    if p.is_dir(): continue
    rel = p.relative_to(EXTRACT).as_posix()
    if rel in BOOT: continue
    dst = NEG_ROOT / rel; dst.parent.mkdir(parents=True, exist_ok=True)
    os.link(p, dst); n+=1
r2, s2 = run(["--repo-root", str(NEG_ROOT), "--output-dir", str(NEG_OUT), "--fresh", "--max-ticks", "12000"], NEG_OUT)
print("NEG files=", n, "rc=", r2.returncode, "stdout_tail=", (r2.stdout or "")[-300:].replace("\n"," | "))
if s2: print("NEG summary=", {k:s2.get(k) for k in ("ok","reached_title","final_phase","phase","ticks","trace_hash","error","boot_error") if k in s2})
res = {"extract": str(EXTRACT), "positive": {"rc": r.returncode, "summary": s}, "negative_control": {"files": n, "rc": r2.returncode, "summary": s2}}
(P95/"bootslice_merge.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

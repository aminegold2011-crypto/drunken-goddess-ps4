import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a22\work\p93")
EXTRACT = ROOT / "build_final" / "package-work" / "extract" / "uroot"
CLI = ROOT / "bootslice_tool" / "dg_boot_slice_cli_a25.exe"
POS_OUT = ROOT / "bootslice_out_r2"
NEG_ROOT = ROOT / "bootslice_negctl_uroot"
NEG_OUT = ROOT / "bootslice_negctl_out"
BOOT = [
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
]

def run(args, out_dir):
    if out_dir.exists():
        shutil.rmtree(out_dir)
    r = subprocess.run([str(CLI)] + args, capture_output=True, text=True, timeout=300)
    summary = None
    sp = out_dir / "summary.json"
    if sp.is_file():
        summary = json.loads(sp.read_text(encoding="utf-8"))
    return r, summary

def main():
    # positive
    r, s = run(["--repo-root", str(EXTRACT), "--output-dir", str(POS_OUT), "--fresh", "--max-ticks", "12000",
                "--emit-golden", str(POS_OUT / "golden_emitted.txt")], POS_OUT)
    print("POSITIVE rc=", r.returncode)
    print("POSITIVE stdout:", (r.stdout or "")[-500:])
    print("POSITIVE stderr:", (r.stderr or "")[-300:])
    if s:
        keys = ["ok", "reached_title", "final_phase", "phase", "ticks", "trace_hash", "error", "logo_uri", "warnings"]
        print("POSITIVE summary:", {k: s.get(k) for k in keys if k in s})
        print("POSITIVE summary top keys:", sorted(s.keys()))
        # print assets / events summary if present
        for k in ("assets", "states", "entered_states", "trace_lines", "golden_entry_count"):
            if k in s:
                v = s[k]
                print("  ", k, (len(v) if isinstance(v, (list, dict)) else v), (v[:2] if isinstance(v, list) else (str(v)[:120] if not isinstance(v, dict) else list(v.keys())[:8])))
    # negative control hardlink copy minus 3 boot files
    if NEG_ROOT.exists():
        shutil.rmtree(NEG_ROOT)
    NEG_ROOT.mkdir(parents=True)
    n = 0
    for p in EXTRACT.rglob("*"):
        if p.is_dir():
            continue
        rel = p.relative_to(EXTRACT).as_posix()
        if rel in BOOT:
            continue
        dst = NEG_ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.link(p, dst)
        n += 1
    r2, s2 = run(["--repo-root", str(NEG_ROOT), "--output-dir", str(NEG_OUT), "--fresh", "--max-ticks", "12000"], NEG_OUT)
    print("NEGCTL files=", n, "rc=", r2.returncode)
    if s2:
        keys = ["ok", "reached_title", "final_phase", "phase", "ticks", "trace_hash", "error", "boot_error", "warnings"]
        print("NEGCTL summary:", {k: s2.get(k) for k in keys if k in s2})
    print("NEGCTL stdout:", (r2.stdout or "")[-400:])
    print("NEGCTL stderr:", (r2.stderr or "")[-300:])
    # save concise result
    res = {"positive": {"rc": r.returncode, "summary": s}, "negative_control": {"files": n, "rc": r2.returncode, "summary": s2}}
    (ROOT / "a22_bootslice_r2.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()

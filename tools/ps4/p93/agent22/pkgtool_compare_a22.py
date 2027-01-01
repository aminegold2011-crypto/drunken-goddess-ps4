"""Agent-22 P93-17 explicit PkgTool validation + extraction diff.

Runs PkgTool.Core pkg_validate / pkg_listentries / pkg_extract on:
  * r2 independent clean rebuild PKG (out_final, sha a51f28fc...)
  * canonical a44 PKG (canon_pkg, sha c1d9a22a...)
  * repro_canon PKG (hardlink staging repro, expected byte identical c1d9a22a...)

Diffs all extracted files (canonical vs r2) and cross-checks staging report.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\dgps4-a22\work\p93")
TC = ROOT / "openorbis" / "OpenOrbis" / "PS4Toolchain"
PKGTOOL = TC / "bin" / "windows" / "PkgTool.Core.exe"
R2_PKG = ROOT / "out_final" / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
CANON_PKG = ROOT / "canon_pkg" / "c1d9a22a_IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
REPRO_PKG = ROOT / "repro_canon" / "out" / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
R2_EXT = ROOT / "r2_pkg_extract"
CANON_EXT = ROOT / "canon_pkg_extract"
LOG = ROOT / "logs" / "pkgtool_compare_a22.log"

ENV = dict(os.environ)
ENV["DOTNET_ROLL_FORWARD"] = "Major"
ENV["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"


def run(args, log_path=None, timeout=900):
    t0 = time.time()
    r = subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=timeout)
    out = (r.stdout or "") + ("\n[STDERR]\n" + r.stderr if r.stderr else "")
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(out, encoding="utf-8", errors="replace")
    return r.returncode, out, round(time.time() - t0, 2)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate(name, pkg):
    rc, out, dt = run([str(PKGTOOL), "pkg_validate", str(pkg)], ROOT / "logs" / f"pkgtool_validate_{name}.log")
    ok = fail = 0
    types = Counter()
    bad_lines = []
    for line in out.splitlines():
        if "[OK]" in line:
            ok += 1
            for t in ("Limit", "Hash", "Signature"):
                if f"] {t}" in line or f"{t} " in line or f"{t}:" in line:
                    types[t] += 1
                    break
            # generic: check for words
        if "[FAIL]" in line:
            fail += 1
            bad_lines.append(line.strip())
    # robust type count from log pattern
    types = Counter()
    for line in out.splitlines():
        if "[OK]" in line:
            for t in ("Limit", "Hash", "Signature"):
                if t.lower() in line.lower():
                    types[t] += 1
                    break
    return {
        "pkg": str(pkg),
        "bytes": pkg.stat().st_size,
        "sha256": sha(pkg),
        "rc": rc,
        "seconds": dt,
        "ok": ok,
        "fail": fail,
        "types": dict(types),
        "fail_lines": bad_lines[:10],
        "tail": out.splitlines()[-4:],
    }


def listentries(name, pkg):
    rc, out, dt = run([str(PKGTOOL), "pkg_listentries", str(pkg)], ROOT / "logs" / f"pkgtool_listentries_{name}.txt")
    entries = []
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("0x"):
            entries.append(s)
    return {"rc": rc, "count": len(entries), "entries": entries}


def extract(name, pkg, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    rc, out, dt = run([str(PKGTOOL), "pkg_extract", str(pkg), str(dst)], ROOT / "logs" / f"pkgtool_extract_{name}.log", timeout=1200)
    files = sorted(p for p in dst.rglob("*") if p.is_file())
    return {"rc": rc, "seconds": dt, "files": len(files), "dir": str(dst),
            "stdout_lines": len(out.splitlines()), "stdout_tail": out.splitlines()[-3:]}


def tree_hashes(root: Path):
    res = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            res[rel] = (p.stat().st_size, sha(p))
    return res


def main():
    result = {}
    # validate 3 packages
    r2_val = validate("r2", R2_PKG)
    result["validate_r2"] = r2_val
    can_val = validate("canon", CANON_PKG)
    result["validate_canon"] = can_val
    rep_val = validate("repro", REPRO_PKG)
    result["validate_repro"] = rep_val

    # listentries
    r2_le = listentries("r2", R2_PKG)
    can_le = listentries("canon", CANON_PKG)
    rep_le = listentries("repro", REPRO_PKG)
    result["listentries"] = {
        "r2": {"rc": r2_le["rc"], "count": r2_le["count"]},
        "canon": {"rc": can_le["rc"], "count": can_le["count"]},
        "repro": {"rc": rep_le["rc"], "count": rep_le["count"]},
        "r2_equals_canon": r2_le["entries"] == can_le["entries"],
        "repro_equals_canon": rep_le["entries"] == can_le["entries"],
        "r2_vs_canon_diff": [
            {"line": i, "r2": a, "canon": b}
            for i, (a, b) in enumerate(zip(r2_le["entries"], can_le["entries"]))
            if a != b
        ][:10],
        "canon_entries": can_le["entries"],
    }

    # extract r2 and canon
    r2_ext = extract("r2", R2_PKG, R2_EXT)
    result["extract_r2"] = r2_ext
    can_ext = extract("canon", CANON_PKG, CANON_EXT)
    result["extract_canon"] = can_ext

    # hash compare
    r2_h = tree_hashes(R2_EXT / "uroot") if (R2_EXT / "uroot").is_dir() else tree_hashes(R2_EXT)
    can_h = tree_hashes(CANON_EXT / "uroot") if (CANON_EXT / "uroot").is_dir() else tree_hashes(CANON_EXT)
    diffs = []
    for rel in sorted(set(r2_h) | set(can_h)):
        a = r2_h.get(rel)
        b = can_h.get(rel)
        if a != b:
            diffs.append({"path": rel, "r2": list(a) if a else None, "canon": list(b) if b else None})
    result["diff_r2_vs_canon"] = {
        "r2_files": len(r2_h), "canon_files": len(can_h),
        "identical": sum(1 for k in r2_h if k in can_h and r2_h[k] == can_h[k]),
        "diff_count": len(diffs),
        "diffs": diffs,
    }

    # cross-check r2 extraction vs staging report
    report = json.loads((ROOT / "out_final" / "package-report.json").read_text(encoding="utf-8"))
    staged = {e["path"]: (e["bytes"], e["sha256"]) for e in report["staging"]["files"]}
    matched = sum(1 for rel, v in r2_h.items() if staged.get(rel) == v)
    not_staged = sorted(rel for rel in r2_h if rel not in staged)
    mismatched = sorted(rel for rel in r2_h if rel in staged and staged[rel] != r2_h[rel])
    result["r2_extract_vs_staging"] = {
        "extracted_files": len(r2_h),
        "matched_staged": matched,
        "mismatched": mismatched,
        "not_in_staging": [{"path": rel, "bytes": r2_h[rel][0], "sha256": r2_h[rel][1]} for rel in not_staged],
        "staged_files": len(staged),
        "staged_not_extracted": sorted(set(staged) - set(r2_h)),
    }

    # optional compare with verify_a12_r2_work extraction if present
    vroot = ROOT / "verify_a12_r2_work" / "uroot"
    if not vroot.is_dir():
        vroot = ROOT / "verify_a12_r2_work"
    if vroot.is_dir():
        vh = tree_hashes(vroot)
        # only compare if it looks like extraction (has eboot.bin)
        if "eboot.bin" in vh:
            vdiff = [k for k in set(vh) | set(r2_h) if vh.get(k) != r2_h.get(k)]
            result["r2_extract_vs_verify_a12_work"] = {"files": len(vh), "diff_count": len(vdiff), "diffs": vdiff[:20]}

    out = ROOT / "a22_pkgtool_compare.json"
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")

    # log summary
    lines = []
    P = lines.append
    P("== pkg_validate ==")
    for k in ("validate_r2", "validate_canon", "validate_repro"):
        v = result[k]
        P(f"{k}: rc={v['rc']} ok={v['ok']} fail={v['fail']} types={v['types']} sha256={v['sha256']} bytes={v['bytes']} sec={v['seconds']}")
    P("== listentries ==")
    P(json.dumps({k: v for k, v in result["listentries"].items() if k != "canon_entries"}))
    P("== extract ==")
    P("r2: " + json.dumps(r2_ext))
    P("canon: " + json.dumps(can_ext))
    P("== diff r2 vs canon ==")
    P(json.dumps({k: v for k, v in result["diff_r2_vs_canon"].items() if k != "diffs"}))
    P("diffs: " + json.dumps(result["diff_r2_vs_canon"]["diffs"][:10]))
    P("== r2 extraction vs staging report ==")
    P(json.dumps({k: v for k, v in result["r2_extract_vs_staging"].items() if k != "staged_not_extracted"}))
    P(f"staged_not_extracted={len(result['r2_extract_vs_staging']['staged_not_extracted'])}")
    if "r2_extract_vs_verify_a12_work" in result:
        P("vs verify_a12_r2_work: " + json.dumps(result["r2_extract_vs_verify_a12_work"]))
    txt = "\n".join(lines) + "\n"
    LOG.write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()

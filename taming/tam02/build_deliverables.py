#!/usr/bin/env python3
"""Build the tam02 override set + manifest from an integrated Assembly-CSharp tree.

Inputs:
  --raw        raw new-export Assembly-CSharp scripts (run 52768422933 / artifact 18248389564)
  --repaired   integrated working tree (raw + mechanical repairs + helper overrides)
  --compile    compile summary JSON emitted by compile_real.py
  --repo       repo root (writes taming/overrides and taming/tam02/evidence)

Outputs:
  taming/overrides/Assets/Scripts/Assembly-CSharp/**.cs   (0-error scripts, except raw unmodified files that still contain Cpp2IL decompiler markers: those are listed as raw_zero_error_with_markers and are not shipped as overrides)
  taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/**.cs  (changed files that still have errors; WIP, not overrides)
  taming/tam02/evidence/manifest.json                      (per-file status for all 388 scripts)
  taming/tam02/evidence/manifest.csv
"""
import argparse, csv, hashlib, json, os, shutil
from pathlib import Path


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--repaired", required=True)
    ap.add_argument("--compile", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--notes", default="")
    args = ap.parse_args()
    raw = Path(args.raw).resolve()
    rep = Path(args.repaired).resolve()
    repo = Path(args.repo).resolve()
    comp = json.loads(Path(args.compile).read_text(encoding="utf-8"))
    notes = json.loads(Path(args.notes).read_text(encoding="utf-8")) if args.notes else {}

    ov_root = repo / "taming" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
    wip_root = repo / "taming" / "tam02" / "wip_partial" / "Assets" / "Scripts" / "Assembly-CSharp"
    ev_dir = repo / "taming" / "tam02" / "evidence"
    for d in (ov_root, wip_root, ev_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    files = sorted(p.relative_to(raw).as_posix() for p in raw.rglob("*.cs"))
    per_file = comp.get("per_file_errors", {})
    markers = comp.get("per_file_markers", {})
    rows = []
    for rel in files:
        rp, pp = raw / rel, rep / rel
        if not pp.exists():
            raise SystemExit(f"missing in repaired tree: {rel}")
        same = sha(rp) == sha(pp)
        e = int(per_file.get(rel, 0))
        mk = int(markers.get(rel, 0))
        if e == 0 and not same:
            status = "repaired_zero_error_clean" if mk == 0 else "repaired_zero_error_with_markers"
        elif e == 0 and same:
            status = "raw_clean_unmodified" if mk == 0 else "raw_zero_error_with_markers"
        elif e > 0 and not same:
            status = "unresolved_repaired_partial"
        else:
            status = "unresolved_unmodified"
        row = {
            "path": rel,
            "status": status,
            "errors": e,
            "markers": mk,
            "sha256_raw": sha(rp),
            "sha256_repaired": sha(pp),
            "changed": not same,
        }
        if rel in notes:
            row["note"] = notes[rel]
        rows.append(row)
        if e == 0 and status != "raw_zero_error_with_markers":
            dst = ov_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pp, dst)
        elif e > 0 and not same:
            dst = wip_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pp, dst)

    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    manifest = {
        "slice": "tam02",
        "baseline": {
            "artifact": "taming-scripts id 18248389564 (run 52768422933); export id 18249570915",
            "scripts_dir": "Assets/Scripts/Assembly-CSharp",
            "total_cs": len(files),
        },
        "compile": {k: comp[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors",
                                         "files_zero_error", "files_zero_error_zero_markers", "per_code")
                    if k in comp},
        "counts": counts,
        "override_files": sorted(r["path"] for r in rows if r["errors"] == 0 and r["status"] != "raw_zero_error_with_markers"),
        "wip_partial_files": sorted(r["path"] for r in rows if r["errors"] > 0 and r["changed"]),
        "files": rows,
    }
    (ev_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    with open(ev_dir / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["path", "status", "errors", "markers", "changed", "sha256_raw", "sha256_repaired"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in w.fieldnames})
    (ev_dir / "unresolved.json").write_text(json.dumps(
        [{"path": r["path"], "errors": r["errors"], "markers": r["markers"], "changed": r["changed"],
          "note": notes.get(r["path"], "")} for r in rows if r["errors"] > 0], indent=1), encoding="utf-8")
    print(json.dumps({"counts": counts, "overrides": len(manifest["override_files"]),
                      "wip_partial": len(manifest["wip_partial_files"])}, indent=1))


if __name__ == "__main__":
    main()

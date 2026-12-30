#!/usr/bin/env python3
"""Apply tam02 overrides onto a fresh raw Assembly-CSharp export tree and verify.

Usage:
  python verify_overrides.py --raw C:\\taming\\raw\\Assets\\Scripts\\Assembly-CSharp ^
      --overrides ..\\overrides\\Assets\\Scripts\\Assembly-CSharp ^
      --refs C:\\taming\\unityrefs\\refs2 ^
      --real-unsafe C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll ^
      --manifest ..\\tam02\\evidence\\manifest.json --work C:\\taming\\verify_out

Checks:
  1. every override file matches the sha256 recorded in manifest.json
     (sha256_repaired for zero-error entries)
  2. overlay produces a source tree whose compile result matches the manifest's
     per-file error/marker status (0 errors for every file listed as zero-error)
  3. prints aggregate compile summary and writes verification.json
"""
import argparse, hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--overrides", required=True)
    ap.add_argument("--refs", required=True)
    ap.add_argument("--real-unsafe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--compile-script", default=str(Path(__file__).with_name("compile_real.py")))
    args = ap.parse_args()

    raw = Path(args.raw).resolve()
    ov = Path(args.overrides).resolve()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    rows = {r["path"]: r for r in manifest["files"]}
    work = Path(args.work).resolve()
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(raw, work)

    # 1. hash-check overrides against manifest
    hash_errors = []
    n_ov = 0
    for p in sorted(ov.rglob("*.cs")):
        rel = p.relative_to(ov).as_posix()
        n_ov += 1
        r = rows.get(rel)
        if r is None:
            hash_errors.append(f"{rel}: not in manifest")
            continue
        if sha(p) != r["sha256_repaired"]:
            hash_errors.append(f"{rel}: sha mismatch")
        if r["errors"] != 0:
            hash_errors.append(f"{rel}: override for non-zero-error file")
        dst = work / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)

    # 2. compile
    log = work.parent / (work.name + "_compile.log")
    js = work.parent / (work.name + "_compile.json")
    cmd = [sys.executable, args.compile_script, "--src", str(work), "--log", str(log),
           "--json", str(js), "--refs", args.refs, "--real-unsafe", args.real_unsafe]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    comp = json.loads(js.read_text(encoding="utf-8"))

    # 3. compare
    status_errors = []
    for rel, r in rows.items():
        e = comp["per_file_errors"].get(rel, 0)
        if r["status"] in ("repaired_zero_error_clean", "repaired_zero_error_with_markers",
                           "raw_clean_unmodified", "raw_zero_error_with_markers"):
            if e != 0:
                status_errors.append(f"{rel}: expected 0 errors, got {e}")
        elif r["status"] == "unresolved_repaired_partial" and r["changed"]:
            # overlay does not include partial files; raw baseline errors expected to be >=0
            pass
    result = {
        "override_files": n_ov,
        "hash_errors": hash_errors,
        "status_errors": status_errors,
        "compile": {k: comp[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors",
                                          "files_zero_error", "files_zero_error_zero_markers", "per_code")},
        "pass": not hash_errors and not status_errors,
    }
    (work.parent / (work.name + "_verification.json")).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("override_files", "pass", "compile")}, indent=1))
    if hash_errors:
        print("HASH ERRORS:", hash_errors[:10])
    if status_errors:
        print("STATUS ERRORS:", status_errors[:10])
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

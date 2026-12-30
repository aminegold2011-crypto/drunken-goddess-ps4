#!/usr/bin/env python3
"""Apply tam02 overrides onto a fresh raw Assembly-CSharp export tree and verify.

Usage:
  python verify_overrides.py --raw C:\\taming\\new-scripts-inner\\Assets\\Scripts\\Assembly-CSharp ^
      --overrides ..\\overrides\\Assets\\Scripts\\Assembly-CSharp ^
      --partial ..\\tam02\\wip_partial\\Assets\\Scripts\\Assembly-CSharp ^
      --refs C:\\taming\\unityrefs\\refs2 ^
      --real-unsafe C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll ^
      --manifest ..\\tam02\\evidence\\manifest.json --work C:\\taming\\verify_out

Checks:
  1. every override file matches the sha256 recorded in manifest.json
     (sha256_repaired for zero-error entries), every deliverable zero-error
     manifest row is present as an override, and raw_zero_error_with_markers
     rows (unmodified raw files that still contain Cpp2IL marker calls) are not
     shipped as overrides.
  2. overlay overrides on the raw tree; when --partial is given also overlay
     the WIP partial changed scripts (which carries cross-file access fixes and
     syntax fixes), reproducing the integrated tree that was compiled.
  3. compile with compile_real.py.
  4. with --partial, every manifest row must match the compiled per-file error
     and marker counts exactly.  Without --partial only the zero-error override
     rows are checked (the pristine raw tree still contains a syntax error in
     WRMY/Lobby/FertilityCycle.cs that suppresses method-body diagnostics).
  5. prints aggregate compile summary and writes <work>_verification.json.
"""
import argparse, hashlib, json, shutil, subprocess, sys
from pathlib import Path


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--overrides", required=True)
    ap.add_argument("--partial", default="")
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

    # 1. hash-check overrides against manifest and overlay them
    hash_errors = []
    n_ov = 0
    seen = set()
    for p in sorted(ov.rglob("*.cs")):
        rel = p.relative_to(ov).as_posix()
        n_ov += 1
        seen.add(rel)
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
    for rel, r in rows.items():
        if r["errors"] == 0 and r["status"] != "raw_zero_error_with_markers" and rel not in seen:
            hash_errors.append(f"{rel}: zero-error manifest row has no override file")
        if r["status"] == "raw_zero_error_with_markers" and rel in seen:
            hash_errors.append(f"{rel}: raw marker file must not be shipped as override")

    # 2. optional WIP partial layer (only changed files with remaining errors)
    n_partial = 0
    if args.partial:
        partial = Path(args.partial).resolve()
        for p in sorted(partial.rglob("*.cs")):
            rel = p.relative_to(partial).as_posix()
            r = rows.get(rel)
            if r is None:
                hash_errors.append(f"{rel}: partial file not in manifest")
                continue
            if sha(p) != r["sha256_repaired"]:
                hash_errors.append(f"{rel}: partial sha mismatch")
            if r["status"] != "unresolved_repaired_partial":
                hash_errors.append(f"{rel}: partial file has status {r['status']}")
            dst = work / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            n_partial += 1

    # 3. compile
    log = work.parent / (work.name + "_compile.log")
    js = work.parent / (work.name + "_compile.json")
    cmd = [sys.executable, args.compile_script, "--src", str(work), "--log", str(log),
           "--json", str(js), "--refs", args.refs, "--real-unsafe", args.real_unsafe]
    subprocess.run(cmd, capture_output=True, text=True)
    comp = json.loads(js.read_text(encoding="utf-8"))

    # 4. compare per-file status
    status_errors = []
    strict = bool(args.partial)
    for rel, r in rows.items():
        e = comp["per_file_errors"].get(rel, 0)
        m = comp["per_file_markers"].get(rel, 0)
        if strict:
            if e != r["errors"]:
                status_errors.append(f"{rel}: manifest errors {r['errors']}, compiled {e}")
            if m != r["markers"]:
                status_errors.append(f"{rel}: manifest markers {r['markers']}, compiled {m}")
        elif r["errors"] == 0 and e != 0:
            status_errors.append(f"{rel}: expected 0 errors, got {e}")

    result = {
        "override_files": n_ov,
        "partial_files": n_partial,
        "strict_partial_check": strict,
        "hash_errors": hash_errors,
        "status_errors": status_errors[:50],
        "status_error_count": len(status_errors),
        "compile": {k: comp[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors",
                                          "files_zero_error", "files_zero_error_zero_markers", "per_code")},
        "pass": not hash_errors and not status_errors,
    }
    (work.parent / (work.name + "_verification.json")).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("override_files", "partial_files", "strict_partial_check",
                                             "status_error_count", "pass", "compile")}, indent=1))
    if hash_errors:
        print("HASH ERRORS:", hash_errors[:10])
    if status_errors:
        print("STATUS ERRORS:", status_errors[:10])
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

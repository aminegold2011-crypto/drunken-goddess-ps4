#!/usr/bin/env python3
"""tam09 verifier: build before/after trees, compile with Roslyn, write per-file
before/after logs, compile JSONs and manifest.json with sha256 hashes.

Usage:
  python taming/tam09/verify_tam09.py --raw C:/taming/harness/combined \
      --overrides taming/overrides/Assets/Scripts/Assembly-CSharp \
      --out taming/tam09/evidence --work C:/taming/tam09/verify_work
"""
import argparse, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

TARGETS = [
    "TargetManager.cs",
    "ArinRequest.cs",
    "ActionListPanel.cs",
    "MassageTutorial.cs",
    "Reception/Controllers/ExpressionResolver.cs",
    "Lobby/DateSkip/CalendarGridUI.cs",
]
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def count_markers(p: Path) -> dict:
    t = p.read_text(encoding="utf-8", errors="replace")
    c = {m: t.count(m) for m in MARKERS}
    c["total"] = sum(c.values())
    return c


def norm_rel(p: str) -> str:
    return p.replace("\\", "/")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="raw388 source tree")
    ap.add_argument("--overrides", required=True,
                    help="override root that contains the target rel paths")
    ap.add_argument("--out", required=True, help="evidence output dir")
    ap.add_argument("--work", required=True, help="scratch tree dir")
    ap.add_argument("--refs", default=r"C:\taming\harness\unityrefs\refs2")
    ap.add_argument("--real-unsafe",
                    default=r"C:\taming\harness\System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--compile-script", default="")
    ap.add_argument("--targets", default="")
    ap.add_argument("--blockers-dir", default="",
                    help="directory with <Type>.json evidence-backed blocker records; "
                         "targets without an override are accepted only when listed here")
    args = ap.parse_args()
    blockers_dir = Path(args.blockers_dir).resolve() if args.blockers_dir else None
    if blockers_dir is None:
        default_bd = here.parent / "evidence" / "blockers"
        if default_bd.exists():
            blockers_dir = default_bd

    here = Path(__file__).resolve().parent
    compile_script = Path(args.compile_script) if args.compile_script else here / "tools" / "compile_real.py"
    raw = Path(args.raw).resolve()
    overrides = Path(args.overrides).resolve()
    out = Path(args.out).resolve()
    work = Path(args.work).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    before_src = work / "before_src"
    after_src = work / "after_src"
    shutil.copytree(raw, before_src)
    shutil.copytree(raw, after_src)

    targets = TARGETS
    if args.targets:
        targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    # overlay overrides (only target files; keep tree small)
    present = {}
    for rel in TARGETS:
        op = overrides / rel
        if op.exists():
            dst = after_src / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(op, dst)
            if rel in targets:
                present[rel] = op

    before_json = out / "compile_before.json"
    after_json = out / "compile_after.json"
    before_log = work / "compile_before.log"
    after_log = work / "compile_after.log"

    def run_compile(src: Path, log: Path, js: Path):
        cmd = [sys.executable, str(compile_script), "--src", str(src), "--log", str(log),
               "--json", str(js), "--refs", args.refs, "--real-unsafe", args.real_unsafe]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not js.exists():
            raise SystemExit(f"compile failed to produce {js}: {r.stdout}\n{r.stderr}")
        return json.loads(js.read_text(encoding="utf-8"))

    b = run_compile(before_src, before_log, before_json)
    a = run_compile(after_src, after_log, after_json)

    def errs_for(js: dict, rel: str) -> int:
        return js["per_file_errors"].get(rel, js["per_file_errors"].get(norm_rel(rel), 0))

    def markers_for(js: dict, rel: str) -> int:
        return js["per_file_markers"].get(rel, js["per_file_markers"].get(norm_rel(rel), 0))

    def filter_log(log_path: Path, rel: str) -> str:
        win = rel.replace("/", "\\")
        keep = []
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if (rel in line or win in line) and ": error " in line:
                keep.append(line)
        return "\n".join(keep) + ("\n" if keep else "")

    for stale in ("compile_before.log", "compile_after.log", "compile_before.rsp", "compile_after.rsp"):
        sp = out / stale
        if sp.exists():
            sp.unlink()

    manifest = {
        "task": "tam09",
        "raw_tree": str(raw),
        "overrides_root": str(overrides),
        "harness": {
            "compile_real": sha256_file(compile_script),
            "refs": args.refs,
            "real_unsafe": args.real_unsafe,
        },
        "before": {
            "errors": b["errors"], "files_with_errors": b["files_with_errors"],
            "files_zero_error": b["files_zero_error"],
            "files_zero_error_zero_markers": b["files_zero_error_zero_markers"],
            "sources": b["sources"], "refs": b["refs"],
        },
        "after": {
            "errors": a["errors"], "files_with_errors": a["files_with_errors"],
            "files_zero_error": a["files_zero_error"],
            "files_zero_error_zero_markers": a["files_zero_error_zero_markers"],
            "sources": a["sources"], "refs": a["refs"],
        },
        "files": {},
    }
    other_regressions = {}
    for k, v in b["per_file_errors"].items():
        if norm_rel(k) in TARGETS:
            continue
        av = a["per_file_errors"].get(k, 0)
        if av != v:
            other_regressions[norm_rel(k)] = {"before": v, "after": av}
    manifest["other_file_error_regressions"] = other_regressions

    ok = True
    for rel in TARGETS:
        raw_file = raw / rel
        ov_file = overrides / rel
        entry = {
            "status": "pending_override" if rel in targets and rel not in present
                      else ("not_in_targets" if rel not in targets else None),
            "raw": {
                "path": str(raw_file),
                "exists": raw_file.exists(),
                "sha256": sha256_file(raw_file) if raw_file.exists() else None,
                "markers": count_markers(raw_file) if raw_file.exists() else None,
                "errors": errs_for(b, rel),
                "markers_compile": markers_for(b, rel),
            },
            "override": None,
        }
        if rel in present:
            op = present[rel]
            e = errs_for(a, rel)
            mk = markers_for(a, rel)
            mc = count_markers(op)
            ok_file = (e == 0 and mk == 0 and mc["total"] == 0)
            status = "repaired_zero_error_clean" if ok_file else "failed_verification"
            if not ok_file:
                ok = False
            entry["status"] = status
            entry["override"] = {
                "path": str(op),
                "sha256": sha256_file(op),
                "bytes": op.stat().st_size,
                "errors": e,
                "markers_compile": mk,
                "markers_text": mc,
            }
            # per-file before/after logs
            stem = rel.replace("/", "__") + ".log"
            (out / (stem.replace(".cs.log", ".before.log"))).write_text(
                f"# {rel} BEFORE (raw388) errors={entry['raw']['errors']} "
                f"markers={entry['raw']['markers_compile']}\n" + filter_log(before_log, rel),
                encoding="utf-8")
            (out / (stem.replace(".cs.log", ".after.log"))).write_text(
                f"# {rel} AFTER (override) errors={e} markers={mk} text_markers={mc['total']}\n"
                + filter_log(after_log, rel), encoding="utf-8")
        elif rel in targets:
            bname = Path(rel).stem
            bfile = (blockers_dir / f"{bname}.json") if blockers_dir else None
            if bfile is not None and bfile.exists():
                bj = json.loads(bfile.read_text(encoding="utf-8"))
                entry["status"] = "blocked_documented"
                entry["blocker"] = {
                    "path": str(bfile),
                    "sha256": sha256_file(bfile),
                    "raw_errors": bj["raw"]["errors"],
                    "raw_markers": bj["raw"]["markers_compile"],
                    "note_total": bj["raw"]["note_total"],
                    "note_categories": bj["raw"]["note_categories"],
                    "il_methods_total": bj.get("il_dump", {}).get("methods_total"),
                    "il_methods_with_note": bj.get("il_dump", {}).get("methods_with_note"),
                    "norm_errors": bj.get("ilspy_normalized_candidate", {}).get("errors"),
                    "norm_markers": bj.get("ilspy_normalized_candidate", {}).get("markers_compile"),
                }
                # per-file before log (raw in both before/after; no override)
                stem = rel.replace("/", "__") + ".log"
                (out / (stem.replace(".cs.log", ".before.log"))).write_text(
                    f"# {rel} BEFORE (raw388) errors={entry['raw']['errors']} "
                    f"markers={entry['raw']['markers_compile']} [BLOCKED: no override]\n"
                    + filter_log(before_log, rel), encoding="utf-8")
                (out / (stem.replace(".cs.log", ".after.log"))).write_text(
                    f"# {rel} AFTER (no override; raw unchanged) errors={errs_for(a, rel)} "
                    f"markers={markers_for(a, rel)} blockers={bfile.name}\n",
                    encoding="utf-8")
            else:
                ok = False
        manifest["files"][rel] = entry

    manifest["delivery"] = "complete" if all(
        v["status"] == "repaired_zero_error_clean" for v in manifest["files"].values()) else (
        "partial_with_documented_blockers" if ok else "incomplete")
    manifest["pass"] = bool(ok and not other_regressions and a["errors"] == b["errors"] - sum(
        manifest["files"][t]["raw"]["errors"] for t in present))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({
        "pass": manifest["pass"],
        "before": manifest["before"],
        "after": manifest["after"],
        "files": {k: (v["status"], v["override"]["errors"] if v["override"] else None,
                      v["override"]["markers_compile"] if v["override"] else None)
                  for k, v in manifest["files"].items()},
        "other_regressions": other_regressions,
    }, indent=1))
    return 0 if manifest["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

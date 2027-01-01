#!/usr/bin/env python3
"""tam10 evidence generator: per-file before/after compile evidence + regression check.

Reproduces the tam10 verification ledger from two `compile_real.py` JSON summaries
(raw baseline tree vs raw tree + the 12 tam10 overrides) and their csc logs.

Usage (paths used on agent-9's RDP):
  python verify_tam10.py \
    --before-json C:/taming/logs/base.json --after-json C:/taming/logs/final.json \
    --before-log  C:/taming/logs/base.log  --after-log  C:/taming/logs/final.log \
    --before-root C:/taming/base --after-root C:/taming/final \
    --overrides <repo>/taming/overrides/Assets/Scripts/Assembly-CSharp \
    --aom <path to ActionOrderManager override> \
    --out-dir <repo>/taming/tam10

Outputs under <out-dir>:
  evidence/compile_before.json   copy of the raw baseline summary
  evidence/compile_after.json    copy of the after-overlay summary
  evidence/per_file_logs/<file>.before.txt / .after.txt
  evidence/verify.json           per-file before/after, deltas, regression diff, marker scans
  MANIFEST.json                  sha256 of every override + evidence file
"""
import argparse
import collections
import glob
import hashlib
import json
import re
import shutil
from pathlib import Path


def _find_csc() -> str:
    cands = sorted(glob.glob(r"C:\Program Files\dotnet\sdk\*\Roslyn\bincore\csc.dll"), reverse=True)
    return cands[0] if cands else "csc.dll"

TARGETS = [
    # (relative path under Assembly-CSharp, provenance)
    ("ArinIdleTalk.cs",
     "helper agent-45 tam02 override; IL cross-reviewed by agent-51"),
    ("ConfirmWindowManager.cs",
     "helper agent-18 tam02 override; IL cross-reviewed by agent-51"),
    ("Reception/Utils/DanaVoiceManager.cs",
     "helper agent-39 tam02 override; IL cross-reviewed by agent-51"),
    ("CharacterInteractionMenu.cs",
     "helper agent-26 tam02 override; IL cross-reviewed by agent-51"),
    ("MTimingBar.cs",
     "helper agent-34 (agent-34/help-tam10 @18be8bc); IL cross-reviewed by agent-51"),
    ("Reception/Controllers/CommandRegistry.cs",
     "helper agent-27 (agent-27/help-tam10 @b0b57f5d); IL cross-reviewed by agent-51"),
    ("LockerMiniGame/WomenRoomGate.cs",
     "helper agent-27 (agent-27/help-tam10 @b0b57f5d); IL cross-reviewed by agent-51"),
    ("Reception/Controllers/DanaController.cs",
     "helper agent-20 (agent-20/help-tam10 @68a8a8f); compile-verified"),
    ("Reception/Controllers/OrderMenuBuilder.cs",
     "owner agent-9; PARTIAL: 3 IL-lost switch methods + 3 state-dependent entries omitted; "
     "reviewed by agent-51 (IL_REVIEW.md)"),
    ("Reception/UI/CommandBox.cs",
     "owner agent-9 reconstruction from recovered IL; compile-verified"),
    ("Reception/Data/CommandDefinition.cs",
     "helper agent-27 round 2 (c54af5b7) ctor stores costSeconds/reaction/isLewd; "
     "adopted on agent-51 recommendation"),
    ("ActionOrderManager.cs",
     "owner agent-9 candidate 2DDCA348 + helper agent-29 fixes "
     "(agent-29/help-tam10 @f5370204, override CB1C89C8); verified by agent-16 @a6b9e2bf "
     "and agent-29"),
]

MARKERS = ["//IL_", "NoteDecompilerIssue", "Method not found @", "_size"]
PLACEHOLDERS = ["TODO", "FIXME", "NotImplemented", "placeholder", "NotSupported"]
HYPOTHESIS = "HYPOTHESIS"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def count_lines(text: str) -> int:
    if text.endswith("\n"):
        return text.count("\n")
    return text.count("\n") + 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--before-log", required=True)
    ap.add_argument("--after-log", required=True)
    ap.add_argument("--before-root", required=True)
    ap.add_argument("--after-root", required=True)
    ap.add_argument("--overrides", required=True)
    ap.add_argument("--aom", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--docs", nargs="*", default=[],
                    help="optional repo-relative supporting docs to hash in MANIFEST.json")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    ev = out_dir / "evidence"
    logs_dir = ev / "per_file_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    before = json.loads(Path(args.before_json).read_text(encoding="utf-8"))
    after = json.loads(Path(args.after_json).read_text(encoding="utf-8"))
    before_log = Path(args.before_log).read_text(encoding="utf-8", errors="replace").splitlines()
    after_log = Path(args.after_log).read_text(encoding="utf-8", errors="replace").splitlines()
    before_root = str(Path(args.before_root)).rstrip("\\/")

    def norm(line: str) -> str:
        return line.replace(before_root + "\\", "").replace(before_root + "/", "")

    err_rx = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")

    # Index log lines by relative source path.
    def index_log(lines, root):
        root_s = str(Path(root)).rstrip("\\/")
        by_file = collections.defaultdict(list)
        for ln in lines:
            m = err_rx.match(ln)
            if not m:
                continue
            p = m.group(1).replace(root_s + "\\", "").replace(root_s + "/", "").replace("\\", "/")
            by_file[p].append(norm(ln).replace("\\", "/"))
        return by_file

    before_by_file = index_log(before_log, args.before_root)
    after_by_file = index_log(after_log, args.after_root)

    overrides_dir = Path(args.overrides)
    targets = []
    for rel, prov in TARGETS:
        if rel == "ActionOrderManager.cs":
            src = Path(args.aom)
        else:
            src = overrides_dir / rel
        data = src.read_bytes()
        text = data.decode("utf-8-sig")
        marker_scan = {k: text.count(k) for k in MARKERS}
        placeholder_scan = {k: text.count(k) for k in PLACEHOLDERS}
        scan = {
            "markers": marker_scan,
            "markers_total": sum(marker_scan.values()),
            "placeholder_tokens": placeholder_scan,
            "hypothesis_comments": text.count(HYPOTHESIS),
        }
        b_err = before.get("per_file_errors", {}).get(rel, 0)
        b_mk = before.get("per_file_markers", {}).get(rel, 0)
        a_err = after.get("per_file_errors", {}).get(rel, 0)
        a_mk = after.get("per_file_markers", {}).get(rel, 0)
        safe = rel.replace("/", "__")
        b_lines = sorted(before_by_file.get(rel, []))
        a_lines = sorted(after_by_file.get(rel, []))
        b_path = logs_dir / (safe + ".before.txt")
        a_path = logs_dir / (safe + ".after.txt")
        b_path.write_text(
            "# tam10 before compile errors for %s (raw combined tree)\n"
            "# source row: errors=%d markers=%d\n" % (rel, b_err, b_mk)
            + "\n".join(b_lines) + ("\n" if b_lines else ""),
            encoding="utf-8", newline="\n")
        a_path.write_text(
            "# tam10 after compile errors for %s (override applied)\n"
            "# source row: errors=%d markers=%d\n" % (rel, a_err, a_mk)
            + "\n".join(a_lines) + ("\n" if a_lines else ""),
            encoding="utf-8", newline="\n")
        targets.append({
            "file": rel,
            "provenance": prov,
            "override": {
                "sha256": sha256_bytes(data),
                "bytes": len(data),
                "lines": count_lines(text),
            },
            "before": {"errors": b_err, "markers": b_mk},
            "after": {"errors": a_err, "markers": a_mk},
            "delta": {"errors": b_err - a_err, "markers": b_mk - a_mk},
            "source_marker_scan": scan,
            "per_file_logs": {
                "before": "evidence/per_file_logs/" + b_path.name,
                "after": "evidence/per_file_logs/" + a_path.name,
            },
        })

    target_set = {rel for rel, _ in TARGETS}
    others = sorted((set(before.get("per_file_errors", {}))
                     | set(after.get("per_file_errors", {}))
                     | set(before.get("per_file_markers", {}))
                     | set(after.get("per_file_markers", {}))) - target_set)
    other_diffs = []
    for k in others:
        be = before.get("per_file_errors", {}).get(k, 0)
        ae = after.get("per_file_errors", {}).get(k, 0)
        bm = before.get("per_file_markers", {}).get(k, 0)
        am = after.get("per_file_markers", {}).get(k, 0)
        if be != ae or bm != am:
            other_diffs.append({"file": k, "before_errors": be, "after_errors": ae,
                                "before_markers": bm, "after_markers": am})

    b_err_total = before["errors"]
    a_err_total = after["errors"]
    b_mk_total = sum(before.get("per_file_markers", {}).values())
    a_mk_total = sum(after.get("per_file_markers", {}).values())
    target_b_err = sum(t["before"]["errors"] for t in targets)
    target_a_err = sum(t["after"]["errors"] for t in targets)
    target_b_mk = sum(t["before"]["markers"] for t in targets)
    target_a_mk = sum(t["after"]["markers"] for t in targets)

    verify = {
        "task": "tam10",
        "owner": "agent-9",
        "branch": "agent-9/tam10",
        "method": "Roslyn csc via tools/compile_real.py (388 sources, 167 refs, -langversion:latest -unsafe+)",
        "baseline": {
            "label": "raw combined Cpp2IL tree (388 .cs, no tam10 overrides)",
            "errors": b_err_total,
            "files_with_errors": before["files_with_errors"],
            "files_zero_error": before["files_zero_error"],
            "files_zero_error_zero_markers": before["files_zero_error_zero_markers"],
            "markers_total": b_mk_total,
        },
        "after": {
            "label": "raw combined tree + 12 tam10 overrides",
            "errors": a_err_total,
            "files_with_errors": after["files_with_errors"],
            "files_zero_error": after["files_zero_error"],
            "files_zero_error_zero_markers": after["files_zero_error_zero_markers"],
            "markers_total": a_mk_total,
        },
        "totals": {
            "error_delta": b_err_total - a_err_total,
            "marker_delta": b_mk_total - a_mk_total,
            "target_errors_before": target_b_err,
            "target_errors_after": target_a_err,
            "target_markers_before": target_b_mk,
            "target_markers_after": target_a_mk,
            "error_conservation_ok": (b_err_total - a_err_total) == (target_b_err - target_a_err),
            "marker_conservation_ok": (b_mk_total - a_mk_total) == (target_b_mk - target_a_mk),
        },
        "regression_check": {
            "other_files_compared": len(others),
            "other_file_error_or_marker_diffs": other_diffs,
            "passed": len(other_diffs) == 0,
        },
        "targets": targets,
    }

    (ev / "verify.json").write_text(json.dumps(verify, indent=2) + "\n", encoding="utf-8", newline="\n")
    # Normalize copied summaries to LF so committed blob bytes == manifest hashes.
    (ev / "compile_before.json").write_bytes(
        Path(args.before_json).read_bytes().replace(b"\r\n", b"\n"))
    (ev / "compile_after.json").write_bytes(
        Path(args.after_json).read_bytes().replace(b"\r\n", b"\n"))

    # Manifest: hashes of overrides + evidence files (MANIFEST.json excluded from itself).
    manifest = {
        "task": "tam10",
        "owner": "agent-9",
        "branch": "agent-9/tam10",
        "compile_command": (
            "python C:\\taming\\tools\\compile_real.py --src <tree> --log <log> --json <json> "
            "[--refs C:\\taming\\unityrefs\\refs2 "
            "--real-unsafe C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll]"),
        "toolchain": {
            "sources": before["sources"],
            "refs": before["refs"],
            "csc": _find_csc(),
            "unsafe_dll_sha256": sha256_bytes(
                Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll").read_bytes())
            if Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll").exists() else "not-local",
        },
        "totals": verify["totals"],
        "summary": {
            "before": verify["baseline"],
            "after": verify["after"],
            "regression_check": verify["regression_check"],
        },
        "overrides": [
            {
                "path": "taming/overrides/Assets/Scripts/Assembly-CSharp/" + t["file"],
                "source_path": t["file"],
                "sha256": t["override"]["sha256"],
                "bytes": t["override"]["bytes"],
                "lines": t["override"]["lines"],
                "before": t["before"],
                "after": t["after"],
                "provenance": t["provenance"],
            } for t in targets
        ],
        "evidence_files": [],
        "note": "MANIFEST.json itself is excluded from evidence_files because its hash depends on this list.",
    }
    ev_files = sorted(p for p in ev.rglob("*") if p.is_file())
    for p in ev_files:
        manifest["evidence_files"].append({
            "path": p.relative_to(out_dir).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": sha256_bytes(p.read_bytes()),
        })
    repo_root = out_dir.parent.parent
    manifest["supporting_docs"] = []
    for rel in args.docs:
        p = repo_root / rel
        if p.is_file():
            manifest["supporting_docs"].append({
                "path": rel,
                "bytes": p.stat().st_size,
                "sha256": sha256_bytes(p.read_bytes()),
            })
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps({
        "before_errors": b_err_total, "after_errors": a_err_total,
        "error_delta": b_err_total - a_err_total,
        "marker_delta": b_mk_total - a_mk_total,
        "targets_clean": sum(1 for t in targets if t["after"]["errors"] == 0 and t["after"]["markers"] == 0),
        "target_count": len(targets),
        "other_file_diffs": len(other_diffs),
        "conservation_ok": verify["totals"]["error_conservation_ok"] and verify["totals"]["marker_conservation_ok"],
        "evidence_files": len(ev_files),
    }))
    return 0 if (len(other_diffs) == 0 and verify["totals"]["error_conservation_ok"]
                 and verify["totals"]["marker_conservation_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build tam22 agent-48 Roslyn evidence for the MapManager.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths (compile_real.py keeps the
csc cwd-relative prefix), independently re-scans the source trees for active and
hard markers, proves per-file delta conservation and writes the committed
evidence files.
"""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path

ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
RX_DIAG = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
TARGET = "MapManager.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 275, 23496)
EXPECTED_AFTER = (12757, 110, 278, 276, 23349)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    """Map csc cwd-relative paths (e.g. baseline_w3\\WRMY\\X.cs) to tree-relative posix."""
    marker_set = set(marker_keys)
    out = {}
    unresolved = []
    for k, v in raw_errors.items():
        rel = k.replace("\\", "/")
        if rel not in marker_set:
            parts = rel.split("/")
            if parts and parts[0] == tree_name:
                rel = "/".join(parts[1:])
            elif parts and tree_name in parts:
                rel = "/".join(parts[parts.index(tree_name) + 1:])
        if rel not in marker_set:
            unresolved.append(k)
        else:
            out[rel] = out.get(rel, 0) + v
    if unresolved:
        raise SystemExit(f"unresolved error keys: {unresolved[:5]}")
    return out


def scan_tree(tree: Path):
    """Independent active+hard marker scan of every .cs file; relative posix keys."""
    active, hard = {}, {}
    for p in sorted(tree.rglob("*.cs")):
        rel = p.relative_to(tree).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        active[rel] = sum(txt.count(m) for m in ACTIVE_MARKERS)
        hard[rel] = {m: txt.count(m) for m in HARD_MARKERS if txt.count(m)}
    return active, hard


def parse_log_for_target(log_path: Path, target=TARGET):
    codes = collections.Counter()
    lines = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = RX_DIAG.match(line)
        if not m:
            continue
        path = m.group(1).replace("\\", "/")
        if path == target or path.endswith("/" + target):
            codes[m.group(4)] += 1
            lines.append(line)
    return codes, lines


def build_compile_doc(raw, tree: Path, name: str, normalized_errors, active, hard):
    markers = {k: active[k] for k in sorted(active)}
    hard_per_file = {k: sum(v.values()) for k, v in sorted(hard.items()) if v}
    hard_files = sorted(hard_per_file)
    return {
        "schema": "tam22-agent-48-compile/1",
        "tree_label": name,
        "rc": raw["rc"],
        "sources": raw["sources"],
        "refs": raw["refs"],
        "errors": raw["errors"],
        "files_with_errors": raw["files_with_errors"],
        "files_zero_error": raw["files_zero_error"],
        "files_zero_error_zero_markers": raw["files_zero_error_zero_markers"],
        "markers_total": sum(markers.values()),
        "per_code": raw["per_code"],
        "per_file_errors": {k: normalized_errors[k] for k in sorted(normalized_errors, key=lambda x: (-normalized_errors[x], x))},
        "per_file_markers": markers,
        "per_file_hard_markers": hard_per_file,
        "hard_markers_total": sum(hard_per_file.values()),
        "hard_marker_files": hard_files,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--before-log", required=True)
    ap.add_argument("--after-log", required=True)
    ap.add_argument("--before-tree", required=True)
    ap.add_argument("--after-tree", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    before_tree, after_tree = Path(args.before_tree), Path(args.after_tree)
    raw_before = json.loads(Path(args.before_json).read_text(encoding="utf-8"))
    raw_after = json.loads(Path(args.after_json).read_text(encoding="utf-8"))

    active_b, hard_b = scan_tree(before_tree)
    active_a, hard_a = scan_tree(after_tree)

    # cross-check independent scan against compile_real.py JSON marker maps
    json_markers_b = {k: v for k, v in raw_before["per_file_markers"].items()}
    json_markers_a = {k: v for k, v in raw_after["per_file_markers"].items()}
    if active_b != json_markers_b:
        raise SystemExit("before independent marker scan disagrees with compile_real JSON")
    if active_a != json_markers_a:
        raise SystemExit("after independent marker scan disagrees with compile_real JSON")

    err_b = normalize_error_keys(raw_before["per_file_errors"], active_b.keys(), before_tree.name)
    err_a = normalize_error_keys(raw_after["per_file_errors"], active_a.keys(), after_tree.name)

    doc_b = build_compile_doc(raw_before, before_tree, before_tree.name, err_b, active_b, hard_b)
    doc_a = build_compile_doc(raw_after, after_tree, after_tree.name, err_a, active_a, hard_a)
    (out / "compile_before.json").write_text(json.dumps(doc_b, indent=1) + "\n", encoding="utf-8")
    (out / "compile_after.json").write_text(json.dumps(doc_a, indent=1) + "\n", encoding="utf-8")

    all_files = sorted(set(active_b) | set(active_a))
    err_regressions, mk_regressions, zero_status_changes = [], [], []
    for f in all_files:
        eb, ea = err_b.get(f, 0), err_a.get(f, 0)
        mb, ma = active_b.get(f, 0), active_a.get(f, 0)
        if ea > eb:
            err_regressions.append([f, eb, ea])
        if ma > mb:
            mk_regressions.append([f, mb, ma])
        if f != TARGET and ((eb == 0) != (ea == 0) or (mb == 0) != (ma == 0)):
            zero_status_changes.append([f, [eb, mb], [ea, ma]])
    err_decreases = [[f, err_b[f], err_a.get(f, 0)] for f in all_files if f in err_b and err_a.get(f, 0) < err_b[f]]
    mk_decreases = [[f, active_b[f], active_a[f]] for f in all_files if active_a[f] < active_b[f]]
    err_increases = [[f, err_b.get(f, 0), err_a.get(f, 0)] for f in all_files if err_a.get(f, 0) > err_b.get(f, 0)]
    mk_increases = [[f, active_b[f], active_a[f]] for f in all_files if active_a[f] > active_b[f]]

    codes_target, target_lines = parse_log_for_target(Path(args.before_log))
    per_code_delta = {}
    for code in sorted(set(raw_before["per_code"]) | set(raw_after["per_code"])):
        d = raw_after["per_code"].get(code, 0) - raw_before["per_code"].get(code, 0)
        if d:
            per_code_delta[code] = d
    expected_code_delta = {code: -n for code, n in sorted(codes_target.items())}

    target_b_err = err_b.get(TARGET, 0)
    target_a_err = err_a.get(TARGET, 0)
    target_b_mk = active_b.get(TARGET, 0)
    target_a_mk = active_a.get(TARGET, 0)
    target_hard = hard_a.get(TARGET, {})

    override = Path(args.override)
    ov_bytes = override.read_bytes()
    ov_text = ov_bytes.decode("utf-8")
    active_scan_hits = {m: ov_text.count(m) for m in ACTIVE_MARKERS if ov_text.count(m)}
    hard_scan_hits = {m: ov_text.count(m) for m in HARD_MARKERS if ov_text.count(m)}
    hypotheses = sum(1 for line in ov_text.splitlines() if "HYPOTHESIS" in line)

    # byte-identical tree check: only TARGET may differ between before and after trees
    tree_diffs = []
    for p in sorted(before_tree.rglob("*")):
        if p.is_file():
            rel = p.relative_to(before_tree).as_posix()
            q = after_tree / rel
            if not q.exists() or sha256_file(p) != sha256_file(q):
                tree_diffs.append(rel)
    for q in sorted(after_tree.rglob("*")):
        if q.is_file():
            rel = q.relative_to(after_tree).as_posix()
            if not (before_tree / rel).exists():
                tree_diffs.append("extra:" + rel)

    checks = {
        "before_totals_match_expected_baseline": (doc_b["errors"], doc_b["files_with_errors"], doc_b["files_zero_error"], doc_b["files_zero_error_zero_markers"], doc_b["markers_total"]) == EXPECTED_BEFORE,
        "after_totals_match_expected": (doc_a["errors"], doc_a["files_with_errors"], doc_a["files_zero_error"], doc_a["files_zero_error_zero_markers"], doc_a["markers_total"]) == EXPECTED_AFTER,
        "error_delta_conserved": doc_b["errors"] - doc_a["errors"] == target_b_err - target_a_err == 92,
        "marker_delta_conserved": doc_b["markers_total"] - doc_a["markers_total"] == target_b_mk - target_a_mk == 147,
        "per_code_delta_matches_target_before_log": per_code_delta == expected_code_delta,
        "zero_error_file_delta_conserved": (doc_a["files_zero_error"] - doc_b["files_zero_error"]) == (1 if target_b_err > 0 and target_a_err == 0 else 0),
        "zero_error_zero_marker_delta_conserved": (doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"]) == (1 if target_b_err > 0 and target_a_err == 0 and target_b_mk > 0 and target_a_mk == 0 else 0),
        "no_error_regressions_in_any_file": err_regressions == [],
        "no_marker_regressions_in_any_file": mk_regressions == [],
        "no_other_file_zero_status_changed": zero_status_changes == [],
        "only_target_file_differs_between_trees": tree_diffs == [TARGET],
        "target_zero_errors": target_a_err == 0,
        "target_zero_active_markers": target_a_mk == 0,
        "target_zero_hard_markers": sum(target_hard.values()) == 0,
        "override_no_active_marker_text": active_scan_hits == {},
        "override_no_hard_marker_text": hard_scan_hits == {},
        "sources_388_both": doc_b["sources"] == 388 and doc_a["sources"] == 388,
        "refs_271_both": doc_b["refs"] == 271 and doc_a["refs"] == 271,
    }
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise SystemExit(f"verification checks failed: {failed}")

    verification = {
        "schema": "tam22-agent-48-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-48",
        "branch": "agent-48/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\11.0.101\\Roslyn\\bincore\\csc.dll",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "wave-3 merged 388-source baseline (raw388 + fixtures + tam02/09/10/11/12/13 overrides), tree digest 83b02c6a0f85dc64d875335646a3c4e27bc24050222f227543a79b7f54c5628c",
            "after_tree": "baseline + agent-48 MapManager.cs override (only MapManager.cs differs; all other 387 sources byte-identical)",
        },
        "before": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": dict(list(doc_b["per_code"].items())[:12]),
        "before_target": {"file": TARGET, "errors": target_b_err, "active_markers": target_b_mk, "error_codes": dict(sorted(codes_target.items()))},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "after_per_code_top": dict(list(doc_a["per_code"].items())[:12]),
        "after_target": {"file": TARGET, "errors": target_a_err, "active_markers": target_a_mk, "hard_markers": sum(target_hard.values())},
        "delta": {
            "errors": doc_a["errors"] - doc_b["errors"],
            "files_with_errors": doc_a["files_with_errors"] - doc_b["files_with_errors"],
            "files_zero_error": doc_a["files_zero_error"] - doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"],
            "markers": doc_a["markers_total"] - doc_b["markers_total"],
            "hard_markers": doc_a["hard_markers_total"] - doc_b["hard_markers_total"],
            "target_errors": target_a_err - target_b_err,
            "target_markers": target_a_mk - target_b_mk,
        },
        "per_code_delta": per_code_delta,
        "per_code_delta_matches_target_before_codes": per_code_delta == expected_code_delta,
        "error_decreases": err_decreases,
        "marker_decreases": mk_decreases,
        "regressions": {"per_file_errors": err_increases, "per_file_markers": mk_increases, "other_zero_status_changes": zero_status_changes},
        "tree_diff_files": tree_diffs,
        "conservation": {"all_files_checked": len(all_files), "checks": checks, "all_ok": all(checks.values())},
        "override": {
            "repo_path": REPO_PREFIX + TARGET,
            "bytes": len(ov_bytes),
            "lines": ov_text.count("\n"),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "hypothesis_labels": hypotheses,
            "active_marker_scan": active_scan_hits,
            "hard_marker_scan": hard_scan_hits,
        },
    }
    (out / "verification.json").write_text(json.dumps(verification, indent=1) + "\n", encoding="utf-8")

    baseline_errors_txt = [
        f"Baseline compiler errors for {TARGET} from C:\\dgps4-a48\\work\\tam22\\evidence_raw\\before.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        "",
    ] + target_lines
    (out / "baseline_MapManager_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-48 - full-tree Roslyn compile evidence (MapManager.cs, round 3)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a48\\work\\tam22\\il\\MapManager.il (137,090 B, 4,575 lines)
  ILSpy C# decompile C:\\taming\\ilspy_all\\MapManager.cs (50,486 B, 1,535 lines)
  Method RVAs from IL dump comments: .ctor 0x1b6ab0, <MoveCoroutine>d__74.Dispose 0x26f2,
    MoveNext 0x1b6ad0, IEnumerator<object>.get_Current 0x1b7894, IEnumerator.Reset 0x1b78a8,
    IEnumerator.get_Current 0x1b78f8, get_WL 0x1ce04, get_ML 0x1ceac, add_Arrived 0x1cf54,
    remove_Arrived 0x1d024, Start 0x1d0f4, MoveTo 0x1d320, MoveToPosition 0x1d580,
    MoveCoroutine 0x1d62c, GetBGMByPosition 0x1d694, IsPlayingBGM 0x1d9ac, SyncBGM 0x1dbfc,
    GetCanvasGroupByPosition 0x1dc70, SetCanvasGroupAlpha 0x1dee0, SetLobbyForAfterMSG 0x1dfc0,
    EnterNightMode 0x1dfe0, RefreshAfterMassageButtons 0x1e018, SetLobbyForClosed 0x1e15c,
    SetMapExpansion 0x1e23c, OnLaundryBasketClicked 0x1e63c,
    UpdateBasketTowelVisuals 0x1e65c, .ctor 0x1ecac, <EnterNightMode>b__81_0 0x1ed08

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {ov_text.count(chr(10))} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_w3 = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  after       = copy of baseline_w3 with only MapManager.cs replaced by the override
  diff check  = 387 other sources byte-identical (full recursive file hash comparison)

Commands:
  python C:\\taming\\compile_real.py --src C:\\dgps4-a48\\work\\tam22\\baseline_w3 --log C:\\dgps4-a48\\work\\tam22\\evidence_raw\\before.log --json C:\\dgps4-a48\\work\\tam22\\evidence_raw\\before.json --out-dll C:\\dgps4-a48\\work\\tam22\\evidence_raw\\before.dll
  python C:\\taming\\compile_real.py --src C:\\dgps4-a48\\work\\tam22\\after --log C:\\dgps4-a48\\work\\tam22\\evidence_raw\\after.log --json C:\\dgps4-a48\\work\\tam22\\evidence_raw\\after.json --out-dll C:\\dgps4-a48\\work\\tam22\\evidence_raw\\after.dll

Harness output:
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {doc_b['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {doc_a['files_zero_error_zero_markers']}}}

Per-file check ({TARGET}):
  before: {target_b_err} errors / {target_b_mk} active markers
  after:  {target_a_err} errors / {target_a_mk} active markers / {sum(target_hard.values())} hard markers
  baseline error codes fixed: {', '.join(f"{c}={n}" for c, n in sorted(codes_target.items()))}

Totals:
  before: {doc_b['errors']} errors / {doc_b['files_with_errors']} files_with_errors / {doc_b['files_zero_error']} files_zero_error / {doc_b['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_b['markers_total']} active markers / {doc_b['hard_markers_total']} hard markers
  after:  {doc_a['errors']} errors / {doc_a['files_with_errors']} files_with_errors / {doc_a['files_zero_error']} files_zero_error / {doc_a['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_a['markers_total']} active markers / {doc_a['hard_markers_total']} hard markers
  delta:  {doc_a['errors'] - doc_b['errors']} errors / {doc_a['files_with_errors'] - doc_b['files_with_errors']} files_with_errors / +{doc_a['files_zero_error'] - doc_b['files_zero_error']} files_zero_error / +{doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_a['markers_total'] - doc_b['markers_total']} markers / {doc_a['hard_markers_total'] - doc_b['hard_markers_total']} hard markers

Regression diff over all {len(all_files)} files (per_file_errors and per_file_markers):
  error increases: {err_increases}
  marker increases: {mk_increases}
  other zero-status changes: {zero_status_changes}
  error decreases: {err_decreases}
  marker decreases: {mk_decreases}

Conservation checks ({len(checks)}/{len(checks)} ok):
  all_ok={all(checks.values())}
  per_code_delta={per_code_delta}
  target_before_codes={dict(sorted(codes_target.items()))}

Marker scan of the override itself:
  active: {active_scan_hits}
  hard: {hard_scan_hits}
"""
    (out / "compile_run.txt").write_text(run_txt, encoding="utf-8")

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_MapManager_errors.txt"]
    script_self = Path(__file__)
    if script_self.exists() and script_self.resolve().parent != out.resolve():
        (out / script_self.name).write_text(script_self.read_text(encoding="utf-8"), encoding="utf-8")
    hashes = {name: {"bytes": (out / name).stat().st_size, "sha256": sha256_file(out / name)} for name in evidence_files + [script_self.name] if (out / name).exists()}

    manifest = {
        "task": "tam22",
        "helper": "agent-48",
        "role": "helper",
        "branch": "agent-48/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "slice": "MapManager.cs (full-file clean override; 92 -> 0 errors, 147 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump (C:\\dgps4-a48\\work\\tam22\\il\\MapManager.il, 137,090 B, 4,575 lines)",
                "ILSpy 11.3.0.10298 C# decompile (C:\\taming\\ilspy_all\\MapManager.cs, 50,486 B, 1,535 lines)",
                "raw stripped source baseline_w3\\MapManager.cs (38,848 B, 1,422 lines) for field/method signatures, headers and attributes",
            ],
            "methods": {
                "MapManager+<MoveCoroutine>d__74..ctor": "0x1b6ab0",
                "MapManager+<MoveCoroutine>d__74.Dispose": "0x26f2",
                "MapManager+<MoveCoroutine>d__74.MoveNext": "0x1b6ad0",
                "MapManager+<MoveCoroutine>d__74.IEnumerator<object>.get_Current": "0x1b7894",
                "MapManager+<MoveCoroutine>d__74.IEnumerator.Reset": "0x1b78a8",
                "MapManager+<MoveCoroutine>d__74.IEnumerator.get_Current": "0x1b78f8",
                "get_WL": "0x1ce04", "get_ML": "0x1ceac", "add_Arrived": "0x1cf54",
                "remove_Arrived": "0x1d024", "Start": "0x1d0f4", "MoveTo": "0x1d320",
                "MoveToPosition": "0x1d580", "MoveCoroutine": "0x1d62c",
                "GetBGMByPosition": "0x1d694", "IsPlayingBGM": "0x1d9ac", "SyncBGM": "0x1dbfc",
                "GetCanvasGroupByPosition": "0x1dc70", "SetCanvasGroupAlpha": "0x1dee0",
                "SetLobbyForAfterMSG": "0x1dfc0", "EnterNightMode": "0x1dfe0",
                "RefreshAfterMassageButtons": "0x1e018", "SetLobbyForClosed": "0x1e15c",
                "SetMapExpansion": "0x1e23c", "OnLaundryBasketClicked": "0x1e63c",
                "UpdateBasketTowelVisuals": "0x1e65c", "MapManager..ctor": "0x1ecac",
                "<EnterNightMode>b__81_0": "0x1ed08",
            },
        },
        "compiler": {
            "harness": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\11.0.101\\Roslyn\\bincore\\csc.dll",
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
        },
        "baseline": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")} | {"markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"]},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")} | {"markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"]},
        "delta": verification["delta"],
        "files": [{
            "file": TARGET,
            "repo_path": REPO_PREFIX + TARGET,
            "helper_copy": "taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "bytes": len(ov_bytes),
            "lines": ov_text.count("\n"),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "baseline_errors": target_b_err,
            "baseline_markers": target_b_mk,
            "after_errors": target_a_err,
            "after_markers": target_a_mk,
            "active_marker_scan": 0,
            "hard_marker_scan": 0,
            "compiler_diagnostics_for_file": 0,
            "hypothesis_labels": hypotheses,
            "no_cpp2il_markers": True,
        }],
        "regressions": {"per_file_errors": err_increases, "per_file_markers": mk_increases, "other_zero_status_changes": zero_status_changes},
        "tree_diff_files": tree_diffs,
        "conservation": verification["conservation"],
        "il_recovered": [
            "Fields/headers (raw388 + IL field table): Map Settings {mapRectTransform, bgBlackImage, moveDuration=2f}; Map Objects {lobbyCanvasGroup, hallCanvasGroup, landryRoomCanvasGroup, iconCanvasGroup, gaugeBarCanvasGroup, WLCanvasGroup, MLCanvasGroup, blockingImage}; Map Positions {lobby, hall=(-650,-269), landryRoom=(-169,-447)}; Touchable Objects {bgImage, lampOn, arrow_msgRoom, night, mirror, mirror_night, WLLockerlamp12, WLLockerlamp34, MLLockerlamp12, MLLockerlamp34, danaSD}; After Massage Buttons {goHomeButton, maintainButton}; Map Expansion Related {arrow_ML12, arrow_ML345, goWL12, goWL345, WL12, WL345, ML12, ML345, BG_WL, BG_ML, hall_MLFloor, sprite fields BG_ML1/2/3/3_ST/45/45_ST, BG_WL1/2/3/45, hall_MLFloor1/2/3}; Washing Machine Related {washingMachine_Content, washingMachine_vibration, basket1, basket2, basket3}; Towel Box Related {towelStation_Towel1/2/3}; Other Script References {[SerializeField] private SoundManager soundManager, [SerializeField] private FadeInOut fadeInOut}; public Action OnMoveComplete; public event Action<Vector2> Arrived (compiler backing field + add/remove accessors); private bool isMoving; private Vector2 currentTarget",
            "Nested state machine: [CompilerGenerated] private sealed class _003CMoveCoroutine_003Ed__74 : IEnumerator<object>, IEnumerator, IDisposable with private <>1__state, <>2__current, 5__2..5__12 fields and public <>4__this, toPosition, fromPosition; MoveNext 0x1b6ad0, Dispose 0x26f2, .ctor 0x1b6ab0, explicit IEnumerator members 0x1b7894/0x1b78a8/0x1b78f8",
            "get_WL/get_ML: reads DataManager.instance.nowPlayer.shopLevel; branches on shopLevel >= 3 (< 3) and returns a lost Vector2 local in each branch -> default(Vector2) (HYPOTHESIS)",
            "Start: SetCanvasGroupAlpha lobby/icon/gauge=1f, hall/landry/ML/WL=0f; if shopState != 1 { if shopState == 2 SetLobbyForClosed(); } else arrow_msgRoom.SetActive(false); RefreshAfterMassageButtons(); currentTarget=lobby; bGM=GetBGMByPosition(lobby)*; if bGM>=0 && !IsPlayingBGM(bGM) soundManager.PlayBGM(bGM); LobbyEasterEggs.SetLampLit(lampOn,true); LobbyEasterEggs.Attach(gameObject,lampOn,danaSD); SetMapExpansion()",
            "MoveTo(string): mapName.ToLower() switch lobby/hall/landryroom/wl/ml -> field position; default Debug.LogWarning(\"Unknown map name: \"+mapName)+return; if !isMoving spawn _003CMoveCoroutine_003Ed__74(0) with <>4__this=this, fromPosition=currentTarget, toPosition=target, StartCoroutine, currentTarget=target",
            "MoveToPosition(Vector2): if !isMoving spawn coroutine with toPosition=targetPosition, fromPosition=currentTarget, StartCoroutine, currentTarget=targetPosition",
            "MoveCoroutine(from,to): allocates _003CMoveCoroutine_003Ed__74(0), sets <>4__this=this, fromPosition, toPosition and returns it ([IteratorStateMachine])",
            "GetBGMByPosition(Vector2): position==landryRoom -> (shopState==2 ? 1 : 4); position==lobby||hall||ML||WL -> (shopState==2 ? 1 : 2); else -1; equality is inlined Vector2 == as (a-b).sqrMagnitude < 9.9999994E-11f",
            "IsPlayingBGM(int): true unless (soundManager!=null && BGM!=null && bgmClips!=null && index>=0 && index<bgmClips.Length) with !BGM.isPlaying -> false else BGM.clip == bgmClips[index]",
            "SyncBGM: GetBGMByPosition(currentTarget)*; if >=0 && !IsPlayingBGM -> soundManager.PlayBGM(bGM)",
            "GetCanvasGroupByPosition(Vector2): position==lobby/hall/landryRoom/WL/ML -> matching CanvasGroup, else null (Vector2 == inlined as epsilon test)",
            "SetCanvasGroupAlpha(CanvasGroup,float): null guard; group.alpha=alpha; if 0f < alpha { if !gameObject.activeInHierarchy SetActive(true) } else SetActive(false)",
            "SetLobbyForAfterMSG: arrow_msgRoom.SetActive(false)",
            "EnterNightMode: fadeInOut.FadeThrough(lambda <EnterNightMode>b__81_0): nowPlayer.shopState=2 (via set_shopState); SetLobbyForClosed(); RefreshAfterMassageButtons(); bGM=GetBGMByPosition(currentTarget)*; if >=0 && !IsPlayingBGM soundManager.PlayBGM(bGM); if ArinLobbyFlow.Instance != null RefreshPlacement(); TimeSlotCard.Show()",
            "RefreshAfterMassageButtons: if goHomeButton!=null SetActive(shopState==1 || shopState==2); if maintainButton!=null SetActive(shopState==1)",
            "SetLobbyForClosed: arrow_msgRoom.SetActive(false); LobbyEasterEggs.SetLampLit(lampOn,true); mirror=false; mirror_night=true; night=true; WLLockerlamp12/34=true; MLLockerlamp12/34=true; danaSD=false",
            "SetMapExpansion: shopLevel<3 -> arrow_ML12/goWL12/WL12/ML12=true and arrow_ML345/goWL345/WL345/ML345=false (else inverse); shopLevel==1 BG_ML1/BG_WL1/hall_MLFloor1; ==2 BG_ML2/BG_WL2/hall_MLFloor2; ==3 BG_ML3/BG_WL3 (+BG_ML3_ST if seeThrough) hall_MLFloor3; <4 return; else BG_ML45/BG_WL45 (+BG_ML45_ST if seeThrough) hall_MLFloor3",
            "OnLaundryBasketClicked: LaundryBasketTalk.Play(this)",
            "UpdateBasketTowelVisuals: baskets = basket3!=null ? [basket1,basket2,basket3] : [basket1,basket2]; pattern int[] selected by baskets.Length==3 ([1,0,2,0,1,2,0,1,2] 9 ints at PE RVA 0x2100) or [1,0,1,0,1,0] (6 ints at RVA 0x2218) verified by direct PE parse; num=Random.Range(0,3); active=num==0; counts=new int[baskets.Length]*; if num==0 counts all 0 else num2=Random.Range(0,pattern.Length+1) and counts[pattern[i]]++ for i<num2; for each basket j if != null for k in 0..2 GetChild(k).gameObject.SetActive(k<counts[j]); towelCount = num==0 ? Random.Range(0,3) : float-to-int((float)((pattern.Length-num2)/pattern.Length)*3f)*; towels=[towel1,towel2,towel3], SetActive(l<towelCount); washingMachine_vibration.SetActive(active); washingMachine_Content.SetActive(active)",
            "MapManager..ctor: stores moveDuration=2f, lobby=(0,0), hall=(-650,-269), landryRoom=(-169,-447) restored as field initializers (HYPOTHESIS for lost lobby y)",
            "MoveNext: state 0 -> blockingImage on, toBGM=GetBGMByPosition(toPosition)*, changeBGM=toBGM>=0 && !IsPlayingBGM, if changeBGM StopBGM, isMoving=true, startPosition=mapRectTransform.anchoredPosition, endPosition=toPosition, isFromLobby=fromPosition==lobby, isToLobby=toPosition==lobby, startAlpha=0: isFromLobby&&!isToLobby -> endAlpha=1; isToLobby&&!isFromLobby -> startAlpha=1,endAlpha=0; else if bgBlackImage!=null -> start=end=bgBlackImage.color.a*, else 0/0; fromCanvasGroup=GetCanvasGroupByPosition(fromPosition)*, toCanvasGroup=GetCanvasGroupByPosition(toPosition)*, elapsedTime=0; loop while moveDuration>elapsedTime: elapsedTime+=Time.deltaTime, t=elapsedTime/moveDuration, anchoredPosition=Vector2.Lerp(start,end,Clamp01(t))*, bgBlackImage.color.a=Mathf.Lerp(startAlpha,endAlpha,Clamp01(t))*; canvas fades if both groups != null and != each other: from=1-Clamp01(t), to=Clamp01(t+t), and isFromLobby&&!isToLobby -> icon/gauge 1-Clamp01(t); else isToLobby -> icon/gauge Clamp01(t+t); yield null; exit: anchoredPosition=endPosition*, bgBlackImage.color.a=endAlpha*, isMoving=false, blockingImage off, if changeBGM PlayBGM(toBGM), OnMoveComplete captured-null-invoke, Arrived(toPosition)*",
        ],
        "hypotheses": [
            "get_WL/get_ML: both shopLevel branches return an uninitialized Vector2 local in the lifted IL; both constants are lost and returned as default(Vector2) instead of inventing coordinates",
            "Field defaults: lifted .ctor stores moveDuration=2f, lobby from ldc.i4 0 (lobby.y lost, set 0), hall from immediates 0xC4228000/0xC3868000 = (-650,-269), landryRoom from 0xC3290000/0xC3DF8000 = (-169,-447)",
            "Vector2 equality tests in Start/GetBGMByPosition/GetCanvasGroupByPosition/MoveNext are written as == because lifted IL inlines them as sqrMagnitude < 9.9999994E-11f",
            "Lost Vector2 operands: Start GetBGMByPosition(lobby); SyncBGM and EnterNightMode lambda GetBGMByPosition(currentTarget); MoveNext GetBGMByPosition(toPosition), GetCanvasGroupByPosition(fromPosition/toPosition), Vector2.Lerp(startPosition,endPosition,Clamp01(t)), final anchoredPosition=endPosition, Arrived(toPosition)",
            "MoveNext bgBlackImage alpha: initial startAlpha/endAlpha both = current bgBlackImage.color.a; loop alpha = Mathf.Lerp(startAlpha,endAlpha,Clamp01(t)); final alpha = endAlpha",
            "MoveNext Mathf.Clamp01 write-back lost; Clamp01(t) and Clamp01(t+t) applied per surviving IL clamp sites",
            "MoveNext final OnMoveComplete read from field after nulling it instead of a local (lift artifact) -> invoke captured local under null check",
            "UpdateBasketTowelVisuals counts array length load lost -> new int[baskets.Length]; float-to-int helper 0x1803EDE40 -> Mathf.RoundToInt (reachable f is exactly 0f or 3f)",
            "Nested state machine: outer redundant _003C_003E1__state=0 stores dropped (private <>1__state, ctor already sets it); IEnumerator.Reset throws NotSupportedException; .ctor keeps call to empty Dispose(); lifted NullReferenceException artifact blocks omitted",
            "PE-verified pattern tables: 9 ints at RVA 0x2100 = (1,0,2,0,1,2,0,1,2); 6 ints at RVA 0x2218 = (1,0,1,0,1,0) parsed from Assembly-CSharp.dll image bytes",
        ],
        "evidence_files": hashes,
        "not_done": [
            "MapManager.cs only in this round; other cluster-H files remain for owner/other helpers. No partial candidates were left behind.",
            "Unity Editor/iOS compile blocked (MDRG Unity repo account suspended); full-tree Roslyn compile (388 sources / 271 refs) is the build verification. Lost WL/ML Vector2 constants and lost Vector2 operands are labelled HYPOTHESIS inline and cannot be recovered from managed IL alone.",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print("OK", json.dumps({"errors_before": doc_b["errors"], "errors_after": doc_a["errors"], "markers_before": doc_b["markers_total"], "markers_after": doc_a["markers_total"], "target": [target_b_err, target_a_err, target_b_mk, target_a_mk], "checks": len(checks)}))


if __name__ == "__main__":
    main()

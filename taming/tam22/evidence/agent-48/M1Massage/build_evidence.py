#!/usr/bin/env python3
"""Build tam22 agent-48 Roslyn evidence for the M1Massage.cs clean override.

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
TARGET = "M1Massage.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 275, 23496)
EXPECTED_AFTER = (12748, 110, 278, 276, 23255)
EXPECTED_ERROR_DELTA = 101
EXPECTED_MARKER_DELTA = 241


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
    ov_sha = hashlib.sha256(ov_bytes).hexdigest()
    ov_lines = ov_text.count("\n")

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
        "error_delta_conserved": doc_b["errors"] - doc_a["errors"] == target_b_err - target_a_err == EXPECTED_ERROR_DELTA,
        "marker_delta_conserved": doc_b["markers_total"] - doc_a["markers_total"] == target_b_mk - target_a_mk == EXPECTED_MARKER_DELTA,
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
        "round": 4,
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "wave-3 merged 388-source baseline (C:\\taming\\baseline_wave3 restored from agent-47 taming_full.tgz; totals identical to rounds 1-3 baseline: 12849/111/277/275/23496)",
            "after_tree": "baseline + agent-48 M1Massage.cs override (only M1Massage.cs differs; all other 387 sources byte-identical)",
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
            "lines": ov_lines,
            "sha256": ov_sha,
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
    (out / "baseline_M1Massage_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-48 - full-tree Roslyn compile evidence (M1Massage.cs, round 4)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a48\\work\\tam22\\il\\M1Massage.il (182,947 B, 6,401 lines)
  ILSpy C# decompile C:\\taming\\ilspy_all\\M1Massage.cs (59,555 B, 1,976 lines)
  stripped baseline C:\\taming\\baseline_wave3\\M1Massage.cs (55,790 B, 1,954 lines, 101 errors / 241 markers)
  Method RVAs from IL dump comments: get_Instance 0x64c7c, set_Instance 0x64c94,
    get_CanUndress 0x64cb0, get_IsActive 0x64d9c, get_Playable 0x64e20, get_State 0x64e78,
    get_Runner 0x64ec8, Awake 0x64f18, OnDestroy 0x64f70, OnLanguageChanged 0x64fe4,
    Begin 0x65018, Stop 0x65218, Refresh 0x652dc, Play 0x65698, PlayRoutine 0x6576c,
    PlayCutAnimation 0x657cc, LimitRoutine 0x65980, ClimaxRoutine 0x659c4, End 0x65a08,
    Undress 0x65a4c, MinOrgasm 0x65ab8, MaxToleranceLevel 0x65b80, GetToleranceLevel 0x65ca8,
    ExpToNext 0x65cf0, AddToleranceExp 0x65d10, RefreshTolerance 0x66104, FindTolerance 0x6622c,
    LoadTable 0x66330, .ctor 0x66758; iterator MoveNext: PlayRoutine d__40 0x1c5094,
    LimitRoutine d__42 0x1c4e40, ClimaxRoutine d__43 0x1c4980, End d__44 0x1c4c70,
    Undress d__45 0x1c645c

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {ov_lines} lines
  SHA-256 {ov_sha}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_w3 = wave-3 merged 388-source baseline (raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides)
  after       = copy of baseline_w3 with only M1Massage.cs replaced by the override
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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_M1Massage_errors.txt"]
    script_self = Path(__file__)
    if script_self.exists() and script_self.resolve().parent != out.resolve():
        (out / script_self.name).write_text(script_self.read_text(encoding="utf-8"), encoding="utf-8")
    hashes = {name: {"bytes": (out / name).stat().st_size, "sha256": sha256_file(out / name)} for name in evidence_files + [script_self.name] if (out / name).exists()}

    manifest = {
        "task": "tam22",
        "helper": "agent-48",
        "role": "helper",
        "branch": "agent-48/help-tam22",
        "round": 4,
        "date_utc": "2027-01-01",
        "slice": "M1Massage.cs (full-file clean override; 101 -> 0 errors, 241 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump (C:\\dgps4-a48\\work\\tam22\\il\\M1Massage.il, 182,947 B, 6,401 lines)",
                "ILSpy 11.3.0.10298 C# decompile (C:\\taming\\ilspy_all\\M1Massage.cs, 59,555 B, 1,976 lines)",
                "stripped source baseline_w3\\M1Massage.cs (55,790 B, 1,954 lines) for field/method signatures, headers and attributes",
            ],
            "methods": {
                "get_Instance": "0x64c7c", "set_Instance": "0x64c94",
                "get_CanUndress": "0x64cb0", "get_IsActive": "0x64d9c",
                "get_Playable": "0x64e20", "get_State": "0x64e78",
                "get_Runner": "0x64ec8", "Awake": "0x64f18", "OnDestroy": "0x64f70",
                "OnLanguageChanged": "0x64fe4", "Begin": "0x65018", "Stop": "0x65218",
                "Refresh": "0x652dc", "Play": "0x65698", "PlayRoutine": "0x6576c",
                "PlayCutAnimation": "0x657cc", "LimitRoutine": "0x65980",
                "ClimaxRoutine": "0x659c4", "End": "0x65a08", "Undress": "0x65a4c",
                "MinOrgasm": "0x65ab8", "MaxToleranceLevel": "0x65b80",
                "GetToleranceLevel": "0x65ca8", "ExpToNext": "0x65cf0",
                "AddToleranceExp": "0x65d10", "RefreshTolerance": "0x66104",
                "FindTolerance": "0x6622c", "LoadTable": "0x66330", ".ctor": "0x66758",
                "M1Massage+<PlayRoutine>d__40.MoveNext": "0x1c5094",
                "M1Massage+<LimitRoutine>d__42.MoveNext": "0x1c4e40",
                "M1Massage+<ClimaxRoutine>d__43.MoveNext": "0x1c4980",
                "M1Massage+<End>d__44.MoveNext": "0x1c4c70",
                "M1Massage+<Undress>d__45.MoveNext": "0x1c645c",
            },
        },
        "compiler": {
            "harness": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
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
            "lines": ov_lines,
            "sha256": ov_sha,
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
            "Usings System/System.Collections/System.Collections.Generic/System.Globalization/Spine/Spine.Unity/UnityEngine/WRMY.Lobby; global public class M1Massage : MonoBehaviour; nested private struct M1Action { string key; float limit; float orgasm; float minOrgasm; float maxOrgasm; int exp; } (field order verified from IL field table)",
            "Serialized fields and attributes: [Header(\"Demo\")][Tooltip(\"Play M1 in the demo build too. Off = the SM list stays locked in the demo\")][SerializeField] bool playableInDemo; [Header(\"Limit\")][Tooltip(\"Limit gain is divided by (1 + M / this). M 50 -> half\")][SerializeField] float mHalfLimit=50f; [Header(\"Not Ready (orgasm below the action's minimum)\")][Tooltip(\"Limit gain multiplier when orgasm is 0 (fully not ready). Scales down to x1 at the minimum\")][SerializeField] float notReadyLimitMultiplier=2f; [Tooltip(\"Orgasm gain multiplier when orgasm is 0 (fully not ready). Scales up to x1 at the minimum\")][Range(0f,1f)][SerializeField] float notReadyOrgasmMultiplier=0.2f; [Header(\"Tolerance\")][Tooltip(\"Exp needed from level 1 to 2. Each next level needs this much more\")][SerializeField] int toleranceExpStep=20; [Tooltip(\"Action minimum orgasm lowered per tolerance level above 1\")][SerializeField] float minOrgasmCutPerTolerance=5f; [Header(\"Playback\")][SerializeField] float actionSeconds=1.6f; private readonly List<M1Action> actions; private bool active; private bool playing; private int turn; private int pose; private float savedLimit; private readonly bool[] undressPushed; private string exitKey; private Color titleColor; private Action exit; private Coroutine routine; public static M1Massage Instance { get; private set; }",
            "Ctor (0x66758): stores mHalfLimit=50f, notReadyLimitMultiplier=2f, notReadyOrgasmMultiplier=0.2f, toleranceExpStep=20, minOrgasmCutPerTolerance=5f, actionSeconds=1.6f, actions=new List<M1Action>(), undressPushed=new bool[2], calls MonoBehaviour..ctor",
            "get_CanUndress (0x64cb0): Instance != null && Instance.active && !Instance.playing (UnityEngine.Object op_Inequality); get_IsActive (0x64d9c): Instance != null && Instance.active; get_Playable (0x64e20): !DataManager.IsDemo || playableInDemo; get_State (0x64e78): MassageStateManager.Instance.State; get_Runner (0x64ec8): SMMassage.Instance != null ? SMMassage.Instance : this",
            "Awake (0x64f18): Instance=this; LoadTable(); LanguageManager.OnLanguageChanged += OnLanguageChanged; OnDestroy (0x64f70): LanguageManager.OnLanguageChanged -= OnLanguageChanged; if (Instance == this) Instance=null; OnLanguageChanged (0x64fe4): if (active) Refresh()",
            "Begin (0x65018): pose=poseNumber; exitKey=exitEntryKey; exit=onExit; titleColor=listTitleColor; active=true; turn=1; undressPushed[1]=false; undressPushed[0]=false; savedLimit=State.limit; State.limit=0f; State.orgasm=0f; if (MassageGaugeUI.Instance != null) MassageGaugeUI.Instance.RefreshAll(true, -1f); RefreshTolerance(); t=FindTolerance(pose); Debug.Log string.Format(\"[M1] Start: pose {0}, tolerance Lv{1} (max Lv{2})\", ...); Refresh()",
            "Stop (0x65218): if (!active) return; if (routine != null) Runner.StopCoroutine(routine); routine=null; active=false; State.limit=savedLimit",
            "Refresh (0x652dc): if (ActionListPanel.Instance == null) return; new List<ActionListPanel.CustomEntry>(); foreach action in actions: orgasm=State.orgasm; suffix=null; if (orgasm >= action.maxOrgasm) suffix=\" <color=#9A9A9A><size=18>\"+GetText(\"m1_tag_maxed\")+\"</size></color>\"; else state=State; level=FindTolerance(pose)?.level ?? 1; min=action.minOrgasm - (level-1)*minOrgasmCutPerTolerance; if (min < 0f) min=0f; if (min > state.orgasm) suffix=\" <color=#E06A6A><size=18>\"+GetText(\"m1_tag_early\")+\"</size></color>\"; onClick lambda (if (active && !playing) routine = Runner.StartCoroutine(PlayRoutine(action))); add entry; then add exit entry; ActionListPanel.Instance.ShowCustomEntries(\"sm_m_list_title\", list, titleColor, null)",
            "Play (0x65698): if (active && !playing) routine = Runner.StartCoroutine(PlayRoutine(action))",
            "PlayRoutine (0x6576c): playing=true; Refresh(); PlayCutAnimation(action.key); HStatus.OnActionContact(action.key, null); level=FindTolerance(pose)?.level ?? 1; minOrgasm=action.minOrgasm-(level-1)*minOrgasmCutPerTolerance; notReady=0; if (minOrgasm > 0f) { notReady=(minOrgasm-State.orgasm)/minOrgasm; clamp to 0..1 (0 > x -> 0, x > 1 -> 1) }; nowPlayer=DataManager.instance.nowPlayer; half = mHalfLimit > 1f ? mHalfLimit : 1f; notReadyLimit = (mHalfLimit < 1f) ? 0f : clamp01(notReady); ratio=nowPlayer.m/half (PlayerData.m offset 0x6C); limitGain = action.limit/(1+ratio) * (1 + (notReadyLimitMultiplier-1)*notReadyLimit); notReadyOrg=Clamp01(notReady); orgasmGain = action.orgasm * (1 + (notReadyOrgasmMultiplier-1)*notReadyOrg); State.limit = Mathf.Min(100f, State.limit + limitGain); if (action.maxOrgasm > State.orgasm) State.orgasm = Mathf.Min(action.maxOrgasm, State.orgasm + orgasmGain); if (MassageGaugeUI.Instance != null) MassageGaugeUI.Instance.RefreshAll(false, actionSeconds*0.8f); Debug.Log(first string.Format + second string.Format); yield return new WaitForSeconds(actionSeconds); AddToleranceExp(action.exp); if (State.limit >= 100f) yield return LimitRoutine(); else if (State.orgasm >= 100f) yield return ClimaxRoutine(); else { turn++; playing=false; routine=null; Refresh(); }",
            "PlayRoutine log strings: \"[M1] Turn {0}: {1} (min {2:0.#} / max {3:0.#}, not ready {4:0.##}) \" concatenated with \"limit +{0:0.#} -> {1:0.#}, orgasm {2:0.#} -> {3:0.#}\"; second Format args preserved verbatim as limitGain, State.limit, orgasmGain, State.orgasm",
            "PlayCutAnimation (0x657cc, static): obj = SMMassage.Instance != null ? SMMassage.Instance.CutSkeleton : null; if (obj == null) return; sg=(SkeletonGraphic)obj; if (sg.Skeleton == null) return; if (sg.Skeleton.Data.FindAnimation(key) != null) { sg.AnimationState.SetAnimation(0, key, false); if (sg.Skeleton.Data.FindAnimation(\"idle\") != null) sg.AnimationState.AddAnimation(0, \"idle\", true, 0f); } (lifted IL shows ldfld Skeleton::data; written as public Data property)",
            "LimitRoutine (0x65980): Debug.Log(\"[M1] End: limit reached\"); if (SMMassage.Instance != null) yield return SMMassage.Instance.SayOnCut($\"m1_limit_{Random.Range(1, 3)}\"); else yield return End(); (string.Format(\"m1_limit_{0}\", Random.Range(1,3)) in IL, ends after the single yield)",
            "ClimaxRoutine (0x659c4): Debug.Log(\"[M1] End: Arin climaxed (M2 not made yet)\"); if (TipToast.Instance != null) TipToast.Instance.ShowTextWhen(LanguageManager.GetText(\"m1_climax_wip\"), () => true); if (SMMassage.Instance != null) yield return SMMassage.Instance.SayOnCut(\"m1_climax_arin_1\"); else yield return End(); (ends after the single yield)",
            "End (0x65a08): yield return new WaitForSeconds(0.4f); routine=null; exitAction=exit; playing=false; if (exitAction != null) exitAction();",
            "Undress (0x65a4c): playing=true; Refresh(); nowPlayer=DataManager.instance.nowPlayer; success=false; if (neededM > nowPlayer.m) key=\"m1_undress_never_1\"; else if (50f < nowPlayer.m || 50f < State.orgasm || undressPushed[top ? 0 : 1]) { key = top ? \"m1_undress_bra_1\" : \"m1_undress_panty_1\"; success=true; } else key=\"m1_undress_refuse_1\"; if (SMMassage.Instance != null) yield return SMMassage.Instance.SayOnCut(key); if (done != null) done(success); playing=false; Refresh();",
            "MinOrgasm (0x65ab8): level=FindTolerance(pose)?.level ?? 1; cut=(level-1)*minOrgasmCutPerTolerance; min=action.minOrgasm-cut; return 0f < min ? min : 0f (NaN -> 0f, not Mathf.Max)",
            "MaxToleranceLevel (0x65b80, static): n=DataManager.instance.nowPlayer.m-20f; n2=n/10f; level=Math.Floor(n2)+1.0 (double); if (level < 1.0) return 1; return level > 7.0 ? 7 : (int)level; GetToleranceLevel (0x65ca8, static public): FindTolerance(pose)?.level ?? 1; ExpToNext (0x65cf0): level * toleranceExpStep",
            "AddToleranceExp (0x65d10): if (amount <= 0) return; t=FindTolerance(pose); if (t==null) { t=new ArinTolerance { pose=pose }; DataManager.instance.nowPlayer.arinTolerance.Add(t); } max=MaxToleranceLevel(); t.exp += amount; while (t.level < max) { need=toleranceExpStep*t.level; if (t.exp < need) break; t.level++; t.exp -= need; Debug.Log(string.Format(\"[M1] Tolerance up: pose {0} -> Lv{1}\", ...)); LobbyToast.Show(string.Format(LanguageManager.GetText(\"tolerance_up\"), ...), LanguageManager.GetFont(PlayerPrefs.GetInt(\"Language\", 0)), default(Vector2)); } if (t.level >= max) { cap=toleranceExpStep*t.level; if (t.exp >= cap) t.exp=cap; } RefreshTolerance()",
            "RefreshTolerance (0x66104): t=FindTolerance(pose); (level,exp) = t != null ? (t.level, t.exp) : (1, 0); if (MassageGaugeUI.Instance == null) return; need=level*toleranceExpStep; q=exp/need (int32 mul/div); ratio=Mathf.Clamp01((float)q); MassageGaugeUI.Instance.SetTolerance(level, ratio)",
            "FindTolerance (0x6622c, static): DataManager.instance.nowPlayer.arinTolerance.Find(t => t.pose == pose)",
            "LoadTable (0x66330): TextAsset table=Resources.Load<TextAsset>(\"M1Table\"); if (table != null) { inv=CultureInfo.InvariantCulture; rows=LanguageManager.ParseCsv(table.text); for (i=1; i<rows.Count; i++) { row=rows[i]; if (row.Count >= 6 && row[0].Trim().Length != 0) { key=row[0].Trim(); float.TryParse(row[1].Trim(), NumberStyles.Float, inv, out limit); ... row[2] orgasm, row[3] minOrgasm, row[4] maxOrgasm; int.TryParse(row[5].Trim(), out exp); if (!(limit > 0f)) limit=100f; actions.Add(new M1Action { ... }); } } } else Debug.LogError(\"[M1] Resources/M1Table.csv not found\")",
        ],
        "hypotheses": [
            "Begin: boxed arguments of the \"[M1] Start: pose {0}, tolerance Lv{1} (max Lv{2})\" Format call were dropped (notes at IL_00cd/IL_01d1/IL_01e4; MaxToleranceLevel survives only on the t==null path) -> restored as pose, t?.level ?? 1, MaxToleranceLevel()",
            "Refresh: CustomEntry field stores were dropped (opaque locals 39/41 and 42/43/45, no stfld): action row restored as { key=action.key, interactable=true, onClick, suffix, spaceBefore=false }; exit row as { key=exitKey, interactable=true, onClick=exit, spaceBefore=true }; ShowCustomEntries titleColor Color? ctor verified at IL_023c-0244 (source field load dropped -> titleColor field), onReset local 5 is never assigned -> null",
            "PlayRoutine: first Format call dropped turn (unset local 126), action label (whole M1Action boxed at IL_07df; restored action.key) and three unset boxed locals 144/147/150 restored as minOrgasm, action.maxOrgasm, notReady in placeholder order; second Format call args survived verbatim",
            "PlayRoutine: State.orgasm 100f guard compared with a placeholder 0f in IL; restored as State.orgasm >= 100f mirroring the explicit `!(limit < 100)` limit guard",
            "PlayCutAnimation: AddAnimation delay argument is an uninitialized local in IL -> 0f",
            "Undress: dropped indirect call [v280 @ rcx_v4 (Action<bool>)+18] restored as done(success); null guard survives at IL_02f6-0315; undressPushed index is (top == 0 ? 1 : 0) from IL_0047-0054 (`ldc.i4 0; ceq`) i.e. top ? 0 : 1",
            "AddToleranceExp: boxed arguments of the tolerance-up Debug.Log and of the tolerance_up string.Format were dropped -> pose, t.level and t.level (only values in scope matching surrounding stores)",
            "LoadTable: M1Action struct stores dropped; CSV columns 0..5 mapped to key/limit/orgasm/minOrgasm/maxOrgasm/exp in struct declaration order; surviving `!(limit > 0f)` guard clamps limit to 100f",
            "MaxToleranceLevel: conv.i4 between the double bounds check and return dropped -> (int)level after 1..7 bounds",
            "notReadyLimit: surviving IL guard is `1f > mHalfLimit -> 0f` else clamp(notReady, 0, 1); labelled from the Limit tooltip (HYPOTHESIS on source intent, exact arithmetic preserved)",
            "PlayCutAnimation: lifted IL `ldfld Skeleton::data` written as the public Skeleton.Data property of the referenced spine-csharp.dll (compile-verified against C:\\taming\\unityrefs\\refs2\\spine-csharp.dll)",
        ],
        "evidence_files": hashes,
        "not_done": [
            "M1Massage.cs only in this round; other cluster-H files remain for owner/other helpers. No partial candidates were left behind.",
            "Unity Editor/iOS compile blocked (MDRG Unity repo account suspended); full-tree Roslyn compile (388 sources / 271 refs) is the build verification. Dropped boxed arguments / struct stores / entry fields are labelled HYPOTHESIS inline and cannot be recovered from managed IL alone.",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print("OK", json.dumps({"errors_before": doc_b["errors"], "errors_after": doc_a["errors"], "markers_before": doc_b["markers_total"], "markers_after": doc_a["markers_total"], "target": [target_b_err, target_a_err, target_b_mk, target_a_mk], "checks": len(checks)}))


if __name__ == "__main__":
    main()

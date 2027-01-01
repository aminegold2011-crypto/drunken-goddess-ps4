#!/usr/bin/env python3
"""Build tam22 agent-47 Roslyn evidence for the StatusPageBuilder.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths, independently re-scans
the source trees for active and hard markers, recomputes zero-error+zero-marker
counts from the normalized maps, proves per-file delta conservation, checks that
only StatusPageBuilder.cs differs between the two trees, checks the per-code
diagnostic delta equals the baseline target error histogram, checks that no
parse-error diagnostics are present, and writes the committed evidence files.
"""
import argparse, collections, hashlib, json, re
from pathlib import Path

ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
PARSE_ERROR_CODES = (
    "CS1002", "CS1003", "CS1010", "CS1012", "CS1022", "CS1026", "CS1031",
    "CS1513", "CS1519", "CS1520", "CS1525", "CS8025",
)
RX_DIAG = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
TARGET = "StatusPageBuilder.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12760, 110, 278, 272, 23328)
EXPECTED_TARGET_ERR_DELTA = 89
EXPECTED_TARGET_MK_DELTA = 168
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 276


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    """Map csc cwd-relative or absolute paths to tree-relative posix keys."""
    marker_set = set(marker_keys)
    out = {}
    unresolved = []
    for k, v in raw_errors.items():
        rel = k.replace("\\", "/")
        if rel not in marker_set:
            parts = rel.split("/")
            if parts and tree_name in parts:
                rel = "/".join(parts[parts.index(tree_name) + 1:])
            else:
                rel = parts[-1] if len(parts) == 1 else rel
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


def parse_log(log_path: Path, target=None):
    codes = collections.Counter()
    lines = []
    all_codes = collections.Counter()
    parse_codes = collections.Counter()
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = RX_DIAG.match(line)
        if not m:
            continue
        code = m.group(4)
        all_codes[code] += 1
        if code in PARSE_ERROR_CODES:
            parse_codes[code] += 1
        if target is None:
            continue
        path = m.group(1).replace("\\", "/")
        if path == target or path.endswith("/" + target):
            codes[code] += 1
            lines.append(line)
    return codes, lines, all_codes, parse_codes


def warnings_for_target(log_path: Path, target: str):
    out = []
    needle = "("
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ": warning " not in line:
            continue
        head = line.split(needle, 1)[0].replace("\\", "/")
        if head == target or head.endswith("/" + target):
            out.append(line)
    return out


def tree_file_hashes(tree: Path):
    return {p.relative_to(tree).as_posix(): sha256_file(p) for p in sorted(tree.rglob("*.cs"))}


def build_compile_doc(raw, tree: Path, name: str, normalized_errors, active, hard):
    markers = {k: active[k] for k in sorted(active)}
    hard_per_file = {k: sum(v.values()) for k, v in sorted(hard.items()) if v}
    hard_files = sorted(hard_per_file)
    zero_zero = sum(1 for k in markers if normalized_errors.get(k, 0) == 0 and markers[k] == 0)
    return {
        "schema": "tam22-agent-47-compile/1",
        "tree_label": name,
        "rc": raw["rc"],
        "sources": raw["sources"],
        "refs": raw["refs"],
        "errors": raw["errors"],
        "files_with_errors": raw["files_with_errors"],
        "files_zero_error": raw["files_zero_error"],
        "files_zero_error_zero_markers": zero_zero,
        "raw_harness_files_zero_error_zero_markers": raw["files_zero_error_zero_markers"],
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

    codes_target, target_lines, all_codes_before, parse_codes_before = parse_log(Path(args.before_log), TARGET)
    _, target_after_lines, all_codes_after, parse_codes_after = parse_log(Path(args.after_log), TARGET)
    warnings_target_before = warnings_for_target(Path(args.before_log), TARGET)
    warnings_target_after = warnings_for_target(Path(args.after_log), TARGET)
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
    target_hard = hard_a.get(TARGET, 0)

    override = Path(args.override)
    ov_bytes = override.read_bytes()
    ov_text = ov_bytes.decode("utf-8")
    active_scan_hits = {m: ov_text.count(m) for m in ACTIVE_MARKERS if ov_text.count(m)}
    hard_scan_hits = {m: ov_text.count(m) for m in HARD_MARKERS if ov_text.count(m)}
    hypotheses = sum(1 for line in ov_text.splitlines() if "HYPOTHESIS" in line)

    hashes_b = tree_file_hashes(before_tree)
    hashes_a = tree_file_hashes(after_tree)
    differing_files = sorted(k for k in set(hashes_b) | set(hashes_a) if hashes_b.get(k) != hashes_a.get(k))
    other_sources_identical = differing_files == [TARGET] and len(hashes_b) == len(hashes_a) == 388
    override_matches_tree = hashlib.sha256(ov_bytes).hexdigest() == hashes_a.get(TARGET)

    checks = {
        "before_totals_match_expected_baseline": (doc_b["errors"], doc_b["files_with_errors"], doc_b["files_zero_error"], doc_b["files_zero_error_zero_markers"], doc_b["markers_total"]) == EXPECTED_BEFORE,
        "after_totals_match_expected": (doc_a["errors"], doc_a["files_with_errors"], doc_a["files_zero_error"], doc_a["files_zero_error_zero_markers"], doc_a["markers_total"]) == EXPECTED_AFTER,
        "error_delta_conserved": doc_b["errors"] - doc_a["errors"] == target_b_err - target_a_err == EXPECTED_TARGET_ERR_DELTA,
        "marker_delta_conserved": doc_b["markers_total"] - doc_a["markers_total"] == target_b_mk - target_a_mk == EXPECTED_TARGET_MK_DELTA,
        "per_code_delta_matches_target_before_log": per_code_delta == expected_code_delta,
        "zero_error_file_delta_conserved": (doc_a["files_zero_error"] - doc_b["files_zero_error"]) == (1 if target_b_err > 0 and target_a_err == 0 else 0),
        "zero_error_zero_marker_delta_conserved": (doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"]) == (1 if target_b_err > 0 and target_a_err == 0 and target_b_mk > 0 and target_a_mk == 0 else 0),
        "no_error_regressions_in_any_file": err_regressions == [],
        "no_marker_regressions_in_any_file": mk_regressions == [],
        "no_other_file_zero_status_changed": zero_status_changes == [],
        "target_zero_errors": target_a_err == 0,
        "target_zero_log_diagnostics": len(target_after_lines) == 0,
        "target_zero_warnings": len(warnings_target_after) == 0,
        "target_zero_active_markers": target_a_mk == 0,
        "target_zero_hard_markers": sum(target_hard.values()) == 0,
        "override_no_active_marker_text": active_scan_hits == {},
        "override_no_hard_marker_text": hard_scan_hits == {},
        "sources_388_both": doc_b["sources"] == 388 and doc_a["sources"] == 388,
        "refs_271_both": doc_b["refs"] == 271 and doc_a["refs"] == 271,
        "no_parse_error_diags_before": sum(parse_codes_before.values()) == 0,
        "no_parse_error_diags_after": sum(parse_codes_after.values()) == 0,
        "only_target_source_differs_between_trees": other_sources_identical,
        "override_matches_after_tree_target": override_matches_tree,
        "target_before_code_count_sums_to_before_errors": sum(codes_target.values()) == target_b_err,
    }
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise SystemExit(f"verification checks failed: {failed}")

    reconciliation = {
        "normalized_map_baseline_zero_error_zero_markers": doc_b["files_zero_error_zero_markers"],
        "normalized_map_after_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"],
        "raw_harness_baseline_scalar": raw_before["files_zero_error_zero_markers"],
        "raw_harness_after_scalar": raw_after["files_zero_error_zero_markers"],
        "owner_ledger_baseline_scalar": OWNER_LEDGER_BASELINE_ZERO0MK,
        "owner_ledger_after_scalar": OWNER_LEDGER_AFTER_ZERO0MK,
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. In the owner-ledger run, per_file_errors keys carried a 'baseline_w3\\\\' prefix, so matching failed and the scalar counted every zero-marker file, including 4 baseline error files with zero markers (271 + 4 = 275 baseline; 272 + 4 = 276 after one clean override). These fresh compiles use clean tree-relative error keys (runs/before and runs/after prefixes normalized), so both the raw scalar and the normalized-map strict count read 271 -> 272 (+1 for StatusPageBuilder.cs).",
    }

    verification = {
        "schema": "tam22-agent-47-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-47",
        "branch": "agent-47/help-tam22",
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "wave-3 merged 388-source baseline (raw388 + fixtures + tam02/09/10/11/12/13 overrides)",
            "after_tree": "baseline + agent-47 StatusPageBuilder.cs override (only StatusPageBuilder.cs differs; all other 387 sources byte-identical)",
            "parse_error_codes_checked": list(PARSE_ERROR_CODES),
            "parse_error_diags_before": sum(parse_codes_before.values()),
            "parse_error_diags_after": sum(parse_codes_after.values()),
            "tree_diff_differing_files": differing_files,
            "other_387_sources_byte_identical": other_sources_identical,
        },
        "before": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": dict(list(doc_b["per_code"].items())[:12]),
        "before_target": {"file": TARGET, "errors": target_b_err, "active_markers": target_b_mk, "error_codes": dict(sorted(codes_target.items())), "warnings": len(warnings_target_before)},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "after_per_code_top": dict(list(doc_a["per_code"].items())[:12]),
        "after_target": {"file": TARGET, "errors": target_a_err, "active_markers": target_a_mk, "hard_markers": sum(target_hard.values()), "log_diagnostics": len(target_after_lines), "warnings": len(warnings_target_after)},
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
        "zero_error_zero_marker_reconciliation": reconciliation,
        "conservation": {"all_files_checked": len(all_files), "checks": checks, "all_ok": all(checks.values())},
        "override": {
            "repo_path": REPO_PREFIX + TARGET,
            "bytes": len(ov_bytes),
            "lines": len(ov_text.splitlines()),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "hypothesis_labels": hypotheses,
            "active_marker_scan": active_scan_hits,
            "hard_marker_scan": hard_scan_hits,
        },
    }
    (out / "verification.json").write_text(json.dumps(verification, indent=1) + "\n", encoding="utf-8")

    baseline_errors_txt = [
        f"Baseline compiler errors for {TARGET} from C:\\dgps4-a47\\work\\tam22\\runs\\before.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        f"additional baseline warnings mentioning target (not errors, excluded from error count): {len(warnings_target_before)}",
        "",
    ] + target_lines
    (out / "baseline_StatusPageBuilder_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-47 - full-tree Roslyn compile evidence (StatusPageBuilder.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a47\\work\\tam22\\StatusPageBuilder.il (94,254 bytes, 2,993 lines)
  ILSpy C# decompile C:\\dgps4-a47\\work\\tam22\\StatusPageBuilder.ilspy.cs (47,443 bytes, 1,188 lines; identical to C:\\taming\\ilspy_all\\StatusPageBuilder.cs)
  raw stripped source C:\\taming\\baseline_wave3\\StatusPageBuilder.cs (40,743 bytes, 1,103 lines)
  Method RVAs from IL dump comments: Build 0x25bd8 (3047), CreateStack 0x267cc (671),
    CreateScrollView 0x26a78 (3649), AddRow 0x278c8 (233), CreateText 0x279c0 (378),
    AddVerticalStack 0x27b48 (193), NewUiObject 0x27c18 (497), .cctor 0x27e18 (57)

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_w3 = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  run after   = copy of baseline_w3 with only StatusPageBuilder.cs replaced by the override
  diff check  = 387 other sources byte-identical (full recursive file hash comparison); differing files = {differing_files}

Commands (run from C:\\dgps4-a47\\work\\tam22):
  baseline: python C:\\taming\\tools\\compile_real.py --src runs\\before --log runs\\before.log --json runs\\before.json
  after:    python C:\\taming\\tools\\compile_real.py --src runs\\after --log runs\\after.log --json runs\\after.json

Harness output (fresh clean-key compile; raw scalar equals normalized map count):
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {doc_b['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {doc_a['files_zero_error_zero_markers']}}}

Zero-error+zero-marker reconciliation:
  normalized per-file maps: {doc_b['files_zero_error_zero_markers']} -> {doc_a['files_zero_error_zero_markers']} (+{doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']})
  fresh compile raw harness scalar: {raw_before['files_zero_error_zero_markers']} -> {raw_after['files_zero_error_zero_markers']} (+1)
  owner ledger scalar: {OWNER_LEDGER_BASELINE_ZERO0MK} -> {OWNER_LEDGER_AFTER_ZERO0MK} (+1)
  {reconciliation['explanation']}

Per-file check ({TARGET}):
  before: {target_b_err} errors / {target_b_mk} active markers / {len(warnings_target_before)} warnings (CS8500 lines)
  after:  {target_a_err} errors / {target_a_mk} active markers / {sum(target_hard.values())} hard markers / {len(target_after_lines)} compiler log diagnostics / {len(warnings_target_after)} warnings
  baseline error codes fixed: {', '.join(f"{c}={n}" for c, n in sorted(codes_target.items()))}
  parse-error diagnostics (CS1002/CS1525/etc.): before={sum(parse_codes_before.values())} after={sum(parse_codes_after.values())}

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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_StatusPageBuilder_errors.txt"]
    script_self = Path(__file__)
    if script_self.exists() and script_self.resolve().parent != out.resolve():
        (out / script_self.name).write_text(script_self.read_text(encoding="utf-8"), encoding="utf-8")
    hashes = {name: {"bytes": (out / name).stat().st_size, "sha256": sha256_file(out / name)} for name in evidence_files + [script_self.name] if (out / name).exists()}

    manifest = {
        "task": "tam22",
        "helper": "agent-47",
        "role": "helper",
        "branch": "agent-47/help-tam22",
        "date_utc": "2027-01-01",
        "slice": "StatusPageBuilder.cs (full-file clean override; 89 -> 0 errors, 168 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a47\\work\\tam22\\StatusPageBuilder.il (94,254 bytes, 2,993 lines)",
                "ILSpy 11.3.0.10298 C# decompile C:\\dgps4-a47\\work\\tam22\\StatusPageBuilder.ilspy.cs (47,443 bytes, 1,188 lines; identical to C:\\taming\\ilspy_all\\StatusPageBuilder.cs)",
                "raw stripped source C:\\taming\\baseline_wave3\\StatusPageBuilder.cs (40,743 bytes, 1,103 lines) for field/method signatures and custom attributes",
            ],
            "methods": {
                "Build": "0x25bd8",
                "CreateStack": "0x267cc",
                "CreateScrollView": "0x26a78",
                "AddRow": "0x278c8",
                "CreateText": "0x279c0",
                "AddVerticalStack": "0x27b48",
                "NewUiObject": "0x27c18",
                ".cctor": "0x27e18",
            },
            "method_code_sizes": {
                "Build": 3047,
                "CreateStack": 671,
                "CreateScrollView": 3649,
                "AddRow": 233,
                "CreateText": 378,
                "AddVerticalStack": 193,
                "NewUiObject": 497,
                ".cctor": 57,
            },
        },
        "compiler": {
            "harness": "C:\\taming\\compile_real.py (rebuilt harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)",
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
        },
        "baseline": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")} | {"markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"]},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")} | {"markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"]},
        "delta": verification["delta"],
        "zero_error_zero_marker_reconciliation": reconciliation,
        "files": [{
            "file": TARGET,
            "repo_path": REPO_PREFIX + TARGET,
            "helper_copy": "taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "bytes": len(ov_bytes),
            "lines": len(ov_text.splitlines()),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "baseline_errors": target_b_err,
            "baseline_markers": target_b_mk,
            "baseline_warnings": len(warnings_target_before),
            "after_errors": target_a_err,
            "after_markers": target_a_mk,
            "after_warnings": len(warnings_target_after),
            "active_marker_scan": 0,
            "hard_marker_scan": 0,
            "compiler_diagnostics_for_file": 0,
            "hypothesis_labels": hypotheses,
            "no_cpp2il_markers": True,
            "baseline_sha256": hashes_b.get(TARGET),
            "baseline_error_codes": dict(sorted(codes_target.items())),
        }],
        "regressions": {"per_file_errors": err_increases, "per_file_markers": mk_increases, "other_zero_status_changes": zero_status_changes},
        "conservation": verification["conservation"],
        "il_recovered": [
            "Fields/constants: private const float ScrollbarWidth=8f, ScrollbarGap=6f, DividerThickness=4f, MarkerSize=10f, MarkerGap=8f, MarkerTopOffset=10f, EntryTitleGap=6f; private static readonly Color ScrollbarColor/DividerColor/MarkerColor initialised in .cctor 0x27e18; no instance fields (member surface identical to baseline).",
            "Build 0x25bd8: guard group==null, options==null, group.transform==null -> return null; labelTemplate = group.transform.Find(options.labelTemplateName); valueRoot = group.transform (null guard) -> valueTemplate = valueRoot.Find(options.valueTemplateName); if either template null -> Debug.LogError(\"[StatusPage] '\" + group.name + \"' has no '\" + options.labelTemplateName + \"' / '\" + options.valueTemplateName + \"' objects not found.\") and return null; foreach Transform child in group.transform: child.name==options.titleName -> child.gameObject.SetActive(false); labelTemplate as RectTransform (null -> return null); left = anchoredPosition.x - pivot.x*sizeDelta.x; top = (1f-pivot.y)*sizeDelta.y + anchoredPosition.y; options.viewportHeight>0f ? CreateScrollView : CreateStack; if rows!=null foreach StatusRow row -> AddRow(rowParent, row, labelTemplate, valueTemplate, options, group.layer); return result.",
            "CreateStack 0x267cc: group==null -> null; NewUiObject(\"Rows\", group.transform, group.layer); null guards on object and transform as RectTransform; sets anchorMax/anchorMin/pivot/anchoredPosition on the Rows RectTransform; o==null guard; sets sizeDelta; AddVerticalStack(rowsObject, o.rowSpacing) (return value unused); AddComponent<ContentSizeFitter> null guard; verticalFit=PreferredSize (2); rowParent=rowsObject.transform; return rowsObject.",
            "CreateScrollView 0x26a78: guard group==null; NewUiObject(\"Scroll\", group.transform, group.layer); RectTransform guards; sets root anchorMax/anchorMin/pivot/anchoredPosition then o==null guard; branches on o.scrollbarOutsideContent; root sizeDelta height from o.viewportHeight; creates Viewport (anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta, AddComponent<RectMask2D>, AddComponent<Image> color, null guard), Rows (anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta, AddVerticalStack(rowSpacing), AddComponent<ContentSizeFitter>, verticalFit=2), Scrollbar (anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta, AddComponent<Image> color from unresolved [181F44C80]), Sliding Area (anchorMin/anchorMax/offsetMin/offsetMax), Handle (sizeDelta/anchoredPosition, AddComponent<Image>, color ScrollbarColor); Scrollbar component direction=BottomToTop (2), handleRect=handle, targetGraphic=handleImage, transition=None (0); ScrollRect component viewport=viewport, m_Content=rows, m_Horizontal=false, m_MovementType=Clamped (2), m_ScrollSensitivity=30f, verticalScrollbar=scrollbar, verticalScrollbarVisibility=AutoHide (1); rowParent=rows.transform; return scroll root.",
            "CreateText 0x279c0: template==null -> null; Object.Instantiate(template.gameObject, parent, false); null -> null; name=objectName; SetActive(true); GetComponent<Text>(); null -> null; text=content; if(fontSize>0) set fontSize; AddComponent<LayoutElement>() null -> null; if(fixedWidth>0f){minWidth=fixedWidth; preferredWidth=fixedWidth;} flexibleWidth=flexibleWidth; return component (lost operand locals map to parameters fontSize/fixedWidth/flexibleWidth by position/type).",
            "AddVerticalStack 0x27b48: go==null -> null; AddComponent<VerticalLayoutGroup>() null -> null; spacing=spacing; childAlignment=UpperLeft; childControlWidth=true; childControlHeight=true; childForceExpandWidth=true; childForceExpandHeight=false; return group.",
            "NewUiObject 0x27c18: new GameObject(name, new Type[]{typeof(RectTransform)}); null guards GameObject and transform; gameObject.layer=layer; transform.SetParent(parent,false); return gameObject.",
            "AddRow 0x278c8: only the prologue survived the lifter: NewUiObject(\"Row\", parent, layer), reads row.label and row.cellWidths (popped), new RectOffset(0,0,top,bottom) with lost top/bottom operands, reads row.style, guards row.style <= StatusRowStyle.Columns (7) before an unresolved 8-way indirect jump table. Switch cases Inline(0), InlineTop(1), Stacked(2), Header(3), Body(4), Divider(5), Entry(6), Columns(7) reconstructed as HYPOTHESIS from StatusRow/StatusPageOptions fields, the private constants and the Hstatus1Manager/Hstatus2Manager row builders.",
            "Usage context: StatusPageOptions fields labelTemplateName, valueTemplateName, titleName, contentWidth, scrollbarInset=16f, scrollbarOutsideContent, labelColumnWidth, rowSpacing, viewportHeight, labelFontSize, valueFontSize; StatusRow fields label, value, style, topGap, cells, cellWidths, labelWidth, cellsAreHeadings; StatusRowStyle Inline=0..Columns=7; clean Hstatus2Manager (tam13 override) builds Divider rows, Header rows (label, null value, topGap 14f), Entry rows (pink #E0538E title in label, description in value) and Columns rows (label, labelWidth, cells, cellWidths, cellsAreHeadings, topGap 1f/0f).",
        ],
        "hypothesis_notes": [
            ".cctor colors: all three Color struct loads used dropped static-field operands (same unresolved note [181F44CB0] repeated). Reconstructed as ScrollbarColor=(1,1,1,0.5), DividerColor=(1,1,1,0.35) (matches ActionListPanel.dividerColor = new Color(1f,1f,1f,0.35f)) and MarkerColor=#E0538E (matches Hstatus2Manager.FetishTitleColor \"#E0538E\").",
            "CreateScrollView rect layout: every Vector2 operand was lifted as the same uninitialized local (ldloc 64 / default), so anchors, pivots, anchoredPositions and sizeDeltas were reconstructed: top-left anchored model (anchorMin=anchorMax=pivot=(0,1), anchoredPosition=(left,top)) consistent with Build's left/top extraction; Scroll root width = o.contentWidth + (scrollbarOutsideContent ? ScrollbarGap + ScrollbarWidth : 0f), height = o.viewportHeight; Viewport = o.contentWidth x o.viewportHeight at root top-left; Rows stretch across viewport top (anchorMin (0,1), anchorMax (1,1), pivot (0.5,1), anchoredPosition (0,0), sizeDelta 0) for ContentSizeFitter downward growth; Scrollbar outside at top-left (o.contentWidth+ScrollbarGap, 0) or inside top-right anchoredPosition.x=-o.scrollbarInset, size (ScrollbarWidth, o.viewportHeight); Sliding Area stretches (0,0)-(1,1) with zero offsets; Handle sizeDelta/anchoredPosition zero (Scrollbar.UpdateVisuals drives handle anchors).",
            "CreateScrollView colors: Viewport Image color operand lost (reconstructed as Color.clear (0,0,0,0)); Scrollbar Image color loaded from unresolved static [181F44C80] (reconstructed as ScrollbarColor rgb at 25% alpha, i.e. (1,1,1,0.125)); Handle Image color survives as ScrollbarColor but two float operands carried unresolved Image class offset notes (+2A8/+2B0) (reconstructed as plain ScrollbarColor).",
            "CreateScrollView ScrollRect m_Horizontal lifted as ldc.i4 256 (non-canonical bool store artifact); baseline lifted C# line 883 explicitly shows scrollRect.m_Horizontal = false, restored as scroll.horizontal = false.",
            "CreateStack sizeDelta operands lost (width/height): reconstructed as (o.contentWidth, 0f) so ContentSizeFitter.PreferredSize grows height.",
            "AddRow (jump table lost): padding new RectOffset(0, 0, top, bottom) operands lost -> top = Mathf.RoundToInt(row.topGap), bottom = 0; added parent/o null guards; Row bodies inferred: Inline/InlineTop = HorizontalLayoutGroup (padding, spacing 0, UpperLeft for InlineTop / MiddleLeft for Inline, childControl W+H true, no force expand) + label (labelTemplate, width o.labelColumnWidth, fontSize o.labelFontSize) + value (valueTemplate, width contentWidth-labelColumnWidth, fontSize o.valueFontSize); Stacked = vertical stack + padding, full-width label then value; Header = vertical stack + padding, labelTemplate at o.labelFontSize bold; Body = vertical stack + padding, labelTemplate (row.label ?? row.value) at o.valueFontSize; Divider = LayoutElement minHeight=preferredHeight=DividerThickness, flexibleWidth=1 + Image DividerColor; Entry = vertical stack spacing EntryTitleGap, left padding RoundToInt(MarkerSize+MarkerGap), title (labelTemplate, o.labelFontSize) + description (valueTemplate, o.valueFontSize) when non-empty, plus ignoreLayout Marker (size MarkerSize, MarkerColor, anchored top-left y=-MarkerTopOffset); Columns = HorizontalLayoutGroup (padding, spacing 0, MiddleLeft) + label cell at row.labelWidth (fallback o.labelColumnWidth) + cells for min(cells.Length, cellWidths.Length) at row.cellWidths[i], labelFontSize when cellsAreHeadings else valueFontSize, FontStyle.Bold when cellsAreHeadings; text values null-coalesced to empty string.",
            "CreateText: lifted operand locals (num/num2/flexibleWidth2) correspond to parameters fontSize/fixedWidth/flexibleWidth by position and type; retained exact guard order, Instantiate(..., worldPositionStays:false), SetActive(true), GetComponent<Text> null guard, fontSize set only when >0, LayoutElement min/preferredWidth only when fixedWidth>0, flexibleWidth always set; added a defensive template.gameObject null guard before Instantiate.",
        ],
        "evidence_files": hashes,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "checks": len(checks),
        "before": {k: doc_b[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total")},
        "after": {k: doc_a[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total")},
        "target_before": [target_b_err, target_b_mk],
        "target_after": [target_a_err, target_a_mk],
        "sha256": verification["override"]["sha256"],
        "differing_files": differing_files,
    }, indent=1))


if __name__ == "__main__":
    main()

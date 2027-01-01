#!/usr/bin/env python3
"""Build tam22 agent-55 Roslyn evidence for the OpeningIntro.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from full-tree 388-source
compiles on the wave-3 merged baseline (twice for the after tree to prove
determinism), the two source trees, and the candidate override. Normalizes
per-file keys to tree-relative posix paths, independently re-scans the trees
for active/hard markers, proves per-file delta conservation, checks that only
WRMY/Opening/OpeningIntro.cs differs between the two trees, checks that no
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
TARGET = "WRMY/Opening/OpeningIntro.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
HELPER_PREFIX = "taming/tam22/helpers/agent-55/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12737, 110, 278, 272, 23259)
EXPECTED_TARGET_ERR_DELTA = 112
EXPECTED_TARGET_MK_DELTA = 237
EXPECTED_TARGET_CODES = {
    "CS0019": 6, "CS0023": 1, "CS0030": 70, "CS0104": 1, "CS0117": 7,
    "CS0122": 9, "CS0165": 1, "CS0191": 1, "CS0266": 4, "CS1061": 11,
    "CS1510": 1,
}
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 276


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    """Map csc cwd-relative paths (e.g. tree_a55\\WRMY\\...) to tree-relative posix."""
    marker_set = set(marker_keys)
    out = {}
    unresolved = []
    for k, v in raw_errors.items():
        rel = k.replace("\\", "/")
        if rel not in marker_set:
            parts = rel.split("/")
            if tree_name in parts:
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
    err_lines = collections.Counter()
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ": error CS" in line:
            err_lines[line.strip()] += 1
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
    return codes, lines, all_codes, parse_codes, err_lines


def tree_file_hashes(tree: Path):
    return {p.relative_to(tree).as_posix(): sha256_file(p) for p in sorted(tree.rglob("*.cs"))}


def build_compile_doc(raw, tree: Path, name: str, normalized_errors, active, hard):
    markers = {k: active[k] for k in sorted(active)}
    hard_per_file = {k: sum(v.values()) for k, v in sorted(hard.items()) if v}
    hard_files = sorted(hard_per_file)
    zero_zero = sum(1 for k in markers if normalized_errors.get(k, 0) == 0 and markers[k] == 0)
    return {
        "schema": "tam22-agent-55-compile/1",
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
    ap.add_argument("--after-rerun-json", required=True)
    ap.add_argument("--before-log", required=True)
    ap.add_argument("--after-log", required=True)
    ap.add_argument("--after-rerun-log", required=True)
    ap.add_argument("--before-tree", required=True)
    ap.add_argument("--after-tree", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--methods-json", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    before_tree, after_tree = Path(args.before_tree), Path(args.after_tree)
    raw_before = json.loads(Path(args.before_json).read_text(encoding="utf-8"))
    raw_after = json.loads(Path(args.after_json).read_text(encoding="utf-8"))
    raw_rerun = json.loads(Path(args.after_rerun_json).read_text(encoding="utf-8"))

    active_b, hard_b = scan_tree(before_tree)
    active_a, hard_a = scan_tree(after_tree)

    # cross-check independent scan against compile_real.py JSON marker maps
    if active_b != raw_before["per_file_markers"]:
        raise SystemExit("before independent marker scan disagrees with compile_real JSON")
    if active_a != raw_after["per_file_markers"]:
        raise SystemExit("after independent marker scan disagrees with compile_real JSON")

    err_b = normalize_error_keys(raw_before["per_file_errors"], active_b.keys(), before_tree.name)
    err_a = normalize_error_keys(raw_after["per_file_errors"], active_a.keys(), after_tree.name)
    err_a2 = normalize_error_keys(raw_rerun["per_file_errors"], active_a.keys(), after_tree.name)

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

    codes_target, target_lines, all_codes_before, parse_codes_before, _ = parse_log(Path(args.before_log), TARGET)
    _, target_after_lines, all_codes_after, parse_codes_after, after_err_lines = parse_log(Path(args.after_log), TARGET)
    _, target_rerun_lines, _, _, rerun_err_lines = parse_log(Path(args.after_rerun_log), TARGET)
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

    determinism = {
        "after_rerun_json_equal": raw_after == raw_rerun,
        "after_rerun_normalized_errors_equal": err_a == err_a2,
        "after_rerun_per_file_markers_equal": raw_after["per_file_markers"] == raw_rerun["per_file_markers"],
        "after_rerun_per_code_equal": raw_after["per_code"] == raw_rerun["per_code"],
        "after_rerun_summary_equal": all(raw_after[k] == raw_rerun[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers")),
        "log_error_line_multiset_equal": after_err_lines == rerun_err_lines,
        "after_rerun_target_log_lines": len(target_rerun_lines),
        "note": "csc emits the same 12737 error lines in a different order across runs; counts/JSON tallies are stable",
    }

    checks = {
        "before_totals_match_expected_baseline": (doc_b["errors"], doc_b["files_with_errors"], doc_b["files_zero_error"], doc_b["files_zero_error_zero_markers"], doc_b["markers_total"]) == EXPECTED_BEFORE,
        "after_totals_match_expected": (doc_a["errors"], doc_a["files_with_errors"], doc_a["files_zero_error"], doc_a["files_zero_error_zero_markers"], doc_a["markers_total"]) == EXPECTED_AFTER,
        "error_delta_conserved": doc_b["errors"] - doc_a["errors"] == target_b_err - target_a_err == EXPECTED_TARGET_ERR_DELTA,
        "marker_delta_conserved": doc_b["markers_total"] - doc_a["markers_total"] == target_b_mk - target_a_mk == EXPECTED_TARGET_MK_DELTA,
        "per_code_delta_matches_target_before_log": per_code_delta == expected_code_delta,
        "target_baseline_codes_match_expected": dict(sorted(codes_target.items())) == EXPECTED_TARGET_CODES,
        "zero_error_file_delta_conserved": (doc_a["files_zero_error"] - doc_b["files_zero_error"]) == (1 if target_b_err > 0 and target_a_err == 0 else 0),
        "zero_error_zero_marker_delta_conserved": (doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"]) == (1 if target_b_err > 0 and target_a_err == 0 and target_b_mk > 0 and target_a_mk == 0 else 0),
        "no_error_regressions_in_any_file": err_regressions == [],
        "no_marker_regressions_in_any_file": mk_regressions == [],
        "no_other_file_zero_status_changed": zero_status_changes == [],
        "target_zero_errors": target_a_err == 0,
        "target_zero_log_diagnostics": len(target_after_lines) == 0,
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
        "determinism_after_rerun": all(v for k, v in determinism.items() if k not in ("note", "after_rerun_target_log_lines")),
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
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. When compiles are launched from C:\\taming with relative --src, per_file_errors keys carry a tree prefix ('baseline_wave3\\\\', 'tree_a55\\\\'), so 4 baseline error files with zero markers are miscounted as zero-error+zero-marker (271 + 4 = 275 baseline; 272 + 4 = 276 after one clean override). The normalized per-file maps used here resolve keys against the tree-relative marker keys and give the strict 271 -> 272 (+1 for OpeningIntro.cs).",
    }

    verification = {
        "schema": "tam22-agent-55-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-55",
        "role": "helper",
        "branch": "agent-55/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py",
            "compile_script_sha256": sha256_file(Path(r"C:\taming\tools\compile_real.py")),
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- -nowarn:CS0436,CS0618,CS0649,CS0169,CS0414,CS0219,CS0162,CS0168,CS1998,CS0108,CS0109,CS0114,CS0660,CS0661,CS0472,CS0252,CS0253,CS1701,CS1702",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "C:\\taming\\baseline_wave3 (wave-3 merged 388-source baseline: raw388 + fixtures + tam02/09/10/11/12/13 overrides)",
            "after_tree": "C:\\taming\\tree_a55 (copy of baseline_wave3 with only WRMY/Opening/OpeningIntro.cs replaced; 387 other sources byte-identical)",
            "parse_error_codes_checked": list(PARSE_ERROR_CODES),
            "parse_error_diags_before": sum(parse_codes_before.values()),
            "parse_error_diags_after": sum(parse_codes_after.values()),
            "tree_diff_differing_files": differing_files,
            "other_387_sources_byte_identical": other_sources_identical,
        },
        "before": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": dict(list(doc_b["per_code"].items())[:12]),
        "before_target": {"file": TARGET, "errors": target_b_err, "active_markers": target_b_mk, "error_codes": dict(sorted(codes_target.items())), "log_lines": len(target_lines)},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "after_per_code_top": dict(list(doc_a["per_code"].items())[:12]),
        "after_target": {"file": TARGET, "errors": target_a_err, "active_markers": target_a_mk, "hard_markers": sum(target_hard.values()), "log_diagnostics": len(target_after_lines)},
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
        "determinism": determinism,
        "conservation": {"all_files_checked": len(all_files), "checks": checks, "all_ok": all(checks.values())},
        "override": {
            "repo_path": REPO_PREFIX + TARGET,
            "helper_copy": HELPER_PREFIX + TARGET,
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
        f"Baseline compiler errors for {TARGET} from C:\\dgps4-a55\\work\\tam22\\ev\\base.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        "",
    ] + target_lines
    (out / "baseline_OpeningIntro_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    methods = json.loads(Path(args.methods_json).read_text(encoding="utf-8"))

    run_txt = f"""tam22 helper agent-55 - full-tree Roslyn compile evidence (WRMY/Opening/OpeningIntro.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a55\\work\\tam22\\il\\OpeningIntro.il (9,755 lines)
  ILSpy C# decompile C:\\taming\\ilspy_all\\WRMY.Opening\\OpeningIntro.cs (79,776 B)
  raw stripped source baseline_wave3\\WRMY\\Opening\\OpeningIntro.cs (77,724 B, 112 errors, 237 markers)
  method RVAs in il_methods_rva.json (83 methods including nested iterator state machines)

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled lines: {hypotheses}

Tree construction:
  baseline_wave3 = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  tree_a55       = copy of baseline_wave3 with only {TARGET} replaced by the override
  diff check     = 387 other sources byte-identical (full recursive sha256 comparison); differing files = {differing_files}

Commands (run from cwd C:\\taming):
  python C:\\taming\\tools\\compile_real.py --src baseline_wave3 --log C:\\dgps4-a55\\work\\tam22\\ev\\base.log --json C:\\dgps4-a55\\work\\tam22\\ev\\base.json
  python C:\\taming\\tools\\compile_real.py --src tree_a55 --log C:\\dgps4-a55\\work\\tam22\\ev\\after.log --json C:\\dgps4-a55\\work\\tam22\\ev\\after.json
  python C:\\taming\\tools\\compile_real.py --src tree_a55 --log C:\\dgps4-a55\\work\\tam22\\ev\\after_rerun.log --json C:\\dgps4-a55\\work\\tam22\\ev\\after_rerun.json

Harness output (raw compile_real scalar shown; normalized map counts in Totals):
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {raw_before['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {raw_after['files_zero_error_zero_markers']}}}
  rerun:  {{"rc": {raw_rerun['rc']}, "sources": {raw_rerun['sources']}, "refs": {raw_rerun['refs']}, "errors": {raw_rerun['errors']}, "files_with_errors": {raw_rerun['files_with_errors']}, "files_zero_error": {raw_rerun['files_zero_error']}, "files_zero_error_zero_markers": {raw_rerun['files_zero_error_zero_markers']}}}

Zero-error+zero-marker reconciliation:
  normalized per-file maps: {doc_b['files_zero_error_zero_markers']} -> {doc_a['files_zero_error_zero_markers']} (+{doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']})
  fresh compile raw harness scalar: {raw_before['files_zero_error_zero_markers']} -> {raw_after['files_zero_error_zero_markers']} (+1)
  owner ledger scalar: {OWNER_LEDGER_BASELINE_ZERO0MK} -> {OWNER_LEDGER_AFTER_ZERO0MK} (+1)
  {reconciliation['explanation']}

Per-file check ({TARGET}):
  before: {target_b_err} errors / {target_b_mk} active markers
  after:  {target_a_err} errors / {target_a_mk} active markers / {sum(target_hard.values())} hard markers / {len(target_after_lines)} compiler log diagnostics
  baseline error codes fixed: {', '.join(f"{c}={n}" for c, n in sorted(codes_target.items()))}
  parse-error diagnostics (CS1002/CS1525/etc.): before={sum(parse_codes_before.values())} after={sum(parse_codes_after.values())}

Totals:
  before: {doc_b['errors']} errors / {doc_b['files_with_errors']} files_with_errors / {doc_b['files_zero_error']} files_zero_error / {doc_b['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_b['markers_total']} active markers / {doc_b['hard_markers_total']} hard markers
  after:  {doc_a['errors']} errors / {doc_a['files_with_errors']} files_with_errors / {doc_a['files_zero_error']} files_zero_error / {doc_a['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_a['markers_total']} active markers / {doc_a['hard_markers_total']} hard markers
  delta:  {doc_a['errors'] - doc_b['errors']} errors / {doc_a['files_with_errors'] - doc_b['files_with_errors']} files_with_errors / +{doc_a['files_zero_error'] - doc_b['files_zero_error']} files_zero_error / +{doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_a['markers_total'] - doc_b['markers_total']} markers / {doc_a['hard_markers_total'] - doc_b['hard_markers_total']} hard markers

Determinism:
  after vs rerun JSON equal: {determinism['after_rerun_json_equal']}
  error line multiset equal: {determinism['log_error_line_multiset_equal']} ({sum(after_err_lines.values())} error lines each)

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

    (out / "il_methods_rva.json").write_text(json.dumps(methods, indent=1) + "\n", encoding="utf-8")

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_OpeningIntro_errors.txt", "il_methods_rva.json"]
    script_self = Path(__file__)
    if script_self.exists() and script_self.resolve().parent != out.resolve():
        (out / script_self.name).write_text(script_self.read_text(encoding="utf-8"), encoding="utf-8")
    hashes = {name: {"bytes": (out / name).stat().st_size, "sha256": sha256_file(out / name)} for name in evidence_files + [script_self.name] if (out / name).exists()}

    manifest = {
        "task": "tam22",
        "helper": "agent-55",
        "role": "helper",
        "branch": "agent-55/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "slice": f"{TARGET} (full-file clean override; {target_b_err} -> 0 errors, {target_b_mk} -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump (C:\\dgps4-a55\\work\\tam22\\il\\OpeningIntro.il, 9,755 lines)",
                "ILSpy 11.3.0.10298 C# decompile (C:\\taming\\ilspy_all\\WRMY.Opening\\OpeningIntro.cs, 79,776 B)",
                "raw stripped source baseline_wave3\\WRMY\\Opening\\OpeningIntro.cs (77,724 B, sha256 7ec1c056b3b4ff4e...) for field/method signatures and attributes",
            ],
            "methods_rva": methods,
        },
        "compiler": {
            "harness": "C:\\taming\\tools\\compile_real.py",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
        },
        "baseline": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "raw_harness_files_zero_error_zero_markers")} | {"markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"]},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "raw_harness_files_zero_error_zero_markers")} | {"markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"]},
        "delta": verification["delta"],
        "zero_error_zero_marker_reconciliation": reconciliation,
        "determinism": determinism,
        "files": [{
            "file": TARGET,
            "repo_path": REPO_PREFIX + TARGET,
            "helper_copy": HELPER_PREFIX + TARGET,
            "bytes": len(ov_bytes),
            "lines": len(ov_text.splitlines()),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "baseline_errors": target_b_err,
            "baseline_markers": target_b_mk,
            "baseline_error_codes": dict(sorted(codes_target.items())),
            "after_errors": target_a_err,
            "after_markers": target_a_mk,
            "active_marker_scan": 0,
            "hard_marker_scan": 0,
            "compiler_diagnostics_for_file": 0,
            "hypothesis_labels": hypotheses,
            "no_cpp2il_markers": True,
        }],
        "regressions": {"per_file_errors": err_increases, "per_file_markers": mk_increases, "other_zero_status_changes": zero_status_changes},
        "conservation": verification["conservation"],
        "il_recovered": [
            "Type surface: public class OpeningIntro : MonoBehaviour; private nested Segment{Text text; string full}, Row{RectTransform rect; CanvasGroup group; readonly List<Segment> segments; bool typed; float height; float targetY; bool placed; .ctor segments=new List<Segment>()}, ScreenDef{int id; bool fadeOut; readonly List<List<string>> rows; .ctor rows=new List<List<string>>()}; consts CsvPath=\"Localization/OpeningIntro\", ArtDir=\"OpeningIntro/\"; static readonly LangCodes={\"JP\",\"EN\",\"KR\",\"TC\",\"SC\"}, LogoCodes={\"JP\",\"EN\",\"KR\",\"TW\",\"CN\"}.",
            "Serialized/public fields + attributes preserved with .ctor defaults: fontSize=40, textColor, rowGap=32, segmentGap=44, maxRowWidth=1700, charInterval=0.08, charIntervalByLanguage={0.08,0.035,0.08,0.08,0.08}, pauseTime=0.5, lineBreakPause=0.35, multiLineSpacing=1.4, typeClips[], typeClipVolumes[], typeVolume=0.6, typePitchJitter=0.06, typeMinGap=0.06, segmentFade=0.45, segmentDelay=0.6, rowDelay=0.1, clearFade=0.4, fadeGap=0.17, cutGap=0.07, startDelay=0.6, layoutSpeed=18, markSize=(85,53), markY=-155, markMinGap=70, markDelay=0.1, markBlinkPeriod=0.4, markColor, logoDelay=0.2, logoFadeIn=1, logoHold=1.5, logoFadeOut=0.8, afterLogo=1, arinVoice, dreamyVoice=true, replayClearOnLine=-1, voiceFontSize=44, voiceDelay=0.4, voiceFallbackSeconds=3, voiceHold=0.4, voiceAfter=0.8, dreamVolume=0.45, dreamWaver=1, dreamWaverPeriod=1.4, dreamEndSeconds=1.6, dreamEndWaver=0.3, dreamCutoff=900, dreamReverb=true, dreamTextAlpha=0.75, dreamTextFadeIn=1, dreamTextFadeOut=1.2, dreamTextDrift=14; private _onDone,_voice,_font,_lang,_ui,_root,_mark,_rows(readonly), _typeSource,_lastTypeClip=-1,_typeLoaded=false,_lastTypeTime=-1,_lineHeight=-1.",
            "get_CharInterval: if charIntervalByLanguage != null && _lang in range && charIntervalByLanguage[_lang] > 0 return it, else charInterval.",
            "TypeSound: lazy Resources.LoadAll<AudioClip>(\"OpeningTyping\") when typeClips empty; refuse if no clips; skip if _lastTypeTime >= 0 && typeMinGap - 0.001 > Time.time - _lastTypeTime; set _lastTypeTime; lazily AddComponent<AudioSource> with playOnAwake=false, spatialBlend=0; pick Random.Range clip avoiding immediate repeat via (clipIndex+1)%len; pitch 1 + Random.Range(-typePitchJitter, typePitchJitter); volume = PlayerPrefs.GetFloat(\"SE\",0.5) * typeVolume * typeClipVolumes[clipIndex] (default 1); PlayOneShot.",
            "Play: _voice=voice; _ui=NewRect(\"OpeningIntro\",canvas); SetAsLastSibling; Stretch(_ui); _onDone=onDone; StartCoroutine(Run(canvas)).",
            "Run (HYPOTHESIS iterator body; <Run>d__76.MoveNext lost indirect jump, fields <screens>5__2/<i>5__3/<screen>5__4/<last>5__5 and state order 0..11 preserved): PickFont(canvas); _lang=PlayerPrefs.GetInt(\"Language\",0); _root=NewRect(\"Root\",_ui)+Stretch; Wait(startDelay); screens=LoadScreens(); for each screen i with last=(i==Count-1): BuildScreen, RevealScreen, WaitForAdvance, then fadeOut ? ClearScreen(clearFade)+Wait(fadeGap if !last) : ClearScreen(0)+Wait(cutGap if !last); optional Wait(logoDelay); PlayLogo; optional Wait(afterLogo); PlayVoiceLine; _onDone?.Invoke(); Destroy(_ui.gameObject).",
            "RevealScreen (HYPOTHESIS body; <RevealScreen>d__77.MoveNext lost jump target, fields <r>5__2/<row>5__3/<seg>5__4/<shown>5__5/<i>5__6/<t>5__7): lazily create _mark=NewImage(\"Mark\",_root,markColor) sized markSize and hide it; for each row r: ShowRow(r), typed row types Clean(seg.full) char-by-char (Wait(CharInterval), lineBreakPause on '\\n', TypeSound per char, Wait(pauseTime) after), multi-segment row fades each segment alpha 0->1 over segmentFade with SetAlpha + Wait(segmentDelay); Wait(rowDelay) after each row; PlaceMark() at end.",
            "WaitForAdvance: loop t+=Time.deltaTime; until markDelay wait without showing mark; then show _mark and set markColor alpha *= 0.5+0.5*sin(2*pi*(t-markDelay)/markBlinkPeriod) (@1803B2F30 Mathf.Sin); yield null until Pressed(); yield break on Pressed (left mouse / Space / Return / KeypadEnter).",
            "ClearScreen(fade): if fade>0 loop t<fade adding deltaTime, set every row CanvasGroup.alpha = 1 - Clamp01(t/fade); then Destroy each row rect gameObject and _rows.Clear().",
            "PlayLogo: NewRect(\"Logo\",_ui)+Stretch; CanvasGroup alpha=0, blocksRaycasts=false; NewImage(\"White\",panel,Color.white)+Stretch; load Logo_ sprite by LogoCodes[_lang], then LangCodes[_lang], then KR fallback; if sprite: NewImage(\"Image\",panel,Color.white) + sprite + SetNativeSize; Fade(group,0,1,logoFadeIn); WaitForSeconds(logoHold); Fade(group,1,0,logoFadeOut); Destroy panel.",
            "PlayVoiceLine: key = dreamyVoice ? \"voice_dream\" : \"voice\"; text=LoadLine(key); yield break if text empty && arinVoice==null; Wait(voiceDelay); NewRect(\"VoiceLine\",_ui)+Stretch; CanvasGroup alpha=0; NewText(fontSize=voiceFontSize, Wrap, sizeDelta=(maxRowWidth,0)), text=Clean(text); dreamy: targetAlpha=dreamTextAlpha, fadeIn=dreamTextFadeIn, fadeOut=dreamTextFadeOut, drift=dreamTextDrift else 1/0.3/0.4/0; length=(arinVoice!=null?arinVoice.length:voiceFallbackSeconds)+voiceHold, total=length+fadeOut; baseVolume=_voice?.volume??1; if arinVoice && _voice: dreamy adds AudioLowPassFilter(cutoff=dreamCutoff) and optional AudioReverbFilter(Hallway); _voice.Stop(); _voice.clip=arinVoice; volume=baseVolume*(dreamy?dreamVolume:1); Play; loop t<total: alphaFactor ramp in [0,fadeIn], 1, ramp out >length, Clamp01, group.alpha=alphaFactor*targetAlpha; progress=Clamp01(t/total), rt.anchoredPosition=(0,progress*drift); dreamy waver: endK=Clamp01((t-(arinVoice.length-dreamEndSeconds))/0.3), wave=Sin(2*pi*t/dreamWaverPeriod)*0.5+0.5, waver=Lerp(dreamWaver,dreamEndWaver,endK), _voice.volume=(1-wave*waver)*dreamVolume*baseVolume; after loop stop if clip==arinVoice, restore baseVolume, Destroy filters and rt; Wait(voiceAfter).",
            "OnDialogueLine / PlayClearVoice: when arinVoice && _voice != null add AudioSource and PlayOneShot(arinVoice,_voice.volume); OnDialogueLine requires dreamyVoice && replayClearOnLine >= 0 && lineNumber == replayClearOnLine, PlayClearVoice unconditional.",
            "LoadLine(key): Resources.Load<TextAsset>(CsvPath) via LanguageManager.ParseCsv; header row; find LangCodes[_lang] and \"EN\" columns; rows with row[0].Trim()==key return Cell(row,lang) or Cell(row,en), replacing \"\\\\n\" with newline; null on missing.",
            "BuildScreen(screen): for each cells row: Row+NewRect(\"Row\",_root)+CanvasGroup(blocksRaycasts=false); typed=cells.Count==1. Multi-cell: NewText per cell with Overflow, Clean(cell), measure preferredWidth; rowWidth=sum+gaps; cursor=-rowWidth*0.5; each segment sizeDelta=(width+4,lineHeight), anchoredPosition=(cursor,0), cursor+=segmentGap+width; row.height=LineHeight(); if rowWidth>maxRowWidth uniform localScale=maxRowWidth/rowWidth. Single-cell: NewText Wrap, multi-line uses lineSpacing, measure pass sizeDelta=(maxRowWidth,0)+preferredHeight, row.height=max(preferredHeight,LineHeight()), final sizeDelta=(maxRowWidth,row.height), text=\"\". Row hidden then added to _rows.",
            "ShowRow(index): activate row; total = sum_{i<=index}(height + rowGap for i>0); y=total/2; for i<=index: targetY=y-height/2, y-=height+rowGap, first placement snaps anchoredPosition=Vector2.zero; Relayout(count) repeats the same layout for first count rows without activating index.",
            "PlaceMark: minBottom=min(0, row.targetY-row.height/2); if _mark != null: y=max(minBottom-markMinGap, markY), anchoredPosition=(0,y).",
            "Update: k=Clamp01(1-Exp(-layoutSpeed*Time.deltaTime)) (@1803B3430 Mathf.Exp); each row anchoredPosition.y = Lerp(y,targetY,k).",
            "LineHeight: cached _lineHeight if >0; else NewText(_ui), text=\"Ag\", measure preferredHeight, _lineHeight=max(preferredHeight,fontSize*1.2) if >0, Destroy temp text, return.",
            "LoadScreens: Resources.Load<TextAsset>(CsvPath) + ParseCsv; LogError and return empty if missing; language column indices LangCodes[_lang]/EN/KR/Out; _lang range guard; rows with key=row[0].Trim, id=int.TryParse(row[1].Trim); value=lang->EN->KR fallback, \"\\\\n\"->newline; new ScreenDef when id changes; Out cell \"fade\" (case-insensitive) sets fadeOut; row prefix=key before '_' starts a new row unless same prefix continues (key contains '_').",
            "Helpers: Cell bounds-safe; Pressed mouse0/Space/Return/KeypadEnter; Clean strips '#'; Wait yields WaitForSeconds when seconds>0; Fade accumulates deltaTime and Lerps CanvasGroup alpha from->to; SetAlpha sets Graphic color alpha; PickFont LanguageManager.GetCurrentFont() -> first child Text.font -> Resources.GetBuiltinResource<Font>(\"LegacyRuntime.ttf\"); NewText adds Text with font=_font, fontSize, color=textColor, MiddleCenter, VerticalWrapMode.Overflow, supportRichText=false, raycastTarget=false; NewRect(new GameObject(name, typeof(RectTransform)), parent false); NewImage adds Image color/raycastTarget=false; Stretch zeroes anchorMin/Max/offsetMin/Max; .ctor sets all defaults; .cctor initializes LangCodes/LogoCodes.",
        ],
        "hypothesis_notes": [
            "Run (<Run>d__76.MoveNext) and RevealScreen (<RevealScreen>d__77.MoveNext): Cpp2IL lift replaced MoveNext bodies with stubs ('Indirect jump' / 'Jump target not found in method: 0x1804C9992'). State machine fields, sibling helper methods, and state ids 0..11 were preserved; iterator bodies reconstructed from them and marked HYPOTHESIS inline. Invalid IL target 0x1804C9992 is documented as unrecoverable from the dump.",
            "Lost call @1804BEF00 (4 sites: Play after SetAsLastSibling, PlayLogo logo panel and white overlay, PlayVoiceLine VoiceLine rect): recovered as Stretch(rt), the only full-stretch helper in the class; all four objects are full-screen panels.",
            "PlayLogo NewImage colors lost (raw default Color); recovered as Color.white for the full-screen White flash and the logo sprite image.",
            "WaitForAdvance lost Mathf.Sin call @1803B2F30 and Color construction: recovered as sin(2*pi*(t-markDelay)/markBlinkPeriod) driving markColor alpha 0.5+0.5*wave.",
            "PlayVoiceLine lost operands: sizeDelta=(maxRowWidth,0) for Wrap column; drift Vector2=(0,progress*dreamTextDrift); lost call @181B31120 recovered as _voice.clip=arinVoice before Play().",
            "TypeSound sign-bit xor operand [181F44D70] recovered as -typePitchJitter (pitch 1+Random.Range(-jitter,jitter)); same sign-bit pattern used for -layoutSpeed in Update.",
            "Update lost Mathf.Exp call @1803B3430 and Vector2.Lerp: recovered as Clamp01(1-Exp(-layoutSpeed*dt)) and Lerp(y,targetY,k).",
            "BuildScreen: lost Vector2 operands recovered as sizeDelta (width+4,lineHeight) / anchoredPosition (cursor,0) for multi-cell rows; (maxRowWidth,0)/(maxRowWidth,row.height) measurement passes for single-cell rows; cursor start -rowWidth*0.5 (lost xor sign); rowWidth>maxRowWidth uniform localScale fit; omitted @18049CD00 marker with no observable side effect.",
            "ShowRow accumulator: lifted IL overwrote total with 0f+height+gap instead of accumulating; restored accumulation to match Relayout(partial) and the lifted loop shape.",
            "PlaceMark x operand lost as 0 and y restored as max(minBottom-markMinGap, markY) from the preserved cgt/ternary.",
            "LineHeight preferredHeight local stored but never read in lift; recovered as Mathf.Max(preferredHeight, fontSize*1.2f).",
            "LoadLine/LoadScreens out-of-range _lang: raw jumps to a fake IndexOutOfRangeException/fake NRE thunk; guarded to return null/empty list instead.",
            "textColor/markColor initializers lost unmanaged loads [181F44CC0]/[181F45390]; left as default Color (struct-zero). Any serialized scene value overrides at runtime.",
            "PickFont fallback resource name lost; recovered as Unity 2022+ builtin 'LegacyRuntime.ttf'.",
            "Iterator/state-machine classes: all 8 compiler-generated nested iterator state machines rewritten as ordinary C# iterator methods (the compiler regenerates them), removing all Cpp2IL method-marker stubs and fake NullReferenceException returns.",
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

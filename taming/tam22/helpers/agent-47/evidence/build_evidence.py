#!/usr/bin/env python3
"""Build tam22 agent-47 Roslyn evidence for the StandingFace.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths, computes the strict
zero-error+zero-marker count from the normalized maps (recording the raw
compile_real.py scalar separately), independently re-scans the source trees for
active and hard markers, proves per-file delta conservation, checks that only
StandingFace.cs differs between the two trees, checks that no parse-error
diagnostics are present, and writes the committed evidence files.
"""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path

ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
PARSE_ERROR_CODES = (
    "CS1002", "CS1003", "CS1010", "CS1012", "CS1022", "CS1026", "CS1031",
    "CS1513", "CS1519", "CS1520", "CS1525", "CS8025",
)
RX_DIAG = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
TARGET = "WRMY/Lobby/StandingFace.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12749, 110, 278, 272, 23333)
EXPECTED_TARGET_ERR_DELTA = 100
EXPECTED_TARGET_MK_DELTA = 163
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 276


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    """Map csc cwd-relative paths (e.g. work\\baseline_w3\\WRMY\\...) to tree-relative posix."""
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
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. In the owner-ledger run, per_file_errors keys carried a 'baseline_w3\\\\' prefix, so matching failed and the scalar counted every zero-marker file, including 4 baseline error files with zero markers (271 + 4 = 275 baseline; 272 + 4 = 276 after one clean override). These fresh compiles use clean tree-relative error keys (absolute csc paths normalized by compile_real.py), so both the raw scalar and the normalized-map strict count read 271 -> 272 (+1 for StandingFace.cs).",
    }

    verification = {
        "schema": "tam22-agent-47-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-47",
        "branch": "agent-47/help-tam22",
        "date_utc": "2027-01-01",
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
            "after_tree": "baseline + agent-47 StandingFace.cs override (only WRMY/Lobby/StandingFace.cs differs; all other 387 sources byte-identical)",
            "parse_error_codes_checked": list(PARSE_ERROR_CODES),
            "parse_error_diags_before": sum(parse_codes_before.values()),
            "parse_error_diags_after": sum(parse_codes_after.values()),
            "tree_diff_differing_files": differing_files,
            "other_387_sources_byte_identical": other_sources_identical,
        },
        "before": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": dict(list(doc_b["per_code"].items())[:12]),
        "before_target": {"file": TARGET, "errors": target_b_err, "active_markers": target_b_mk, "error_codes": dict(sorted(codes_target.items()))},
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
        f"Baseline compiler errors for {TARGET} from C:\\dgps4-a47\\work\\tam22\\baseline.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        "",
    ] + target_lines
    (out / "baseline_StandingFace_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-47 - full-tree Roslyn compile evidence (WRMY/Lobby/StandingFace.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a47\\work\\StandingFace.il (3,007 lines)
  ILSpy C# decompile C:\\taming\\ilspy_all\\WRMY.Lobby\\StandingFace.cs (1,209 lines)
  raw stripped source baseline_w3\\WRMY\\Lobby\\StandingFace.cs for field/method signatures and custom attributes
  Method RVAs from IL dump comments: OnEnable 0x19cec0, OnDisable 0x19cfb0, BlinkLoop 0x19d000,
    <BlinkLoop>d__14.MoveNext 0x22c534, BeginBlink 0x19d044, EndBlink 0x19d840, SetFace 0x19d954,
    Show 0x19daa0, FindDeep 0x19e4a0, Pop 0x19e77c, <Pop>d__25.MoveNext 0x22c904, .ctor 0x19e7cc

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_wave3    = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  run_standingface  = copy of baseline_wave3 with only WRMY/Lobby/StandingFace.cs replaced by the override
  diff check        = 387 other sources byte-identical (full recursive file hash comparison); differing files = {differing_files}

Commands (run from cwd C:\\taming):
  python C:\\taming\\compile_real.py --src C:\\taming\\baseline_wave3 --log C:\\dgps4-a47\\work\\tam22\\baseline.log --json C:\\dgps4-a47\\work\\tam22\\baseline.json
  python C:\\taming\\compile_real.py --src C:\\dgps4-a47\\work\\tam22\\run_standingface --log C:\\dgps4-a47\\work\\tam22\\standingface_after_final.log --json C:\\dgps4-a47\\work\\tam22\\standingface_after_final.json

Harness output (raw compile_real scalar shown; normalized map counts in Totals):
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {raw_before['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {raw_after['files_zero_error_zero_markers']}}}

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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_StandingFace_errors.txt"]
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
        "slice": "WRMY/Lobby/StandingFace.cs (full-file clean override; 100 -> 0 errors, 163 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump (C:\\dgps4-a47\\work\\StandingFace.il, 3,007 lines) and C# decompile (C:\\taming\\ilspy_all\\WRMY.Lobby\\StandingFace.cs, 1,209 lines)",
                "raw stripped source baseline_w3\\WRMY\\Lobby\\StandingFace.cs for field/method signatures and custom attributes",
            ],
            "methods": {
                "OnEnable": "0x19cec0",
                "OnDisable": "0x19cfb0",
                "BlinkLoop": "0x19d000",
                "<BlinkLoop>d__14.MoveNext": "0x22c534",
                "BeginBlink": "0x19d044",
                "EndBlink": "0x19d840",
                "SetFace": "0x19d954",
                "Show": "0x19daa0",
                "FindDeep": "0x19e4a0",
                "Pop": "0x19e77c",
                "<Pop>d__25.MoveNext": "0x22c904",
                ".ctor": "0x19e7cc",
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
        "baseline": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "raw_harness_files_zero_error_zero_markers")} | {"markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"]},
        "after": {k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "raw_harness_files_zero_error_zero_markers")} | {"markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"]},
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
            "Fields/attributes/defaults: parts={\"Face\"}, [Header(\"Auto blink\")] autoBlink=true, blinkPart=\"Eye\", [Tooltip] closedValue=\"0\", [Tooltip] noBlink=\"0\", blinkIntervalMin=3f, blinkIntervalMax=5f, blinkDuration=0.1f, [Range(0,1)] doubleBlinkChance=0.3f, private Coroutine _blink, private Transform _openEye/_closedEye, [Header(\"Pose pop\")][Tooltip] popPart=\"Pose\", [Tooltip] popSkipValue=\"base\", popDuration=0.25f, [Tooltip] popFrom=0.92f, popPeak=1.05f; .ctor sets the same literals and calls MonoBehaviour..ctor",
            "OnEnable: if !autoBlink return; closed = transform.Find(blinkPart + \"_\" + closedValue); if closed != null _blink = StartCoroutine(BlinkLoop())",
            "OnDisable: if _blink != null StopCoroutine(_blink); _blink = null; EndBlink()",
            "BlinkLoop (HYPOTHESIS iterator shape only; yields/count intact): loop yields WaitForSeconds(Random.Range(blinkIntervalMin, blinkIntervalMax)) first, then count = (Random.value < doubleBlinkChance) ? 2 : 1; for i=0..count-1: if i>0 yield WaitForSeconds(0.1f); if !BeginBlink() break; yield WaitForSeconds(blinkDuration); EndBlink()",
            "BeginBlink: scan base.transform direct children via Transform.GetEnumerator for name.StartsWith(blinkPart + \"_\") && gameObject.activeSelf (first active match); null -> false; suffix=open.name.Substring(prefix.Length); return false if any trimmed noBlink.Split(',',None) entry equals suffix; closed=transform.Find(prefix + closedValue); null -> false; open inactive, closed active, _openEye/_closedEye set, true",
            "EndBlink: if _openEye != null && _closedEye != null && _closedEye.gameObject.activeSelf { _closedEye.gameObject.SetActive(false); _openEye.gameObject.SetActive(true); } _openEye=null; _closedEye=null",
            "SetFace: string.IsNullOrEmpty(spec) return; EndBlink(); values=spec.Split('/',None); for i < parts.Length && i < values.Length { v=values[i].Trim(); if v.Length != 0 Show(parts[i], v) }",
            "Show: prefix=part+\"_\"; off/\"-\" path disables every GetComponentsInChildren<Transform>(true) child except base.transform whose name starts with prefix; else found=FindDeep(transform, prefix+value), fallback FindDeep(transform, prefix+value.Substring(part.Length)) when found==null && value.Length > part.Length && value.StartsWith(part, OrdinalIgnoreCase); if found != null: record wasActive, foreach sibling in found.parent with sibling.name.StartsWith(prefix) sibling.gameObject.SetActive(sibling == found); if !wasActive && part == popPart && value != popSkipValue && isActiveAndEnabled start Pop((RectTransform)found); if not found Debug.LogWarning(\"[StandingFace] \" + name + \" has no child \\\"\" + prefix + value + \"\\\"\")",
            "FindDeep: depth-first foreach Transform child in root; return child if child.name == childName; recurse and return first non-null; else null",
            "Pop (HYPOTHESIS arithmetic; guards/phase split/timing/restore intact): if rt==null || popDuration<=0 yield break; capture baseScale=rt.localScale, basePos=rt.anchoredPosition, rect=rt.rect, pivot=rt.pivot, bottom=pivot.y*rect.height, t=0; while t<popDuration: u=t/popDuration; u<0.4 ? scale=Lerp(popFrom,popPeak,Clamp01(u/0.4)) : scale=Lerp(popPeak,1,Clamp01((u-0.4)/0.6)); rt.localScale=baseScale*scale; rt.anchoredPosition=basePos + (0,(scale-1)*bottom); yield return null; t += Time.unscaledDeltaTime; finally restore localScale and anchoredPosition",
        ],
        "hypothesis_notes": [
            "<Pop>d__25.MoveNext lost the arithmetic temporaries (locals 34/37 uninitialized; popFrom/popPeak never loaded). Preserved: guards, field captures, phase split 0.4/0.6, Clamp01 bounds 0..1, yield-null state 1, unscaled-delta-time accumulation, final restore. Reconstructed blends/anchoring clearly marked HYPOTHESIS inline and in the header.",
            "<BlinkLoop>d__14.MoveNext lost the state-1/state-2 resume branches (state 1 falls through to return false). Preserved: all WaitForSeconds payloads/state ids, strict < count logic, i>0 pre-wait, BeginBlink/EndBlink order, break to interval wait on BeginBlink false. Reproduced as C# iterator.",
            "BeginBlink foreach enumerator calls unresolved by Cpp2IL (0x180002430/0x1803EDC40 sites); reproduced as foreach over Transform children preserving lifted name/activeSelf/noBlink/Find/SetActive logic.",
            "Show pop trigger lifted as val.GetType()==typeof(RectTransform); reproduced as val as RectTransform with null check.",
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

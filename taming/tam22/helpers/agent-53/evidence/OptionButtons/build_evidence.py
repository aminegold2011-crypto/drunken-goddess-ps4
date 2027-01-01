#!/usr/bin/env python3
"""Build tam22 agent-53 Roslyn evidence for the OptionButtons.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths, computes the strict
zero-error+zero-marker count from the normalized maps (recording the raw
compile_real.py scalar separately), independently re-scans the source trees for
active and hard markers, proves per-file delta conservation, checks that only
OptionButtons.cs differs between the two trees, checks that no parse-error
diagnostics are present, and writes the committed evidence files.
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
TARGET = "OptionButtons.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
HELPER_PREFIX = "taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12756, 110, 278, 272, 23321)
EXPECTED_TARGET_ERR_DELTA = 93
EXPECTED_TARGET_MK_DELTA = 175
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 277
BASELINE_TARGET_SHA256 = "8AC56D966BBC9996057B953E389A119A8DD816A245C82D21F61AE704C1EDC240"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    """Map csc cwd-relative paths (e.g. work\\run\\WRMY\\...) to tree-relative posix."""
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
        "schema": "tam22-agent-53-compile/1",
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
    baseline_target_sha_matches_raw388 = hashes_b.get(TARGET) == BASELINE_TARGET_SHA256.lower()

    checks = {
        "before_totals_match_expected_baseline": (doc_b["errors"], doc_b["files_with_errors"], doc_b["files_zero_error"], doc_b["files_zero_error_zero_markers"], doc_b["markers_total"]) == EXPECTED_BEFORE,
        "after_totals_match_expected": (doc_a["errors"], doc_a["files_with_errors"], doc_a["files_zero_error"], doc_a["files_zero_error_zero_markers"], doc_a["markers_total"]) == EXPECTED_AFTER,
        "raw_before_scalar_matches_strict": raw_before["files_zero_error_zero_markers"] == doc_b["files_zero_error_zero_markers"],
        "raw_after_scalar_matches_strict": raw_after["files_zero_error_zero_markers"] == doc_a["files_zero_error_zero_markers"],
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
        "no_parse_error_diags_in_full_corpus_before": sum(all_codes_before.values()) == doc_b["errors"],
        "no_parse_error_diags_in_full_corpus_after": sum(all_codes_after.values()) == doc_a["errors"],
        "only_target_source_differs_between_trees": other_sources_identical,
        "override_matches_after_tree_target": override_matches_tree,
        "baseline_target_sha_matches_raw388": baseline_target_sha_matches_raw388,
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
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. In the owner-ledger wave-3 baseline run, per_file_errors keys carried a 'baseline_w3\\\\' prefix, so matching failed and the scalar counted every zero-marker file, including 4 baseline error files with zero markers (271 + 4 = 275 baseline; +1 per clean override: 276 after SpeakerFocus.cs and 277 after both SpeakerFocus.cs + OptionButtons.cs on branch agent-53/help-tam22). Both fresh compiles used for this evidence were run with cwd C:\\dgps4-a53 (not an ancestor of the source trees), so csc emitted absolute paths, compile_real.py normalized them to tree-relative keys, and the raw scalar matches the strict normalized-map count 271 -> 272 (+1 for OptionButtons.cs).",
    }

    verification = {
        "schema": "tam22-agent-53-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-53",
        "branch": "agent-53/help-tam22",
        "date_utc": "2027-01-01",
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py (rebuilt harness copy from agent-57 C:\\taming\\taming_full.tgz; same script as taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "wave-3 merged 388-source baseline (raw388 + fixtures + tam02/09/10/11/12/13 overrides)",
            "after_tree": "baseline + agent-53 OptionButtons.cs override (only OptionButtons.cs differs; all other 387 sources byte-identical)",
            "parse_error_codes_checked": list(PARSE_ERROR_CODES),
            "parse_error_diags_before": sum(parse_codes_before.values()),
            "parse_error_diags_after": sum(parse_codes_after.values()),
            "tree_diff_differing_files": differing_files,
            "other_387_sources_byte_identical": other_sources_identical,
        },
        "before": {k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": dict(list(doc_b["per_code"].items())[:12]),
        "before_target": {"file": TARGET, "errors": target_b_err, "active_markers": target_b_mk, "error_codes": dict(sorted(codes_target.items())), "sha256": hashes_b.get(TARGET)},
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
        f"Baseline compiler errors for {TARGET} from C:\\taming\\work_53\\baseline_run.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        "",
    ] + target_lines
    (out / "baseline_OptionButtons_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-53 - full-tree Roslyn compile evidence (OptionButtons.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\taming\\work_53\\OptionButtons.il.txt (9,645 lines, 291,431 bytes, sha256 {sha256_file(Path(r'C:\\taming\\work_53\\OptionButtons.il.txt'))})
  ILSpy C# decompile C:\\taming\\ilspy_all\\OptionButtons.cs (3,023 lines, 80,423 bytes, sha256 {sha256_file(Path(r'C:\\taming\\ilspy_all\\OptionButtons.cs'))})
  raw stripped source baseline_wave3\\OptionButtons.cs for field/method signatures and custom attributes
    (2,967 lines, 72,309 bytes, sha256 {BASELINE_TARGET_SHA256}; identical to raw388)
  Method RVAs from IL dump comments: TopOn 0x7e9bc, GetVisibleButtonRects 0x7ea3c, BottomOn 0x7ef74,
    Awake 0x7eff4, CreateWakeButton 0x7f2d8, Update 0x7f880, IsHidden 0x7fd8c, FadeButton 0x7fe44,
    SetLabel 0x80194, OnWakeButton 0x802bc, WakeRoutine 0x803ac, StartleOnCue 0x803f0, WakeUp 0x80444,
    OnClothesButton 0x80564, UndressRoutine 0x807c4, M1UndressRoutine 0x80814, EarlyRoutine 0x80864,
    SayParts 0x808d4, MidRoutine 0x80940, SRouteRoutine 0x809a4, LateRoutine 0x80a14, WearRoutine 0x80a78,
    GetStage 0x80ac8, RouteKey 0x80be4, Say 0x80ca0, ShowTip 0x80d00, SetClothes 0x80db0,
    ApplyUndressStats 0x80efc, SlideSwap 0x810cc, Place 0x8111c, Progress 0x81178, EaseIn 0x811fc,
    EaseOut 0x8121c, .ctor 0x8127c, <Awake>b__42_0 0x81374, <Awake>b__42_1 0x8138c
  Iterator MoveNext RVAs: Undress 0x1d0560, Early 0x1ce494, Mid 0x1cedf0, SRoute 0x1ceefc, Late 0x1ce5a0,
    Wear 0x1d0778, Wake 0x1d066c, StartleOnCue 0x1d02c4, SlideSwap 0x1cf98c, Say 0x1cf530,
    SayParts 0x1cf78c, M1Undress 0x1ce9dc

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_wave3    = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  work_53/run_ob    = copy of baseline_wave3 with only OptionButtons.cs replaced by the override
  diff check        = 387 other sources byte-identical (full recursive file hash comparison); differing files = {differing_files}

Commands (run from cwd C:\\dgps4-a53):
  python C:\\taming\\tools\\compile_real.py --src C:\\taming\\baseline_wave3 --log C:\\taming\\work_53\\baseline_run.log --json C:\\taming\\work_53\\baseline_run.json
  python C:\\taming\\tools\\compile_real.py --src C:\\taming\\work_53\\run_ob --log C:\\taming\\work_53\\after_ob_final.log --json C:\\taming\\work_53\\after_ob_final.json

Harness output (raw compile_real scalar shown; normalized map counts in Totals):
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {raw_before['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {raw_after['files_zero_error_zero_markers']}}}

Zero-error+zero-marker reconciliation:
  normalized per-file maps: {doc_b['files_zero_error_zero_markers']} -> {doc_a['files_zero_error_zero_markers']} (+{doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']})
  fresh compile raw harness scalar: {raw_before['files_zero_error_zero_markers']} -> {raw_after['files_zero_error_zero_markers']} (+1)
  owner-ledger scalar convention (+4 baseline error files with zero markers): {OWNER_LEDGER_BASELINE_ZERO0MK} baseline; {OWNER_LEDGER_AFTER_ZERO0MK} after both agent-53 overrides (strict 273 + 4)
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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_OptionButtons_errors.txt"]
    script_self = Path(__file__)
    if script_self.exists() and script_self.resolve().parent != out.resolve():
        (out / script_self.name).write_text(script_self.read_text(encoding="utf-8"), encoding="utf-8")
    hashes = {name: {"bytes": (out / name).stat().st_size, "sha256": sha256_file(out / name)} for name in evidence_files + [script_self.name] if (out / name).exists()}

    manifest = {
        "task": "tam22",
        "helper": "agent-53",
        "role": "helper",
        "branch": "agent-53/help-tam22",
        "date_utc": "2027-01-01",
        "slice": "OptionButtons.cs (full-file clean override; 93 -> 0 errors, 175 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump C:\\taming\\work_53\\OptionButtons.il.txt (9,645 lines, 291,431 bytes, sha256 " + sha256_file(Path(r"C:\taming\work_53\OptionButtons.il.txt")) + ")",
                "ILSpy 11.3.0.10298 C# decompile C:\\taming\\ilspy_all\\OptionButtons.cs (3,023 lines, 80,423 bytes, sha256 " + sha256_file(Path(r"C:\taming\ilspy_all\OptionButtons.cs")) + ")",
                "raw stripped source C:\\taming\\baseline_wave3\\OptionButtons.cs for field/method signatures and custom attributes (2,967 lines, 72,309 bytes, sha256 " + BASELINE_TARGET_SHA256 + "; identical to raw388)",
            ],
            "methods": {
                "TopOn": "0x7e9bc",
                "GetVisibleButtonRects": "0x7ea3c",
                "BottomOn": "0x7ef74",
                "Awake": "0x7eff4",
                "CreateWakeButton": "0x7f2d8",
                "Update": "0x7f880",
                "IsHidden": "0x7fd8c",
                "FadeButton": "0x7fe44",
                "SetLabel": "0x80194",
                "OnWakeButton": "0x802bc",
                "WakeRoutine": "0x803ac",
                "StartleOnCue": "0x803f0",
                "WakeUp": "0x80444",
                "OnClothesButton": "0x80564",
                "UndressRoutine": "0x807c4",
                "M1UndressRoutine": "0x80814",
                "EarlyRoutine": "0x80864",
                "SayParts": "0x808d4",
                "MidRoutine": "0x80940",
                "SRouteRoutine": "0x809a4",
                "LateRoutine": "0x80a14",
                "WearRoutine": "0x80a78",
                "GetStage": "0x80ac8",
                "RouteKey": "0x80be4",
                "Say": "0x80ca0",
                "ShowTip": "0x80d00",
                "SetClothes": "0x80db0",
                "ApplyUndressStats": "0x80efc",
                "SlideSwap": "0x810cc",
                "Place": "0x8111c",
                "Progress": "0x81178",
                "EaseIn": "0x811fc",
                "EaseOut": "0x8121c",
                ".ctor": "0x8127c",
                "<Awake>b__42_0": "0x81374",
                "<Awake>b__42_1": "0x8138c",
                "<UndressRoutine>b__0": "0x1ce3ec",
                "<M1UndressRoutine>b__0": "0x1ce424",
                "<WearRoutine>b__0": "0x1ce450",
            },
            "iterator_move_next": {
                "<EarlyRoutine>d__55": "0x1ce494",
                "<LateRoutine>d__59": "0x1ce5a0",
                "<M1UndressRoutine>d__54": "0x1ce9dc",
                "<MidRoutine>d__57": "0x1cedf0",
                "<SRouteRoutine>d__58": "0x1ceefc",
                "<Say>d__64": "0x1cf530",
                "<SayParts>d__56": "0x1cf78c",
                "<SlideSwap>d__68": "0x1cf98c",
                "<StartleOnCue>d__50": "0x1d02c4",
                "<UndressRoutine>d__53": "0x1d0560",
                "<WakeRoutine>d__49": "0x1d066c",
                "<WearRoutine>d__60": "0x1d0778",
            },
        },
        "compiler": {
            "harness": "C:\\taming\\tools\\compile_real.py (rebuilt harness copy from agent-57 C:\\taming\\taming_full.tgz; same script as taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)",
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
        },
        "baseline": {
            "rc": doc_b["rc"],
            "sources": doc_b["sources"],
            "refs": doc_b["refs"],
            "errors": doc_b["errors"],
            "files_with_errors": doc_b["files_with_errors"],
            "files_zero_error": doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_b["files_zero_error_zero_markers"],
            "raw_harness_files_zero_error_zero_markers": raw_before["files_zero_error_zero_markers"],
            "markers_total": doc_b["markers_total"],
            "hard_markers_total": doc_b["hard_markers_total"],
        },
        "after": {
            "rc": doc_a["rc"],
            "sources": doc_a["sources"],
            "refs": doc_a["refs"],
            "errors": doc_a["errors"],
            "files_with_errors": doc_a["files_with_errors"],
            "files_zero_error": doc_a["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"],
            "raw_harness_files_zero_error_zero_markers": raw_after["files_zero_error_zero_markers"],
            "markers_total": doc_a["markers_total"],
            "hard_markers_total": doc_a["hard_markers_total"],
        },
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
        "zero_error_zero_marker_reconciliation": reconciliation,
        "files": [{
            "path": TARGET,
            "override_repo_path": REPO_PREFIX + TARGET,
            "helper_copy": HELPER_PREFIX + TARGET,
            "bytes": len(ov_bytes),
            "lines": len(ov_text.splitlines()),
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "baseline_sha256": hashes_b.get(TARGET),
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
            "Fields/attributes: enum Stage { Early=0, Mid=1, Late=2 }; [Header]/[Tooltip]/[SerializeField] serialized fields topButton, bottomButton, wakeButton (wake tooltip: copied from top button, centered between the two if empty), wakeDozeRelaxation=95f, wakeGaugeDuration (ctor 1f), buttonFadeDuration (ctor 0.25f), faceController, bodyPoseController, uiManager, timeGaugeUI, gamble, tipToast, requestCostSeconds (ctor 20f), earlyMaxChance (ctor 50f), midRageBelow (ctor 40f), midAcceptFrom (ctor 70f), lateRouteValue (ctor 100f), lateHighArousal (ctor 50f), sRouteBraS (ctor 40f), sRoutePantyS (ctor 60f), relaxationLoss (ctor 10f), refusalRelaxationLoss (ctor 5f), arousalGain (ctor 15f), bodyCut, faceOutOffset (ctor Vector2(-700,0) decoded from 3291414528 = 0xC42F0000), bodyOutOffset (ctor constant 3298983936 decoded as -1300f; see HYPOTHESIS), slideOutDuration (ctor 0.35f), slideInDuration (ctor 0.5f), slideStagger (ctor 0.12f), slideHoldDuration (ctor 0.25f); private runtime fields isTalking, lastSuccess, askedThisSession, topLabel, bottomLabel, wakeLabel",
            "TopOn: MassageStateManager.Instance.State.arinBraOn. BottomOn: MassageStateManager.Instance.State.arinPantyOn (lifted NullReferenceException returns at null sites are Cpp2IL artifacts; clean returns false when the manager/state is null)",
            "RouteKey: DataManager.instance.nowPlayer.smChoice == 1 ? \"s\" : \"m\" (null guard returns \"m\" for the lifted NRE artifact path)",
            "GetStage: smChoice == 0 -> Stage.Early; routeValue = smChoice != 1 ? nowPlayer.m : nowPlayer.s; routeValue < lateRouteValue ? Stage.Mid : Stage.Late (lifted (flag2 ? 1 : 0) + 1 decoded; null guard returns Stage.Early for the lifted NRE artifact path)",
            "GetVisibleButtonRects: new List<RectTransform>(); buttons = new Button[3] { topButton, bottomButton, wakeButton }; for each button: skip null; gameObject = button.gameObject; skip null or !gameObject.activeInHierarchy; transform = button.transform; add (RectTransform)transform only when transform != null && transform.GetType() == typeof(RectTransform). Exhaustive runtime-type equality check recovered from IL; synthetic IndexOutOfRangeException/NullReferenceException returns at loop end/null paths are Cpp2IL artifacts",
            "Awake: topButton.onClick.AddListener(() => OnClothesButton(true)); bottomButton.onClick.AddListener(() => OnClothesButton(false)); if wakeButton == null create via CreateWakeButton(); if wakeButton != null wakeButton.onClick.AddListener(OnWakeButton); labels via GetComponentInChildren<Text>(includeInactive: true) for top/bottom/wake buttons (lifted m_OnClick mapped to public onClick; compiler-generated lambdas <Awake>b__42_0 at 0x81374 and <Awake>b__42_1 at 0x8138c)",
            "CreateWakeButton: if topButton == null return null; topTransform = topButton.transform; parent = topTransform.parent; button = UnityEngine.Object.Instantiate(topButton, parent); button.name = \"Btn_Wake\"; button.onClick = new Button.ButtonClickedEvent(); when bottomButton exists and shares the same parent: read topRect/bottomRect anchoredPosition and (lost midpoint operand) write wakeRect.anchoredPosition (see HYPOTHESIS); button.gameObject.SetActive(false); return button",
            "Update: state = MassageStateManager.Instance.State; sleeping = !(state.relaxation < 100f); talking = isTalking || (ActionOrderManager.Instance != null && ActionOrderManager.Instance.IsConfirming && !M1Massage.CanUndress) || (RageReaction.Instance != null && RageReaction.Instance.IsPlaying); wakeMode = sleeping && wakeButton != null; clothesHidden = IsHidden(topButton) && IsHidden(bottomButton); wakeHidden = wakeButton == null || !wakeButton.gameObject.activeSelf; clothesVisible = !wakeMode && wakeHidden; clothesInteractable = !talking && state.relaxation < 100f; FadeButton(topButton, clothesVisible, clothesInteractable); FadeButton(bottomButton, clothesVisible, clothesInteractable); FadeButton(wakeButton, wakeMode && clothesHidden, !talking); SetLabel(topLabel, arinBraOn ? \"clothes_top_remove\" : \"clothes_top_wear\"); SetLabel(bottomLabel, arinPantyOn ? \"clothes_bottom_remove\" : \"clothes_bottom_wear\"); SetLabel(wakeLabel, \"clothes_wake\")",
            "IsHidden: button == null ? true : !button.gameObject.activeSelf (lifted xor-1 form)",
            "FadeButton: null button return; canvasGroup = button.GetComponent<CanvasGroup>() ?? button.gameObject.AddComponent<CanvasGroup>(); if visible && !activeSelf { alpha = 0f; SetActive(true); } if !activeSelf return; alpha = canvasGroup.alpha; target = visible ? 1f : 0f; step = Time.deltaTime / buttonFadeDuration; delta = target - alpha; moving branch alpha = (delta < 0f ? -1f : 1f) * step + alpha; target branch alpha = target; button.interactable = interactable && visible && canvasGroup.alpha >= 1f; if !visible && canvasGroup.alpha <= 0f SetActive(false) (step/delta comparison mask lost, see HYPOTHESIS)",
            "SetLabel: null label return; text = LanguageManager.GetText(key); if label.text != text label.text = text; currentFont = LanguageManager.GetCurrentFont(); if currentFont != null && label.font != currentFont label.font = currentFont",
            "OnWakeButton: if !isTalking && RageReaction.Instance != null: state = MassageStateManager.Instance.State; if !(100f > state.relaxation) StartCoroutine(WakeRoutine()) (i.e. relaxation >= 100f)",
            "StartleOnCue (iterator MoveNext 0x1d02c4): yield return null; resume: rage = rage; if rage != null: while (!rage.CueReached) yield return null; UnityEngine.Object.FindFirstObjectByType<BodyPoseController>()?.KnockOffTowel(); if zoom != null yield return zoom.ZoomOut(); return false",
            "WakeUp: relaxation = state.relaxation; if state.relaxation > wakeDozeRelaxation (95f) relaxation = wakeDozeRelaxation; state.relaxation = relaxation; MassageGaugeUI.Instance?.RefreshAll(false, wakeGaugeDuration); SleepCutController.Instance?.Refresh(false); bodyPoseController?.RefreshComfortIdle()",
            "OnClothesButton: isActive = M1Massage.IsActive; if isTalking return; if isActive: if (!M1Massage.CanUndress || !(top ? TopOn : BottomOn)) return; StartCoroutine(M1UndressRoutine(top)); else: if RageReaction.Instance == null return; state = MassageStateManager.Instance.State; if !(state.relaxation < 100f) return; if (top ? TopOn : BottomOn) StartCoroutine(UndressRoutine(top)) else StartCoroutine(WearRoutine(top))",
            "M1UndressRoutine (iterator MoveNext 0x1ce9dc): isTalking = true; success = false; neededM = top ? sRouteBraS : sRoutePantyS (lifted raw inversion artifact resolved by IL: top uses sRouteBraS); Action<bool> done = result => success = result (display class 54 lambda 0x1ce424); if M1Massage.Instance != null yield return M1Massage.Instance.Undress(top, neededM, done); if success: if top: DataManager.instance.nowPlayer.braShownBefore = true; EroUnlocks.NipplesSeen(); SetClothes(top, false); SMMassage.Instance?.RefreshCutBody(); isTalking = false",
            "SRouteRoutine (iterator MoveNext 0x1ceefc): need = top ? sRouteBraS : sRoutePantyS; Say(rage, false, \"undress_s_\" + item + \"_ask\"); if DataManager.instance?.nowPlayer != null: if !(nowPlayer.s < need): bodyPoseController?.PlayFaceOnceThenIdle(\"Unsure\"); rage?.ClearLines(); line = ArinRequest.RandomLine(\"sr_undress_ok_\" + item); rage?.ShowArinText(line); yield return rage.WaitLine(); lastSuccess = true; else: MassageStateManager.Instance?.State refusals++; bodyPoseController?.PlayFaceOnceThenIdle(\"Reject\"); rage?.ClearLines(); line = ArinRequest.RandomLine(\"sr_undress_refuse\"); rage?.ShowArinText(line); yield return rage.WaitLine()",
            "LateRoutine (iterator MoveNext 0x1ce5a0): route = RouteKey; state = MassageStateManager.Instance.State; high = !(state.arousal < lateHighArousal); Say(rage, false, \"undress_\" + route + \"_\" + item + \"_ask\"); bodyPoseController?.PlayFaceOnceThenIdle(high ? \"Aroused\" : \"Normal\"); Say(rage, true, \"undress_late_\" + (high ? \"high\" : \"low\") + \"_\" + route); lastSuccess = true",
            "WearRoutine (iterator MoveNext 0x1d0778): rage = RageReaction.Instance; isTalking = true; if rage == null -> isTalking = false yield break; rage.BeginTalk(); item = LanguageManager.GetText(top ? \"undress_item_bra\" : \"undress_item_panty\"); n = 1; loop: askPlayer = \"undress_wear_\" + n + \"_player\"; askArin = \"undress_wear_\" + n + \"_arin\" (boxed n lost, see HYPOTHESIS); arinText = GetText(askArin); hasArin = arinText != askArin; chosenKey = hasArin ? askArin : askPlayer; text = GetText(chosenKey); if text == chosenKey: rage.ClearLines(); yield return SlideSwap(() => SetClothes(top, true)); break; else: rage.ClearLines(); line = LineFormat.Format(LanguageManager.GetText(chosenKey), item); ShowArinText(line) if hasArin else ShowPlayerText(line); yield return rage.WaitLine(); n++ ; after loop: rage.EndTalk(); isTalking = false (lambda display class 60 0x1ce450)",
            "Say (iterator MoveNext 0x1cf530): if rage == null yield break; rage.ClearLines(); if arin rage.ShowArinLine(key) else rage.ShowPlayerLine(key); yield return rage.WaitLine() (lifted ClearLine/ShowLineText private cross-file members mapped to public ClearLines/ShowArinLine/ShowPlayerLine)",
            "ShowTip(string key = \"undress_tip_early\"): target = tipToast != null ? tipToast : TipToast.Instance; target?.Show(key)",
            "SetClothes: if !top: faceController == null ? MassageStateManager.Instance.State.arinPantyOn = on : faceController.SetPantyOn(on); else: faceController == null ? MassageStateManager.Instance.State.arinBraOn = on : faceController.SetBraOn(on); if bodyPoseController != null { bodyPoseController.ApplyUnderwear(); bodyPoseController.ApplyArousalBody(); }",
            "ApplyUndressStats: relaxation = state.relaxation - relaxationLoss clamped to [0, 200]; state.relaxation = relaxation; arousal = FertilityCycle.ScaleArousal(arousalGain) + state.arousal clamped to [0, 100]; state.arousal = arousal; MassageGaugeUI.Instance?.RefreshAll(); bodyPoseController?.ApplyArousalBody(); bodyPoseController?.RefreshComfortIdle()",
            "SlideSwap (iterator MoveNext 0x1cf98c): face = uiManager != null ? uiManager.faceTransform : null (private faceTransform mapped to public FaceTransform); body = bodyCut; faceHome = face != null ? face.anchoredPosition : (lost default, see HYPOTHESIS); bodyHome = body != null ? body.anchoredPosition : (lost default, see HYPOTHESIS); outTotal = slideStagger + slideOutDuration; t = 0; while (outTotal > t): p = clamp01(t / slideOutDuration); Place(face, faceHome, faceOutOffset, p * p); p2 = clamp01((t - slideStagger) / slideOutDuration); Place(body, bodyHome, bodyOutOffset, p2 * p2); yield return null; t += Time.deltaTime; after out: Place(face, ..., 1f); Place(body, ..., 1f); swap delegate invoked (unresolved indirect call); if slideHoldDuration > 0 yield return new WaitForSeconds(slideHoldDuration); inTotal = slideStagger + slideInDuration; t = 0; while (inTotal > t): p = clamp01(t / slideInDuration); bodyAmount = 1f - EaseOut(p); Place(body, ..., bodyAmount); p2 = clamp01((t - slideStagger) / slideInDuration); faceAmount = 1f - EaseOut(p2); Place(face, ..., faceAmount); yield return null; t += Time.deltaTime; after in: Place(face, ..., 0f); Place(body, ..., 0f)",
            "Progress(t, delay, duration): value = (t - delay) / duration; if value < 0 return 0f; if value > 1f return 1f; return value. EaseIn(p) = p * p. EaseOut(p) = 1f - (1f - p) * (1f - p) * (1f - p). Constructor assigns all recovered default constants above and base..ctor()",
        ],
        "hypothesis_notes": [
            "UndressRoutine body is absent from the lift (iterator MoveNext 0x1d0560 is a 101-byte prologue with an unresolved indirect jump; only fields _003C_003E4__this/top and display class 53 lambda SetClothes(top,false) at 0x1ce3ec survive). Reconstructed HYPOTHESIS: isTalking = true; rage = RageReaction.Instance (null -> isTalking=false yield break); item = top ? \"bra\" : \"panty\"; lastSuccess = false; sRoute = GetStage() == Stage.Mid && RouteKey == \"s\"; rage.BeginTalk(); dispatch Early -> EarlyRoutine, Mid+\"s\" -> SRouteRoutine, Mid -> MidRoutine, Late -> LateRoutine; if lastSuccess -> yield return SlideSwap(() => SetClothes(top, false)); ApplyUndressStats(); rage.EndTalk(); isTalking = false. Exact dispatch order, BeginTalk/EndTalk placement and whether ApplyUndressStats runs inside/after the swap cannot be confirmed from the lift.",
            "EarlyRoutine body is absent from the lift (MoveNext 0x1ce494 is a prologue; fields _003C_003E4__this, rage, top, item, state (MassageState), stopKey, chance (int) survive). Reconstructed HYPOTHESIS from recovered fields, earlyMaxChance tooltip, GambleRoulette public Roll/LastSuccess (sibling clean GambleRoulette.cs: Roll sets LastSuccess = Random.value < percent / 100f before animating; direct Random.value * 100f < chance fallback when gamble == null) and keys present in the recovered DLL metadata (undress_tip_early, undress_intro_first_arin, undress_huh, undress_early_beg_success, undress_early_beg_success_2, undress_early_beg_fail, undress_stop_bra_new, undress_stop_bra_new_2, undress_stop_bra_seen, undress_stop_panty, undress_item_bra, undress_item_panty): firstAsk shows tip + intro; bra stop key from askedThisSession/braShownBefore; chance = RoundToInt(earlyMaxChance * arousal / 100); ConsumeRealtime(requestCostSeconds); Say huh; Roll; success -> Aroused face + early_beg_success(_2) + lastSuccess; failure -> refusals++, relaxation -= refusalRelaxationLoss clamped at 0, RefreshAll, Reject face, early_beg_fail + stopKey. Branch selection, exact line order and voice keys are inferred.",
            "MidRoutine body is absent from the lift (MoveNext 0x1cedf0 is a prologue; fields _003C_003E4__this, rage, item, state, route survive). Reconstructed HYPOTHESIS from midRageBelow/midAcceptFrom/refusalRelaxationLoss tooltips and state/route fields: ConsumeRealtime(requestCostSeconds); Say player \"undress_\"+route+\"_\"+item+\"_ask\"; arousal >= midAcceptFrom -> Aroused face, optional \"undress_\"+route+\"_\"+item+\"_ok\" line if localized, lastSuccess = true; else refusals++, stop key from item/braShownBefore/askedThisSession, arousal < midRageBelow -> IncrementRage() else relaxation -= refusalRelaxationLoss clamped 0 + RefreshAll, Reject face, stopKey line. No undress_mid*/undress_*_ok keys were found in the recovered DLL metadata, so wording and ordering are inferred.",
            "WakeRoutine body is absent from the lift (MoveNext 0x1d066c is a prologue; fields _003C_003E4__this, rage, choice (int), zoom (FaceZoom), n (int), arinKey (string), hasArin (bool) survive). Reconstructed HYPOTHESIS: isTalking = true; rage = RageReaction.Instance guard; rage.BeginTalk(); zoom = FaceZoom.Instance; choice = Random.Range(1, 4); n = 1; arinKey = \"wake_\" + choice + \"_arin_\" + n; hasArin = LanguageManager.GetText(arinKey) != arinKey; if hasArin: rage.ClearLines(); rage.ShowArinLine(arinKey); yield return StartleOnCue(rage, zoom); WakeUp(); yield return rage.WaitLine(); n++ loop Say(rage, arin: true, \"wake_\"+choice+\"_arin_\"+n) while localized; rage.EndTalk(); isTalking = false. DLL metadata contains wake_1_arin_1, wake_2_arin_1/2/3, wake_3_arin_1/2. Choice selection, the first-line ClearLines/ShowArinLine vs Say call, and line ordering are inferred.",
            "SayParts (MoveNext 0x1cf78c): the key suffix concat lost its boxed operand (raw shows il2cpp_value_box placeholder); the clean source uses the only loop counter n (\"<key>_<n>\" for n > 1, starting at from = 1, stopping when LanguageManager.GetText(candidate) == candidate) as HYPOTHESIS.",
            "CreateWakeButton (0x7f2d8): the centered anchoredPosition operand was dropped by the lift (raw writes default Vector2; only topRect/bottomRect anchoredPosition reads and parent equality survive). The clean source writes the top/bottom midpoint (topRect.anchoredPosition + bottomRect.anchoredPosition) * 0.5f per the wakeButton tooltip \"Copied from the top button (centered between the two)\" as HYPOTHESIS.",
            "SlideSwap (MoveNext 0x1cf98c): every Place(...) call passes the same unwritten default Vector2 for home and offset; the clean source passes faceHome/faceOutOffset and bodyHome/bodyOutOffset as HYPOTHESIS. The missing-transform home branches lifted as ((MousePositionDebug)null).GetMouseClickPosition(default) are Cpp2IL artifacts; Vector2.zero is used as the safe fallback HYPOTHESIS. The swap Action invoke lifted as an unresolved indirect call (Indirect call: v182.invoke_impl) and is invoked as swap() when non-null.",
            "Place (0x81111c): the lifted method reads home/offset/amount and writes rect.anchoredPosition but the Vector2 arithmetic operand was lost (raw writes default). HYPOTHESIS: anchoredPosition = home + offset * amount.",
            "FadeButton (0x7fe44): the comparison mask operand was lost (raw compares Unsafe.As bit patterns of step and delta & 0); HYPOTHESIS: step < Mathf.Abs(delta) to move alpha toward target; the rest of the fade state machine (CanvasGroup creation, visible activation, alpha = sign(delta)*step + alpha else target, interactable = interactable && visible && alpha >= 1f, deactivate when !visible && alpha <= 0f) is recovered.",
            "Constructor (0x8127c): bodyOutOffset's initializer was popped by the lift (raw discards the long constant 3298983936 = 0xC4A28000). Decoding that float gives -1300f, paired with faceOutOffset 3291414528 = 0xC42F0000 = -700f; HYPOTHESIS: bodyOutOffset = new Vector2(-1300f, 0f). wakeDozeRelaxation = 95f is a field initializer; all other serialized defaults are ctor assignments recovered from IL.",
            "Null fallbacks: the lifted NullReferenceException/IndexOutOfRangeException 'returns' at the TopOn/BottomOn/RouteKey/GetStage null-manager paths and GetVisibleButtonRects loop-end/null-check paths are Cpp2IL artifacts; the clean source returns safe defaults (false, false, \"m\", Stage.Early) and returns the collected list instead of throwing. Public API substitutions for private cross-file members: ClearLine(playerText,false)+ClearLine(arinText,false) -> ClearLines(); ShowLineText(arinText/playerText,line) -> ShowArinText/ShowPlayerText(line); Finish(true) -> EndTalk(); IsPlaying=true+SetUILocked(true) -> BeginTalk(); uiManager.faceTransform -> uiManager.FaceTransform; button.m_OnClick -> button.onClick.",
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

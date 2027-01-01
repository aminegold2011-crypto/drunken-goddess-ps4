#!/usr/bin/env python3
"""Build tam22 agent-47 Roslyn evidence for the WRMY/Lobby/HStatus.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths, independently re-scans
the source trees for active and hard markers, recomputes zero-error+zero-marker
counts from the normalized maps, proves per-file delta conservation, checks that
only HStatus.cs differs between the two trees, verifies the four baseline
HStatus.Changed CS0079 diagnostics are unchanged, checks that no parse-error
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
RX_CS0079 = re.compile(r"^(.*?)\((\d+),(\d+)\): error CS0079: (.*?)$")
TARGET = "WRMY/Lobby/HStatus.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12782, 110, 278, 272, 23300)
EXPECTED_TARGET_ERR_DELTA = 67
EXPECTED_TARGET_MK_DELTA = 196
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 276
EXPECTED_CHANGED_CS0079 = [
    "EroUnlocks.cs(516,30): The event 'HStatus.Changed' can only appear on the left hand side of += or -=",
    "EroUnlocks.cs(517,17): The event 'HStatus.Changed' can only appear on the left hand side of += or -=",
    "HStatusPage.cs(162,27): The event 'HStatus.Changed' can only appear on the left hand side of += or -=",
    "HStatusPage.cs(247,27): The event 'HStatus.Changed' can only appear on the left hand side of += or -=",
]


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


def cs0079_lines(log_path: Path):
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = RX_CS0079.match(line)
        if m:
            out.append(f"{Path(m.group(1).replace(chr(92), '/')).name}({m.group(2)},{m.group(3)}): {m.group(4)}")
    return sorted(out)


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
    cs0079_b = cs0079_lines(Path(args.before_log))
    cs0079_a = cs0079_lines(Path(args.after_log))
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
        "cs0079_diagnostics_unchanged": cs0079_b == cs0079_a and len(cs0079_b) == 16,
        "hstatus_changed_cs0079_preserved": all(x in cs0079_a for x in EXPECTED_CHANGED_CS0079),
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
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. In the owner-ledger run, per_file_errors keys carried a 'baseline_w3\\\\' prefix, so matching failed and the scalar counted every zero-marker file, including 4 baseline error files with zero markers (271 + 4 = 275 baseline; 272 + 4 = 276 after one clean override). These fresh compiles use clean tree-relative error keys (absolute csc paths normalized by compile_real.py), so both the raw scalar and the normalized-map strict count read 271 -> 272 (+1 for HStatus.cs).",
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
            "after_tree": "baseline + agent-47 HStatus.cs override (only WRMY/Lobby/HStatus.cs differs; all other 387 sources byte-identical)",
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
        "cs0079_diagnostics": {
            "before_count": len(cs0079_b),
            "after_count": len(cs0079_a),
            "sets_equal": cs0079_b == cs0079_a,
            "hstatus_changed_expected_preserved": all(x in cs0079_a for x in EXPECTED_CHANGED_CS0079),
            "after_hstatus_changed_lines": [x for x in cs0079_a if "HStatus.Changed" in x],
        },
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
    (out / "baseline_HStatus_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-47 - full-tree Roslyn compile evidence (WRMY/Lobby/HStatus.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a47\\work\\tam22\\HStatus.il (162,078 bytes, 6,139 lines)
  ILSpy C# decompile C:\\taming\\ilspy_all\\WRMY.Lobby\\HStatus.cs (52,722 bytes, 1,825 lines)
  raw stripped source C:\\taming\\baseline_wave3\\WRMY\\Lobby\\HStatus.cs (52,550 bytes, 1,826 lines)
  Method RVAs from IL dump comments: .cctor 0x1744f4, add_Changed 0x171284, remove_Changed 0x1713a4,
    get_Player 0x1714c4, Level 0x171550, LevelFor 0x171624, Ensure 0x171728, NotifyChanged 0x171f0c,
    OnMassageTouch 0x171f7c, OnActionContact 0x171fec, PartFromMassage 0x172100, Apply 0x172454,
    Touch 0x172838, IsKissBy 0x17293c, Kiss 0x1729d8, get_Contacts 0x172ba8, get_LifeEvents 0x173358,
    OnNewDay 0x173c1c, ReadCsv 0x174434, SplitList 0x174494

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_w3 = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  run_hstatus = copy of baseline_w3 with only WRMY/Lobby/HStatus.cs replaced by the override
  diff check  = 387 other sources byte-identical (full recursive file hash comparison); differing files = {differing_files}

Commands:
  baseline: python C:\\taming\\compile_real.py --src C:\\taming\\baseline_wave3 --log C:\\dgps4-a47\\work\\tam22\\baseline.log --json C:\\dgps4-a47\\work\\tam22\\baseline.json
  after:    python C:\\taming\\compile_real.py --src C:\\dgps4-a47\\work\\tam22\\run_hstatus --log C:\\dgps4-a47\\work\\tam22\\hstatus_after_final.log --json C:\\dgps4-a47\\work\\tam22\\hstatus_after_final.json  (run from cwd C:\\taming)

Harness output (fresh clean-key compile; raw scalar equals normalized map count):
  before: {{"rc": {doc_b['rc']}, "sources": {doc_b['sources']}, "refs": {doc_b['refs']}, "errors": {doc_b['errors']}, "files_with_errors": {doc_b['files_with_errors']}, "files_zero_error": {doc_b['files_zero_error']}, "files_zero_error_zero_markers": {doc_b['files_zero_error_zero_markers']}}}
  after:  {{"rc": {doc_a['rc']}, "sources": {doc_a['sources']}, "refs": {doc_a['refs']}, "errors": {doc_a['errors']}, "files_with_errors": {doc_a['files_with_errors']}, "files_zero_error": {doc_a['files_zero_error']}, "files_zero_error_zero_markers": {doc_a['files_zero_error_zero_markers']}}}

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
  CS0079 diagnostics (event access outside owner type): before={len(cs0079_b)} after={len(cs0079_a)} sets_equal={cs0079_b == cs0079_a}
  HStatus.Changed CS0079 preserved at EroUnlocks.cs 516/30, 517/17 and HStatusPage.cs 162/27, 247/27: {all(x in cs0079_a for x in EXPECTED_CHANGED_CS0079)}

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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_HStatus_errors.txt"]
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
        "slice": "WRMY/Lobby/HStatus.cs (full-file clean override; 67 -> 0 errors, 196 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump C:\\dgps4-a47\\work\\tam22\\HStatus.il (162,078 bytes, 6,139 lines)",
                "ILSpy 11.3.0.10298 C# decompile C:\\taming\\ilspy_all\\WRMY.Lobby\\HStatus.cs (52,722 bytes, 1,825 lines)",
                "raw stripped source C:\\taming\\baseline_wave3\\WRMY\\Lobby\\HStatus.cs (52,550 bytes, 1,826 lines) for field/method signatures and custom attributes",
            ],
            "methods": {
                ".cctor": "0x1744f4",
                "add_Changed": "0x171284",
                "remove_Changed": "0x1713a4",
                "get_Player": "0x1714c4",
                "Level": "0x171550",
                "LevelFor": "0x171624",
                "Ensure": "0x171728",
                "NotifyChanged": "0x171f0c",
                "OnMassageTouch": "0x171f7c",
                "OnActionContact": "0x171fec",
                "PartFromMassage": "0x172100",
                "Apply": "0x172454",
                "Touch": "0x172838",
                "IsKissBy": "0x17293c",
                "Kiss": "0x1729d8",
                "get_Contacts": "0x172ba8",
                "get_LifeEvents": "0x173358",
                "OnNewDay": "0x173c1c",
                "ReadCsv": "0x174434",
                "SplitList": "0x174494",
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
        "cs0079_diagnostics": verification["cs0079_diagnostics"],
        "il_recovered": [
            "Constants/fields: MaxLevel=4, PublicParts=3, Hand=0..Foot=7, LevelAffection={0f,10f,20f,30f}, PartKeys={\"hand\",\"shoulder\",\"back\",\"chest\",\"thigh\",\"butt\",\"pussy\",\"foot\"}, MassageWhat=\"massage\"; private static Action m_Changed ([CompilerGenerated] backing field for Changed), _contacts, _lifeEvents; nested Contact{parts,lips,tongue,by}, LifeEvent{id,parts,perYear,min,max}",
            "Changed (add 0x171284 / remove 0x1713a4): field-like event compiler pattern over Interlocked.CompareExchange with Delegate.Combine/Remove loops and reference-equality retry; restored as explicit [CompilerGenerated] accessors over m_Changed",
            "get_Player 0x1714c4: DataManager.instance == null ? null : DataManager.instance.nowPlayer",
            "get_Contacts 0x172ba8: lazy load Resources HStatusContacts via ReadCsv; row[0] key, row[1] semicolon parts (lips/tongue flags, PartKeys index lookup, unknown-part warning), row[2] by default empty; Contact.parts=list.ToArray()",
            "get_LifeEvents 0x173358: lazy load Resources HStatusLifeEvents via ReadCsv; skip rows <3 cols; id=row[0]; parts from row[1] SplitList with PartKeys lookup + unknown warning; perYear=float.TryParse(row[2], Float, InvariantCulture); min=max(1, row[3]) default 1; max=max(min, row[4]) default min",
            "Level 0x171550: p==null -> 1; Ensure; hsSecurity<1 -> 1; >4 -> 4; else hsSecurity. HYPOTHESIS: unresolved @1804EC260 native call gate omitted (returns 4 when non-null)",
            "LevelFor 0x171624: num=1; for i=1..LevelAffection.Length-1 if affection>=LevelAffection[i] num=i+1; return num",
            "Ensure 0x171728: ensure hsTouchCount/Month/Day/What/Year arrays (length != PartKeys.Length -> defaults {62000,154,35,12,41,7,0,23}, {4,6,6,5,6,3,0,5}, {12,10,7,28,3,2,0,30}, {handshake,manager,zipper,stylist,trainer,member,\"\",taping}, year[i]=what[i]==\"massage\"?currentYear:1); hsCumCount/hsCumMl length 4 -> zero-init; hsVersion<1 migration sets version=1, orgasms=1, nippleMasturbationCount=max(2,...), hsSecurity>=1, removes h_status1 from eroUnlocked/eroNoticePending; hsVersion<2 migration sets version=2 and if hsTouchWhat[2] empty && hsTouchMonth[2]==0 sets month=6 day=7 what=zipper",
            "NotifyChanged 0x171f0c: m_Changed?.Invoke()",
            "OnMassageTouch 0x171f7c: Contacts.TryGetValue(pose+\"/\"+key, out c); Apply(PartFromMassage(massagePart), c)",
            "OnActionContact 0x171fec: pairKey non-empty lookup -> Apply(-1,c) return; key empty -> return; key lookup -> Apply(-1,c)",
            "PartFromMassage 0x172100: switch arm->0, shoulder->1, back/waist->2, chest->3, leg->4, butt->5, groin->6, default -1",
            "Apply 0x172454: DataManager.instance/nowPlayer null or (basePart<0 && c==null) -> return; Ensure(nowPlayer); basePart>=0 -> Touch(nowPlayer, basePart, \"massage\", 1); c!=null -> for c.parts[i]!=basePart Touch(nowPlayer, part, \"massage\", 1); if IsKissBy(c.by) lips->Kiss(false,c.by), tongue->Kiss(true,c.by); final m_Changed?.Invoke()",
            "Touch 0x172838: hsTouchCount[i]=clamp via Math.Min(int.MaxValue, (long)count+amount); set month/day/year/what to current values and what",
            "IsKissBy 0x17293c: by==\"lips\" || by==\"tongue\" || by==\"cock\"",
            "Kiss 0x1729d8: shallow (!deep): if hsKissCount<int.MaxValue ++; recent what/year/month/day = by/current; deep: if hsDeepKissCount<=0 || IsNullOrEmpty(hsDeepKissFirstWhat) set first what/year/month/day; if hsDeepKissCount<int.MaxValue ++; set recent what/year/month/day",
            "OnNewDay 0x173c1c: p==null -> return; Ensure; touched=false; foreach LifeEvent in LifeEvents: skip parts.Length==0; if !(Random.value < perYear/365f) skip; amount=Random.Range(min, max+1); foreach part Touch(p, part, lifeEvent.id, amount); Debug.Log(string.Format(\"[HStatus] {0}/{1}: {2} +{3}\", p.currentMonth, p.currentDay, lifeEvent.id, amount)); touched=true; if touched m_Changed?.Invoke()",
            "ReadCsv 0x174434 (iterator <ReadCsv>d__38): Resources.Load<TextAsset>(resource); null -> Debug.LogWarning(\"[HStatus] Missing Resources/\"+resource+\".csv\") yield break; header=true; split '\\n' None; Trim; skip empty/'#'; first non-comment row header skipped; Split(',',None) each cell Trim; yield row if length>0 && row[0] non-empty",
            "SplitList 0x174494 (iterator <SplitList>d__39): split ';' None; Trim; yield non-empty entries",
        ],
        "hypothesis_notes": [
            "Level: lifted IL starts with unresolved Method not found @1804EC260 whose result gates an immediate return 4. Same target appears in raw decompiles of EroUnlocks.IsUnlocked, PCManager, FertilityCycle, FertilityIcon and HStatusPage.Refresh; HYPOTHESIS it is an inactive build/editor unlock-all gate, omitted so shipping hsSecurity clamp 1..4 applies.",
            "get_Player / Apply: lifted IL has duplicated null checks and placeholder NullReferenceException thunks; restored to plain DataManager.instance/nowPlayer guards with identical branch outcomes.",
            "Contacts / LifeEvents: Cpp2IL lost field operand loads; offsets recovered from unmanaged-load notes (array length +0x18, elements +0x20/28/30/38/40; Contact parts/lips/tongue/by; LifeEvent id+0x10, parts+0x18, perYear+0x20, min+0x24, max+0x28). Parsing/defaults match lifted checks.",
            "OnNewDay: boxed string.Format arguments lost their operand loads (il2cpp_value_box unresolved). {2}=lifeEvent.id (+0x10) and {3}=rolled amount are IL-backed; {0}/{1} HYPOTHESIS are p.currentMonth/p.currentDay matching the \"M/D\" prefix. Lifted null branches on lifeEvent/parts are Cpp2IL dereference NRE thunks; only parts.Length==0 is a source-level skip.",
            "Apply: unresolved [1829A6EB7] is the inlined IsKissBy string tests; restored as IsKissBy(c.by) guarding lips/tongue Kiss. Lifted dead text/what local assignments omitted.",
            "Changed: raw field is private static Action Changed ([CompilerGenerated]) with field-like add/remove accessors. Restored as explicit custom accessors over m_Changed so external reads keep baseline CS0079 diagnostics (EroUnlocks 516/517, HStatusPage 162/247).",
            "Touch: lift stored int32 add into int64 local and called Math.Min(int64,int64); HYPOTHESIS source widened before addition ((long)hsTouchCount[i]+amount) to saturate at int.MaxValue rather than wrap.",
            "OnActionContact: pairKey TryGetValue result lost to constant in lift; restored !IsNullOrEmpty(pairKey) && TryGetValue(pairKey, out c) precedence.",
            "PartFromMassage: lifted string-hash switch comparisons restored as switch with the same mapping (back/waist->2, arm->0, shoulder->1, chest->3, leg->4, butt->5, groin->6, default -1).",
            "ReadCsv/SplitList: lifted compiler-generated iterator state machines (<ReadCsv>d__38, <SplitList>d__39) with unresolved calls; reproduced as C# iterators preserving header/comment/Trim/split/non-empty filters.",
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
        "cs0079_equal": cs0079_b == cs0079_a,
        "cs0079_hstatus_changed_preserved": all(x in cs0079_a for x in EXPECTED_CHANGED_CS0079),
    }, indent=1))


if __name__ == "__main__":
    main()

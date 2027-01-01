#!/usr/bin/env python3
"""Build tam22 agent-53 Roslyn evidence for the SpeakerFocus.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from two full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override. This script
normalizes per-file keys to tree-relative posix paths, computes the strict
zero-error+zero-marker count from the normalized maps (recording the raw
compile_real.py scalar separately), independently re-scans the source trees for
active and hard markers, proves per-file delta conservation, checks that only
SpeakerFocus.cs differs between the two trees, checks that no parse-error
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
TARGET = "WRMY/Lobby/SpeakerFocus.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"
HELPER_PREFIX = "taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12742, 110, 278, 272, 23275)
EXPECTED_TARGET_ERR_DELTA = 107
EXPECTED_TARGET_MK_DELTA = 221
OWNER_LEDGER_BASELINE_ZERO0MK = 275
OWNER_LEDGER_AFTER_ZERO0MK = 276
BASELINE_TARGET_SHA256 = "4C6D7A96F3F7B8A44050266B445A80B7DA26798AF33BCAFAC3A19A921E6F6D6C"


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
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. In the owner-ledger wave-3 baseline run, per_file_errors keys carried a 'baseline_w3\\\\' prefix, so matching failed and the scalar counted every zero-marker file, including 4 baseline error files with zero markers (271 + 4 = 275 baseline; 272 + 4 = 276 after one clean override). Both fresh compiles used for this evidence were run with cwd C:\\dgps4-a53 (not an ancestor of the source trees), so csc emitted absolute paths, compile_real.py normalized them to tree-relative keys, and the raw scalar matches the strict normalized-map count 271 -> 272 (+1 for SpeakerFocus.cs).",
    }

    verification = {
        "schema": "tam22-agent-53-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-53",
        "branch": "agent-53/help-tam22",
        "date_utc": "2027-01-01",
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py (rebuilt harness copy from agent-47 C:\\taming\\taming_full.tgz; same script as taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "wave-3 merged 388-source baseline (raw388 + fixtures + tam02/09/10/11/12/13 overrides)",
            "after_tree": "baseline + agent-53 SpeakerFocus.cs override (only WRMY/Lobby/SpeakerFocus.cs differs; all other 387 sources byte-identical)",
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
        f"Baseline compiler errors for {TARGET} from C:\\taming\\work_53\\baseline_clean.log",
        f"total lines: {len(target_lines)}",
        "per code: " + ", ".join(f"{c}={n}" for c, n in sorted(codes_target.items())),
        "",
    ] + target_lines
    (out / "baseline_SpeakerFocus_errors.txt").write_text("\n".join(baseline_errors_txt) + "\n", encoding="utf-8")

    run_txt = f"""tam22 helper agent-53 - full-tree Roslyn compile evidence (WRMY/Lobby/SpeakerFocus.cs)

IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298 IL dump C:\\taming\\SpeakerFocus.il (3,127 lines, 93,668 bytes, sha256 {sha256_file(Path(r'C:\taming\SpeakerFocus.il'))})
  ILSpy C# decompile C:\\taming\\ilspy_all\\WRMY.Lobby\\SpeakerFocus.cs (1,064 lines, 36,318 bytes)
  raw stripped source baseline_wave3\\WRMY\\Lobby\\SpeakerFocus.cs for field/method signatures and custom attributes
    (1,030 lines, 32,960 bytes, sha256 {BASELINE_TARGET_SHA256}; identical to raw388)
  Method RVAs from IL dump comments: SetNudge 0x19af50, SetZoom 0x19b01c, GetZoom 0x19b148,
    Register 0x19b198, OnSceneLoaded 0x19b1f0, OnEnable 0x19b378, OnDisable 0x19b3ac,
    OnSpeaker 0x19b3e0, OnDestroy 0x19b44c, LateUpdate 0x19b55c, Target 0x19be0c,
    PlayerCastFocused 0x19bf78, SpeakerCast 0x19bfc4, GetActor 0x19c0a0, Apply 0x19c87c,
    LoadNames 0x19cb28, .ctor 0x19ce0c, .cctor 0x19ce7c, Actor..ctor 0x22c4e8

Candidate file:
  {override}
  {len(ov_bytes)} bytes, {len(ov_text.splitlines())} lines
  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}
  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}
  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}
  HYPOTHESIS-labelled comment lines: {hypotheses}

Tree construction:
  baseline_wave3    = raw388 + parse_fixtures + tam02/09/10/11/12/13 overrides (388 .cs sources)
  work_53/run       = copy of baseline_wave3 with only WRMY/Lobby/SpeakerFocus.cs replaced by the override
  diff check        = 387 other sources byte-identical (full recursive file hash comparison); differing files = {differing_files}

Commands (run from cwd C:\\dgps4-a53):
  python C:\\taming\\tools\\compile_real.py --src C:\\taming\\baseline_wave3 --log C:\\taming\\work_53\\baseline_clean.log --json C:\\taming\\work_53\\baseline_clean.json
  python C:\\taming\\tools\\compile_real.py --src C:\\taming\\work_53\\run --log C:\\taming\\work_53\\after_clean.log --json C:\\taming\\work_53\\after_clean.json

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

    evidence_files = ["compile_before.json", "compile_after.json", "verification.json", "compile_run.txt", "baseline_SpeakerFocus_errors.txt"]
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
        "slice": "WRMY/Lobby/SpeakerFocus.cs (full-file clean override; 107 -> 0 errors, 221 -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump C:\\taming\\SpeakerFocus.il (3,127 lines, 93,668 bytes, sha256 " + sha256_file(Path(r"C:\taming\SpeakerFocus.il")) + ")",
                "ILSpy 11.3.0.10298 C# decompile C:\\taming\\ilspy_all\\WRMY.Lobby\\SpeakerFocus.cs (1,064 lines, 36,318 bytes)",
                "raw stripped source C:\\taming\\baseline_wave3\\WRMY\\Lobby\\SpeakerFocus.cs for field/method signatures and custom attributes (1,030 lines, 32,960 bytes, sha256 " + BASELINE_TARGET_SHA256 + "; identical to raw388)",
            ],
            "methods": {
                "SetNudge": "0x19af50",
                "SetZoom": "0x19b01c",
                "GetZoom": "0x19b148",
                "Register": "0x19b198",
                "OnSceneLoaded": "0x19b1f0",
                "OnEnable": "0x19b378",
                "OnDisable": "0x19b3ac",
                "OnSpeaker": "0x19b3e0",
                "OnDestroy": "0x19b44c",
                "LateUpdate": "0x19b55c",
                "Target": "0x19be0c",
                "PlayerCastFocused": "0x19bf78",
                "SpeakerCast": "0x19bfc4",
                "GetActor": "0x19c0a0",
                "Apply": "0x19c87c",
                "LoadNames": "0x19cb28",
                ".ctor": "0x19ce0c",
                ".cctor": "0x19ce7c",
                "Actor..ctor": "0x22c4e8",
            },
        },
        "compiler": {
            "harness": "C:\\taming\\tools\\compile_real.py (rebuilt harness copy from agent-47 C:\\taming\\taming_full.tgz; same script as taming/tam13/tools/compile_real.py)",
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
            "Fields/attributes: private Actor { rect, baseScale, basePos, bottomY, topY, graphics, baseColors, focus=1f, wasActive, stageOffset, stageScale=1f }; useFocus=true, static Suspended, [Tooltip(\"Brightness of characters who are not speaking (1 = unchanged)\")][Range(0f,1f)] dimBrightness=0.6f, [Tooltip(\"Scale of characters who are not speaking\")] dimScale=0.97f, [Tooltip(\"Extra vertical move of characters who are not speaking (canvas units, minus = down)\")] dimOffsetY, [Tooltip(\"Seconds for the change\")] duration=0.2f, [Tooltip(\"Cast name of the player (on \\\"me\\\" lines everyone else steps back)\")] playerCast=\"Player\", private const string NamesFile=\"Localization/SpeakerNames\", private readonly Dictionary<Transform,Actor> _actors, private static readonly Dictionary<Transform,Vector2> Nudges, private static readonly Dictionary<Transform,float> Zooms, private Dictionary<string,string> _nameToCast, private string _speaker; Actor..ctor sets focus=1f and stageScale=1f; .ctor sets useFocus=true, dimBrightness=0.6f, dimScale=0.97f, duration=0.2f, playerCast=\"Player\", new Dictionary _actors, calls MonoBehaviour..ctor; .cctor creates Nudges and Zooms dictionaries",
            "SetNudge(Transform character, Vector2 offset): lifted Vector2 sqrMagnitude (Vector2.zero subtraction + x*x+y*y) compared with ldc.r4 9.9999994E-11f; if sqrMagnitude < 1E-10f Nudges.Remove(character) else Nudges[character]=offset",
            "SetZoom(Transform character, float zoom): inlined Mathf.Approximately(zoom, 1f) (|1-zoom| vs Max(Max(zoom,1f)*1e-6f, Mathf.Epsilon*8f)); if approx equal Zooms.Remove(character) else Zooms[character]=zoom",
            "GetZoom(Transform character): Zooms.TryGetValue(character, out zoom) ? zoom : 1f",
            "Register([RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]): UnityAction<Scene,LoadSceneMode> handler = OnSceneLoaded; SceneManager.sceneLoaded -= handler; SceneManager.sceneLoaded += OnSceneLoaded (two delegate constructions in lifted IL)",
            "OnSceneLoaded(Scene scene, LoadSceneMode mode): Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None); for each array[i]: if (!(name == \"StandingCG\")) continue; gameObject=...; scene2=gameObject.scene; if (!(scene2 == scene)) continue (missing helper @181B8AB00 = Scene.op_Equality); if (rt.GetComponent<SpeakerFocus>() == null) rt.gameObject.AddComponent<SpeakerFocus>()",
            "OnEnable: DialogueManager.SpeakerChanged += OnSpeaker; OnDisable: DialogueManager.SpeakerChanged -= OnSpeaker",
            "OnSpeaker(string speaker): _speaker = speaker; if (speaker == null) { Suspended = false; Zooms.Clear(); }",
            "OnDestroy: foreach (Actor actor in _actors.Values) { actor.stageOffset = Vector2.zero; actor.stageScale = 1f; Apply(actor, 1f); }",
            "LateUpdate: step = duration > 0f ? Time.unscaledDeltaTime/duration : 1f; foreach (Transform child in base.transform) { Actor actor = GetActor(child); if (actor == null) continue; target = (useFocus && !Suspended) ? Target(child.name) : 1f; go = child.gameObject; active = go.activeInHierarchy; if (active && actor.wasActive) target = Mathf.MoveTowards(actor.focus, target, step); actor.focus = target; actor.wasActive = active; if (ChatStage.Active || ChatStage.Preview) { if (ChatStage.TryGet(child.name, out ChatStageCast layout)) { actor.stageOffset = layout.offset; actor.stageScale = layout.scale > 0f ? layout.scale : 1f; Apply(actor, actor.focus); continue; } } if (!active || ChatStage.Active || ChatStage.Preview) { actor.stageOffset = Vector2.zero; actor.stageScale = 1f; } Apply(actor, actor.focus); } (missing @1804CDF20 twice = ChatStage.Active getter; Preview read as ldsfld; Transform.GetEnumerator = non-generic foreach)",
            "Target(string cast): if (_speaker == null) return 1f; if (_speaker.Length == 0) return 0f; if (_nameToCast == null) LoadNames(); if (_nameToCast.TryGetValue(_speaker.Trim(), out value) && value != null) { castName = (value == playerCast) ? playerCast : value; if (cast.StartsWith(castName, StringComparison.OrdinalIgnoreCase)) return 1f; } return 0f",
            "PlayerCastFocused(string cast) (private, uncalled in class): cast.StartsWith(playerCast, StringComparison.OrdinalIgnoreCase) ? 1f : 0f",
            "SpeakerCast(string speaker) (private, uncalled in class): if (_nameToCast == null) LoadNames(); if (speaker == null) return null; key = speaker.Trim(); if (_nameToCast != null && _nameToCast.TryGetValue(key, out value)) return value; return null (lifted NullReferenceException returns at null sites are Cpp2IL artifacts)",
            "GetActor(Transform child): if (_actors.TryGetValue(child, out actor)) { for i over actor.graphics: if (graphics[i] == null) { Apply(actor, 1f); _actors.Remove(child); actor = null; break; } if (actor != null) return actor; } rect = child as RectTransform; if (rect == null) return null; actor = new Actor { rect, baseScale=rect.localScale, basePos=rect.anchoredPosition, graphics=child.GetComponentsInChildren<Graphic>(true) }; baseColors = new Color[graphics.Length]; for i: baseColors[i]=graphics[i].color; corners=new Vector3[4]; hasBounds=false; for i over graphics: graphics[i].rectTransform.GetWorldCorners(corners); for j 0..3: local=rect.InverseTransformPoint(corners[j]); if (!hasBounds) { bottomY=topY=local.y; hasBounds=true; } else if (local.y < bottomY) bottomY=local.y; else if (local.y > topY) topY=local.y; _actors[child]=actor; return actor",
            "Apply(Actor a, float focus) (structure only; see HYPOTHESIS): clamp 0..1 focus; loop a.graphics: if graphics[i] != null set graphics[i].color from baseColors[i] and focus; if (a.rect != null) { Zooms.TryGetValue(a.rect, out float); set a.rect.localScale from a.baseScale; read a.rect.rect; Nudges.TryGetValue(a.rect, out Vector2); clamp 0..1 focus; set a.rect.anchoredPosition }",
            "LoadNames: _nameToCast = new Dictionary<string,string>(); TextAsset ta = Resources.Load<TextAsset>(\"Localization/SpeakerNames\"); if (ta == null) { Debug.LogWarning(\"[SpeakerFocus] Resources/Localization/SpeakerNames.csv not found\"); return; } lines = ta.text.Split('\\n', StringSplitOptions.None); for i=1..lines.Length-1 { columns = lines[i].Replace(\"\\r\",\"\").Split(',', StringSplitOptions.None); if (columns.Length < 2) continue; cast=columns[0].Trim(); if (cast.Length == 0) continue; for c=1..columns.Length-1 { aliases=columns[c].Split('|', StringSplitOptions.None); for a=0..aliases.Length-1 { alias=aliases[a].Trim(); if (alias.Length > 0) _nameToCast[alias]=cast; } } }",
        ],
        "hypothesis_notes": [
            "Apply arithmetic (HYPOTHESIS): Cpp2IL's native lift dropped every float/vector arithmetic instruction inside Apply. Preserved in the lifted IL: method skeleton; the three inlined Mathf.Clamp01 0..1 bounds tests on focus; field accesses graphics/baseColors/rect/baseScale/basePos/stageOffset/stageScale; Zooms.TryGetValue and Nudges.TryGetValue lookups; the a.rect.rect read; and the setters Graphic.color, localScale, anchoredPosition. The Color/Vector3/Vector2 operands are read from stack slots/locals that are never written (default placeholders), so the formulas cannot be recovered from the lifted IL alone. Reconstructed from the serialized field tooltips and field names, and labelled HYPOTHESIS in the source header: (1) brightness = Mathf.Lerp(dimBrightness, 1f, focus) multiplied into rgb with alpha unchanged; (2) localScale = baseScale * (Mathf.Lerp(dimScale, 1f, focus) * zoom * stageScale) with zoom = Zooms value or 1f; (3) anchoredPosition = basePos + stageOffset + nudge * focus with y += Mathf.Lerp(dimOffsetY, 0f, focus), nudge = Nudges value or Vector2.zero. The a.rect.rect read had its only use lost in lifting and is not reconstructed. The three clamp sites line up one-to-one with the three Lerp calls.",
            "Apply alternative formulas cannot be excluded without the original native library/asset behavior capture: e.g. Color.Lerp toward a dimmed color vs rgb multiply, nudge weighting (focus vs unweighted), zoom/stageScale multiplication order, or a rect-height/pivot term from the lost a.rect.rect use. They are documented as HYPOTHESIS rather than claimed as exact.",
            "SetNudge arithmetic is recovered from IL: lifted sqrMagnitude compare uses 9.9999994E-11f (1E-10f); reproduced as offset.sqrMagnitude < 1E-10f -> Nudges.Remove(character), else set entry.",
            "SetZoom is recovered from IL as inlined Mathf.Approximately(zoom, 1f); reproduced with Mathf.Approximately.",
            "Register: IL shows two delegate constructions and a remove/add pair; reproduced as handler local for -= and += OnSceneLoaded.",
            "OnSceneLoaded: missing helper @181B8AB00 is Scene.op_Equality(scene2, scene); reproduced as !(scene2 == scene) continue.",
            "LateUpdate: two missing calls @1804CDF20 are ChatStage.Active getter (same target referenced in both guard sites); Preview is a static field. Reproduced as ChatStage.Active || ChatStage.Preview.",
            "Target preserves the lifted (value == playerCast) ? playerCast : value ternary verbatim.",
            "SpeakerCast: lifted NullReferenceException returns at null-speaker/null-dictionary sites are Cpp2IL dereference artifacts; reproduced as return null. PlayerCastFocused and SpeakerCast are private and uncalled inside SpeakerFocus but present in IL, so retained for fidelity.",
            "GetActor: min/max bottomY/topY stores were replaced by 'Unmanaged memory load' placeholders in the lifted IL; reproduced as the y-range update. A stale actor with a null graphic entry runs Apply(actor, 1f), removes child from _actors, and rebuilds the Actor from the child (lifted control flow falls through to the creation path).",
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

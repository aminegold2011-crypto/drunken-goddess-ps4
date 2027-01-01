#!/usr/bin/env python3
"""Build tam22 agent-43 Roslyn evidence for the MRouteMassage.cs clean override.

Inputs are the raw compile_real.py JSON/log outputs from full-tree 388-source
compiles on the wave-3 merged baseline and on baseline+override, plus the two
source trees. Normalizes per-file keys to tree-relative posix paths, re-scans
the trees for active/hard markers, proves per-file delta conservation, checks
determinism across two independent after-tree compiles, and writes the
committed evidence files.
"""
import argparse, collections, hashlib, json, re
from pathlib import Path

ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
RX_DIAG = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
TARGET = "MRouteMassage.cs"
REPO_PREFIX = "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_errors(raw_errors, marker_keys, tree_name):
    marker_set = set(marker_keys)
    out = {}
    unresolved = []
    for k, v in raw_errors.items():
        rel = k.replace("\\", "/")
        if rel not in marker_set:
            parts = rel.split("/")
            if parts and parts[0] == tree_name:
                rel = "/".join(parts[1:])
            elif tree_name in parts:
                rel = "/".join(parts[parts.index(tree_name) + 1:])
        if rel not in marker_set:
            unresolved.append(k)
        else:
            out[rel] = out.get(rel, 0) + v
    if unresolved:
        raise SystemExit(f"unresolved error keys: {unresolved[:5]}")
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def scan_tree(tree: Path):
    active, hard = {}, {}
    for p in sorted(tree.rglob("*.cs")):
        rel = p.relative_to(tree).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        active[rel] = sum(txt.count(m) for m in ACTIVE_MARKERS)
        h = {m: txt.count(m) for m in HARD_MARKERS if txt.count(m)}
        if h:
            hard[rel] = h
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
    return dict(sorted(codes.items())), lines


def build_compile_doc(raw, tree_name, normal_errors, active, hard):
    errors = sum(normal_errors.values())
    markers = {k: active[k] for k in sorted(active)}
    hard_per_file = {k: sum(v.values()) for k, v in sorted(hard.items())}
    files_with_errors = len(normal_errors)
    zero_error = raw["sources"] - files_with_errors
    zero_both = sum(1 for k in markers if normal_errors.get(k, 0) == 0 and markers[k] == 0)
    return {
        "schema": "tam22-agent-43-compile/1",
        "tree_label": tree_name,
        "rc": raw["rc"],
        "sources": raw["sources"],
        "refs": raw["refs"],
        "errors": errors,
        "files_with_errors": files_with_errors,
        "files_zero_error": zero_error,
        "files_zero_error_zero_markers": zero_both,
        "markers_total": sum(markers.values()),
        "hard_markers_total": sum(hard_per_file.values()),
        "hard_marker_files": sorted(hard_per_file),
        "per_code": raw["per_code"],
        "per_file_errors": normal_errors,
        "per_file_markers": markers,
        "per_file_hard_markers": hard_per_file,
    }


def tree_diff(before_tree: Path, after_tree: Path):
    b = {p.relative_to(before_tree).as_posix(): sha256_file(p) for p in before_tree.rglob("*.cs")}
    a = {p.relative_to(after_tree).as_posix(): sha256_file(p) for p in after_tree.rglob("*.cs")}
    diffs = sorted(set(b) | set(a))
    return [f for f in diffs if b.get(f) != a.get(f)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--after-json-rerun", required=True)
    ap.add_argument("--before-log", required=True)
    ap.add_argument("--after-log", required=True)
    ap.add_argument("--after-log-rerun", required=True)
    ap.add_argument("--before-tree", required=True)
    ap.add_argument("--after-tree", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    before_tree, after_tree = Path(args.before_tree), Path(args.after_tree)
    raw_b = json.loads(Path(args.before_json).read_text(encoding="utf-8"))
    raw_a = json.loads(Path(args.after_json).read_text(encoding="utf-8"))
    raw_a2 = json.loads(Path(args.after_json_rerun).read_text(encoding="utf-8"))

    active_b, hard_b = scan_tree(before_tree)
    active_a, hard_a = scan_tree(after_tree)
    nb = normalize_errors(raw_b["per_file_errors"], raw_b["per_file_markers"], "baseline_w3")
    na = normalize_errors(raw_a["per_file_errors"], raw_a["per_file_markers"], "tree_after")
    na2 = normalize_errors(raw_a2["per_file_errors"], raw_a2["per_file_markers"], "tree_after")

    before_doc = build_compile_doc(raw_b, "baseline_w3 (wave-3 merged 388-source baseline)", nb, active_b, hard_b)
    after_doc = build_compile_doc(raw_a, "baseline_w3 + agent-43 MRouteMassage.cs override", na, active_a, hard_a)

    (out / "compile_before.json").write_text(json.dumps(before_doc, indent=1) + "\n", encoding="utf-8")
    (out / "compile_after.json").write_text(json.dumps(after_doc, indent=1) + "\n", encoding="utf-8")

    target_b_codes, target_b_lines = parse_log_for_target(Path(args.before_log))
    _, target_a_lines = parse_log_for_target(Path(args.after_log))
    (out / "baseline_MRouteMassage_errors.txt").write_text("\n".join(target_b_lines) + "\n", encoding="utf-8")

    override_path = Path(args.override)
    ov_txt = override_path.read_text(encoding="utf-8", errors="replace")
    ov_bytes = override_path.stat().st_size
    ov_lines = len(ov_txt.splitlines())
    ov_sha = sha256_file(override_path)
    ov_active = {m: ov_txt.count(m) for m in ACTIVE_MARKERS}
    ov_hard = {m: ov_txt.count(m) for m in HARD_MARKERS}
    ov_hyp = ov_txt.count("HYPOTHESIS")

    per_code_delta = {}
    for c in sorted(set(before_doc["per_code"]) | set(after_doc["per_code"])):
        d = after_doc["per_code"].get(c, 0) - before_doc["per_code"].get(c, 0)
        if d:
            per_code_delta[c] = d
    expected_code_delta = {c: -n for c, n in target_b_codes.items()}

    errors_delta = after_doc["errors"] - before_doc["errors"]
    markers_delta = after_doc["markers_total"] - before_doc["markers_total"]
    zero_err_delta = after_doc["files_zero_error"] - before_doc["files_zero_error"]
    zero_both_delta = after_doc["files_zero_error_zero_markers"] - before_doc["files_zero_error_zero_markers"]

    error_changes, marker_changes = [], []
    for f in sorted(set(nb) | set(na)):
        be, ae = nb.get(f, 0), na.get(f, 0)
        if be != ae:
            error_changes.append({"file": f, "before": be, "after": ae, "delta": ae - be})
    for f in sorted(set(active_b) | set(active_a)):
        bm, am = active_b.get(f, 0), active_a.get(f, 0)
        if bm != am:
            marker_changes.append({"file": f, "before": bm, "after": am, "delta": am - bm})
    reg_errors = [x for x in error_changes if x["delta"] > 0]
    reg_markers = [x for x in marker_changes if x["delta"] > 0]
    other_error_changes = [x for x in error_changes if x["file"] != TARGET]
    other_marker_changes = [x for x in marker_changes if x["file"] != TARGET]

    diff_files = tree_diff(before_tree, after_tree)
    determinism = {
        "after_rerun_json_equal": (raw_a == raw_a2),
        "after_rerun_normalized_errors_equal": (na == na2),
        "after_rerun_per_file_markers_equal": (raw_a["per_file_markers"] == raw_a2["per_file_markers"]),
        "after_rerun_per_code_equal": (raw_a["per_code"] == raw_a2["per_code"]),
        "after_rerun_summary_equal": all(raw_a[k] == raw_a2[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers")),
        "log_error_line_multiset_equal": (
            sorted(l for l in Path(args.after_log).read_text(encoding="utf-8", errors="replace").splitlines() if ": error CS" in l)
            == sorted(l for l in Path(args.after_log_rerun).read_text(encoding="utf-8", errors="replace").splitlines() if ": error CS" in l)
        ),
        "note": "csc emits the same error lines in a different order across runs; counts/JSON tallies are stable",
    }

    checks = {
        "before_totals_match_expected_baseline": (
            before_doc["errors"] == 12849 and before_doc["files_with_errors"] == 111
            and before_doc["files_zero_error"] == 277 and before_doc["markers_total"] == 23496
        ),
        "after_totals_match_expected": (
            after_doc["errors"] == 12765 and after_doc["files_with_errors"] == 110
            and after_doc["files_zero_error"] == 278 and after_doc["markers_total"] == 23301
        ),
        "error_delta_conserved": (errors_delta == -84 and len(error_changes) == 1),
        "marker_delta_conserved": (markers_delta == -195 and len(marker_changes) == 1),
        "per_code_delta_matches_target_before_log": (per_code_delta == expected_code_delta),
        "zero_error_file_delta_conserved": (zero_err_delta == 1),
        "zero_error_zero_marker_delta_conserved": (zero_both_delta == 1),
        "no_error_regressions_in_any_file": (len(reg_errors) == 0),
        "no_marker_regressions_in_any_file": (len(reg_markers) == 0),
        "no_other_file_errors_changed": (len(other_error_changes) == 0),
        "no_other_file_markers_changed": (len(other_marker_changes) == 0),
        "only_target_file_differs_between_trees": (diff_files == [TARGET]),
        "target_zero_errors": (na.get(TARGET, 0) == 0 and len(target_a_lines) == 0),
        "target_zero_active_markers": (active_a.get(TARGET, 0) == 0),
        "override_no_active_marker_text": all(v == 0 for v in ov_active.values()),
        "override_no_hard_marker_text": all(v == 0 for v in ov_hard.values()),
        "baseline_tree_hard_markers_zero": (before_doc["hard_markers_total"] == 0),
        "after_tree_hard_markers_zero": (after_doc["hard_markers_total"] == 0),
        "sources_388_both": (before_doc["sources"] == 388 and after_doc["sources"] == 388),
        "refs_271_both": (before_doc["refs"] == 271 and after_doc["refs"] == 271),
        "determinism_after_rerun": all(v for k, v in determinism.items() if k != "note"),
    }

    verification = {
        "schema": "tam22-agent-43-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-43",
        "branch": "agent-43/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- -nowarn:CS0436,CS0618,CS0649,CS0169,CS0414,CS0219,CS0162,CS0168,CS1998,CS0108,CS0109,CS0114,CS0660,CS0661,CS0472,CS0252,CS0253,CS1701,CS1702",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": sha256_file(Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")),
            "baseline_tree": "C:\\taming\\baseline_wave3 (wave-3 merged 388-source baseline)",
            "after_tree": "C:\\dgps4-a43\\work\\tam22\\tree_after (baseline + agent-43 MRouteMassage.cs override; only MRouteMassage.cs differs; all other 387 sources byte-identical)",
            "key_normalization": "both compiles were run with cwd C:\\taming and absolute --src paths, so compile_real.py emitted clean tree-relative posix keys; normalized totals recomputed directly from per_file_errors/per_file_markers",
            "baseline_ledger_note": "the owner ledger lists baseline zero-error+zero-marker as 275; the normalized wave-3 compile on this VM yields 271 before / 272 after. The 4-file offset is the previously documented csc relative-key prefix artifact (some files counted as zero-error while their error keys carried a tree prefix); both sides of this evidence use the same normalized key set.",
        },
        "before": {k: before_doc[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "before_per_code_top": before_doc["per_code"],
        "before_target": {
            "file": TARGET,
            "errors": nb.get(TARGET, 0),
            "active_markers": active_b.get(TARGET, 0),
            "error_codes": target_b_codes,
            "log_lines": len(target_b_lines),
        },
        "after": {k: after_doc[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers", "markers_total", "hard_markers_total", "hard_marker_files")},
        "after_per_code_top": after_doc["per_code"],
        "after_target": {
            "file": TARGET,
            "errors": na.get(TARGET, 0),
            "active_markers": active_a.get(TARGET, 0),
            "hard_markers": 0,
            "log_lines": len(target_a_lines),
        },
        "delta": {
            "errors": errors_delta,
            "files_with_errors": after_doc["files_with_errors"] - before_doc["files_with_errors"],
            "files_zero_error": zero_err_delta,
            "files_zero_error_zero_markers": zero_both_delta,
            "markers": markers_delta,
            "hard_markers": after_doc["hard_markers_total"] - before_doc["hard_markers_total"],
            "target_errors": -nb.get(TARGET, 0),
            "target_markers": -active_b.get(TARGET, 0),
        },
        "per_code_delta": per_code_delta,
        "per_code_delta_matches_target_before_codes": per_code_delta == expected_code_delta,
        "error_decreases": error_changes,
        "marker_decreases": marker_changes,
        "regressions": {"per_file_errors": reg_errors, "per_file_markers": reg_markers},
        "tree_diff_files": diff_files,
        "determinism": determinism,
        "conservation": {"all_files_checked": len(active_a), "checks": checks, "all_ok": all(checks.values())},
        "override": {
            "repo_path": REPO_PREFIX + TARGET,
            "bytes": ov_bytes,
            "lines": ov_lines,
            "sha256": ov_sha,
            "hypothesis_labels": ov_hyp,
            "active_marker_scan": ov_active,
            "hard_marker_scan": {k: v for k, v in ov_hard.items() if v},
        },
    }
    (out / "verification.json").write_text(json.dumps(verification, indent=1) + "\n", encoding="utf-8")

    manifest = {
        "task": "tam22",
        "helper": "agent-43",
        "role": "helper",
        "branch": "agent-43/help-tam22",
        "round": 3,
        "date_utc": "2027-01-01",
        "slice": f"{TARGET} (full-file clean override; {nb.get(TARGET, 0)} -> 0 errors, {active_b.get(TARGET, 0)} -> 0 active markers)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": 3726848,
            "sha256": "7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9",
            "tools": [
                "ilspycmd lifted-IL dump of MRouteMassage.cs (C:\\dgps4-a43\\work\\tam22\\il\\MRouteMassage.il.txt, 133,737 B)",
                "ILSpy 11.3.0.10298 C# decompile (C:\\taming\\ilspy_all\\MRouteMassage.cs, 49,546 B, 1,457 lines)",
                "raw stripped source baseline_w3\\MRouteMassage.cs for field/method signatures, headers and attributes",
            ],
            "methods": {
                "MRouteMassage+<>c__DisplayClass47_1..ctor": "0x1c6814",
                "MRouteMassage+<>c__DisplayClass47_1.PlaySequence b__0": "0x1c683c",
                "MRouteMassage+<>c__DisplayClass47_1.PlaySequence b__1": "0x1c68c8",
                "MRouteMassage+<PlaySequence>d__47..ctor": "0x1c68e0",
                "MRouteMassage+<PlaySequence>d__47.Dispose": "0x276f",
                "MRouteMassage+<PlaySequence>d__47.MoveNext": "0x1c6900",
                "MRouteMassage+<PlaySequence>d__47.IEnumerator<object>.get_Current": "0x1c715c",
                "MRouteMassage+<PlaySequence>d__47.IEnumerator.Reset": "0x1c7170",
                "MRouteMassage+<PlaySequence>d__47.IEnumerator.get_Current": "0x1c71c0",
                "MRouteMassage+<RebelRoutine>d__51..ctor": "0x1c71d4",
                "MRouteMassage+<RebelRoutine>d__51.Dispose": "0x2771",
                "MRouteMassage+<RebelRoutine>d__51.MoveNext": "0x1c71f4",
                "MRouteMassage+<RebelRoutine>d__51.IEnumerator<object>.get_Current": "0x1c7e44",
                "MRouteMassage+<RebelRoutine>d__51.IEnumerator.Reset": "0x1c7e58",
                "MRouteMassage+<RebelRoutine>d__51.IEnumerator.get_Current": "0x1c7ea8",
                "get_Instance": "0x667e8",
                "set_Instance": "0x66800",
                "get_IsOn": "0x6681c",
                "get_State": "0x668a0",
                "Awake": "0x668f0",
                "OnDestroy": "0x66908",
                "ResolveOn": "0x6695c",
                "Start": "0x66b44",
                "PlaySequence": "0x66bb0",
                "ActionZones": "0x66c14",
                "ApplyAction": "0x6712c",
                "AddMGauge": "0x6776c",
                "AddMGauge b__50_0": "0x67b68",
                "RebelRoutine": "0x67960",
                "MRouteMassage..ctor": "0x679b0",
            },
        },
        "compiler": {
            "harness": "C:\\taming\\tools\\compile_real.py",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
        },
        "baseline": {k: before_doc[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers", "markers_total", "hard_markers_total")},
        "baseline_target": {
            "errors": nb.get(TARGET, 0),
            "active_markers": active_b.get(TARGET, 0),
            "error_codes": target_b_codes,
            "baseline_file_sha256": sha256_file(before_tree / TARGET),
            "baseline_file_bytes": (before_tree / TARGET).stat().st_size,
            "baseline_file_lines": len((before_tree / TARGET).read_text(encoding="utf-8", errors="replace").splitlines()),
        },
        "after": {k: after_doc[k] for k in (
            "rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error",
            "files_zero_error_zero_markers", "markers_total", "hard_markers_total")},
        "after_target": {"errors": na.get(TARGET, 0), "active_markers": active_a.get(TARGET, 0)},
        "delta": verification["delta"],
        "override": verification["override"],
        "hypotheses": [
            ".ctor Vector2 defaults: paired 32-bit float immediates restored as (720,48), (0.3,0.08), (0.08,0.3), (0.15,0.4), (0.3,0.7) plus Vector2.zero barOffset; component order follows field tooltips.",
            ".ctor Color defaults: six packed 4-byte constants restored as Color32(r,g,b,a) in field declaration order (barColor dark, limitZoneColor blue, mZoneColor pink, weakColor grey, properColor green, harshColor red); the weak/proper/harsh palette is semantically unambiguous.",
            "Lerp restoration: lifted `(0 - field) * t + field` expressions restored as Mathf.Lerp(field.x, field.y, t) in ActionZones (limitZoneWidth, mZoneWidth) and RebelRoutine (properWidth, harshShare).",
            "MTimingBar.Run 4th argument: uninitialized float locals in PlaySequence and RebelRoutine restored as needleSpeedVariance (serialized 0.25f, otherwise stored and never loaded; matches MTimingBar.Run default).",
            "MTimingBar.Create(barSize, barOffset, barColor): lost Vector2/Color args restored from the serialized fields (Color local survived pointing at barColor).",
            "PlayActionSequence 4th argument: uninitialized bool local -> default allowFastForward=false (argument omitted).",
            "DisplayClass47_1.PlaySequence callback: lost indirect delegate call restored as onActionStarted?.Invoke(index, duration), using captured per-iteration index (set but otherwise unread) and matching sibling SRouteMassage null-checked onStarted; then surviving `if (info != null) ApplyAction(info, hit, duration)`.",
            "ApplyAction: lost State.limit store after clamp restored before the log (`State.limit = Mathf.Clamp(State.limit + delta, 0f, 100f)`); lost boxed log args restored from format placeholders as info.level and delta.",
            "AddMGauge: AnimateLevelGauge lost duration/onLevelUp locals restored as the method duration parameter and `() => { if (uiManager != null) uiManager.UpdateSM(); }` (the lambda body survives at 0x67b68).",
            "ResolveOn: Cpp2IL null-check artifacts removed; logic uses MassageModeUI.Instance.CurrentMode == Mode.MRoute when available, else DataManager.instance.nowPlayer.smChoice == 2 when available, else false.",
            "Iterators/lambdas: PlaySequence and RebelRoutine written as ordinary C# iterators and closures so the compiler emits its own nested state-machine/display types instead of preserving the lifted compiler-generated nested types; no external file references those nested types.",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

    run_txt = [
        "agent-43 / tam22 / MRouteMassage.cs Roslyn verification (2027-01-01)",
        "",
        "Commands (cwd C:\\taming):",
        "  python C:\\taming\\tools\\compile_real.py --src C:\\taming\\baseline_wave3 --log ...\\base_w3.log --json ...\\base_w3.json",
        "  python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a43\\work\\tam22\\tree_after --log ...\\after2.log --json ...\\after2.json",
        "  python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a43\\work\\tam22\\tree_after --log ...\\after3.log --json ...\\after3.json",
        "",
        "Baseline stdout:",
        f'  {{"rc": {raw_b["rc"]}, "sources": {raw_b["sources"]}, "refs": {raw_b["refs"]}, "errors": {raw_b["errors"]}, "files_with_errors": {raw_b["files_with_errors"]}, "files_zero_error": {raw_b["files_zero_error"]}, "files_zero_error_zero_markers": {raw_b["files_zero_error_zero_markers"]}}}',
        "",
        "After stdout (run 1 == run 2):",
        f'  {{"rc": {raw_a["rc"]}, "sources": {raw_a["sources"]}, "refs": {raw_a["refs"]}, "errors": {raw_a["errors"]}, "files_with_errors": {raw_a["files_with_errors"]}, "files_zero_error": {raw_a["files_zero_error"]}, "files_zero_error_zero_markers": {raw_a["files_zero_error_zero_markers"]}}}',
        "",
        f"After JSON identical across runs: {raw_a == raw_a2}",
        f"After error-line multiset identical across runs: {determinism['log_error_line_multiset_equal']} (line order differs; same per-file/per-code tallies)",
        f"Target MRouteMassage.cs: errors {nb.get(TARGET, 0)} -> {na.get(TARGET, 0)}, active markers {active_b.get(TARGET, 0)} -> {active_a.get(TARGET, 0)}",
        f"Error changes: {json.dumps(error_changes)}",
        f"Marker changes: {json.dumps(marker_changes)}",
        f"Per-code delta: {json.dumps(per_code_delta)}",
        f"Tree diff files: {json.dumps(diff_files)}",
        f"Conservation checks: {sum(1 for v in checks.values() if v)}/{len(checks)} pass; all_ok={all(checks.values())}",
        f"Override sha256: {ov_sha} ({ov_bytes} bytes, {ov_lines} lines, {ov_hyp} HYPOTHESIS occurrences)",
    ]
    (out / "compile_run.txt").write_text("\n".join(run_txt) + "\n", encoding="utf-8")
    print(json.dumps({"verification_all_ok": all(checks.values()), "failed_checks": [k for k, v in checks.items() if not v],
                      "errors_delta": errors_delta, "markers_delta": markers_delta, "diff_files": diff_files,
                      "target": [nb.get(TARGET, 0), na.get(TARGET, 0), active_b.get(TARGET, 0), active_a.get(TARGET, 0)]}))


if __name__ == "__main__":
    main()

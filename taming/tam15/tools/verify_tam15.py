#!/usr/bin/env python3
"""Recompute tam15 owner verification + manifest + aggregated blockers from the
committed Roslyn compile JSONs and override files.

Run from anywhere:  python taming/tam15/tools/verify_tam15.py
Writes:
  taming/tam15/evidence/roslyn/verification.json
  taming/tam15/evidence/roslyn/manifest.json
  taming/tam15/evidence/roslyn/blockers.json
"""
import collections
import hashlib
import json
import re
from pathlib import Path

SCRIPT = Path(__file__).resolve()
TASK_DIR = SCRIPT.parents[1]          # <repo>/taming/tam15
REPO = SCRIPT.parents[3]              # <repo>
ROS = TASK_DIR / "evidence" / "roslyn"
OVR = TASK_DIR / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"

TARGETS = [
    {
        "file": "DemoShowcase.cs",
        "override_rel": "taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs",
        "single_json": "single/DemoShowcase_only.json",
        "provenance": "agent-49 helper candidate a49-hypothesis-labelled (origin/agent-49/help-tam15 @ 15395da15a95dafdc30ebfa0cda61d7f13d6f386)",
        "hypothesis_labels": 17,
        "il_confirmed_labels": 0,
    },
    {
        "file": "FacePartTransitions.cs",
        "override_rel": "taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs",
        "single_json": "single/FacePartTransitions_only.json",
        "provenance": "agent-51 helper override (origin/agent-51/help-tam15 @ 69778a2cc19b72e5c2af082e6c71031770a1b1eb)",
        "hypothesis_labels": 15,
        "il_confirmed_labels": 10,
    },
    {
        "file": "LockerMiniGame/ChangingRoomManager.cs",
        "override_rel": "taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs",
        "single_json": "single/ChangingRoomManager_only.json",
        "provenance": "tam08 helper agent-21 override (origin/agent-21/help-tam08 @ bda320832220ed26c68189f3d6b85f134b213173) + 10 HYPOTHESIS comment labels added by agent-49",
        "hypothesis_labels": 10,
        "il_confirmed_labels": 0,
    },
]

SCAN_TOKENS = [
    "//IL_", "NoteDecompilerIssue", "Method not found @", "ILSpy could not",
    "Cpp2IL", "TODO", "FIXME", "NotImplemented", "placeholder", "NotSupportedException",
]
WORD_TOKENS = ["unsafe"]

CSC = Path(r"C:\Program Files\dotnet\sdk\11.0.101\Roslyn\bincore\csc.dll")
REAL_UNSAFE = Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def norm_errors(d):
    """per_file_errors keys are prefixed with the --src directory name; strip it."""
    out = {}
    for k, v in (d.get("per_file_errors") or {}).items():
        kk = k.replace("\\", "/")
        if "/" in kk:
            kk = kk.split("/", 1)[1]
        out[kk] = v
    return out


def norm_markers(d):
    out = {}
    for k, v in (d.get("per_file_markers") or {}).items():
        out[k.replace("\\", "/")] = v
    return out


def analyze(before, after):
    be, bm = norm_errors(before), norm_markers(before)
    ae, am = norm_errors(after), norm_markers(after)
    keys = sorted(set(be) | set(ae) | set(bm) | set(am))
    changed, err_reg, mk_reg = [], [], []
    for k in keys:
        b_e, a_e = be.get(k, 0), ae.get(k, 0)
        b_m, a_m = bm.get(k, 0), am.get(k, 0)
        if (b_e, b_m) != (a_e, a_m):
            changed.append({
                "file": k,
                "errors_before": b_e, "errors_after": a_e,
                "markers_before": b_m, "markers_after": a_m,
            })
        if a_e > b_e:
            err_reg.append({"file": k, "errors_before": b_e, "errors_after": a_e})
        if a_m > b_m:
            mk_reg.append({"file": k, "markers_before": b_m, "markers_after": a_m})
    return {
        "summary_before": {k: before[k] for k in (
            "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "sources", "refs")},
        "summary_after": {k: after[k] for k in (
            "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "sources", "refs")},
        "markers_total_before": sum(bm.values()),
        "markers_total_after": sum(am.values()),
        "files_compared": len(keys),
        "changed_files": changed,
        "error_regressions": err_reg,
        "marker_regressions": mk_reg,
    }


def scan_source(p):
    raw = Path(p).read_bytes()
    text = raw.decode("utf-8-sig")
    lines = text.split("\n")
    counts = {}
    for tok in SCAN_TOKENS:
        counts[tok] = text.count(tok)
    for tok in WORD_TOKENS:
        counts[tok] = len(re.findall(r"\b" + re.escape(tok) + r"\b", text))
    counts["HYPOTHESIS"] = text.count("HYPOTHESIS")
    counts["IL-confirmed"] = text.count("IL-confirmed")
    return {
        "bytes": len(raw),
        "lines": len(text.splitlines()),
        "sha256": sha256_bytes(raw),
        "crlf": raw.count(b"\r\n"),
        "bom": raw[:3] == b"\xef\xbb\xbf",
        "scan": counts,
        "hypothesis_lines": [
            {"line": i + 1, "text": ln.strip()}
            for i, ln in enumerate(lines) if "HYPOTHESIS" in ln
        ],
    }


def main():
    before = json.loads((ROS / "compile_before.json").read_text(encoding="utf-8"))
    after = json.loads((ROS / "compile_after.json").read_text(encoding="utf-8"))
    full = analyze(before, after)

    targets_out = []
    single_out = {}
    target_delta_err = 0
    target_delta_mk = 0
    be, bm = norm_errors(before), norm_markers(before)
    ae, am = norm_errors(after), norm_markers(after)
    for t in TARGETS:
        f = t["file"]
        ov_path = REPO / t["override_rel"]
        info = scan_source(ov_path)
        single = json.loads((ROS / t["single_json"]).read_text(encoding="utf-8"))
        sa = analyze(before, single)
        single_out[f] = {
            "json": "evidence/roslyn/" + t["single_json"],
            "summary": sa["summary_after"],
            "markers_total_after": sa["markers_total_after"],
            "changed_files": sa["changed_files"],
            "error_regressions": sa["error_regressions"],
            "marker_regressions": sa["marker_regressions"],
            "exact_single_file_delta": len(sa["changed_files"]) == 1 and sa["changed_files"][0]["file"] == f
                and not sa["error_regressions"] and not sa["marker_regressions"],
            "target_errors_after": norm_errors(single).get(f, 0),
            "target_markers_after": norm_markers(single).get(f, 0),
        }
        # baseline file hash: locate in the work tree if available is not reliable; record raw baseline hashes constant-free:
        entry = {
            "file": f,
            "override": t["override_rel"],
            "override_bytes": info["bytes"],
            "override_lines": info["lines"],
            "override_sha256": info["sha256"],
            "provenance": t["provenance"],
            "before_errors": be.get(f, 0),
            "before_markers": bm.get(f, 0),
            "after_errors": ae.get(f, 0),
            "after_markers": am.get(f, 0),
            "delta_errors": ae.get(f, 0) - be.get(f, 0),
            "delta_markers": am.get(f, 0) - bm.get(f, 0),
            "markers_zero": am.get(f, 0) == 0,
            "errors_zero": ae.get(f, 0) == 0,
            "hypothesis_labels": len(info["hypothesis_lines"]),
            "hypothesis_labels_expected": t["hypothesis_labels"],
            "il_confirmed_labels": info["scan"]["IL-confirmed"],
            "il_confirmed_labels_expected": t["il_confirmed_labels"],
            "scan": info["scan"],
            "crlf": info["crlf"],
            "bom": info["bom"],
            "single_compile": single_out[f],
        }
        target_delta_err += entry["delta_errors"]
        target_delta_mk += entry["delta_markers"]
        targets_out.append(entry)

    total_err_delta = after["errors"] - before["errors"]
    total_mk_delta = full["markers_total_after"] - full["markers_total_before"]
    conservation = {
        "files_compared": full["files_compared"],
        "changed_files": full["changed_files"],
        "error_regressions": full["error_regressions"],
        "marker_regressions": full["marker_regressions"],
        "exact_three_file_delta": (
            len(full["changed_files"]) == 3
            and sorted(c["file"] for c in full["changed_files"]) == sorted(t["file"] for t in TARGETS)
            and not full["error_regressions"] and not full["marker_regressions"]
        ),
        "sum_target_error_delta": target_delta_err,
        "total_error_delta": total_err_delta,
        "sum_target_marker_delta": target_delta_mk,
        "total_marker_delta": total_mk_delta,
        "error_delta_matches": target_delta_err == total_err_delta,
        "marker_delta_matches": target_delta_mk == total_mk_delta,
    }

    compiler = {
        "dotnet_sdk": "11.0.101",
        "roslyn_csc": str(CSC),
        "roslyn_csc_sha256": sha256_file(CSC) if CSC.exists() else None,
        "sources": before.get("sources"),
        "refs": before.get("refs"),
        "real_unsafe_sha256": sha256_file(REAL_UNSAFE) if REAL_UNSAFE.exists() else None,
        "compile_tool": "taming/tam15/tools/compile_real.py (copied from canonical agent-59/tam13; flags -nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize-)",
        "compile_command": "python taming/tam15/tools/compile_real.py --src <tree> --log <log> --json <json>",
    }

    verification = {
        "task": "tam15",
        "generated_by": "taming/tam15/tools/verify_tam15.py",
        "description": "Owner verification of the three tam15 clean 0-error / 0-active-marker full-file overrides on the wave-3 merged Taming baseline (raw388 + tam02/tam09/tam10/tam11/tam12/tam13 overrides, 388 sources, 271 refs).",
        "compiler": compiler,
        "baseline": full["summary_before"],
        "after_all_three": full["summary_after"],
        "markers_total": {"before": full["markers_total_before"], "after": full["markers_total_after"]},
        "delta": {
            "errors": total_err_delta,
            "markers": total_mk_delta,
            "files_with_errors": after["files_with_errors"] - before["files_with_errors"],
            "files_zero_error": after["files_zero_error"] - before["files_zero_error"],
            "files_zero_error_zero_markers": after["files_zero_error_zero_markers"] - before["files_zero_error_zero_markers"],
        },
        "targets": targets_out,
        "conservation": conservation,
        "single_file_overrides": single_out,
    }
    (ROS / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")

    # ---- aggregated blockers ----
    b49 = json.loads((TASK_DIR / "helpers/agent-49/evidence/blockers_demoshowcase.json").read_text(encoding="utf-8"))
    kinds49 = collections.Counter(b["blocker_kind"] for b in b49["blockers"])
    a51 = json.loads((TASK_DIR / "helpers/agent-51/evidence/blockers.json").read_text(encoding="utf-8"))
    req = json.loads((TASK_DIR / "helpers/agent-49/evidence/requested_methods_verification.json").read_text(encoding="utf-8"))
    audit = json.loads((TASK_DIR / "helpers/agent-49/evidence/demoshowcase_audit.json").read_text(encoding="utf-8"))
    blockers = {
        "task": "tam15",
        "note": "Every inferred block is labelled '// HYPOTHESIS:' in the override source. No inferred logic is presented as IL-proven; no stub/placeholder/not-implemented markers remain (0 active markers in all three files).",
        "summary": {
            "DemoShowcase.cs": {
                "il_method_count": b49["il_method_count"],
                "blockers": len(b49["blockers"]),
                "blocker_kinds": dict(sorted(kinds49.items())),
                "hypothesis_labels": 17,
                "il_evidence_checks": f"{audit['il_evidence_summary']['pass']}/{audit['il_evidence_summary']['total']} PASS",
                "requested_methods_checks": f"{req['checks_summary']['pass']}/{req['checks_summary']['total']} PASS",
                "requested_method_statuses": [
                    {"method": m.get("method") or m.get("name"), "status": m.get("status")} for m in req["methods"]
                ],
                "details": "helpers/agent-49/evidence/blockers_demoshowcase.json; helpers/agent-49/evidence/demoshowcase_method_audit.md; helpers/agent-49/evidence/requested_methods_verification.md",
            },
            "FacePartTransitions.cs": {
                "il_methods": a51["il_methods"],
                "il_instructions_total": a51["il_instructions_total"],
                "note_sites_total": a51["note_sites_total"],
                "categories_total": a51["categories_total"],
                "methods_with_notes": a51["methods_with_notes"],
                "note_free_methods": a51["note_free_methods"],
                "hypothesis_labels": a51["hypothesis_labels_in_source"],
                "il_confirmed_labels": a51["il_confirmed_labels_in_source"],
                "details": "helpers/agent-51/evidence/blockers.json; helpers/agent-51/evidence/facepart_method_audit.md; helpers/agent-51/evidence/per_method_audit.json",
            },
            "LockerMiniGame/ChangingRoomManager.cs": {
                "hypothesis_labels": 10,
                "origin": "tam08 helper agent-21 override (tam08 baseline: 422 errors / 825 markers -> 0/0) + 10 HYPOTHESIS comment labels added by agent-49; wave-3 fresh compile: 456 errors / 825 markers -> 0/0",
                "blocker_summary": {
                    "lost_iterator_MoveNext_stubs": 4,
                    "unresolved_indirect_jump_switch": 1,
                    "lost_layout_or_color_constants": 2,
                    "struct_ctor_second_component_inference": 1,
                    "rng_inclusive_max_inference": 1,
                    "native_offset_field_mapping_formula_inference": 1,
                },
                "details": "evidence/prior-tam08-agent-21/NOTES.md; evidence/prior-tam08-agent-21/hypothesis_labels_added.diff",
            },
        },
        "hypothesis_labels_in_overrides": {
            t["file"]: [
                {"line": hl["line"], "text": hl["text"]}
                for hl in scan_source(REPO / t["override_rel"])["hypothesis_lines"]
            ] for t in TARGETS
        },
        "demoshowcase_blockers_by_method": [
            {
                "method": b["method"], "rva": b["rva"], "code_size": b["code_size"],
                "note_count": b["note_count"], "note_counts": b["note_counts"],
                "blocker_kind": b["blocker_kind"], "fidelity": b["fidelity"],
            } for b in b49["blockers"]
        ],
    }
    (ROS / "blockers.json").write_text(json.dumps(blockers, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---- manifest ----
    evidence_files = []
    for p in sorted((TASK_DIR / "evidence").rglob("*")):
        if p.is_file() and p.name != "manifest.json":
            evidence_files.append({
                "path": p.relative_to(REPO).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            })
    manifest = {
        "task": "tam15",
        "title": "Taming wave-3 cluster A: DemoShowcase.cs, LockerMiniGame/ChangingRoomManager.cs, FacePartTransitions.cs",
        "baseline": "wave-3 clean merged baseline after tam13 (raw388 + tam02 + tam09 + tam10 + tam11 + tam12 overrides + tam13 26 clean overrides): 12,849 errors / 111 files with errors / 277 zero-error / 275 zero-error+0-marker / 23,496 markers / 0 hard markers; 388 sources, 271 refs",
        "compiler": compiler,
        "overrides": [
            {
                "path": t["override_rel"],
                "bytes": (REPO / t["override_rel"]).stat().st_size,
                "sha256": sha256_file(REPO / t["override_rel"]),
                "lines": scan_source(REPO / t["override_rel"])["lines"],
                "provenance": t["provenance"],
            } for t in TARGETS
        ],
        "result": {
            "full_tree_after": full["summary_after"],
            "target_deltas": {
                t["file"]: {
                    "errors": [be.get(t["file"], 0), ae.get(t["file"], 0)],
                    "markers": [bm.get(t["file"], 0), am.get(t["file"], 0)],
                } for t in TARGETS
            },
            "error_regressions": len(full["error_regressions"]),
            "marker_regressions": len(full["marker_regressions"]),
        },
        "evidence_files": evidence_files,
        "tools": [
            {"path": "taming/tam15/tools/compile_real.py", "sha256": sha256_file(TASK_DIR / "tools/compile_real.py")},
        ],
        "helper_bundles": {
            "agent-49": "taming/tam15/helpers/agent-49 (from origin/agent-49/help-tam15 @ 15395da15a95dafdc30ebfa0cda61d7f13d6f386)",
            "agent-51": "taming/tam15/helpers/agent-51 (from origin/agent-51/help-tam15 @ 69778a2cc19b72e5c2af082e6c71031770a1b1eb)",
            "agent-21-prior": "taming/tam15/evidence/prior-tam08-agent-21 (from origin/agent-21/help-tam08 @ bda320832220ed26c68189f3d6b85f134b213173)",
        },
    }
    (ROS / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps({
        "before": full["summary_before"],
        "after": full["summary_after"],
        "markers": [full["markers_total_before"], full["markers_total_after"]],
        "conservation": conservation,
        "targets": [{
            "file": t["file"], "sha256": t["override_sha256"], "bytes": t["override_bytes"],
            "labels": t["hypothesis_labels"], "delta_errors": t["delta_errors"], "delta_markers": t["delta_markers"],
            "single_exact": t["single_compile"]["exact_single_file_delta"],
        } for t in targets_out],
    }, indent=1))


if __name__ == "__main__":
    main()

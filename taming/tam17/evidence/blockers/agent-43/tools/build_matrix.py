#!/usr/bin/env python3
"""Build per-method CSV matrices and SUMMARY.json from the agent-43 audit JSONs."""
import csv, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence" / "blockers" / "agent-43"
EV.mkdir(parents=True, exist_ok=True)


def il_csv(name):
    j = json.loads((EV / (name + ".json")).read_text(encoding="utf-8"))
    cols = ["name", "rva", "code_size", "instructions", "note_calls", "verdict", "verdict_detail",
            "unmanaged_loads", "method_not_found_count", "method_not_found_addresses",
            "not_implemented_count", "indirect_calls", "indirect_jumps", "unknown_call_targets",
            "warnings_count", "note_categories", "in_csharp_raw388"]
    with (EV / (name + ".methods.csv")).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in sorted(j["il_methods"], key=lambda x: (x["rva"] or "")):
            cats = m["note_categories"]
            w.writerow([
                m["name"], m["rva"], m["code_size"], m["instructions"], m["note_calls"], m["verdict"], m["verdict_detail"],
                len(m["unmanaged_loads"]), len(m["method_not_found_addresses"]),
                ";".join(m["method_not_found_addresses"]), len(m["not_implemented_instructions"]),
                len(m["indirect_calls"]), len(m["indirect_jumps"]), len(m["unknown_call_targets"]),
                len(m["warnings"]), json.dumps(cats, sort_keys=True), m["in_csharp_raw388"],
            ])
    return j


def cs_csv(name):
    j = json.loads((EV / (name + ".json")).read_text(encoding="utf-8"))
    # recompute full parsed method list from baseline file + log using cs_split for completeness
    sys.path.insert(0, str(ROOT / "tools"))
    import cs_split
    rel = j["file"]
    r = cs_split.analyze(str(ROOT / "baseline_src" / rel), str(ROOT / "logs" / "baseline.log"), rel)
    cols = ["name", "start_line", "end_line", "lines", "markers_class", "errors",
            "error_codes", "ndi_calls", "il_comments", "mnf", "sig"]
    rows = []
    for m in r["methods"]:
        cls = "il_loss_marker_method" if m["ndi_calls"] > 0 else ("type_comment_only" if m["il_comments"] > 0 else "shape_clean")
        codes = r["error_codes_by_method"].get("%s:%d-%d" % (m["name"], m["start"], m["end"]), {})
        rows.append([m["name"], m["start"], m["end"], m["lines"], cls, m["errors"],
                     json.dumps(codes, sort_keys=True), m["ndi_calls"], m["il_comments"], m["mnf"], m["sig"]])
    rows.sort(key=lambda x: (-x[5], x[1]))
    with (EV / (name + ".csharp_methods.csv")).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    return r


def main():
    summary = {"schema": "tam17-agent43-blocker-summary/1", "files": {}}
    for name in ("ArinRequest", "ExpressionResolver"):
        j = il_csv(name)
        r = cs_csv(name)
        summary["files"][name] = {
            "file": j["file"],
            "raw388_sha256": j["raw388"]["sha256"],
            "raw388_bytes": j["raw388"]["bytes"],
            "raw388_equals_wave3_baseline": j["wave3_baseline_file"]["identical_to_raw388"],
            "ilspy_all_sha256": j["ilspy_all"]["sha256"],
            "baseline_errors": j["baseline_csharp"]["error_total"],
            "baseline_error_codes": j["baseline_error_codes"],
            "baseline_markers": j["baseline_csharp"]["markers"],
            "note_categories": j["raw388_csharp_marker_text"]["note_categories"],
            "csharp_breakdown": {
                k: v for k, v in j["csharp_breakdown"].items()
                if k in ("methods_total_parsed", "errors_unassigned")
            },
            "csharp_method_classes": {
                cls: {"count": sum(1 for m in r["methods"] if (m["ndi_calls"] > 0 and cls == "il_loss_marker_method") or (m["ndi_calls"] == 0 and m["il_comments"] > 0 and cls == "type_comment_only") or (m["ndi_calls"] == 0 and m["il_comments"] == 0 and cls == "shape_clean")),
                      "errors": sum(m["errors"] for m in r["methods"] if (m["ndi_calls"] > 0 and cls == "il_loss_marker_method") or (m["ndi_calls"] == 0 and m["il_comments"] > 0 and cls == "type_comment_only") or (m["ndi_calls"] == 0 and m["il_comments"] == 0 and cls == "shape_clean"))}
                for cls in ("il_loss_marker_method", "type_comment_only", "shape_clean")
            },
            "il_methods_total": j["il_dump"]["methods_total"],
            "il_methods_with_notes": j["il_dump"]["methods_with_notes"],
            "il_methods_without_notes": j["il_dump"]["methods_without_notes"],
            "il_note_calls": j["il_dump"]["note_calls_total"],
            "il_note_categories": j["il_dump"]["note_categories_total"],
            "il_verdict_breakdown": j["il_verdict_breakdown"],
            "distinct_mnf_addresses": sorted(j["method_not_found_address_xref"].keys()),
            "mnf_address_xref_summary": {
                a: {"raw388_files": v["raw388_files"], "raw388_occurrences": v["raw388_occurrences"],
                    "recovered_clean_override_files": len(v["recovered_files"])}
                for a, v in j["method_not_found_address_xref"].items()
            },
            "worst_il_methods_top10": j["il_dump"]["worst_methods"][:10],
            "variant_compiles": {k: {"errors_this_file": v["errors_this_file"], "markers_this_file": v["markers_this_file"]}
                                 for k, v in j["variant_compiles"].items()},
        }
        summary["files"][name]["il_dump_sha256"] = hashlib.sha256(
            (ROOT / "il" / (name + ".il")).read_bytes()).hexdigest() if (ROOT / "il" / (name + ".il")).exists() else None
    (EV / "SUMMARY.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: {"errors": v["baseline_errors"], "il_methods": v["il_methods_total"],
                          "il_note_calls": v["il_note_calls"], "classes": v["csharp_method_classes"]}
                      for k, v in summary["files"].items()}, indent=1))


if __name__ == "__main__":
    main()

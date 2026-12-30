#!/usr/bin/env python3
"""Deterministic post-overlay gate for the Taming Massage Parlor Unity project.

Runs the agent-45 reference audit (`ref_audit.py`) and the TMP SRP ShaderGraph
migration check (`fix_srp_shadergraph.py --check`) against a prepared + overlaid
UnityProject and fails on unresolved rendering/script links, dummy shaders,
duplicate GUIDs, invalid ShaderGraph assets or ShaderGraph name-contract drift.

Modes
-----
  full (default)  final overlay gate: no error-level audit issues (zero dummy
                  shaders, zero dummy material shaders, zero unresolved object /
                  script / render refs, no scriptless MonoBehaviours); known
                  non-blocking warnings allowed only via --allow-warning.
  --slice-only    development gate for the TMP SRP slice alone: still requires
                  the 3 ShaderGraphs + 6 graph-bound materials to be clean, but
                  tolerates the remaining 56 dummy shaders, 48 dummy materials
                  and the baseline MassageRoom stripped debug components so the
                  migration can be validated before the rest of the overlay lands.

Usage:
  verify_overlay_gate.py --project <UnityProject> [--json out.json]
                         [--expect-graphs 3] [--expect-graph-materials 6]
                         [--slice-only] [--allow-warning CODE ...] [--quiet]

Exit codes: 0 = gate PASS; 1 = gate FAIL; 2 = bad input / audit error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import fix_srp_shadergraph as srp  # noqa: E402
import ref_audit  # noqa: E402

SCHEMA = "taming-tam05-agent45-overlay-gate/1"
DEFAULT_ALLOWED_WARNINGS = {
    "WARN_SCRIPT_WITHOUT_META",
    "WARN_TMP_STORED_FONT_GUID_UNRESOLVED",
}
SLICE_ALLOWED_ERRORS = {
    "ERR_SHADER_DUMMY_STUB",
    "ERR_MATERIAL_SHADER_DUMMY",
    "ERR_MISSING_SCRIPT_GUID",
    "ERR_UNRESOLVED_GUID",
}
SLICE_ALLOWED_WARNINGS = DEFAULT_ALLOWED_WARNINGS | {
    "WARN_SCRIPTLESS_MONOBEHAVIOUR",
}
ALWAYS_BLOCKED_WARNINGS = {
    "WARN_SHADERGRAPH_SHADER_NAME_MISMATCH",
}


def run_gate(project, expect_graphs=3, expect_graph_materials=6,
             slice_only=False, extra_allowed_warnings=()):
    project = os.path.abspath(project)
    failures = []
    checks = []

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        if not passed:
            failures.append({"check": name, "detail": detail})
        return bool(passed)

    try:
        audit = ref_audit.audit_project(project)
        migration, _rewrites = srp.plan_migration(project)
    except (ref_audit.AuditError, srp.MigrationError) as exc:
        return {
            "schema": SCHEMA,
            "project": project,
            "mode": "slice-only" if slice_only else "full",
            "passed": False,
            "error": str(exc),
            "failures": [{"check": "load_project", "detail": str(exc)}],
            "checks": checks,
        }

    summary = audit["summary"]
    stats = summary["stats"]
    allowed_errors = SLICE_ALLOWED_ERRORS if slice_only else set()
    allowed_warnings = (SLICE_ALLOWED_WARNINGS if slice_only
                        else DEFAULT_ALLOWED_WARNINGS) | set(extra_allowed_warnings)

    # --- Migration check (must already have been applied) ---------------------
    check("migration.graph_count",
          len(migration["graphs"]) == expect_graphs,
          "expected %d, found %d" % (expect_graphs, len(migration["graphs"])))
    check("migration.no_errors", not migration["errors"],
          json.dumps(migration["errors"][:5], sort_keys=True))
    check("migration.no_warnings", not migration["warnings"],
          json.dumps(migration["warnings"][:5], sort_keys=True))
    check("migration.no_pending_deletions", not migration["deletions"],
          json.dumps(migration["deletions"][:10]))
    check("migration.no_pending_material_rewrites",
          not migration["material_rewrites"],
          json.dumps([m["path"] for m in migration["material_rewrites"][:10]]))
    check("migration.no_current_duplicate_guids",
          not migration["current_duplicate_guids"],
          json.dumps(migration["current_duplicate_guids"][:5], sort_keys=True))
    check("migration.no_remaining_duplicate_guids",
          not migration["remaining_duplicate_guids"],
          json.dumps(migration["remaining_duplicate_guids"][:5], sort_keys=True))
    check("migration.no_leftover_stub_refs",
          not migration["leftover_stub_refs"],
          json.dumps(migration["leftover_stub_refs"][:5], sort_keys=True))

    # --- Audit error / warning policy -----------------------------------------
    unexpected_errors = [
        issue for issue in audit["issues"]
        if issue["severity"] == "error" and issue["code"] not in allowed_errors
    ]
    unexpected_warnings = [
        issue for issue in audit["issues"]
        if issue["severity"] == "warning"
        and issue["code"] not in allowed_warnings
        and issue["code"] not in (
            {"WARN_SHADERGRAPH_SHADER_NAME_MISMATCH"} if slice_only else set()
        )
    ]
    # Name mismatches are always contract failures, even in slice-only mode.
    name_mismatch_issues = [
        issue for issue in audit["issues"]
        if issue["code"] == "WARN_SHADERGRAPH_SHADER_NAME_MISMATCH"
    ]
    check("audit.no_unexpected_errors", not unexpected_errors,
          "%d unexpected error issues: %s" % (
              len(unexpected_errors),
              sorted({i["code"] for i in unexpected_errors})))
    check("audit.no_unexpected_warnings",
          not unexpected_warnings and not name_mismatch_issues,
          "%d unexpected warning issues: %s" % (
              len(unexpected_warnings) + len(name_mismatch_issues),
              sorted({i["code"] for i in unexpected_warnings}
                     | {i["code"] for i in name_mismatch_issues})))

    # --- ShaderGraph + material invariants ------------------------------------
    check("audit.no_duplicate_guids", stats["duplicate_guids"] == 0,
          "duplicate_guids=%d" % stats["duplicate_guids"])
    check("audit.shadergraph_count",
          stats["shadergraphs"] == expect_graphs,
          "expected %d, found %d" % (expect_graphs, stats["shadergraphs"]))
    bad_graphs = [
        g["path"] for g in audit["shadergraphs"]
        if g["graph_json_error"] or not g["guid"] or g["shader_name_mismatch"]
    ]
    check("audit.shadergraphs_valid_and_named", not bad_graphs,
          "invalid/misnamed graphs: %s" % bad_graphs)
    check("audit.no_shadergraph_name_mismatch",
          stats.get("shadergraph_name_mismatches", 0) == 0,
          "shadergraph_name_mismatches=%s" % stats.get("shadergraph_name_mismatches"))

    graph_mats = [m for m in audit["materials"] if m["shader_kind"] == "shadergraph"]
    bad_graph_mats = [
        m["path"] for m in graph_mats
        if not m["fileid_ok"] or m["shader_dummy"] is not False
    ]
    check("audit.graph_material_count",
          len(graph_mats) == expect_graph_materials,
          "expected %d, found %d" % (expect_graph_materials, len(graph_mats)))
    check("audit.graph_materials_bound_correctly", not bad_graph_mats,
          "bad graph materials: %s" % bad_graph_mats)
    check("audit.material_fileid_contract",
          stats["material_fileid_bad"] == 0,
          "material_fileid_bad=%d" % stats["material_fileid_bad"])
    check("audit.materials_all_resolve_shader",
          stats["material_shader_resolved"] == stats["materials"],
          "%d/%d resolved" % (stats["material_shader_resolved"],
                              stats["materials"]))
    check("audit.material_textures_resolve",
          stats["material_tex_unresolved"] == 0,
          "tex_unresolved=%d" % stats["material_tex_unresolved"])

    sibling_stubs = []
    for graph in audit["shadergraphs"]:
        path = os.path.join(project, *graph["path"].split("/"))
        stub = path[:-len(".shadergraph")] + ".shader"
        if os.path.exists(stub):
            sibling_stubs.append(graph["path"][:-len(".shadergraph")] + ".shader")
    check("audit.no_sibling_shader_stub", not sibling_stubs,
          "leftover sibling stubs: %s" % sibling_stubs)

    if not slice_only:
        check("full.no_dummy_shaders", stats["dummy_shaders"] == 0,
              "dummy_shaders=%d" % stats["dummy_shaders"])
        check("full.no_dummy_material_shaders",
              stats["material_shader_dummy"] == 0,
              "material_shader_dummy=%d" % stats["material_shader_dummy"])
        check("full.no_unresolved_object_guids",
              stats["unresolved_object_guids"] == 0 and
              stats["unresolved_object_occurrences"] == 0,
              "unresolved_guid=%d occurrences=%d" % (
                  stats["unresolved_object_guids"],
                  stats["unresolved_object_occurrences"]))
        check("full.no_missing_script_guids",
              stats["missing_script_guid_docs"] == 0,
              "missing_script_guid_docs=%d" % stats["missing_script_guid_docs"])
        check("full.no_scriptless_monobehaviours",
              stats["scriptless_monobehaviour_docs"] == 0,
              "scriptless_monobehaviour_docs=%d" % stats["scriptless_monobehaviour_docs"])
        check("full.no_unresolved_render_fields",
              not audit["render_ref_unresolved"],
              "render_ref_unresolved=%d" % len(audit["render_ref_unresolved"]))

    return {
        "schema": SCHEMA,
        "project": project,
        "mode": "slice-only" if slice_only else "full",
        "passed": not failures,
        "failures": failures,
        "checks": checks,
        "thresholds": {
            "expect_graphs": expect_graphs,
            "expect_graph_materials": expect_graph_materials,
            "allowed_errors": sorted(allowed_errors),
            "allowed_warnings": sorted(allowed_warnings),
        },
        "audit_summary": summary,
        "migration_summary": {
            "graphs": len(migration["graphs"]),
            "deletions": len(migration["deletions"]),
            "material_rewrites": len(migration["material_rewrites"]),
            "errors": len(migration["errors"]),
            "warnings": len(migration["warnings"]),
            "current_duplicate_guids": len(migration["current_duplicate_guids"]),
            "remaining_duplicate_guids": len(migration["remaining_duplicate_guids"]),
            "leftover_stub_refs": len(migration["leftover_stub_refs"]),
        },
        "shadergraphs": audit["shadergraphs"],
        "graph_materials": [
            {
                "path": m["path"],
                "shader_path": m["shader_path"],
                "shader_ref": m["shader_ref"],
                "shader_name": m["shader_name"],
                "fileid_ok": m["fileid_ok"],
                "shader_dummy": m["shader_dummy"],
            }
            for m in graph_mats
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", required=True)
    parser.add_argument("--json", default=None)
    parser.add_argument("--expect-graphs", type=int, default=3)
    parser.add_argument("--expect-graph-materials", type=int, default=6)
    parser.add_argument("--slice-only", action="store_true")
    parser.add_argument("--allow-warning", action="append", default=[],
                        help="additional warning code tolerated in full mode")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    result = run_gate(args.project, expect_graphs=args.expect_graphs,
                      expect_graph_materials=args.expect_graph_materials,
                      slice_only=args.slice_only,
                      extra_allowed_warnings=args.allow_warning)

    if not args.quiet:
        if "error" in result:
            print("GATE ERROR: " + result["error"])
        else:
            s = result["audit_summary"]
            st = s["stats"]
            print("%s [%s] %s" % ("GATE PASS" if result["passed"] else "GATE FAIL",
                                  result["mode"], os.path.basename(result["project"])))
            print("checks=%d failed=%d shadergraphs=%d graphs_ok=%d graph_mats=%d "
                  "dummy_shaders=%d dummy_mat_shaders=%d dup_guids=%d "
                  "unresolved_guid=%d" % (
                      len(result["checks"]), len(result["failures"]),
                      st["shadergraphs"],
                      sum(1 for g in result["shadergraphs"] if g["guid"] and not g["graph_json_error"]),
                      len(result["graph_materials"]), st["dummy_shaders"],
                      st["material_shader_dummy"], st["duplicate_guids"],
                      st["unresolved_object_guids"]))
            print("audit errors=%d warnings=%d codes=%s" % (
                s["errors"], s["warnings"],
                json.dumps(s["error_codes"], sort_keys=True)))
            for failure in result["failures"]:
                print("  FAIL %s: %s" % (failure["check"], failure["detail"]))

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")

    if "error" in result:
        return 2
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

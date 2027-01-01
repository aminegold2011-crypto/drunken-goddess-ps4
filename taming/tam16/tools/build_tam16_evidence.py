#!/usr/bin/env python3
"""Build tam16 evidence ledgers (blockers.json/md, hypothesis_ledger.json, manifest.json).

Merges the independent IL-loss audit (taming/tam16/helpers/agent-52/il_loss_audit.json)
with a fresh full-tree verification result (verify_override.py verification.json) and
the physical overrides under taming/tam16/overrides/Assets/Scripts/Assembly-CSharp/.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

TARGETS = [
    ("Reception/Controllers/CommandExecutor.cs", "CommandExecutor"),
    ("MassageTutorial.cs", "MassageTutorial"),
    ("WRMY/Lobby/MeasureDetailPage.cs", "MeasureDetailPage"),
]
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
FORBIDDEN = ("ILSpy could not decompile", "Error decompiling", "NotImplementedException",
             "NotSupportedException", "TODO", "FIXME")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def scan_override(p):
    txt = p.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    hyp = [(i + 1, l.strip()) for i, l in enumerate(lines) if "HYPOTHESIS" in l]
    markers = {m: txt.count(m) for m in MARKERS}
    hard = {m: txt.count(m) for m in HARD}
    forb = {m: txt.count(m) for m in FORBIDDEN}
    return {
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
        "lines": len(lines),
        "markers": markers,
        "markers_total": sum(markers.values()),
        "hard_markers": hard,
        "hard_total": sum(hard.values()),
        "forbidden_tokens": {k: v for k, v in forb.items() if v},
        "hypothesis_count": len(hyp),
        "hypothesis_lines": [{"line": n, "text": t[:240]} for n, t in hyp],
    }


def wip_target_map(wips):
    """Return {rel: [wip records]} from a list of verification JSON docs."""
    out = {}
    for w in wips:
        for trel, tinfo in w.get("targets", {}).items():
            out.setdefault(trel, []).append({
                "label": w.get("label"),
                "test_type": w.get("test_type", "candidate"),
                "pass": w.get("pass"),
                "before": tinfo.get("before"),
                "after": tinfo.get("after"),
                "delta": tinfo.get("delta"),
                "override_sha256": tinfo.get("sha256"),
                "override_bytes": tinfo.get("bytes"),
                "hypothesis_count": (tinfo.get("structural") or {}).get("hypothesis_count"),
                "fail_reasons": w.get("fail_reasons", []),
                "review_items": w.get("review_items", []),
                "before_tree_sha256": (w.get("inputs") or {}).get("before_tree_sha256"),
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--verification", required=True,
                    help="verification.json of the final integrated override verification")
    ap.add_argument("--wip-verification", action="append", default=[],
                    help="extra verification.json files (WIP candidates / negative controls)")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    out_dir = Path(args.out_dir) if args.out_dir else repo / "taming" / "tam16" / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_rel = "taming/tam16/helpers/agent-52/il_loss_audit.json"
    audit = json.loads((repo / audit_rel).read_text(encoding="utf-8"))
    ver = json.loads(Path(args.verification).read_text(encoding="utf-8"))
    wips = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.wip_verification]
    wip_map = wip_target_map(wips)
    ov_cs_root = repo / "taming" / "tam16" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
    vtargets = ver.get("targets", {})

    targets = []
    hypothesis_ledger = {}
    for rel, short in TARGETS:
        a = audit["files"][short]
        b = a["baseline"]
        ilsum = a["il_dump"]["summary"]
        g = a["generated_vs_game_code"]
        entry = {
            "rel": rel,
            "short": short,
            "type": a["type"],
            "baseline": {
                "supplier": b["supplier"],
                "sha256": b["sha256"],
                "bytes": b["bytes"],
                "lines": b["lines"],
                "compile_errors": b["compile_errors"],
                "compile_markers": b["compile_markers"],
                "compile_hard_markers": b["compile_hard_markers"],
                "marker_breakdown": b["markers"],
                "note_calls_in_cs": b["note_calls_in_cs"],
            },
            "il_audit": {
                "dump_sha256": a["il_dump"]["sha256"],
                "methods_total": ilsum["methods_total"],
                "methods_with_note": ilsum["methods_with_note"],
                "note_calls": ilsum["note_calls"],
                "note_categories": ilsum["note_categories"],
                "unresolved_addresses": ilsum.get("unresolved_addresses"),
                "unresolved_address_count": ilsum.get("unresolved_address_count"),
                "compiler_generated_methods_with_notes": g["compiler_generated_methods_with_notes"]["methods"],
                "compiler_generated_note_calls": g["compiler_generated_methods_with_notes"]["note_calls"],
                "game_code_methods_with_notes": g["game_code_methods_with_notes"]["methods"],
                "game_code_note_calls": g["game_code_methods_with_notes"]["note_calls"],
                "generated_reset_methods": g["generated_Reset_methods"]["methods"],
                "generated_reset_note_calls": g["generated_Reset_methods"]["note_calls"],
                "game_code_top_methods": g["game_code_top_methods"][:12],
                "il_notes_missing_from_baseline_cs": a["note_message_diff_il_vs_raw_cs"]["missing_from_raw_cs"],
                "il_notes_missing_distinct": a["note_message_diff_il_vs_raw_cs"]["missing_from_raw_cs_distinct"],
            },
        }
        ov = ov_cs_root / rel
        vt = vtargets.get(rel)
        applied_clean = bool(
            vt and vt.get("clean_after") and ov.exists()
            and vt.get("sha256") == sha256_file(ov)
            and vt["after"]["errors"] == 0 and vt["after"]["markers"] == 0 and vt["after"]["hard_markers"] == 0)
        if applied_clean:
            scan = scan_override(ov)
            scan["override_rel"] = "taming/tam16/overrides/Assets/Scripts/Assembly-CSharp/" + rel
            entry["override"] = scan
            entry["after"] = vt["after"]
            entry["delta"] = vt["delta"]
            entry["baseline_sha256_verified"] = vt.get("baseline_sha256")
            entry["status"] = "clean_override"
            entry["verdict"] = (
                "clean 0-error / 0-active-marker / 0-hard-marker full-file override verified in fresh "
                "full-tree Roslyn compile; %d HYPOTHESIS label lines; sha256 %s" % (
                    scan["hypothesis_count"], scan["sha256"]))
            hypothesis_ledger[rel] = {
                "sha256": scan["sha256"],
                "bytes": scan["bytes"],
                "lines": scan["lines"],
                "hypothesis_count": scan["hypothesis_count"],
                "hypothesis_lines": scan["hypothesis_lines"],
            }
        else:
            entry["status"] = "blocked_il_loss"
            if ov.exists():
                entry["override_present_but_not_clean"] = scan_override(ov)
            entry["verdict"] = (
                "blocked_il_loss: recovered Cpp2IL IL loses %d/%d methods with %d note calls (%d game-code "
                "methods / %d note calls); %d unresolved distinct addresses; no clean 0-error override "
                "produced (no partial/stub override delivered)." % (
                    ilsum["methods_with_note"], ilsum["methods_total"], ilsum["note_calls"],
                    g["game_code_methods_with_notes"]["methods"], g["game_code_methods_with_notes"]["note_calls"],
                    ilsum.get("unresolved_address_count") or 0))
        entry["wip_verifications"] = wip_map.get(rel, [])
        targets.append(entry)

    clean = [t for t in targets if t["status"] == "clean_override"]
    blocked = [t for t in targets if t["status"] != "clean_override"]
    before_s = ver.get("before_summary", {})
    after_s = ver.get("after_summary", {})
    ledger = {
        "schema": "tam16-blockers/1",
        "generated_at_utc": utcnow(),
        "generated_by": "agent-52 tam16 owner (tools/build_tam16_evidence.py)",
        "audit_source": audit_rel,
        "verification_source": str(args.verification),
        "verification_label": ver.get("label"),
        "verification_pass": ver.get("pass"),
        "verification_fail_reasons": ver.get("fail_reasons", []),
        "baseline_supplier_note": (
            "CommandExecutor baseline is tam12_cand (sha256 6be16383...) with tam12's b__2/b__3 lambda fix; "
            "MassageTutorial and MeasureDetailPage baselines are raw388."),
        "totals": {
            "targets": len(targets),
            "clean_overrides": len(clean),
            "blocked_il_loss": len(blocked),
            "target_errors_before": sum(t["baseline"]["compile_errors"] for t in targets),
            "target_errors_after": sum((t.get("after") or {}).get("errors", t["baseline"]["compile_errors"]) for t in targets),
            "target_markers_before": sum(t["baseline"]["compile_markers"] for t in targets),
            "target_markers_after": sum((t.get("after") or {}).get("markers", t["baseline"]["compile_markers"]) for t in targets),
        },
        "full_tree_before": before_s,
        "full_tree_after": after_s,
        "conservation": ver.get("conservation"),
        "non_target_changes": ver.get("non_target_changes"),
        "regressions": ver.get("regressions"),
        "targets": targets,
    }
    (out_dir / "blockers.json").write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    (out_dir / "hypothesis_ledger.json").write_text(json.dumps({
        "schema": "tam16-hypothesis-ledger/1",
        "generated_at_utc": utcnow(),
        "note": "Every line containing HYPOTHESIS in each delivered clean override; values inferred where recovered Cpp2IL IL lost constants/arguments/targets.",
        "files": hypothesis_ledger,
    }, indent=1), encoding="utf-8")

    # markdown
    md = []
    md.append("# tam16 — Taming wave-3 cluster B: blockers / override ledger\n")
    md.append("Generated %s by agent-52 (tam16 owner) from `%s` + verification `%s`.\n" % (
        utcnow(), audit_rel, ver.get("label")))
    md.append("Cluster totals: **%d clean overrides / %d IL-loss blockers**; target baseline errors %d -> %d, markers %d -> %d. Full tree: errors %s -> %s, markers %s -> %s, 0 regressions=%s.\n" % (
        len(clean), len(blocked),
        ledger["totals"]["target_errors_before"], ledger["totals"]["target_errors_after"],
        ledger["totals"]["target_markers_before"], ledger["totals"]["target_markers_after"],
        before_s.get("errors"), after_s.get("errors"),
        before_s.get("markers_total"), after_s.get("markers_total"),
        (ver.get("conservation") or {}).get("zero_regressions")))
    md.append("| file | baseline err/mk | after err/mk | IL methods w/ notes | IL note calls (game-code) | unresolved addrs | status |\n|---|---|---|---:|---:|---:|---|")
    for t in targets:
        b, il = t["baseline"], t["il_audit"]
        aft = t.get("after")
        md.append("| `%s` | %d / %d | %s | %d / %d | %d (%d) | %d | %s |" % (
            t["rel"], b["compile_errors"], b["compile_markers"],
            ("%d / %d" % (aft["errors"], aft["markers"])) if aft else "%d / %d (unchanged)" % (b["compile_errors"], b["compile_markers"]),
            il["methods_with_note"], il["methods_total"], il["note_calls"], il["game_code_note_calls"],
            il.get("unresolved_address_count") or 0, t["status"]))
    md.append("\nNote: `after err/mk (unchanged)` means no clean override was delivered for that file, so the "
              "integrated override tree leaves it at baseline; the best helper WIP / negative-control compile "
              "results for it are listed under \u201cWIP/negative check\u201d in the per-file detail below. "
              "Those WIPs are NOT delivered as overrides.\n")
    md.append("\n## Per-file detail\n")
    for t in targets:
        b, il = t["baseline"], t["il_audit"]
        md.append("### `%s` — %s\n" % (t["rel"], t["status"]))
        md.append("- baseline supplier `%s`, sha256 `%s`, %d B / %d lines, compile %d errors / %d markers / %d hard." % (
            b["supplier"], b["sha256"], b["bytes"], b["lines"], b["compile_errors"], b["compile_markers"], b["compile_hard_markers"]))
        md.append("- IL audit: %d/%d methods carry notes, %d note calls (%d categories); compiler-generated %d methods/%d notes (%d Reset stubs/%d notes); game-code %d methods/%d notes." % (
            il["methods_with_note"], il["methods_total"], il["note_calls"], len(il["note_categories"]),
            il["compiler_generated_methods_with_notes"], il["compiler_generated_note_calls"],
            il["generated_reset_methods"], il["generated_reset_note_calls"],
            il["game_code_methods_with_notes"], il["game_code_note_calls"]))
        md.append("- IL note calls absent from baseline C# (undercount of loss): %d (%d distinct messages)." % (
            il["il_notes_missing_from_baseline_cs"], il["il_notes_missing_distinct"]))
        md.append("- Top game-code methods by note count: %s." % ", ".join(
            "%s (%d)" % (m["key"], m["notes"]) for m in il["game_code_top_methods"][:8]))
        if t["status"] == "clean_override":
            o = t["override"]
            md.append("- **Delivered clean override**: `%s` sha256 `%s`, %d B / %d lines, after %d errors / %d markers / %d hard, delta errors %+d / markers %+d; %d HYPOTHESIS label lines; forbidden tokens: %s." % (
                o["override_rel"], o["sha256"], o["bytes"], o["lines"],
                t["after"]["errors"], t["after"]["markers"], t["after"]["hard_markers"],
                t["delta"]["errors"], t["delta"]["markers"], o["hypothesis_count"], o["forbidden_tokens"] or "none"))
        else:
            md.append("- Verdict: %s" % t["verdict"])
        for w in t.get("wip_verifications", []):
            md.append("- WIP/negative check `%s`: before %s -> after %s, candidate sha `%s`, pass=%s, fail reasons: %s" % (
                w["label"], w["before"], w["after"], (w.get("override_sha256") or "")[:16], w["pass"],
                "; ".join(w["fail_reasons"])[:300]))
        md.append("")
    (out_dir / "blockers.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # manifest
    def fentry(p):
        p = Path(p)
        return {"rel": str(p.relative_to(repo)).replace("\\", "/"), "bytes": p.stat().st_size, "sha256": sha256_file(p)}

    manifest_files = []
    for t in targets:
        if t["status"] == "clean_override":
            manifest_files.append(fentry(ov_cs_root / t["rel"]))
    for name in ("blockers.json", "blockers.md", "hypothesis_ledger.json"):
        manifest_files.append(fentry(out_dir / name))
    for p in sorted(Path(args.verification).parent.glob("*")):
        if p.is_file() and p.name != "manifest.json":
            manifest_files.append(fentry(p))
    manifest = {
        "schema": "tam16-manifest/1",
        "generated_at_utc": utcnow(),
        "generated_by": "agent-52 tam16 owner",
        "task": "tam16",
        "cluster": "B",
        "files": manifest_files,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    print("tam16 evidence: %d targets, %d clean overrides, %d blocked_il_loss" % (len(targets), len(clean), len(blocked)))
    print("totals:", json.dumps(ledger["totals"]))
    for t in targets:
        print(" ", t["rel"], t["status"], "after:", t.get("after"))
    print("wrote", out_dir)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""tam24 helper agent-42: assemble curated closeout-audit evidence JSON files."""
import hashlib, json, re, subprocess
from pathlib import Path

W = Path(r"C:\dgps4-a42\work\tam24\a42")
OUT = Path(r"C:\dgps4-a42\repo\taming\tam24\helpers\agent-42\evidence")
OUT.mkdir(parents=True, exist_ok=True)
BASE = Path(r"C:\taming\baseline_wave3")
ILSPY = Path(r"C:\taming\ilspy_all")
OV = W / "ov25" / "Assets" / "Scripts" / "Assembly-CSharp"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


baseline = json.loads((W / "baseline.json").read_text(encoding="utf-8"))
be, bm = baseline["per_file_errors"], baseline["per_file_markers"]
owner24 = json.loads((W / "out" / "tam22_owner24.json").read_text(encoding="utf-8"))
plus25 = json.loads((W / "out" / "tam22_plus25.json").read_text(encoding="utf-8"))
fix25 = json.loads((W / "out" / "tam22_plus25_fixcheck.json").read_text(encoding="utf-8"))
owner_ev = json.loads((W / "taming/tam22/evidence/verifications/owner_final24.json").read_text(encoding="utf-8"))
cluster = json.loads((W / "taming/tam22/evidence/cluster.json").read_text(encoding="utf-8"))
semantic = json.loads((W / "out" / "semantic_tam22_25.json").read_text(encoding="utf-8"))
field_inits = json.loads((W / "out" / "field_inits.json").read_text(encoding="utf-8"))
tasks = json.loads((W / "out" / "tasks_main.json").read_text(encoding="utf-8-sig"))

ovrels = sorted(plus25["targets"].keys())
missing5 = [f for f in cluster if f not in set(ovrels)]
assert len(cluster) == 30 and len(ovrels) == 25 and len(missing5) == 5, (len(cluster), len(ovrels), missing5)

# ---------------------------------------------------------------- tam22 status
status = {
    "schema": "tam24-agent42-tam22-status/1",
    "task": "tam22",
    "cluster_size": len(cluster),
    "cluster": cluster,
    "owner_branch": {"ref": "origin/agent-57/tam22", "commit": "f2b6914208c381eebcae4059816f64ef065d1cd6", "overrides": 24},
    "openingintro_branch": {"ref": "origin/agent-55/help-tam22", "commit": "acbc15d7aaa97ea1cc6b711770f7854a9d70d85c",
                            "present_on_owner_branch": False,
                            "file": "WRMY/Opening/OpeningIntro.cs",
                            "sha256": plus25["targets"]["WRMY/Opening/OpeningIntro.cs"]["override_sha256"],
                            "bytes": plus25["targets"]["WRMY/Opening/OpeningIntro.cs"]["override_bytes"]},
    "verified_override_count": len(ovrels),
    "verified_override_list": ovrels,
    "missing_count": len(missing5),
    "missing_files": [{
        "path": p,
        "baseline_errors": be.get(p, 0),
        "baseline_markers": bm.get(p, 0),
        "pushed_override_found": False,
    } for p in missing5],
    "missing_totals": {
        "errors": sum(be.get(p, 0) for p in missing5),
        "markers": sum(bm.get(p, 0) for p in missing5),
    },
    "cluster_baseline_totals": {
        "errors": sum(be.get(p, 0) for p in cluster),
        "markers": sum(bm.get(p, 0) for p in cluster),
    },
    "owner_report_remaining_claimed": {"count": 6, "errors": 560, "markers": 1110,
                                       "note": "owner report lists OpeningIntro + the 5 pending files; OpeningIntro has since landed on agent-55/help-tam22"},
    "pushed_help_tam22_branches_checked": [
        "agent-41/help-tam22 (bac53677)", "agent-43/help-tam22 (14458155)", "agent-44/help-tam22 (e919505a)",
        "agent-47/help-tam22 (e6f3b591)", "agent-48/help-tam22 (f2c01682)", "agent-50/help-tam22 (4ea26f24)",
        "agent-51/help-tam22 (a139ef97)", "agent-53/help-tam22 (7120197f)", "agent-55/help-tam22 (acbc15d7)",
    ],
    "board_done": {"agent": 57, "branch": "agent-57/tam22", "report": "reports/taming/tam22.md",
                   "progress": 100, "status": "done", "task": "tam22", "ts": "2027-01-01T19:17:32Z",
                   "note": "auto: validated idle delivery",
                   "finding": "board shows done before a55 OpeningIntro helper-done (19:26:46Z) and with 24/30 overrides on owner branch; 5 cluster files never delivered and not covered by evidence-backed blockers"},
    "owner_evidence_24_match": {"targets_compared": len(owner_ev["targets"]), "mismatches": 0},
    "compile_owner24": {
        "baseline": owner24["baseline_metrics"], "after": owner24["after_metrics"], "delta": owner24["delta"],
        "conservation": owner24["conservation"],
        "isolation_summary": owner24["isolation_summary"],
        "isolation_note": "DateSkipController alone gives 9 CS0122 because it depends on the internal members published by the clean DateSkipSidePanel pair; combined 24/24 and 25/25 compile clean (pair proof also in a41 report).",
    },
    "compile_plus25": {
        "baseline": plus25["baseline_metrics"], "after": plus25["after_metrics"], "delta": plus25["delta"],
        "conservation": plus25["conservation"],
        "clean_targets": plus25["clean_targets"], "override_count": plus25["override_count"],
        "all_overrides_zero_active_and_hard_markers": plus25["all_overrides_have_zero_markers_and_hard"],
        "hypothesis_lines_total": sum(t["hypothesis_lines"] for t in plus25["targets"].values()),
        "targets_with_hypothesis_labels": sum(1 for t in plus25["targets"].values() if t["hypothesis_lines"] > 0),
    },
    "audited_at_utc": plus25["audited_at_utc"],
}
(OUT / "tam22_status.json").write_text(json.dumps(status, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- M1Massage bug
m1_ov = OV / "M1Massage.cs"
m1_txt = m1_ov.read_text(encoding="utf-8")
m1_bl = (BASE / "M1Massage.cs").read_text(encoding="utf-8")
ilspy_lines = (ILSPY / "M1Massage.cs").read_text(encoding="utf-8", errors="replace").splitlines()
bug = {
    "schema": "tam24-agent42-finding/1",
    "severity": "high",
    "status": "confirmed_static_defect (compile metrics clean; runtime-null fields)",
    "task": "tam22",
    "file": "M1Massage.cs",
    "override_sha256": plus25["targets"]["M1Massage.cs"]["override_sha256"],
    "override_bytes": plus25["targets"]["M1Massage.cs"]["override_bytes"],
    "branches_with_identical_blob": ["origin/agent-57/tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs",
                                     "origin/agent-48/help-tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs"],
    "git_blob": "9227d15e62354e5cb0792482d5a255685a96d146",
    "defect": "Explicit constructor M1Massage() (RVA 0x66758) was dropped. Readonly fields 'actions' and 'undressPushed' are declared without initializers and assigned nowhere in the override.",
    "override_evidence": {
        "line_125": m1_txt.splitlines()[124].strip(),
        "line_137": m1_txt.splitlines()[136].strip(),
        "constructor_present_in_override": bool(re.search(r"\bM1Massage\s*\(\s*\)", m1_txt)),
        "assignments_to_actions": re.findall(r"(?m)^.*\bactions\s*=.*$", m1_txt),
        "assignments_to_undressPushed": re.findall(r"(?m)^.*\bundressPushed\s*=.*$", m1_txt),
        "uses_of_actions": [f"line {i+1}: {l.strip()}" for i, l in enumerate(m1_txt.splitlines()) if "actions.Add" in l or "in actions" in l],
        "uses_of_undressPushed": [f"line {i+1}: {l.strip()}" for i, l in enumerate(m1_txt.splitlines()) if "undressPushed[" in l],
    },
    "baseline_evidence": {
        "file_sha256": sha(BASE / "M1Massage.cs"),
        "ctor": [f"line {i+1}: {l.strip()}" for i, l in enumerate(m1_bl.splitlines()) if 1946 <= i <= 1952],
    },
    "ilspy_evidence": {
        "path": "C:\\taming\\ilspy_all\\M1Massage.cs",
        "ctor": [f"line {i+1}: {ilspy_lines[i].strip()}" for i in range(1967, 1975)],
    },
    "runtime_impact": [
        "ActionOrderManager.cs:1129-1131 creates the component with gameObject.AddComponent<M1Massage>(); the implicit C# ctor leaves both private readonly fields null.",
        "M1Massage.Awake() (override lines 193-198) calls LoadTable() (lines 594-642); when Resources/M1Table loads, line 627 executes actions.Add(new M1Action {...}) -> NullReferenceException.",
        "If the table is missing, Begin() (lines 217-239) lines 225-226 write undressPushed[1]=false / undressPushed[0]=false -> NullReferenceException.",
        "Even if those are bypassed, Refresh()/PlayRoutine() iterate 'actions' (line 263 foreach) -> NullReferenceException.",
        "compile_real.py suppresses warning CS0649 (-nowarn:...,CS0649,...), so the missing initialization is invisible in the 0-error/0-marker compile metrics.",
    ],
    "hypothesis_notes_in_override_header": [l.strip() for l in m1_txt.splitlines()[:75] if "HYPOTHESIS" in l][:4],
    "cmp_ctor_note_in_header": [l.strip() for l in m1_txt.splitlines()[:30] if ".ctor" in l],
    "suggested_fix": "Restore the parameterless constructor setting both fields (or use field initializers).",
    "suggested_diff_file": "suggested_fixes/M1Massage_ctor_init.diff",
    "fix_verification": {
        "fixed_file_sha256": fix25["targets"]["M1Massage.cs"]["override_sha256"],
        "after_metrics_unchanged": {k: fix25["after_metrics"][k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers_norm", "markers_total", "hard_markers_total")},
        "clean_targets": fix25["clean_targets"], "override_count": fix25["override_count"],
        "regressions": {"errors": len(fix25["error_regressions_in_other_files"]), "markers": len(fix25["marker_regressions_in_other_files"]), "hard": len(fix25["hard_marker_regressions_in_other_files"])},
    },
    "recommendation": "REJECT/quarantine tam22 M1Massage.cs for wave-3 merged candidate until constructor initialization is restored; re-run merged compile after fix (expected metrics identical, 10898e/19847mk for the 25 verified overrides).",
}
(OUT / "m1massage_ctor_bug.json").write_text(json.dumps(bug, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- tam18 audit
t18 = W / "tam18" / "taming" / "tam18"
man = json.loads((t18 / "evidence" / "manifest.json").read_text(encoding="utf-8"))
blockers = json.loads((t18 / "evidence" / "blockers.json").read_text(encoding="utf-8"))
man_rows = []
for grp in ("evidence_files", "tools"):
    for name, meta in man[grp].items():
        p = t18 / "evidence" / name if grp == "evidence_files" else t18 / "tools" / name
        b = p.read_bytes()
        lf = b.replace(b"\r\n", b"\n")
        crlf = lf.replace(b"\n", b"\r\n")
        cur = hashlib.sha256(b).hexdigest()
        man_rows.append({
            "kind": grp, "name": name,
            "manifest_bytes": meta["bytes"], "manifest_sha256": meta["sha256"],
            "actual_bytes": len(b), "actual_sha256": cur,
            "matches_committed_blob": cur == meta["sha256"],
            "crlf_converted_sha256_matches_manifest": hashlib.sha256(crlf).hexdigest() == meta["sha256"],
            "lf_sha256_matches_manifest": hashlib.sha256(lf).hexdigest() == meta["sha256"],
        })
t18_targets = []
for rel, meta in man["blocked_files"].items():
    bfile = BASE / rel
    t18_targets.append({
        "path": rel,
        "claimed_before_errors": meta["before_errors"], "independent_before_errors": be.get(rel, 0),
        "claimed_before_markers": meta["before_markers"], "independent_before_markers": bm.get(rel, 0),
        "counts_match": meta["before_errors"] == be.get(rel, 0) and meta["before_markers"] == bm.get(rel, 0),
        "claimed_baseline_sha256": meta["sha256_baseline"], "independent_baseline_sha256": sha(bfile),
        "sha_match": meta["sha256_baseline"] == sha(bfile),
        "override_files_present": 0,
    })
t18_audit = {
    "schema": "tam24-agent42-tam18-audit/1",
    "task": "tam18",
    "branch": "origin/agent-6/tam18",
    "report": "reports/taming/tam18.md",
    "verdict": "blocker evidence counts/hashes reproduce independently; manifest hash table is stale for LF-normalized committed blobs (proven CRLF cause); low-severity evidence-integrity finding.",
    "baseline_independent": {"sources": baseline["sources"], "refs": baseline["refs"], "errors": baseline["errors"],
                             "files_with_errors": baseline["files_with_errors"], "files_zero_error": baseline["files_zero_error"],
                             "files_zero_error_zero_markers_true": plus25["baseline_metrics"]["files_zero_error_zero_markers_norm"],
                             "reported_scalar_quirk": baseline["files_zero_error_zero_markers"],
                             "markers_total": plus25["baseline_metrics"]["markers_total"]},
    "targets": t18_targets,
    "override_files_in_repo": 0,
    "blockers_bytes": (t18 / "evidence" / "blockers.json").stat().st_size,
    "blockers_sha256_committed": sha(t18 / "evidence" / "blockers.json"),
    "blockers_per_file": {k: {"status": v.get("status"), "hard_note_count": v.get("hard_note_count"),
                              "unresolved_address_count": len(v.get("unresolved_addresses", {})),
                              "methods_with_loss_notes": len(v.get("methods_with_loss_notes", {})),
                              "best_effort_normalized": v.get("best_effort_normalized")}
                          for k, v in blockers["files"].items()},
    "manifest_findings": {
        "entries_total": len(man_rows),
        "entries_matching_committed_blob": sum(1 for r in man_rows if r["matches_committed_blob"]),
        "entries_mismatched": sum(1 for r in man_rows if not r["matches_committed_blob"]),
        "mismatches_explained_by_crlf": sum(1 for r in man_rows if not r["matches_committed_blob"] and r["crlf_converted_sha256_matches_manifest"]),
        "root_cause": "manifest.json was generated from Windows CRLF working-tree files; git committed LF-normalized blobs (.gitattributes text normalization), so bytes/sha256 differ for text files containing newline changes. Converting committed LF bytes to CRLF reproduces the manifest hash exactly for every mismatched entry.",
        "entries": man_rows,
        "severity": "low",
        "recommended_fix": "hash committed/LF bytes (or set eol=lf for evidence paths) and regenerate manifest.json; counts and blocker content are valid.",
    },
    "board_done": {"agent": 6, "branch": "agent-6/tam18", "report": "reports/taming/tam18.md",
                   "status": "done", "task": "tam18", "ts": "2027-01-01T12:24:26Z"},
}
(OUT / "tam18_audit.json").write_text(json.dumps(t18_audit, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- tam19 audit
t19 = W / "tam19"
t19_base = json.loads((t19 / "taming" / "tam19" / "evidence" / "compile_baseline.json").read_text(encoding="utf-8"))
norm19 = {}
prefixes = set()
for k, v in t19_base["per_file_errors"].items():
    nk = k.replace("\\", "/")
    if "baseline_tree/" in nk:
        prefixes.add(nk.split("baseline_tree/", 1)[0] + "baseline_tree/")
        nk = nk.split("baseline_tree/", 1)[1]
    norm19[nk] = norm19.get(nk, 0) + v
report_txt = (t19 / "reports" / "taming" / "tam19.md").read_text(encoding="utf-8")
cluster_e = ["ResultPanel.cs", "WRMY/Lobby/HStatusPage.cs", "WRMY/Lobby/TimeSlotCard.cs",
             "ArinMood.cs", "WRMY/Lobby/ProfileArinLook.cs", "S1Massage.cs"]
t19_files = sorted(str(p.relative_to(t19)).replace("\\", "/") for p in t19.rglob("*") if p.is_file())
t19_audit = {
    "schema": "tam24-agent42-tam19-audit/1",
    "task": "tam19",
    "branch": "origin/agent-47/tam19",
    "report": "reports/taming/tam19.md",
    "verdict": "INCOMPLETE / NOT ACCEPTABLE AS FINAL: report is an unresolved placeholder (25 lines, 902 chars / 904 bytes) with pending sections; no overrides, no blockers.json, no manifest.json, no before/after verification JSON. Only baseline evidence + tools were pushed. Board done record is 'auto: validated idle delivery'.",
    "report_lines": len(report_txt.splitlines()),
    "report_chars": len(report_txt),
    "report_placeholder_lines": [l for l in report_txt.splitlines() if "pending" in l.lower()],
    "files_on_branch": t19_files,
    "missing_deliverables": ["overrides/ (or documented blockers.json)", "evidence/roslyn/manifest.json",
                             "before/after full-tree verification JSON", "final report sections"],
    "baseline_evidence": {
        "claimed": {k: t19_base.get(k) for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "independent": {"rc": baseline["rc"], "sources": baseline["sources"], "refs": baseline["refs"], "errors": baseline["errors"],
                        "files_with_errors": baseline["files_with_errors"], "files_zero_error": baseline["files_zero_error"],
                        "files_zero_error_zero_markers_true": plus25["baseline_metrics"]["files_zero_error_zero_markers_norm"]},
        "per_file_errors_equal_after_key_normalization": norm19 == baseline["per_file_errors"],
        "per_file_markers_equal": t19_base["per_file_markers"] == baseline["per_file_markers"],
        "error_key_prefix_inconsistency": sorted(prefixes),
        "note": "all per_file_errors keys carry the work-tree prefix while per_file_markers keys are tree-relative; totals and normalized maps match independent baseline exactly (12849e / 111f / 23496mk).",
    },
    "cluster_e_baseline": [{"path": p, "errors": be.get(p, 0), "markers": bm.get(p, 0)} for p in cluster_e],
    "cluster_e_totals": {"errors": sum(be.get(p, 0) for p in cluster_e), "markers": sum(bm.get(p, 0) for p in cluster_e)},
    "board_done": {"agent": 47, "branch": "agent-47/tam19", "report": "reports/taming/tam19.md",
                   "progress": 100, "status": "done", "task": "tam19", "ts": "2027-01-01T14:18:05Z",
                   "note": "auto: validated idle delivery"},
    "recommendation": "Reopen/reassign tam19 before wave-3 closeout: 6 cluster-E files (1178 errors / 1926 markers) have no override and no blocker evidence; placeholder report violates acceptance.",
}
(OUT / "tam19_audit.json").write_text(json.dumps(t19_audit, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- semantic summary
missing_non_generated = 0
stubbed = []
for rel, e in semantic["per_file"].items():
    for m in e["missing_methods"]:
        key = m["key"]
        name = key.split("::")[-1].split("(")[0]
        if "_003C" in key or name.startswith("<") or "d__" in key:
            continue
        if name not in (OV / rel).read_text(encoding="utf-8", errors="replace"):
            missing_non_generated += 1
    for s in e["stubbed_methods"]:
        stubbed.append({"path": rel, "key": s["key"], "baseline_body": s["baseline_body"], "override_body": s["override_body"]})
sem_summary = {
    "schema": "tam24-agent42-semantic-summary/1",
    "scope": "25 verified tam22 overrides (24 owner + OpeningIntro) vs wave-3 baseline + ILSpy decompile",
    "files": len(semantic["per_file"]),
    "real_non_generated_missing_methods": missing_non_generated,
    "note_missing_methods": "all remaining missing methods are compiler-generated nested iterator state machines (<X>d__N) rewritten as C# yield methods; original non-generated methods/ctors/properties/fields all present by name (0 missing after filtering).",
    "missing_field_false_positives_auto_events": [
        "LanguageManager::m_OnLanguageChanged replaced by public static event Action OnLanguageChanged (auto-event backing field)",
        "MapManager::m_Arrived replaced by public event Action<Vector2> Arrived (auto-event backing field)",
        "EroUnlocks::m_Changed replaced by public static event Action Changed (auto-event backing field)",
    ],
    "stubbed_or_trivial_methods": stubbed,
    "stubbed_method_classification": {
        "compiler_generated_iterator_Reset": [
            "Lobby/DateSkip/DateSkipController.cs <RunSkip>d__54 IEnumerator.Reset(): throw NotSupportedException (standard compiler-generated iterator stub)",
            "MapManager.cs <MoveCoroutine>d__74 IEnumerator.Reset(): throw NotSupportedException (standard compiler-generated iterator stub)",
        ],
        "false_positive_empty_ctor": [
            "MapManager.cs public MapManager(): empty explicit ctor; all lifted ctor field stores were moved to field initializers (moveDuration=2f, lobby=(0,0), hall=(-650,-269), landryRoom=(-169,-447)) which are present at lines 296/313 and comments lines 817-819",
        ],
        "real_defects_in_this_scan": 0,
        "note": "the M1Massage missing-ctor defect was found by the constructor/field-initializer audit (check_field_inits.py), not by the method-body scan; see m1massage_ctor_bug.json.",
    },
    "constructor_initialization_defect": {
        "path": "M1Massage.cs",
        "fields": ["actions", "undressPushed"],
        "baseline": "public M1Massage(): actions = new List<M1Action>(); undressPushed = new bool[2]();",
        "override": "readonly fields declared with no initializer and no constructor -> null at runtime",
        "evidence_file": "evidence/m1massage_ctor_bug.json",
    },
    "resolved_raw_bit_fields_documented_in_overrides": {
        "note": "Cpp2IL raw-bit ctor constants were resolved to concrete values in override field initializers (with HYPOTHESIS/recovery comments where inferred)",
        "files": sorted(field_inits.keys()),
    },
    "hypothesis_lines_total": sum(t["hypothesis_lines"] for t in plus25["targets"].values()),
    "per_file_hypothesis_lines": {k: v["hypothesis_lines"] for k, v in plus25["targets"].items() if v["hypothesis_lines"]},
    "all_overrides_have_hypothesis_labels": all(t["hypothesis_lines"] > 0 for t in plus25["targets"].values()),
    "hard_or_active_markers_in_overrides": 0,
}
(OUT / "semantic_audit_summary.json").write_text(json.dumps(sem_summary, indent=1), encoding="utf-8")
print("wrote:", [p.name for p in sorted(OUT.glob("*.json"))])

#!/usr/bin/env python3
"""Final-branch (agent-59/tam02 @39551715) honesty/logic scan for agent-20."""
import hashlib, json, os, re, shutil, subprocess
from pathlib import Path

REPO = Path(r"C:\dgps4-a20\repo")
EV = REPO / "taming" / "tam02" / "agent-20" / "evidence"
N7 = Path(r"C:\taming\newpass7")
R20 = Path(r"C:\taming\raw20")
TMP = Path(r"C:\taming")
BRANCH = "origin/agent-59/tam02"
P = "taming/overrides/Assets/Scripts/Assembly-CSharp/"
W = "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/"


def gb(args):
    return subprocess.run(["git", "-C", str(REPO)] + args, capture_output=True).stdout


def gt(args):
    return gb(args).decode("utf-8", "replace")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def crlf(b):
    return b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def markers(t):
    return {
        "IL_": t.count("//IL_"),
        "NoteDecompilerIssue": t.count("NoteDecompilerIssue"),
        "MethodNotFound": t.count("Method not found @"),
    }


branch = gb(["rev-parse", BRANCH]).decode().strip()
manifest = json.loads(gt(["show", f"{BRANCH}:taming/tam02/evidence/manifest.json"]))
rows = {r["path"]: r for r in manifest["files"]}
ov = sorted(x[len(P):] for x in gt(["ls-tree", "-r", "--name-only", BRANCH, P.rstrip("/")]).splitlines()
            if x.startswith(P) and x.endswith(".cs"))
wip = sorted(x[len(W):] for x in gt(["ls-tree", "-r", "--name-only", BRANCH, W.rstrip("/")]).splitlines()
             if x.startswith(W) and x.endswith(".cs"))

ov_blobs = {rel: gb(["show", f"{BRANCH}:{P}{rel}"]) for rel in ov}
wip_blobs = {rel: gb(["show", f"{BRANCH}:{W}{rel}"]) for rel in wip}

n7 = {p.relative_to(N7).as_posix(): p.read_bytes() for p in N7.rglob("*.cs")}
r20 = {p.relative_to(R20).as_posix(): p.read_bytes() for p in R20.rglob("*.cs")}

ov_same_n7 = [r for r in ov if sha(ov_blobs[r]) == sha(n7[r])]
wip_same_n7 = [r for r in wip if sha(wip_blobs[r]) == sha(n7[r])]
raw_match_n7 = [rel for rel, r in rows.items() if r["sha256_raw"] == sha(n7[rel])]
raw_match_r20 = [rel for rel, r in rows.items() if rel in r20 and r["sha256_raw"] == sha(r20[rel])]
raw_match_neither = sorted(rel for rel in rows if rel not in raw_match_n7 and rel not in raw_match_r20)

# override repaired hashes: exact blob vs CRLF-normalized
sha_lf_mismatch = []
sha_crlf_mismatch = []
for rel in ov:
    want = rows[rel]["sha256_repaired"]
    h_lf = sha(ov_blobs[rel])
    h_crlf = sha(crlf(ov_blobs[rel]))
    if h_lf != want:
        sha_lf_mismatch.append({"path": rel, "manifest": want, "blob_lf": h_lf,
                                "blob_crlf": h_crlf, "matches_crlf": h_crlf == want,
                                "matches_lf": False})
    if h_crlf != want and h_lf == want:
        sha_crlf_mismatch.append(rel)

# wip repaired hashes
wip_sha_lf_mismatch = []
for rel in wip:
    want = rows[rel]["sha256_repaired"]
    h_lf = sha(wip_blobs[rel])
    if h_lf != want:
        wip_sha_lf_mismatch.append({"path": rel, "manifest": want, "blob_lf": h_lf,
                                    "blob_crlf": sha(crlf(wip_blobs[rel])),
                                    "matches_crlf": sha(crlf(wip_blobs[rel])) == want})

# markers and placeholder scan on overrides
marker_files = []
placeholder_counts = {k: 0 for k in ("NoteDecompilerIssue", "Method not found @", "Dummy class",
                                      "NotImplementedException", "throw null", "TODO", "FIXME",
                                      "NotSupportedException")}
placeholder_files = {k: [] for k in placeholder_counts}
nse_non_reset = []
uncertain = []
unc_re = re.compile(r"UNRESOLVED|cannot be recovered|could not be recovered|lost by Cpp2IL|lost in|"
                    r"hypothes|placehold|best guess|approximat|not recoverable|unrecoverable|TODO|FIXME", re.I)
for rel in ov:
    t = ov_blobs[rel].decode("utf-8", "replace")
    mk = markers(t)
    if sum(mk.values()):
        marker_files.append({"path": rel, "status": rows[rel]["status"], **mk})
    for pat in placeholder_counts:
        c = t.count(pat)
        if c:
            placeholder_counts[pat] += c
            placeholder_files[pat].append({"path": rel, "count": c})
    for m in re.finditer(r"throw new NotSupportedException\(\)", t):
        if "Reset" not in t[max(0, m.start() - 120):m.start()]:
            nse_non_reset.append(rel)
    ls = [(i + 1, l.strip()[:200]) for i, l in enumerate(t.splitlines()) if unc_re.search(l)]
    if ls:
        uncertain.append({"path": rel, "lines": ls})

# report-stated evidence hashes vs committed blobs (from reports/taming/tam02.md)
report = gt(["show", f"{BRANCH}:reports/taming/tam02.md"])
claim_re = re.compile(r"`([\w./-]+)`\s*\((?:([\d,]+) B, )?sha256 `([0-9a-f]{64})`")
report_hashes = []
for m in claim_re.finditer(report):
    rel = "taming/tam02/evidence/" + m.group(1)
    size = int(m.group(2).replace(",", "")) if m.group(2) else None
    claim = m.group(3)
    if not gb(["ls-tree", "-r", "--name-only", BRANCH, rel]).strip():
        report_hashes.append({"path": rel, "claimed_bytes": size, "claimed_sha256": claim,
                              "committed": False})
        continue
    b = gb(["show", f"{BRANCH}:{rel}"])
    report_hashes.append({
        "path": rel, "claimed_bytes": size, "claimed_sha256": claim, "committed": True,
        "blob_bytes": len(b), "blob_sha256": sha(b),
        "crlf_bytes": len(crlf(b)), "crlf_sha256": sha(crlf(b)),
        "claim_matches_blob": sha(b) == claim and (size is None or len(b) == size),
        "claim_matches_crlf": sha(crlf(b)) == claim and (size is None or len(crlf(b)) == size),
    })

# fill audit summary from audit20 final report
au = json.loads((TMP / "audit20_final_report.json").read_text(encoding="utf-8"))
flagged = []
for r in au["results"]:
    if r["gutted"] or r["missingMembers"] or r["missingTypes"] or r["extraTypes"] or r["parseErrors"]:
        flagged.append({k: r[k] for k in ("path", "parseErrors", "gutted", "missingMembers",
                                          "missingTypes", "extraTypes", "stubCount")})
(EV / "audit_flagged_final.json").write_text(json.dumps({
    "note": "audit20 on 228 final override files vs newpass7; missingTypes are mostly compiler-generated "
            "iterator state machines; missingMembers are implicit default ctors / event backing fields; "
            "gutted = override body weight<=2 vs reference weight>=8.",
    "files": au["files"], "flagged": au["flagged"], "results": flagged}, indent=1), encoding="utf-8")

# final check json copy (renamed to final branch tip)
src = json.loads((TMP / "final20_report.json").read_text(encoding="utf-8"))
(EV / "final_check_39551715.json").write_text(json.dumps(src, indent=1), encoding="utf-8")

# truth table for MassageState IL pattern
def formula(r):
    M = (1 << 32) - 1
    def s32(x):
        x &= M
        return x - (1 << 32) if x >= 1 << 31 else x
    obj = s32(r - 3)
    num = s32(r) ^ 3
    num2 = s32(r) ^ obj
    flag = s32((num & num2) & M) < 0
    flag2 = obj < 0
    flag3 = obj == 0
    flag4 = flag2 == flag
    return (not flag3) and flag4

tt_bad = [r for r in range(-100000, 100001) if formula(r) != (r > 3)]

# raw baseline / status breakdown
from collections import Counter
status_counts = Counter(r["status"] for r in manifest["files"])
ov_same_status = Counter(rows[r]["status"] for r in ov_same_n7)
wip_same_status = Counter(rows[r]["status"] for r in wip_same_n7)
ov_same_changed = [r for r in ov_same_n7 if rows[r]["changed"]]
manifest_err_mismatch = src["integrated_compile"]["per_file_mismatches_vs_manifest"]

scan = {
    "branch": BRANCH, "tip": branch,
    "manifest_compile": manifest["compile"],
    "manifest_counts": dict(status_counts),
    "override_count": len(ov), "wip_count": len(wip),
    "baseline_analysis": {
        "newpass7_files": len(n7), "raw20_files": len(r20),
        "manifest_raw_matches_newpass7": len(raw_match_n7),
        "manifest_raw_matches_raw20": len(raw_match_r20),
        "manifest_raw_matches_neither": raw_match_neither,
        "note": "196 rows differ between newpass7 (scripts artifact) and raw20 (export artifact "
                "ExportedProject/Assets/Scripts/Assembly-CSharp).",
        "overrides_identical_to_newpass7": len(ov_same_n7),
        "overrides_identical_to_newpass7_status_breakdown": dict(ov_same_status),
        "overrides_identical_to_newpass7_but_changed_true": ov_same_changed,
        "overrides_genuinely_different_from_newpass7": len(ov) - len(ov_same_n7),
        "wip_identical_to_newpass7": len(wip_same_n7),
        "wip_identical_to_newpass7_status_breakdown": dict(wip_same_status),
        "wip_genuinely_different_from_newpass7": len(wip) - len(wip_same_n7),
        "genuinely_modified_files_vs_newpass7": (len(ov) - len(ov_same_n7)) + (len(wip) - len(wip_same_n7)),
    },
    "hash_portability": {
        "override_manifest_repaired_sha_mismatches_vs_git_blob": sha_lf_mismatch,
        "override_manifest_repaired_sha_matches_crlf_only": len(sha_crlf_mismatch),
        "wip_manifest_repaired_sha_mismatches_vs_git_blob": wip_sha_lf_mismatch,
        "report_evidence_hash_vs_blob": report_hashes,
    },
    "markers_and_placeholders": {
        "override_files_with_markers": marker_files,
        "placeholder_counts_in_228_overrides": placeholder_counts,
        "placeholder_files": placeholder_files,
        "not_supported_exception_not_in_enumerator_reset": nse_non_reset,
        "uncertainty_keyword_files": uncertain,
    },
    "compiled_integrated_168ref": {
        "errors": src["integrated_compile"]["errors"],
        "files_with_errors": src["integrated_compile"]["files_with_errors"],
        "files_zero_error": src["integrated_compile"]["files_zero_error"],
        "override_files_with_errors": src["integrated_compile"]["override_files_with_errors"],
        "manifest_per_file_mismatches": manifest_err_mismatch,
        "manifest_marker_mismatches": src["integrated_compile"]["marker_mismatches_vs_manifest"],
    },
    "override_only_168ref": src["override_only_compile"],
    "logic_audit": {
        "massage_state_il_formula_equals_strict_gt3": not tt_bad,
        "massage_state_truth_table_mismatches": len(tt_bad),
        "shipped_massage_state_override_expressions": [
            "IsRageOver => rageCount >= 3", "IsSessionOver tail: return rageCount >= 3"],
        "outfit_turn_effects_get_always_returns_null": True,
    },
    "audit20": {"files": au["files"], "flagged": au["flagged"],
                "parse_error_files": sum(1 for r in au["results"] if r["parseErrors"]),
                "gutted_files": sorted(r["path"] for r in au["results"] if r["gutted"]),
                "gutted_member_count": sum(len(r["gutted"]) for r in au["results"])},
}

(EV / "final_scan_39551715.json").write_text(json.dumps(scan, indent=1), encoding="utf-8")
print("written", (EV / "final_scan_39551715.json").stat().st_size)
print(json.dumps({
    "tip": branch, "override_count": len(ov), "wip_count": len(wip),
    "ov_same_n7": len(ov_same_n7), "wip_same_n7": len(wip_same_n7),
    "raw_matches_n7": len(raw_match_n7), "raw_matches_r20": len(raw_match_r20),
    "sha_lf_mismatch": len(sha_lf_mismatch), "wip_sha_lf_mismatch": len(wip_sha_lf_mismatch),
    "report_hash_rows": len(report_hashes),
    "report_hash_matches_blob": sum(1 for x in report_hashes if x.get("claim_matches_blob")),
    "report_hash_matches_crlf": sum(1 for x in report_hashes if x.get("claim_matches_crlf")),
    "report_hash_missing": [x["path"] for x in report_hashes if not x.get("committed", True)],
    "marker_files": [(m["path"], m["IL_"], m["NoteDecompilerIssue"], m["MethodNotFound"]) for m in marker_files],
    "uncertainty_files": len(uncertain),
    "placeholder_counts": placeholder_counts,
    "gutted_files": scan["audit20"]["gutted_files"],
    "gutted_members": scan["audit20"]["gutted_member_count"],
    "tt_bad": len(tt_bad),
}, indent=1))

#!/usr/bin/env python3
"""Independent verification of agent-56/tam23 final 33-override delivery (helper agent-54)."""
import collections, hashlib, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a54")
V = ROOT / "work" / "tam23" / "verify"
BASE_JSON = V / "baseline_a54.json"
FINAL_JSON = V / "final_a54.json"
OWNER_VERIFY = V / "owner_final_verify.json"
OWNER_MANIFEST = V / "owner_manifest.json"
OWNER_BLOCKERS = V / "owner_blockers.json"
OVERRIDES = V / "taming" / "tam23" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
REPO = ROOT / "repo"

MARKS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
ARTIFACTS = (
    "(string)(object)new NullReferenceException", "(object)new NullReferenceException",
    "6442450944", "(nint)0 == 0", "(nint)0 != 0", "throw new NullReferenceException",
)

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def git(*args):
    return subprocess.run(["git", "-C", str(REPO)] + list(args), capture_output=True)

def scan(p):
    txt = Path(p).read_text(encoding="utf-8", errors="replace")
    return {
        "sha256": sha(p),
        "bytes": Path(p).stat().st_size,
        "lines": txt.count("\n") + 1,
        "markers_il": txt.count("//IL_"),
        "markers_note": txt.count("NoteDecompilerIssue"),
        "markers_notfound": txt.count("Method not found @"),
        "active_markers": sum(txt.count(m) for m in MARKS),
        "hard_markers": sum(txt.count(m) for m in HARD),
        "hypothesis_tags": txt.count("HYPOTHESIS"),
        "artifacts": {a: txt.count(a) for a in ARTIFACTS if txt.count(a)},
        "artifacts_code_lines": {a: sum(1 for ln in txt.splitlines() if a in ln and not ln.strip().startswith("//")) for a in ARTIFACTS if any(a in ln and not ln.strip().startswith("//") for ln in txt.splitlines())},
    }

b = json.loads(BASE_JSON.read_text(encoding="utf-8"))
f = json.loads(FINAL_JSON.read_text(encoding="utf-8"))
ov = json.loads(OWNER_VERIFY.read_text(encoding="utf-8"))
om = json.loads(OWNER_MANIFEST.read_text(encoding="utf-8"))
bl = json.loads(OWNER_BLOCKERS.read_text(encoding="utf-8"))

be = {k.replace("\\", "/"): v for k, v in b["per_file_errors"].items()}
fe = {k.replace("\\", "/"): v for k, v in f["per_file_errors"].items()}
bm = {k.replace("\\", "/"): v for k, v in b["per_file_markers"].items()}
fm = {k.replace("\\", "/"): v for k, v in f["per_file_markers"].items()}
assert set(bm) == set(fm) and len(bm) == 388, (len(bm), len(fm))

def zero_zero(e, m):
    return sorted(k for k in m if e.get(k, 0) == 0 and m[k] == 0)

def zero_err(e, m):
    return sorted(k for k in m if e.get(k, 0) == 0)

raw_targets = om.get("targets", {})
tmap = {}
if isinstance(raw_targets, dict):
    for k, v in raw_targets.items():
        if v.get("status") == "CLEAN_OVERRIDE" or v.get("override_delivered"):
            tmap[k] = v
elif isinstance(raw_targets, list):
    for v in raw_targets:
        if isinstance(v, dict) and (v.get("status") == "CLEAN_OVERRIDE" or v.get("override_delivered")):
            tmap[v.get("path") or v.get("file")] = v
if not tmap:
    raise SystemExit("no clean targets parsed from manifest")

res = {"schema": "a54-tam23-independent-verify/1"}
res["baseline"] = {
    "errors": b["errors"], "files_with_errors": b["files_with_errors"],
    "files_zero_error": b["files_zero_error"], "markers_total": sum(bm.values()),
    "zero_error": len(zero_err(be, bm)), "zero_error_zero_markers": len(zero_zero(be, bm)),
    "zero_error_nonzero_markers": [(k, bm[k]) for k in sorted(bm) if be.get(k, 0) == 0 and bm[k] > 0],
    "compile_real_summary_zero_zero": b["files_zero_error_zero_markers"],
}
res["final"] = {
    "errors": f["errors"], "files_with_errors": f["files_with_errors"],
    "files_zero_error": f["files_zero_error"], "markers_total": sum(fm.values()),
    "zero_error": len(zero_err(fe, fm)), "zero_error_zero_markers": len(zero_zero(fe, fm)),
    "compile_real_summary_zero_zero": f["files_zero_error_zero_markers"],
}
res["owner_final_summary"] = {"after": ov["after"], "before": ov["before"], "total_delta": ov["total_delta"]}
res["summary_matches_owner"] = {
    "errors": f["errors"] == ov["after"]["errors"],
    "files_with_errors": f["files_with_errors"] == ov["after"]["files_with_errors"],
    "files_zero_error": f["files_zero_error"] == ov["after"]["files_zero_error"],
    "markers_total": sum(fm.values()) == ov["after"]["markers_total"],
}

# per-file target results
tres = {}
bad_targets = []
for rel in sorted(tmap):
    o = tmap[rel]
    p = OVERRIDES / rel
    s = scan(p) if p.exists() else None
    be_n, fe_n = be.get(rel, 0), fe.get(rel, 0)
    bm_n, fm_n = bm.get(rel, 0), fm.get(rel, 0)
    rec = {
        "before_errors": be_n, "after_errors": fe_n, "before_markers": bm_n, "after_markers": fm_n,
        "delta_errors": fe_n - be_n, "delta_markers": fm_n - bm_n,
        "sha256_override": s["sha256"] if s else None,
        "sha256_owner_verify": o.get("sha256_override") or o.get("sha256"),
        "sha256_match": bool(s and s["sha256"] == (o.get("sha256_override") or o.get("sha256"))),
        "clean_0e_0mk": fe_n == 0 and fm_n == 0,
        "scan": s,
    }
    if not (rec["clean_0e_0mk"] and rec["sha256_match"]):
        bad_targets.append(rel)
    tres[rel] = rec
res["targets"] = tres
res["targets_count"] = len(tres)
res["bad_targets"] = bad_targets
res["overrides_on_disk"] = sorted(p.relative_to(OVERRIDES).as_posix() for p in OVERRIDES.rglob("*.cs"))

# non-target changes
nt = {}
for k in sorted(set(be) | set(fe)):
    if k in tres:
        continue
    de = fe.get(k, 0) - be.get(k, 0)
    dm = fm.get(k, 0) - bm.get(k, 0)
    if de or dm:
        nt[k] = {"before_errors": be.get(k, 0), "after_errors": fe.get(k, 0), "delta_errors": de,
                 "before_markers": bm.get(k, 0), "after_markers": fm.get(k, 0), "delta_markers": dm}
res["non_target_changes"] = nt
res["regressions"] = {k: v for k, v in nt.items() if v["delta_errors"] > 0}
res["marker_regressions"] = {k: v for k, v in nt.items() if v["delta_markers"] > 0}
res["total_delta_errors"] = f["errors"] - b["errors"]
res["total_delta_markers"] = sum(fm.values()) - sum(bm.values())
tde = sum(r["delta_errors"] for r in tres.values())
tdm = sum(r["delta_markers"] for r in tres.values())
ntde = sum(v["delta_errors"] for v in nt.values())
ntdm = sum(v["delta_markers"] for v in nt.values())
res["conservation"] = {
    "target_delta_errors": tde, "non_target_delta_errors": ntde, "total_delta_errors": res["total_delta_errors"],
    "conserved_errors": tde + ntde == res["total_delta_errors"],
    "target_delta_markers": tdm, "non_target_delta_markers": ntdm, "total_delta_markers": res["total_delta_markers"],
    "conserved_markers": tdm + ntdm == res["total_delta_markers"],
    "owner_target_delta_errors": om["result"]["fixed_errors"],
    "owner_target_delta_markers": om["result"]["fixed_markers"],
}

# blocked files must still be at baseline counts in final tree
blocked = {}
for rel, info in bl["blocked"].items():
    blocked[rel] = {
        "status": info["status"],
        "in_overrides": (OVERRIDES / rel).exists(),
        "before_errors": info["baseline_errors"], "after_errors": fe.get(rel, 0),
        "before_markers": info["baseline_markers"], "after_markers": fm.get(rel, 0),
        "unchanged_from_baseline": fe.get(rel, 0) == info["baseline_errors"] and fm.get(rel, 0) == info["baseline_markers"],
    }
res["blocked"] = blocked

# hard marker count on final tree
hard = {}
for p in sorted((V / "final_src").rglob("*.cs")):
    txt = p.read_text(encoding="utf-8", errors="replace")
    c = sum(txt.count(m) for m in HARD)
    if c:
        hard[p.relative_to(V / "final_src").as_posix()] = c
res["hard_markers"] = {"total": sum(hard.values()), "files": hard}

# artifact scan across all 33 overrides
art = {k: v["scan"]["artifacts"] for k, v in tres.items() if v["scan"] and v["scan"]["artifacts"]}
res["override_artifacts"] = art
res["override_artifacts_code_lines"] = {k: v["scan"]["artifacts_code_lines"] for k, v in tres.items() if v["scan"] and v["scan"]["artifacts_code_lines"]}
res["override_markers_nonzero"] = {k: v["scan"]["active_markers"] for k, v in tres.items() if v["scan"] and v["scan"]["active_markers"]}
res["override_hypothesis_zero"] = sorted(k for k, v in tres.items() if v["scan"] and v["scan"]["hypothesis_tags"] == 0)
res["override_hypothesis_counts"] = {k: v["scan"]["hypothesis_tags"] for k, v in tres.items() if v["scan"]}

# a54 attribution: compare owner override bytes vs origin/agent-54/help-tam23 helper files
A54 = [
 "ActionOrderManager.cs", "CharacterInteractionMenu.cs", "PoseChangeTalk.cs",
 "LockerMiniGame/LockerLobbyReturn.cs", "Reception/Controllers/TouchRefuseCoverRules.cs",
 "WRMY/Lobby/LobbyEasterEggs.cs", "WRMY/Lobby/MapClickGuard.cs",
]
REJECTED = [
 "WRMY/Lobby/MeasureBody.cs", "Reception/Controllers/DanaArmSelector.cs", "Reception/Utils/GuestDebugUI.cs",
]
a54 = {}
for rel in A54:
    p = OVERRIDES / rel
    r = git("show", "origin/agent-54/help-tam23:taming/tam23/helpers/agent-54/Assets/Scripts/Assembly-CSharp/" + rel)
    mine = r.stdout if r.returncode == 0 else b""
    owner_bytes = p.read_bytes()
    same = mine == owner_bytes
    rec = {"owner_sha256": sha(p), "a54_branch_sha256": hashlib.sha256(mine).hexdigest() if mine else None,
           "byte_identical": same}
    if not same and mine:
        a = mine.decode("utf-8", "replace").splitlines()
        c = owner_bytes.decode("utf-8", "replace").splitlines()
        import difflib
        d = list(difflib.unified_diff(a, c, lineterm="", n=0))
        rec["diff_lines"] = d[:60]
        rec["diff_added"] = sum(1 for l in d if l.startswith("+") and not l.startswith("+++"))
        rec["diff_removed"] = sum(1 for l in d if l.startswith("-") and not l.startswith("---"))
        # logic-only check: strip comment lines and blank lines
        def code(lines):
            return [l.strip() for l in lines if l.strip() and not l.strip().startswith("//")]
        rec["code_lines_identical"] = code(a) == code(c)
    a54[rel] = rec
res["a54_attribution"] = a54
res["a54_rejected_absent_from_owner_overrides"] = {r: not (OVERRIDES / r).exists() for r in REJECTED}

(V / "a54_verify_final.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

# console summary
print("baseline:", res["baseline"]["errors"], res["baseline"]["files_with_errors"], "ze", res["baseline"]["zero_error"], "zz", res["baseline"]["zero_error_zero_markers"], "mk", res["baseline"]["markers_total"])
print("final   :", res["final"]["errors"], res["final"]["files_with_errors"], "ze", res["final"]["zero_error"], "zz", res["final"]["zero_error_zero_markers"], "mk", res["final"]["markers_total"])
print("summary_matches_owner:", res["summary_matches_owner"])
print("targets:", res["targets_count"], "bad:", res["bad_targets"])
print("non_target_changes:", {k: (v["delta_errors"], v["delta_markers"]) for k, v in nt.items()})
print("regressions:", res["regressions"], "marker_reg:", res["marker_regressions"])
print("total delta:", res["total_delta_errors"], res["total_delta_markers"])
print("conservation:", res["conservation"])
print("blocked:", {k: (v["in_overrides"], v["after_errors"], v["after_markers"], v["unchanged_from_baseline"]) for k, v in blocked.items()})
print("hard:", res["hard_markers"]["total"], "artifacts:", list(art)[:10])
print("markers_nonzero_overrides:", res["override_markers_nonzero"])
print("hyp0:", res["override_hypothesis_zero"])
print("a54 attribution:", {k: (v["byte_identical"], v.get("diff_added"), v.get("diff_removed"), v.get("code_lines_identical")) for k, v in a54.items()})
print("a54 rejected absent:", res["a54_rejected_absent_from_owner_overrides"])

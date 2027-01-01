#!/usr/bin/env python3
"""agent-42 tam10 helper: build independent acceptance evidence from cold compiles."""
import hashlib, json, os, re, sys
from pathlib import Path

T = Path(r"C:\taming")
OUT = T / "a42_evidence"
OUT.mkdir(exist_ok=True)

TARGETS = [
    "ActionOrderManager.cs",
    "ArinIdleTalk.cs",
    "ConfirmWindowManager.cs",
    "CharacterInteractionMenu.cs",
    "MTimingBar.cs",
    "Reception/Utils/DanaVoiceManager.cs",
    "Reception/Controllers/CommandRegistry.cs",
    "Reception/Controllers/DanaController.cs",
    "Reception/Controllers/OrderMenuBuilder.cs",
    "Reception/Data/CommandDefinition.cs",
    "Reception/UI/CommandBox.cs",
    "LockerMiniGame/WomenRoomGate.cs",
]

def load(tree, name):
    d = json.loads((T / name).read_text(encoding="utf-8"))
    def norm(m):
        out = {}
        for k, v in m.items():
            kk = k.replace("\\", "/")
            marker = "/" + tree + "/"
            i = kk.find(marker)
            if i >= 0:
                kk = kk[i + len(marker):]
            elif kk.startswith(tree + "/"):
                kk = kk[len(tree) + 1:]
            out[kk] = v
        return out
    return {
        "totals": {k: d[k] for k in ("sources", "refs", "errors", "files_with_errors",
                                      "files_zero_error", "files_zero_error_zero_markers")},
        "per_file_errors": norm(d["per_file_errors"]),
        "per_file_markers": norm(d["per_file_markers"]),
        "per_code": d.get("per_code", {}),
    }

raw = load("combined", "a42_combined.json")
c9 = load("cand_a42", "a42_cand9.json")
c29 = load("cand_a29", "a42_cand29.json")

def targets_table(a, b):
    rows = []
    for t in TARGETS:
        rows.append({
            "file": t,
            "before_errors": a["per_file_errors"].get(t, 0),
            "before_markers": a["per_file_markers"].get(t, 0),
            "after_errors": b["per_file_errors"].get(t, 0),
            "after_markers": b["per_file_markers"].get(t, 0),
        })
    return rows

def regression_check(a, b):
    diffs = []
    for k in sorted(set(a["per_file_errors"]) | set(b["per_file_errors"]) |
                    set(a["per_file_markers"]) | set(b["per_file_markers"])):
        if k in TARGETS:
            continue
        be, ae = a["per_file_errors"].get(k, 0), b["per_file_errors"].get(k, 0)
        bm, am = a["per_file_markers"].get(k, 0), b["per_file_markers"].get(k, 0)
        if be != ae or bm != am:
            diffs.append({"file": k, "before_err": be, "after_err": ae,
                          "before_mark": bm, "after_mark": am})
    return diffs

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def fileinfo(p):
    b = Path(p).read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
            "lines": b.count(b"\n"), "crlf": b.count(b"\r\n")}

owner_base = T / "owner_ov/taming/overrides/Assets/Scripts/Assembly-CSharp"
a29_base = T / "a29_ov/taming/tam10/helpers/agent-29/Assets/Scripts/Assembly-CSharp"
files = {}
for t in TARGETS:
    if t == "ActionOrderManager.cs":
        files[t] = {"owner_branch": fileinfo(T / "a9_latest_AOM.cs"),
                    "a29_fixed": fileinfo(a29_base / t)}
    else:
        files[t] = {"owner_branch": fileinfo(owner_base / t)}

res = {
    "schema": "tam10-acceptance-evidence-v1",
    "generated_by": "agent-42 (tam10 helper)",
    "tool": "C:/taming/tools/compile_real.py (Roslyn csc, 388 sources, 167 refs)",
    "trees": {
        "raw_pass5_before": raw["totals"],
        "candidate_owner_aom": c9["totals"],
        "candidate_a29_fixed_aom": c29["totals"],
    },
    "targets_before_vs_owner_candidate": targets_table(raw, c9),
    "regressions_owner_candidate": regression_check(raw, c9),
    "regressions_a29_candidate": regression_check(raw, c29),
    "a29_vs_owner_tree_diff": regression_check(c9, c29),
    "totals_delta_owner": {
        "errors": c9["totals"]["errors"] - raw["totals"]["errors"],
        "files_with_errors": c9["totals"]["files_with_errors"] - raw["totals"]["files_with_errors"],
        "files_zero_error": c9["totals"]["files_zero_error"] - raw["totals"]["files_zero_error"],
        "files_zero_error_zero_markers": c9["totals"]["files_zero_error_zero_markers"] - raw["totals"]["files_zero_error_zero_markers"],
        "markers": sum(c9["per_file_markers"].values()) - sum(raw["per_file_markers"].values()),
    },
    "marker_totals": {
        "raw": sum(raw["per_file_markers"].values()),
        "owner_candidate": sum(c9["per_file_markers"].values()),
        "a29_candidate": sum(c29["per_file_markers"].values()),
    },
    "files": files,
}
(OUT / "before.json").write_text(json.dumps({
    "totals": raw["totals"],
    "marker_total": sum(raw["per_file_markers"].values()),
    "targets": [{"file": t, "errors": raw["per_file_errors"].get(t, 0),
                 "markers": raw["per_file_markers"].get(t, 0)} for t in TARGETS],
    "per_file_errors": raw["per_file_errors"],
    "per_file_markers": raw["per_file_markers"],
}, indent=1), encoding="utf-8")
(OUT / "after.json").write_text(json.dumps({
    "totals": c9["totals"],
    "marker_total": sum(c9["per_file_markers"].values()),
    "targets": [{"file": t, "errors": c9["per_file_errors"].get(t, 0),
                 "markers": c9["per_file_markers"].get(t, 0)} for t in TARGETS],
    "per_file_errors": c9["per_file_errors"],
    "per_file_markers": c9["per_file_markers"],
}, indent=1), encoding="utf-8")
(OUT / "verification.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

lines = []
lines.append("agent-42 tam10 independent cold verification (compile_real.py, Roslyn csc)")
lines.append("")
for label, d in [("RAW pass5 combined", raw), ("owner candidate (11 overrides + owner AOM 2ddca348)", c9),
                 ("a29-fixed candidate (11 overrides + a29 AOM cb1c89c8)", c29)]:
    t = d["totals"]
    lines.append(f"{label}: errors={t['errors']} files_with_errors={t['files_with_errors']} "
                 f"zero_error={t['files_zero_error']} zero_error_zero_markers={t['files_zero_error_zero_markers']} "
                 f"marker_total={sum(d['per_file_markers'].values())}")
lines.append("")
lines.append(f"{'target file':52s} {'before e/m':>12s} {'owner e/m':>10s} {'a29 e/m':>9s}")
for r in targets_table(raw, c9):
    t = r["file"]
    lines.append(f"{t:52s} {r['before_errors']:4d}/{r['before_markers']:<4d}   "
                 f"{r['after_errors']:3d}/{r['after_markers']:<3d}   "
                 f"{c29['per_file_errors'].get(t,0):3d}/{c29['per_file_markers'].get(t,0):<3d}")
lines.append("")
lines.append(f"regressions (non-target files) owner candidate: {len(regression_check(raw, c9))}")
lines.append(f"regressions (non-target files) a29 candidate: {len(regression_check(raw, c29))}")
lines.append(f"a29 vs owner candidate tree diff (non-target files): {len(regression_check(c9, c29))}")
lines.append("")
lines.append("sha256 overrides:")
for t, info in files.items():
    lines.append(f"  {t}: owner={info['owner_branch']['sha256']} ({info['owner_branch']['bytes']}B, {info['owner_branch']['lines']} lines)")
    if "a29_fixed" in info:
        lines.append(f"  {'':{len(t)}}  a29  ={info['a29_fixed']['sha256']} ({info['a29_fixed']['bytes']}B, {info['a29_fixed']['lines']} lines)")
(OUT / "compile_excerpt.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))

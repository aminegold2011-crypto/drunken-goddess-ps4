#!/usr/bin/env python3
"""Generate agent-10 tam11 evidence JSON from independent Roslyn harness runs.

Inputs (on the harness host):
  C:\\taming\\out_base.json
  C:\\taming\\out_a10_owner10.json
  C:\\taming\\out_a10_combo_patch.json
  C:\\taming\\out_a10_solo_pc.json
  C:\\taming\\out_a10_solo_vl.json
  C:\\taming\\out_a10_solo_hg.json
  C:\\taming\\out_a10_solo_sh.json
  C:\\taming\\out_a10_pct_patch.json
  C:\\taming\\dll\\Assembly-CSharp.dll
  C:\\taming\\owner10\\taming\\overrides\\Assets\\Scripts\\Assembly-CSharp\\**
  C:\\taming\\a10\\overrides\\Assets\\Scripts\\Assembly-CSharp\\**

Outputs are written next to this script: COMPILE_EVIDENCE.json, MANIFEST.json,
PROPOSED_TowelOffer_cleanup_agent10.diff.
"""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(r"C:\taming")
HERE = Path(__file__).resolve().parent
OWNER = ROOT / "owner10" / "taming" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
PATCHED = ROOT / "a10" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"

TARGETS = [
    "GambleRoulette.cs",
    "LockerMiniGame/LockerHotspot.cs",
    "LockerMiniGame/LockerCutscene.cs",
    "Reception/Controllers/TouchMenuBuilder.cs",
    "Reception/UI/HeartGauge.cs",
    "Reception/UI/StatusHeartsUI.cs",
    "WRMY/Lobby/HintTooltip.cs",
    "WRMY/Lobby/LobbyEasterEggs.cs",
    "WRMY/VersionLabel.cs",
    "PoseChangeTalk.cs",
]

RUNS = [
    ("baseline", "base", None),
    ("owner10_combo", "a10_owner10", None),
    ("agent10_cleanup_combo", "a10_combo_patch", None),
    ("owner10_PoseChangeTalk_solo", "a10_solo_pc", ["PoseChangeTalk.cs"]),
    ("owner10_VersionLabel_solo", "a10_solo_vl", ["WRMY/VersionLabel.cs"]),
    ("owner10_HeartGauge_solo", "a10_solo_hg", ["Reception/UI/HeartGauge.cs"]),
    ("owner10_StatusHeartsUI_solo", "a10_solo_sh", ["Reception/UI/StatusHeartsUI.cs"]),
    ("agent10_cleanup_PoseChangeTalk_solo", "a10_pct_patch", ["PoseChangeTalk.cs"]),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm_errors(d, prefix):
    out = {}
    for k, v in d.items():
        k2 = k.replace("\\", "/")
        if k2.startswith(prefix):
            k2 = k2[len(prefix):]
        out[k2] = v
    return out


def norm_markers(d):
    return {k.replace("\\", "/"): v for k, v in d.items()}


def load(name):
    return json.loads((ROOT / f"out_{name}.json").read_text(encoding="utf-8"))


def summary(d):
    keys = ["rc", "sources", "refs", "errors", "files_with_errors",
            "files_zero_error", "files_zero_error_zero_markers"]
    return {k: d[k] for k in keys}


def main():
    base = load("base")
    bfe = norm_errors(base["per_file_errors"], "combined/")
    bfm = norm_markers(base["per_file_markers"])

    runs = []
    for label, name, applied in RUNS:
        d = load(name)
        prefix = "combined/" if name == "base" else f"trees/{name}/"
        nfe = norm_errors(d["per_file_errors"], prefix)
        nfm = norm_markers(d["per_file_markers"])
        allf = sorted(set(bfe) | set(nfe) | set(bfm) | set(nfm))
        err_reg = [{"file": f, "before": bfe.get(f, 0), "after": nfe.get(f, 0)}
                   for f in allf if nfe.get(f, 0) > bfe.get(f, 0)]
        mk_reg = [{"file": f, "before": bfm.get(f, 0), "after": nfm.get(f, 0)}
                  for f in allf if nfm.get(f, 0) > bfm.get(f, 0)]
        targets = {}
        for t in TARGETS:
            targets[t] = {
                "errors_before": bfe.get(t, 0),
                "errors_after": nfe.get(t, 0),
                "markers_before": bfm.get(t, 0),
                "markers_after": nfm.get(t, 0),
            }
        runs.append({
            "label": label,
            "out_json": f"out_{name}.json",
            "override_files_applied": applied if applied is not None else (
                TARGETS if name != "base" else []
            ),
            "tree": "combined" if name == "base" else f"trees/{name}",
            "summary": summary(d),
            "error_regressions": err_reg,
            "marker_regressions": mk_reg,
            "targets": targets,
        })

    dll = ROOT / "dll" / "Assembly-CSharp.dll"
    evidence = {
        "helper": "agent-10",
        "task": "tam11",
        "harness": {
            "root": str(ROOT),
            "sources": base["sources"],
            "refs": base["refs"],
            "recovered_dll": {"path": str(dll), "bytes": dll.stat().st_size,
                              "sha256": sha256(dll)},
            "compiler": "Roslyn via tools/compile_real.py (owner harness archive harness_tam08.zip)",
            "note": "All numbers are machine-produced by the independent Roslyn run; "
                    "rc=1 on every run because 131+ unrelated baseline files still have errors.",
        },
        "runs": runs,
    }
    (HERE / "COMPILE_EVIDENCE.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    owner_manifest_path = ROOT / "owner10" / "MANIFEST.json"
    owner_manifest = json.loads(owner_manifest_path.read_text(encoding="utf-8"))
    by_target = {}
    for entry in owner_manifest.get("targets", []):
        rel = entry["target"]
        by_target[rel] = entry

    target_hashes = {}
    for t in TARGETS:
        p = OWNER / t
        b = p.read_bytes()
        txt = b.decode("utf-8")
        om = by_target.get(t, {})
        target_hashes[t] = {
            "path": f"taming/overrides/Assets/Scripts/Assembly-CSharp/{t}",
            "bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest(),
            "matches_owner_manifest": (
                hashlib.sha256(b).hexdigest() == om.get("sha256")
                and len(b) == om.get("bytes")
            ),
            "owner_manifest_declared": {
                "bytes": om.get("bytes"),
                "sha256": om.get("sha256"),
                "baseline_errors": om.get("baseline_errors"),
                "after_errors": om.get("after_errors"),
                "baseline_markers": om.get("baseline_markers"),
                "after_markers": om.get("after_markers"),
            },
            "decompiler_markers": {
                "//IL_": txt.count("//IL_"),
                "NoteDecompilerIssue": txt.count("NoteDecompilerIssue"),
                "Method not found @": txt.count("Method not found @"),
            },
            "labels": {
                "HYPOTHESIS": txt.count("HYPOTHESIS"),
                "UNRECOVERED": txt.count("UNRECOVERED"),
            },
        }

    patched_pc = PATCHED / "PoseChangeTalk.cs"
    patched_bytes = patched_pc.read_bytes()
    il_dir = ROOT / "il"
    il_hashes = {}
    for il_name in ("PoseChangeTalk.il.txt", "VersionLabel.il.txt"):
        p = il_dir / il_name
        if p.exists():
            il_hashes[il_name] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
    manifest = {
        "helper": "agent-10",
        "task": "tam11",
        "branch": "agent-10/help-tam11",
        "base_main": "c51e21314b54c6527e39877aeffbe926511fe54d",
        "owner_branch": "agent-18/tam11",
        "owner_tip": "5478b0fcec6db6ca043245b73aa30b001ff7bfc8",
        "owner_manifest_source": "origin/agent-18/tam11:taming/tam11/MANIFEST.json",
        "il_text_dumps": {
            "provenance": "ilspycmd IL text dumps of the recovered DLL, produced by agent-57 "
                          "at C:\\taming\\a57\\il and copied to local C:\\taming\\il; "
                          "independently parsed for this audit.",
            "files": il_hashes,
        },
        "agent52_proposal_cross_check": {
            "ref": "origin/agent-52/help-tam11:taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff",
            "branch_tip_observed": "c2362e50732247cbb8f852e21a7ba43806b3efdb",
            "relation": "agent-10 independently derived the same state-restoration calls "
                        "(rage.Finish(true); playing = false; before yield break) with its own "
                        "comment wording; not copied from agent-52.",
        },
        "owner_targets_verified": target_hashes,
        "owner_hash_matches": sum(1 for v in target_hashes.values() if v["matches_owner_manifest"]),
        "patched_override": {
            "file": "PoseChangeTalk.cs",
            "baseline_owner_sha256": target_hashes["PoseChangeTalk.cs"]["sha256"],
            "patched_bytes": len(patched_bytes),
            "patched_sha256": hashlib.sha256(patched_bytes).hexdigest(),
            "purpose": "State restoration cleanup in unrecovered TowelOffer stub: "
                       "rage.Finish(true); playing = false; yield break;",
            "independent_of_agent52_diff": True,
            "semantics_equal_to": "origin/agent-52/help-tam11:taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff",
        },
    }
    (HERE / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    old = (OWNER / "PoseChangeTalk.cs").read_text(encoding="utf-8").splitlines(keepends=True)
    new = patched_pc.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = difflib.unified_diff(
        old, new,
        fromfile="a/PoseChangeTalk.cs (owner agent-18 @5478b0fc, sha256 8c739cea...)",
        tofile="b/PoseChangeTalk.cs (agent-10 proposed state-restoration cleanup)",
        n=3,
    )
    diff_text = "".join(diff)
    (HERE / "PROPOSED_TowelOffer_cleanup_agent10.diff").write_bytes(
        diff_text.encode("utf-8"))
    print("wrote evidence files to", HERE)
    for p in sorted(HERE.iterdir()):
        print(" ", p.name, p.stat().st_size)


if __name__ == "__main__":
    main()

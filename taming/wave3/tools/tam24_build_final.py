"""Build the canonical 74-file wave-3 override set for the merged candidate.

Owner-branch overrides (71) + 3 helper-only canonical overrides
(RageReaction a42/help-tam20, OpeningIntro a55/help-tam22, OptionButtons
a53/help-tam22), with 5 post-owner helper IL/runtime fidelity fixes applied
(M1Massage ctor init from a49/help-tam24; LockerLobbyReturn + ArinStandingLook +
BraPeekSlider round3 from a46/help-tam23; OpeningStageScript 5 raw-IL defects
from a50/help-tam17, independently confirmed by a55/help-tam17 and a46/help-tam24).
"""
import subprocess, json, hashlib, shutil
from pathlib import Path

REPO = r"C:\dgps4-a41\repo"
WORK = Path(r"C:\dgps4-a41\work\tam24")
FIXDIR = WORK / "fixes"
FINAL = WORK / "final_overrides"
CS_ROOT = FINAL / "Assets" / "Scripts" / "Assembly-CSharp"

def git(*args, binary=False):
    p = subprocess.run(["git", "-C", REPO] + list(args), capture_output=True)
    if p.returncode != 0:
        raise SystemExit("git failed: %s\n%s" % (args, p.stderr.decode("utf-8", "replace")))
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")

def sha(b):
    return hashlib.sha256(b).hexdigest()

FIXES = {
    "M1Massage.cs": {
        "branch": "origin/agent-49/help-tam24",
        "path": "taming/tam24/helpers/agent-49/fixes/M1Massage.cs",
        "reason": "Restore dropped .ctor field initializers (raw388 M1Massage .ctor 0x66758 lines 1947-1953: actions = new List<M1Action>(); undressPushed = new bool[2];). Owner tam22 override left both readonly fields null -> NullReferenceException in LoadTable()/Begin().",
        "expected_sha": "1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259",
    },
    "LockerMiniGame/LockerLobbyReturn.cs": {
        "branch": "origin/agent-46/help-tam23",
        "path": "taming/tam23/helpers/agent-46/round3/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerLobbyReturn.cs",
        "reason": "Round-3 IL fidelity fix (Cpp2IL saved-local loss): capture LockerFlow.Pending before clearing to None; save fadeDuration/moveDuration before zeroing snap values (raw388 Start IL_0005/IL_0255-0295, SnapMap IL_0018/0043, SnapPlayer IL_000e-003e). Owner tam23 override cleared before checks (all result branches dead) and restored zeroed durations.",
        "expected_sha": "6bb49e99147a3b17",
    },
    "LockerMiniGame/ArinStandingLook.cs": {
        "branch": "origin/agent-46/help-tam23",
        "path": "taming/tam23/helpers/agent-46/round3/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinStandingLook.cs",
        "reason": "Round-3 IL fidelity fix: Child() dereferences base.transform directly (raw IL RVA 0x135064 IL_002d-004a branches to synthetic NRE when null) and restores the ref Image& cache store; annotation fixes.",
        "expected_sha": "8a0e78f39242c913",
    },
    "BraPeekSlider.cs": {
        "branch": "origin/agent-46/help-tam23",
        "path": "taming/tam23/helpers/agent-46/round3/Assets/Scripts/Assembly-CSharp/BraPeekSlider.cs",
        "reason": "Round-3 annotation fix only (HYPOTHESIS labels for raw IL RVA 0x51810 +1f, Activity slider alias, String.Format il2cpp_value_box losses); logic unchanged vs owner tam23 override.",
        "expected_sha": "11c08c65ac88f194",
    },
    "WRMY/Lobby/OpeningStageScript.cs": {
        "branch": "origin/agent-50/help-tam17",
        "path": "taming/tam17/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs",
        "reason": "5 raw-IL-confirmed defects fixed over owner tam17 override (930a4bfd): Switch bool boxing made Sway always run (IL RVA 0x1629d8); Jolt/Whoosh Nudge got default/zeroed transforms instead of stored basePos + random offset (RVA 0x227800/0x228ca8, offset math remains HYPOTHESIS); ApplyEffect warning printed empty line (RVA 0x164918); ShakesOnEntry returned true when IndexOf == -1 (RVA 0x165608). Independently confirmed by a55/help-tam17 and a46/help-tam24; compile metrics unchanged (0e/0mk).",
        "expected_sha": "c671ba3a16fa76c0",
    },
}

HELPER_ONLY = [
    {
        "rel": "OptionButtons.cs", "task": "tam22", "kind": "helper",
        "branch": "origin/agent-53/help-tam22",
        "commit": "e1f74b7ad7feea14434513f710c4d02dd0dfee7a",
        "path": "taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/OptionButtons.cs",
        "expected_sha": "f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250",
        "note": "Delivered after owner tam22 froze (a53/help-tam22 19:48Z); independently verified by a46/help-tam24 (solo -93e/-175mk, 0e/0mk, 0 regressions) and tam24 owner.",
    },
]

items = json.loads((WORK / "verify_items.json").read_text(encoding="utf-8"))
if FINAL.exists():
    shutil.rmtree(FINAL)
CS_ROOT.mkdir(parents=True)
FIXDIR.mkdir(exist_ok=True)

final = []
for it in items:
    rel = it["rel"]
    data = Path(it["collected"]).read_bytes()
    h = sha(data)
    assert h == it["sha256"], (rel, h, it["sha256"])
    rec = dict(it)
    rec["provenance"] = it["branch"]
    rec["provenance_commit"] = it["commit"]
    rec["provenance_path"] = f"taming/{it['task']}/overrides/Assets/Scripts/Assembly-CSharp/{rel}"
    rec["canonical_source"] = it["kind"]
    if rel in FIXES:
        fx = FIXES[rel]
        b = git("show", "%s:%s" % (fx["branch"], fx["path"]), binary=True)
        h2 = sha(b)
        assert h2.startswith(fx["expected_sha"]), (rel, h2)
        commit = git("rev-parse", fx["branch"]).strip()
        rec["owner_override_sha256"] = h
        rec["owner_override_bytes"] = len(data)
        rec["sha256"] = h2
        rec["bytes"] = len(b)
        rec["provenance"] = fx["branch"]
        rec["provenance_commit"] = commit
        rec["provenance_path"] = fx["path"]
        rec["post_owner_fix"] = {"reason": fx["reason"], "branch": fx["branch"], "commit": commit, "path": fx["path"]}
        data = b
        (FIXDIR / rel.replace("/", "__")).write_bytes(b)
        rec["collected"] = str(FIXDIR / rel.replace("/", "__"))
    dst = CS_ROOT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    assert sha(dst.read_bytes()) == rec["sha256"]
    rec["canonical_path"] = str(dst)
    final.append(rec)

for ho in HELPER_ONLY:
    rel = ho["rel"]
    assert all(x["rel"] != rel for x in final), rel
    b = git("show", "%s:%s" % (ho["branch"], ho["path"]), binary=True)
    h = sha(b)
    assert h == ho["expected_sha"], (rel, h)
    dst = CS_ROOT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(b)
    final.append({
        "rel": rel, "task": ho["task"], "kind": "helper", "canonical_source": "helper",
        "branch": ho["branch"], "commit": ho["commit"],
        "provenance": ho["branch"], "provenance_commit": ho["commit"],
        "provenance_path": ho["path"], "sha256": h, "bytes": len(b),
        "canonical_path": str(dst), "helper_only_note": ho["note"],
        "owner_absent": True,
    })

final.sort(key=lambda r: r["rel"].lower())
(WORK / "final_overrides.json").write_text(json.dumps(final, indent=1), encoding="utf-8")
print("final overrides:", len(final))
from collections import Counter
print("by task:", dict(Counter(x["task"] for x in final)))
print("by canonical_source:", dict(Counter(x["canonical_source"] for x in final)))
print("post-owner fixes:", [(x["task"], x["rel"], x["owner_override_sha256"][:12], "->", x["sha256"][:12]) for x in final if x.get("post_owner_fix")])
print("helper-only:", [(x["task"], x["rel"], x["sha256"][:12]) for x in final if x["canonical_source"] == "helper"])

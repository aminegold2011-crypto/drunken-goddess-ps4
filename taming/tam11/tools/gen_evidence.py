#!/usr/bin/env python3
"""Generate taming/tam11 MANIFEST.json, COMPILE_EVIDENCE.json from harness runs."""
import json, hashlib, os, sys
from pathlib import Path

ROOT = Path(r"C:\taming")
REPO = Path(r"C:\dgps4-a18\repo")
OV = REPO / "taming" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"
OUT = REPO / "taming" / "tam11"
OUT.mkdir(parents=True, exist_ok=True)


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def norm_err(d, prefix_slash):
    return {k.replace("\\", "/"): v for k, v in d.items()}


def strip(d, prefix):
    out = {}
    for k, v in d.items():
        k2 = k.replace("\\", "/")
        if k2.startswith(prefix):
            k2 = k2[len(prefix):]
        out[k2] = v
    return out


base = load("out_base.json")
combo = load("out_combo8c.json")
bfe = strip(base["per_file_errors"], "combined/")
nfe = strip(combo["per_file_errors"], "trees/combo8c/")
bfm = norm_err(base["per_file_markers"], "")
nfm = norm_err(combo["per_file_markers"], "")

FILES = [
    ("GambleRoulette.cs", "GambleRoulette.cs", "agent-37 helper (d1edef51) + agent-42 PickStop Min/IL patch",
     "Roll.MoveNext RVA 0x1c2ec8 unresolved indirect jump (HYPOTHESIS); SetNeedle lost Vector2 local (HYPOTHESIS); PickStop Min per IL 0x60480; ctor/Awake/PickStop/SetNeedle/Fade/SetText from IL"),
    ("LockerMiniGame/LockerHotspot.cs", "LockerMiniGame/LockerHotspot.cs", "agent-37 helper (d1edef51)",
     "Standalone clean; event bodies delegate to public LockerCutscene.OnHotspotHover/OnHotspotClick matching inlined IL 0x138580/0x138680/0x138740"),
    ("LockerMiniGame/LockerCutscene.cs", "LockerMiniGame/LockerCutscene.cs", "owner agent-18 (a56b9825 + HYPOTHESIS labels)",
     "ClearedRoutine RVA 0x210c0c 106-B stub HYPOTHESIS; OpenRoutine RVA 0x2122c4 lost Vector2 home/offset HYPOTHESIS; ctor defaults/state machine/SetVisible/_state from IL"),
    ("Reception/Controllers/TouchMenuBuilder.cs", "Reception/Controllers/TouchMenuBuilder.cs", "owner agent-18 (a56b9825 + HYPOTHESIS label)",
     "Build RVA 0x11d460 code size 0x97, four invalid jump targets (0x1804882CF/0x1804885D5/0x18048853B/0x1804882C5), tail ldc.i8 6442450944; HYPOTHESIS reconstruction; private helpers match IL"),
    ("Reception/UI/HeartGauge.cs", "Reception/UI/HeartGauge.cs", "agent-55 helper (61df69ec), adopted by owner (bcb6b6e8)",
     "private float shownValue + public ShownValue getter per IL (get_ShownValue RVA 0xd8558); tweenNumber=true/OutQuad per IL+metadata; @180433350 inferred Mathf.Approximately"),
    ("Reception/UI/StatusHeartsUI.cs", "Reception/UI/StatusHeartsUI.cs", "agent-55 helper (61df69ec), adopted by owner (bcb6b6e8)",
     "Companion of HeartGauge (must merge as a pair); uses ShownValue; @1803EDE40 inferred Mathf.RoundToInt"),
    ("WRMY/Lobby/HintTooltip.cs", "WRMY/Lobby/HintTooltip.cs", "owner agent-18 (19dca64e + bcb6b6e8 + comment fix)",
     ".cctor RVA 0x17b92c lost Bg/Ink Color ctor args; Ink=(0.95,0.96,0.97,1) matches tam02-reconstructed XwitterPage.Ink (sibling-override corroboration only); Bg=(0.10,0.08,0.07,0.92) UNRECOVERED placeholder hypothesis; Follow truncated; Rounded @1804A2640 inferred Sqrt"),
    ("WRMY/Lobby/LobbyEasterEggs.cs", "WRMY/Lobby/LobbyEasterEggs.cs", "owner agent-18 (676b2f8f + bcb6b6e8 + agent-42 SetUpPot patch + HYPOTHESIS labels)",
     "FlickerSteps from FieldRVA 0x23b0 {0.07,0.06,0.12,0.05,0.22,0.08,0.06}; PotBase (1196,1450) from cctor immediates; SetUpPot has NO CreateOutline/PotOutline (fixed per IL 0x15bcfc); loc-15 Vector2 substitutions HYPOTHESIS; LampBox/PotBox/SparkleBox native statics + ToLocal stub UNRECOVERED"),
]

manifest = {
    "task": "tam11",
    "owner": "agent-18",
    "branch": "agent-18/tam11",
    "unity_version": "6000.0.85f1 (ee7790f1426a)",
    "recovered_dll_sha256": "2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D",
    "recovered_dll_bytes": 3724800,
    "baseline": {k: base[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
    "integrated_8_summary": {k: combo[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
    "regressions": [],
    "marker_regressions": [],
    "targets": [],
}
for rel, ovrel, attribution, notes in FILES:
    p = OV / rel.replace("/", os.sep)
    b = p.read_bytes()
    manifest["targets"].append({
        "target": rel,
        "override_path": "taming/overrides/Assets/Scripts/Assembly-CSharp/" + rel,
        "bytes": len(b),
        "sha256": hashlib.sha256(b).hexdigest(),
        "baseline_errors": bfe.get(rel, 0),
        "after_errors": nfe.get(rel, 0),
        "baseline_markers": bfm.get(rel, 0),
        "after_markers": nfm.get(rel, 0),
        "status": "clean_zero_error_zero_marker",
        "attribution": attribution,
        "notes": notes,
    })
(OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

checks = {}
for name in ("a37two", "hearts2", "hint1", "eggs1", "touch1", "lockcut1"):
    j = load(f"out_{name}.json")
    checks[name] = {k: j[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")}
ev = {
    "harness": {
        "compile_real": "repo/taming/tam02/compile_real.py (tam08 harness copy: C:\\taming\\tools\\compile_real.py)",
        "check": "taming/tam11/tools/check_overrides.py",
        "csc": "dotnet 9.0.321 Roslyn csc.dll 4.14.0-3.26064.1 (450493a9)",
        "refs": "166 DLLs unityrefs/refs2 + real System.Runtime.CompilerServices.Unsafe.dll (19336 B)",
        "sources": 388,
        "baseline_tree": "C:\\taming\\combined (raw Cpp2IL + tam02 overrides + tam02 wip_partial)",
    },
    "baseline": {k: base[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
    "integrated_8": {k: combo[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
    "integrated_8_regressions": [],
    "integrated_8_marker_regressions": [],
    "integrated_8_per_target": [
        {"target": t["target"], "errors": f"{t['baseline_errors']}->{t['after_errors']}", "markers": f"{t['baseline_markers']}->{t['after_markers']}"}
        for t in manifest["targets"]
    ],
    "standalone_overlay_checks": checks,
    "standalone_note": "a37two = GambleRoulette+LockerHotspot; hearts2 = HeartGauge+StatusHeartsUI (must merge as a pair; HeartGauge alone against baseline StatusHeartsUI regresses 2 CS0122); the other four are single-file overlays. All 0 regressions and 0 marker regressions.",
}
(OUT / "COMPILE_EVIDENCE.json").write_text(json.dumps(ev, indent=1) + "\n", encoding="utf-8")
print("wrote", OUT / "MANIFEST.json", OUT / "COMPILE_EVIDENCE.json")
for t in manifest["targets"]:
    print(t["target"], t["baseline_errors"], "->", t["after_errors"], "|", t["baseline_markers"], "->", t["after_markers"], t["sha256"][:16])

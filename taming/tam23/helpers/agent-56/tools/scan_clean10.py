import json, subprocess, sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a56\work\tam23")
files = ["ActionOrderManager.cs", "CharacterInteractionMenu.cs", "Hstatus1Manager.cs", "PoseChangeTalk.cs",
         "Reception/Controllers/DanaArmSelector.cs", "Reception/Controllers/TouchRefuseCoverRules.cs",
         "Reception/Utils/GuestDebugUI.cs", "WRMY/Lobby/LobbyEasterEggs.cs", "WRMY/Lobby/MapClickGuard.cs",
         "WRMY/Lobby/MeasureBody.cs"]
out = {}
for rel in files:
    p = ROOT / "a54_candidates" / rel
    r = subprocess.run([sys.executable, str(ROOT / "fidelity_scan.py"), "--override", str(p), "--rel", rel],
                       capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except Exception as e:
        print("ERR", rel, r.stdout[:300], r.stderr[:300])
        continue
    out[rel] = d
    print(f"{rel}: strings={d['string_literals_cand']} not_in_IL={d['strings_in_cand_not_in_IL']} not_in_ILSpy={len(d['strings_in_cand_not_in_ilspy_ref'])} hyp={d['hypothesis_tags']} notes ref/cand/il={d['notes_ref']}/{d['notes_cand']}/{d['il_notes']}")
    print("   artifacts cand:", {k: v for k, v in d["artifact_counts_cand"].items() if v}, " ref:", {k: v for k, v in d["artifact_counts_ref"].items() if v})
(ROOT / "evidence" / "fidelity_a54_1345.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

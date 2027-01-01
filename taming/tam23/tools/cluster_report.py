import re, collections, json, sys
CLUSTER = '''PainFlash.cs|LockerMiniGame/LobbyLockerDoors.cs|MassageGaugeUI.cs|LockerMiniGame/ArinFaceScript.cs|WRMY/Lobby/FertilityPulse.cs|SaveLoadPanel.cs|CustomerManager.cs|FadeInOut.cs|Reception/Controllers/DanaExpressionRotator.cs|TMPro/Examples/TMP_TextSelector_A.cs|Reception/Controllers/GameStateManager.cs|SaveSlot.cs|FaceZoom.cs|MassageRejection.cs|BubbleLine.cs|Reception/Controllers/GuestRoutineController.cs|TMPro/Examples/Benchmark01_UGUI.cs|TipToast.cs|WRMY/Legal/LicenseMenu.cs|ButtonHoverScale.cs|Reception/Data/GameState.cs|BraPeekSlider.cs|ActionOrderManager.cs|PoseChangeTalk.cs|WRMY/Lobby/MapClickGuard.cs|LockerMiniGame/ArinStandingLook.cs|Reception/Controllers/DanaAssShakeVisual.cs|CharacterInteractionMenu.cs|LockerMiniGame/LockerEntryDoor.cs|LockerMiniGame/LockerLobbyReturn.cs|Reception/Utils/GuestDebugUI.cs|Hstatus1Manager.cs|Reception/Controllers/DanaArmSelector.cs|WRMY/Lobby/MeasureBody.cs|Reception/Controllers/TouchRefuseCoverRules.cs|WRMY/Lobby/LobbyEasterEggs.cs'''.split('|')
log = sys.argv[1] if len(sys.argv) > 1 else 'baseline_out/baseline.log'
only = set(sys.argv[2:]) or None
per = collections.defaultdict(list)
for line in open(log, encoding='utf-8', errors='replace'):
    m = re.search(r'([A-Za-z0-9_./\\-]+\.cs)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?\s*$', line)
    if m:
        f = m.group(1).replace('\\', '/')
        rel = f.split('baseline_src/')[-1].split('verify/')[-1]
        # strip <label>/src/ prefix for verify trees
        parts = rel.split('/')
        if len(parts) > 1 and parts[0] not in ('LockerMiniGame', 'Reception', 'TMPro', 'WRMY', 'Lobby', 'Cpp2ILInjected', 'Properties'):
            rel = '/'.join(parts[1:])
        per[rel].append((int(m.group(2)), int(m.group(3)), m.group(4), m.group(5)))
if only:
    for c in sorted(only):
        errs = per.get(c, [])
        print(c, len(errs))
        for l, col, code, msg in errs:
            print(f"   {l}:{col} {code} {msg[:140]}")
else:
    tot = 0
    for c in CLUSTER:
        errs = per.get(c, [])
        tot += len(errs)
        codes = collections.Counter(e[2] for e in errs)
        print(f"{c:50s} {len(errs):3d} {dict(codes)}")
    print("total", tot)

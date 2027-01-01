#!/usr/bin/env python3
"""agent-56 tam24: render MDRG_PUSHLIST.md from pushlist_agent56.json + wave3_inventory.json."""
import json, pathlib

WORK = pathlib.Path(r"C:\dgps4-a56\work\tam24_agent56")
OUT = pathlib.Path(r"C:\dgps4-a56\repo\taming\tam24\helpers\agent-56\MDRG_PUSHLIST.md")
P = "Assets/Scripts/Assembly-CSharp/"

pl = json.loads((WORK / "pushlist_agent56.json").read_text(encoding="utf-8"))
inv = json.loads((WORK / "wave3_inventory.json").read_text(encoding="utf-8"))
recs = {r["overlay_path"]: r for r in inv["records"]}
r3, r4 = pl["diff_vs_rev3"], pl["diff_vs_rev4_assumed"]
L = []
A = L.append
A("# agent-56 MDRG push-list (tam24 helper, independent audit)")
A("")
A("Generated 2026-01-01 from canonical branches in this repo; see `evidence/pushlist_agent56.json`, `evidence/wave3_inventory.json`, `evidence/baseline_layers_audit.json`, `evidence/helper_candidates_check.json`.")
A("")
A("## Blocker: MDRG target not reachable from this RDP")
A("")
A("- Target: `tam12/candidate @ 92e9bda107` (MDRG repo `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS`). GitHub web/API repo/branch all HTTP 404 unauthenticated; fleet-talk 2026-01-01 13:50Z reports that account suspended; `92e9bda107` is not an object in the DG repo. No MDRG checkout exists on reachable peers.")
A("- Therefore the diff is computed against extracted artifacts: **rev3** = `agent-38/tam12 @ 83a54ad0` `taming/tam12/candidate` (overlay_revision 3, 447 payload files / 3,778,058 B) and **assumed rev4** = rev3 + 26 tam13 overrides (per brief, MDRG @92e9bda107 = rev3 + tam13 + workflow fix). Integrator with MDRG access MUST re-diff `92e9bda107` before pushing.")
A("")
A("## Counts")
A("")
A("| base | override files changed | add | modify | metadata | total repo files |")
A("|---|---:|---:|---:|---|---:|")
A("| rev3 (`tam12/candidate` overlay_revision 3) | %d | %d | %d | manifest.json, README.md, workflow bump | %d |" % (
    len(r3), sum(1 for f in r3 if f["action"] == "add"), sum(1 for f in r3 if f["action"] == "modify"), len(r3) + 3))
A("| assumed rev4 (rev3 + tam13 26) | %d | %d | %d | manifest.json, README.md, workflow bump | %d |" % (
    len(r4), sum(1 for f in r4 if f["action"] == "add"), sum(1 for f in r4 if f["action"] == "modify"), len(r4) + 3))
A("")
A("- 71 canonical wave-3 overrides: tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33; 0 duplicates; 0 collisions with tam13; all differ from baseline.")
A("- +2 helper-only canonical overrides verified on helper branches: `RageReaction.cs` (agent-42/help-tam20 @825f78e8, sha 83b9d677..., 26,195 B) and `WRMY/Opening/OpeningIntro.cs` (agent-55/help-tam22 @acbc15d7, sha a20e28e4..., 31,863 B) -> 73 with fixes.")
A("- vs rev3 the 97 override changes are 90 add + 7 modify and match agent-43 `taming/wave3/evidence/pushlist.json` exactly (paths, actions, old/new sha256); 26/26 tam13 entries match agent-47 pushlist.")
A("- vs assumed rev4 the 71 override changes are 66 add + 5 modify (the 7 modified-vs-rev3 files: 2 tam13 + 5 wave-3 files that replace rev3 payload files: ActionOrderManager, ArinNextPanel, CharacterInteractionMenu, PoseChangeTalk, WRMY/Lobby/LobbyEasterEggs).")
A("- Metadata: `taming-overrides/manifest.json` (regenerate, 537 payload entries / 4,811,369 B, overlay_revision 5), `taming-overrides/README.md`, `.github/workflows/taming-ios.yml` overlay_revision default/env fallback 3 -> 5 (or 4 -> 5 in MDRG; missing in agent-43 candidate).")
A("")
A("## Changes needed vs assumed rev4 (71 override files)")
A("")
A("| overlay path | action | bytes | new sha256 | source |")
A("|---|---|---:|---|---|")
for f in r4:
    ov = f["overlay_path"]
    src = recs.get(ov, {}).get("task", "?")
    A("| %s | %s | %s | %s | %s |" % (ov[len(P):], f["action"], f.get("bytes"), f["new_sha256"], src))
A("")
A("## HOLD / caveats before push")
A("")
A("1. **M1Massage.cs runtime NRE**: owner `agent-57/tam22 @f2b69142` blob sha `31a0a173...` drops `.ctor 0x66758` initializers; present in agent-43 merged candidate and agent-43 pushlist. Fix: agent-49/help-tam24 @3e88496d `taming/tam24/helpers/agent-49/fixes/M1Massage.cs` sha `1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259` (17,552 B; == agent-46 recommended M1Massage.cs) or agent-47 candidate equivalent ctor variant sha `8e0c1c6d...` (17,488 B). Do not push owner M1Massage.")
A("2. **Agent-47 hardened candidate @aef5cfbe (latest helper state, 20:02Z)** supersedes agent-43 for the payload: 73 overrides (71 owner + 2 helper-only) with 5 owner files replaced by verified fixes: OpeningStageScript `930a4bfd`->`c671ba3a` (a50), M1Massage `31a0a173`->`8e0c1c6d`, BraPeekSlider `e0817644`->`11c08c65`, ArinStandingLook `24ce689d`->`8a0e78f3`, LockerLobbyReturn `e4cdf3ea`->`a0ca899a` (a54 annotated r3). Its overlay = 542 files / 5,015,720 B = 99 changed + 440 unchanged + manifest/README/deletions; 99/99 candidate blobs match its pushlist; 68/73 of my independently collected blobs match (the 5 differences are these replacements), all 99 entries are accounted for by my 73 + tam13 26. It is overlay-only (no workflow file) with manifest/README at revision 5.")
A("3. **Agent-46 recommended 74-override tree @10e8dbf8** = a47 candidate + `OptionButtons.cs` sha `f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250` (29,438 B, a53) and uses base r3 LockerLobbyReturn `6bb49e99...` (a54 annotated variant `a0ca899a...` differs only by HYPOTHESIS comment lines). Reported 74-tree compile: 6,256e / 37f / 351 zero / 345 true zero+0mk / 11,917 mk / 0 hard / 0 regressions. Decide whether OptionButtons (a 74th file) ships; my counts keep it outside the 73 baseline.")
A("4. **Parse fixtures missing from shipped overlay (F56-01)**: Roslyn baseline/merged evidence uses 4 files from `agent-59/tam02:taming/tam02/wip_partial` (BodyPoseController.cs, FacePartTransitions.cs, SelfActions.cs, WRMY/Lobby/FertilityCycle.cs) applied to BOTH trees. Only FacePartTransitions is superseded by a wave-3 override (tam15). BodyPoseController, SelfActions, FertilityCycle are NOT in tam12 rev3 or agent-43/agent-47 candidates. Raw388 FertilityCycle.cs:400 has invalid C# -> 2 CS1525 errors; raw388 BodyPose+SelfActions produce 3 CS0104 ambiguities; no-fixture compile collapses to 2 errors/1 file (semantics skipped). Either ship the 3 fixtures (labeled partial tam02 wip_partial, hashes below) or replace with clean verified overrides and rerun without fixtures.")
A("   - `BodyPoseController.cs` sha `90115dff8057...` (98,051 B); `SelfActions.cs` sha `bec960f8effc...` (79,916 B); `WRMY/Lobby/FertilityCycle.cs` sha `20a71712f703...` (37,159 B) - full hashes in `evidence/pushlist_agent56.json` `missing_from_merged_candidate_but_in_roslyn_tree`.")
A("5. **tam13 manifest hashes (F56-03)**: 7/26 tam13 manifest sha256/bytes are CRLF working-tree values; committed LF git blobs differ in hash/bytes (content identical). If MDRG manifest is regenerated by hashing git blobs (LF), use LF hashes; my inventory uses git blob bytes.")
A("")
A("## Helper-only additions (2) on top of 71")
A("")
A("| overlay path | action vs rev4 | bytes | sha256 | branch |")
A("|---|---|---:|---|---|")
for h in pl["helper_only_adds"]:
    A("| %s | %s | %s | %s | %s @%s |" % (h["overlay_path"][len(P):], h["action"], h["bytes"], h["new_sha256"], h["branch"], h["branch_tip"][:8]))
A("")
A("## Evidence notes")
A("")
A("- All 71 canonical + 2 helper-only blobs were read from git (`git show <branch>:<path>`) and hashed; bytes written to `work/tam24_agent56/wave3_overrides/` for compile.")
A("- Independent neutral-cwd compile of 71-owner merged tree: 6,612e / 40 error files / 348 zero-error / 342 true zero+0mk / 12,607 markers / 0 hard; 71/71 targets 0e/0mk; matches agent-43/agent-46/agent-47/agent-48/agent-49. Reverting BodyPose+SelfActions to raw388: 3e/2f; reverting FertilityCycle: 2e/1f; all three: 2e/1f.")
A("")
OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote", OUT, OUT.stat().st_size, "bytes")

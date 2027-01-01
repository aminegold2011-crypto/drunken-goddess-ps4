# agent-56 MDRG push-list (tam24 helper, independent audit)

Generated 2026-01-01 from canonical branches in this repo; see `evidence/pushlist_agent56.json`, `evidence/wave3_inventory.json`, `evidence/baseline_layers_audit.json`, `evidence/helper_candidates_check.json`.

## Blocker: MDRG target not reachable from this RDP

- Target: `tam12/candidate @ 92e9bda107` (MDRG repo `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS`). GitHub web/API repo/branch all HTTP 404 unauthenticated; fleet-talk 2026-01-01 13:50Z reports that account suspended; `92e9bda107` is not an object in the DG repo. No MDRG checkout exists on reachable peers.
- Therefore the diff is computed against extracted artifacts: **rev3** = `agent-38/tam12 @ 83a54ad0` `taming/tam12/candidate` (overlay_revision 3, 447 payload files / 3,778,058 B) and **assumed rev4** = rev3 + 26 tam13 overrides (per brief, MDRG @92e9bda107 = rev3 + tam13 + workflow fix). Integrator with MDRG access MUST re-diff `92e9bda107` before pushing.

## Counts

| base | override files changed | add | modify | metadata | total repo files |
|---|---:|---:|---:|---|---:|
| rev3 (`tam12/candidate` overlay_revision 3) | 97 | 90 | 7 | manifest.json, README.md, workflow bump | 100 |
| assumed rev4 (rev3 + tam13 26) | 71 | 66 | 5 | manifest.json, README.md, workflow bump | 74 |

- 71 canonical wave-3 overrides: tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33; 0 duplicates; 0 collisions with tam13; all differ from baseline.
- +2 helper-only canonical overrides verified on helper branches: `RageReaction.cs` (agent-42/help-tam20 @825f78e8, sha 83b9d677..., 26,195 B) and `WRMY/Opening/OpeningIntro.cs` (agent-55/help-tam22 @acbc15d7, sha a20e28e4..., 31,863 B) -> 73 with fixes.
- vs rev3 the 97 override changes are 90 add + 7 modify and match agent-43 `taming/wave3/evidence/pushlist.json` exactly (paths, actions, old/new sha256); 26/26 tam13 entries match agent-47 pushlist.
- vs assumed rev4 the 71 override changes are 66 add + 5 modify (the 7 modified-vs-rev3 files: 2 tam13 + 5 wave-3 files that replace rev3 payload files: ActionOrderManager, ArinNextPanel, CharacterInteractionMenu, PoseChangeTalk, WRMY/Lobby/LobbyEasterEggs).
- Metadata: `taming-overrides/manifest.json` (regenerate, 537 payload entries / 4,811,369 B, overlay_revision 5), `taming-overrides/README.md`, `.github/workflows/taming-ios.yml` overlay_revision default/env fallback 3 -> 5 (or 4 -> 5 in MDRG; missing in agent-43 candidate).

## Changes needed vs assumed rev4 (71 override files)

| overlay path | action | bytes | new sha256 | source |
|---|---|---:|---|---|
| ActionOrderManager.cs | modify | 52651 | 559a9e2f94abef6faf4221b6ccd957a00075e51f5486e072639a1446c426375c | tam23 |
| ArinNextPanel.cs | modify | 16007 | 1e9b9c1e551b0b691bd5cfcedccd03ff0506a8cb384f79db25832b067286cc5c | tam22 |
| BraPeekSlider.cs | add | 14569 | e0817644ecf76b62ae5dbe21560a217fb23159df9167fcfb553e509bfe342a41 | tam23 |
| BubbleLine.cs | add | 5310 | 95d6b52adabc8bc8a795826dfd53085a3302dfca7095f549953a307a1005c800 | tam23 |
| ButtonHoverScale.cs | add | 3656 | 4fdf375417219ceb65686efef683adea56192cb6c42e6fa50f0c6be4865020b1 | tam23 |
| CharacterInteractionMenu.cs | modify | 13511 | 7dc56cf989f80eb6d837ddb5661ca47c40ab6f5dd84b009d5c9bf8806ce5a48c | tam23 |
| CustomerManager.cs | add | 5694 | 0fed63a66b28c00fac036be695c0ded02a53db60ffccadbd44b13d865e3d2397 | tam23 |
| DemoShowcase.cs | add | 54429 | 1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1 | tam15 |
| DialogueManager.cs | add | 14259 | 46d63b6a1f9e6ef534c2b4d056f0acf4dce35d8143fdf0926251b320716a0f0c | tam20 |
| FacePartTransitions.cs | add | 28396 | 24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee | tam15 |
| FaceZoom.cs | add | 7513 | ff51d7ca0d85884f03d56fb173ab82f8ca55a9b1d6644b0cf417c8d2fa905ade | tam23 |
| FadeInOut.cs | add | 6949 | ea6d087da79fa5f145086ae248b461e3ef4e0cd3a4d0bb2fdee4dac9086ab222 | tam23 |
| Hstatus1Manager.cs | add | 12377 | 8ccfbad09a4c3821d5704b1db6d8e983d2b8787dbf5da825c69ae6a79d055bb6 | tam23 |
| LanguageManager.cs | add | 8197 | 630307be58ec8a7abf22e644f9c8ac4d76b0f92c6e4ea988e6dc6bf6ae7f2160 | tam22 |
| Lobby/DateSkip/DateSkipController.cs | add | 27528 | 92080a76fac16e888023e82186485125ba2b97e34601a2e6d7f9ea952a3ba609 | tam22 |
| Lobby/DateSkip/DateSkipSidePanel.cs | add | 19707 | 7c11781822cdc04bd78f8bf2973a1b27dfb6b29b8459dd0e6075c08810376161 | tam22 |
| LockerMiniGame/ArinFaceScript.cs | add | 7150 | cdc61f23a6a751f20f6846db005c4961bab1435a703ce288a5e12f737517bbff | tam23 |
| LockerMiniGame/ArinStandingLook.cs | add | 6398 | 24ce689ddfad866da3a5a2ef273c9187a5284f1e9654ef14606d4abb79fceb80 | tam23 |
| LockerMiniGame/ChangingRoomManager.cs | add | 45617 | 979d49aca5b7b1b38d68336a644103e6a28fc854b468e2b7542a59b7507b14ae | tam15 |
| LockerMiniGame/LobbyLockerDoors.cs | add | 8455 | 7ff76e2f28f8d553420ab794f66b73dfcb4430064741063865dde1a962661941 | tam23 |
| LockerMiniGame/LockerEntryDoor.cs | add | 5573 | 63541369465dc224033a2023bca190e4f9ea8b00d305770f162bf829caa5aa33 | tam23 |
| LockerMiniGame/LockerLobbyReturn.cs | add | 16020 | e4cdf3ea5a329525e2189f82305bfbf250a59ea515d822e0f8a889b57bd5b712 | tam23 |
| LockerMiniGame/TimerGauge.cs | add | 5849 | ee068cf7b68374ef3f0d665ba038aeacc111fa9e10b70bd2e45781058cf78e18 | tam22 |
| M1Massage.cs | add | 17396 | 31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4 | tam22 |
| MRouteMassage.cs | add | 18128 | 940c8114916a50b370c48607f674a8860073e5bfd83b905779452b9021d5f073 | tam22 |
| MapManager.cs | add | 23393 | b4e03c6c05bfd713c61b180c382ff03f3727795fbcb04bad60a5b85f17602fae | tam22 |
| MassageGaugeUI.cs | add | 19726 | c2ce8e853a910ead933e3cae7a2e43f8b9b63a4a4f9373cd20e0edb8f2cc36fb | tam23 |
| MassageModeUI.cs | add | 8349 | fbead81a7a5c3b8c3de98de8cc960923303bdc105b58b1f895c08bc00476c50e | tam22 |
| MassageRejection.cs | add | 5793 | 50f71458a898e56a385f976f6ccf84c0939ec27ff6b094432fb954cdad791b07 | tam23 |
| ModeRuleHint.cs | add | 10306 | ba0719c5f717e870846aa6c63ffdc13efb2614058b5c0ec6e0d5ca74c6d30a5c | tam22 |
| OrderSlotDrag.cs | add | 5730 | 4cf079435e4185b08c7624e45aad9f95ac348a272213ab34caaa76ed542e269a | tam22 |
| PainFlash.cs | add | 11410 | 4e0b79899cb0ec3cb07e2593ec20d654d6113d3fd87834edc6a77c0456208d61 | tam23 |
| PlaybackSpeedButton.cs | add | 14364 | 64fd31201c8a0b504c3edaeccf5a082ee6d65569edf94752c668fb7f35af2e8b | tam20 |
| PoseChangeTalk.cs | modify | 10474 | ccba074c2ebf25e05c9d9e7ec7a3bad13faa9fdb9365d959a1cdd17d9392329a | tam23 |
| Reception/Controllers/DanaAssShakeVisual.cs | add | 5174 | d268c282c4d5c5c8f2c961e81e9d006c2916b7ceb9114c9eece1c9d830717e1e | tam23 |
| Reception/Controllers/DanaExpressionRotator.cs | add | 4885 | e02075d19392161f514d830224da030fe70136f60a4ae2196ade355ebbf64941 | tam23 |
| Reception/Controllers/GameStateManager.cs | add | 21239 | aae370b1c7f9bdf8a4a2420d13f39313c3c2df0f1112d4d8f01c90d977328d8c | tam23 |
| Reception/Controllers/GuestRoutineController.cs | add | 25092 | 779de78739d0b42ea43090a87120154f16cbc72e9a3eb2ae5570bf1ab88dcbca | tam23 |
| Reception/Controllers/PlayerController.cs | add | 13654 | 0b91ce4635cb16c5f6e285e3baf61911c7b25225643aebec9f5972e657253696 | tam22 |
| Reception/Controllers/TouchRefuseCoverRules.cs | add | 5566 | 2b532d1d5d3c54bef1fc14007b19fd5d03b0654232d00a6cd7f802e8f0d55d8e | tam23 |
| Reception/Data/GameState.cs | add | 11917 | 2174041ef4e98208621e8f0d3d09ef29c3959b142cd695aad28d952ea7440021 | tam23 |
| Reception/UI/ObedienceLevelHint.cs | add | 9197 | 0bdaaa2ae2cae6e9c030db55956985bf5c082f30ba676e739095eb9994cab177 | tam22 |
| SaveLoadPanel.cs | add | 5011 | b35cfa89cf2eca3dd709dc70beb30897c13c67850adb607bc5174b8107d2ddb2 | tam23 |
| SaveSlot.cs | add | 14682 | 55d033bf5bc40304c526406c9bb7ad075e1e5ec9228161d2218fc7a3f957909f | tam23 |
| StatusPageBuilder.cs | add | 21278 | 9b5ecd90692171c54d41a8f5a8e0b097c479b8c06216254e9002a9a44b398483 | tam22 |
| SubPoseTogglePill.cs | add | 14410 | c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d | tam22 |
| TMPro/Examples/Benchmark01_UGUI.cs | add | 4440 | 0fbf51c0622d447621277f92e525b5b19becf2c5578e5f0c798384a21ff04be5 | tam23 |
| TMPro/Examples/TMP_TextSelector_A.cs | add | 4067 | 99ae949798d95f827a9ca33b3eeed774cfb2f2203599ddab8245065a61114cb1 | tam23 |
| TipToast.cs | add | 3588 | 18fed37e3e857d2755dc6e5ff7a859bf2167834ec55baa3f6c7e9777265e7848 | tam23 |
| WRMY/Legal/CreditsMenu.cs | add | 21898 | aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c | tam20 |
| WRMY/Legal/LicenseMenu.cs | add | 7077 | f3282c3e6846a50ac103ea8aae501127dbd5a15777cb1e871ca16701928e8bd9 | tam23 |
| WRMY/Lobby/AnalPulse.cs | add | 9245 | 9c6f5d4039c975193ede8f9e0d251b49158f7c4e6535c4da16d9f80322adb74f | tam22 |
| WRMY/Lobby/ChatTable.cs | add | 6266 | 5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5 | tam22 |
| WRMY/Lobby/ChoiceOverlay.cs | add | 10972 | 721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0 | tam20 |
| WRMY/Lobby/DanaLaundryDay.cs | add | 12208 | b97234f102ab6b898952abd5d7cb4b63b5b0019841ba64cef03a1eb07db5a0bb | tam22 |
| WRMY/Lobby/EroUnlocks.cs | add | 10720 | 7f84b030994a16e46cc4e3265bcf14418bcf0b0140ac7d8cbbfc9ae98b0614f2 | tam22 |
| WRMY/Lobby/FertilityIcon.cs | add | 6094 | 6004321c6f441844fa2b1e91563e5cb77b086580548b78ccc527f887c2ebe479 | tam22 |
| WRMY/Lobby/FertilityPulse.cs | add | 6549 | ccd96f215fee4488265ce9d2aa15f4b006ddea99a5a5de48395fe457a73f6f78 | tam23 |
| WRMY/Lobby/HStatus.cs | add | 17213 | 355808a899bd78ba5194e42b9e6a7029e7f01b84d24981e7e2a4b5dedb22b384 | tam22 |
| WRMY/Lobby/LobbyEasterEggs.cs | modify | 17888 | d29cf0a0d6d9292707ed1e37588deeb08219dd5d68daa92442515c2a4ec207a7 | tam23 |
| WRMY/Lobby/MapClickGuard.cs | add | 4093 | 445e28d3e3c4db2f8f66ad7431285fb364e33df0b0388ff3aef8e7e6b46ef2fc | tam23 |
| WRMY/Lobby/MeasureDatabasePage.cs | add | 25015 | c9e845c728ce80937b17cad9d305795b6b4dbd73bbecf60bc95c914831297e5e | tam21 |
| WRMY/Lobby/MeasureDetailPage.cs | add | 45738 | 6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6 | tam16 |
| WRMY/Lobby/OpeningStageScript.cs | add | 76762 | 930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71 | tam17 |
| WRMY/Lobby/SecretCodeWindow.cs | add | 13175 | e6a49de0066414dd760ee5e227ce75214757365b2787b13b71debcb169361c6b | tam20 |
| WRMY/Lobby/SensitivityPage.cs | add | 18730 | 54dc97292c7ee8e22af1b421263554848507df0b38532f35309c47f2bf3265fd | tam21 |
| WRMY/Lobby/SpeakerFocus.cs | add | 12506 | f7cd10fec169b74f524f874b6a9323888c7be3a0800af8bd84c6bf27a59df3d0 | tam22 |
| WRMY/Lobby/StandingFace.cs | add | 9012 | 1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a | tam22 |
| WRMY/Lobby/StartButtonGlow.cs | add | 8964 | 00125d7ed783070f02c9e53bebf7bda15bbf600cd842e828561a84c7c886b6b9 | tam22 |
| WRMY/Opening/OpeningCuts.cs | add | 19507 | b8d381ac3bb5e7209875945d189a80c1ac56538e981896fef5a9ddefd60d97c6 | tam20 |
| WRMY/Opening/PlayerNameEntry.cs | add | 21112 | b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50 | tam17 |

## HOLD / caveats before push

1. **M1Massage.cs runtime NRE**: owner `agent-57/tam22 @f2b69142` blob sha `31a0a173...` drops `.ctor 0x66758` initializers; present in agent-43 merged candidate and agent-43 pushlist. Fix: agent-49/help-tam24 @3e88496d `taming/tam24/helpers/agent-49/fixes/M1Massage.cs` sha `1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259` (17,552 B; == agent-46 recommended M1Massage.cs) or agent-47 candidate equivalent ctor variant sha `8e0c1c6d...` (17,488 B). Do not push owner M1Massage.
2. **Agent-47 hardened candidate @aef5cfbe (latest helper state, 20:02Z)** supersedes agent-43 for the payload: 73 overrides (71 owner + 2 helper-only) with 5 owner files replaced by verified fixes: OpeningStageScript `930a4bfd`->`c671ba3a` (a50), M1Massage `31a0a173`->`8e0c1c6d`, BraPeekSlider `e0817644`->`11c08c65`, ArinStandingLook `24ce689d`->`8a0e78f3`, LockerLobbyReturn `e4cdf3ea`->`a0ca899a` (a54 annotated r3). Its overlay = 542 files / 5,015,720 B = 99 changed + 440 unchanged + manifest/README/deletions; 99/99 candidate blobs match its pushlist; 68/73 of my independently collected blobs match (the 5 differences are these replacements), all 99 entries are accounted for by my 73 + tam13 26. It is overlay-only (no workflow file) with manifest/README at revision 5.
3. **Agent-46 recommended 74-override tree @10e8dbf8** = a47 candidate + `OptionButtons.cs` sha `f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250` (29,438 B, a53) and uses base r3 LockerLobbyReturn `6bb49e99...` (a54 annotated variant `a0ca899a...` differs only by HYPOTHESIS comment lines). Reported 74-tree compile: 6,256e / 37f / 351 zero / 345 true zero+0mk / 11,917 mk / 0 hard / 0 regressions. Decide whether OptionButtons (a 74th file) ships; my counts keep it outside the 73 baseline.
4. **Parse fixtures missing from shipped overlay (F56-01)**: Roslyn baseline/merged evidence uses 4 files from `agent-59/tam02:taming/tam02/wip_partial` (BodyPoseController.cs, FacePartTransitions.cs, SelfActions.cs, WRMY/Lobby/FertilityCycle.cs) applied to BOTH trees. Only FacePartTransitions is superseded by a wave-3 override (tam15). BodyPoseController, SelfActions, FertilityCycle are NOT in tam12 rev3 or agent-43/agent-47 candidates. Raw388 FertilityCycle.cs:400 has invalid C# -> 2 CS1525 errors; raw388 BodyPose+SelfActions produce 3 CS0104 ambiguities; no-fixture compile collapses to 2 errors/1 file (semantics skipped). Either ship the 3 fixtures (labeled partial tam02 wip_partial, hashes below) or replace with clean verified overrides and rerun without fixtures.
   - `BodyPoseController.cs` sha `90115dff8057...` (98,051 B); `SelfActions.cs` sha `bec960f8effc...` (79,916 B); `WRMY/Lobby/FertilityCycle.cs` sha `20a71712f703...` (37,159 B) - full hashes in `evidence/pushlist_agent56.json` `missing_from_merged_candidate_but_in_roslyn_tree`.
5. **tam13 manifest hashes (F56-03)**: 7/26 tam13 manifest sha256/bytes are CRLF working-tree values; committed LF git blobs differ in hash/bytes (content identical). If MDRG manifest is regenerated by hashing git blobs (LF), use LF hashes; my inventory uses git blob bytes.

## Helper-only additions (2) on top of 71

| overlay path | action vs rev4 | bytes | sha256 | branch |
|---|---|---:|---|---|
| RageReaction.cs | add | 26195 | 83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19 | origin/agent-42/help-tam20 @825f78e8 |
| WRMY/Opening/OpeningIntro.cs | add | 31863 | a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb | origin/agent-55/help-tam22 @acbc15d7 |

## Evidence notes

- All 71 canonical + 2 helper-only blobs were read from git (`git show <branch>:<path>`) and hashed; bytes written to `work/tam24_agent56/wave3_overrides/` for compile.
- Independent neutral-cwd compile of 71-owner merged tree: 6,612e / 40 error files / 348 zero-error / 342 true zero+0mk / 12,607 markers / 0 hard; 71/71 targets 0e/0mk; matches agent-43/agent-46/agent-47/agent-48/agent-49. Reverting BodyPose+SelfActions to raw388: 3e/2f; reverting FertilityCycle: 2e/1f; all three: 2e/1f.


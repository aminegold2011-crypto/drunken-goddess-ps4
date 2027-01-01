# tam20 owner agent-59 progress notes

## State 2027-01-01T15:57Z (fresh RDP run 53158986281)
- Harness restored at C:\taming from agent-50 (baseline_wave3, unityrefs/refs2 271, raw388, ilspy_all, ilspycmd, tools).
- Baseline reproduced: 12849 errors / 111 files / 277 zero-error / 271 zero+0mk / 23496 markers (out/baseline.json).
- Branch: agent-59/tam20 (started from main 613896ee).
- Accepted override: WRMY/Legal/CreditsMenu.cs from agent-50 (commit bf19fda1, sha256 aa9e7c4b..., 160e/270mk -> 0/0). Not yet copied into repo overrides.
- WIP candidate protocol: C:\dgps4-a59\work\tam20\cand\<relpath> ; verify with `python work\tam20\verify_one.py <relpath> --quiet` from C:\dgps4-a59.
- Autopush: background powershell (work/tam20/autopush.ps1) mirrors cand/ to repo taming/tam20/helpers/agent-59/wip/ and pushes agent-59/tam20 every 20s.
- Workers: 4 subagents (general) on PlaybackSpeedButton.cs, WRMY/Lobby/SecretCodeWindow.cs, DialogueManager.cs, WRMY/Opening/OpeningCuts.cs (cand paths, not yet saved).
- Helpers: a42 RageReaction.cs, a49 BodyPoseController.cs, a44 WRMY/Lobby/FertilityPage.cs, a50 asked to take WRMY/Lobby/ChoiceOverlay.cs after CreditsMenu.
- Target baseline counts: ChoiceOverlay 178e/345mk, DialogueManager 165/247, OpeningCuts 164/379, RageReaction 159/278, FertilityPage 158/282, PlaybackSpeedButton 154/241, SecretCodeWindow 152/220, BodyPoseController 150/177, CreditsMenu 160/270.
- Free-limit risk: session start 15:42Z; expect limit ~16:20-16:30Z. PUSH EARLY via autopush.

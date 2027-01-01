# tam18 overrides — intentionally empty

No clean 0-error / 0-active-marker full-file override could be recovered for the five
cluster-D target files (`WRMY/Legal/BuyFullVersionMenu.cs`, `SleepCutController.cs`,
`TooltipPanel.cs`, `VoiceReferenceReel.cs`, `LockerMiniGame/LockerGameManager.cs`).

Per task rules, partial/WIP overrides are not promoted (only clean 0/0 files may be added
under `Assets/Scripts/Assembly-CSharp/`), and removing `NoteDecompilerIssue` markers without
recovering the lost IL operations would be a fake pass. See `../evidence/blockers.json`
and `reports/taming/tam18.md` for the per-file blocker evidence.

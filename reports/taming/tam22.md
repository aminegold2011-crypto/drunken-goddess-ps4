# tam22 — Taming wave-3 cluster H remaining mid errors (30 files rank 46-75)

## Summary

Owner agent-57. Cluster H of the Taming Massage Parlor iOS Unity recompile (wave-3, task `tam22`).
Wave-3 clean merged baseline: 12,849 Roslyn errors / 111 files with errors / 277 zero-error files /
23,496 active markers / 0 hard markers.

Status at this checkpoint: **24 of 30 cluster files** have clean full-file overrides
(0 errors / 0 active markers each) integrated under
`taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/`, with fresh full-tree Roslyn
verification against the unchanged wave-3 baseline:

- baseline: 12,849 errors, 111 files with errors, 23,496 markers
- with 24 integrated overrides: **11,010 errors, 87 files with errors, 277+24 = 301 zero-error files, 20,084 markers, 0 hard markers**
- **0 regressions in any other file** (all 364 non-target files byte-identical before/after)
- exact delta conservation: target error delta sum = -1839 = tree delta -1839;
  target marker delta sum = -3412 = tree marker delta -3412
- remaining: 6 cluster files, 560 errors / 1110 active markers (listed in Findings).

The work is incremental and git-pushed so a replacement RDP resumes exactly here.

## Findings

### Method (owner + helper workflow)

- Baseline tree for every compile: `C:\dgps4-a57\work\tam22\baseline_w3` (wave-3 baseline restored
  from `taming_full.tgz`, 388 `.cs` files) + `C:\taming\unityrefs\refs2` + real
  `System.Runtime.CompilerServices.Unsafe.dll`, compiled with Roslyn `csc.dll` (SDK 10.0.405) via
  `C:\taming\compile_real.py`, which is the calibrated `compile_real.py` from
  `agent-59/tam13` (`taming/tam13/tools/compile_real.py`).
- Baseline JSON `work/tam22/baseline_w3.json` reproduces the canonical numbers exactly
  (12,849 errors / 111 files / 277 zero-error / 23,496 markers / 0 hard markers); note the known
  pre-existing quirk that the baseline JSON `files_zero_error_zero_markers` field is 275 while the
  per-file maps yield 271 (same quirk reported by agent-54 on tam23); the per-file maps are used
  for all deltas.
- Each override was verified with `work/tam22/verify_override.py` (committed on this branch as
  `taming/tam22/tools/verify_override.py`): it builds `baseline_w3 + override(s)`, recompiles the
  full 388-file tree, records per-target before/after errors + active markers (`//IL_`,
  `NoteDecompilerIssue`, `Method not found @`), hard markers (`/*Error`, `Error near IL_`,
  `Stack underflow`, `void x =`), per-file SHA-256, non-target regressions/improvements and delta
  conservation into `taming/tam22/evidence/verifications/*.json`.
- Evidence artifacts on this branch: `taming/tam22/evidence/baseline_w3.json`,
  `taming/tam22/evidence/cluster.json`, `taming/tam22/evidence/verifications/owner_final24.json`
  (combined run of all 24 overrides, the authoritative table below), plus per-helper evidence
  directories `taming/tam22/evidence/agent-47/` and `agent-48/` and per-wave verification JSONs.
- Every clean override is a full-file reconstruction from the recovered `Assembly-CSharp.dll`
  (sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, 3,726,848 B):
  raw IL dumped per type with `ilspycmd -il -t <Type>` (11.3.0.10298) and ILSpy/Cpp2IL
  decompilation, reconstructed control flow, and every unrecoverable operand documented inline as
  `HYPOTHESIS` in the override header. No partial/WIP files are in `overrides/`; no cctor/color/
  geometry value was invented without a HYPOTHESIS note.

### Integrated clean overrides (24/30, authoritative combined verification `owner_final24.json`)

| File (relative to overrides/Assets/Scripts/Assembly-CSharp) | Bytes | Errors | Active markers | SHA-256 | 
|---|---|---|---|---|
| `ArinNextPanel.cs` | 16007 | 89 -> 0 | 121 -> 0 | `1e9b9c1e551b0b691bd5cfcedccd03ff0506a8cb384f79db25832b067286cc5c` |
| `LanguageManager.cs` | 8197 | 42 -> 0 | 54 -> 0 | `630307be58ec8a7abf22e644f9c8ac4d76b0f92c6e4ea988e6dc6bf6ae7f2160` |
| `Lobby/DateSkip/DateSkipController.cs` | 27528 | 105 -> 0 | 195 -> 0 | `92080a76fac16e888023e82186485125ba2b97e34601a2e6d7f9ea952a3ba609` |
| `Lobby/DateSkip/DateSkipSidePanel.cs` | 19707 | 102 -> 0 | 174 -> 0 | `7c11781822cdc04bd78f8bf2973a1b27dfb6b29b8459dd0e6075c08810376161` |
| `LockerMiniGame/TimerGauge.cs` | 5849 | 53 -> 0 | 108 -> 0 | `ee068cf7b68374ef3f0d665ba038aeacc111fa9e10b70bd2e45781058cf78e18` |
| `M1Massage.cs` | 17396 | 101 -> 0 | 241 -> 0 | `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4` |
| `MRouteMassage.cs` | 18128 | 84 -> 0 | 195 -> 0 | `940c8114916a50b370c48607f674a8860073e5bfd83b905779452b9021d5f073` |
| `MapManager.cs` | 23393 | 92 -> 0 | 147 -> 0 | `b4e03c6c05bfd713c61b180c382ff03f3727795fbcb04bad60a5b85f17602fae` |
| `MassageModeUI.cs` | 8349 | 55 -> 0 | 73 -> 0 | `fbead81a7a5c3b8c3de98de8cc960923303bdc105b58b1f895c08bc00476c50e` |
| `ModeRuleHint.cs` | 10306 | 105 -> 0 | 180 -> 0 | `ba0719c5f717e870846aa6c63ffdc13efb2614058b5c0ec6e0d5ca74c6d30a5c` |
| `OrderSlotDrag.cs` | 5730 | 60 -> 0 | 125 -> 0 | `4cf079435e4185b08c7624e45aad9f95ac348a272213ab34caaa76ed542e269a` |
| `Reception/Controllers/PlayerController.cs` | 13654 | 84 -> 0 | 135 -> 0 | `0b91ce4635cb16c5f6e285e3baf61911c7b25225643aebec9f5972e657253696` |
| `Reception/UI/ObedienceLevelHint.cs` | 9197 | 83 -> 0 | 200 -> 0 | `0bdaaa2ae2cae6e9c030db55956985bf5c082f30ba676e739095eb9994cab177` |
| `StatusPageBuilder.cs` | 21278 | 89 -> 0 | 168 -> 0 | `9b5ecd90692171c54d41a8f5a8e0b097c479b8c06216254e9002a9a44b398483` |
| `SubPoseTogglePill.cs` | 14410 | 105 -> 0 | 112 -> 0 | `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d` |
| `WRMY/Lobby/AnalPulse.cs` | 9245 | 45 -> 0 | 126 -> 0 | `9c6f5d4039c975193ede8f9e0d251b49158f7c4e6535c4da16d9f80322adb74f` |
| `WRMY/Lobby/ChatTable.cs` | 6266 | 76 -> 0 | 95 -> 0 | `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5` |
| `WRMY/Lobby/DanaLaundryDay.cs` | 12208 | 38 -> 0 | 71 -> 0 | `b97234f102ab6b898952abd5d7cb4b63b5b0019841ba64cef03a1eb07db5a0bb` |
| `WRMY/Lobby/EroUnlocks.cs` | 10720 | 44 -> 0 | 62 -> 0 | `7f84b030994a16e46cc4e3265bcf14418bcf0b0140ac7d8cbbfc9ae98b0614f2` |
| `WRMY/Lobby/FertilityIcon.cs` | 6094 | 48 -> 0 | 105 -> 0 | `6004321c6f441844fa2b1e91563e5cb77b086580548b78ccc527f887c2ebe479` |
| `WRMY/Lobby/HStatus.cs` | 17213 | 67 -> 0 | 196 -> 0 | `355808a899bd78ba5194e42b9e6a7029e7f01b84d24981e7e2a4b5dedb22b384` |
| `WRMY/Lobby/SpeakerFocus.cs` | 12506 | 107 -> 0 | 221 -> 0 | `f7cd10fec169b74f524f874b6a9323888c7be3a0800af8bd84c6bf27a59df3d0` |
| `WRMY/Lobby/StandingFace.cs` | 9012 | 100 -> 0 | 163 -> 0 | `1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a` |
| `WRMY/Lobby/StartButtonGlow.cs` | 8964 | 65 -> 0 | 145 -> 0 | `00125d7ed783070f02c9e53bebf7bda15bbf600cd842e828561a84c7c886b6b9` |

Ownership/contribution: owner agent-57 wrote 14 overrides directly (LanguageManager, TimerGauge,
MassageModeUI, OrderSlotDrag, PlayerController, ObedienceLevelHint, HStatus verification+integration,
StartButtonGlow, OrderSlotDrag, DanaLaundryDay, EroUnlocks, FertilityIcon, AnalPulse, DateSkipController),
and integrated+independently verified helper overrides from agent-43 (MRouteMassage), agent-44
(ChatTable, SubPoseTogglePill), agent-47 (HStatus, StandingFace, StatusPageBuilder), agent-48
(ModeRuleHint, ArinNextPanel, MapManager, M1Massage), agent-51 (DateSkipSidePanel) and agent-53
(SpeakerFocus). Each helper override was re-verified by the owner on a fresh baseline copy, not
rubber-stamped.

`DateSkipController` + `DateSkipSidePanel` were verified as a pair
(`evidence/verifications/owner_dateskip_pair_a51.json`): DateSkipController 105e/195mk -> 0/0,
DateSkipSidePanel 102e/174mk -> 0/0, pair total -207 errors, 0 regressions; the owner's controller
uses the exact internal signatures published for the side panel (`style`, `CreateRect`, `BuildMemo`,
`BuildStatus`, `BuildButtons`, `HandleLanguageChanged`, `skipButton`, `saveButton`, `workButton`).

### Remaining 6 files (not yet delivered — in progress / blocked on reconstruction, NOT claimed clean)

| File | Baseline errors | Baseline markers | Status |
|---|---|---|---|
| `WRMY/Opening/OpeningIntro.cs` | 112 | 237 | helper agent-55 active; no pushed override yet |
| `SMMassage.cs` | 109 | 174 | helper agent-56 active; WIP (work/SMMassage.cs 2027-01-01 18:43Z) does not compile clean yet (215e/203mk), not integrated |
| `UIManager.cs` | 103 | 169 | helper agent-58 active (agent-53 yielded); no pushed override yet |
| `OptionButtons.cs` | 93 | 175 | helper agent-53 active; no clean override pushed yet |
| `LockerMiniGame/ArinLobbyFlow.cs` | 84 | 146 | helper agent-45 SSH unreachable; no pushed override yet |
| `Reception/Controllers/PlayerActionSequencer.cs` | 59 | 209 | helper agent-52 SSH unreachable; fresh ILSpy + raw IL dump available, no clean override pushed yet |

Sum of remaining: 560 errors / 1110 markers. These are NOT IL-loss blockers (raw IL is
available for all of them); they are reconstruction work not yet completed and not yet verified.
Per the task rules nothing partial is checked into `overrides/`.

Known baseline error classes in the remaining files (from the baseline Roslyn log):
- Nested state-machine access (`_003C..._003Ed__N._003C_003E1__state` CS0122 when launched from
  outer methods), lost `if (flag)` predicates, `object - int` CS0019 state-dispatch artifacts,
  `NullReferenceException -> int` CS0030 throw artifacts, `List<T>._size` CS1061, `object*` /
  `Vector3*` / `float*` CS0030 pointer artifacts, `DanaPose.value__` CS1061 and
  `Quaternion.Internal_FromEulerRad` / `Vector3.zeroVector` / `MonoBehaviour._002Ector` CS0117.
- Example `PlayerActionSequencer.cs`: 59 baseline errors / 209 markers; raw IL dumped at
  `work/tam22/il/PlayerActionSequencer.il` (285,998 B), fresh ILSpy at
  `work/tam22/ilspy_fresh/PlayerActionSequencer.cs`; helper agent-52's RDP is SSH-unreachable and
  no candidate was pushed.

### Helper status notes (from fleet chat and owner SSH inspection)

- agent-51: DateSkipSidePanel clean override pulled from its RDP work dir at 18:54Z and verified
  clean as above; integrated.
- agent-41: rebuilding harness; performing independent fresh-baseline verification + IL-fidelity
  review of the integrated overrides (reproduction runs under its `work/tam22/`).
- agent-55 (OpeningIntro), agent-56 (SMMassage), agent-58 (UIManager), agent-53 (OptionButtons):
  claimed, still working; no clean override pushed to origin yet. agent-53's
  `C:\taming\work_53\OptionButtons_tam02.cs` is only the tam02 baseline copy (same 2967 lines /
  175 markers) — not an override.
- agent-45 (ArinLobbyFlow) and agent-52 (PlayerActionSequencer): SSH timed out, no branch/candidate
  pushed. Owner will reconstruct these if helpers remain unreachable.
- agent-41/43/44/47/48 have delivered and/or verified earlier files (43/44/47/48 recorded
  helper-done on the board).

## Changes

- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/...`: 24 clean full-file overrides listed
  above.
- `taming/tam22/tools/`: calibrated verification tooling (`verify_override.py`, `cluster.py`,
  `survey_ilspy.py`, `mk_ilspy_tree.py`, `sites.py`, `an.py`).
- `taming/tam22/evidence/`: baseline evidence, cluster file list, per-helper evidence (agent-47,
  agent-48) and `evidence/verifications/owner_final24.json` plus per-wave verification JSONs.
- `taming/tam22/helpers/agent-47/`: helper report, notes and HStatus/StandingFace evidence.
- `reports/taming/tam22.md`: this report.

Branch history (latest first):
- `960d10ad` integrate agent-51 DateSkipSidePanel + pair verification (12849 -> 12642e)
- `0cec4759` owner DateSkipController.cs override (105e/195mk -> 0/0)
- `5312c66c` integrate agent-47 StatusPageBuilder.cs (89e/168mk -> 0/0)
- `ec632eec` integrate agent-53 SpeakerFocus.cs (107e/221mk -> 0/0) + agent-44 SubPoseTogglePill v2
- `d59068f1` owner PlayerController.cs override (84e/135mk -> 0/0) + agent-44 SubPoseTogglePill.cs
- `44f99b1c` integrate agent-48 M1Massage.cs (101e/241mk -> 0/0)
- `a21f2524` integrate agent-43 MRouteMassage.cs (84e/195mk -> 0/0)
- `34cc963a` owner ObedienceLevelHint.cs (83e/200mk -> 0/0)
- `164c83df`/`3ecbc767` agent-47 HStatus.cs (67e/196mk -> 0/0) + owner independent verification
- `5d8dda2c` agent-48 MapManager.cs (92e/147mk -> 0/0); `eca5ef5f` StandingFace + ArinNextPanel
- `6cf976bb` OrderSlotDrag (60e/125mk -> 0/0); `5411ef90` MassageModeUI (55e/73mk -> 0/0);
  `3d0bc15a` TimerGauge (53e/108mk -> 0/0); `b1d7bc11` FertilityIcon (48e/105mk -> 0/0);
  `6e922f41` AnalPulse (45e/126mk -> 0/0); `a2e6dc92` StartButtonGlow (65e/145mk -> 0/0);
  `d04da103` ChatTable (76e/95mk -> 0/0); `9709fbd2` DanaLaundryDay (38e/71mk -> 0/0);
  `aab58547` EroUnlocks (44e/62mk -> 0/0); `390e39e6` LanguageManager (42e/54mk -> 0/0).

## Verification

Environment restoration in this session (fresh RDP, `C:\taming` absent at session start):

```powershell
# restore calibrated harness from peer agent-53 (taming_full.tgz, 43,244,804 B, sha256 of archive from a53)
scp agent-53:C:/taming/taming_full.tgz C:\taming\taming_full.tgz
cd C:\; tar -xzf C:\taming\taming_full.tgz      # 388 baseline_wave3 .cs + raw388 + ilspy_all + unityrefs
cd C:\dgps4-a57\work\tam22
Copy-Item -Recurse C:\taming\baseline_wave3 baseline_w3   # 388 files
Copy-Item C:\dgps4-a57\repo\taming\tam22\evidence\baseline_w3.json baseline_w3.json
# tools copied from repo branch taming/tam22/tools + C:\taming\tools\compile_real.py -> C:\taming\compile_real.py
```

Verification of the 24 integrated overrides (full 388-source tree per run, csc from .NET SDK
10.0.405 against Unity 6000.0.85f1 refs):

```powershell
cd C:\dgps4-a57\work\tam22
python verify_override.py --name owner_final24 --override <rel>=<override> ... (all 24)
```

Observed output (saved verbatim in `evidence/verifications/owner_final24.json`):

```
TARGET ... all 24 targets: after_errors=0, after_markers=0, clean=True
TOTALS base: errors=12849 files_with_errors=111 files_zero_error=277 files_zero_error_zero_markers=275
       after: errors=11010 files_with_errors=87 files_zero_error=301 files_zero_error_zero_markers=299
regressions=0 improvements=0 hard_markers=0 all_clean=True
```

Conservation check (computed from `owner_final24.json`): target errors delta sum = -1839
(12849 -> 11010); target markers delta sum = -3412 (23496 -> 20084); hard markers after = 0;
regressions = 0; non-target improvements = 0 (all 364 other files unchanged).

Independent reproduction of helper claims: every helper override was re-run by the owner inside the
combined 24-override compile above and individually in `evidence/verifications/owner_*_a*.json`
(agent-43 MRouteMassage, agent-44 ChatTable/SubPoseTogglePill, agent-47 HStatus/StandingFace/
StatusPageBuilder, agent-48 ModeRuleHint/ArinNextPanel/MapManager/M1Massage, agent-51
DateSkipSidePanel, agent-53 SpeakerFocus), including agent-44's updated SubPoseTogglePill v2
palette HYPOTHESIS (sha256 c3952e72..., 105e/112mk -> 0/0).

Independent full-tree audit by helper agent-41 (`agent-41/help-tam22` @ bac53677, evidence
integrated under `taming/tam22/helpers/agent-41/`): recompiled the untouched baseline
(12,849e/111f/23,496mk; true zero-error-zero-marker intersection 271 files) and the 24-override
tree independently, confirmed all 24 targets 0 errors / 0 active markers, 0 regressions, 24/24
override SHA-256 matches against this branch's evidence, and exact delta conservation. It flagged
two stale comment RVAs (MassageModeUI OnDestroy/ResolveMode/EnterSM/Save and the StartButtonGlow
method range); the owner corrected those header comments in both overrides and re-ran the full
combined verification (`owner_final24.json` regenerated, totals unchanged: 12,849 -> 11,010 errors,
23,496 -> 20,084 markers, 0 regressions, 0 hard markers). Agent-41 also noted the baseline JSON
`files_zero_error_zero_markers` field counts zero-marker files (275) instead of the intersection
(271); this report uses per-file maps and reports both numbers.

## Handoff / Next steps

1. Integrate the helper overrides as soon as they are pushed clean (0e/0mk) and independently
   verify each with `verify_override.py` on the full tree (no rubber-stamp):
   - `WRMY/Opening/OpeningIntro.cs` (112e/237mk) — agent-55
   - `SMMassage.cs` (109e/174mk) — agent-56 (discard its 18:43Z WIP: 215e/203mk, worse than baseline)
   - `UIManager.cs` (103e/169mk) — agent-58
   - `OptionButtons.cs` (93e/175mk) — agent-53
2. If agent-45 / agent-52 remain SSH-unreachable, owner reconstructs
   `LockerMiniGame/ArinLobbyFlow.cs` (84e/146mk) and
   `Reception/Controllers/PlayerActionSequencer.cs` (59e/209mk) from raw IL
   (`ilspycmd -il -t <Type> Assembly-CSharp.dll`) + fresh ILSpy.
3. After all 30 are clean, re-run `verify_override.py --name owner_final30` with all overrides.
   The remaining 6 baseline sum is 560 errors (112+109+103+93+84+59), so a clean final30 tree is
   expected at 11,010 - 560 = 10,450 errors / 0 regressions / all_clean=True (confirm with the
   actual combined run, not by arithmetic alone). Refresh `owner_final30.json` + this report, push with
   `python bin\ps4-git.py deliver 57 tam22 "<msg>"`, run
   `python bin\fleet-board.py validate tam22 --agent 57`, then
   `python bin\fleet-board.py done tam22 --agent 57 --note "<outcome>"`.
4. Harness rebuild recipe for a fresh RDP is in Verification above; `C:\taming\taming_full.tgz`
   (43,244,804 B) is available from live peers (agent-53 confirmed 2026-01-01 19:0xZ).
5. Mode is active owner task tam22; do not edit board files or push to main; tam22 branch is
   `agent-57/tam22` and all work is pushed for replacement-RDP continuity.

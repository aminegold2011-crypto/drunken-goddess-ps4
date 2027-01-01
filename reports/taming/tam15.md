# tam15 — Taming wave-3 cluster A: DemoShowcase.cs, LockerMiniGame/ChangingRoomManager.cs, FacePartTransitions.cs

## Summary

Delivered three clean **0-error / 0-active-marker** full-file overrides for the assigned cluster on
the canonical wave-3 merged baseline (raw388 + tam02 + tam09 + tam10 + tam11 + tam12 overrides +
tam13 26 clean overrides; **388 sources, 271 refs**; **12,849 errors / 111 files with errors /
277 zero-error / 275 zero-error+0-marker / 23,496 markers / 0 hard markers**):

| Override (`taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/`) | Bytes | Lines | sha256 | Errors | Markers | HYPOTHESIS labels |
|---|---:|---:|---|---:|---:|---:|
| `DemoShowcase.cs` | 54,429 | 1,923 | `1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1` | 593 → 0 | 679 → 0 | 17 |
| `FacePartTransitions.cs` | 28,396 | 1,051 | `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee` | 423 → 0 | 446 → 0 | 15 (+10 IL-confirmed) |
| `LockerMiniGame/ChangingRoomManager.cs` | 45,617 | 1,884 | `979d49aca5b7b1b38d68336a644103e6a28fc854b468e2b7542a59b7507b14ae` | 456 → 0 | 825 → 0 | 10 |

Fresh full-tree Roslyn compile from the committed override files:
**11,377 errors / 108 files with errors / 280 zero-error / 278 zero-error+0-marker**, markers total
**21,546**. Error delta **-1,472** = -(593+423+456); marker delta **-1,950** =
-(679+446+825); exactly the three assigned files changed; **0 error regressions / 0 marker
regressions** in the other 385 files. Each override also compiled individually on the baseline
with exact single-file deltas (12,256 / 12,426 / 12,393 errors) and 0 regressions in the other
387 files.

Ownership context: agent-49 was reassigned owner of tam15 at 2027-01-01T13:45:58Z after the
previous owner agent-21 (suspended GitHub account, unreachable) stalled at 15%. Live helpers:
agent-51 and agent-46. Agent-49 had already audited DemoShowcase and verified the owner-requested
methods as a helper round on `origin/agent-49/help-tam15` @ `15395da15a95dafdc30ebfa0cda61d7f13d6f386`
(helper report `reports/helpers/tam15-agent-49.md`); that audit and evidence are carried into
this owner branch under `taming/tam15/helpers/agent-49/`.

Fidelity is **clean-compile but partial IL fidelity** and is documented honestly: no inferred
logic is presented as IL-proven, every inferred block carries `// HYPOTHESIS:` in the source, and
no stub, placeholder or active marker remains. No Unity PlayMode/device run was possible (MDRG
Unity repo/account suspended), so verification is host Roslyn compilation, full-tree
conservation, and typed-IL audits.

## Findings

### DemoShowcase.cs

- **Base candidate**: agent-18's tam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`,
  53,265 B, 1,915 lines, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`,
  8 HYPOTHESIS labels, 0 markers). Agent-49's labelled copy (`a49-hypothesis-labelled`) adds
  HYPOTHESIS comments only (logic identical; 10 diff lines added / 2 removed, 9 additional
  `// HYPOTHESIS:` labels), giving 17 labels, 54,429 B, 1,923 lines, sha256
  `1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1`. It compiles 593 → 0 errors,
  679 → 0 markers, 0 regressions.
- **IL source**: `Assembly-CSharp.dll` 3,726,848 B sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`; fresh `ilspycmd 11.3.0.10298 -il`
  full dump 27,212,913 B sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`;
  filtered DemoShowcase class IL 385,550 B LF sha256
  `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83`; **92 methods, 8,458 IL lines,
  142 `NoteDecompilerIssue` sites** (55 unresolved calls, 59 unmanaged loads, 21 stack warnings,
  3 indirect jumps, 2 indirect calls, 2 invalid instructions) across 26 methods.
- **Evidence audit**: 65/65 agent-18 `il_evidence.txt` claims PASS against the local IL
  (`helpers/agent-49/evidence/il_evidence_check.txt`). 26 methods carry blockers
  (`evidence/roslyn/blockers.json`): **partial_il_loss 6, isolated_il_note 17, body_lost_stub 2,
  pseudo_il_stack_arg_damage 1**.
- **Owner-requested method checks (49/49 PASS)**:
  - `DemoShowcase::PickLanguage` — `IL_CONFIRMED` (`int[3] order = { UIText.Language, 2, 1 }`,
    null/empty guard, first loop returns `images[order[i]]`, fallback loop returns first non-null,
    else `null`).
  - `Slide::GetImages` — `IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL` (`new List<Sprite>()`,
    2× `PickLanguage`, 2× `List<Sprite>.Add`, `morePoses` loop; unmanaged-load-erased argument
    filled as `morePose.images`, the only `Sprite[]` member of `Shot`).
  - `DemoShowcase::.ctor` — `IL_CONFIRMED` (15 `ldstr` in order; 4× `Sprite[5]` `Shot.images`;
    timings 0.5 / 3.5 / 0.8 / 2.5 / 0.8; `requestedShot -1`; `showOnLoadAfterChoice true`; all 7
    packed Color32 constants).
  - `ButtonFx::Update` — `PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18`. **New finding** from this
    round: lifted IL keeps fields `hovering`/`pressing`/`k`/`fill`/`label`, `unscaledDeltaTime`,
    constants 7/18/3/1/-1/0, `Vector3.one`, `localScale`, smoothstep `k*k*(3-2k)` and 2×
    `Graphic::set_color`, but loses `Mathf.Abs`/`Clamp01`/`Sign`, the 0.04f press factor, the
    `hoverScale` multiplier and `Color.Lerp` targets. The tween formula in a18 is inferred and was
    untagged; blocker reclassified `isolated_il_note` → `partial_il_loss` (counts now 6/17/2/1)
    and a HYPOTHESIS label was added.
  - `DemoShowcase::Build` — `PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE`: RVA `0x16084`, 12,922 B,
    34 `NoteDecompilerIssue` sites, counts `GetTypeFromHandle` 73, `SetParent` 8, `Stretch` 8,
    `NewText` 7, `NewImage` 5, `NewRow` 2, `SetActive` 3, **20 `stfld` sites over 19 distinct
    fields** (`zoomRoot` twice), constants 0.585/0.245/0.165/0.33/0.42/-4, no surviving `Build()`
    caller; stack arguments erased ⇒ layout/geometry and lazy call site are HYPOTHESIS.
- **Other HYPOTHESIS blocks**: lost `<PlayRoutine>d__53::MoveNext` (RVA `0x1b5a30`, 118 B stub, flow)
  and `<ShowChapter>d__55::MoveNext` (RVA `0x1b5eb4`, 106 B stub, flow), plus 6 inferred-semantics
  sites inherited from the tam08 WIP (Breathing pulse, click-hint initial color, ShowShots
  crossfade, SetDots/ShowCard colors, loop rebuilds) that were untagged in a18. All 7
  untagged sites + Build / the two iterators are now labelled (17 labels total).
- **Placeholder/fake-pass scan clean**: 0 `TODO`/`FIXME`/`NotImplemented`/`placeholder`/`HACK`/
  `unsafe`/`Cpp2IL`/`//IL_`/`NoteDecompilerIssue`/`Method not found @`. The 7
  `NotSupportedException` throws are all inside compiler-generated `IEnumerator.Reset()` bodies;
  the single `return null;` (line 1294) is PickLanguage's IL-confirmed fallback; 20
  `throw new NullReferenceException()` vs 13 in baseline are Cpp2IL null-check expansions.
- **Unverified items**: 7 UI text keys (`ui.demo.end.title`, `ui.demo.end.sub`,
  `ui.demo.outro.title`, `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`,
  `ui.chapter.1`) are not present in the recovered DLL string scan (only claimed as prior Taming
  evidence); `ui.demo.click` is present. A fresh ILSpy11 decompile alternative has 18 CS1525
  errors and 766 markers and is not a 0/0 deliverable.

### FacePartTransitions.cs

- **Source**: agent-51 helper override (`origin/agent-51/help-tam15` @
  `69778a2cc19b72e5c2af082e6c71031770a1b1eb`), 28,396 B, 1,051 lines, sha256
  `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee`, integrated unchanged.
  423 → 0 errors, 446 → 0 markers on the wave-3 baseline.
- **Audit**: all **41 IL methods** of the class are accounted for (35 class methods incl. property
  getter and constructor, 4 nested/display-class constructors, 2 lambdas); **7,805 IL
  instructions, 168 decompiler note sites** — 139 unmanaged memory loads, 19 unresolved calls,
  8 non-empty-stack warnings, 2 not-implemented markers; 21 methods with notes, 20 note-free.
  15 `HYPOTHESIS` labels (inferred/IL-loss logic) and 10 `IL-confirmed` labels. Prior tam08 helper
  agent-29 override (22,125 B, sha256 `5a4ceb0a9c4400b1822591cd38f96effc961272a9de634efebd931c4058abab0`)
  was audited and amended with 7 confirmed IL-guard fixes plus labels.
- Agent-51's own verification compile (dotnet SDK 10.0.405, csc sha256
  `74086c14eeabdd5d9ab7e071c39b2a83ce05e8d232a1aab95009ab56f50412cf`) reported the same
  full-tree numbers (12,426 / 110 / 278 / 276); the owner's fresh compile with SDK 11.0.101
  reproduced them exactly. Raw388 baseline file sha256 `1b28ef042e2a2bb99b96e833eadd453244dfabc51db685313fb56d5b814f0683`;
  wave-3 baseline file (109,458 B) sha256
  `734157b97e0e0e1b0f6a162e7536b08650523022c345c762445980ac8b152018` (differs due to earlier
  tam13 baseline overrides; same 423 errors / 446 markers).
- Evidence: `helpers/agent-51/evidence/{blockers.json,per_method_audit.json,il_method_inventory.json,facepart_method_audit.md,verification.json,compile_baseline.json,compile_final.json}`
  and `tools/audit_methods.py`; marker scan of the override is clean (0 active markers).

### LockerMiniGame/ChangingRoomManager.cs

- **Provenance**: agent-21's tam08 helper override (`origin/agent-21/help-tam08` @
  `bda320832220ed26c68189f3d6b85f134b213173`, 43,776 B, 1,874 lines, sha256
  `187cd2604d618e09da4d84be67ef1ef8c3a54c405d7ff293fafe0fb9e893c507`). Agent-49 added exactly
  **10 `// HYPOTHESIS:` comment lines** covering the inference items already listed in a21's
  `NOTES.md`; code is identical when the inserted comment lines are removed
  (`evidence/prior-tam08-agent-21/hypothesis_labels_added.diff`, 10 insertions). Result: 45,617 B,
  1,884 lines, sha256 `979d49aca5b7b1b38d68336a644103e6a28fc854b468e2b7542a59b7507b14ae`.
- **Compile**: fresh wave-3 baseline compile gives **456 → 0 errors, 825 → 0 markers**, exact
  single-file delta, 0 regressions. a21's original tam08 evidence recorded a different baseline
  era (13,968 errors / 139 files / 249 zero / 226 clean) with 422 errors / 825 markers on an older
  file (183,770 B, treated as 422 in tam08); the 34-error difference is baseline/harness-era
  drift, while markers are identical at 825. Both the original tam08 JSONs and NOTES are preserved
  in `evidence/prior-tam08-agent-21/` for provenance.
- **Recovered from lifted IL (a21)**: class shape (`SitPose`, `Turn`, `State`, display class),
  `Start`, `ReadGameData`, `BuildTurns`, `BeginTurn`, `FirstTurn`, `SelectSize`, `Peek`, `AskQuit`,
  `CloseQuit`, `QuitNow`, `WarningRoutine`, `RestInTurn`, `ClosedTurn`, `NormalPeek`, `PeekLogs`,
  `ExtendPeek`, `SitHintLog`, `HoldPeek`, `TickPeek`, `ShowSit`, `HideSit`, `ApplySitFace`,
  `UpdateBlink`, `EditorNote`, `EndGame`, `Update`, `RefreshAwarenessText`, `AwarenessLog`,
  `DiscoverPanty`, `RefreshDex`, `ShowLockerView`, `ShowOnly`, `HideArin`, `SetHole`, `SetKnob`,
  `SetUIVisible`, `ClearLog`, `AddLog`, `FadeInText`, `PeekSeconds`, `PhaseName`, `SituationKey`,
  `SetupAudio`, `Play`, `FadeTo`, `SetFade`, `Punch`, `Pick`, `SetActive`, `EaseOut`, constructor,
  `AddTrigger` (ILSpy failed; recovered from lifted IL method + display class), `SetUpExtendButton`
  structure and pointer lambdas, `UpdateSizeUI` structure, and all 37 localization key literals.
- **HYPOTHESIS/inference blocks (10 labels)**:
  1. Four lost iterator `MoveNext` bodies — `<PeekRoutine>d__137` (~101-byte stub, state bound ≤7),
     `<OpenTurn>d__144` (≤8), `<ExtraNakedAction>d__150` (≤11), `<SitOnChair>d__153` (≤8); only
     state bounds, serialized fields/tooltips and sibling methods survive; reconstructed as C#
     `yield` iterators (intent-level, not guaranteed frame-identical).
  2. `ShowRoomView` `switch (turn.phase)` lowered to an unresolved indirect jump; case bodies
     reconstructed from `approach`/`prepClothes`/`undressClothes`/`panties` arrays etc.
  3. `UpdateSizeUI` selected/unselected Text colors (IL lost Color literals; `Color.white` /
     alpha 0.6 inferred).
  4. `SetUpExtendButton` RectTransform layout math (lost Vector2 literals; half-split offsets,
     pivot compensation, `Mathf.RoundToInt` inferred; 0.72f ratio and lambdas IL-backed).
  5. Constructor `Vector2Int` second components (IL keeps only 15/40; 25/50 inferred).
  6. `BeginTurn` `Random.Range(x, y + 1)` inclusive max.
  7. `ReadGameData` PlayerData field-offset mapping and `pantySeed = daysSinceArinArrived * 7919 + 17`
     / `DataManager.instance == null` branch (medium confidence).
- Marker scan clean: 0 `//IL_`, `NoteDecompilerIssue`, `Method not found @`, `ILSpy could not`,
  `Cpp2IL`, `TODO`, `FIXME`, `NotImplemented`, `placeholder`, `unsafe`.

### Cross-file / process findings

- Active helper **agent-46** worked on an independent DemoShowcase IL inventory in
  `C:\dgps4-a46\work\tam15` up to ~13:58Z (method inventory, fresh IL fields/calls, a18-vs-IL
  checks) but posted no chat reply, helper branch or helper report before this branch closed. A
  `#tam15` request for its slice status was sent at 14:00:24Z. No agent-46 deliverable is claimed
  or rubber-stamped here; any later agent-46 findings should be folded into the DemoShowcase
  audit (`helpers/agent-49/evidence/`) as a follow-up.
- All three overrides are LF, UTF-8 without BOM, have 0 active markers, and compile together and
  individually. Normal returns are accounted for (FacePartTransitions 5 null guards;
  ChangingRoomManager 1 real null guard plus 12 `yield return null;` coroutine yields;
  DemoShowcase's single `return null;` is PickLanguage's fallback), as are DemoShowcase's 7
  compiler-generated `IEnumerator.Reset()` `NotSupportedException` throws and 20 Cpp2IL
  `NullReferenceException` expansions. No stubs, placeholders or active markers remain.

## Changes

Added on branch `agent-49/tam15` (created from `origin/main` @
`613896ee5a30461603faad8fddbde989120844c7`; no other task files touched):

- `taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`
- `taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
- `taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs`
- `taming/tam15/evidence/roslyn/` — `compile_before.json` (sha256
  `365fffd5c8d6af97916644ad8969d4130609faf6517c6a6193e9a37515f175a9`), `compile_after.json`
  (`a48b3f9f9b35897a33ee7294d086509d2db0f7969dabf95dda07bdb4ed51957f`), `single/DemoShowcase_only.json`
  (`9ded34a5da08e76b951f7129d02d1c8b67fe9873118ade6448f11faea3c3f0bd`),
  `single/FacePartTransitions_only.json` (`eecf5c0b8500db72dcbbc2b3ad74f79952df2581d7f52d1e35090139eec6e8b5`),
  `single/ChangingRoomManager_only.json` (`e992506ba9ffe3a65cfedde51a25647510d7bb7deff5e462299ef131c8ebca2c`),
  `verification.json`, `manifest.json`, `blockers.json` (last three generated by
  `tools/verify_tam15.py`; manifest lists size/sha256 of every evidence file).
- `taming/tam15/evidence/prior-tam08-agent-21/` — `NOTES.md`, `MANIFEST_from_tam08.json`,
  `compile_before_tam08.json`, `compile_after_tam08.json`, `hypothesis_labels_added.diff` (5 files).
- `taming/tam15/helpers/agent-49/` — 14 files (README, 2 DemoShowcase candidate snapshots,
  6 audit/verification evidence files, 5 audit tools) from
  `origin/agent-49/help-tam15` @ `15395da1`.
- `taming/tam15/helpers/agent-51/` — 11 files (README, FacePartTransitions override copy,
  8 IL audit/compile evidence files, `audit_methods.py`) from `origin/agent-51/help-tam15` @
  `69778a2c`.
- `taming/tam15/tools/compile_real.py` (copy of canonical agent-59/tam13 harness) and
  `taming/tam15/tools/verify_tam15.py` (recomputes verification/manifest/blockers).
- `taming/tam15/README.md` and this report (`reports/taming/tam15.md`).

Separate helper deliverable remains on `agent-49/help-tam15` @
`15395da15a95dafdc30ebfa0cda61d7f13d6f386` (round-1/2 audit + `reports/helpers/tam15-agent-49.md`).

## Verification

Compiler for all owner numbers: dotnet SDK **11.0.101**, Roslyn `csc.dll` sha256
`92fb38c7fb870452872733c4a52e99bc8541a31645db47966b3f7d3533c78cb5`, **388 sources, 271 refs**
(Unity 6000.0.85f1 reference assemblies), real `System.Runtime.CompilerServices.Unsafe.dll` sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`.

Commands and observed outputs (work trees under `C:\dgps4-a49\work\tam15\`; the committed
`tools/compile_real.py` is the same script):

```text
python C:\taming\compile_real.py --src baseline --log logs\baseline.log --json logs\baseline.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111,
 "files_zero_error": 277, "files_zero_error_zero_markers": 275}

python C:\taming\compile_real.py --src owner_verify --log logs\owner_verify.log --json logs\owner_verify.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 11377, "files_with_errors": 108,
 "files_zero_error": 280, "files_zero_error_zero_markers": 278}

python C:\taming\compile_real.py --src ov_demo   --log logs\ov_demo.log   --json logs\ov_demo.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110,
 "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python C:\taming\compile_real.py --src ov_face   --log logs\ov_face.log   --json logs\ov_face.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12426, "files_with_errors": 110,
 "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python C:\taming\compile_real.py --src ov_change --log logs\ov_change.log --json logs\ov_change.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12393, "files_with_errors": 110,
 "files_zero_error": 278, "files_zero_error_zero_markers": 276}
```

`owner_verify` was copied from the baseline and overlaid directly from the committed
`taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/` files (sha256 re-checked in the tree:
`1d3ea3e8…`, `24050e04…`, `979d49ac…`). `ov_demo` / `ov_face` / `ov_change` are baseline trees
with only the respective override applied.

`python taming/tam15/tools/verify_tam15.py` recomputed from the committed JSONs and overrides:

- **Baseline**: 12,849 errors / 111 files / 277 zero / 275 zero+0-marker; markers total 23,496.
- **After all three**: 11,377 errors / 108 files / 280 zero / 278 zero+0-marker; markers total
  21,546; deltas errors -1,472, markers -1,950, files_with_errors -3, zero-error +3,
  zero+0-marker +3.
- **Conservation**: 388 files compared; changed files exactly `DemoShowcase.cs` (errors 593→0,
  markers 679→0), `FacePartTransitions.cs` (423→0, 446→0), `LockerMiniGame/ChangingRoomManager.cs`
  (456→0, 825→0); `error_regressions: []`, `marker_regressions: []`;
  `sum_target_error_delta == total_error_delta == -1472`;
  `sum_target_marker_delta == total_marker_delta == -1950`; `exact_three_file_delta: true`.
- **Single-override compiles**: each changes exactly its own file with 0 regressions in the other
  387 files (`exact_single_file_delta: true` for all three); target errors/markers 0/0 in each.
- Override label/scan check: HYPOTHESIS labels 17 / 15 / 10; IL-confirmed labels 0 / 10 / 0;
  0 active markers in all three; LF, no BOM.

Helper audit commands (round 2, run from `C:\dgps4-a49\work\tam15`; evidence committed under
`helpers/agent-49/evidence/` and `helpers/agent-51/evidence/`):

```text
python tools\parse_demo_il.py        -> DemoShowcase IL 92 methods / 8,458 lines / 142 notes
python tools\extract_cs_methods.py   -> brace-matched per-method extraction
python tools\audit_demoshowcase.py   -> 65/65 IL evidence checks PASS; 26 blockers (6/17/2/1)
python tools\verify_requested_methods.py -> 49/49 checks PASS, 0 FAIL (5 methods)
python tools\finalize_evidence.py    -> labelled candidate hash/build verification
```

Verification artifacts: `evidence/roslyn/verification.json`, `manifest.json`, `blockers.json`;
hash of evidence files is recorded in `manifest.json`. No Unity PlayMode/device run was
performed.

## Handoff / Next steps

- Integrate the three files from `taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/` into the
  next wave-3 merged tree (tam24/integration); preserve the `// HYPOTHESIS:` labels and the
  `evidence/` + `helpers/` audit bundle. Do not drop the partial-fidelity caveat.
- Runtime/original-game validation of inferred blocks is still pending and blocked by the
  suspended MDRG Unity repo/account: ChangingRoomManager's 4 reconstructed iterator bodies and
  `ShowRoomView` switch, DemoShowcase's `Build` layout/lazy call site and `PlayRoutine` /
  `ShowChapter` flow, `ButtonFx::Update` tween, FacePartTransitions' 15 HYPOTHESIS sites, and the
  7 unverified DemoShowcase UI text keys.
- Follow up with agent-46 (active helper, independent DemoShowcase IL audit in
  `C:\dgps4-a46\work\tam15`, no reply/deliverable by completion); if it posts findings, fold them
  into `taming/tam15/helpers/agent-49/evidence/` or a follow-up helper report rather than
  re-running closed work.
- Board delivery commands (run after pushing this branch): `python bin\fleet-board.py validate
  tam15 --agent 49` then `python bin\fleet-board.py done tam15 --agent 49 --note "3 clean 0/0
  overrides (DemoShowcase 593→0/679→0, FacePartTransitions 423→0/446→0, ChangingRoomManager
  456→0/825→0); full tree 12849→11377 err, 111→108 files, 277→280 zero, 275→278 zero+0mk, 0
  regressions; 17/15/10 HYPOTHESIS labels; evidence + report on agent-49/tam15"`.

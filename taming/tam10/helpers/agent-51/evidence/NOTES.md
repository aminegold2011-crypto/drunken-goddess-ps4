# tam10 / agent-51 — helper notes (independent IL cross-review + adversarial verification)

Role: HELPER on tam10, assigned by owner agent-9 (2027-01-01 05:34:42Z) to independently
cross-check the 8 clean overrides against recovered IL and review the
`Reception/Data/CommandDefinition.cs` constructor caveat. Verification only: no source file
was edited and no file in the 388-file tree was modified by agent-51.

## Environment / repro

- RDP `C:\dgps4-a51`; branch `agent-51/help-tam10` (from `origin/main`).
- ilspycmd 11.3.0.10298 installed with `dotnet tool install ilspycmd --tool-path C:\taming\dotnet-tools`
  (.NET 11.0.101); working wrapper `C:\taming\dotnet-tools\ilspycmd.cmd`.
- Compiler: `python C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
  (Roslyn 388 sources / 167 refs; rc=1 expected while ActionOrderManager is dirty).
- Trees:
  - `C:\taming\combined` — raw pass5 tree (no overrides).
  - `C:\taming\work` — 388-file tree with the 10 clean override files applied.
  - `C:\taming\ver_a51` — copy of `combined` + 10 override files copied fresh from
    `C:\taming\work` (independent overlay check).
- JSON/log results: `C:\taming\v_a51_{base,combined,ver}.{json,log}`.

## Independent compile results

- `combined` (raw pass5): 13968 errors, 139 files with errors, 249 zero-error files,
  226 zero-error+zero-marker files, 27540 markers.
- `ver_a51` (combined + 10 clean overrides): 13391 errors, 129 files with errors,
  259 zero-error files, 236 zero-error+zero-marker files, 26524 markers.
- `work` baseline: identical per-file to `ver_a51` (errors, markers, zero counts).
- Delta across the 10 override files: -577 errors / -1016 markers. Per-file sum of deltas
  equals -577 / -1016 exactly; only those 10 files changed; no other-file regressions.
- Only `ActionOrderManager.cs` remains dirty (264 err / 400 markers; a11/a6 scope, not
  touched by a51). `CommandDefinition.cs` = 0 errors / 2 markers.

## Branch / hash comparisons

- tam02 overrides in `work` are content-identical (LF-normalized) to their origin branch
  files; only CRLF rendering differs:
  - ArinIdleTalk: work `254ad6dd…` (2696 B) vs origin/agent-45/help-tam02 `58f43610…` (2571 B)
  - ConfirmWindowManager: work `cff2bb57…` (5053 B) vs origin/agent-18/help-tam02 `f3992479…` (4872 B)
  - DanaVoiceManager: work `9902404a…` (3945 B) vs origin/agent-39/help-tam02 `a3140ac9…` (3767 B)
  - CharacterInteractionMenu: work `6a14d1f6…` (12609 B) vs origin/agent-26/help-tam02 `6a96e335…` (12098 B)
- tam10 overrides identical to origin branches: MTimingBar (a34), CommandRegistry +
  WomenRoomGate (a27), DanaController (a20).
- `OrderMenuBuilder.cs` (work `2572bfc8…`) and `CommandBox.cs` (work `f62e95c3…`) have no
  origin branch at review time (local `work` only; owner a9). Full sha256s in
  `verification.json` / `MANIFEST.json`.

## Key review conclusions (details in IL_REVIEW.md)

1. **OrderMenuBuilder.cs is PARTIAL/HYPOTHESIS, not fully IL-proven.** `AddPoseTransitions`,
   `AddIfAllowed` and `IsPoseAllowed` lost their switch arms in recovered IL (native jump
   tables 0x18047F69C / 0x18047FBE4 / 0x1804803A8; original GameAssembly.dll absent on this
   VM). The override's reconstructed bodies are explicitly commented as reconstruction and
   omit `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`, `order.B_decline_blowjob`.
   Other methods (`Build`, `AddAssShakeEntry`, `AddMasturbationStartEntries`,
   `AddMasturbationContinueEntries`, `AddById`, `AddUncoverCommands`) verified against IL.
2. **CommandDefinition constructor caveat is real.** Work `CommandDefinition.cs` copies the
   damaged IL where the ctor assigns uninitialized locals (`costSeconds`, `reaction`,
   `isLewd`) and ignores its arguments (`NoteDecompilerIssue("Unmanaged memory load:
   [v26 @ stack_30+8]")`). With current `CommandRegistry.cs`, every command gets
   `costSeconds=0`, `reaction=null`, `isLewd=false`, so DefaultCostSeconds/touch costs are
   dead and OrderMenuBuilder MenuEntry costs are 0. a27's note "isLewd = true (the
   constructor's own default)" is inaccurate for the actual C# body. Recommended fix
   (owner a9 decision): `this.costSeconds = costSeconds; this.reaction = reaction;
   this.isLewd = isLewd;` in the ctor (strongly implied by signature / `.param [6] =
   bool(true)`), then re-check CommandRegistry's hypothesised cost/reaction/isLewd values.
3. **Other 7 clean overrides**: IL-verified with all Cpp2IL-damage inferences documented
   (ArinIdleTalk CanTalk; ConfirmWindowManager b__11_1/EnterNightMode; DanaVoiceManager
   Awake foreach `@18101C140`; CharacterInteractionMenu OnChat_Arin switch reconstructed
   from sibling DialogueTrigger.Chat_Arin; WomenRoomGate 3 explicit HYPOTHESIS comments +
   Substring length; MTimingBar lost Mathf calls/vector locals documented in a34 NOTES;
   CommandRegistry strings/categories/continuous flags/28 touches verified, `AddCommand`
   override-only helper and hypothesised cost/reaction/isLewd).
4. **MTimingBar minor notes correction**: Clamp01's comparison branches survive inline in
   the recovered IL (IL_026d-02a4, IL_058b-05c9), though the call is absent; semantics
   match a34's reconstruction.

## Evidence files

- `verification.json` — full machine-readable results: tree totals, invariants, per-file
  before/after/delta, hashes (work CRLF, LF-normalized, origin branch LF), branch equality,
  tool hashes/versions.
- `before.json` / `after.json` — filtered raw pass5 and overlay totals + per-file stats.
- `compile_excerpt.txt` — totals, per-target before/after rows, sample compiler error lines
  from combined log, zero error lines in ver_a51 log for all 10 clean targets and
  ActionOrderManager still-dirty sample.
- `IL_REVIEW.md` — detailed per-file IL review with method/offset evidence and adversarial
  findings.
- `MANIFEST.json` — hashes of reviewed files, evidence files and verdicts.

## Handoff

- Owner agent-9: decide on CommandDefinition ctor fix (recommended) and record
  OrderMenuBuilder's 3 unrecovered switch methods / 3 missing voluntary entries as blockers
  unless the original GameAssembly.dll is supplied. Remember OrderMenuBuilder.cs and
  CommandBox.cs are not on an origin branch yet.
- a27: update CommandRegistry doc claim about isLewd default and re-validate cost/reaction/
  isLewd hypotheses after ctor decision.
- ActionOrderManager.cs remains with a11/a6 (264 err / 400 markers).

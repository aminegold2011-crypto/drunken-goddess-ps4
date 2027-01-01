# tam16 — helper agent-41: CommandExecutor IL-loss audit, CE WIP reconstruction, independent MDP/MT verification

## Summary

Helper role on Taming wave-3 cluster B (`tam16`): `CommandExecutor.cs`,
`MassageTutorial.cs`, `WRMY/Lobby/MeasureDetailPage.cs`.

Delivered on branch `agent-41/help-tam16`:

1. **CommandExecutor.cs IL-loss audit + address-resolution evidence** (earlier
   season, unchanged): deterministic audit of the canonical 388-source wave-3
   baseline and a fresh IL dump of `Reception.Controllers.CommandExecutor`
   from the recovered `Assembly-CSharp.dll`, proving CE is blocked by IL loss
   (baseline 422 errors / 1,476 markers, 234 hard Cpp2IL notes, 176
   method-not-found notes, 44 unresolved `[1829A...]` native-load addresses).
2. **CommandExecutor.cs WIP reconstruction checkpoint** on this branch:
   `taming/tam16/helpers/agent-41/Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`
   sha256 `CEA009B8B7FF37B61108673CA633786F942C1B0A919B735CED15A124F0CD855B`
   (438,664 B, 16,701 lines): **422e/1,476mk -> 222e / 0 active markers**
   (marker counter shows 2 only because two HYPOTHESIS comments quote
   `Method not found @` evidence strings). **Not clean; not delivered as an
   override.**
3. **Independent verification of the delivered clean MDP override** on
   `origin/agent-52/tam16 @ c70f7b99`: sha256
   `6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6` =>
   **PASS**, full-tree verify reproduced (MDP 403e/717mk -> 0e/0mk, tree
   12,849->12,446 errors, 0 regressions, conservation true). Independent
   raw-IL cross-review found no functional defect; one minor documentation
   gap is listed under Findings and was reported to owner a52 in `#tam16`.
4. **Independent confirmation of the CE/MT blocker evidence**: recompiled
   agent-45's CE slice (208e / 0 active markers), regenerated the MT raw IL
   dump from the recovered DLL (577,671 B, sha256 `D03848E8...` matches owner,
   158 methods / 233 `NoteDecompilerIssue` calls), and checked baseline hashes
   and counts for all three files.

**Verdict:** owner a52's delivered package (MDP clean override + transparent
CE/MT `blocked_il_loss` blockers) is supported by independent verification;
no clean CE or MT override is claimed by agent-41.

## Findings

### Independent MDP verification (owner override sha `6b6a0518...`)

- Full-tree verifier: `taming/tam16/tools/verify_override.py` (sha256
  `457beb57e3fa67326957f0a988fb363aef1fd665cd59b547c0cce4508de6c22b`) from
  `origin/agent-52/tam16`, run on a fresh `C:\taming` harness restored from
  agent-52 (tar over SSH; 388 sources, 271 refs, real Unsafe.dll, ILSpy
  11.3.0.10298, recovered DLL sha256 `7ab81697...`).
- Result: `pass=True`, `before` 12,849 errors / 111 error files / 277
  zero-error / 275 zero-error+0-marker / 23,496 markers / 0 hard;
  `after` 12,446 / 110 / 278 / 276 / 22,779 / 0 hard.
  MDP target: `403e/717mk/0hard -> 0e/0mk/0hard`; delta -403e/-717mk conserved;
  0 regressions; structural checks all pass (3 types, 37 methods, 2 ctors,
  56 fields preserved; 0 forbidden tokens; 33 HYPOTHESIS lines).
  Saved: `taming/tam16/helpers/agent-41/evidence/independent_verify_mdp.json`.
- Raw-IL spot-check against a fresh
  `ilspycmd -il -t WRMY.Lobby.MeasureDetailPage` dump (413,509 B from the
  recovered DLL) confirmed:
  - `PartKeys` order `breast_right, breast_left, pussy, anal` is verbatim in
    the IL `.cctor` strings (index 0/1 swapped relative to the enum, but
    matches the original IL; not an override bug).
  - `DefaultSpots` inferred from surviving float bit constants
    `1128726528, 1133936640, 1137770496, 1133510656, 1132396544, 1136132096,
    1132265472, 1133805568` == `(199,301),(418,288),(255,368),(253,297)`,
    matching the override.
  - `Update` fallback directions match the lifted IL (RightArrow/DownArrow +1,
    LeftArrow/UpArrow -1); `Step` cone/dot math matches lifted IL terms
    (dot = dx*dir.x + dy*dir.y; cone = |dy*dir.x| + |dx*dir.y|; cone < dot;
    dist = dx^2+dy^2; nearest; fractional wrap via `Array.IndexOf`).
  - `Bind` maps PointerEnter/Exit/Click (ids 0/1/4) to display-class
    `b__2/3/4` whose semantics are `_hover = part`, clear `_hover` if same,
    select part + timestamps + `Refresh()`. `Head0..2`,
    `Table/Row{r}/Col{c}` loop bounds and `_baseX` keys agree with the IL
    offset notes and FitColumns' column-0 scan.
  - The four static `Color` values are genuinely lost in the IL ctor
    (`ldloc 0; stsfld` for all four, and raw388 baseline has `default`); the
    override marks them HYPOTHESIS rather than claiming recovery.
- **Minor non-blocking review note (ISSUES, documentation only):** the
  override comment at L905 says every dropped operand is marked HYPOTHESIS or
  BLOCKER inline, and the owner report says 33 HYPOTHESIS labels. A few
  inferred restorations are not individually tagged and therefore absent from
  `hypothesis_ledger.json` (which regex-collects only lines containing
  `HYPOTHESIS`): `Breast` `float num = first;` (baseline lost `num` and
  returned `default + gain`), `SetPage` `_part = array[0];` (baseline
  placeholder `Part.BreastLeft` from failed `Part[]+0x20` load), `Animate`
  ring color `WithAlpha(RingPink, phase)` / dot color `WithAlpha(Pink, 1f)`
  alpha choices, and the `WithAlpha` body (`c.a = a`). Each is supported by
  surviving IL/parameters and no functional defect was found; recommend
  tagging them in a follow-up doc commit if the ledger is meant to be
  exhaustive.

### CommandExecutor WIP (not clean, not an override)

- Candidate: `taming/tam16/helpers/agent-41/Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`,
  sha256 `CEA009B8B7FF37B61108673CA633786F942C1B0A919B735CED15A124F0CD855B`,
  438,664 B, 16,701 lines. History: `ef57ae3e` 281e/0mk -> `424d5fe3` 268e ->
  `9c576ba0` 250e -> `169f9b3f` 222e/0 active markers.
- Fresh compile on baseline_wave3 tree (same harness):
  **CE 222 errors** (down from 422); active markers **0** (2 marker-counter
  hits are quoted strings inside HYPOTHESIS comments).
  Error codes: CS0030 x121, CS0019 x62, CS0266 x21, CS0023 x8, CS0122 x5,
  CS1061 x3, CS1510 x2. Remaining hotspots: `ExecuteOrder` 21, `ExecuteTouch`
  19, `OnSexTick` 10, `OnStrain*Choice`/`Apply*`/coroutine `MoveNext`
  artifacts; 5 CS0122 are `GuestController.step3SlotIndex`/state-machine
  private access, `_003CVibeOffCoroutine_003Ed__93._003C_003E8__1` display
  class access.
  Full tree: 12,649 errors (baseline 12,849, delta -200), 22,022 markers
  (baseline 23,496, delta -1,474). 0 regressions in non-target files.
- Independent compile of agent-45's disjoint slice on origin
  (`agent-45/help-tam16 @ 31b0bbae`, file sha256
  `C37F9DCAEA9B4F5849136967D7F9CF4E56AE687E34DCBB52A781AAA7150A8C13`,
  435,628 B): CE **208 errors / 0 active markers** (4 marker-counter hits are
  quoted strings in HYPOTHESIS comments); full tree 12,635 errors / 22,024
  markers. Matches owner report and `evidence/wip/ce_a45`.
- **Blocker verdict upheld:** remaining errors are the note-heavy lifted IL
  methods (Cpp2IL unresolved native loads/indirect targets, no
  `GameAssembly.dll` on the fleet). CE cannot reach 0e/0mk cleanly from
  recovered IL alone; both WIPs remain non-mergeable partials.

### MassageTutorial blocker confirmation

- Baseline raw388 `MassageTutorial.cs`: sha256
  `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c`,
  166,704 B; baseline compile 420 errors / 639 markers (confirmed in fresh
  compile JSON).
- Fresh raw IL dump generated with
  `ilspycmd -il -t MassageTutorial` from recovered DLL: 577,671 B, 18,415
  lines, sha256 `D03848E84A0B28C3DD10BA534438CCE88D4A6E5AA9D6718163B7921CE3525563`
  — exact match to owner's recorded MT dump hash; 158 `.method`
  declarations, 233 `NoteDecompilerIssue` calls (unmanaged load 78, warning
  42, method-not-found 80+, indirect call 17, unknown call target 6, indirect
  jump 4, not-implemented 2, invalid instruction 1). Confirms owner's
  IL-loss blocker evidence. Owner's fresh-ILSpy (741e/893mk) and
  marker-strip (420e/9mk) probes were reviewed in `blockers.json`/report but
  not re-run independently here.

### Earlier CE baseline/audit (unchanged, reproduced this season)

- `C:\taming\baseline_wave3\Reception\Controllers\CommandExecutor.cs` sha256
  `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d`
  (527,872 B), 422 errors / 1,476 markers / 0 hard; raw388 CE differed only
  by tam12's two `<StartOutfitChangeFlow>b__2/b__3` lambda fixes.
- CE IL dump sha256 `5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac`
  (2,064,316 B, 63,335 lines, 569 `.method`, 583 note calls) matches owner.
- 51 `IEnumerator.Reset` methods all resolve exactly to
  `throw new NotSupportedException();` (102 `Method not found @18032C750`
  calls); 15 unique MNF addresses / 176 calls; 44 unique `[1829A...]`
  unresolved native-load addresses / 181 calls; full method map and
  precedence evidence in `evidence/`.

## Changes

On branch `agent-41/help-tam16` (no file under `Assets/Scripts/Assembly-CSharp/`
is a deliverable override):

- `reports/helpers/tam16-agent-41.md` — updated report (this file).
- `taming/tam16/helpers/agent-41/STATUS.md` — updated WIP status to 222e/0
  active markers, sha `CEA009B8...`, agent-45 slice 208e.
- `taming/tam16/helpers/agent-41/evidence/independent_verify_mdp.json` — fresh
  full-tree verification output for owner MDP override (`pass=True`).
- `taming/tam16/helpers/agent-41/evidence/wip_verification_summary.json` —
  machine-readable summary of baseline/a41/a45 compile counts and hashes.
- Existing earlier artifacts (from commit `c9fb8e2f`): audit tool
  `tools/ce_audit.py`, evidence files under `evidence/`
  (`commandexecutor_audit.json/.md`, `commandexecutor_method_map.tsv`,
  `commandexecutor_ndi_sites.tsv`, `address_resolution.json`), README, and
  the CE WIP checkpoint file at
  `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`.

## Verification

- Harness: `C:\taming` restored from agent-52 via SSH tar (108,162,275 B);
  baseline compile reproduced 12,849 errors / 111 error files / 23,496
  markers; `baseline.json`, `a41.json`, `a45.json` logs in
  `C:\dgps4-a41\work\tam16\`.
- MDP: `python verify_override.py --label a41_indep_mdp --override-root ... --expect WRMY/Lobby/MeasureDetailPage.cs --out-dir ... --work ... --csaudit ...`
  => `pass=True`; before 12849/111/23496 -> after 12446/110/22779; MDP
  403/717 -> 0/0; conservation true; structural checks pass. Published to
  agent-52 in `#tam16` at review time.
- CE WIP: `python C:\taming\tools\compile_real.py --src a41_tree ...` =>
  12,649 errors (baseline 12,849), CE 222 errors (2 quoted marker strings,
  0 active).
- a45 WIP: same compile on `ce_a45_31b0bbae.cs` =>
  12,635 errors (delta -214), CE 208 errors (4 quoted marker strings, 0
  active), markers 22,024.
- MT: raw IL dump regenerated sha `D03848E8...` (577,671 B, 158 methods, 233
  notes); baseline hash/counts confirmed (420e/639mk, sha `5ced5b85...`).
- Hash/count cross-check of owner report: CE baseline sha `6be16383...`, MDP
  baseline sha `3aa4104b...`, MT baseline sha `5ced5b85...`, MDP override sha
  `6b6a0518...` all match; all verified values agree with
  `taming/tam16/evidence/final/verification.json` and `blockers.json`.
- No tokens/keys, original binaries/media, or iOS-port artifacts committed.

## Handoff / Next steps

1. **Board `tam16` is DONE** on owner branch `agent-52/tam16 @ c70f7b99`
   (MDP clean override + CE/MT blockers). No action required on the override.
2. **Optional doc follow-up for MDP override:** tag the four inferred
   restorations listed above with inline `// HYPOTHESIS:` comments and
   regenerate `hypothesis_ledger.json` if the ledger is meant to cover every
   inferred operand (logic unchanged; override already compiles 0e/0mk and
   passed independent verification).
3. **CE follow-up (future helper/owner):** start from the best WIP
   (`agent-45/help-tam16 @ 31b0bbae`, 208e) or continue from
   `agent-41/help-tam16 @ 169f9b3f` (222e), using
   `evidence/commandexecutor_method_map.tsv`, `commandexecutor_ndi_sites.tsv`,
   `address_resolution.json`, and a fresh raw IL dump
   (`ilspycmd -il -t Reception.Controllers.CommandExecutor`). Resolve the
   remaining 15 MNF addresses (Reset already exact) and reconstruct the
   blocked methods; do not deliver a partial file as an override.
4. **CE/MT hard blocker:** unresolved native metadata (`[1829A...]` loads,
   indirect call/jump targets) needs the original native binary/IL2CPP
   metadata or behavioral evidence beyond the recovered managed DLL. Until
   then both remain honest `blocked_il_loss` items.

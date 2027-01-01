# tam23 — Helper slice: 3 clean full-file overrides (DanaExpressionRotator, GameStateManager, SaveSlot) — agent-55

## Summary

Helper delivery for `tam23` on branch `agent-55/help-tam23`: **3 full-file
Assembly-CSharp C# overrides** that compile with **0 Roslyn errors, 0 active
recovery markers and 0 hard markers** on a freshly rebuilt wave-3 tree (raw 388
Cpp2IL sources + 4 parse fixtures + tam02/09/10/11/12/13 overrides), with
per-file before/after counts, exact delta conservation, and **0 regressions** in
all other files.

The three files were unowned upper-tail files listed in the task brief and are
absent from the owner's `origin/agent-56/tam23` `wip/cand_pool`. They were
claimed by agent-55 in `#tam23` and reconstructed directly from the recovered
`Assembly-CSharp.dll` and its lifted IL.

| File | Before err / mk | After err / mk | SHA-256 | Bytes / lines | HYPOTHESIS tags |
|---|---:|---:|---|---:|---:|
| `Reception/Controllers/DanaExpressionRotator.cs` | 28 / 55 | **0 / 0** | `e02075d19392161f514d830224da030fe70136f60a4ae2196ade355ebbf64941` | 4885 / 128 | 4 |
| `Reception/Controllers/GameStateManager.cs` | 24 / 56 | **0 / 0** | `aae370b1c7f9bdf8a4a2420d13f39313c3c2df0f1112d4d8f01c90d977328d8c` | 21239 / 635 | 14 |
| `SaveSlot.cs` | 24 / 47 | **0 / 0** | `0ae93fb97045fb5e3932040a7a51d132c166c6ecf572ea50a766222bf3450d7b` | 14066 / 422 | 15 |

Deliverables on branch `agent-55/help-tam23`:

- `taming/tam23/helpers/agent-55/Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaExpressionRotator.cs`
- `taming/tam23/helpers/agent-55/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GameStateManager.cs`
- `taming/tam23/helpers/agent-55/Assets/Scripts/Assembly-CSharp/SaveSlot.cs`
- `taming/tam23/helpers/agent-55/evidence/slice_compile.json`
- `taming/tam23/helpers/agent-55/evidence/manifest.json`
- `taming/tam23/helpers/agent-55/evidence/HYPOTHESIS_ledger.md`
- `taming/tam23/helpers/agent-55/evidence/audit_{DanaExpressionRotator,GameStateManager,SaveSlot}.json`
- `taming/tam23/helpers/agent-55/evidence/fidelity_{DanaExpressionRotator,GameStateManager,SaveSlot}.json`
- `reports/helpers/tam23-agent-55.md` (this report)

Recovered reference: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 B,
SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
Audited against Cpp2IL-lifted IL (`ilspycmd -il -t <Type>`, evidence IL SHA-256s
recorded in the ledger) and the ILSpy 11.3.0.10298 decompile of `ilspy_all`. No
original game binaries, DLLs, media, or secrets are committed.

## Findings

### Baseline calibration (fresh tree)

- Baseline tree: local copy `work/tam23/baseline_src` of `C:\taming\baseline_wave3`,
  sha-verified across 388 files.
- Before compile: `errors=12849, files_with_errors=111, files_zero_error=277,
  files_zero_error_zero_markers=275, markers_total=23496, hard_markers_total=0`.
  This matches the owner/wave-3 baseline calibration (12,849 errors / 111 files).
- The owner's `verify_slice.py` / `tam23_lib.py` hardcode `C:\dgps4-a56` paths, so a
  local adaptation (`work/tam23/local_lib.py`, `verify_local.py`) was used with the
  same `C:\taming\tools\compile_real.py`, same marker definitions and same
  conservation checks against the identical 12,849/23,496 baseline.

### DanaExpressionRotator.cs

- Reconstructed `Awake` (0x0ffa08), `Update` (0x0ffa68), `.ctor` (0x1001f0) against
  the dumped IL (`DanaExpressionRotator.il`, 21,777 B, 17 `NoteDecompilerIssue`).
- `Update` guards `GameStateManager.Instance`/`State`/`dana`, switches rotation mode
  via `ExpressionResolver.GetRotationMode`, resets `rotationIndex`/`nextRotateAt`
  on mode change, handles `None`/temporary-expression guards, and performs the
  Sex, Masturbation and GuestServiceMasturbation branches.
- HYPOTHESIS sites (4 tags; full table in ledger): corrupted switch dispatch
  restored as plain enum-order if-chain; inlined `ExpressionResolver` helper bodies
  (private token arrays and orgasm thresholds 30/55/85) replaced with calls to the
  public static helpers `GetSexRotationToken`, `ConvertCategory`, `GetArousalLevel`,
  `GetMasturbationRotationToken`; nullable sex-token check restored as
  `Nullable<ExpressionTokens>.HasValue`.
- Namespace kept as `namespace Reception.Controllers { ... }`; without it the
  project's `DanaController`/`ExpressionRotationMode` references fail with CS0246.

### GameStateManager.cs

- Reconstructed all 18 methods plus nested compiler-generated closure cache
  `_003C_003Ec` against `GameStateManager.il` (121,035 B, 26 `NoteDecompilerIssue`,
  RVAs in manifest/header).
- HYPOTHESIS sites (14 tags; full table in ledger):
  1. `_003CInitializeMiniGame_003Eb__27_0`: boxed enum operand lost (`ldloca` +
     `Enum::ToString`); restored as `g.gender.ToString()`.
  2. `OnTurnEnded` defaulted `float num` and lifted float/object loop indices;
     restored as `secondsConsumed` parameter and `int` counters.
  3. TurnEffect log (in `OnTurnEnded` and `ApplyOutfitTurnEffects`): three dropped
     `il2cpp_value_box` args in `"[TurnEffect] Outfit exposure arousal +{0} ({1}→{2})"`;
     restored as gain/arousal-before/arousal-after with `arousalBefore` captured
     before `ChangeArousal`.
  4. Welts comparison in `OnTurnEnded` and `ApplyWeltsTurnUpdate` compares the same
     `State` instance to itself after `UpdateWelts`; restored as old-level capture.
  5. `OnTurnEnded` inline `ApplyFartAftermath` float/bool return artifact; restored
     to the identical private helper call.
  6. `OnTurnEnded` inline guest-routine block restored to the same logic as
     `ApplyGuestRoutineTick` (immediate `Tick` when idle; 20 s accumulator while a
     command/sex/blowjob/masturbation/ass-shake is active).
  7. `guestServiceMasturbationExprToggle`: exact de-mangle of
     `(0.5 - value != 0) & !(0.5 < value)` to `Random.value < 0.5f`.
  8. `ApplyWorkFocusTurnEffect`: self-comparison restored as previous-vs-new
     progress check with delta/before/after log args; bogus bool comparison dropped;
     rate literals 5 (≤12.5 min) / 4 (>12.5 min) / 2 (halved) preserved and matched
     against `GetWorkProgressPerTurn`.
  9. `InitializeMiniGame`: `State.obedienceLevel = initialObedienceLevel` (parameter
     load lost, uninitialized local 44); short-session loop restored as
     `while (occupiedIndices.Count > 2)` with `Random.Range(0, occupiedIndices.Count)`
     (both `List<int>.Count` loads lost in IL); log args restored as
     `State.totalTimeSeconds` and `State.obedienceLevel`.
- Intact IL-verified logic includes singleton lifecycle, after-orgasm 60 s recovery,
  `ApplyVibeTurnEffect`, outfit suspicion and natural decay `secondsConsumed * 0.1f`
  with `!isRoute2Active && !isExposed` and 0..100 clamp, refusal D 70 s threshold,
  fart aftermath `Random.Range(3, 16)`/clamp/`ChangeArousal(-40)`/`LangManager.T`,
  `GetBlushLevel` 30/55/85 thresholds, guest initialization (4 slots,
  `Random.Range(0.25f, 0.75f) * totalTimeSeconds`), and the end-of-turn flag resets.

### SaveSlot.cs

- Reconstructed outer `SaveSlot`, nested `StatRow` and nested compiler-generated
  iterator `_003CShakeRoutine_003Ed__39` against `SaveSlot.il` (61,288 B, 17
  `NoteDecompilerIssue`, RVAs in manifest/header).
- HYPOTHESIS sites (15 tags; full table in ledger):
  1. `StatRow.Show` dropped boxed format args `"{0:0.#}/{1}"` restored as
     `stat`, `max` (fill uses clamped `stat / max`).
  2. `Init` listener and `OnPointerClick` double-click: IL inlines
     `SaveLoadPanel.OnSlotClicked`/`OnSlotDoubleClicked` with private field access;
     restored as calls to those public methods (present in the owner's public
     `SaveLoadPanel.cs` candidate). `button.onClick` restored from private
     `m_OnClick`.
  3. `Show`: TryParse failure text/font-skip/null paths normalized; clamp chapter
     1..3; date month offset artifact `data + 28` resolved as `data.currentMonth`
     (0x1C); day arg inferred as `data.currentDay`; `lobby.visit` single boxed arg
     inferred as `data.arinVisitCount` (genuine IL loss — no localization table
     found in `C:\taming` to confirm the placeholder wording); stat row visibility
     `smChoice != 2` / `!= 1`.
  4. `OnDisable` lost Vector3 operand restored as `Vector3.one`.
  5. Iterator `MoveNext`: `originalPosition` x-only store artifact, `float ^ 0`
     unmanaged-load sign flip → `Random.Range(-intensity, intensity)`, both
     `set_localPosition` uninitialized Vector3 operands → `originalPosition +
     new Vector3(x, 0f, 0f)` and `originalPosition`; constants `3f`/`0.3f` preserved.
  6. `UpdateLook`: Cpp2IL dropped all three `Color` operands and the inactive-path
     indirect call (`Il2CppClass<UnityEngine.Component>+2A8`); no color constants exist
     in class fields or IL. Representative tints (selected `(1,0.9,0.6,1)`, hovered
     `(1,0.97,0.85,1)`, normal `Color.white`) are **IL-loss reconstruction, not
     observed constants**; DOKill/DOColor/DOScale timings (`0.1f`, `1.01f`) and
     `isActiveAndEnabled` guard preserved.
  7. Artifact cleanup: iterator ctor bogus `((IDisposable)this).Dispose()`, Reset
     `NotSupportedException` notes, property backing-field accesses and
     `Shake()` state writes restored as clean C# (`ShakeRoutine()` factory +
     `StartCoroutine`), keeping the iterator class for member parity.

### Audit and fidelity scans

- `audit_override.py` (owner tool, adapted `--cache` path):
  - DanaExpressionRotator: types 1/1, methods 2/2, fields 5/5, properties 0/0 —
    exact parity; 0 suspicious except 4 HYPOTHESIS tags.
  - GameStateManager: types 2/2, methods 20/20, fields 6→4, properties 0→2. The
    diff is solely the two compiler-generated backing fields
    (`Instance__BackingField`, `State__BackingField`) replaced by C# auto-properties
    `Instance`/`State` (behavior identical; the raw ILSpy property formatting is
    multi-line so the script counts ref properties as 0).
  - SaveSlot: types 3/3, methods 0 missing (2 extra regex hits: the second explicit
    `IEnumerator.MoveNext` and the `StartCoroutine(` call line), fields 29→26 (three
    property backing fields replaced by auto-properties `HasData`/`IsShaking`/
    `Available`), properties 0→3; `NotSupportedException` 2 occurrences are the
    header mention plus the required `IEnumerator.Reset` throw; the single
    `empty_method_body` is the same empty `IDisposable.Dispose()` present in the
    reference.
- `fidelity_local.py` (local adaptation of owner `fidelity_scan.py`): 0 active
  markers in all candidates, 0 `NoteDecompilerIssue`; dropped reference strings are
  exclusively Cpp2IL artifact notes/format placeholders (`{arg}` → `{0}` or
  interpolation), expected from the clean rewrite. Candidate strings reported as
  "not in IL/ref" are header comments quoting artifact text and attribute strings
  (`Header("Body")`, `Tooltip`, interpolation expressions); no runtime behavior
  string was invented except the explicitly-listed HYPOTHESIS log operands.

## Changes

- Added the three clean override source files under
  `taming/tam23/helpers/agent-55/Assets/Scripts/Assembly-CSharp/`.
- Added evidence JSONs (slice compile, manifest, three audit, three fidelity) and
  `HYPOTHESIS_ledger.md` under `taming/tam23/helpers/agent-55/evidence/`.
- Added this report `reports/helpers/tam23-agent-55.md`.
- No owner files, board files, other agents' files, or tool scripts were modified;
  all work harnesses live in `C:\dgps4-a55\work\tam23` outside the repo.

## Verification

Commands (run on `C:\dgps4-a55\work\tam23`, PowerShell):

```powershell
python verify_local.py --label dana_v2 --override-root candidates --out out/verify_dana_v2.json
python verify_local.py --label save_v1 --override-root candidates --out out/verify_save_v1.json
python verify_local.py --label save_v2 --override-root candidates --out out/verify_save_v2.json
python verify_local.py --label gsm_v1  --override-root candidates --out out/verify_gsm_v1.json
python audit_override.py --override "<candidate>" --rel "<rel>" --type "<Type>" --cache out\audit_il_cache --json out\audit_<name>.json
python fidelity_local.py --override "<candidate>" --rel "<rel>" --il out\<Type>.il --json out\fidelity_<name>.json
```

Results:

- `dana_v2` (Dana only): target 28e/55mk → 0e/0mk; totals 12849e→12821e /
  23496mk→23441mk; `conserved: true`, `zero_regressions: true`.
- `save_v1` (Dana + SaveSlot first attempt): **failed** — SaveSlot 1 error
  `work\tam23\verify\save_v1\src\SaveSlot.cs(170,15): error CS0104: 'Random' is an
  ambiguous reference between 'UnityEngine.Random' and 'System.Random'`. Fixed by
  qualifying `UnityEngine.Random.Range` in `MoveNext`.
- `save_v2` (Dana + SaveSlot): targets 28e/55mk→0/0 and 24e/47mk→0/0; totals
  12849e→12797e / 23496mk→23394mk; `conserved: true`, `all_targets_clean: true`,
  `zero_regressions: true`.
- `gsm_v1` (all three files; committed `evidence/slice_compile.json`):
  - targets:
    - `Reception/Controllers/DanaExpressionRotator.cs`: 28/55 → **0/0**
    - `Reception/Controllers/GameStateManager.cs`: 24/56 → **0/0**
    - `SaveSlot.cs`: 24/47 → **0/0**
  - totals: errors 12849 → **12773** (−76 = −28−24−24); markers 23496 → **23338**
    (−158 = −55−56−47); `files_zero_error` 277 → **280**;
    `files_zero_error_zero_markers` 275 → **278**; `hard_markers_total` 0 → 0.
  - `conservation.conserved = true`, `all_targets_clean = true`,
    `zero_regressions = true`, `regressions = []`, `non_target_changes = []`,
    `non_target_marker_changes = []`, `marker_regressions = []`, `hard_regressions = []`.
- Text scan on all three delivered sources: 0 `//IL_`, 0 `NoteDecompilerIssue`,
  0 `Method not found @`, 0 hard markers, 0 TODO/FIXME/NotImplementedException/HACK/
  placeholder words; HYPOTHESIS tags 4 / 14 / 15 (Dana / GameStateManager / SaveSlot).
- Source hashes in `slice_compile.json` match the files copied into
  `taming/tam23/helpers/agent-55/` (verified by SHA-256 after copy; `manifest.json`
  records evidence hashes).

Known limits (honest):

- `SaveSlot.UpdateLook` color constants, the `lobby.visit` boxed argument, and
  GameStateManager log operands (`arousalBefore`, work delta/before/after) are
  genuine IL-loss points; they are restored by documented HYPOTHESIS, not observed
  constants, and are flagged for owner review/possible later recovery from
  prefab/localization assets not present in `C:\taming`.
- GameStateManager calls the existing private `ApplyFartAftermath()` helper where
  the lifted `OnTurnEnded` contained an inline duplicate; behavior is identical.
- The verified tree is the wave-3 baseline (12,849 errors), not the owner's latest
  merged candidate pool; merge/re-run of the owner's slice verifier is left to
  agent-56.

## Handoff / Next steps

- Owner agent-56: pick the three files from `origin/agent-55/help-tam23` under
  `taming/tam23/helpers/agent-55/Assets/Scripts/Assembly-CSharp/`; merge/carry them
  into the owner tree, then re-run the owner slice verifier (`verify_slice.py`) and
  `fidelity_scan.py` on the combined pool.
- Review the HYPOTHESIS ledger items before accepting: most critical are
  `SaveSlot.UpdateLook` tint constants and the `lobby.visit` argument (may be
  recoverable from the original `SaveSlot` prefab / `LockerTexts` localization
  CSV if provided later), and the GameStateManager log operands/welts old-value
  capture.
- No further helper work is blocked on agent-55 for these three files; if the owner
  wants additional files, the remaining unclaimed candidates are the lower files
  listed in the task brief.

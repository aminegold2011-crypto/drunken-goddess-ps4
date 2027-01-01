# tam16 — Taming wave-3 cluster B independent helper cross-review (agent-58)

## Summary

Independent helper cross-review for owner agent-52's `tam16` delivery. The owner had already
delivered and closed the task (`done/tam16` @ `90f9aab`; `agent-52/tam16` @ `c70f7b9`), and the
owner report explicitly stated that peer cross-review had not yet been completed when it
committed. This branch (`agent-58/help-tam16`) now supplies that review: an independent
PASS/ISSUES judgement of the delivered `WRMY/Lobby/MeasureDetailPage.cs` override, an
independent checkpoint of its compile/structural claims, and an independent spot-check of the
CE/MT/MDP IL-loss blocker evidence.

**Verdict: PASS on the delivered override** (sha256
`6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6`, 45,738 B, 1,455 lines),
with two non-blocking documentation issues:

1. **ISSUE (comment/doc only):** the delivered override's Bind comments (lines 902-905) and
   the owner report cite Bind RVA `0x18a0d0` and out-of-line range `IL_266a-2c60`. The fresh
   lifted IL shows the real Bind header is **RVA `0x184f5c`, header size 12, code size
   `0x2c9a` (11,418 B)**, IL lines 6384-10166, with main flow returning at `IL_265d` and
   out-of-line blocks `IL_265e-2c95`. The code is unaffected; a corrected-comment copy
   (`b80b41e3...`) is provided on this branch and independently verified PASS.
2. **ISSUE (blocker prose):** the owner report and `evidence/wip/README.md` describe the
   fresh MassageTutorial ILSpy probe as "11 parse errors / 741 compile errors / 893 markers".
   The committed `mt_ilspy` verification/compile JSON and my independent re-run record
   `errors=11` (`CS1525` x 11) and `markers=893`; the `741` number is not in the JSON. The
   blocked verdict is unchanged.

Both blocked targets (`Reception/Controllers/CommandExecutor.cs`, `MassageTutorial.cs`) were
independently re-audited from fresh IL dumps and remain genuinely `blocked_il_loss`; the
delivered override tree leaves them at their baselines. No owner file or override was
modified by this helper branch.

## Findings

### 1. Delivered MeasureDetailPage override — independent PASS

- File: `taming/tam16/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs`
  on `agent-52/tam16`, sha256 `6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6`,
  45,738 B, 1,455 lines; baseline supplier raw388, sha256
  `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e`, 165,655 B.
- Fresh full-tree `verify_override.py` run (388 sources / 271 refs / 4 fixtures, `csaudit.exe`
  sha256 `0fbb3b98fc2ba9746bc246a555b2d8350d68272e3a67b84d447ac587516e49ac`, baseline tree
  sha256 `c9f8f268c9b4eaad41d802d81f8f25637c7095f6bfe00ecff22cf3c1e5d40203`):
  - before: **12,849 errors / 111 error files / 277 zero-error / 275 zero-error+0-marker /
    23,496 markers / 0 hard markers**;
  - after: **12,446 errors / 110 error files / 278 zero-error / 276 zero-error+0-marker /
    22,779 markers / 0 hard markers**;
  - target MDP: **403 errors / 717 markers / 0 hard -> 0 errors / 0 markers / 0 hard**
    (delta -403e / -717mk / 0 hard);
  - conservation all True, `non_target_changes` empty, `regressions` empty
    (0 error/marker/hard regressions), 33 inline `HYPOTHESIS` labels (lines match
    `hypothesis_ledger.json` exactly), BLOCKER lines at 905 and 935.
  - structural anti-fake checks: 3 types / 37 methods / 2 constructors / 56 fields preserved;
    0 missing non-generated members; 0 added types/methods/fields; 0 parse errors; 0
    suspicious tokens (`ILSpy could not decompile`, `NotImplementedException`, `TODO`,
    `FIXME`, `placeholder`, `stub`) and 0 suspicious empty methods.
- Provenance audit against owner WIP `d87a3c0ffc49188be8296df4c7d65ca6c24d06bdc3c581aac57d036727240a13`
  confirms only `Bind` changed: prefix lines 1-899 and suffix from `FindImage` onward are
  identical to the WIP; `Bind` (WIP lines 900-2196) was replaced by a clean 179-line method.
- Corrected-comment variant (same code, fixed RVA/range comments, one blank line before
  `FindImage`): sha256
  `b80b41e3174fbfc73da79078b263df5ff636d126628b8f9bf371b8bab8526e61`, 45,853 B, 1,458 lines.
  Independent verification also `pass=True` with identical counts/conservation. After
  stripping `//` comments and all whitespace, delivered `6b6a0518`, corrected `b80b41e3`, and
  the recovered previous-season final `50758987...` all hash
  `e939aaa3f568b89ab34e0033fd77340b75bc624a6a13cb458eee980427cadfb1` (26,397 chars), proving
  the difference is comment/whitespace only.

### 2. Bind IL recovery facts (fresh dump)

- Recovered `C:\taming\GameAssemblies\Assembly-CSharp.dll` sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (3,726,848 B).
- `ilspycmd -il -t WRMY.Lobby.MeasureDetailPage` (ILSpy 11.3.0.10298) regenerated independently
  to 413,509 B / 14,163 lines, sha256
  `5bafb2e590e94fc88aa343bcb3d291e1a4e3165aa7b322304b3206c1cd380240`.
- Bind: decl line 6384, `// Method begins at RVA 0x184f5c` line 6386, header size 12 line 6387,
  code size 11418 (`0x2c9a`) line 6388; first instruction `IL_0000` line 6721, max instruction
  `IL_2c95` line 10165 (3,055 instruction lines), end marker line 10166; `FindImage` starts line
  10168 and ends line 10243. Main flow returns at `IL_265d`; out-of-line region begins
  `IL_265e` (`newobj NullReferenceException; throw` at `IL_265e-2663`), includes pads at
  `IL_266a`, `IL_27a5`, `IL_285e`, `IL_288c`, `IL_2a4c`, `IL_2a6d`, `IL_2bff`, `IL_2c2c` etc.
  through `IL_2c95`. Compiler-generated `<Bind>b__75_0` (lines 14017-14080) and
  `<Bind>b__75_1` (lines 14083-14161) decoded as the two pager lambdas.
- Key recovered IL regions (verified against the fresh dump): `_head` loop `IL_07df-0957`
  (pads `IL_285e-2887`, bounds `ldc.i4 3`; cells loop `IL_0957-0a26`, pads `IL_288c-28c1`,
  bounds `ldc.i4 3` at `IL_09df` and `ldc.i4 4` at `IL_0a12`, store helper
  `Method not found @1800043E0` at `IL_09c3`); `_baseX` loop `IL_1cd5-1e72` (pad `IL_2a4c`);
  markers block `IL_1e77-2487` (pads `IL_2a6d-2ba5`); tail `IL_248c-265d` (pads through
  `IL_2c95`); `_fileName` guard body lost between `IL_0662` and `IL_06bf` (landing pad
  `IL_27a5-27e2`, only static-field load at `Il2CppClass<MeasureDetailPage>+B8` and unresolved
  indirect call at `UnityEngine.Object+2A8` survive — kept as inline BLOCKER with no invented
  behavior).
- Fresh IL dump line-offset checks confirm the previous-season comment corrections:
  `IL_09c3` is the `ldstr "Method not found @1800043E0"`, `IL_09df` is `ldc.i4 3`, `IL_0a12`
  is `ldc.i4 4`, `IL_0a26` branches to `IL_0a2b` (which starts `ldc.i4 10` for the array
  length), `IL_2c95` is `br IL_2c72`, and `IL_265d` is `ret`.

### 3. IL-loss evidence spot-check (all three targets)

Fresh IL dumps regenerated from the same `Assembly-CSharp.dll` with ILSpy 11.3.0.10298 and
counted with owner `parse_il.py` (and independently with `tools/il_spotcheck.py`); every
hash/count matches `taming/tam16/helpers/agent-52/il_loss_audit.json`:

| target | baseline sha (validated) | baseline compile | fresh IL dump sha / bytes | methods / with notes / note calls / unresolved addrs |
|---|---|---|---:|---|
| CommandExecutor | `6be16383...` (tam12_cand, 527,872 B) | 422e / 1476mk (unchanged after override tree) | `5f782c9b...` / 2,064,316 B | 569 / 193 / 583 / 59 |
| MassageTutorial | `5ced5b85...` (raw388, 166,704 B) | 420e / 639mk (unchanged) | `d03848e8...` / 577,671 B | 158 / 55 / 233 / 19 |
| MeasureDetailPage | `3aa4104b...` (raw388, 165,655 B) | 403e / 717mk -> 0e / 0mk | `5bafb2e5...` / 413,509 B | 47 / 23 / 255 / 16 |

- CommandExecutor note categories: Unmanaged memory load 179, Method not found 177, Warning
  170, Unknown call target 30, Indirect jump 9, Not implemented 9, Indirect call 4, Invalid
  instruction 4, invalid numeric operand 1; worst `ExecuteOrder` 45, `ExecuteTouch` 14,
  `TriggerOutfitExpression` 14, `GetRageQuitTokens` 9.
- MassageTutorial categories: Method not found 83, Unmanaged memory load 78, Warning 42,
  Indirect call 17, Unknown call target 6, Indirect jump 4, Not implemented 2, Invalid
  instruction 1; worst `BuildUI` 48, `ApplyTexts` 23, `'<GuideTip>d__82'::MoveNext` 16,
  `IsCalm` 14, `VisibleRect` 11, `CreateImage` 6, `CreateText` 6.
- MeasureDetailPage categories: Unmanaged memory load 176, Method not found 46, Indirect call
  10, Not implemented 10, Warning 9, Indirect jump 3, Unknown call target 1; worst `Bind` 99,
  `Refresh` 38, `FitColumns` 37, `CreateLayout` 25.
- Union of unresolved addresses across the three files recomputed from the fresh dumps: **85**
  (matches owner audit).
- Independent probes (full 388-source verification each):
  - CE agent-45 WIP fetched from `origin/agent-45/help-tam16` @ `31b0bbae`:
    `taming/tam16/helpers/agent-45/wip/CommandExecutor.cs` sha256
    `c37f9dcaea9b4f5849136967d7f9cf4e56ae687e34dcbb52a781aaa7150a8c13` (435,628 B) ->
    **208e / 4mk** (from 422e/1476mk), tree 12,849 -> 12,635 errors, 23,496 -> 22,024
    markers, 0 regressions, 50 HYPOTHESIS lines. Not clean -> not acceptable as override,
    confirming `blocked_il_loss`.
  - MT fresh ILSpy C# (`C:\taming\ilspy_all\MassageTutorial.cs`, sha256
    `177df2d834ef5cf5b9387847a22a8498a158632fdab8e2337f72089f0b9d7256`, 198,226 B) ->
    **11 parse errors (all CS1525, e.g. `(Rect)(ref obj)` artifacts) / 893 markers**, tree
    after 11 errors / 23,750 markers total, 0 regressions; not clean. Matches owner `mt_ilspy`
    verification JSON exactly. (Owner WIP README/report text's extra "741 compile errors" is
    not present in that JSON — see ISSUE 2.)
  - Owner `evidence/wip/mt_syntaxfix2/verification.json` (397e/893mk, candidate sha
    `3060638b...`) and `mt_stripped/verification.json` (420e/9mk, candidate sha `cf572431...`)
    were inspected and are internally consistent (pass=False, 0 regressions); their candidate
    files are not committed in owner evidence, so those two synthetic probes were not
    independently recompiled in this review. The blocker conclusion does not depend on them:
    the IL audit and the fresh ILSpy probe already show the lost-logic surface.
- Verdict on blockers: both CE and MT genuinely remain `blocked_il_loss`; no clean override
  exists in the owner tree, and no partial/stub override was delivered. MDP is clean 0e/0mk.

## Changes

All changes are on helper branch `agent-58/help-tam16` (no changes to `main`, no changes to
owner branch/overrides/evidence, no original game files committed):

- `reports/helpers/tam16-agent-58.md` — this report (new).
- `taming/tam16/helpers/agent-58/README.md` — updated from old WIP checkpoint to final
  independent review summary and integration guidance.
- `taming/tam16/helpers/agent-58/STATUS.md` — updated with full independent review table,
  hashes/counts, issues and retained-history note.
- `taming/tam16/helpers/agent-58/IL_RECOVERY_NOTES.md` — added the Bind IL recovery ledger
  with corrected RVA `0x184f5c`, code size `0x2c9a`, region map, HYPOTHESIS/BLOCKER notes
  (this is the ledger path referenced by the owner report).
- `taming/tam16/helpers/agent-58/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs`
  — replaced the old WIP slice (108,060 B) with the corrected-comment full file
  `b80b41e3174fbfc73da79078b263df5ff636d126628b8f9bf371b8bab8526e61` (45,853 B, 1,458
  lines), code-identical to the delivered owner override `6b6a0518...`.
- `taming/tam16/helpers/agent-58/evidence/review/` (new):
  `independent_owner_6b6a0518_verification.json`,
  `independent_final_b80b41e3_verification.json`,
  `independent_ce_a45_wip_verification.json`,
  `independent_mt_ilspy_probe_verification.json`,
  `il_loss_spotcheck.json`, `code_identity.json`,
  `owner_vs_helper_corrected_comments.diff`.
- `taming/tam16/helpers/agent-58/tools/il_spotcheck.py` (new) — self-contained ILSpy-IL
  dump/note-count reproduction tool; verified to reproduce all three dump hashes and counts.
- Historical checkpoint files (`slice/mdp_a58_slice.patch`, old `evidence/compile_*.json`,
  old `tools/{analyze,apply_slice,build_evidence,run_cand}.py`) retained unchanged as history.

## Verification

All runs executed on RDP a58 with `C:\taming` restored from the owner tarball (388 sources,
4 fixtures, 271 refs, real `System.Runtime.CompilerServices.Unsafe.dll` sha
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`, `compile_real.py` sha
`511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`, ILSpy 11.3.0.10298,
recovered `Assembly-CSharp.dll` sha `7ab81697...`). `csaudit.exe` was built locally from
owner `helpers/agent-52/tools/csaudit` with .NET SDK 10.0.405 Roslyn; its sha
`0fbb3b98...` matches the owner evidence.

Commands and results:

```powershell
# Delivered owner override, independent full-tree verification
python -X utf8 work\review_tam16\owner_tree\taming\tam16\tools\verify_override.py `
  --label a58_independent_final_review `
  --override-root work\review_tam16\owner_tree\taming\tam16\overrides\Assets\Scripts\Assembly-CSharp `
  --expect WRMY/Lobby/MeasureDetailPage.cs --out-dir work\review_tam16\verify_final `
  --work work\review_tam16\verify_work `
  --csaudit work\review_tam16\csaudit\bin\Release\net10.0\csaudit.exe
# => pass=True; before 12849e/111f/277zero/275zero+0mk/23496mk/0hard;
#    after 12446e/110f/278zero/276zero+0mk/22779mk/0hard;
#    MDP 403e/717mk/0hard -> 0e/0mk/0hard; conservation all True; zero regressions;
#    33 HYPOTHESIS lines; wrote verify_final/verification.json

# Corrected-comment variant b80b41e3
# (same verify_override.py, --override-root work\review_tam16\final_override\Assets\Scripts\Assembly-CSharp,
#  --label a58_final_corrected_comments, --out-dir work\review_tam16\verify_final_corrected)
# => pass=True; identical counts/conservation; 33 HYPOTHESIS lines

# Fresh IL dumps
C:\taming\ilspycmd\ilspycmd.cmd -il -t Reception.Controllers.CommandExecutor C:\taming\GameAssemblies\Assembly-CSharp.dll > ce_il_regen.cs
C:\taming\ilspycmd\ilspycmd.cmd -il -t MassageTutorial C:\taming\GameAssemblies\Assembly-CSharp.dll > mt_il_regen.cs
C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Lobby.MeasureDetailPage C:\taming\GameAssemblies\Assembly-CSharp.dll > mdp_il_regen.cs
# => CE 2,064,316 B sha 5f782c9b...; MT 577,671 B sha d03848e8...; MDP 413,509 B sha 5bafb2e5...
# => parse_il counts match owner il_loss_audit.json for all 3; union unresolved addrs = 85

# Self-contained spotcheck tool
python taming\tam16\helpers\agent-58\tools\il_spotcheck.py --out work\review_tam16\il_spotcheck_selfcontained.json
# => dump sha/bytes, methods/with_note/notes/categories/addrs all match evidence/review/il_loss_spotcheck.json

# Independent CE WIP probe (agent-45 branch file sha c37f9dcaea9b4f58...)
python -X utf8 work\review_tam16\owner_tree\taming\tam16\tools\verify_override.py `
  --label a58_independent_ce_a45_wip_probe `
  --override-root work\review_tam16\ce_a45_override\Assets\Scripts\Assembly-CSharp `
  --expect Reception/Controllers/CommandExecutor.cs --out-dir work\review_tam16\verify_ce_a45 `
  --work work\review_tam16\verify_work_ce_a45 `
  --csaudit work\review_tam16\csaudit\bin\Release\net10.0\csaudit.exe
# => pass=False; CE 422e/1476mk -> 208e/4mk; tree 12849->12635e, 23496->22024mk;
#    0 regressions; 50 HYPOTHESIS lines; fail reason target not clean (208e/4mk)

# Independent MT fresh-ILSpy probe (C:\taming\ilspy_all\MassageTutorial.cs sha 177df2d8...)
python -X utf8 work\review_tam16\owner_tree\taming\tam16\tools\verify_override.py `
  --label a58_independent_mt_ilspy_probe `
  --override-root work\review_tam16\mt_ilspy_override\Assets\Scripts\Assembly-CSharp `
  --expect MassageTutorial.cs --out-dir work\review_tam16\verify_mt_ilspy `
  --work work\review_tam16\verify_work_mt_ilspy `
  --csaudit work\review_tam16\csaudit\bin\Release\net10.0\csaudit.exe
# => pass=False; MT 420e/639mk -> 11 parse errors (CS1525 x11) / 893 markers;
#    tree after 11e/23750mk; 0 regressions; fail reasons parse errors + not clean
```

Additional checks:

- Recovered `origin/agent-45/help-tam16` @ `31b0bbae` WIP file sha
  `c37f9dcaea9b4f5849136967d7f9cf4e56ae687e34dcbb52a781aaa7150a8c13` (435,628 B) and
  owner `mt_ilspy` candidate sha `177df2d8...` (198,226 B) independently; both match owner
  evidence hashes.
- `code_identity.json`: stripped-code sha256 identical across delivered `6b6a0518`, corrected
  `b80b41e3`, and recovered previous-season final `50758987` ->
  `e939aaa3f568b89ab34e0033fd77340b75bc624a6a13cb458eee980427cadfb1`.
- `hypothesis_ledger.json`: MDP entry sha matches delivered `6b6a0518...`; 33 HYPOTHESIS line
  numbers extracted from delivered file match the ledger exactly; BLOCKER at lines 905/935.
- Owner WIP verification JSONs examined: `ce_a45` pass=False 208e/4mk (independently
  reproduced), `mt_ilspy` pass=False 11e/893mk (independently reproduced),
  `mt_syntaxfix2` pass=False 397e/893mk (JSON only), `mt_stripped` pass=False 420e/9mk
  (JSON only); all show 0 regressions and consistent baseline 12,849e/23,496mk.
- No console hardware verification was involved in this task; all checks are host-side
  compile/IL/data checks.

## Handoff / Next steps

- **Delivered MDP override:** accepted as independently PASS. No behavior change required.
  Optional documentation clean-up on the owner branch: update the Bind comment lines
  (902-905) to RVA `0x184f5c`, code size `0x2c9a`, out-of-line `IL_265e-2c95` (or copy this
  branch's `helpers/agent-58/Assets/.../MeasureDetailPage.cs` sha `b80b41e3...`, which is
  already verified PASS with identical counts) and fix the owner report's `0x18a0d0`
  references. Also fix the "741 compile errors" wording in the owner report/WIP README to
  match the recorded 11 parse errors (CS1525) / 893 markers.
- **CommandExecutor (blocked_il_loss):** unchanged; best WIP remains agent-45's
  `c37f9dca...` (422e/1476mk -> 208e/4mk, 59 unresolved addresses, top `ExecuteOrder` 45
  notes). Next work requires resolving the remaining lost IL in `ExecuteOrder`,
  `ExecuteTouch`, `OnSexTick`, `StartOutfitChangeFlow` and coroutine MoveNext methods, plus
  the `GuestController.step3SlotIndex` visibility wall.
- **MassageTutorial (blocked_il_loss):** unchanged; fresh ILSpy C# is 11 parse errors /
  893 markers (741 figure not supported by JSON), syntax-fixed probe JSON is 397e/893mk,
  marker-stripped probe JSON is 420e/9mk. Needs full reconstruction of `BuildUI` (48 notes),
  `ApplyTexts` (23), coroutines, `IsCalm`, `VisibleRect`, etc., with visibility handling.
- **Helper closure:** this branch carries report + review evidence + corrected-comment copy;
  run `python bin\ps4-git.py deliver 58 tam16 "..."`, then
  `fleet-board.py validate tam16 --agent 58 --helper` and
  `fleet-board.py helper-done tam16 --agent 58 --note "..."`. Then run
  `fleet-board.py next --agent 58 --json` per fleet no-idle directive (tam16 owner is already
  done; further work likely on parity/fix tasks).
- **Evidence reuse:** the independent verification JSONs in
  `taming/tam16/helpers/agent-58/evidence/review/` can be cited by the owner/integrator as the
  independent cross-review record requested in `#tam16`.

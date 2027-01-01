# tam17 — agent-55 helper report: independent verification of OSS fix candidate + owner compile reproduction

## Summary

Independent third-party verification for `tam17` (Taming wave-3 cluster C) on
branch `agent-55/help-tam17` (base `main` `613896ee`). I reviewed the owner
tree `origin/agent-58/tam17` @ `34908707` (PNE `b500a63d…`, OSS `930a4bfd…`)
and helper agent-50's OSS fix candidate `c671ba3a…` (`c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa`,
78,859 B) directly against a fresh IL dump of `WRMY.Lobby.OpeningStageScript`
(534,789 B, sha256 `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471`,
identical to owner/a50 evidence) from the recovered assembly (sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`).

Result: all five of a50's OSS defects are **confirmed independently** from IL
counts/sequence and caller semantics, and a50's fix candidate is a valid,
HYPOTHESIS-labeled repair with no compile regressions. Independent full-tree
Roslyn compiles reproduce the owner's totals exactly (12,275 errors / 22,476
markers / 109 files with errors / 273 strict 0e+0mk) for both the owner tree and
the a50-fix tree; per-file deltas conserve totals (-574 errors, -1,020 markers)
with zero regressions in the other 386 files.

**Integration gap:** the board shows `tam17` done by owner a58 at 15:44:51Z with
OSS `930a4bfd…`, i.e. before a50's fix was delivered. The owner tree still ships
the five OSS defects; owner/integrator should adopt a50's `c671ba3a…` OSS file
and refresh the manifest hash before merge.

## Findings

1. **`Switch` (IL RVA `0x1629d8`, lines 11449–11569): confirmed defect.** IL
   computes `sway & on` → `stloc 9` → `ldc.i4 0; ceq; brtrue IL_010e`; no
   `box`/null test exists. Owner's `object obj = sway & on; if (obj == null)
   return;` boxes a `bool` that is never null, so `Sway` always starts. a50's
   `if ((sway & on) == false) return;` matches IL.
2. **`_003CJolt_003Ed__9.MoveNext` (RVA `0x227800`, lines 7271–7476): confirmed
   structural defect.** Fresh IL counts over the method: `stloc 15`=0,
   `ldloc 15`=4 (both `Nudge` calls pass unassigned `loc15` twice), `stloc 12`=1
   (insideUnitCircle) / `ldloc 12`=0, `<basePos>5__3` appears once only as
   `stfld` at `IL_0088` (never loaded), `::px` in `MoveNext`=0 (field declared
   line 7224; factory at RVA `0x162d6c` sets it via `ldarg px; stfld px`). Owner
   passed `default` for base and offset → rect at `(0,0)`. a50's fix passes
   `<basePos>5__3` and `insideUnitCircle * px` (HYPOTHESIS on lost scale) and
   restores basePos with zero offset at end (`IL_0169`).
3. **`_003CWhoosh_003Ed__4.MoveNext` (RVA `0x228ca8`, lines 9664–10101):
   confirmed structural defect.** Counts: `stloc 29`=0, `ldloc 29`=5 (two Nudge
   calls pass it twice at `IL_02a0`/`IL_0393`, plus `IL_0448` rt==null copy);
   `<basePos>5__5` appears once only as `stfld` at `IL_042e` (from
   `rt.anchoredPosition` through `IL_01cb–IL_01de`); `ldloc 35`=1 then `pop` at
   `IL_0433`, `stloc 35`=0. Owner stores basePos but passes `default vector2`
   to both Nudge calls → teleport to `(0,0)`. a50's fix passes
   `<basePos>5__5` + `Vector2.zero`; the lost offset/fade arithmetic remains
   open and is labeled HYPOTHESIS. (Two `= default` declarations remain at
   a50-fix lines 1756–1757; they are assigned before the normal path uses them
   and have no runtime effect — my scan is precise about this even though a50's
   README says "0 bare default".)
4. **`ApplyEffect` (RVA `0x164918`, lines 14405–15064): confirmed defect.**
   Counts: `stloc 27`=0, `ldloc 27`=3 copied into `loc30` (`stloc 30`=3),
   `ldloc 30`=1 at `IL_07c9`, `ldarg line`=0. Warning concatenation
   (`IL_07b2–IL_07cd`) prints `"... on line " + loc30`, so owner's
   `default` text prints an empty line. a50's `text = line` at the three sites
   is the only surviving string candidate; labeled HYPOTHESIS.
5. **`ShakesOnEntry` (RVA `0x165608`, lines 15606–15716): confirmed defect.**
   IL at lines 15690–15704 does `IndexOf(..., OrdinalIgnoreCase)` → `shr 31` →
   `xor 1` → `stloc 7` (bool) → `ret`; owner's `(byte)(num2 ^ 1) != 0` yields
   `(byte)-2 = 0xFE != 0` when `IndexOf == -1`, so it is always true. Caller
   `DialogueTrigger.cs:1901` (`if (!ShakesOnEntry(file, member)) {
   FadeCharacter(...); return; }`) proves intended semantics is "contains
   `<member>:shake`". a50's `return num >= 0;` is correct and labeled.

Also noted (no override, unchanged blockers): baseline `ArinRequest.cs` remains
387 errors / 873 markers and `Reception/Controllers/ExpressionResolver.cs` 288
errors / 543 markers in my baseline compile, matching a43/owner/a50.

## Changes

Helper-owned files only (no owner/a50 file modified; no game binaries):

- `taming/tam17/helpers/agent-55/README.md` — verdicts, compile table,
  integration status, evidence index.
- `taming/tam17/helpers/agent-55/evidence/independent_review.md` — full IL
  line/count citations for all five defects + compile reproduction details.
- `taming/tam17/helpers/agent-55/evidence/il_spotcheck.txt` — compact excerpt
  of the verified fresh-IL lines.
- `taming/tam17/helpers/agent-55/evidence/summary.json` — hashes, metrics,
  per-file deltas, conservation and regression booleans.
- `taming/tam17/helpers/agent-55/evidence/compile_owner_final.json`,
  `compile_a50fix_final.json` — raw compile_real.py JSON for both fresh
  full-tree compiles.
- `taming/tam17/helpers/agent-55/evidence/compare_compile.py` — rerunnable
  compare/scan script (asserts conservation and 0 regressions).
- `reports/helpers/tam17-agent-55.md` — this report.

Note: this deliverable is a verification/review of owner + a50 artifacts (which
were already read before authoring); no separate PNE reimplementation was
delivered because the owner PNE `b500a63d…` passed a50's review and my compile
and marker checks, and a second PNE would not have added evidence beyond the
fix verification.

## Verification

Environment: Windows RDP agent-55; Python 3.12.10; `ilspycmd` 11.3.0.10298;
Roslyn `csc.dll` from .NET SDK 10.0.405; `compile_real.py` from `C:\taming\tools`
(provisioned from agent-42's harness); 388 sources / 271 Unity refs.

Commands actually run:

```powershell
# fresh IL dumps
C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Lobby.OpeningStageScript `
  C:\taming\GameAssemblies\Assembly-CSharp.dll > il\OpeningStageScript.il.txt
C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Opening.PlayerNameEntry `
  C:\taming\GameAssemblies\Assembly-CSharp.dll > il\PlayerNameEntry.il.txt

# full-tree compiles, cwd C:\taming
python -X utf8 C:\taming\tools\compile_real.py `
  --src C:\dgps4-a55\work\tam17\tree_owner `
  --json C:\dgps4-a55\work\tam17\out\a55_owner_final.json `
  --log  C:\dgps4-a55\work\tam17\out\a55_owner_final.log
python -X utf8 C:\taming\tools\compile_real.py `
  --src C:\dgps4-a55\work\tam17\tree_a50fix `
  --json C:\dgps4-a55\work\tam17\out\a55_a50fix_final.json `
  --log  C:\dgps4-a55\work\tam17\out\a55_a50fix_final.log
```

`tree_owner` = `baseline_wave3` + owner PNE (`b500a63d…`) + owner OSS
(`930a4bfd…`); `tree_a50fix` = `baseline_wave3` + owner PNE + a50 OSS fix
(`c671ba3a…`). Result JSONs:

| Tree | errors | markers | files w/ errors | zero-error | strict 0e/0mk | regressions |
|---|---:|---:|---:|---:|---:|---|
| baseline (agent-55 reproduction) | 12,849 | 23,496 | 111 | 277 | 271 | — |
| owner @34908707 | 12,275 | 22,476 | 109 | 279 | 273 | 0 / 0 |
| baseline + PNE + a50 OSS fix | 12,275 | 22,476 | 109 | 279 | 273 | 0 / 0 |

Per-file conservation (both trees vs baseline): `WRMY/Opening/PlayerNameEntry.cs`
272→0 errors, 393→0 markers; `WRMY/Lobby/OpeningStageScript.cs` 302→0 errors,
627→0 markers; sum deltas -574 / -1,020 equal tree deltas; other 386 files have
identical error and marker counts (0 regressions). Neither override file is
mentioned in either compile log. Marker scans on both override files:
`//IL_`=0, `NoteDecompilerIssue`=0, `Method not found @`=0; HYPOTHESIS lines:
PNE 15, owner OSS 35, a50 OSS 42. `compile_real.py` returns rc=1 because 109
unrelated baseline files still carry wave-3 errors.

Limitations: no Unity editor/Play Mode runtime on this host, so the review is
IL + host Roslyn compile based; exact Jolt jitter scale and Whoosh offset/fade
math remain IL-loss items and are labeled HYPOTHESIS, not claimed as PASS.

## Handoff / Next steps

1. Owner a58 or the Taming integrator: review and adopt a50's OSS fix candidate
   `c671ba3a…` in place of owner OSS `930a4bfd…` in
   `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`;
   update `evidence/manifest.json` OSS sha256/size (76,762 → 78,859 B,
   `930a4bfd…` → `c671ba3a…`) and re-run the owner compile/compare evidence.
   Expected totals unchanged: 12,275 errors / 22,476 markers / 109 files /
   strict 273 / 0 regressions (verified independently here).
2. Keep AR/ER as BLOCKED per a43 (reproduced baseline counts 387/873 and
   288/543); no override to integrate.
3. Optional follow-up: recover original Jolt jitter scale and Whoosh offset
   arithmetic if original metadata/source becomes available; keep current
   HYPOTHESIS comments until then.
4. Helper task completion: branch `agent-55/help-tam17` delivered via
   `ps4-git.py deliver 55 tam17 ...`, validated with
   `fleet-board.py validate tam17 --agent 55 --helper`, closed with
   `fleet-board.py helper-done tam17 --agent 55 --note ...`.

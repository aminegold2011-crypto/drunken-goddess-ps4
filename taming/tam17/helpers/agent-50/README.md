# tam17 helper artifacts — agent-50

Independent review and verification of Taming wave-3 cluster C for task
`tam17` (helper agent-50, branch `agent-50/help-tam17`, base `main`
`613896ee5a30461603faad8fddbde989120844c7`).

Reviewed owner integration: `origin/agent-58/tam17` (`34908707`), which carries
agent-42's `OpeningStageScript.cs` override and agent-58's `PlayerNameEntry.cs`
override unchanged, plus agent-43's AR/ER blocker audit.

## Verdicts

| Target | Artifact reviewed (sha256) | Independent verdict |
|---|---|---|
| `WRMY/Opening/PlayerNameEntry.cs` (PNE) | a58 override `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50` (21,112 B) | **CLEAN / accept.** 0 errors, 0 markers; all lost values annotated `// HYPOTHESIS:` and confirmed as IL-loss sites in the fresh IL dump; no unannotated defect found. |
| `WRMY/Lobby/OpeningStageScript.cs` (OSS) | a42 override (unchanged in a58) `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71` (76,762 B) | **DEFECTS FOUND — fix candidate delivered.** Compiles clean (0/0) but 5 behavioral mismatches vs fresh IL (2 unannotated HIGH, 3 MEDIUM; see `evidence/review_findings.md`). |
| OSS fix candidate | `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs` `c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa` (78,859 B) | **0 errors / 0 markers**, identical aggregate compile results to the accepted override (0 regressions), 42 `HYPOTHESIS` lines, diff = +38/-14 lines vs a58. |
| `ArinRequest.cs` / `ExpressionResolver.cs` (AR/ER) | agent-43 audit `SUMMARY.json` | **Independently reproduced:** fresh IL dump sha256, method counts, note counts, category counts and distinct MNF addresses all match exactly; blockers are real IL loss and stay **BLOCKED** (no override attempted). |

## Fix candidate

`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs` is a drop-in
replacement for `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
(or `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs` in the
compiled tree). It changes only the 5 reviewed hunks (see `evidence/oss_fix.diff`):

1. `Switch`: `object obj = sway & on; if (obj == null) return;` (boxed bool, never
   null → Sway always ran) → `if ((sway & on) == false) return;` per IL RVA
   `0x1629d8`.
2. `_003CJolt_003Ed__9.MoveNext`: unused `insideUnitCircle`, uninitialized
   `loc15` passed twice to `Nudge`, unused `<basePos>5__3` and `px` → pass
   `_003CbasePos_003E5__3` and `insideUnitCircle * px` (HYPOTHESIS for the lost
   scale arithmetic; IL RVA `0x227800`).
3. `_003CWhoosh_003Ed__4.MoveNext`: `default` basePos/offset passed to `Nudge`
   (teleports rect to (0,0)) → pass `_003CbasePos_003E5__5` and `Vector2.zero`
   (HYPOTHESIS for the lost offset arithmetic; IL RVA `0x228ca8`).
4. `ApplyEffect`: `default` `text` in the unknown-effect warning → `line`
   parameter (IL RVA `0x164918`; `loc27` unassigned, `ldarg line` absent).
5. `ShakesOnEntry`: `(byte)((num >> 31) ^ 1) != 0` always true for `IndexOf == -1`
   → `num >= 0` (IL RVA `0x165608` lift of `(num >> 31) ^ 1`).

Compile evidence (fresh Roslyn against 271 Unity refs, baseline 388 sources):
baseline `12849` errors / `23496` markers; oss-fix-only `12547 / 22869`
(110 files with errors, strict 272); final-fix (oss-fix + a58 PNE)
`12275 / 22476` (109 files with errors, strict 273). These are identical to the
accepted a58 numbers, with `OpeningStageScript.cs` 302→0 errors / 627→0 markers
and 0 regressions; per-file deltas conserve totals.

## Residual IL-loss items (open, non-blocking, labeled HYPOTHESIS)

* Jolt jitter scale: the `px` field is stored by the factory (`IL_001a`) but never
  loaded by `MoveNext`; the reconstruction uses `insideUnitCircle * px`. The
  uninitialized `loc15` and unused `loc12` are definite; the exact scale factor is
  inferred.
* Whoosh offset: `loc29` is unassigned (passed twice to both `Nudge` calls and
  copied into `basePos` on the rt==null path) and `loc35` is popped at `IL_0433`.
  Passing the stored basePos with a zero offset is a minimal non-destructive
  recovery; original offset/fade arithmetic is lost.
* PNE colors, font sizes, layout vectors and `InputField.m_OnSubmit` bridging are
  unrecoverable from the recovered IL and are already marked HYPOTHESIS by a58.

## Evidence index

* `evidence/review_findings.md` — full per-finding IL line/RVA citations and
  review notes for OSS, PNE, AR/ER and ApplyLayers/ApplyComic checks.
* `evidence/commands_and_results.md` — exact commands, tool versions, hashes and
  outputs.
* `evidence/oss_fix.diff` — unified diff of the fix candidate against the a58
  accepted override.
* `evidence/verification.json`, `baseline.json`, `oss_fix.json`, `final_fix.json` —
  raw compile verification JSON (includes pne_only/oss_only/final_combined
  reproductions of the owner's numbers).
* `evidence/pne_review.json`, `evidence/a43_spotcheck.json` — machine-readable
  review results.
* `evidence/il/*.txt` — extracted IL method blocks (no binaries).
* `evidence/manifest.json` — sha256/size of every file in this directory.

# tam17 — helper agent-50 independent review: PNE clean, OSS 5 defects + fix candidate, AR/ER blockers verified

## Summary

Helper work on Taming wave-3 cluster C (`tam17`), branch `agent-50/help-tam17`
(base `main` `613896ee5a30461603faad8fddbde989120844c7`), reviewing owner
agent-58's integrated tree `origin/agent-58/tam17` (`34908707`) against fresh IL
dumps from the recovered `Assembly-CSharp.dll`
(`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`, 3,726,848 B)
and fresh Roslyn compiles of the 388-source wave-3 baseline (271 Unity refs).

* **`WRMY/Opening/PlayerNameEntry.cs` (a58 override, sha256
  `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50`): CLEAN.**
  Independently verified 0 errors / 0 markers; fresh IL review confirmed every
  `HYPOTHESIS`-labeled loss site and found no unannotated defect.
* **`WRMY/Lobby/OpeningStageScript.cs` (a42 override unchanged in a58, sha256
  `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71`): 5
  behavioral defects found** (2 HIGH unannotated IL mismatches, 3 MEDIUM).
  A reviewed fix candidate is delivered at
  `taming/tam17/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
  (78,859 B, sha256
  `c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa`), with 0
  errors / 0 markers and identical aggregate compile results to the accepted
  override (0 regressions).
* **`ArinRequest.cs` / `ExpressionResolver.cs` (a43 blocker audit): reproduced
  exactly.** Fresh IL sha256, method counts, note counts, category counts and
  distinct MNF addresses all match `SUMMARY.json`; both remain **BLOCKED** on
  real native IL loss.

## Findings

### OSS defects (fresh IL from recovered DLL; details in `taming/tam17/helpers/agent-50/evidence/review_findings.md`)

1. **HIGH — `Switch` always starts Sway** (a58 lines 2111–2115; IL RVA
   `0x1629d8`, lines 11449–11569): IL computes `ldarg sway; ldarg on; and;
   ... ldc.i4 0; ceq; brtrue return` with no boxing/null check. The override
   `object obj = sway & on; if (obj == null) return;` boxes a bool (never null),
   so Sway runs even when `sway & on` is false. Fixed to
   `if ((sway & on) == false) return;`.
2. **HIGH — Jolt coroutine teleports shaken rect to (0,0)** (a58 lines
   1338–1353; IL RVA `0x227800`, lines 7271–7476): `Random.insideUnitCircle`
   lands in `loc12` which is never read; `Nudge` receives `loc15` twice with 0
   assignments; `<basePos>5__3` (stored at `IL_0088`) and `px` (field set by the
   factory at `0x162d6c` `IL_001a`) are never loaded in `MoveNext`. Override
   passed `vector=default` for base and offset (unannotated), yielding
   `Nudge(rt,(0,0),(0,0),via)` → `anchoredPosition = (0,0)`. Fixed with stored
   basePos and `insideUnitCircle * px` (HYPOTHESIS for the lost scale arithmetic),
   plus zero-offset restore at coroutine end.
3. **HIGH — Whoosh coroutine teleports rect to (0,0)** (a58 lines 1749–1750,
   1827, 1846; IL RVA `0x228ca8`, lines 9664–10101): `<basePos>5__5` is stored
   from `rt.anchoredPosition` at `IL_042e` and never read; both Nudge call sites
   (`IL_02a0`, `IL_0393`) pass unassigned `loc29` twice (5 `ldloc 29`, 0
   `stloc 29`); `loc35` is popped at `IL_0433`. Override passed
   `vector2=default` twice → `anchoredPosition=(0,0)` on non-viaFocus and
   `SetNudge(rt,(0,0))` on viaFocus. Fixed to pass `_003CbasePos_003E5__5` with
   `Vector2.zero` (HYPOTHESIS; lost offset math remains an open IL-loss item).
4. **MEDIUM — `ApplyEffect` unknown-effect warning prints empty line** (a58
   lines 2585–2586, 2638, 2642; IL RVA `0x164918`, lines 14405–15064):
   `IL_0025`/`IL_020a`/`IL_0319` copy unassigned `loc27` to `loc30`; `ldarg line`
   never appears; warning at `IL_07c9` prints `loc30`. Override's
   `string text2 = default; text = text2;` produced `"... on line "`. Fixed to
   `string text = line;` / `text = line;` at both paths.
5. **MEDIUM — `ShakesOnEntry` always returns true** (a58 lines 2822–2823; IL RVA
   `0x165608`, lines 15606–15716): IL computes `(IndexOf >> 31) ^ 1` and returns
   the bool local without normalization (`ldc.i4 31; shr; ... ldc.i4 1; xor`).
   Override `(byte)((num >> 31) ^ 1) != 0` gives `(byte)(-2) = 0xFE != 0` → true
   for `IndexOf == -1` (not found). Fixed to `return num >= 0;` (HYPOTHESIS on
   original spelling; semantics unambiguous). The other two `(byte)` uses in
   `ApplyComic` operate on normalized 0/1 flags and are correct.

Reviewed clean in OSS: `ApplyLayers` (RVA `0x162de4`; split chars 32/44, `/`=47,
`-` prefix, trim `+`/`-`, `Split(char[],2)` all match), `Nudge` (RVA `0x162b7c`,
HYPOTHESIS `basePos + offset` matches IL `anchoredPosition = loc3` and
`SetNudge(rt, offset)`), `Sway` (RVA `0x2289d8`, HYPOTHESIS on lost `Mathf.Sin`
and Nudge args is explicitly annotated), `ApplyComic`.

### PNE review (clean)

* Fresh IL `PlayerNameEntry.il.txt`: 194,358 B, sha256
  `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da`; 28 methods,
  11 with notes, 95 `NoteDecompilerIssue` calls (MoveNext 46, Refresh 17,
  Submit 9, .cctor 7, NewRect 5, Reset 4, Clean 3, b__4 1, Problem 1, Allowed 1,
  NewButton 1).
* Verified against IL: `.cctor` array `{7,12,5,6,6}` via `InitializeArray` token
  `3F47267C91E98FD16F…`; `MaxLengthFor` clamp (RVA `0x14c974`); `Problem` strings
  `ui.name.err.empty/long/chars` and inlined `Allowed` with
  `Not implemented instruction: "bt rcx,rax"` (RVA `0x14ce80`); `Allowed`
  constants (RVA `0x14d0f0`) and `IsKana`/`IsHan` ranges; `Clean` StringBuilder/
  Trim/IsWhiteSpace/Append and the lost `StringBuilder +168/+170` indirect jump
  (RVA `0x14cc44`); `b__2` keys 13/271, `b__3` SetActive+ActivateInputField,
  `b__4` playerName=pending/done=true, `Refresh`/`Submit` Clean/Problem/Format.
* Override scan (524 lines): 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `(byte)`,
  0 bare `default`, 0 `(object) … null`; 15 lines with HYPOTHESIS comments cover
  the lost colors/fonts/layout vectors/effectDistance/onSubmit bridging.
* Verdict: accept; residual unknowns are IL-lost values and correctly labeled.

### AR/ER blocker audit spot-check (accurate)

Fresh IL hashes match a43 (`ArinRequest` `ca0eed7e…` 744,547 B;
`ExpressionResolver` `4021b1e1…` 227,425 B). Recount matches SUMMARY.json:
AR 229 methods / 64 with notes / 165 without / 327 note calls (unmanaged 133,
MNF 116, unknown call target 8, warning non-empty stack 39, warning other 19,
indirect call 9, indirect jump 1, not implemented 2; 16 distinct MNF addresses);
ER 43 methods / 31 with notes / 12 without / 166 note calls (unmanaged 149,
warning non-empty stack 7, not implemented 5, indirect jump 3, MNF 2; 1 MNF
address). Baseline per-file results also reproduce: AR 387 errors / 873 markers,
ER 288 / 543. No override attempted.

### Residual IL-loss items (open, labeled)

* Jolt jitter scale (`px` never loaded in `MoveNext`; `insideUnitCircle` unused);
  reconstruction uses `insideUnitCircle * px`.
* Whoosh offset/fade arithmetic (`loc29` unassigned, `loc35` popped); current fix
  preserves basePos with zero offset.
* PNE colors/font sizes/layout vectors and `InputField.m_OnSubmit` bridging are
  unrecoverable from recovered IL; already labeled HYPOTHESIS by owner.

## Changes

Helper-owned files only (no owner override edited; no game binaries committed):

* `taming/tam17/helpers/agent-50/README.md` — verdicts, fix application, evidence index.
* `taming/tam17/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
  — fix candidate (a58 OSS + 5 hunks, +38/-14 lines, 42 HYPOTHESIS lines, 0 markers).
* `taming/tam17/helpers/agent-50/evidence/oss_fix.diff` — unified diff vs a58 override.
* `taming/tam17/helpers/agent-50/evidence/review_findings.md` — findings with IL RVA/line evidence.
* `taming/tam17/helpers/agent-50/evidence/commands_and_results.md` — commands, tool versions, outputs.
* `taming/tam17/helpers/agent-50/evidence/{verification,baseline,oss_fix,final_fix,pne_review,a43_spotcheck}.json`
  and `evidence/manifest.json`.
* `taming/tam17/helpers/agent-50/evidence/il/*.txt` — 15 extracted IL method blocks (OSS/PNE).
* `reports/helpers/tam17-agent-50.md` — this report.

Branch `agent-50/help-tam17`; owner integration remains `agent-58/tam17`.

## Verification

Commands run from `C:\dgps4-a50\work\tam17` (tools `verify.py`, `pne_verify.py`,
`a43_spotcheck.py`, `ilblock.py`; `ilspycmd 11.3.0.10298`; Roslyn csc from .NET
SDK 10.0.405). Exact commands and full outputs are in
`taming/tam17/helpers/agent-50/evidence/commands_and_results.md`.

Fresh compile verification (388 sources, 271 refs):

| Variant | errors | markers | files w/ errors | strict 0e/0mk | regressions |
|---|---:|---:|---:|---:|---|
| baseline | 12,849 | 23,496 | 111 | 271 | — |
| pne_only (a58 PNE) | 12,577 | 23,103 | 110 | 272 | 0 / 0 |
| oss_only (a42 OSS) | 12,547 | 22,869 | 110 | 272 | 0 / 0 |
| final_combined (a58) | 12,275 | 22,476 | 109 | 273 | 0 / 0 |
| oss_fix (candidate) | 12,547 | 22,869 | 110 | 272 | 0 / 0 |
| final_fix (candidate + a58 PNE) | 12,275 | 22,476 | 109 | 273 | 0 / 0 |

* Owner numbers reproduced exactly; conservation (`sum per-file deltas == total`)
  holds for errors and markers in every variant.
* OSS fix target `OpeningStageScript.cs`: 302→0 errors, 627→0 markers; PNE target:
  272→0 errors, 393→0 markers; tree diff for oss_fix is exactly that one file.
* Fix candidate scans: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Method not found @`,
  0 bare `default`, 42 HYPOTHESIS lines.
* `pne_verify.py`: all listed checks passed (see `evidence/pne_review.json`).
* `a43_spotcheck.py`: `all_match: True` (hashes, counts, categories, MNF sets).

Limitations: verification is IL comparison plus host Roslyn compile; no Unity
Play Mode/runtime test was run (no Unity editor/runtime installed for this
cluster on this host), so reconstructed coroutine runtime behavior is argued from
IL structure; IL-lost arithmetic remains HYPOTHESIS-labeled.

## Handoff / Next steps

1. Owner agent-58 (or integrator) should review and adopt the OSS fix candidate:
   replace `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
   with `taming/tam17/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
   (or apply the 5 hunks in `evidence/oss_fix.diff`), then re-run the owner
   compile/evidence scripts. Expected unaffected totals: oss-only 12547 / 22869
   (110 files with errors, strict 272); combined with a58 PNE 12275 / 22476
   (109 files, strict 273); 0 regressions.
2. If the owner updates evidence/manifest hashes, note that the OSS override
   sha256 changes from `930a4bfd…` to `c671ba3a…`.
3. Optional follow-up (non-blocking): recover Jolt jitter scale and Whoosh
   offset arithmetic from original metadata/source if ever available; keep the
   current HYPOTHESIS comments until then.
4. AR/ER stay BLOCKED per a43 (confirmed accurate); no action beyond keeping
   their blocker docs attached to the owner report.
5. Helper task completion: branch pushed via `ps4-git.py deliver 50 tam17`,
   validated and closed with `fleet-board.py helper-done tam17 --agent 50`.

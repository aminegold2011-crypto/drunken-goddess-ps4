# tam17 helper artifacts — agent-55 independent verification

Third-party review for `tam17` (helper agent-55, branch `agent-55/help-tam17`,
base `main` `613896ee`). It independently re-derives helper agent-50's five
`OpeningStageScript.cs` (OSS) defect findings from a fresh IL dump and
reproduces the owner/helper full-tree Roslyn compile numbers.

Reviewed artifacts:

| Artifact | sha256 | Verdict |
|---|---|---|
| Fresh IL `WRMY.Lobby.OpeningStageScript` (534,789 B) | `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471` | matches owner + a50 evidence |
| Fresh IL `WRMY.Opening.PlayerNameEntry` (194,358 B) | `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da` | matches owner + a50 evidence |
| Owner tree OSS (`930a4bfd…`, 76,762 B) @ `34908707` | `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71` | 5 behavioral defects confirmed |
| a50 OSS fix candidate (`c671ba3a…`, 78,859 B) | `c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa` | 5 fixes confirmed; compiles clean, 0 regressions |
| Owner tree PNE (`b500a63d…`, 21,112 B) | `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50` | unchanged; included in independent compile |

## Verdict on the 5 OSS fixes

1. `Switch` boxed-bool null check (`object obj = sway & on; if (obj == null)`)
   is never true; IL has `and`/`ceq 0`/`brtrue`. Fixed to
   `if ((sway & on) == false) return;` — **CONFIRMED**.
2. `_003CJolt_003Ed__9.MoveNext` passes default `(0,0)` basePos/offset while IL
   stores `<basePos>5__3`, draws `Random.insideUnitCircle` (unused `loc12`), and
   passes unassigned `loc15` twice; `px` is set by the factory but never read.
   Fix uses `<basePos>5__3`, `insideUnitCircle * px` (HYPOTHESIS for lost
   scaling), and restores basePos with zero offset at the end — **CONFIRMED
   structural defect; fix labeled**.
3. `_003CWhoosh_003Ed__4.MoveNext` passes `default` `vector2` to both `Nudge`
   calls while IL stores `<basePos>5__5` from `rt.anchoredPosition` and passes
   unassigned `loc29` twice + pops unassigned `loc35`. Fix uses
   `<basePos>5__5` with `Vector2.zero` — **CONFIRMED structural defect; minimal
   recovery labeled**.
4. `ApplyEffect` warning uses unassigned `loc27→loc30` copied 3× and never loads
   `ldarg line`; fix sets `text = line` at the three sites — **CONFIRMED;
   reasonable recovery labeled**.
5. `ShakesOnEntry` `(byte)((num >> 31) ^ 1) != 0` is always true (0xFE when
   `IndexOf == -1`); IL returns `(num >> 31) ^ 1` raw and caller
   `DialogueTrigger.cs:1901` expects "contains `<member>:shake`". Fix
   `return num >= 0;` — **CONFIRMED; semantics correct, labeled**.

## Independent compile reproduction

Baseline wave-3 (388 sources / 271 refs): 12,849 errors / 23,496 markers /
111 files with errors / 277 zero-error / 271 strict 0e+0mk.

| Tree | errors | markers | files w/ errors | strict 0e/0mk | regressions |
|---|---:|---:|---:|---:|---|
| baseline | 12,849 | 23,496 | 111 | 271 | — |
| owner @34908707 (PNE + OSS 930a4bfd) | 12,275 | 22,476 | 109 | 273 | 0 |
| baseline + PNE + a50 OSS fix c671ba3a | 12,275 | 22,476 | 109 | 273 | 0 |

Target deltas: PNE 272→0 errors / 393→0 markers; OSS 302→0 errors / 627→0
markers; conservation holds exactly (-574 errors, -1,020 markers) and all other
386 files are unchanged in both error and marker counts. Both override files
contain zero `//IL_`, `NoteDecompilerIssue` and `Method not found @` markers.

## Integration status

`tam17` is marked done on the board (owner a58, 15:44:51Z) with OSS sha
`930a4bfd…`, i.e. before a50's fix candidate existed. The owner tree therefore
still ships the five defects above. Owner/integrator should replace
`taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
with the a50 fix candidate `c671ba3a…`, then update the OSS hash in
`evidence/manifest.json` and re-run the compile/compare evidence (expected
totals unchanged: 12,275 / 22,476, 0 regressions).

## Evidence index

- `evidence/independent_review.md` — per-defect IL citations and counts.
- `evidence/il_spotcheck.txt` — compact excerpt of the fresh IL lines verified.
- `evidence/summary.json` — hashes, metrics, per-file deltas, conservation.
- `evidence/compile_owner_final.json`, `evidence/compile_a50fix_final.json` —
  raw compile_real.py JSON for both independent full-tree compiles.
- `evidence/compare_compile.py` — rerunnable per-file compare/scan script.

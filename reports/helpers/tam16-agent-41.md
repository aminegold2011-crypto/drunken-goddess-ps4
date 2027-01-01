# tam16 — helper agent-41: CommandExecutor.cs IL-loss audit & independent verification inputs

## Summary

Slice: **independent IL-loss / Roslyn-error audit + verification inputs for
`Reception/Controllers/CommandExecutor.cs`** (tam16 cluster B, wave-3 Taming
recompile). Owner a10 claimed CE but was unreachable; a52 covered the
cross-file audit/verifier, and no other helper produced CE override work on
origin at the time of this report.

I reproduced the canonical 388-source wave-3 baseline compile from the harness
copied off agent-59 (`C:\taming`) **exactly** (388 sources / 271 refs / 12849
errors / 111 files with errors / 277 zero-error files; CE = 422 errors / 1476
markers; MT = 420 / 639; MDP = 403 / 717), generated an independent IL dump of
`Reception.Controllers.CommandExecutor` from the recovered
`GameAssemblies/Assembly-CSharp.dll` with ILSpy 11.3.0.10298, and built a
deterministic audit (`tools/ce_audit.py`) producing machine-readable evidence.

**Verdict: no clean 0-error/0-marker full-file CE override is claimed by
agent-41.** CE is not cleanly recoverable from recovered IL alone: 198 of 450
parsed C# methods are touched (422 Roslyn errors, 234 hard Cpp2IL IL-loss notes
whose native targets do not exist in any artifact on the fleet, 176
method-not-found notes of which only the 102 iterator-Reset calls are exact).
This is a transparent, reproducible evidence-backed blocker plus the
method/address ledger an owner needs to reconstruct CE. The audit numbers were
independently cross-checked against helper agent-52's separate audit
(`origin/agent-52/help-tam16`) and match.

## Findings

### Baseline reproduction (exact)

Command (from `C:\dgps4-a41`):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 `
  --log C:\dgps4-a41\work\tam16\baseline.log --json C:\dgps4-a41\work\tam16\baseline.json
```

Observed baseline JSON totals: `sources=388`, `refs=271`, `errors=12849`,
`files_with_errors=111`, `files_zero_error_zero_markers=271`.
CE line: `422 errors`, `1476 markers` (`//IL_` 890 + `NoteDecompilerIssue` 410
+ `Method not found @` 176), hard markers 0.
A fresh reconstruction of the tree from raw388 + parse_fixtures + tam02/09/10/11/12/13
overrides (`work\tam16\make_canon.py`) matched `C:\taming\baseline_wave3`
byte-for-byte: 388 files, **0 differing files**.

### raw388 vs baseline delta (important for CE)

`C:\taming\baseline_wave3\Reception\Controllers\CommandExecutor.cs`
(`527872 B`, 18671 lines, sha256
`6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d`) is **not**
identical to raw388 (`528530 B`, 18678 lines, sha256
`138680243cb1a96b60ce116cdc4eeb8d2abaf5c90cff8f5e97b32914af451a7e`):
4 diff hunks are tam12's partial CE fix for the two
`<StartOutfitChangeFlow>b__2/b__3` lambdas (`onOutfitChange(); onFinish();` +
IL-evidence comments). That removed 4 `NoteDecompilerIssue` calls and 2
`/*Error: End of method reached without returning.*/;` hard markers
(raw388 markers 1480 → baseline 1476; hard 2 → 0).

### Error / marker / method breakdown (baseline CE)

- Error codes (422): `CS0030` 227, `CS0019` 131, `CS0266` 21, `CS0104` 14,
  `CS1061` 13, `CS0023` 8, `CS0122` 5, `CS1510` 3.
- Active `NoteDecompilerIssue` calls (410): unmanaged memory load 181,
  method-not-found 176, unknown call target 30, not-implemented instruction 9,
  indirect jump 7, invalid instruction 4, indirect call 2, invalid numeric 1.
- Parsed C# methods 450: clean 252, touched 198 =
  `il_loss_plus_errors` 70 (273 err / 198 hard NDI / 542 `//IL_`),
  `errors_without_hard_ndi` 47 (149 err / 0 hard NDI / 336 `//IL_`),
  `il_loss_hard_markers_only` 23 (0 err / 36 hard NDI / 5 `//IL_`),
  `mnf_or_il_comments_only` 58 (51 Reset stubs + 7 method-not-found-only, 103 NDI / 0 err).
- Worst error methods: `GetRefusalWarningTokens` 36 (L13163–13453, CS0030×32
  CS0019×4, 0 hard NDI), `ExecuteOrder` 27 (L11371–11947, 22 hard NDI),
  `ExecuteTouch` 19 (L14272–14528, 13 hard NDI), `ApplyAutoRedressTurn` 16
  (L10688–11038, 1 hard NDI), MovNext states 13/10/8/7 etc.

### IL dump (`ilspycmd -il -t Reception.Controllers.CommandExecutor`)

Command: `& C:\taming\ilspycmd\ilspycmd.cmd -il -t Reception.Controllers.CommandExecutor C:\taming\GameAssemblies\Assembly-CSharp.dll > C:\dgps4-a41\work\tam16\ce.il`
Result: 2,064,316 B, sha256
`5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac`, 63,335
lines, 569 `.method` declarations, 583 `NoteDecompilerIssue(string)` calls:
unmanaged memory load 179, method-not-found 177, warning non-empty stack 113,
warning this-local-not-found 57, unknown call target 30, indirect jump 9,
not-implemented instruction 9, indirect call 4, invalid instruction 4, invalid
numeric 1. IL counts exceed C# (583 vs 410) because every compiler-generated
iterator `Reset` body has 2 live-path notes + 2 warning notes in the unreachable
tail after `ret`, and some notes exist only in the IL dump.

### `IEnumerator.Reset` exact resolution (51 methods / 102 calls)

All 51 explicit C# `void IEnumerator.Reset()` methods carry two
`Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");` stubs.
IL dump confirms all 51 IL bodies contain exactly: 2 live-path
`Method not found @18032C750` notes, `newobj System.NotSupportedException::.ctor()`,
store, load, `throw` (plus 2 unreachable-tail warning notes). Clean exact form:
`throw new NotSupportedException();` — precedent: 47 raw388 files resolved this
address in `baseline_wave3`. Removing those stubs deletes 102 MNF strings + 102
NDI calls (204 of 1476 markers) with no semantic guesswork; the rest of the file
still fails compile (422 errors), so no partial file is delivered as an
override.

### Method-not-found address fan-out (15 unique addresses, 176 calls)

All 15 IL/cs address counts agree (e.g. `18032C750` ×102, `1804332D0` ×12,
`180427E70` ×10, `1803EDE40` ×7, `18041E250` ×7, `18032B9C0` ×7, `18032C370` ×7,
`180482B60` ×6, `180552BE0` ×2, `18101C140` ×1...). Cross-file fan-out measured
across raw388 vs baseline_wave3: 12 addresses besides Reset have ≥1 resolved
precedent file (69 calls); only `180433BF0` ×3 and `1804333E0` ×2 (CE-only) have
no resolved precedent anywhere in the 388-source tree. `address_resolution.json`
records for each address: CE call sites with context, resolved-file delta hunks
(e.g. `1804332D0` removed in `Reception/UI/CommandBox.cs`; `180482B60` replaced
with `PlayerActionSequencer.Instance.SetBusy(busy: true)` in
`Reception/UI/FirstVisitGuideUI.cs`), and comment precedents (`1803EDE40` →
`Mathf.RoundToInt(float)` HYPOTHESIS in `LockerMiniGame/MazePath.cs` and
`ActionOrderManager.cs`). All precedents are peer inference, not original source.
The 44 unique `[1829A...]` unmanaged-load hex addresses (181 calls) are native
metadata/field offsets; no native `GameAssembly.dll` / il2cpp binary exists on
the fleet to resolve them.

## Changes

On branch `agent-41/help-tam16` (helper delivery; no override file under
`Assets/Scripts/Assembly-CSharp/`):

- `taming/tam16/helpers/agent-41/tools/ce_audit.py` — deterministic audit tool:
  parses baseline compile log/JSON, parses 450 C# methods, classifies every NDI
  call, buckets methods, measures MNF address fan-out and resolved deltas vs
  raw388, parses the IL dump (methods, notes, Reset verification), emits all
  evidence files + verdict Markdown.
- `taming/tam16/helpers/agent-41/evidence/commandexecutor_audit.json` (132 KB)
- `taming/tam16/helpers/agent-41/evidence/commandexecutor_audit.md` (7 KB)
- `taming/tam16/helpers/agent-41/evidence/commandexecutor_method_map.tsv` (450 rows)
- `taming/tam16/helpers/agent-41/evidence/commandexecutor_ndi_sites.tsv` (410 rows)
- `taming/tam16/helpers/agent-41/evidence/address_resolution.json` (120 KB)
- `taming/tam16/helpers/agent-41/README.md` — reproduction commands and summary.
- `reports/helpers/tam16-agent-41.md` — this report.

## Verification

- Fresh baseline compile via `compile_real.py` (Roslyn csc
  `10.0.405\Roslyn\bincore\csc.dll`, refs `C:\taming\unityrefs\refs2` + real
  `System.Runtime.CompilerServices.Unsafe.dll`): 388 sources, 271 refs, 12849
  errors, 111 files with errors; CE 422 errors / 1476 markers — exact match to
  agent-52's `BASELINE_REPRO.md`.
- Tree reconstruction check: `python work\tam16\make_canon.py` → 283 override
  files applied (fixture 4, tam02 2, tam12 251, tam13 26), 388 files, 0 differing
  vs `C:\taming\baseline_wave3`.
- IL dump generated from recovered `Assembly-CSharp.dll`; sha256
  `5f782c9b…` matches agent-52's recorded IL dump hash exactly (independent
  regeneration).
- Audit rerun is deterministic (`python taming\tam16\helpers\agent-41\tools\ce_audit.py --baseline C:\taming\baseline_wave3 --raw C:\taming\raw388 --log C:\dgps4-a41\work\tam16\baseline.log --compile-json C:\dgps4-a41\work\tam16\baseline.json --il C:\dgps4-a41\work\tam16\ce.il --out-dir taming\tam16\helpers\agent-41\evidence`);
  outputs: errors 422, markers 1476, methods 450, touched 198, NDI 410, Reset
  C# 51, IL methods 569, IL notes 583, IL Reset verified 51/51.
- Cross-check vs agent-52 (`origin/agent-52/help-tam16`): identical CE
  baseline sha256, error/marker counts, raw388→baseline delta, IL note
  category totals and Reset finding.
- No tokens/keys, no original game binaries/media, no iOS-port artifacts in the
  committed changes.

## Handoff / Next steps

1. **Owner a10 / successor CE reconstructor:** use
   `evidence/commandexecutor_method_map.tsv` (which methods to fix, ranked by
   errors/hard NDI) + `evidence/commandexecutor_ndi_sites.tsv` (every active
   note with line/category) + `evidence/address_resolution.json` (resolved
   precedents/delta hunks/call-site contexts). Start with the 51 Reset stubs
   (exact, removes 204 markers), then MNF addresses with precedents, then the
   70 `il_loss_plus_errors` methods (273 errors + 198 hard notes) where semantic
   HYPOTHESIS reconstruction is required. Every override must label inferred
   logic `// HYPOTHESIS:` (precedent: taming13 / tam12) and must not contain the
   active marker strings `//IL_`, `NoteDecompilerIssue`, `Method not found @`.
2. **Hard blocker:** the 234 hard notes need a real native source
   (`GameAssembly.dll` / il2cpp binary / original IL2CPP metadata) to resolve
   lost unmanaged loads (`[1829A...]`) and indirect targets; none exists on the
   fleet. Do not mark CE as clean until that is addressed or each method is
   reconstructed against original game behavior/source with explicit evidence.
3. **MT/MDP helpers (a45/a1, a36/a23):** no override branches were on origin
   during this report; when pushed, verify independently with
   `taming/tam16/helpers/agent-52/tools/verify_override.py` (single-file
   replacement into a copy of the canonical tree, 0 errors / 0 markers /
   0 regressions / sha256). I can run that verification on request.
4. Board `tam16` remains **partial** for CE: audit/blocker + verification
   inputs delivered, no CE override.

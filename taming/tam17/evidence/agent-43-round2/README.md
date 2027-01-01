# tam17 helper round 2 — agent-43 independent verification of owner delivery

Owner delivery audited: `origin/agent-58/tam17` @ `3490870` (claim `claims/tam17`
@ `6dd51e1`, 90%, in_progress). TASK.md round 2: verify/review the owner's final
tam17 delivery (clean PNE + OSS overrides, AR/ER blockers) before `helper-done`.

Branch: `agent-43/help-tam17` (round 1 @ `12868fa0`).

## What was done independently (not reused from owner outputs)

1. Fresh harness on this RDP (`C:\taming`, copied from agent-42 after RDP
   restore; recovered DLL `Assembly-CSharp.dll` sha256
   `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`).
2. Rebuilt `tree_baseline` (= `C:\taming\baseline_wave3`, 388 `.cs`) and
   `tree_final` (baseline + owner PNE `b500a63d...` 21,112 B and OSS
   `930a4bfd...` 76,762 B) in `work\tam17_r2`.
3. Ran `C:\taming\tools\compile_real.py` from cwd `C:\taming` with absolute
   `--src` on both trees (Roslyn `csc.dll` SDK 10.0.405, dotnet host 11.0.101,
   271 refs, 388 sources).
4. Diffed my compile JSONs against owner's `evidence/baseline_compile.json`
   and `evidence/final_compile.json` (summaries, per-file error dicts, per-file
   marker dicts, per-code dicts).
5. Audited owner `evidence/manifest.json` against the git-exported owner tree
   (sha256 + bytes of all 39 entries, coverage).
6. Scanned delivered overrides for markers, HYPOTHESIS comments, placeholder
   tokens and runtime-invalid constructs; dumped fresh IL for
   `WRMY.Opening.PlayerNameEntry` and `WRMY.Lobby.OpeningStageScript` with
   `ilspycmd 11.3.0.10298` and reviewed both overrides against it.
7. Built a file-based .NET runtime repro from verbatim delivered OSS excerpts
   (`runtime_repro/`) and executed it (delivered vs typed-cast-only vs full
   fix).
8. Built a reviewed OSS patch (`oss_typed_fix.patch`) and compiled it in
   `tree_final_fix` (full 388-source tree) to prove it stays 0/0.

## Results at a glance

### Owner claims reproduced exactly (`r2_verification.json`)

| check | result |
|---|---|
| my baseline compile vs owner `baseline_compile.json` | equal (summary, per-file errors, per-file markers, per-code) |
| my final compile vs owner `final_compile.json` | equal (summary, per-file errors, per-file markers, per-code) |
| baseline | 12,849 err / 111 files / 277 zero-err / 271 strict / 23,496 markers |
| final (PNE+OSS) | 12,275 err / 109 files / 279 zero-err / 273 strict / 22,476 markers |
| deltas | PNE 272/393→0/0; OSS 302/627→0/0; sum -574 err / -1,020 mk = tree delta |
| regressions in other 386 files | 0 errors, 0 markers; 0 unmapped keys |
| manifest | 39 entries, 0 sha256/byte mismatches, 0 missing; 37 evidence files 853,275 B + 2 overrides 97,874 B = 951,149 B |
| override hashes | PNE `b500a63d...` 21,112 B; OSS `930a4bfd...` 76,762 B (OSS byte-identical to `agent-42/help-tam17`) |
| markers | PNE 0/0/0 (`//IL_`, `NoteDecompilerIssue`, `Method not found @`); OSS 0/0/0 |
| final compile log mentions of both files | 0 (no errors, no warnings) |
| AR/ER overrides present | none (no `ArinRequest.cs`/`ExpressionResolver.cs` under overrides) |
| baseline AR/ER hashes | `1f58c3e7...` 224,111 B / `3f6e91ed...` 118,755 B (unchanged from round 1) |

### Independent review findings (see `review_findings.md`)

Owner's compile/marker/hash claims are **true** but cover only compile-time
properties. Reviewing the delivered OSS override against IL and executing its
load path found **3 runtime-behaviour defects** that pass the compile gate:

- **F1 (fatal on primary path):** 8 `(Dictionary<object, object>)(object)...` /
  `(List<object>)(object)...` casts compile but throw `InvalidCastException` at
  runtime. Reproduced with verbatim delivered excerpts: `ShakesOnEntry` and
  `Load`/`LoadStageFile`/`LoadColumns`/`MakeRow` all throw on real CSV input.
- **F2 (dialogue row indexing):** `LoadColumns` builds keys from stale local
  `num2`, so 3 data rows produce keys `[0,1]` count 2 (row 1 overwritten); the
  fallback path then misses/wrongly maps lines for `rows.TryGetValue(line.ToString())`.
- **F3 (visual/behaviour):** `Switch` guard `object obj = sway & on; if (obj == null) return;`
  never returns (boxed bool is never null); IL is a boolean `sway & on` test, so
  Sway starts even when `sway == false`.

PNE override passed IL spot-checks (MaxLengthByLanguage blob, Allowed ranges
including the wrapped Hangul test, key codes 13/271, `lineSpacing = 1.3f`,
`ui.name.*` keys, onSubmit hypothesis) and has no comparable runtime-invalid
constructs; its inferred visuals are labelled HYPOTHESIS.

`oss_typed_fix.patch` (116 diff lines) fixes F1+F2+F3; the patched file
(80,063 B, sha256 `c5470601...`) compiles identically in the full 388-source
tree (12,275/109/279/273; per-file/per-code dicts equal to final; OSS 0 err /
0 markers) and the runtime repro passes.

## Verdict

- Compile/marker/hash/manifest delivery: **VERIFIED** (exact reproduction).
- PNE override review: **PASS on IL spot-checks**; HYPOTHESIS visual/layout
  values remain as documented.
- OSS override review: **FAIL (runtime)** as delivered (`930a4bfd...`); needs
  the reviewed patch or equivalent changes plus a host/runtime playthrough
  before being treated as behaviourally verified. Compile-clean is not runtime-correct.
- AR/ER blockers: unchanged, still BLOCKED (round 1 audit stands).

## Files

- `r2_verification.json` — my compile/manifest/override/owner-diff checks.
- `review_findings.md` — detailed findings, IL references, reproduction and patch.
- `oss_typed_fix.patch` — reviewed OSS patch (F1+F2+F3).
- `compile_fixed_candidate.json` — patched candidate hash + full-tree compile proof.
- `runtime_repro/` — generator, three single-file .NET repro programs, output.

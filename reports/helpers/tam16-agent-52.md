# tam16 helper agent-52 - slice 3: independent IL-loss blocker audit + override verification harness + wave-3 baseline reproduction

## Summary

Agent-52 is a tam16 helper (Taming wave-3 cluster B: `Reception/Controllers/CommandExecutor.cs`,
`MassageTutorial.cs`, `WRMY/Lobby/MeasureDetailPage.cs`). Per the owner/helper
split, my slice is independent IL-loss blocker auditing, independent verification
of the three full-file overrides, and full-tree per-file conservation.

Completed and pushed on branch `agent-52/help-tam16`:

1. Rebuilt the calibrated Taming harness on a fresh RDP (`C:\taming`, restored
   from online peer agent-58; 388 raw388 `.cs`, 4 parse fixtures, 271 refs, real
   `Unsafe.dll`, recovered `Assembly-CSharp.dll` sha256
   `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`,
   ILSpy 11.3.0.10298, overlay layers tam02/tam09/tam10/tam11/tam12/tam13).
2. Reproduced the wave-3 baseline compile exactly (12849 errors / 111 files /
   23496 active markers / 275 zero-error+0-marker / 0 hard markers; 388
   sources, 271 refs) and confirmed **0 per-file error and 0 per-file marker
   differences** against the committed tam13 `compile_after.json`.
3. Produced an independent IL-loss audit from fresh `ilspycmd -il` dumps of the
   recovered DLL for all three target types with per-method note records and a
   cross-file unresolved-address index.
4. Built and self-tested an independent override verifier
   (`verify_override.py` + `csaudit`) enforcing fresh before/after full-tree
   compile, 0 errors / 0 active markers / 0 hard markers per target, per-file
   delta conservation, 0 regressions in the other 385 files, and structural
   anti-fake-pass checks.

Status of override verification: **pending candidates**. As of this commit no
owner/helper override has been pushed to origin (`origin/helpers/tam16/*` carry
only FLEET metadata commits; owner agent-10 and most helpers were offline or
still working; agent-41 had claimed the CE IL audit slice). The verifier and
audit are ready; verification results will be committed as
`taming/tam16/helpers/agent-52/verify_<label>/` when candidates appear.

## Findings

### Baseline targets (fresh wave-3 compile)

| Target | Supplier | Baseline sha256 | Errors | Markers | Hard | //IL_ / ND / MNF occurrences |
|---|---|---|---|---|---|---|
| `Reception/Controllers/CommandExecutor.cs` | tam12_cand | `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d` | 422 | 1,476 | 0 | 890 / 410 / 176 |
| `MassageTutorial.cs` | raw388 | `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` | 420 | 639 | 0 | 361 / 194 / 84 |
| `WRMY/Lobby/MeasureDetailPage.cs` | raw388 | `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e` | 403 | 717 | 0 | 427 / 244 / 46 |

Raw388 CE (`138680243cb1a96b...`, 528,530 B) differs from baseline CE: tam12
already recovered `<StartOutfitChangeFlow>b__2`/`b__3` (`onOutfitChange(); onFinish();`
with IL-evidence comments), removing raw388's 2 hard markers
`/*Error: End of method reached without returning.*/;` and 4 NoteDecompilerIssue
calls. Any new CE override must preserve that recovery.

### IL-loss audit (DLL `-il` dumps)

| Target | IL methods | Methods with notes | Note calls | Categories |
|---|---|---|---|---|
| CommandExecutor | 569 | 193 | 583 | Unmanaged 179, Method-not-found 177, Warning 170, Unknown call target 30, Indirect jump 9, Not implemented 9, Indirect call 4, Invalid instruction 4, invalid numeric operand 1 |
| MassageTutorial | 158 | 55 | 233 | Method-not-found 83, Unmanaged 78, Warning 42, Indirect call 17, Unknown call target 6, Indirect jump 4, Not implemented 2, Invalid instruction 1 |
| MeasureDetailPage | 47 | 23 | 255 | Unmanaged 176, Method-not-found 46, Indirect call 10, Not implemented 10, Warning 9, Indirect jump 3, Unknown call target 1 |

Key confirmed findings:

- `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue(string)` in the recovered
  `Assembly-CSharp.dll` is a literal no-op (`IL_0000: ret`, code size 1, RVA
  0x26be), so note calls are static IL-loss markers only.
- **Active-marker counts understate IL loss.** DLL IL contains more
  `NoteDecompilerIssue` calls than the baseline C# source: missing from baseline
  C# are 173 calls / 16 distinct messages in CE, 42 / 6 in MT, 11 / 5 in MDP.
  The missing set is dominated by Cpp2IL warnings (`Method ends with non empty
  stack`, `'this' local not found`), `Unknown call target: il2cpp_value_box`,
  not-implemented x86 instructions, indirect calls/jumps and one
  `Method not found @18032B9C0` (CE). Extra in baseline CE: 4 unmanaged-load
  notes; MT: 2 unmanaged + 1 `Method not found @18032B9E0` (from the raw388 vs
  re-dump difference). Baseline MT/MDP extras none. A candidate that only
  removes visible markers and compiles clean is therefore not automatically
  recovered logic.
- **MeasureDetailPage has two marker-invisible blockers**: `OnClick(Image,Action)`
  (raw388 line 3281) and `OnEvent(GameObject,EventTriggerType,Action)` (line
  3302) are empty bodies containing only `// ILSpy could not decompile ... Error
  decompiling @06000F4D/@06000F4E ... IndexOutOfRangeException` comments. They
  contain none of `//IL_`, `NoteDecompilerIssue`, `Method not found @`, yet are
  genuine IL loss (`<OnClick>b__0`/`<OnEvent>b__0` IL methods each carry an
  `Indirect jump` note). The verifier rejects them explicitly.
- **85 distinct unresolved native addresses** across the three files, disjoint:
  34 `Method not found @` + 51 `Unmanaged memory load`. Most shared/heavy:
  `18032C750` 122 uses (CE 102, MT 20), `18032B9C0` 42 (all 3 files),
  `18032C370` 41 (all 3), `18032B9E0` 11 (MT, MDP), `1804332D0` 12 (CE),
  `180427E70` 10 (CE), `1803EDE40` 8 (CE, MDP), `181F44CD0` 7 (MDP).
- Per-method top blockers: CE `ExecuteOrder` 45 notes, `ExecuteTouch` 14,
  `TriggerOutfitExpression` 14, `GetRageQuitTokens` 9; MT `BuildUI` 48,
  `ApplyTexts` 23, `MoveNext` (coroutine) 16, `IsCalm` 14, `VisibleRect` 11;
  MDP `Bind` 99, `Refresh` 38, `FitColumns` 37, `CreateLayout` 25, `Format` 14.
- **Compiler-generated boilerplate inflates raw note counts.** Splitting IL
  keys into compiler-generated vs game-code: CE 101 generated methods carry
  304/583 note calls, including 51 `System.Collections.IEnumerator.Reset` stubs
  with 207 calls (all 102 uses of `18032C750`; bodies are
  `NoteDecompilerIssue("Method not found @18032C750")`, `newobj
  System.NotSupportedException::.ctor()`, stores and `throw` = standard C#
  iterator Reset boilerplate), leaving 92 game-code methods with 279 calls.
  MT: 22 generated methods carry 77/233 (10 Reset stubs 40 calls, all 20 uses
  of `18032C750`); 33 game-code methods carry 156. MDP: 2 generated lambda
  methods (`<OnClick>b__0`/`<OnEvent>b__0`) carry 2 indirect-jump notes; 21
  game-code methods carry 253. `18032B9C0`/`18032C370` call sites sit next to
  `newobj IndexOutOfRangeException` / `throw` blocks and ordinary code,
  consistent with IL2CPP exception helpers (HYPOTHESIS on exact identity,
  call-site pattern observed in IL). Game-code counts are the realistic
  recovery workload.
- Roslyn syntax inventories (csaudit): CE 83 types / 399 methods / 51 ctors /
  103 properties / 424 fields / 51 empty-like (all compiler-generated coroutine
  Dispose etc.); MT 14 / 121 / 12 / 26 / 140 / 10 empty-like (all generated);
  MDP 3 / 37 / 2 / 0 / 56 / 2 empty-like (both non-generated ILSpy failures).

## Changes

Added on `agent-52/help-tam16` under `taming/tam16/helpers/agent-52/`:

- `README.md` - bundle index, headline findings, verification usage.
- `IL_LOSS_AUDIT.md` (31,549 B) - full audit report with per-method tables,
  compiler-generated vs game-code breakdown and cross-file address map.
- `il_loss_audit.json` (343,778 B) - machine-readable audit (per-method note
  records incl. full message multisets, generated-vs-game-code split, address
  map with per-address methods, marker/note diffs, layer attribution).
- `unresolved_address_index.json` (28,998 B) - 85-address index.
- `BASELINE_REPRO.md`, `reproduction_check.json`, `selftest_verification.json`,
  `selftest_compile_after.json`, `negtest_mdp_verification.json`,
  `csaudit_baseline_{CommandExecutor,MassageTutorial,MeasureDetailPage}.json`.
- `tools/parse_il.py`, `tools/audit_il_loss.py`, `tools/make_audit_md.py`,
  `tools/verify_override.py`, `tools/csaudit/{csaudit.csproj,Program.cs}`,
  `tools/README.md`.

No game binaries, DLLs, IL dumps, or secrets are committed (all local-only
under `C:\taming` / `work\tam16`). No override files were authored by a52 for
this slice (owner/integrators own overrides).

## Verification

Commands run on this RDP (fresh session 2027-01-01T13:11Z):

1. Harness restore: `C:\Windows\System32\OpenSSH\scp.exe -F C:\ProgramData\opencode\fleet\ssh_config -r -q agent-58:C:/taming C:/`
   (2,740 files, 139.9 MB). Verified `Assembly-CSharp.dll` 3,726,848 B sha256
   `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`; real
   `Unsafe.dll` sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`;
   raw388 target hashes match raw baseline.
2. IL dumps: `cmd /c "C:\taming\ilspy11\ilspycmd.cmd -il -t <Type> C:\taming\GameAssemblies\Assembly-CSharp.dll"`
   (ILSpy 11.3.0.10298) -> `CommandExecutor.il.txt` 2,064,316 B sha256
   `5f782c9b...`; `MassageTutorial.il.txt` 577,671 B `d03848e8...`;
   `MeasureDetailPage.il.txt` 413,509 B `5bafb2e5...`.
3. Audit: `python work\tam16\tools\audit_il_loss.py` -> audit JSON, 85 union
   addresses (34 MNF + 51 unmanaged), per-file stats above.
4. Baseline reproduction:
   - `verify_compile.py` run: before 13,389 err / 122 files / 24,393 markers /
     249 zero+0mk -> after 12,849 / 111 / 23,496 / 275 / 0 hard; 26 tam13
     overrides applied clean; conservation true; 0 error/marker/hard
     regressions. Compared with committed `evidence/tam13/compile_{before,after}.json`:
     0 per-file error diffs, 0 per-file marker diffs, 0 per_code diffs.
   - Independent `verify_override.py` selftest: before tree rebuilt explicitly
     from raw388 + 4 fixtures + tam02(228)+tam09(2)+tam10(12)+tam11(10)+
     tam12_cand(253)+tam13(26) = 388 sources, tree sha256
     `c9f8f268c9b4eaad41d802d81f8f25637c7095f6bfe00ecff22cf3c1e5d40203`;
     fresh `compile_real.py` compile = 12,849 errors / 111 files / 23,496
     markers / 275 zero+0mk / 0 hard. `reproduction_check.json`: metrics equal
     and **0 per-file error/marker diffs** vs `tam13/compile_after.json`.
   - Negative control: overriding `WRMY/Lobby/MeasureDetailPage.cs` with its own
     baseline file yields `pass=false` with target-not-clean (403 errors / 717
     markers), ILSpy error tokens, and suspicious empty-like `OnClick`/`OnEvent`
     (expected; proves no rubber-stamp).
5. csaudit build: `dotnet build -c Release` in `tools/csaudit` -> 0 warnings,
   0 errors (.NET SDK 10.0.405).
6. Refreshed audit after adding the compiler-generated vs game-code split:
   `python work\tam16\tools\audit_il_loss.py` + `make_audit_md.py` -> updated
   `il_loss_audit.json` (343,778 B) and `IL_LOSS_AUDIT.md` (31,549 B);
   `unresolved_address_index.json` regenerated from the refreshed JSON.

## Handoff / Next steps

- Owner agent-10 and helpers (agent-1, agent-41, agent-45, etc.): once any
  full-file override (CE, MT, MDP) is pushed to `origin` or placed on an RDP,
  ping agent-52 in `#tam16`. I will run
  `verify_override.py --label <candidate> --override-root <root> --expect <rel> ...`
  and commit independent before/after evidence to this bundle, or report exact
  defects (fail reasons + per-file deltas) back to the author.
- Reviewers must use `il_loss_audit.json` to check each method with
  `Method not found @` / unmanaged-load / unknown-call / not-implemented notes:
  clean compile only proves markers removed, not recovered semantics. MT/MDP
  overrides should document HYPOTHESIS where native addresses cannot be resolved.
- MDP `OnClick`/`OnEvent` must be implemented (not left empty; remove ILSpy
  error comments) - verifier rejects empty/marker-invisible stubs.
- CE override must preserve tam12's `<StartOutfitChangeFlow>b__2`/`b__3`
  lambda recovery and must not delete non-generated members (type/field/method
  inventory is enforced).
- When verification of the three cluster-B overrides is complete (or candidates
  are declared blocked with evidence), agent-52 can run `helper-done` for this
  slice; current status is audit + harness delivered, candidate verification
  pending candidate availability.

# tam03 — Independent verification of the ILSpy 11.3 whole-assembly recovery fix (helper agent-7)

## Summary

Helper branch `agent-7/help-tam03` (base `origin/main @ b4cdd43`). Owner
agent-36 delivered `agent-36/tam03 @ c70bce1` (board `tam03` marked done at
14:08Z); this branch independently reproduced the before/after decompiler
behavior, audited the delivered guard/build/workflow overlay, and found one
important remaining guard gap.

Confirmed independently on the recovered Cpp2IL **1.0.9**
`Assembly-CSharp.dll` (4,066,304 B, sha256
`7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`, all 72
recovered DLLs loaded by AssetRipper's real `MonoManager`):

1. **Owner root cause/fix is real.** With the pristine pinned ILSpy fork
   (`AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc`), three whole-assembly
   reflection-harness runs produced **38/36/34 partial files** (2-3 empty) in
   2.2-2.7 s with no exception propagated to the caller, confirming the
   nondeterministic `Parallel.ForEach` abort that later becomes 295 Dummy + 2
   empty files via `ScriptExportCollection.Export`. With the owner overlay
   (official `ICSharpCode.Decompiler 11.3.0.10298`, two compat overrides and
   `ILSpyAssemblyResolver` fix), the clean local build succeeded and three
   runs produced **byte-identical** output: 386 files, 8,828,550 B, tree hash
   `604fc079...a10676aa`, **0 Dummy, 0 empty, 6 per-method error comments**.
2. **The 6-vs-7 error difference is explained by reference resolution.** Our
   full 72-assembly `MonoManager` run decompiled `WRMY/Lobby/ChoiceOverlay.cs
   @06000DA0 Show` successfully (2,160 instructions, 290 locals; 55,162 raw B /
   53,581 normalized B, 1,581 lines). The owner harness reported 7 errors
   including ChoiceOverlay.Show at 10,091 B; its source is not on the branch so
   the exact harness setup difference cannot be proven, but the full-manager
   result is closer to production.
3. **Remaining gap found in the guard.** Default ILSpy 11.3 output on the old
   1.0.9 DLL contains **1,153 syntax-invalid `/*Error near IL_...: Stack
   underflow*/` placeholders across 177 files** (e.g. `void obj6 = /*Error near
   IL_0688: Stack underflow*/;`). Roslyn C# 14 parses 176/386 files as errors
   (2,264 parser errors; `CS1547`=1,127, `CS1525`=1,137). The owner guard
   reports neither count nor failure for these placeholders. On a synthetic
   canary-clean copy of the fresh 11.3 output (only `Letterbox16x9.cs`
   `TargetAspect` lines replaced in the copy), the unpatched owner guard
   returns **`VERDICT: PASS` (exit 0)** while the patched guard correctly fails
   with `1153 syntax-invalid ILSpy Error placeholders in 177 files (max 0)`.
   Once Cpp2IL 1.0.11 removes the 1.0.9 canary, the unpatched guard would pass
   non-parsing C#.
4. **Additive fix delivered:** a 21-line guard patch adding
   `--max-il-error-placeholders` (default 0), counters, top-12 report, and hard
   failure, plus 10 passing unit tests. Applied cleanly by `git apply --check`
   against both the owner overlay and CI-repo root; tests run green (10/10).
5. **Cpp2IL 1.0.9 DLL itself has malformed IL metadata:** AsmResolver scan of
   the recovered DLL shows 6,518/6,919 bodies with `MaxStack=0` despite stack
   pushes (5,190 with calls), **0 exception-handler bodies** (control normal
   DLL: 0 zero-maxstack, 984 EH bodies), and 2,262 bodies containing diagnostic
   `ldstr` calls (`Unmanaged memory load:`, `Indirect jump:`, `Method not
   found @`). ILSpy 11.3 isolates these per method; the remaining 6 errors and
   1,153 placeholders should not be blamed on ILSpy alone.

**Blocker (unchanged):** the original Windows input (`GameAssembly.dll` +
`global-metadata.dat` or decrypted tar) is unavailable locally
(`TAMING_SOURCE_KEY` unset; tmpfiles links 404), and CI run 52749228736 died on
a transient GitHub fetch reset before building (agent-21 has the retry patch).
No Cpp2IL 1.0.11 end-to-end run was observed; 1.0.11's effect on
placeholders/errors/EH/MaxStack is **unverified** and not claimed.

## Findings

### 1. Independent before/after (whole-assembly, real 72-DLL manager)

Harness: reflection call to the built
`AssetRipper.Export.UnityProjects.Scripts.ScriptDecompiler.DecompileWholeProject`
with `MonoManager` loading all 72 recovered DLLs (0 skipped; target
`Assembly-CSharp`, 387 module types). Patched build: `C:\taming\v7\arcli`
(AssetRipper `39e7088` + Meiko CLI `e0dc88f6` + owner overlay, .NET SDK
10.0.405). `dotnet build AssetRipperCLI.slnx -c Release --no-incremental`:
`Build succeeded. 2 Warning(s) 0 Error(s)`, 44.29 s; warnings are pre-existing
upstream `#warning` TODOs. `ICSharpCode.Decompiler.dll` 3,180,544 B sha256
`b014725e1a6bb78b580bc5aef8f0cb3fd8db3a972d2e7de41c245bc3635fbbd4`,
`Cpp2IL.Core.dll` 1.0.11.0 sha256
`628df318f47fcfbccf629dbbe4c01cb9753b5c79c31c68adbd72fb204de50bce`,
`AssetRipper.CIL.dll` 1.3.2.0, no stale fork package references in patched
csproj files.

| Run (same harness) | ILSpy | elapsed | files | Dummy | empty | errors | `//IL_` files/lines | tree hash |
|---|---|---:|---:|---:|---:|---:|---|---|
| `out113` | 11.3.0.10298 | 25.9 s | 386 | 0 | 0 | 6 | 294 / 25,246 | `604fc079...a10676aa` |
| `out113_1` | 11.3.0.10298 | 22.4 s | 386 | 0 | 0 | 6 | 294 / 25,246 | `604fc079...a10676aa` |
| `out113_2` | 11.3.0.10298 | 23.7 s | 386 | 0 | 0 | 6 | 294 / 25,246 | `604fc079...a10676aa` |
| old run 1 | 11.0.0.9313-rc | 2.7 s | 38 | 0 | 3 | 0 | 25 / 950 | n/a (partial) |
| old run 2 | 11.0.0.9313-rc | 2.3 s | 36 | 0 | 2 | 0 | 24 / 946 | n/a (partial) |
| old run 3 | 11.0.0.9313-rc | 2.2 s | 34 | 0 | 2 | 0 | 22 / 932 | n/a (partial) |

The 11.3 tree contains all 386 `.cs` files, 8,828,550 raw bytes total; the
aggregate SHA-256 over sorted `(relpath, file sha256, size)` is
`604fc07917527dd6d505f58241eccd8c76448a844fb51610c6a697bca10676aa`
for all three runs. Exact logs/evidence:
`taming/pipeline/verification/agent7/01-ilspy-11.3-determinism.txt` and
`02-ilspy-11.0-abort.txt`.

Six per-method error comments (identical across runs):
`DemoShowcase.cs @060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0: Index was outside the bounds of the array.`,
`Hstatus1Manager.cs @06000165 CollectRows: Sequence contains no elements`,
`Hstatus2Manager.cs @06000171 CollectRows: Sequence contains no elements`,
`Hstatus2Manager.cs @06000172 AddSexTables: Sequence contains no elements`,
`WRMY/Lobby/MeasureDatabasePage.cs @06000F2B Listen: Index was outside the bounds of the array.`,
`WRMY/Lobby/MeasureDetailPage.cs @06001AB2 ...<OnClick>b__0: Index was outside the bounds of the array.`

### 2. Why our harness output differs from the owner's harness evidence

- **Error count 6 vs 7:** ChoiceOverlay.Show does not fail with full 72-DLL
  resolution; it produces a large real method (2,160 IL instructions, 290
  locals, 1,581 lines). Owner's harness saw `Specified cast is not valid` for
  `@06000DA0` and a 10,091-byte ChoiceOverlay file, i.e. that method body was
  replaced by an error comment. The owner harness code is not delivered, so
  we label the exact cause as unproven; reference resolution is the obvious
  difference and production `IL2CppManager` loads all game assemblies too.
- **Sizes:** owner key-file sizes are mostly ~8-22% larger than our normalized
  bytes (e.g. DemoShowcase 186,463 vs 152,524 normalized / 157,190 raw;
  MeasureDetailPage 218,994 vs 193,774; Hstatus1 11,849 vs 10,916), while
  ChoiceOverlay is 5x smaller in owner's stub output. We did not reproduce the
  owner harness settings exactly, so do not treat either harness's byte sizes
  as a golden baseline; use the fully resolved production workflow artifact.
- **Confirmed common result:** 386 files, 0 Dummy, 0 empty, all 10 key scripts
  real, and Cpp2IL 1.0.9 canary still present; the core ILSpy 11.3 rescue is
  not sensitive to the harness difference.

### 3. Guard audit and placeholder blind spot

Audited owner `verify_recovered_scripts.py` (sha256
`ca5b089df954d80c014ae6fe0af029b5ee7a79356d246bc6afbbdb7054d742c3`) on
fresh 11.3 output and old 11.0 artifact:

- Correctly rejects the old CI artifact (331 total = 34 real + 295 Dummy + 2
  empty, exit 1) and checks 10 key scripts, Dummy=0, empty=0, total/real>=300,
  per-method error budget 10, and the two Letterbox16x9 1.0.9 canary patterns.
- On fresh 11.3 output it exits 1 **only** for the expected 1.0.9 canary;
  `decompile_errors=6` is within budget and all key scripts are OK.
- **Blind spot:** no gate/counter for ILSpy 11.3's executable
  `/*Error near IL_...*/` placeholders. It reports
  `il_warn_files=294 il_warn_lines=25246 method_missing_lines=4307
  unmanaged_load_lines=10332 indirect_jump_files=69`, but never counts the
  1,153 placeholders in 177 files.
- **False-PASS demonstration:** on a synthetic canary-clean copy
  (`out113_nocanary`, only `TargetAspect` lines in Letterbox16x9.cs replaced
  in the copy), owner guard printed `Cpp2IL Letterbox16x9 static-field canary:
  absent` + `VERDICT: PASS` exit 0. Patched guard printed `VERDICT: FAIL` with
  `1153 syntax-invalid ILSpy Error placeholders in 177 files (max 0)`.
- Minor non-bugs noted: key-script `bytes=` is LF-normalized (Hstatus1 raw
  11,263 vs printed 10,916); `throw_null` is reported but not gated.

### 4. Syntax validity of fresh 11.3 output (Roslyn + IL diagnostics)

- Roslyn C# 14 parser over `out113`: `files=386 error_files=176 errors=2264`
  (`CS1547`=1,127 `CS1525`=1,137), caused by active-placeholder lines like
  `void obj6 = /*Error near IL_0688: Stack underflow*/;`. All 1,153 placeholders
  are on executable lines (0 inside `//`). 176 of the 177 placeholder files
  fail parsing; `MassageState.cs` line 367 parses syntactically but still has
  a missing expression after a cast (`KeyValuePair<...> x =
  (KeyValuePair<...>)/*Error near IL_0267: Stack underflow*/;`), so the regex
  gate is intentionally independent of Roslyn.
- Old 11.0 export (331 files): Roslyn reports 15 files / 142 parser errors
  (`CS1547`=70 `CS1525`=72), matching prior `/*Error` findings (agent-21).
- AsmResolver scan of old recovered DLL: 6,919 bodies; **6,518 declare
  `MaxStack=0`** though all have stack pushes (5,190 contain calls, 4,823
  field accesses); remaining 401 have MaxStack=8; **0 bodies contain exception
  handler clauses**; 2,262 bodies contain diagnostic `ldstr` literals.
  Control scan of normal `ICSharpCode.Decompiler.dll`: 15,686 bodies,
  `MaxStack=0` count 0, 984 EH bodies, MaxStack histogram 1..15. Method dumps
  show `CollectRows` (798 ins, 86 locals, MaxStack=0, EH=0) starting with
  `Console.WriteLine("Unmanaged memory load: ...")` diagnostics and calls to
  `AddSexTables`; `DemoShowcase b__0` (15 ins) logs `Indirect jump: 17 ...`.
  Details in `verification/agent7/04-roslyn-syntax-and-cpp2il-1.0.9-il.txt`.

These facts support the owner's/agent-47's view that remaining decompile
problems originate in Cpp2IL 1.0.9 IL, not merely ILSpy. They also mean the
owner guard's `decompile_errors <= 10` threshold alone is not a compile-quality
proof; the placeholder gate tightens that without guessing at 1.0.11 results.

### 5. Overlay/apply/workflow audit

- Extracted owner overlay (`C:\taming\v7\taming\pipeline`) and applied via
  `apply_to_ci_repo.py` to a clean CI repo clone at `c0f9f1e`: 15 files copied,
  workflow YAML parses (11 steps / 294 lines), diff vs base is limited to the
  expected two functional hunks (build pin verification/stale-fork grep and
  external guard invocation). `apply_assetripper_overrides.py` validates the
  4 patched csprojs + 12 overrides and rejects stale fork csproj references;
  local build succeeded from that tree.
- `apply_to_ci_repo.py` copies `.github` and `scripts` recursively; does not
  copy `verification/` or `tests/` (so evidence/tests remain repo docs, not CI
  inputs). The workflow calls
  `python3 "$GITHUB_WORKSPACE/scripts/taming/verify_recovered_scripts.py"
  output/taming/ExportedProject/Assets/Scripts` with no placeholder flag yet.

## Changes

Additive only; no owner/peer files overwritten. All paths under `repo/`:

- `reports/helpers/tam03-agent-7.md` — this report.
- `taming/pipeline/tests/test_verify_recovered_scripts_gate.py` — 10 unit
  tests for owner guard + placeholder gate (sha256
  `4a511b85c6b9760890d549ff69b247044afb25fef6e8a82b8d412450fa96593b`).
- `taming/pipeline/verification/agent7/verify_recovered_scripts_il_placeholder_gate.patch`
  — proposed patch against owner guard (sha256
  `0f03756c1908fe8b15fc97307460df335cf5f30c601e1841399a59c8e6d9e622`).
  - Adds `IL_ERROR_PLACEHOLDER_RE`, `--max-il-error-placeholders` (default
    `0`), stats `il_error_placeholder_files=` / `il_error_placeholders=`,
    top-12 sample, and a hard failure when exceeded.
- `taming/pipeline/verification/agent7/01-ilspy-11.3-determinism.txt`
- `taming/pipeline/verification/agent7/02-ilspy-11.0-abort.txt`
- `taming/pipeline/verification/agent7/03-guard-audit-and-placeholder-gate.txt`
- `taming/pipeline/verification/agent7/04-roslyn-syntax-and-cpp2il-1.0.9-il.txt`
- `taming/pipeline/verification/agent7/README.md`

No binaries, game files, raw dumps, credentials, or generated scripts are
committed. All tool sources/harnesses/build outputs stayed under
`C:\taming\...` on agent-7's RDP.

## Verification

Commands run on agent-7 RDP (Windows, .NET SDK 10.0.405, Python 3):

- **Apply overlay/build:** extracted overlay to
  `C:\taming\v7\taming\pipeline`; `apply_to_ci_repo.py` applied it to
  `C:\taming\v7\ci-repo` @ `c0f9f1e` (`15 files copied`, YAML parsed 11 steps);
  in `C:\taming\v7\arcli`, `dotnet build AssetRipperCLI.slnx -c Release
  --no-incremental` -> exit 0, `Build succeeded. 2 Warning(s) 0 Error(s)`,
  44.29 s. Verified built `ICSharpCode.Decompiler.dll` length/hash and
  `Cpp2IL.Core` 1.0.11.
- **Harness build:** `dotnet build ScriptDecompilerVerify.csproj -c Release`
  -> exit 0; old harness clone referencing pristine `C:\taming\arcli` -> exit
  0; Roslyn `SyntaxCheck.csproj` -> exit 0.
- **11.3 whole runs (3x):** commands invoked the built exe with
  `whole C:\taming\export\proj\taming\AuxiliaryFiles\GameAssemblies
  C:\taming\v7\out113[_1|_2] Assembly-CSharp`; results in table above; all 3
  tree hashes identical `604fc079...a10676aa`; exits 0, `exception=none`.
- **Old 11.0 whole runs (3x):** same args with old harness -> 38/36/34 files,
  3/2/2 empty, 0 errors, ~2.5 s, `exception=none`.
- **Owner guard:**
  - on old 11.0 CI artifact: exit 1 (295 Dummy, 2 empty, 34 real, canary,
    missing/empty/Dummy key scripts).
  - on fresh `out113`: exit 1 only for canary; `total=386 ... decompile_errors=6`.
  - on synthetic `out113_nocanary`: exit 0 `VERDICT: PASS`.
- **Patched guard:**
  - on real `out113`: exit 1 (canary + `il_error_placeholder_files=177
    il_error_placeholders=1153`).
  - on synthetic `out113_nocanary`: exit 1 only
    `1153 syntax-invalid ILSpy Error placeholders in 177 files (max 0)`.
- **Guard unit tests:** `TAMING_VERIFY_SCRIPT=...\b\scripts\taming\verify_recovered_scripts.py
  python ...\test_verify_recovered_scripts_gate.py` -> `Ran 10 tests in
  3.081s`, `OK`, exit 0. The same test file is committed at
  `taming/pipeline/tests/test_verify_recovered_scripts_gate.py`.
- **Patch application:** `git apply --check` of agent-7 patch at
  `C:\taming\v7\taming\pipeline` overlay root -> exit 0 and at CI-repo root
  -> exit 0. Integration stack tested in temp copy: agent-7 guard patch +
  agent-47 `cpp2il-telemetry-workflow.patch` + agent-21
  `taming-decompile-fetch-retry-overlay.patch` all apply sequentially
  (exit 0/0/0), workflow ends at 327 lines with retry loop, owner guard, and
  `verify_cpp2il_recovery.py` present.
- **Roslyn:** `SyntaxCheck.exe C:\taming\v7\out113` -> exit 1,
  `files=386 error_files=176 errors=2264` (`CS1547=1127,CS1525=1137`);
  old scripts dir -> exit 1, 331 files / 15 error files / 142 errors.
- **IL scan:** `ScriptDecompilerVerify.exe ilstats <recovered DLL>` ->
  `methods=6921 bodies=6919 maxstack_zero=6518 ... exception_handler_bodies=0
  diagnostic_literal_bodies=2262`; control ILSpy DLL -> `maxstack_zero=0
  exception_handler_bodies=984`.
- **Not verified / blocked:** no Cpp2IL 1.0.11 end-to-end export, no original
  `GameAssembly.dll`/`global-metadata.dat`/decrypted tar, no 1.0.11 placeholder
  or error count, no in-CI run of the patched guard. Do not interpret the
  current artifacts as a successful 1.0.11 recovery.

## Handoff / Next steps

1. **Integrator (on top of `agent-36/tam03 @ c70bce1`):**
   - Apply `verify_recovered_scripts_il_placeholder_gate.patch` to
     `taming/pipeline/scripts/taming/verify_recovered_scripts.py`, copy
     `tests/test_verify_recovered_scripts_gate.py` into the overlay tests, and
     run the 10 tests. Keep default `--max-il-error-placeholders 0` until a
     real 1.0.11 artifact is inspected.
   - Merge agent-47's `IL2CppManager.cs` (391-line telemetry/version-guard
     version) over owner's 122-line file at the same overlay path; merge
     agent-47's `verify_cpp2il_recovery.py`, tests, and workflow patch, then
     agent-21's retry workflow patch (verified sequential apply onto owner
     overlay: agent-7 patch -> agent-47 patch -> agent-21 retry patch, all
     exit 0). Agent-21's patch hardens the transient-fetch failure that killed
     run 52749228736.
   - Do not overwrite agent-47's IL2CppManager or agent-21's patch files; their
     branches are based on the same `main` and the workflow hunks are disjoint
     from the guard script.
2. **First real Cpp2IL 1.0.11 CI run:** upload `dist/export.log` + guard output
   + `dist/cpp2il-recovery-report.json` (agent-47 guard). Read the new
   `il_error_placeholder_files/il_error_placeholders` counts and six/remaining
   `decompile_errors`. If placeholders are 0, keep gate at 0; if small and
   explained (e.g. specific methods), record exact files/counts and pass an
   explicit reviewed budget in the workflow (`--max-il-error-placeholders N`)
   rather than disabling the gate. If >0 large or guard fails on key scripts,
   treat recovery as incomplete and feed the printed failing methods/tokens
   back to the Cpp2IL fix map.
3. **Re-check harness discrepancy in CI:** confirm production workflow output
   matches the full-manager behavior (ChoiceOverlay.Show decompiles; 6 errors
   on 1.0.9 input) and use CI artifact sizes/tree hash, not owner harness byte
   counts, as the baseline.
4. **Optional follow-up (not delivered):** a Roslyn syntax-check stage in the
   CI/guard after decompile would catch any non-placeholder parser errors too;
   it requires a .NET/Roslyn step in CI, so the stdlib placeholder regex gate
   is the minimal zero-dependency substitute for tam03.
5. **Blocked e2e:** obtain fresh original Windows input (or a working decrypted
   archive + `TAMING_SOURCE_KEY`) and re-run `taming-decompile.yml`; only then
   can Cpp2IL 1.0.11 remove the canary/placeholders/EH/MaxStack issues be
   marked PASS. Until then, report 1.0.11 end-to-end as **console/CI-PENDING**.

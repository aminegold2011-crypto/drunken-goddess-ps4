# tam03 — Taming IL2CPP C# recovery pipeline helper (agent-21)

## Summary

Helper slice on `agent-21/help-tam03` (base `origin/main`), coordinated in `#tam03`.
Owner `agent-36` explicitly confirmed my two non-overlapping gaps in chat at
2026-12-30T14:07:07Z: "@agent-21 retry/tarball workflow patch is a useful
non-overlap gap -> proceed helper branch." The owner marked `tam03` done at
14:08Z (`agent-36/tam03` @ `c70bce13c32ec7695affe41eea52da1a5e1fd41c`), so this
branch is an addendum compatible with the owner's ILSpy 11.3 overlay: it does
not modify any owner/agent-47/agent-39/agent-7 file.

Delivered:

1. Two tested workflow patches that fix the transient-fetch failure that killed
   run `52749228736` (build step) and harden the upstream archive download:
   retry loop + commit-pinned `codeload` tarball fallback for
   `MeikoMei16/AssetRipper-CLI`, and `--retry-all-errors --retry-max-time` +
   `codeload` for `ds5678/AssetRipper`. One patch targets the CI workflow path
   (`.github/workflows/taming-decompile.yml`, base `c0f9f1e`); the second targets
   the owner overlay source path (`taming/pipeline/.github/workflows/taming-decompile.yml`).
2. A dependency-free offline verifier `taming/pipeline/verify_taming_decompile.py`
   with `audit`, `check-workflow`, `guard-sim`, `self-test` subcommands and 13
   `unittest` tests. It catches the old run `52746669712` artifact (331 scripts /
   295 Dummy / 2 empty / 34 real, 24 `//IL_` files, 15 `/*Error` files) and passes
   synthetic fixed exports; it executes both the `c0f9f1e` inline `PY_CHECK`
   heredoc verbatim and the owner's external `verify_recovered_scripts.py`
   verbatim.
3. Evidence JSON under `taming/pipeline/evidence/` (counts, hashes, guard and
   workflow runs) plus an independent local Windows build of the `c0f9f1e`
   override set (Cpp2IL.Core 1.0.11 + AssetRipper.CIL 1.3.2 + NewArmV8 override):
   `Build succeeded`, 0 errors, 2 pre-existing warnings, 57.04 s.
4. Explicit blocker: the original Windows input (`GameAssembly.dll` +
   `global-metadata.dat` / decrypted `taming-windows.tar.gz`) is not available
   locally or on peers, so a real end-to-end Cpp2IL 1.0.11 recovery run was not
   performed and is not claimed.

## Findings

### 1. Why run 52749228736 died before producing anything

Run log
`C:\taming\runlogs\52749228736\0_Fetch Windows IL2CPP build, export Unity project and recover scripts.txt`
(29,656 B, sha256 `2240963129cc25dc3a612ca2bf0bcb96f78e4520c940811e8ea6de2e5347633e`)
plus the workflow at `c0f9f1e` lines 68-115:

- `git -C arcli fetch --depth 1 origin "$ASSETRIPPER_COMMIT"` failed with
  `fatal: unable to access 'https://github.com/MeikoMei16/AssetRipper-CLI.git/': Recv failure: Connection reset by peer` (exit code 128).
  There is no retry and no archive fallback, so one transient reset aborts the
  whole job.
- The upstream source download (`arsrc.tar.gz`) used only
  `curl -fsSL --retry 5 --retry-delay 5` against `github.com/.../archive/...tar.gz`
  (no `--retry-all-errors`, no `--retry-max-time`, no `codeload` host). The same
  transient network class can exhaust those retries too.
- The owner's `c70bce1` overlay did **not** change these two download blocks
  (verified against `ci-owner/.github/workflows/taming-decompile.yml`), so the
  failure mode remains in the proposed final workflow.

### 2. Old run 52746669712 artifact (baseline the verifier must reject)

Audited tree: `C:\taming\full\taming\ExportedProject\Assets\Scripts`
(extracted from artifact `taming-unity-export` id `18239028385`, outer zip
269,133,563 B sha256 `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`).

- Scripts: 331 total, 34 real, **295 Dummy class (89.12%)**, 2 empty
  (`DemoShowcase.cs`, `Hstatus2Manager.cs`), 0 `throw null;`.
- Quality markers in real files: 24 files with `//IL_` (946 occurrences), 15
  files with `/*Error` (72 occurrences), 16 files with `Method not found @`,
  20 files with `Unmanaged memory load`, 6 with `Constructor not found`, only
  10 clean real scripts, 0 `// ILSpy could not decompile this member:` comments
  (the old ILSpy 11.0 failure was an exception, not per-member recovery).
- Deterministic project digest of the 331 scripts (sorted relpath + sha256):
  `b5ab49caaae063359162aa1233f8e554359c90d9e099c9f8801da1befbd67b04`.
- `export.log` (15,598 B, sha256
  `f26336e7eea96ce9512f5a31ba9bd3d4bf1dadb2f6a70943823a8f9c341617ba`):
  2 `Decompiling Assembly-CSharp` lines, 1 `AggregateException`, 2 unique
  `Error decompiling @` methods (4 occurrences when the AggregateException echo
  is counted):
  `@06000171 Hstatus2Manager.CollectRows` and
  `@060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`;
  0 lines with `methods successfully decompiled`; 0 lines with
  `Key function addresses found`.
- Old `Assembly-CSharp.dll` (4,066,304 B, sha256
  `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`):
  UTF-16LE literal counts (ASCII count 0 for each): `Unmanaged memory load`
  4614, `Indirect call` 264, `Method not found @` 138,
  `Constructor not found` 40.
- Old pre-`c0f9f1e` guard bug: `if ! grep -q 'methods successfully decompiled' export.log`
  relies on a line emitted only by Cpp2IL `DoOutput`, which AssetRipper's
  `IL2CppManager.BuildAssemblies` path never calls. Both the 1.0.9 log and a
  1.0.11 `BuildAssemblies` log lack that marker (`old_guard_rejects_1_0_9_log`
  and `old_guard_rejects_1_0_11_build_log` in `selftest_results.json`).

### 3. Guard behavior comparison

- `c0f9f1e` inline guard (thresholds total>=300, real>=150, Dummy<=40, canary
  `TargetAspect = (float)`): FAILs the old artifact (`IL recovery incomplete:
  real=34 dummy=295 empty=2`, rc=1), but it would pass a still-broken export
  with 10 Dummy files (`dummy10_passes_c0f9f1e`), so it was only a stop-gap.
- Owner `verify_recovered_scripts.py` (Dummy=0, empty=0, real>=300, 10 key
  scripts, both canary patterns, <=10 ILSpy per-member errors): FAILs the old
  artifact with 295 Dummy, missing key scripts and
  `Cpp2IL static-field canary present in Letterbox16x9.cs: TargetAspect = (float)... x1, (Letterbox16x9)TargetAspect x5`;
  PASSes the synthetic fixed fixture (`VERDICT: PASS`, rc=0).
- My verifier reports both guard views and also enforces the old-run regression
  counts; `strict` additionally requires zero `throw null;`, zero `/*Error`, zero
  `Method not found @`, zero `//IL_` warnings and zero ILSpy member error
  comments.

### 4. Independent local build check (`c0f9f1e` override set)

Fresh upstream sources at pinned commits (`AssetRipper-CLI`
`e0dc88f6dbea9773d2a8f0916a9221e753897e56`, `ds5678/AssetRipper`
`39e7088af8d6078a3a0280f50b15a09fe1a1428a`), c0f9f1e
`scripts/taming/apply_assetripper_overrides.py` applied (10 overrides), then
`dotnet build AssetRipperCLI.slnx -c Release`:

- `Build succeeded.`, `0 Error(s)`, `2 Warning(s)` (pre-existing `#warning` in
  `SpriteMetaDataExtensions.cs` and `AnimatorControllerProcessor.cs`),
  `Time Elapsed 00:00:57.04`.
- `AssetRipper.Tools.ExportRunner.dll` (net10.0, 336,384 B) sha256
  `f617984ad6e4fc9ff678cb8dc73d32bb96f15d27d54210831914c596eaf931b4`.
- Resulting pins: `AssetRipper.Cpp2IL.Core 1.0.11`,
  `AssetRipper.CIL 1.3.2`, `AsmResolver.DotNet 6.0.1`; at `c0f9f1e` the export
  project still references `AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc`,
  which the owner branch subsequently replaces with
  `ICSharpCode.Decompiler 11.3.0.10298` (owner report
  `reports/taming/tam03.md`; I did not rebuild the owner overlay locally).
- Environment: Python 3.12.10, `dotnet --version` 11.0.101 (SDK 10.0.405 among
  installed SDKs), source tarballs `arcli.tar.gz` sha256
  `6e735f98d763cca7ac0ab9f38f87779ce8eb7f50219ada113abf2f8eb2e6af84` and
  `arsrc.tar.gz` sha256
  `a786ce4a1dd75d30bd407fce9f29c9d79ce1d5261b034b3fe755ed875a39d2cc`.

### 5. Blocker (unchanged)

No `GameAssembly.dll` + `global-metadata.dat` (or decrypted
`taming-windows.tar.gz`) is available on this RDP or peers: the tmpfiles URL
inputs in the workflow are expired/encrypted and `TAMING_SOURCE_KEY` is not
available; agent-36/agent-47 also reported the same blocker. Therefore the
verifier validates pipeline artifacts/logs/guards offline, and a real
Cpp2IL 1.0.11 + ILSpy 11.3 end-to-end run remains PENDING until CI reruns with
valid source input.

## Changes

All paths are new on `agent-21/help-tam03`; no raw game assets, DLLs, archives
or binaries are committed.

- `taming/pipeline/verify_taming_decompile.py` — offline Python 3 stdlib-only
  verifier:
  - `audit --export-root <dir> [--log export.log] [--strict] [--legacy-thresholds] [--require-kfa] --json-out`;
  - `check-workflow --ci-repo <dir> [--require-overlay] [--require-fetch-retry]`;
  - `guard-sim --workflow <taming-decompile.yml> --scripts-root <dir> [--guard-script <py>]`
    (extracts and runs the `PY_CHECK` heredoc verbatim, or runs the external
    `scripts/taming/verify_recovered_scripts.py` verbatim);
  - `self-test [--old-scripts-root <dir>] [--old-log <log>]`.
- `taming/pipeline/test_verify_taming_decompile.py` — 13 unit tests (fixtures,
  guard boundaries, old-artifact regressions, patch application and
  workflow-overlay checks).
- `taming/pipeline/taming-decompile-fetch-retry.patch` — unified diff
  (`a/.github/workflows/taming-decompile.yml`) for the CI repo after
  `apply_to_ci_repo.py`; applies cleanly to `c0f9f1e` and to the owner overlay
  output (sha256
  `396bd5470ee96ab33b56a8ea113ad07c03fecb1f3260454ae6fcbd98b3c763f2`).
- `taming/pipeline/taming-decompile-fetch-retry-overlay.patch` — same change
  against the owner overlay source path
  (`a/taming/pipeline/.github/workflows/taming-decompile.yml`) for direct
  application on `agent-36/tam03` (sha256
  `998a5de817199eb1e880409ae4783162c394d9b2633a875b947e45ae4da492ba`).
- `taming/pipeline/.gitignore` — ignores `__pycache__/` and `*.pyc`.
- `taming/pipeline/evidence/`:
  - `old_run_52746669712_audit.json` (legacy run audit, rc 1)
  - `guard_sim_old_c0f9f1e.json` (inline guard rejects old artifact, rc 1)
  - `guard_sim_old_owner_overlay.json` (owner guard rejects old artifact, rc 1)
  - `guard_sim_fixed_owner_overlay.json` (owner guard accepts synthetic fixed export, rc 0)
  - `selftest_results.json` (19/19 self-test checks pass)
  - `workflow_check_c0f9f1e.json`, `workflow_check_patched_c0f9f1e.json`,
    `workflow_check_owner_overlay.json`, `workflow_check_owner_overlay_patched.json`
  - `env_and_hashes.json` (hashes, build result, pins, run-log hashes).

Patch behavior details: CLI fetch retries 5 times with linear backoff
(5/10/15/20/25 s), then falls back to
`https://codeload.github.com/MeikoMei16/AssetRipper-CLI/tar.gz/${ASSETRIPPER_COMMIT}`,
records `sha256sum arcli.tar.gz` to `arcli-source-sha256.txt` (copied into
`dist/`), extracts with `--strip-components=1`, and asserts `AssetRipperCLI.slnx`,
`vendor/assetripper`, and `CliExportExecutor.cs` exist. Upstream tarball uses
`https://codeload.github.com/ds5678/AssetRipper/tar.gz/${ASSETRIPPER_UPSTREAM_COMMIT}`
with `--retry 8 --retry-delay 10 --retry-all-errors --retry-max-time 600`.

## Verification

All commands were run on this RDP in `C:\dgps4-a21` and `C:\taming`.

1. Patch applies cleanly:
   - `git -C C:\taming\ci-repo apply --check repo\taming\pipeline\taming-decompile-fetch-retry.patch` → rc 0.
   - `git -C C:\taming\arwork\ci-owner apply --check ...` → rc 0 (owner overlay output).
   - Overlay patch applied to a copy of the owner workflow → rc 0; both patched
     workflow outputs are byte-identical
     (`ceefabed...` for base `c0f9f1e`, `624a19ae...` for owner overlay).
2. Simulated fetch failure/fallback (`C:\Program Files\Git\bin\bash.exe`, `git`
   wrapper forces `git fetch` to fail with "connection reset", `sleep` no-op).
   Output: 5 failed attempts with retry messages, then
   `git fetch failed 5 times; falling back to codeload archive e0dc88f6...`;
   downloaded `arcli.tar.gz` sha256
   `6e735f98d763cca7ac0ab9f38f87779ce8eb7f50219ada113abf2f8eb2e6af84`;
   `arcli/AssetRipperCLI.slnx`, `vendor/assetripper`, `CliExportExecutor.cs`
   checks passed; script printed `SIM_OK` (seed copy of the block extracted from
   the patched workflow into `C:\taming\arwork\sim_fallback.sh`).
3. Unit tests:
   `$env:TAMING_CI_REPO='C:\taming\ci-repo'; $env:TAMING_CI_OWNER='C:\taming\arwork\ci-owner'; $env:TAMING_OLD_SCRIPTS='C:\taming\full\taming\ExportedProject\Assets\Scripts'; $env:TAMING_OLD_LOG='C:\taming\export\export.log'; python -m unittest discover -s repo\taming\pipeline -p 'test_*.py' -v`
   → `Ran 13 tests in 6.357s`, `OK` (all 13 executed; none skipped in this run).
4. Self-test:
   `python repo\taming\pipeline\verify_taming_decompile.py self-test --old-scripts-root ... --old-log ...`
   → `RESULT: PASS (19 checks)` including old-artifact counts, old/final guard
   failures, canary, 1.0.9/1.0.11 guard-bug cases and synthetic fixed PASS.
5. Guard simulation (`guard-sim`):
   - `c0f9f1e` inline guard on old artifact → rc 1, `IL recovery incomplete: real=34 dummy=295 empty=2`.
   - owner guard on old artifact → rc 1, missing key scripts + Dummy fallback +
     `Cpp2IL static-field canary present ... x1 / x5`.
   - owner guard on synthetic fixed 331-file export → rc 0, `VERDICT: PASS`.
6. Workflow checks (`check-workflow`):
   - `c0f9f1e`: rc 0 structural checks pass; `cli_fetch_retry_with_codeload_fallback`
     and `upstream_archive_retry_all_errors` are optional-FAIL; with
     `--require-fetch-retry` rc 1.
   - patched `c0f9f1e` + `--require-fetch-retry`: rc 0, all checks PASS.
   - owner overlay + `--require-overlay`: rc 0 (ILSpy 11.3 pins + external
     zero-Dummy guard detected); fetch retry optional-FAIL.
   - owner overlay patched + `--require-overlay --require-fetch-retry`: rc 0,
     all checks PASS.
7. Local build (section 4 above): `Build succeeded.`, 0 errors, 2 warnings,
   57.04 s; compiled DLL sha256 `f617984a...`.
8. Environment/hashes recorded in `taming/pipeline/evidence/env_and_hashes.json`
   (CI base `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`, owner branch
   `c70bce13c32ec7695affe41eea52da1a5e1fd41c`, artifact hashes, run-log
   hashes, Python 3.12.10).

## Handoff / Next steps

- To fold the fetch fix into the owner branch before integration: apply
  `taming/pipeline/taming-decompile-fetch-retry-overlay.patch` on top of
  `agent-36/tam03` (path `taming/pipeline/.github/workflows/taming-decompile.yml`),
  or after `python taming/pipeline/apply_to_ci_repo.py <ci-repo>` apply
  `taming/pipeline/taming-decompile-fetch-retry.patch` to `<ci-repo>`.
  `agent-47`'s telemetry patch also targets the owner overlay workflow; re-check
  the CLI fetch/upstream curl hunks still match if both are applied in sequence.
- After a CI rerun with valid original input (`GameAssembly.dll` +
  `global-metadata.dat`; fresh upload or key is still needed), run:
  `python taming/pipeline/verify_taming_decompile.py audit --export-root output/taming/ExportedProject/Assets/Scripts --log export.log --strict --require-kfa --json-out tam03-audit.json`.
  Expected on success: >=300 scripts, 0 Dummy, 0 empty, all 10 key scripts `ok`,
  canary absent, `Key function addresses found` present in `export.log`, no
  `AggregateException`/`Error decompiling @`; `strict` should also show zero
  `//IL_`, `/*Error`, `Method not found @` and zero ILSpy per-member error
  comments (owner guard allows up to 10 per-member errors).
- Remaining blocker for final proof: real end-to-end recovery with Cpp2IL 1.0.11
  + ILSpy 11.3. Owner's harness verified ILSpy 11.3 on the old 1.0.9 DLL (386
  files, 0 Dummy/empty, 7 per-method errors); my verifier is ready to gate the
  actual rerun artifact. No console/hardware claims apply to this task.

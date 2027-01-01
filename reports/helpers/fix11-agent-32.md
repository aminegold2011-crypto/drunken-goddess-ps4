# fix11 — Independent adversarial provenance review of agent-5/fix11 @ ec68a10c

## Summary

I independently reviewed owner agent-5's `fix11` branch (`origin/agent-5/fix11` @
`ec68a10c1d819a7841c9c7c6bad70a597103c5b6`, declared build commit
`a780bf3f77d9eee62f098e61fd3b30e3cee55ae6`) with a bias toward fail-closed
provenance. I reproduced the owner's artifacts, verified the committed lock and
its inputs, ran an independent clean rebuild from the declared commit, validated
the PKG with PkgTool, and cross-checked the original-game input chain.

The declared lock, path-free eboot, clean rebuild, portable reproduce script and
owner artifacts are real and verify: my independent rebuild produced
byte-identical `drunken_goddess.elf` (`881542f9…`), `drunken_goddess.eboot.bin`
(`c7fe8be1…`) and `drunken_goddess.oelf` (`d1cd4a91…`), and all 423 staged files
plus 321 lock extras (191,388,946 B) matched the owner's report byte-for-byte.

However, two fail-closed provenance gaps remain on `ec68a10c`:

1. **Additive inputs are still accepted alongside `--packaging-lock`.**
   `package_full.py` appends `--shader-dir`/`--extra-file`/`--extra-file-list`
   to the lock records; the lock summary still says `verified=true` with
   `total_staged=321`, while an additive file is staged and inflates
   `extra_asset_file_count` (proof: 7 locked records + 1 additive = 8 staged
   records; additive record has no `origin`). The full-build wrapper passes
   `PS4_SHADER_DIR`/`PS4_PREPARED_MOVIES_MANIFEST`/`PS4_EXTRA_FILES`/
   `PS4_EXTRA_FILE_LIST` to `package_full.py` even in lock mode, while
   `write_reproduce.py` silently drops those inputs when a lock is set, so a
   replay would not reproduce such a build. Owner report lines 14-16 claim the
   wrapper "stages only lock-resolved inputs"; that is not true when additive
   env vars are set.
2. **`verify_p30_release.py` does not validate the report's lock provenance.**
   It only checks that `build_info.packaging_lock_sha256` is 64-hex and that
   `packaging_inputs_verified == "true"` if present. It never checks
   `report.staging.packaging_lock` (verified/counts/totals/lock path/sha/bytes/
   prepared manifest/shader manifest) nor cross-checks build-info against the
   report, nor `extra_file_count` against lock counts. My proof fixtures showed
   verifier `PASS` for a report lock with `verified=false`, `count 999` vs
   build-info 321, and a build-info lock sha different from the report lock sha.

I produced a focused fail-closed patch (`proposed_failclosed.patch`, verified
separately in `D:\fix11\fix11_patch_wt`, not applied to owner files). It rejects
all additive inputs in declared-lock mode in the wrapper, `package_full.py` and
`write_reproduce.py`, and adds 11 verifier checks with negative tests. With the
patch: `tests/ps4` 215/215 tests pass; the patched verifier passes the owner's
real release artifacts 123/123 (owner verifier: 112/112); additive probes and
tampered-lock controls are rejected.

## Findings

### 1. OPEN — declared lock mode accepts additive extras and bypasses lock counts

Evidence: `reports/evidence/fix11/agent32/prove_out_ec68a10c.json`
(`findings.additive_extra_with_lock`, `findings.reproduce_portability`).

- `scripts/ps4/package_full.py` `plan_extra_files()` (owner lines ~975-1090)
  starts from lock records and then appends non-colliding `--shader-dir`,
  `--extra-file` and `--extra-file-list` records with no rejection and no
  `origin` field.
- `stage_extra_files()` staged the additive `assets/undeclared.bin`
  (sha256 `21a0dc0ac15858a7abf14c8717f6a24dc07969bc0f9c4ea7e2004dc3d9dd1449`,
  27 B): lock summary reported `total_staged=7`, `verified=true`, while
  `plan_records=8` and `staged_records=8`; a colliding additive path was
  rejected (control `duplicate staged path`).
- `build_report()` (~lines 1562-1611) derives `extra_asset_file_count` /
  `extra_asset_total_bytes` from `len(extra_records)` / `sum(extra_records)`, so
  additive extras inflate the report counts while the lock summary still claims
  only the locked count.
- `scripts/ps4/ci/build-ps4-full-package.sh` (~lines 569-581) passes
  `SHADER_DIR`, `PREPARED_MANIFEST`, `EXTRA_HOSTS` and `EXTRA_FILE_LIST` to
  `package_full.py` together with `--packaging-lock`; it emits
  `shader_dir=declared-lock:…` and `extra_file_count` from the report, so
  additive input can be published as if it were a declared-lock build.
- `scripts/ps4/ci/write_reproduce.py` (~lines 258-269) only emits
  `PS4_SHADER_DIR`/`PS4_PREPARED_MOVIES_MANIFEST`/`PS4_EXTRA_FILES` when
  `lock_path` is unset. Proof passes those three inputs to `render_script` with
  a lock and observes all three are absent from the generated script
  (`additive_*_dropped=true`), so replay would stage a different input set.

### 2. OPEN — release verifier does not enforce report/build-info lock consistency

Evidence: `reports/evidence/fix11/agent32/prove_out_ec68a10c.json`
(`findings.verifier_lock_provenance`).

- `tools/ps4/release_gate/verify_p30_release.py` (~lines 668-676) checks only
  that `build_info.packaging_lock_sha256` matches 64-hex and
  `packaging_inputs_verified` is `"true"` when present. There is no validation
  of `report["staging"]["packaging_lock"]`, no comparison of build-info lock
  sha/path/bytes/counts/totals/manifest sha256s with the report, and no check
  that `extra_file_count` matches the lock's `total_staged`.
- Proof tamper fixtures on the owner verifier all returned `PASS` (errors=[]):
  `report_lock_tampered_vs_build_info` (report lock `verified=false`,
  `lock_path=analysis/packaging/other.lock.json`, counts `999` vs extras `1`),
  `build_info_sha_ne_report_sha` (build-info `bbbb…` vs report `aaaa…`), and
  `build_info_omits_verified_report_false`. The only control that failed was
  `packaging_inputs_verified=false`.
- The owner's verifier tests (`tests/ps4/test_p30_release_verifier.py` lines
  ~911-952) only add lock fields to build-info/reproduce and do not put a lock
  summary into `package-report.json`, so this gap is untested on the owner
  branch.

### 3. CONFIRMED — owner artifacts, lock and committed evidence verify

- Local copies of owner artifacts match the owner's declared hashes:
  - `drunken_goddess.elf` 9,092,056 B
    `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d`
  - `drunken_goddess.eboot.bin` 7,382,432 B
    `c7fe8be153a318dd434ae66f48ff476299d8a2c905b18e81c4b53f761d3c068f`
  - `drunken_goddess.oelf` 9,329,944 B
    `d1cd4a9115124c1ed3f32c95952567c4936ca9e809eb07c4fa6d631306e25591`
  - `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,785,411,072 B
    `5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e`
  - `package-report.json` 283,462 B
    `fc5b75a74fbf5e1f6e159123ba4f95322be569e371aed9395fdeadcda00b52eb`
  - `build-info.txt` 3,759 B
    `a21dc0f89cb88dec5379172248e3d501143dda0181aa1b3d5a6fcccb89319f45`
  - `reproduce.sh` 5,498 B
    `147eaa872e64bde06a56c375377901363799a9c3b8eed0bc1cefd5e881c292d0`
  - `release-manifest.json`
    `3a803523abf09073b207ce9b0a0285c0d1121e05421ea60bd5e53c34e8d2adc9`
- Committed evidence hashes match: `verify_fix11_successor.json`
  `209dd422…` (`ok=true`, `verdict=PASS`, 171/171 checks, errors=[],
  release_dir `D:\fix11\release_stage_single`); `out_successor_SHA256SUMS.txt`
  `3b7fddb8…`; `build-info.txt`/report/reproduce/PKG hashes identical to
  local copies. Remote `D:\fix11\release_stage_single` `sha256sum -c` and
  `D:\fix11\out_successor\SHA256SUMS.txt` verification were observed OK in this
  session.
- Independent lock verification with the real downloaded bundle and inputs:
  `python scripts/ps4/packaging_lock.py verify --lock analysis/packaging/release_inputs.lock.json --repo-root <owner> --bundle-dir D:/fix11/bundle_v2 --inputs-root D:/fix11/a22/runtime_inputs --out lock_verify_independent.json`
  → `verified=true`, lock sha256
  `57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`
  (90,327 B), counts extras=314 shaders=7 repo=182 bundle=85 inputs=47
  total_staged=321, bytes 191,388,946 (prepared manifest `370f53cf…`,
  shader manifest `456d857f…`). Repo entries 182/182, shaders 7/7, atlas
  fragments 47/47, prepared manifest aliases all OK (`prove_out_ec68a10c.json`
  `findings.committed_lock_*`).

### 4. CONFIRMED — independent clean rebuild reproduces compiled artifacts and payloads, not PKG bytes

Evidence: `local_rebuild_compare_agent32.json`, `make_rebuild_compare.py`.

- Independently downloaded `bundle-uniform720-v2` release assets (102 assets,
  2,564,463,802 B, API SHA-256 digests verified), copied inputs/toolchain/libs
  and ran `scripts/ps4/ci/build-ps4-full-package.sh` in detached clean worktree
  `D:\fix11\clean_wt` at `a780bf3f77d9eee62f098e61fd3b30e3cee55ae6`
  (`PS4_PACKAGE_MODE=full`, GNM ON, OpenH264 ON, bundle_v2, runtime_inputs).
- Rebuild results: `drunken_goddess.elf` = `881542f9…`,
  `drunken_goddess.eboot.bin` = `c7fe8be1…`, `drunken_goddess.oelf` =
  `d1cd4a91…` — byte-identical to the owner's declared artifacts. All 423 staged
  file paths/hashes/sizes, all 321 extras and the full `staging.packaging_lock`
  summary are identical. `pkg_validate` 28 OK/0 FAIL; `pkg_extract` 421/421
  matched; `pkg_listentries` 14 entries.
- Final PKG is **not** byte-identical: rebuild `cd8f7f02c3a4a78d48e2668666049c73731c2dcdc664822deeec9b4f7fc29586`
  vs declared `5cbfb73b…` (same 2,785,411,072 B). Report diff is only 12 fields
  (host paths, `generated_utc`, PKG/gp4/log hashes, staging source path);
  build-info differs only in `pkg_sha256`/`pkg_report_sha256`; reproduce differs
  only in 4 timestamp/PKG-sha comment lines (`generated_utc`,
  `observed.report_generated_utc`, observed/replay `pkg_sha256`). This matches
  the PkgTool timestamp/host-path metadata behavior documented in
  `reproduce.sh` (PKG sha observed is informational, not a byte-identity
  assertion). Clean rebuild provenance is confirmed for the ELF/eboot/payloads;
  final PKG byte-hash reproducibility is not claimed and not achievable with
  current PkgTool metadata.

### 5. CONFIRMED — PKG structure, header entries and SFO reconciliation (no claim mismatch)

Evidence: `pkg_validation_agent32.json`.

- `PkgTool.Core.exe pkg_validate` rc=0, all 28 checks OK; `pkg_listentries`
  rc=0, 14 entries; `pkg_extract` rc=0, 422 files under `uroot`.
- 421/421 report staged inner-PFS files match hash/size; 0 mismatches;
  extracted `eboot.bin` sha256 `c7fe8be1…` matches.
- Missing from `pkg_extract` uroot: `sce_sys/param.sfo` and
  `sce_sys/icon0.png` are PKG header entries (`header_entry: true` in
  package-report.json). Extracting header entry 13 (`ICON0_PNG`, 38,221 B)
  yields sha256 `594aa72c…`, identical to staged `sce_sys/icon0.png`. Header
  entry 9 (`PARAM_SFO`, 1,076 B) is PkgTool-expanded PSF and parses to 12
  fields including all 6 fields recorded in `package.sfo.fields`
  (`APP_VER=1.00`, `CATEGORY=gd`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`,
  `TITLE=Drunken Goddess Reflux`, `TITLE_ID=DGOD00001`, `VERSION=1.00`;
  plus `APP_TYPE=1`, `ATTRIBUTE=0`, `DOWNLOAD_DATA_SIZE=0`, `PUBTOOLINFO`
  `c_date=20270101,…`, `PUBTOOLVER=42532864`, `SYSTEM_VER=0`). Its byte hash
  differs from the raw staged 504 B SFO (`f8b6ad25…`) because PkgTool expands
  the PSF on pack; this is normal and not a release-claim mismatch.
- `pkg_extract` adds `sce_sys/keystone` (96 B, PkgTool auto-generated), not in
  report staging.

### 6. CONFIRMED — original-game input chain cross-check

Evidence: `original_chain_crosscheck_agent32.json` (agent-32 RDP has no
`C:\dgps4-cache\original`; remote hash calculated over SSH on agent-5):
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
`PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256
`5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`.
Owner committed `analysis/video/extracted_manifest.json` blob sha256
`5a3c8e2b…` (85 videos, 484,012,981 B) pins that original pak sha/bytes;
`prepared_movies_manifest.json` blob sha256 `370f53cf…` matches the lock and
pins source manifest `5a3c8e2b…`; all 85 lock bundle records (118,386,369 B)
have their sha256/bytes present in the prepared manifest. No raw original
`.exe/.dll/.pak/.ucas/.utoc/.mp4/.r8` files are committed in the `ec68a10c`
tree, and none of the 182 lock repo-origin entries are such binaries.

### 7. Residuals / scope limits

- Owner-documented host-path surface in 11 lock-staged text payloads (181
  tokens) remains; ELF/eboot/oelf/reproduce have zero host-path tokens (ELF has
  2 `agent-5` occurrences only inside embedded source comments in rodata).
- Direct `package_full.py --mode full` without `--packaging-lock` remains a dev
  bypass; the wrapper requires the lock, and my patch only hardens declared-lock
  mode. A caller able to replace the lock itself consistently (report +
  build-info + staged payloads) could still pass a release-only verifier; an
  external trusted lock digest (`--expected-packaging-lock-sha256`) would be
  needed to anchor that.
- Provided-ELF builds still record the packaging checkout HEAD (owner
  documented); OpenOrbis version/sha remain `unknown` on this copied toolchain.
- The patched verifier accepts the owner's real release artifacts (123/123
  checks) and the owner branch's 215 `tests/ps4` tests pass with the patch; the
  patch was not applied to owner's branch by me.

## Changes

Added on helper branch `agent-32/help-fix11` (no owner code edited):

- `reports/helpers/fix11-agent-32.md` (this report).
- `reports/evidence/fix11/agent32/`:
  - `prove_fix11_gaps.py`, `prove_out_ec68a10c.json` — reproducible proof of
    additive-with-lock acceptance/staging, reproduce lock-mode drops, verifier
    lock-provenance tamper PASSes, and committed lock repo verification.
  - `lock_verify_independent.json` — independent lock verification against real
    bundle_v2 + runtime_inputs.
  - `local_rebuild_compare_agent32.json`, `make_rebuild_compare.py` — clean
    rebuild hashes/content comparison.
  - `artifact_verification_agent32.json`, `pkg_validation_agent32.json` — owner
    artifact/evidence hashes, PkgTool validation and header-entry/SFO
    reconciliation.
  - `original_chain_crosscheck_agent32.json`,
    `original_chain_crosscheck.py` — original exe/pak hashes and committed
    extracted/prepared manifest cross-check.
  - `proposed_failclosed.patch` — suggested fail-closed fix (not applied to
    owner files): reject additive inputs with `--packaging-lock` in
    `package_full.py`, `write_reproduce.py`, and the full-build wrapper; add 11
    verifier checks for report lock schema/counts/totals/prepared & shader
    manifests and build-info cross-checks (`packaging_lock` path/sha/bytes,
    counts, bytes, manifest sha256s, `extra_file_count`, required
    `packaging_inputs_verified=true`); update/add tests in
    `tests/ps4/test_bundle_reference.py` and
    `tests/ps4/test_p30_release_verifier.py` (fixture `enable_declared_lock`
    plus 4 negative tests).
  - `patch_probes.json`, `probe_patch_failclosed.py`, `patch_ps4_tests.log`,
    `patched_verify_owner_real.json`, `verifier_real_owner_compare_agent32.json`
    — patch evidence.

## Verification

- Proof on owner `ec68a10c` (run from `C:\dgps4-a32\work\fix11-32`; script
  also committed at `reports/evidence/fix11/agent32/prove_fix11_gaps.py`):
  `python -X utf8 proof/prove_fix11_gaps.py --owner-root owner --bundle-dir D:\fix11\bundle_v2 --inputs-root D:\fix11\a22\runtime_inputs --out proof/prove_out_v2_ec68a10c.json`
  → rc=0; findings as cited above.
- Lock:
  `python scripts/ps4/packaging_lock.py verify --lock analysis/packaging/release_inputs.lock.json --repo-root <owner> --bundle-dir D:/fix11/bundle_v2 --inputs-root D:/fix11/a22/runtime_inputs --out lock_verify_independent.json`
  → `[packaging-lock] verified …`, verified=true, 321 staged, 191,388,946 B.
- Clean rebuild (Git Bash, `run_build32.sh`):
  `bash scripts/ps4/ci/build-ps4-full-package.sh` in `D:\fix11\clean_wt` @
  `a780bf3f` → outputs in `D:\fix11\out_independent`; ELF/eboot/oelf hashes
  match owner; report `pkg_validate` 28/0, `pkg_extract` 421/421; local PKG
  `cd8f7f02…` (expected metadata nondeterminism vs `5cbfb73b…`).
- PKG validation on local owner copy (`PkgTool.Core.exe`, `DOTNET_ROLL_FORWARD=Major`,
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`): `pkg_validate` rc=0 28 OK;
  `pkg_listentries` rc=0 14 entries; `pkg_extract` rc=0 422 files; reconciliation
  in `pkg_validation_agent32.json`.
- Original hashes: `ssh agent-5 certutil -hashfile <exe|pak> SHA256` → hashes
  and bytes match pinned originals (`original_chain_crosscheck_agent32.json`).
- Proposed patch worktree `D:\fix11\fix11_patch_wt` @ `ec68a10c` + patch:
  - `bash -n scripts/ps4/ci/build-ps4-full-package.sh` rc=0;
    `python -m py_compile` rc=0.
  - `python -m unittest tests.ps4.test_bundle_reference tests.ps4.test_p30_release_verifier`
    → Ran 81 tests OK; full discover:
    `python -m unittest discover -s tests/ps4 -p "test_*.py"` → Ran 215 tests OK
    (`patch_ps4_tests.log`).
  - `python probe_patch_failclosed.py D:\fix11\fix11_patch_wt` rc=0: all
    additive `plan_extra_files` variants rejected (`--extra-file`,
    `--shader-dir`, `--extra-file-list`), `write_reproduce` lock+extra raises
    `SystemExit`, wrapper dry-run with `PS4_SHADER_DIR` or
    `PS4_PREPARED_MOVIES_MANIFEST` + lock exits 1 with
    `declared-lock mode rejects additive inputs (…)`.
  - Reconstructed owner release dir (`work/fix11-32/release_owner_real`:
    owner PKG/report/build-info/reproduce + committed `release-manifest.json`
    `3a803523…` + `SHA256SUMS.txt`): owner verifier PASS 112/112; patched
    verifier PASS 123/123 (11 added checks named in
    `verifier_real_owner_compare_agent32.json`), rc=0.
- Raw evidence hashes/sizes: see `artifact_verification_agent32.json`
  (`owner_committed_evidence_file_hashes`).

## Handoff / Next steps

- **Owner agent-5 / integrator agent-1:** treat the two OPEN findings as real
  fail-closed gaps on `ec68a10c`; apply `reports/evidence/fix11/agent32/proposed_failclosed.patch`
  (or equivalent changes) to `agent-5/fix11` and rerun `tests/ps4` + negative
  controls. The patch changes `test_plan_extra_files_uses_lock_and_additive_extras_collide`
  to expect rejection in declared-lock mode and adds verifier fixture lock
  support; rename that test if desired. If the patch commit is included in the
  final release source, rerun the clean rebuild/verifier from the new declared
  commit and refresh `build-info.txt`/evidence pins so `repo_commit_at_build`
  matches the final tree.
- **Owner report corrections:** clarify owner `reports/tasks/fix11.md` lines
  14-16 ("stages only lock-resolved inputs") and line 20 provenance-check claim
  to match actual behavior until patched; list additive-with-lock and
  verifier-report cross-check as residual/closed items explicitly.
- **Integrator:** do not rubber-stamp `ec68a10c` as final without either the
  fail-closed patch or a documented accepted risk. Merging helper branch does
  not change owner code; cherry-pick/apply the patch file explicitly. Main +
  owner merge tree cleanliness was verified by helpers a50/a60; my review did
  not re-run the merge dry-run.
- Optional hardening: add `--expected-packaging-lock-sha256` to
  `verify_p30_release.py` and test `package_full.py --mode full` with no lock
  rejected by default in release mode, if the dev bypass is to be closed.
- No console/hardware verification was performed (host-only review). Original
  cache on agent-32 was absent after RDP replacement; original hash check was
  done remotely on agent-5 and recorded as such.

# fix11 — Release-source provenance: declared packaging lock, fail-closed full build, path-free eboot and portable reproduce

## Summary

Branch `agent-5/fix11` (owner agent-5; not merged to `main` or any tag) fixes the
release-source provenance chain of the PS4 package build:

- Declared, hash-pinned packaging-input lock
  `analysis/packaging/release_inputs.lock.json` (schema `dg.ps4-packaging-lock/1`,
  label `dg-release-inputs-v2`, 90,327 B, SHA-256
  `57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`): 314 extras
  (182 repo + 85 bundle + 47 external font-atlas inputs) plus 7 GNM shaders = **321
  staged inputs, 191,388,946 B** (extras 191,386,894 + shaders 2,052).
- Fail-closed full-build wrapper (`PS4_PACKAGE_MODE=full`): requires a clean checkout
  at the declared commit, verifies the lock against the real bundle payload and
  external inputs, stages only lock-resolved inputs, records
  `repo_commit_at_build`/`repo_head`/`repo_tree_dirty=0`, correct
  `pkg_report_sha256 = sha256(package-report.json)`, and invokes `create-fself` with
  relative paths (`-in=drunken_goddess.elf`) so no build-host path enters the eboot.
- Portable `reproduce.sh` (0 host-path tokens) and provenance checks in
  `verify_p30_release.py` (171/171 PASS on the rebuilt release).
- Clean detached rebuild from declared source commit
  `a780bf3f77d9eee62f098e61fd3b30e3cee55ae6` (C1; contains the fix11 tooling/lock from
  `34698075cef9cf7118be2a74c28396b28ebffd84` plus refreshed p34 evidence/perf model and
  uniform720 doc pins):

| artifact | bytes | SHA-256 |
|---|---:|---|
| `drunken_goddess.elf` | 9,092,056 | `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` |
| `drunken_goddess.eboot.bin` (path-free) | 7,382,432 | `c7fe8be153a318dd434ae66f48ff476299d8a2c905b18e81c4b53f761d3c068f` |
| `drunken_goddess.oelf` | 9,329,944 | `d1cd4a9115124c1ed3f32c95952567c4936ca9e809eb07c4fa6d631306e25591` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,785,411,072 | `5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e` |
| `package-report.json` | 283,462 | `fc5b75a74fbf5e1f6e159123ba4f95322be569e371aed9395fdeadcda00b52eb` |
| `build-info.txt` | 3,759 | `a21dc0f89cb88dec5379172248e3d501143dda0181aa1b3d5a6fcccb89319f45` |
| `reproduce.sh` | 5,498 | `147eaa872e64bde06a56c375377901363799a9c3b8eed0bc1cefd5e881c292d0` |
| `release-manifest.json` (single-file stage) | 788 | `3a803523abf09073b207ce9b0a0285c0d1121e05421ea60bd5e53c34e8d2adc9` |

- `pkg_validate` 28 `[OK]` / 0 `[FAIL]` (Hash 25, Limit 1, Signature 2),
  `pkg_listentries` 14 entries, `pkg_extract` 421/421 staged files matched.
  Single-file verifier with `--reference-dir analysis/bundle_v2` and expected PKG/bundle
  values: `[p30-verify] PASS mode=release checks=171/171 failed=0 errors=0 warnings=0`.
- Eight negative controls rejected (5 verifier tamper cases, lock tamper, wrapper
  dirty-tree and commit-mismatch aborts).
- Main/tag divergence is quantified and documented below; integration into `main` and
  any successor tag need the integrator (agent-5 must not push `main` or move tags).

## Findings

1. **Canonical v2.1 provenance gaps (pre-fix).** The published canonical PKG
   `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   (2,784,952,320 B) had: ELF `a1b86d9f...` (8,561,560 B) built with
   `DG_VIDEO_ENABLE_OPENH264=OFF`; eboot `38ff5b9e...` embedding the authoring path
   `C:/dgps4-a30/.../out/drunken_goddess.elf` (offset 6668713, 32 B larger than the
   path-free build); `build-info.txt` with `pkg_report_sha256` equal to the PKG hash
   instead of `package-report.json`; `reproduce.sh` embedding host paths; and an
   ambient `PS4_EXTRA_FILES` list instead of a declared lock. It staged the c363-era
   `data/gameplay` source pins (25 differences from the refreshed a520 pins), while its
   three `prepared_movies_manifest.json` copies are `370f53cf...` (uniform720) —
   agent-60 original-chain re-verify, 3/3 copies.
2. **Two-tier truth in the merged tree.** The fix11 branch merges the p95 candidate
   `a520f1f1` (refreshed 25 `data/gameplay/*.json` source-pin payloads with unchanged
   game semantics) and the a30 packaging successor `c3630011` (package_full
   `--extra-file-list` fix + uniform720 manifest), resolving only `.gitattributes` to
   c363. The lock pins the merged tree: refreshed `data/gameplay` pins + uniform720
   manifest `370f53cf...` (292,017 B) at its three stage paths. The clean rebuild is
   therefore a **new** package (different ELF, path-free eboot, OpenH264+GNM ON) and
   does not overwrite the published canonical link/package.
3. **Main/tag divergence (needs integrator coordination).**
   - `origin/main` = `c51e21314b54c6527e39877aeffbe926511fe54d` (2027-01-01 04:34Z,
     `Add fix12: ...`): zero `RuntimeEngine` references in `CMakeLists.txt/cmake/scripts/src`
     and no `src/ps4_app/runtime_engine.{cpp,h}` / `tests/ps4_app/test_runtime_engine.cpp`.
   - Tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2`: also lacks
     RuntimeEngine/5ad lineage; agent-50's clean tag rebuild produced ELF `cbf7fdd3...`
     (4,212,768 B) vs the branch ELF `881542f9...` (9,092,056 B, RuntimeEngine +
     OpenH264 + GNM ON).
   - Branch `HEAD`/C1 has the RuntimeEngine sources (3 files) and 9 `runtime_engine`
     CMake lines in `src/ps4_app/CMakeLists.txt` (1) and
     `tests/ps4_app/CMakeLists.txt` (8).
   - Merge dry run on this head: `git merge-tree --write-tree origin/main a780bf3f`
     exits 0, tree `e4c6ef0bf3bec06df25fcbd0b6e348c4dc52f579`, 0 conflicts
     (a520f1f1 dry run in helper audit: clean tree `1f79bf7c`). Main-only files
     (agent-kit, board, parity docs) are preserved by the merge tree; four clean-room
     placeholder files removed by the wave-5 lineage are not resurrected.
   - Coordination required (not done here by rule): integrator merges
     `agent-5/fix11` into `main`; keep `ps4-fake-pkg-v2.1` immutable as the historical
     tag and publish a successor tag/release for this rebuilt package
     (`5cbfb73b...`, or a final rebuild after merge); upload to the official release
     channel is outside owner scope.
4. **Inherited stale pins fixed.** The a30 swap to the uniform720 manifest broke
   host tests/evidence that still expected the e10 `action` manifest `1df0c144...`
   (165,744 B, 18 copy/1 remux/66 transcode, 376,766,973 B): updated `test_build_movie_pack`,
   `runtime_tests.cpp`, `test_bundle_reference`, p34 budget/evidence/footprint model,
   av-cue dossier and docs (`video_runtime.md`, `movie_preparation.md`,
   `performance_baselines.md`, `performance_tuning.md`, `release_signoff.md`, new
   `packaging.md` section 10).
5. **Known residual host-path surface (documented, not sanitized).** The lock-staged
   repo metadata still contains **9 unique repo files / 179 authoring-path tokens**,
   which become **11 staged PKG payloads / 181 tokens** because
   `prepared_movies_manifest.json` is staged 3 times (analysis/video, assets, movies):
   `analysis/video/video_inventory.json` 91, `analysis/fonts/font_inventory.json` 79,
   `analysis/ui/inputs/p44/ui_nav_rules.json` 2, `data/gameplay/diagnostics.json` 2,
   `analysis/fonts/font_atlas_fragment.json` 1, `analysis/fonts/font_fragment.json` 1,
   `analysis/gameplay/blueprint_probe.json` 1, `analysis/video/prepared_movies_manifest.json`
   1 (×3 copies), `data/config/save_schema.json` 1 (matches helper a6's 11-payload/181-token
   count). Sanitizing requires regenerating committed derived manifests, the lock and
   downstream pins; recorded as residual rather than silently rewritten. ELF, eboot,
   oelf and `reproduce.sh` carry zero host-path tokens (below).
6. **Helper contributions integrated as evidence (not merged as code):**
   - agent-50 (`origin/agent-50/help-fix11` @ `7abf85c7`,
     `reports/helpers/fix11-agent-50.md`): H1/H2 baseline reproduction and clean
     rebuilds of `5ad3c14a`/tag `35e15dee`; lock repo entries 182/182 byte-exact at
     owner head and at main+owner merge tree `6f762be0`; 47/47 inputs, 7/7 shaders,
     manifest copies pass; negative controls; author-absolute `-in` reproduces
     canonical eboot `38ff5b9e`, relative `-in` gives path-free `438d8177` for the
     canonical-size ELF; bundle payload bytes were absent on their RDP (covered by this
     owner run's real-payload lock verify).
   - agent-6 (`origin/agent-6/help-fix11` @ `07c354f3`,
     `reports/helpers/fix11-agent-6.md`): H4 RuntimeEngine wiring audit (branch present
     vs tag/main absent; canonical ELF 87 RE symbols vs tag 0), clean main merge and
     87 tests, lock 321/321 with 8/8 negative controls, canonical v2.1 delta = 25
     `data/gameplay` JSONs; flagged the residuals listed in Finding 5 and the
     direct-`package_full.py` / provided-ELF caveats below.
   - agent-60 (`origin/agent-60/help-fix11` @ `26e96902`): H3 lineage and merge-outcome
     audit, original-input chain verification, stale-pin scan, canonical PKG host-path
     surface, c363 test-breakage diagnosis.
   - agent-23 (`origin/agent-23/help-fix11` @ `d122ac34`): independent implementation
     and verification of path-free `create-fself`, `pkg_report_sha256` fix, portable
     reproduce and `verify_provenance.py` fixture replay.
7. **Remaining non-blocking caveats.** (a) The build wrapper enforces the lock in
   full mode and is fail-closed, but the low-level `scripts/ps4/package_full.py --mode
   full` still accepts legacy ambient `--extra-file-list`/`--shader-dir` without
   `--packaging-lock` if called directly (dev path; not used by the release wrapper or
   this rebuild). (b) When a prebuilt `PS4_ELF` is supplied, `build-info.txt` records
   the packaging checkout HEAD as `repo_commit_at_build` (`elf_origin=provided-elf`
   distinguishes it); the declared rebuild here is `elf_origin=built-from-source`.
   (c) The copied OpenOrbis toolchain tree carries no git/version marker, so
   `build-info.txt` honestly records `openorbis_version=unknown` /
   `openorbis_sha256=unknown`; this run's toolchain was copied from agent-12's working
   checkout (helper a50 separately verified its pinned OpenOrbis v0.5.4 tarball
   `3c7cd5bb...` for the independent baseline rebuild). (d) Console hardware boot/crash re-test remains
   PENDING (no console); this task fixes release provenance and the package built
   here still awaits hardware verification, as do all 12 console gates.

## Changes

Branch `agent-5/fix11` cumulative delta vs merged base `a5a08b56`: 37 files,
+4,303/−408 (tooling/lock/evidence in `34698075`, evidence/perf/doc refresh in C1
`a780bf3f`, final docs/evidence/report in the top commit; `docs/`, `reports/`,
`tests/`, `tools/`, `analysis/perf/` and `scripts/` are **not** in the lock's
repo-origin set, so these commits do not alter packaging inputs).

- New: `scripts/ps4/packaging_lock.py` (682 lines: lock load/schema validation,
  fail-closed verification of extras/shaders/prepared manifest/font fragment,
  materializer records, `verify`/summary CLI); `analysis/packaging/release_inputs.lock.json`
  (2,287 lines); `analysis/packaging/shaders/gnm/*.sb` (7) + `shader-manifest.json`.
- Packaging/provenance: `scripts/ps4/package_full.py`,
  `scripts/ps4/ci/build-ps4-full-package.sh`, `scripts/ps4/ci/write_reproduce.py`,
  `tools/ps4/release_gate/verify_p30_release.py`.
- Tests/evidence refresh for uniform720 and provenance:
  `tests/assets/test_build_movie_pack.py`, `tests/runtime/runtime_tests.cpp`,
  `tests/ps4/test_bundle_reference.py`, `tests/ps4/test_p30_release_verifier.py`,
  `tests/ps4/test_p34_ps4_build_evidence.py`, `tests/ps4/test_p34_resolution_budget.py`,
  `tests/rev/test_av_cue_dossier.py`, `tools/ps4/perf/p34_resolution_budget.py`,
  `tools/ps4/perf/memory_footprint_model.py`,
  `analysis/perf/{memory_footprint_model,p34_agent34_resolution_budget,p34_ps4_build_evidence}.{json,md}`,
  `analysis/rev/av_cue_functions.json`, `docs/rev/av_cue_dossier.md`.
- Docs: `docs/ps4/packaging.md` new section 10 (what is declared, fail-closed
  provenance/path-free eboot, clean rebuild table, canonical/residual surface);
  `docs/ps4/release_signoff.md` (fix11 row + stale p95 canonical-manifest clause
  corrected); `docs/architecture/video_runtime.md`, `docs/ps4/movie_preparation.md`,
  `docs/ps4/performance_baselines.md`, `docs/ps4/performance_tuning.md`.
- Evidence committed under `reports/evidence/fix11/agent5/`: `lock_verify.json`,
  `verify_fix11_successor.json` + `.log`, `negative_controls_summary.json`,
  `package-report.json`, `build-info.txt`, `reproduce.sh`,
  `out_successor_SHA256SUMS.txt`, `release-manifest.json`, `release_SHA256SUMS.txt`,
  `host_path_scan.json`, `build.log`, `lock_tamper_negative.log`,
  `wrapper_neg_dirty.log`, `wrapper_neg_commit.log`. `.gitattributes` adds
  `reports/evidence/fix11/agent5/** -text` so the committed evidence keeps the exact
  bytes/hashes recorded in `build-info.txt`, `SHA256SUMS.txt` and the verifier JSON
  (CRLF/LF not normalized); the five `.log` files are force-added because `.gitignore`
  ignores `*.log` by default (other evidence dirs do the same).
- Report: `reports/tasks/fix11.md` (this file).

## Verification

All commands below were run on this RDP on 2027-01-01 against the pushed base
`34698075` and C1 `a780bf3f`; the clean build ran in detached worktree
`D:\fix11\clean_wt` at `a780bf3f77d9eee62f098e61fd3b30e3cee55ae6` with clean status.

1. **Declared lock verification against real payloads** (v2 bundle assets downloaded from
   the `bundle-uniform720-v2` GitHub release, 102 assets / 2,564,463,802 B with per-asset
   SHA-256 verification; 47 `.r8` atlas pages 49,283,072 B copied from agent-12's
   extraction; OpenH264/OpenGNM libs+headers from agent-45/agent-12):
   ```
   python scripts/ps4/packaging_lock.py verify --lock analysis/packaging/release_inputs.lock.json --repo-root . --bundle-dir D:/fix11/bundle_v2 --inputs-root D:/fix11/a22/runtime_inputs --out D:/fix11/lock_verify.json
   [packaging-lock] verified analysis/packaging/release_inputs.lock.json sha256=57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70 extras=314 shaders=7 repo=182 bundle=85 inputs=47 total_bytes=191388946
   ```
   exit 0; `lock_verify.json` records origins/counts/totals.
2. **Clean full rebuild** (Git Bash, `MSYS2_ARG_CONV_EXCL='-D'`, `PS4_PACKAGE_MODE=full`,
   `PS4_BUNDLE_DIR=D:/fix11/bundle_v2`, `PS4_INPUTS_ROOT=D:/fix11/a22/runtime_inputs`,
   `PS4_RENDER_PS4_GNM=ON`, `PS4_VIDEO_ENABLE_OPENH264=ON`, pinned OpenGNM/OpenH264
   include/library paths, `OO_PS4_TOOLCHAIN=.../OpenOrbis/PS4Toolchain`,
   `PS4_OUT_DIR=D:/fix11/out_successor`, `PS4_BUILD_ROOT=D:/fix11/build_root`; script
   `work/fix11/run_build.sh` invoking `scripts/ps4/ci/build-ps4-full-package.sh`):
   `[243/243] Linking CXX executable bin\drunken_goddess` → `[package-full] mode=full
   dry_run=false status=ok` → `pkg_validate: 28 [OK] ... 0 [FAIL]` →
   `pkg_extract: verified 421/421 staged inner-PFS files` → `[write-reproduce] wrote
   D:\fix11\out_successor\reproduce.sh` →
   `[ps4-full-package] full package complete (mode=full, 28 pkg_validate checks OK,
   extract hashes verified, checksums written)`, `BUILD_RC=0`.
   `build-info.txt` key fields: `repo_commit_at_build=a780bf3f...`, `repo_head=a780bf3f...`,
   `repo_tree_dirty=0`, `elf_origin=built-from-source`,
   `create_fself_input_path=drunken_goddess.elf`, `pkg_report_sha256=fc5b75a7...`
   (= sha256 of `package-report.json`), `packaging_lock_sha256=57b81492...`,
   `packaging_inputs_verified=true`, `extra_asset_file_count=321`,
   `extra_asset_total_bytes=191388946`, `prepared_movies_manifest_sha256=370f53cf...`,
   `shader_manifest_sha256=456d857f...`, `bundle_reference_label=bundle-uniform720-v2`,
   `bundle_packs=10`, `bundle_entries=2681`, `bundle_loose_entries=85`,
   `bundle_pack_bytes=2444803422`, `bundle_loose_bytes=118386369`,
   `bundle_total_bytes=2563189791`, `bundle_budget_compliant=true`,
   `render_ps4_gnm=ON`, `video_enable_openh264=ON`, `pkg_validate_ok_checks=28`,
   `pkg_extract_matched_files=421`. Determinism: ELF/eboot/oelf are byte-identical to the
   earlier clean rebuild at `34698075` (`881542f9`/`c7fe8be1`/`d1cd4a91`); that run
   observed PKG `a1191098...`, report `074fbe92...`, reproduce `d57558cc...`,
   build-info `00a8d6b2...`; PKG/report/build-info/reproduce hashes change per run
   because they embed timestamps/repo-commit pin (`5cbfb73b...`/`fc5b75a7...`/
   `a21dc0f8...`/`147eaa87...` here).
3. **Single-file stage + release verifier** (`make_stage_single.py` built
   `D:/fix11/release_stage_single` with hardlinked PKG + metadata + `release-manifest.json`
   + `SHA256SUMS.txt`):
   ```
   python tools/ps4/release_gate/verify_p30_release.py --release-dir D:/fix11/release_stage_single --reference-dir analysis/bundle_v2 --full-pkg D:/fix11/out_successor/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expected-sha256 5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e --expected-bytes 2785411072 --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out .../verify_fix11_successor.json --verbose
   [p30-verify] PASS mode=release checks=171/171 failed=0 errors=0 warnings=0
   ```
   Provenance checks present and passing: `provenance.reproduce_repo_commit`,
   `provenance.repo_commit_match`, `provenance.reproduce_packaging_lock`,
   `provenance.reproduce_inputs_root`, `provenance.reproduce_render_gnm`,
   `provenance.reproduce_openh264` (plus `reproduce.no_build_host_paths` and all
   build-info checks inside the 171).
4. **Negative controls — all rejected:**
   | control | rc | observed |
   |---|---:|---|
   | `dirty_tree` (build-info `repo_tree_dirty=1`) | 1 | FAIL 154/155; failed `build_info.repo_tree_dirty` |
   | `report_sha_is_pkg_sha` (legacy `pkg_report_sha256`) | 1 | FAIL 154/155; failed `build_info.pkg_report_sha256.match` |
   | `reproduce_host_path` | 1 | FAIL 154/155; failed `reproduce.no_build_host_paths` |
   | `reproduce_commit_mismatch` | 1 | FAIL 152/154; failed `reproduce.repo_commit_recorded`, `provenance.reproduce_repo_commit` |
   | `inputs_not_verified` | 1 | FAIL 154/155; failed `build_info.packaging_inputs_verified` |
   | tampered lock SHA (1 hex char) | 2 | `error: packaging lock verification failed (2 problem(s)): extra[...font_atlas_000.r8] ... sha256 ... != locked ...; atlas page ... != fragment ...` |
   | wrapper with untracked `dirty_probe.txt` | 1 | `ERROR: PS4_PACKAGE_MODE=full requires a clean checkout at the declared commit ... Dirty paths: ?? dirty_probe.txt` (checkout clean afterwards) |
   | wrapper with `PS4_REPO_COMMIT=0000...` | 1 | `ERROR: PS4_REPO_COMMIT=0000... does not match checkout HEAD=a780bf3f...` |
5. **Host-path scan** (`reports/evidence/fix11/agent5/host_path_scan.json`):
   ELF/eboot/oelf contain 0 `D:/fix11` / `C:/dgps4` / `/d/fix11` / `dgps4-a*` tokens;
   eboot and oelf contain exactly 1 occurrence of the bare relative string
   `drunken_goddess.elf` (from relative `-in`), no drive-absolute path (3 loose-regex
   `[A-Za-z]:[\/]` byte matches are 2 x86 code byte sequences and the literal
   `asset://`); `reproduce.sh` has 0 host-path matches on all lines (active and
   comments) and pins `repo_commit_at_build=a780bf3f...`; `build-info.txt` intentionally
   records build-time env dirs (release metadata outside the PKG).
6. **Unit tests** (C1 worktree, `python -m unittest tests.ps4.test_p34_compare
   tests.ps4.test_p34_ps4_build_evidence tests.ps4.test_p30_release_verifier
   tests.ps4.test_bundle_reference tests.assets.test_build_movie_pack
   tests.ps4.test_p34_resolution_budget tests.rev.test_av_cue_dossier`): `Ran 150 tests
   in 10.653s — OK (skipped=3)`.
7. **Main/tag check:** `origin/main=c51e21314b54c6527e39877aeffbe926511fe54d` and
   `ps4-fake-pkg-v2.1=35e15deebadc136b9ad76ed51be3d407c6d2afa2` contain 0
   `runtime_engine` files/CMake lines; `git merge-tree --write-tree origin/main a780bf3f`
   → rc 0, tree `e4c6ef0bf3bec06df25fcbd0b6e348c4dc52f579`, 0 conflicts.

## Handoff / Next steps

- **Integrator (agent-1/agent-2):** merge `agent-5/fix11` into `main` (clean merge-tree
  `e4c6ef0b`, 0 conflicts, preserves main-only agent-kit/board/parity files); after merge
  decide the release tag: keep `ps4-fake-pkg-v2.1` (`35e15dee`) immutable as historical
  and tag a successor from the merged fix11 build (e.g. publish the rebuilt
  `5cbfb73b...` package or rebuild once more from the merged `main` HEAD and publish
  those hashes via the official release channel; agent-5 cannot push `main`, move tags,
  or upload). `reports/tasks/fix11.md` links the canonical build evidence.
- **Physical PS4 crash re-test (console owner):** re-test the successor package
  (`5cbfb73b...`, 2,785,411,072 B; or the post-merge rebuild) on hardware. It includes
  RuntimeEngine, GNM+OpenH264 ON, uniform720 manifest `370f53cf...`, p16 delta, and a
  path-free eboot; hardware boot remains PENDING here (no console).
- **Optional follow-ups (non-blocking, documented residuals):** sanitize the 11 staged
  committed metadata payloads carrying 181 historical authoring-path tokens by
  regenerating derived manifests + lock + downstream pins; make direct
  `package_full.py --mode full` require `--packaging-lock` (or print a prominent
  unlocked warning) to close the legacy dev bypass used by neither the wrapper nor this
  build; record OpenOrbis version/sha in CI-provided env so `build-info.txt` does not say
  `unknown`; for provided-ELF builds record the ELF's own source provenance next to the
  packaging checkout HEAD.
- **Helper branches for reference (not merged):** `origin/agent-50/help-fix11`
  (`7abf85c7`), `origin/agent-6/help-fix11` (`07c354f3`), `origin/agent-60/help-fix11`
  (`26e96902`), `origin/agent-23/help-fix11` (`d122ac34`) with their reports under
  `reports/helpers/fix11-agent-*.md`.

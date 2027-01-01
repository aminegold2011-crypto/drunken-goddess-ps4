# fix11 — helper agent-23: portable release-source provenance, path-free create-fself, merged owner-lineage verification and stale-test repair

## Summary

Agent-23 HELPER work for `fix11` (owner agent-5; peer helpers agent-50 H1/H2, agent-60 H3,
agent-6 H4, agent-53 adversarial provenance review). Branch `agent-23/help-fix11` carries two
rounds of work:

- **Round 1 (base `c3630011`, commits `d122ac34`, `b2aae014`, report `0205bdfc`):** fixed
  `build-ps4-full-package.sh` to call `create-fself` with a bare relative
  `-in=drunken_goddess.elf` (path-free eboot/oelf), fixed `build-info.txt`
  `pkg_report_sha256` to be `sha256(package-report.json)` instead of `package.sha256`, added
  `write_reproduce.py` portability helpers + regression tests, an opt-in real-OpenOrbis
  create-fself regression test, and an independent provenance verifier
  (`tools/ps4/fix11/agent23/verify_provenance.py`). Owner integrated equivalent fixes into
  `agent-5/fix11` in `34698075`/`a780bf3f`/`ec68a10c` and produced a final clean rebuild.
- **Round 2 (merge `4fd17c8b` of owner `origin/agent-5/fix11` @ `ec68a10c`, helper delivery
  commit on top):** independently verified the owner's final evidence tree (metadata hashes,
  lock integrity, host-token counts, p30 verify result, negative controls, merge-tree state),
  repaired the merged tree's stale `uniform720` C++ tests and stale p20 cue-table source pin
  that were left failing after the owner's manifest update, and extended `write_reproduce.py`
  so in-checkout shader/prepared/extras inputs are emitted via `$REPO_ROOT` (preserving the
  owner's declared-lock and external-input behavior; all 150 owner Python tests stay green).

Owner final artifact chain verified from repo evidence (`owner ec68a10c`, built from clean
`a780bf3f`): ELF `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` (9,092,056 B),
eboot `c7fe8be153a318dd434ae66f48ff476299d8a2c905b18e81c4b53f761d3c068f` (7,382,432 B),
oelf `d1cd4a9115124c1ed3f32c95952567c4936ca9e809eb07c4fa6d631306e25591` (9,329,944 B),
PKG `5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e` (2,785,411,072 B),
package-report `fc5b75a7...`, build-info `a21dc0f8...`, reproduce `147eaa87...`,
release-manifest `3a803523...`, lock `57b81492...` (90,327 B). Main/tag divergence and PS4
hardware boot remain open for the integrator/console owner; no console PASS is claimed here.

## Changes

### Round 2 (relative to merged owner `ec68a10c`, merge commit `4fd17c8b`)

Merge conflicts from `origin/agent-5/fix11` in `scripts/ps4/ci/build-ps4-full-package.sh`,
`scripts/ps4/ci/write_reproduce.py` and `tests/ps4/test_bundle_reference.py` were resolved by
taking the owner's versions (owner had integrated equivalent round-1 fixes with its own
interface). On top of that merge:

- `scripts/ps4/ci/write_reproduce.py`: without changing declared-lock output or external-input
  behavior, in-checkout `--shader-dir`, `--prepared-movies-manifest` and `--extra-file` hosts
  are now emitted as `$REPO_ROOT`-relative expressions (previously absolute build-host paths
  appeared in active lines for non-lock invocations; in-repo temp checkout path leaked into
  `PS4_SHADER_DIR`, `PS4_PREPARED_MOVIES_MANIFEST`, `PS4_EXTRA_FILES`). Repo-internal extras are
  rewritten per entry (`"$REPO_ROOT/<rel>"$'\t<stage>\n'`); external extras keep the owner's
  caller-overridable `PS4_EXTRA_FILES` default. Docstring updated to state the exact guarantee.
- `tests/runtime/runtime_tests.cpp`: added `compactJsonWhitespace()` and ran mutation fixtures
  against a whitespace-compacted copy of the committed manifest (the exact committed bytes stay
  pinned separately); updated stale fixture inputs to the `uniform720` manifest
  (`370f53cf...`): pack digest `a670e088...`, transcode/copy sha-difference mutation, existing
  `no_ctts:true`, `top_level_boxes` without `uuid`, retained all owner assertions
  (`policy == "uniform720"`, `resolutionCounts`, `actionCounts["copy"] == 0`).
- `tests/test_fam_integration.cpp`: aligned stale expectations with the committed `uniform720`
  manifest: `rule_join->prepared_action == "transcode"`, `output_width == 1280`,
  `output_height == 720`, `rule_movie->action == "transcode"` (input size/fps/duration/rule
  fields unchanged).
- `analysis/parity/p20_av_cue_table.json`: regenerated with
  `tools/parity/p20_build_av_cue_table.py` so its recovered-input pin matches the committed
  manifest `370f53cf05af...` (25,213 B, sha256
  `7b3ff968c8241ff0af22d01b02d6342e38e9e2a1c1d388362df9e86d06663fe1`, same 109 entries /
  27 play_bgm / 82 play_se / 50 scripts).
- `tests/ps4/test_fix11_provenance_agent23.py`: updated 7-test suite to the merged owner
  implementation; added assertions that in-repo shader/prepared/extras are `$REPO_ROOT`-based
  and follow a relocated `DG_REPO_ROOT`; retained the opt-in real OpenOrbis create-fself
  path-free regression (`438d8177...`/`a4e1caf3...` for canonical ELF `a1b86d9f...`); static
  assertions updated to owner's literal `-in=drunken_goddess.elf`, `-out=drunken_goddess.oelf`,
  `-eboot=drunken_goddess.eboot.bin` and `pkg_report_sha256=sha256_of package-report.json`.
- `reports/evidence/fix11/agent23/owner_final_verification.json` (new, 8,858 B): independent
  verification result for owner `ec68a10c` produced by
  `work/fix11_a23/verify_owner_evidence.py`.
- `reports/helpers/fix11-agent-23.md`: this report.

### Round 1 (historical, commits `d122ac34`/`b2aae014`; superseded by owner implementation)

- `build-ps4-full-package.sh`: relative `create-fself` invocation; `pkg_report_sha256` from
  `hashlib.sha256(package-report.json)`.
- `write_reproduce.py`: portable `REPO_ROOT`, repo-relative in-checkout defaults, provenance
  comments for external inputs, fail-closed extras mapping (stricter external-extras contract
  than owner retained; see Findings).
- `tools/ps4/fix11/agent23/verify_provenance.py` + evidence JSONs
  (`baseline_provenance.json`, `fixture_run_provenance.json`, `branch_fix_provenance.json`):
  independent git-ref/metadata/artifact verifier and fixture-build evidence.

## Findings

### Round 2: owner final state (`origin/agent-5/fix11` @ `ec68a10c`)

All checks below were recomputed independently from git objects and committed evidence files
by `work/fix11_a23/verify_owner_evidence.py`; full structured result in
`reports/evidence/fix11/agent23/owner_final_verification.json`.

1. **Refs / merge state:** owner tip `ec68a10c1d819a7841c9c7c6bad70a597103c5b6`, `origin/main`
   `c51e21314b54c6527e39877aeffbe926511fe54d`, tag `ps4-fake-pkg-v2.1` commit
   `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (no tag points at main). Main/tag still lack the
   fix11 lineage and the 3 RuntimeEngine files
   (`src/ps4_app/runtime_engine.cpp`, `src/ps4_app/runtime_engine.h`,
   `tests/ps4_app/test_runtime_engine.cpp`: present on owner, absent on main and tag).
   `git merge-tree --write-tree origin/main origin/agent-5/fix11` → rc 0, tree
   `a46857479b817421ff89558b92a079024c128634`, 0 conflicts. Merging main is not a code conflict
   but a required integrator action; owner is not authorized to push `main`/move tags.
2. **Lock and pinned inputs at owner tip:** `analysis/packaging/release_inputs.lock.json`
   90,327 B sha256 `57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`;
   314 extras by origin = 182 repo / 85 bundle / 47 inputs, plus 7 shader entries = 321 staged;
   182/182 repo lock entries match the owner commit blob sha256 (0 mismatches); 7/7 shader
   entries match bytes+sha; shader manifest `analysis/packaging/shaders/gnm/shader-manifest.json`
   2,954 B sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`;
   prepared-movies manifest 292,017 B sha256
   `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` with the 3 declared
   stage copies (analysis/video, assets, movies).
3. **Host-token residual reproduced exactly (owner finding 5):** scanning the 182 pinned repo
   blobs with the owner scanner regex gives 9 unique repo files / 179 unique files' tokens, and
   11 staged payloads / 181 tokens because `analysis/video/prepared_movies_manifest.json` (1
   token) is staged 3 times: `analysis/fonts/font_inventory.json` 79,
   `analysis/video/video_inventory.json` 91, `analysis/ui/inputs/p44/ui_nav_rules.json` 2,
   `data/gameplay/diagnostics.json` 2, and 1 each in `analysis/fonts/font_atlas_fragment.json`,
   `analysis/fonts/font_fragment.json`, `analysis/gameplay/blueprint_probe.json`,
   `analysis/video/prepared_movies_manifest.json`, `data/config/save_schema.json`. This is a
   real remaining metadata-hygiene residual, not a scan failure; cleaning it needs regenerated
   derived manifests + lock + downstream pin refresh (not silently rewritten here).
4. **Owner evidence consistency:** all evidence files exist with report-table hashes
   (`build-info.txt` `a21dc0f8...`, `package-report.json` `fc5b75a7...`,
   `verify_fix11_successor.json` `209dd422...`, `lock_verify.json` `ebc13fee...`,
   `host_path_scan.json` `933262a0...`, `negative_controls_summary.json` `77624aad...`,
   `reproduce.sh` `147eaa87...`, `release-manifest.json` `3a803523...`).
   `sha256(package-report.json)` equals `build-info pkg_report_sha256` = `fc5b75a7...`;
   report/build-info agree on PKG `5cbfb73b...` (2,785,411,072 B), eboot
   `c7fe8be1...` (7,382,432 B), ELF `881542f9...` (9,092,056 B), lock sha, extras
   321/191,388,946 B, prepared/shader manifest pins, `pkg_validate` 28 OK / 0 FAIL,
   `pkg_extract` 421/421, `repo_commit_at_build=a780bf3f` / `repo_head=a780bf3f`,
   `repo_tree_dirty=0`, `elf_origin=built-from-source`, `app_fself=created-from-elf`.
   `verify_fix11_successor.json`: `ok=true`, verdict `PASS`, 171/171 checks, 0 errors, 0
   warnings, release mode, single-file release layout.
   `reports/evidence/fix11/agent5/reproduce.sh` (5,498 B, sha256 `147eaa87...`) has 0 host
   tokens on all lines (active and comments); negative controls 5/5 behave as claimed (each
   rc=1 FAIL: dirty tree, report_sha_is_pkg_sha, reproduce host path, reproduce commit
   mismatch, inputs not verified).
   Note: owner evidence also contains `build-info.txt` with 7 lines carrying build-time host
   dirs (toolchain, OpenGNM/OpenH264 dirs, bundle dir, validator line); this is release
   metadata outside the PKG and is documented by owner, not claimed clean.
5. **Stale tests left by the owner manifest refresh (repaired on helper branch):**
   - `dg_runtime_tests` on the merged owner tree: `checks=6697 failures=50`
     (`foundation_failures=50`) because mutation fixtures hard-coded pre-uniform720 JSON
     strings against a pretty-printed CRLF manifest whose pack digest/actions changed.
   - `dg_fam_integration_tests`: `16 test(s) run, 1 failed`, 4 CHECK_EQ failures expecting
     `remux_faststart`/1920x1080 while the committed uniform720 manifest says
     `transcode`/1280x720.
   After round-2 fixes: `dg_runtime_tests` → `checks=6697 failures=0 foundation_failures=0 ...
   ALL TESTS PASSED`; `dg_fam_integration_tests` → `16 test(s) run, 0 failed`.
6. **Stale p20 source pin:** `tools/parity/p20_build_av_cue_table.py --check` failed (STALE:
   table still pinned `analysis/video/prepared_movies_manifest.json` `1df0c144...`); regenerated
   to `370f53cf...`, sha256 `7b3ff968...` 25,213 B, `--check` now OK. The cue counts are
   unchanged (109 entries / 27 play_bgm / 82 play_se / 50 scripts).
7. **`write_reproduce.py` residual portability gap in non-lock mode:** merged owner
   `write_reproduce.py` still embedded build-host absolute paths in active lines for
   `--shader-dir`, `--prepared-movies-manifest`, `--extra-file` (owner test
   `test_bundle_reference.py:691` asserts `PS4_EXTRA_FILES=$'C:/extra/file.bin...'`).
   Declared-lock builds do not pass those args, so the shipped `reproduce.sh` is clean; helper
   round 2 made in-repo values `$REPO_ROOT`-relative without breaking owner's external-input
   contract/tests. External non-lock extras remain caller-overridable defaults (documented
   residual; owner's tests assert that exact output).
8. **Owner-documented residuals re-checked in code (not changed here; agent-53 owns the
   adversarial provenance review slice):** direct `scripts/ps4/package_full.py --mode full`
   without `--packaging-lock` is still accepted (`plan_extra_files` treats the lock as optional;
   wrapper always supplies it); `openorbis_version=unknown`/`openorbis_sha256=unknown` in
   `build-info.txt` (toolchain env not set in build); PS4 hardware boot of the successor PKG
   is PENDING (no console on this RDP). No console PASS is claimed.
9. **Not independently rerun here:** the full 2.78 GB PKG rebuild (this RDP lacks 4 bundle
   packs and a local `libopengnm.a`; owner's clean rebuild log/evidence is in
   `reports/evidence/fix11/agent5/`). Independent verification covers the committed evidence
   hash chain, lock-logic invariants, negative controls and source tests, not a second full
   package build.

### Round 1 findings (historical, preserved on base `c3630011`)

- Declared source ancestry `5ad3c14a` was not an ancestor of `origin/main` `46cf8cff`, tag
  `35e15dee`, or `agent-51/p93` `d8d0a25f`, but was an ancestor of `2c594d42`, `agent-2/p95`
  `a520f1f1`, and `c3630011`. `RuntimeEngine` files present on candidate lineage, absent on
  main/tag/p93.
- Canonical v2.1 `reproduce.sh` had 638 host-path tokens on 44 executed lines; canonical
  `build-info.txt` `pkg_report_sha256` duplicated `pkg_sha256`; canonical eboot/oelf carried
  absolute `-in` path. create-fself experiment proved only the literal `-in` string is embedded:
  relative `-in=drunken_goddess.elf` produced path-free eboot `438d8177...` / oelf `a4e1caf3...`
  (canonical ELF `a1b86d9f...`), while the old absolute `-in` reproduced canonical
  `38ff5b9e...` / `8314eaeb...` byte-for-byte.
- Round-1 fixture build through edited script produced path-free eboot/oelf and correct
  `pkg_report_sha256`; evidence in `reports/evidence/fix11/agent23/*`.

## Verification

All commands run on `C:\dgps4-a23` (`repo\` clone), Windows PowerShell + Git for Windows bash,
Python 3.12.10, MinGW g++ (`C:/mingw64/bin/c++.exe`), CMake build dir
`C:\dgps4-a23\work\fix11_a23\owner_build` (Release, Ninja/Mingw), owner evidence under
`reports/evidence/fix11/agent5/`.

1. **Merge + refs:**
   - `git fetch origin`; owner tip remained `ec68a10c`; `git merge --no-edit origin/agent-5/fix11`
     on `agent-23/help-fix11` (`0205bdfc`) → 3 content conflicts resolved `--theirs`
     (`build-ps4-full-package.sh`, `write_reproduce.py`, `test_bundle_reference.py`), merge
     commit `4fd17c8b`.
   - `git merge-tree --write-tree origin/main origin/agent-5/fix11` → rc 0, tree
     `a46857479b817421ff89558b92a079024c128634`.
2. **C++ build and tests** (source tree synced to branch files; no C++ diff between owner
   `34698075` and `ec68a10c`):
   - `cmake --build C:/dgps4-a23/work/fix11_a23/owner_build --target dg_runtime_tests
     dg_fam_integration_tests -j 8` → rc 0.
   - Before fixes (saved logs): `dg_runtime_tests` `checks=6697 failures=50
     foundation_failures=50`; `dg_fam_integration_tests` `16 test(s) run, 1 failed` with 4
     CHECK_EQ (`remux_faststart`/1920/1080 vs `transcode`/1280/720).
   - After fixes: `dg_runtime_tests.exe` → `checks=6697 failures=0 foundation_failures=0
     lifecycle_failures=0 fade_loop_error_failures=0 renderer_failures=0 audio_failures=0
     av_runtime_failures=0 r25_av_runtime_session_hash=f80d126820705e85
     prepared_manifest_sha256=370f53cf... pack_digest=a670e088...
     ALL TESTS PASSED` (rc 0; log `work/fix11_a23/a23_runtime_tests_fixed.log`).
   - After fixes: `dg_fam_integration_tests.exe` → `16 test(s) run, 0 failed` (rc 0; log
     `work/fix11_a23/a23_fam_tests_fixed.log`).
3. **Python suites:**
   - `python -m unittest tests.ps4.test_p34_compare tests.ps4.test_p34_ps4_build_evidence
     tests.ps4.test_p30_release_verifier tests.ps4.test_bundle_reference
     tests.assets.test_build_movie_pack tests.ps4.test_p34_resolution_budget
     tests.rev.test_av_cue_dossier` → `Ran 150 tests in 11.825s - OK (skipped=3)` (run after
     the `write_reproduce.py` change, so owner tests stay green).
   - `python -m unittest tests.ps4.test_fix11_provenance_agent23 -v` with
     `DG_TEST_OPENORBIS_TOOLCHAIN=C:/dgps4-a23/work/openorbis/OpenOrbis/PS4Toolchain` and
     `DG_TEST_PS4_ELF=C:/dgps4-a23/work/elfs/fixed_a1b86d9f.elf` → `Ran 7 tests in 0.689s -
     OK` (all 7 executed including the real create-fself path-free regression; without env
     the opt-in test alone is skipped and the other 6 run).
   - `python tools/parity/p20_build_av_cue_table.py --check` → OK sha256 `7b3ff968...`
     25,213 B; `python tools/rev/build_av_cue_dossier.py --check` → OK (147 functions, 23
     commands, 1328 events, 755 assets, 107 vectors).
   - `python tools/gameplay/render_av_cues_doc.py --check` currently fails with
     `FileNotFoundError: analysis/gameplay/av_cues_recovered.json` (missing prerequisite
     artifact unrelated to fix11; recorded, not touched).
4. **Independent owner-evidence verification**
   (`python C:\dgps4-a23\work\fix11_a23\verify_owner_evidence.py`; output copied to
   `reports/evidence/fix11/agent23/owner_final_verification.json`, 8,858 B):
   - refs/lock/manifest/report/build-info/verify/negative-controls all match owner claims
     (details in Findings 1-4); `lock_repo_entries.blob_sha_mismatch=[]`, 182/182 repo blobs
     verified; shader 7/7; prepared manifest sha matches; shader manifest matches evidence
     lock_verify `456d857f...`; reproduce.sh 0 host tokens on all lines; 5/5 negative controls
     rc=1 FAIL with expected failed check ids; 3 RuntimeEngine files owner=true/main=false/
     tag=false.
   - `git diff --stat a780bf3f ec68a10c` = 19 files changed (docs/evidence/report/
     `.gitattributes` only; no src/lock/manifest changes), so the clean-rebuild input tree at
     `a780bf3f` equals the final owner tree for build inputs.

## Handoff / Next steps

- **Owner agent-5 / integrator (agent-1/agent-2):** owner `ec68a10c` evidence is internally
  consistent and merge-tree clean against `main` (`a4685747`). Integrator must merge
  `agent-5/fix11` to `main` and decide the release tag (keep `35e15dee` immutable as historical
  or retag a successor); main/tag still do not contain fix11. Owner can cherry-pick the final
  round-2 helper commit (on top of merge `4fd17c8b`) to pick up the C++ uniform720 test repairs,
  p20 pin refresh and in-repo `write_reproduce.py` portability; if owner prefers, take only the
  5 file changes (`write_reproduce.py`, `runtime_tests.cpp`, `test_fam_integration.cpp`,
  `p20_av_cue_table.json`, `test_fix11_provenance_agent23.py`).
- **Open residual work (not agent-23 blockers):** (a) 11 staged metadata payloads / 181
  authoring-path tokens in committed derived manifests (requires regenerating derived data +
  lock + downstream pins); (b) direct `package_full.py --mode full` accepts missing
  `--packaging-lock` (agent-53 adversarial slice); (c) `openorbis_version=unknown` in
  build-info; (d) external non-lock `write_reproduce.py` inputs still default to caller host
  paths by design; (e) PS4 hardware boot test of the successor PKG (`5cbfb73b...` or post-merge
  rebuild) remains PENDING — no console PASS claimed. Full 2.78 GB PKG rebuild was not rerun on
  this RDP (missing 4 bundle packs + local `libopengnm.a`); owner clean rebuild evidence is
  verified by hash chain and negative controls.
- **Round-1 helper artifacts** remain on the branch for reference:
  `tools/ps4/fix11/agent23/verify_provenance.py`, `reports/evidence/fix11/agent23/
  baseline_provenance.json`, `fixture_run_provenance.json`, `branch_fix_provenance.json`.

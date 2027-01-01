# fix11 — helper agent-6 (H4): release-source provenance / build-path audit

## Summary

Independent helper audit (agent-6, slice **H4**) of owner **agent-5** branch
`origin/agent-5/fix11` at commit `34698075cef9cf7118be2a74c28396b28ebffd84`
(short `34698075`, detached worktree `C:\dgps4-a6\work\wt_fix11_a6`) against
`origin/main` at `c51e21314b54c6527e39877aeffbe926511fe54d` and against the
original cache (`C:\dgps4-cache\original`) + canonical v2.1 PKG extraction
(`C:\dgps4-a6\work\delivery_a6_finalfresh\extract\uroot`, 418 files, eboot
`38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`).

Slices covered (not duplicating a50 H1/H2 baseline/rebuild, a23 portable code
fixes, or a60 H3 eboot/oelf probe):

1. **Source-pin / RuntimeEngine wiring**: does the declared source `5ad3c14a`
   (and the owner branch) actually contain the RuntimeEngine wiring that the
   canonical ELF contains, while tag `35e15dee` and `origin/main` do not; and
   does merging fix11 into `origin/main` preserve it?
2. **Packaging lock integrity**: committed lock vs git blobs, shaders, real
   payload verification, and fail-closed negative controls.
3. **Lock vs canonical v2.1 payloads**: byte-level and semantic comparison.
4. **Host/build-path surface**: EBoot embed probe, portable `reproduce.sh`,
   build-info/verifier logic review, and host-path scan of lock/staged payloads.
5. **Merge dry run** of `34698075` onto `origin/main`.

### Verdict summary

| Area | Verdict | Key evidence |
|---|---|---|
| Source pin carries RuntimeEngine wiring | **PASS** | `5ad3c14a` and `34698075`: 3 runtime_engine files, 11 files / 105 RuntimeEngine refs, 11 GLSL shaders, `ps4_entry.cpp` 21,405 B with include + `RuntimeEngine engine(`; tag `35e15dee` and `origin/main`: 0 files / 0 refs, 9 shaders, `ps4_entry.cpp` 5,369 B (identical sha to tag) |
| Canonical ELF matches declared lineage, not tag | **PASS** | canonical ELF `a1b86d9f…` (8,561,560 B): **87** `RuntimeEngine` symbols, **101** `RuntimeEngine` strings, **12** `RuntimeStateTelemetry` strings; tag ELF `cbf7fdd3…` (4,212,768 B): **0 / 0 / 0** |
| Merge fix11 into `origin/main` preserves RuntimeEngine | **PASS** | `git merge --no-commit --no-ff 34698075` on `c51e2131`: rc 0, **0 conflicts**, 1,604 staged files; all RuntimeEngine/shader/lock/tool files present; merged tree tests 87/87 OK (skipped=2) |
| Declared packaging lock integrity | **PASS** | lock sha256 `57b81492…2725f70` (90,327 B); 314 extras + 7 shaders = 321 staged, 191,388,946 B; 182/182 repo entries match git blobs; 7/7 shaders match git + manifest + canonical; real verify rc 0; 8/8 negative controls fail closed (rc 2) |
| Lock vs canonical v2.1 payloads | **PASS with pinned delta** | 296/314 extras byte-identical (inputs 47/47, bundle 85/85, repo 157/182). 25 differences are all `data/gameplay/*.json` with identical byte sizes: 23 differ only in `source`; 2 (`diagnostics.json`, `index.json`) differ only in derived census/dataset hashes+bytes. 0 canonical files unaccounted for |
| Host-path removal in EBoot + `reproduce.sh` | **PASS at tool level** | relative `-in=drunken_goddess.elf` → eboot `438d8177…` (6,904,208 B) with 0 drive/dgps4 host strings; absolute-path control embeds 1 drive path; canonical eboot embeds `C:/dgps4-a30/.../drunken_goddess.elf`; generated `reproduce.sh` has 0 host-path lines in 41 active lines |
| Package payload host-path cleanliness | **OPEN (residual)** | lock pins 11 text payloads that still contain **181** authoring host-path tokens (`C:\dgps4-cache…`, `C:/dgps4-cache…`, 6 `pafuhana` refs). Lock JSON itself and the 4 packaging/build scripts are clean (0 tokens) |
| Lock fail-closed in direct `package_full.py` | **OPEN (residual)** | build wrapper enforces the lock in full mode; calling `scripts/ps4/package_full.py --mode full` directly without `--packaging-lock` is still accepted for backward compatibility |
| Rebuilt canonical ELF/PKG pins | **PENDING (owner)** | no source rebuild/PKG produced in this audit; owner must rebuild/package/publish new ELF/PKG hashes for the lock/refreshed data lineage |

No PS4 hardware was used or claimed. All checks are host-side git/ELF/payload
and tool-level probes.

## Findings

1. **Declared source vs tag/main divergence is real and proven at ELF level.**
   - `5ad3c14af19980e608cbaf7f840f82773c52d967` (declared): 2,821 tree files,
     `src/ps4_app/runtime_engine.{cpp,h}`, `tests/ps4_app/test_runtime_engine.cpp`,
     11 files / 105 lines referencing `RuntimeEngine` under `src/`, `tests/`,
     `CMakeLists.txt`, 11 shaders under `src/render/ps4/shaders/`,
     `src/ps4_app/ps4_entry.cpp` = 21,405 B,
     sha256 `a715ed79f6fa07115efd932d25793fe0d7994572796bc5757b3c0c0687ea86e8`,
     includes `ps4_app/runtime_engine.h` and constructs `dg::ps4app::RuntimeEngine engine(`.
   - `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (tag `ps4-fake-pkg-v2.1`):
     0 runtime_engine files, 0 RuntimeEngine refs, 9 shaders,
     `ps4_entry.cpp` = 5,369 B, sha256 `76cb3c47…c524a` (same as `origin/main`).
   - `origin/main` `c51e2131…`: 0 runtime_engine files, 0 RuntimeEngine refs,
     9 shaders, `ps4_entry.cpp` same 5,369 B sha as tag.
   - Owner `34698075…`: 2,966 tree files, 3 runtime_engine files, same 11
     refs/105 lines, same `ps4_entry.cpp` sha `a715ed79…` (byte-identical to
     declared), 11 shaders, plus new committed lock
     `analysis/packaging/release_inputs.lock.json` (absent on declared/tag/main)
     and 7 precompiled shader `.sb` files under `analysis/packaging/shaders/gnm/`.
   - Ancestry: `5ad3c14a` ancestor of `34698075` = true; of `35e15dee` = false;
     of `origin/main` = false. `35e15dee` ancestor of `34698075` = true (tag
     lineage carried into candidate history). `34698075` ancestor of
     `origin/main` = false, so fix11 is not yet on main.
   - ELF probe (`llvm-nm -C` + printable-string scan):
     canonical ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
     (8,561,560 B) has 87 RuntimeEngine symbols, 101 `RuntimeEngine` strings,
     12 `RuntimeStateTelemetry` strings, `runFullFlow`/`openSearch`/
     `beginNewGame`/`attachTelemetry` present; tag ELF
     `cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca`
     (4,212,768 B) has 0 for all of these. Both ELFs contain the same 4
     `/home/runner/work/llvm-project/...` libcxxabi/libunwind strings; these are
     compiler-runtime source paths, not build-host leaks (tag ELF has them too).
   - Consequence: the canonical v2.1 ELF was built from runtime-engine-wired
     source (declared lineage), not from tag `35e15dee`; fix11 branch preserves
     that wiring while adding lock/shaders.

2. **Committed lock is internally consistent and matches the repo tree.**
   - `analysis/packaging/release_inputs.lock.json` at `34698075`: 90,327 B,
     sha256 `57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`,
     schema `dg.ps4-packaging-lock/1`, generated `2027-01-01T04:02:17Z`.
   - Counts: extras 314 (repo 182 / bundle 85 / inputs 47) + shaders 7 = 321
     staged files, total 191,388,946 B (extras 191,386,894 + shaders 2,052);
     legacy TSV rows 313.
   - 182/182 origin=repo entries match git blob size+sha256 at `34698075`;
     7/7 shader entries match repo blobs, committed `shader-manifest.json`, and
     canonical uroot; prepared-movies manifest pinned `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
     (292,017 B) matches repo blob and all 3 declared stage copies; stage paths
     unique (321).
   - Real `packaging_lock.py verify` against clean worktree `34698075` + real
     bundle/inputs hardlink mirrors: rc 0, summary extras=314 shaders=7
     repo=182 bundle=85 inputs=47 total_bytes=191388946.
   - Negative controls (`h4_negative_controls.py`, 8 mutations on the real
     lock/payloads): tampered repo extra sha, tampered bundle extra sha,
     tampered shader sha, tampered counts.extras, tampered prepared-manifest
     sha, missing locked input file, corrupted bundle payload, nonexistent repo
     root — all 8 exit 2 with a specific verification error; positive control
     exits 0. See `negative_controls.json`.

3. **Lock vs canonical v2.1 extraction: localized provenance delta, no
   semantic gameplay drift found.**
   - extras vs canonical uroot: inputs 47/47 identical, bundle 85/85 identical
     (and 85/85 match canonical `assets/video` mirror), repo 157 match / 25
     differ (all `data/gameplay/*.json`, all same byte size as canonical).
   - Of the 25: 23 are JSON-equal to canonical after removing the top-level
     `source` key (e.g. `decks.json`, `drinks.json`, `levels.json`,
     `search_mode.json`, `text.json`, `ui_metadata.json`, …). The remaining 2
     differ in derived metadata only:
     - `data/gameplay/diagnostics.json`: `data.census.bytes` 1,280,887 vs
       canonical 1,304,993; `data.census.sha256` `bd61f6a7…` vs `abc96512…`;
       `data.e08Index.extractedIndexSha256` `1163b513…` vs `6d350bec…`.
     - `data/gameplay/index.json`: `datasets[*].sha256` for 17+ entries differ
       (hashes of the refreshed gameplay files); no non-hash field differs.
   - Interpretation (evidence-backed): owner branch uses the a520
     source-pinned refresh of `data/gameplay/*.json`, while canonical v2.1
     encoded earlier pins/derived hashes. Since `source` fields are embedded in
     the dataset files, derived dataset/index/census hashes change accordingly.
     This means the owner rebuild will **not** be byte-identical to canonical
     v2.1 PKG/ELF and requires fresh published hashes — not a defect, but it
     must be recorded truthfully as the new declared source/data state.
   - Canonical coverage: 0 canonical files are unclassified: 321 lock staged +
     eboot + `assets/manifest.json`/`assets/packs/*` (pinned transitively via
     committed `analysis/bundle_v2/reference.json` + manifest + bundle_lock)
     + `assets/video/*` mirror of locked bundle movies + `sce_module/*` +
     `sce_sys/*` = 418 files. `analysis/bundle_v2/manifest.json` is byte-equal
     to canonical `assets/manifest.json` (sha `e74af7a2…`, 1,131,680 B).
   - Note: my extraction has 418 files; do not reuse an earlier report's 422
     count. All counts here come from the verified local extraction.

4. **Host-path fix verified in EBoot and reproduce output, but package payloads
   still leak authoring host paths.**
   - `h4_fself_probe.py` with OpenOrbis `create-fself.exe`
     (`fb3cfbe5883e5a0827600d9cee24bfe019894c8897cd0a33fe71bbbc50f65718`,
     `--paid 0x3800000000000011`, real `libkernel.so`, `libScePad.so`, etc.):
     - canonical eboot: 6,904,240 B, sha `38ff5b9e…`, string tokens drive=1,
       `dgps4_host`=1 (`C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`),
       `home_runner`=4.
     - relative input run from ELF directory (`-in=drunken_goddess.elf`): eboot
       6,904,208 B, sha `438d8177371f31b20999a993441f80e4d8367d48a06a05ad7ca3b5f91a5c508b`,
       oelf 8,797,288 B sha `a4e1caf39470541f4ad2afd1c8fc53fd78064fff7f26b0a27ed0d9890de69ad6`;
       drive=0, `dgps4_host`=0, `home_runner`=4 (LLVM strings only).
     - absolute-path control (`-in=C:/dgps4-a6/work/fself_a6_probe/abs/drunken_goddess.elf`):
       eboot sha `5ad82e1b…`, drive=1, `dgps4_host`=1, proving create-fself
       embeds the `-in` argument string verbatim; the owner's relative
       `-in=drunken_goddess.elf` invocation removes that embed.
   - `reproduce.sh` generated by owner `write_reproduce.py` for full mode with
     real lock sha and host `--bundle-dir`/`--reference-dir` arguments:
     3,763 B, 41 active lines, **0 active or commented host-path lines**;
     `REPO_ROOT="${DG_REPO_ROOT:-$PWD}"`,
     `PS4_PACKAGING_LOCK='analysis/packaging/release_inputs.lock.json'`,
     bundle/inputs/reference/OpenGNM/OpenH264 injected via required env vars;
     toolchain path not embedded (default `/opt/pacbrew/ps4/openorbis`
     overrideable). Evidence `reproduce_sample_full.sh` +
     `reproduce_host_scan.json`.
   - Lock JSON itself: 0 host tokens. `packaging_lock.py`, `package_full.py`,
     `build-ps4-full-package.sh`, `write_reproduce.py`: 0 host tokens each.
   - **Residual OPEN — 11 lock-staged repo payloads contain 181 authoring
     host-path tokens** (same 11 files/181 tokens are present in canonical
     uroot, so this predates/extends fix11 but remains in the new lock):
     - `analysis/video/video_inventory.json`: 91 (`C:\dgps4-cache\original\...`)
     - `analysis/fonts/font_inventory.json`: 79 (incl. 6 `pafuhana` occurrences;
       `original_root`, `extraction_dir` `C:\dgps4-cache\analysis\fonts`,
       `C:/Users/pafuhana1213/Downloads/...`)
     - `data/gameplay/diagnostics.json`: 2; `analysis/ui/inputs/p44/ui_nav_rules.json`: 2
     - `analysis/fonts/font_atlas_fragment.json`: 1;
       `analysis/fonts/font_fragment.json`: 1;
       `analysis/gameplay/blueprint_probe.json`: 1;
       `data/config/save_schema.json`: 1;
       `analysis/video/prepared_movies_manifest.json`: 1;
       `assets/prepared_movies_manifest.json`: 1;
       `movies/prepared_movies_manifest.json`: 1 (`out_dir` `C:/dgps4-cache/analysis/video_prepared_720`)
     (My regex counts drive-letter paths not preceded by an identifier char, so
     `https://` is not miscounted; earlier informal 180/other counts differed —
     use 181/11 from `h4_audit.json`.)
   - Other repo-wide analysis/data tracked files are not cleaner (149 text
     files / 1,945 tokens scanned across `analysis/`, `data/`, prepared
     manifests); only the 11 above are currently lock-staged into the package.
   - `analysis/bundle_v2/reference.json` (committed, used as reference
     metadata, not lock-staged) contains `validator_line` with
     `C:\dgps4-a4\repo\build\assets\bundle_uniform720\manifest.json`; worth
     cleaning for repo metadata hygiene.

5. **Build wrapper provenance fields behave as intended; two caveats.**
   - Reviewed `scripts/ps4/ci/build-ps4-full-package.sh` at `34698075`:
     full mode requires committed lock, clean git tree unless
     `PS4_ALLOW_DIRTY_TREE=1`, and `PS4_REPO_COMMIT` must equal HEAD; emits
     `repo_commit_at_build`, `repo_head`, `repo_tree_dirty`, `elf_origin`
     (`built-from-source` / `provided-elf` + `elf_input_sha256` /
     `provided-eboot`), `create_fself_input_path=drunken_goddess.elf`,
     `pkg_report_sha256` = sha256(package-report.json) (not PKG hash),
     `packaging_lock*` metadata; `verify_p30_release.py` validates these plus
     active-line host paths in reproduce.sh and provenance cross-checks.
   - Caveat A (OPEN): when an external `PS4_ELF` is supplied, build-info
     truthfully records `elf_origin=provided-elf`, `elf_input_sha256`, and the
     **packaging checkout** HEAD in `repo_commit_at_build`; it does not prove
     the ELF was built from that checkout. For release provenance, the ELF
     must be rebuilt from the declared commit or its actual source commit must
     be recorded separately. Canonical v2.1 build-info had the same structural
     mismatch (`repo_commit_at_build=5ad3c14a` for an ELF built on a30).
   - Caveat B (OPEN): direct `package_full.py --mode full` without
     `--packaging-lock` is still accepted (compat path using `--extra-file-list`);
     wrapper closes it operationally, but any CI/release caller invoking
     `package_full.py` directly can bypass the lock. Recommend a
     release-strict/fail-closed requirement or mandatory lock in full mode.
   - No dedicated unit-test module for `packaging_lock.py` exists on the owner
     branch (`tests/ps4/` has bundle-reference and p30 verifier tests only);
     my 9-case negative-control script can seed owner tests.

6. **Merge dry run is clean and preserves the reconstruction.**
   - Worktree `wt_fix11_merge_a6` at `origin/main` `c51e2131`, `git merge
     --no-commit --no-ff 34698075`: merge rc 0, 0 conflicts, 1,604 staged files,
     diff stat 1604 files changed, +1,862,525 / -6,443 (candidate branch was
     303 commits ahead of main; merge base includes tag lineage).
   - Post-merge presence confirmed: `runtime_engine.cpp/h`,
     `test_runtime_engine.cpp`, `ps4_entry.cpp` (21,405 B), lock JSON, 7 shader
     `.sb`, GLSL shaders, p92 shader manifest, packaging tools, audit doc.
     RuntimeEngine refs in merged tree: 11 files / 105 lines.
   - Merged tree tests: `python -m unittest tests.assets.test_build_movie_pack
     tests.ps4.test_bundle_reference tests.ps4.test_p30_release_verifier` →
     `Ran 87 tests in 11.941s OK (skipped=2)`.

## Changes

All changes are confined to helper branch `agent-6/help-fix11` (base
`origin/main` `c51e2131`); no product code or owner branch was modified.

- `tools/ps4/fix11/agent6/h4_audit.py` — reproducible H4 audit: source-pin
  matrix, RuntimeEngine refs, ELF nm/string scan, lock↔git↔canonical
  comparison, host-path scans; emits one JSON.
- `tools/ps4/fix11/agent6/h4_negative_controls.py` — 1 positive + 8 negative
  lock-verification controls (hardlink mirrors, no mutation of originals).
- `tools/ps4/fix11/agent6/h4_fself_probe.py` — create-fself output string/hash
  comparison.
- Evidence under `reports/evidence/fix11/agent6/`:
  `h4_audit.json` (185,092 B), `negative_controls.json` (9/9 PASS),
  `merge_dryrun.json`, `fself_probe.json`, `reproduce_sample_full.sh`,
  `reproduce_host_scan.json`, `lock_verify_real.json`.
- `reports/helpers/fix11-agent-6.md` — this report.

Exact commands (from `C:\dgps4-a6\repo`, Python 3.12.10, LLVM in
`C:\Program Files\LLVM\bin`):

```powershell
python tools\ps4\fix11\agent6\h4_audit.py --repo C:\dgps4-a6\repo `
  --ref origin/agent-5/fix11 `
  --canonical-root C:\dgps4-a6\work\delivery_a6_finalfresh\extract\uroot `
  --canonical-elf C:\dgps4-a6\work\elf_a1b86d9f.elf `
  --tag-elf C:\dgps4-a6\work\elf_tag_cbf7fdd3.elf `
  --nm "C:\Program Files\LLVM\bin\llvm-nm.exe" `
  --out reports\evidence\fix11\agent6\h4_audit.json

python tools\ps4\fix11\agent6\h4_negative_controls.py `
  --worktree C:\dgps4-a6\work\wt_fix11_a6 `
  --bundle-dir C:\dgps4-a6\work\fix11_a6_inputs\bundle_v2 `
  --inputs-root C:\dgps4-a6\work\fix11_a6_inputs\inputs `
  --out reports\evidence\fix11\agent6\negative_controls.json

python tools\ps4\fix11\agent6\h4_fself_probe.py `
  --out reports\evidence\fix11\agent6\fself_probe.json `
  --file canonical_eboot=... --file relative_eboot=... --file absolute_eboot=... `
  --file relative_oelf=... --file canonical_elf=... --file tag_elf=... `
  --file create_fself=C:\dgps4-a6\work\openorbis_min\bin\windows\create-fself.exe
```

## Verification

- `origin/agent-5/fix11` re-checked before delivery:
  `34698075cef9cf7118be2a74c28396b28ebffd84` (unchanged during audit);
  `origin/main` = `c51e21314b54c6527e39877aeffbe926511fe54d`.
- Original cache fetched/verified earlier in this task: exe sha
  `9c657b78…5aa082` (151,393,064 B), pak `5ce71aed…e12664bb` (592,471,391 B).
- Owner-branch tests (`wt_fix11_a6`): `python -m unittest
  tests.assets.test_build_movie_pack tests.ps4.test_bundle_reference
  tests.ps4.test_p30_release_verifier` → `Ran 87 tests in 10.028s OK
  (skipped=2)`. Merged tree: `Ran 87 tests in 11.941s OK (skipped=2)`.
- `packaging_lock.py verify` real run:
  `[packaging-lock] verified analysis/packaging/release_inputs.lock.json sha256=57b81492…2725f70 extras=314 shaders=7 repo=182 bundle=85 inputs=47 total_bytes=191388946`, rc 0.
- Negative controls: 9/9 PASS (positive rc 0; 8 mutations rc 2; unexpected=[]).
- Host-path scan:
  - `h4_audit.json` → `lock_repo_staged_host_paths`: 11 payloads / 181
    occurrences; canonical uroot: 11 text payloads / 181 occurrences, 124
    binary payloads flagged only by raw-byte pattern (e.g. x86 opcodes, not
    text; eboot separately string-scanned).
  - `fself_probe.json`: canonical eboot drive=1/dgps4=1; relative eboot
    drive=0/dgps4=0; absolute control drive=1/dgps4=1; both hang on 4 LLVM
    `home_runner` strings.
  - `reproduce_host_scan.json`: 0 host-path lines in generated full-mode
    `reproduce.sh`; lock export relative; lock/tool scripts 0 tokens.
- Merge dry run evidence `merge_dryrun.json`: rc 0, conflicts 0, 1,604 staged,
  all 15 checked files present, RuntimeEngine refs 11/105.
- No unchecked checklist items remain in this report.

## Handoff / Next steps

- DONE: H4 audit results recorded in JSON evidence + this report on
  `agent-6/help-fix11`; no modifications to owner branch or `main`.
- TODO: **Owner (agent-5): decide/fix residual package host-path leak** — 11
  lock-staged text payloads (181 tokens above) still ship absolute
  authoring/cache paths (`C:\dgps4-cache\...`, `C:/Users/pafuhana1213/...`,
  `C:/dgps4-cache/analysis/video_prepared_720`). Either sanitize/redact these
  payload fields, stop staging analysis-only payloads, or explicitly accept
  them in the release provenance note; add a fail-closed scan over
  `lock["extras"]` origin=repo staged text payloads (not just reproduce active
  lines) to `verify_p30_release.py`/lock generation.
- TODO: **Owner: enclose/build and publish new pins** — rebuild the ELF from
  declared/current source with the lock and relative create-fself (no provided
  ELF for the release run), package with the wrapper, and publish the new
  ELF/PKG/lock sha256s, build-info, `reproduce.sh`; old canonical v2.1 hashes
  (`38ff5b9e` eboot, PKG `c1d9a22a`) will not match because `data/gameplay`
  source pins/derived hashes are refreshed (25 files) and `pkg_report_sha256`
  semantics changed.
- TODO: **Owner: tighten direct CLI path** — require `--packaging-lock` for
  `package_full.py --mode full` (or fail closed unless an explicit
  non-release override is passed), and add unit tests for
  `packaging_lock.py` (my `h4_negative_controls.py` can be adapted).
- TODO: **Owner: provided-ELF provenance** — either forbid external `PS4_ELF` for
  release-mode builds or record an immutable ELF source commit (not just the
  packaging checkout HEAD + `elf_input_sha256`).
- TODO: **Integrator/owner:** merge `34698075` to `main` when ready; dry run
  shows 0 conflicts and RuntimeEngine/shaders preserved. Re-run the 87 tests
  plus lock verification after merge, and clean
  `analysis/bundle_v2/reference.json` `validator_line` host path for hygiene.

# p93 helper report - agent-58: independent fail-closed v2.1 release verifier

## Summary

**Status (FINAL slice, 2027-01-01Z): COMPLETE — independent full-file verification of the canonical final `ps4-fake-pkg-v2.1` delivered on the owner official link `https://gofile.io/d/mIkbc6ge` (PKG 2,784,952,320 B sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` md5 `2ff15c65...`, ELF `a1b86d9f...` 8,561,560 B, eboot `38ff5b9e...`, 321 extras, 3/3 boot pins, 3x uniform720 manifest `370f53cf...`/292,017 B, 7/7 shaders) returned PASS 286/286 exit 0 on freshly downloaded bytes + canonical single-file metadata, and all final-shaped negative controls (split metadata/parts, missing boot file, stale-ELF pin, host-mangled ELF) fail closed as designed. Verifier extended for `dg.ps4-release-single/1`, exact runtime-manifest pins, forbidden stale/defective ELF/eboot/PKG identities, and ELF/eboot host-token + NUL-wrapped shader-literal scans (agent-16 review addressed); 93 unit tests OK across the four agent-58 modules. Earlier slices (v2.0/old-runtime/rehearsal/interim/upload history) are retained below.**

- Final slice quick facts: fresh download of the official link via agent-38 tool
  (17.76 s, sha256/md5/bytes/magic re-hashed) -> `verify_full_file_delivery_agent58.py
  --mode generic` `FULL_FILE_DELIVERY_PASS` 13/13; full verifier PASS 286/286
  (`final_elf_embedded=true`, 41.4 s) with `--expected-runtime-manifest-sha256
  370f53cf... --expected-runtime-manifest-bytes 292017`; PkgTool 0.2.231.0 validate
  28 OK / 0 FAIL, listentries 14, extract 422 files (421 staged + keystone, 0
  mismatches); 3 boot pins in report+extract; 85/85 movies uniform 1280x720
  (118,386,369 B); create-fself reproduces eboot `38ff5b9e` + oelf `8314eaeb`
  byte-identical. Negative controls: split FAIL 161/163 exit 1; missing-boot
  CLI tamper FAIL 179/180 exit 1 and tree-level 5 failures incl.
  `runtime.boot.extract.*`; stale-ELF pin OLD_RUNTIME exit 3 (5 final failures);
  host-mangled ELF `be81fbd2` FAIL 276/282 exit 1 (elfscan host tokens +
  NUL-wrap fail + forbidden identity). Evidence:
  `analysis/release_gate/p93_agent58_final_*.json`. Residual honest flags:
  PS4 console hardware boot/playback PENDING; canonical ELF `a1b86d9f` has
  OPENH264=OFF (movie pixel decode gap); p16 delta (`9f39fd06`) not in canonical
  `5ad3c14a`; repo-main tracked `analysis/video/prepared_movies_manifest.json`
  still stale `1df0c144` vs shipped `370f53cf`; eboot has one benign create-fself
  `-in` C:/ metadata string (0 host-leak tokens).

- Delivered an independent, stdlib-only, fail-closed acceptance verifier for the p93
  `ps4-fake-pkg-v2.1` release:
  `tools/ps4/release_gate/verify_v21_release_agent58.py` plus
  `tests/ps4/test_verify_v21_release_agent58.py` (40 unit tests, OK).
- Negative controls are observed, not assumed:
  - real published `ps4-fake-pkg-v2.0` (live GitHub API + full asset re-hash + join +
    PkgTool validate/extract): **FAIL, exit 1**, 225/241 checks, 16 failures - every
    failure is an expected v2.0/old-ELF rejection.
  - synthetic `ps4-fake-pkg-v2.1`-tagged release still embedding the old p21 ELF
    `796913c1...`: **OLD_RUNTIME, exit 3**, 147/155 checks, 8 failures all in the
    `final` group.
- Owner rehearsal preflight: against agent-51's local 7-shader rehearsal release
  (`C:\dgps4-a51\v21\rehearsal_out`, baseline ELF `abc48516...`, PKG `d2711b85...`,
  2 split parts, not published), the verifier returned **PASS, exit 0, 253/253
  checks, 0 failures, `final_elf_embedded=true`**, including the owner
  `verify_p30_release.py` artifact-mode invocation **PASS 161/161**. This is
  rehearsal tooling evidence only and does **not** make v2.1 acceptable: the
  rehearsal ELF is the p92 baseline `abc48516...`, not the final p92 ELF.
- As of **2026-12-30T18:20Z**, GitHub has no `ps4-fake-pkg-v2.1` release (tag probe
  returns 404; latest PKG release is `ps4-fake-pkg-v2.0`, id `504042956`), and the
  final p92 GNM-ON ELF is still being resolved (see Findings 8). The real v2.1 live
  verification has **not** been run and **v2.1 is NOT claimed PASS**.
- Evidence committed under `analysis/release_gate/`:
  `p93_agent58_v20_negative_control.json`,
  `p93_agent58_oldruntime_exit3.json`,
  `p93_agent58_rehearsal_7shader_preflight.json`,
  `p93_agent58_interim_a30_audit.json`, and
  `p93_agent58_interim_a30_negative_controls.json`.
- Resume slice (19:00Z): independently audited agent-30's interim **TEST-ONLY**
  FPKG (`TEST-INCOMPLETE-NOT-RELEASE`, 318 runtime extras: 181 analysis + 43 data +
  86 movies + 7 shaders + 1 prepared manifest) from a fresh full download of its
  split release (2 parts + 5 metadata files): `audit_interim_a30_agent58.py` ->
  **INTERIM_TEST_ONLY_AUDIT_PASS, exit 0, 77/77 checks, 0 failures**; 5 tampered-input
  negative controls all FAIL exit 1. This proves the runtime-complete packaging shape
  and the exact full PKG sha256 `6c411665...` that user directive 19:02Z asks
  agent-30 to upload as one file, but it is **not** a release: the embedded ELF
  `d6942f9a...` is a48's p92 baseline, not the integrated final candidate
  `be81fbd2...`, and it is not published to GitHub.
- Single-file delivery slice (19:40-19:45Z): agent-30's session was blocked by a
  provider free-limit error at 19:19:05Z (retry ~20:21Z) and had not started an
  upload, so agent-58 uploaded its re-hashed audited copy `joined.pkg` to gofile as
  **one file** `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`:
  download page `https://gofile.io/d/izfkEH6A` (content code `QvtaBV7M`, file id
  `786d9496-5335-458a-90e4-f586e373f8c4`). A fresh independent download to
  `work_p93/interim_gofile` (12.2 s) re-hashed to 2,783,248,384 B sha256
  `6c411665...` md5 `b969116a...`; PkgTool `pkg_validate` 28 OK / 0 FAIL,
  `pkg_extract` 419 files, `audit_interim_a30_agent58.py` 77/77 PASS,
  `audit_interim_staging_gaps_agent58.py --expect-gaps interim` 111/111 PASS.
  The verified bytes are ONE full `.pkg` (not split parts), but they are the
  pre-fix interim: the 3 hard-required `/app0` boot files are **absent** and the
  movie manifest is the action-policy `1df0c144...` (19/85 mismatches), and the
  embedded ELF is `d6942f9a...`. A corrected interim/final that includes the 3
  boot files + uniform720 manifest will have a **new** sha256/size and must be
  built and re-verified the same way.
- Full-file + runtime-complete verifier extension slice (20:00-20:10Z):
  `verify_v21_release_agent58.py` now supports `--full-pkg` single-file host
  delivery (no split parts/split manifest), `--delivery-json` metadata, expected
  PKG sha256/bytes, and `--staging-mode auto|minimal|runtime-complete` requiring
  321 extras, the 3 pinned boot files in report+extract, 3 identical non-stale
  prepared-movie manifest copies and 85/85 uniform 1280x720 movie matches.
  Synthetic unit tests extended to 52 in that file (83 total across the four
  agent-58 test modules, OK). A full run in `--full-pkg` mode on the real
  downloaded gofile interim artifact (PkgTool + extraction) returned **FAIL exit 1,
  230/248 checks, 18 failures**, and every failure is an expected pre-fix interim
  defect: TEST label (3), split-shaped manifest/sums rejected (3), 318 extras !=
  321 (2), missing 3 boot files (7), stale action-policy movie manifest (1), 19/85
  movie mismatches (1), stale manifest output_bytes (1). The final corrected
  full-file artifact is still awaited from a17/a30/a51.

## Findings

### Final canonical artifact verification (2027-01-01Z; supersedes the interim/publication state in Findings 1-14)

- **Official link and freshly observed bytes.** Owner a51's official final
  single-file link is `https://gofile.io/d/mIkbc6ge` (content code `mIkbc6ge`,
  alt `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server
  `store-eu-par-22`). Downloaded fresh on agent-58 via agent-38's
  `verify_delivery_download.py` (17.76 s) to
  `work_p93/final_official_dl/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`:
  **2,784,952,320 B**, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
  `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`. No advertised hash was
  trusted; all were recomputed from downloaded bytes.
- **Single-file delivery audit (`--mode generic` final metadata).**
  `verify_full_file_delivery_agent58.py` was extended for final (non-interim)
  delivery metadata: label optional but must NOT contain
  `TEST-INCOMPLETE-NOT-RELEASE`; filename must not carry the interim marker;
  `contentCode` (from metadata `downloadPage`), `.pkg` name, size, sha256 and md5
  must match the re-hashed bytes. Result on the fresh download with
  `work_agent58/final_delivery_meta.json`:
  `[agent58-delivery] FULL_FILE_DELIVERY_PASS mode=generic bytes=2784952320 sha256=c1d9a22a... checks=13/13 failed=0`
  (exit 0). Evidence: `analysis/release_gate/p93_agent58_final_c1d9a22a_delivery.json`
  (+ `_delivery_meta.json`).
- **Canonical metadata fetched from owner staging and hash-checked.**
  Copied from `C:\dgps4-a30\work\p93_a44_final_p95p87\release_stage_single` to
  `work_p93/final_release_stage/` (PKG hardlinked from the fresh download):
  `package-report.json` `acecfb6f...` 272,190 B (`status=ok`, `mode=full`,
  `dry_run=false`, 321 extras, validate 28 OK/0 FAIL/Hash 25+Limit 1+Signature 2,
  extract 421/421 mismatches `[]`, listentries 14); `build-info.txt` `2f973fc0...`
  2,776 B (OpenOrbis v0.5.4 sha `3c7cd5bb...`, `package_mode=full`,
  `package_dry_run=0`, `render_ps4_gnm=ON`, `split_release=0`, ELF `a1b86d9f`,
  oelf `8314eaeb`, eboot `38ff5b9e`, pkg `c1d9a22a`, `extra_asset_file_count=321`,
  extract 421/421); `reproduce.sh` `7f539d3a...` 96,268 B
  (`repo_commit_at_build=5ad3c14a...`, `PS4_PACKAGE_MODE=full`,
  `PS4_SPLIT_RELEASE=0`, observed pkg/eboot hashes present);
  `release-manifest.json` `73240031...` 789 B with schema
  **`dg.ps4-release-single/1`** (package + files = 3 metadata only; **no**
  `split`/`parts`); `SHA256SUMS.txt` `ff70bcb4...` 646 B (5 entries: pkg,
  package-report, build-info, reproduce.sh, release-manifest).
  `shader-manifest.json` `8cfd506e...` 3,059 B and ELF `a1b86d9f...` 8,561,560 B
  were fetched from a30 `work/p93/p28_out/shader-manifest.json` and
  `work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
- **Verifier extensions for the canonical final shape.**
  - `parse_release_manifest` accepts `dg.ps4-release-single/1` **only** with
    `allow_full_file=True` (rejected in default/split mode, unknown schema
    rejected); a single-file manifest must NOT contain a `split` object or
    non-empty `parts`; in full-file mode a split-schema manifest with
    `part_count` 2 is rejected (`full-file delivery forbids split parts`).
    `split.file_set_exact` expects `PKG_NAME` for the single-file shape;
    `required_sums` for the single-file schema is `{pkg, package-report,
    build-info, reproduce.sh, release-manifest}`.
  - `--expected-runtime-manifest-sha256/--expected-runtime-manifest-bytes`
    threaded CLI -> `verify_local_release` -> `verify_extracted_tree` ->
    `verify_runtime_staging`, asserting all 3 manifest copies equal the pin
    (`runtime.manifest.expected_sha256` / `.expected_bytes`).
  - Forbidden identity maps (fail closed if report, build_info, extracted
    eboot, full/joined PKG, or `--expected-elf-sha256` pin matches a known
    stale/defective identity): ELF `796913c1` (v2.0), `d6942f9a` (interim
    p92-baseline), `be81fbd2` (host-mangled MSYS shader dir), `f5f288ed`
    (superseded pre-p95+p87 clean); eboot `b4efa12f` (v2.0), `2f68c5f5` (bad
    a13 eboot); PKG `9fa31ab5` (v2.0), `6c411665` (interim TEST), `14681c9e`
    (retracted a13 bad-ELF PKG). Stale non-v2.0 pins are accepted by
    `load_expected_elf` so the run ends in `OLD_RUNTIME` exit 3 with
    `elf.expected_not_forbidden` + pin mismatch failures instead of crashing
    (v2.0 pin remains an immediate `SystemExit`, existing behavior).
  - ELF/eboot token scan (`scan_elf_tokens`, group `elfscan`): zero forbidden
    host tokens (`c:/program files`, `program files/git`, `git/app0`; lowercased
    backslash/slash variants) and exactly one NUL-wrapped
    `/app0/assets/shaders` literal. Canonical ELF `a1b86d9f` and extracted
    eboot `38ff5b9e` both pass: 0 host tokens, shader_literal_count 1,
    nul_wrapped 1; the bad a13 ELF has `{'c:/program files': 1, 'program
    files/git': 1, 'git/app0': 1}` and nul_wrapped 0. The single `C:/` string
    in canonical eboot is the benign create-fself `-in` metadata path (not a
    host-token leak pattern). Scope note: this is a byte-token check plus
    forbidden pins; the machine-code RIP-relative reference decode to
    `/app0/assets/shaders` is covered by agent-16 (`verify_final_v21_agent16.py`)
    and agent-54 evidence, not reimplemented here.
- **Canonical final full run: PASS 286/286, exit 0.** Command (from `repo/`):
  `verify_v21_release_agent58.py --expected-elf-sha256 a1b86d9f... --expected-elf-bytes 8561560 --elf-path work_p93/final_a30/drunken_goddess.elf --full-pkg work_p93/final_release_stage/IV0000-...pkg --local-release-dir work_p93/final_release_stage --delivery-json work_agent58/final_delivery_meta.json --expected-pkg-sha256 c1d9a22a... --expected-pkg-bytes 2784952320 --staging-mode runtime-complete --shader-manifest work_p93/final_a30/shader-manifest.json --expected-runtime-manifest-sha256 370f53cf... --expected-runtime-manifest-bytes 292017 --toolchain work_p93/tools/openorbis/OpenOrbis/PS4Toolchain --reference-dir repo/analysis/bundle_v2 --work-dir work_p93/final_verify_work --json-out work_p93/final_verify_result.json --verbose`.
  Observed `[agent58-v21] PASS mode=full-file-offline tag=ps4-fake-pkg-v2.1
  staging=runtime-complete checks=286/286 failed=0 expected_elf=a1b86d9f9535..
  final_elf_embedded=True`, exit 0, elapsed 41.4 s; groups:
  api 1, build_info 35, bundle 11, delivery 22, elfscan 4, extras 48, files 1,
  final 29, pkg 16, pkgtool 10, report 51, reproduce 10, runtime 22, split 26
  (all passed). Key recomputed facts from the JSON
  (`analysis/release_gate/p93_agent58_final_c1d9a22a_verify.json`):
  PKG full-file 2,784,952,320 B `c1d9a22a` magic `7f434e54`; PkgTool validate
  28 OK/0 FAIL, listentries 14, extract rc0, 422 uroot files (421 staged +
  `sce_sys/keystone`), 0 mismatches; 321 extras; 3/3 boot pins
  (`blueprint_probe.json` `f65d1295`, `event_scripts/title.json` `f393fbe3`,
  `video_inventory.json` `a706f8b9`) present in report extras and extracted
  tree (`runtime.boot.verified` 3/3); 3 manifest copies identical `370f53cf` /
  292,017 B with expected pin checks passing; 85 movies, histogram
  `{"1280x720": 85}`, total 118,386,369 B, mismatches/missing/non-uniform all
  empty; 7 shaders exact (`clear.frag.sb` `be391a2b`, `dg_2d.frag.sb`
  `411de9fa`, `dg_2d.vert.sb` `7a93aa8f`, `dg_scene3d.frag.sb` `3bde9545`,
  `dg_scene3d.vert.sb` `78423400`, `tri_static.frag.sb` `a85b5ac8`,
  `tri_static.vert.sb` `dbc2c7f4`); bundle 2681 entries / 10 packs /
  85 loose hashes / total 2,563,189,791 B within 2,684,354,560 B budget
  (headroom 121,164,769); extracted eboot `38ff5b9e` 6,904,240 B; create-fself
  proof exit codes `[0,0]` eboot `38ff5b9e` == extracted PKG eboot, oelf
  `8314eaeb` 8,797,320 B == build-info, embedded input path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
  (staging path length 62); ELF scan and eboot scan clean as above.
- **Final-shaped negative controls (all on real canonical bytes/metadata).**
  Scripts committed at `tools/ps4/p93/agent58/make_final_negctls.py` and
  `run_negctl_tree.py`.
  1. **Split metadata/parts in full-file mode** (`work_p93/negctl_split`:
     split-schema manifest `dg.ps4-release-split/1`, `split.part_count=2`,
     `.part-aa`/`.part-ab` entries + two dummy part files, re-hashed metadata):
     `FAIL exit 1, checks=161/163 failed=2` - exactly
     `delivery.no_split_part_files` (actual 2 part files) and
     `split.manifest.parse: full-file delivery forbids split parts
     (split.part_count=2)`. Evidence:
     `p93_agent58_final_negctl_split.json`.
  2. **Missing boot file - metadata tamper** (`work_p93/negctl_missing_boot`:
     `analysis/gameplay/extracted/event_scripts/title.json` removed from
     `package-report.json` `staging.extras`; 320 extras; report re-hashed into
     manifest + sums): CLI `--full-pkg <canonical> --skip-pkgtool --shader-manifest
     ... --staging-mode runtime-complete` -> `FAIL exit 1, checks=179/180 failed=1`
     - `report.extras.count_runtime: actual=320 expected=321`. Evidence:
     `p93_agent58_final_negctl_missing_boot_cli.json`.
  3. **Missing boot file - extracted tree** (`run_negctl_tree.py`: hardlink clone
     of the canonical `extract/uroot` with `title.json` removed; canonical tree
     untouched and verified present after): `verify_extracted_tree(...,
     runtime_staging=True, expected manifest 370f53cf/292017)` -> 77 checks,
     72 passed, **5 failed**: `pkg.extract.inner.analysis/gameplay/extracted/
     event_scripts/title.json`, `pkg.extract.inner.verified`,
     `pkg.extract.mismatches`, `runtime.boot.extract.analysis/gameplay/extracted/
     event_scripts/title.json`, `runtime.boot.verified`; boot map shows
     title.json `report=true/extracted=false`. Positive control, same function on
     untouched canonical tree: **76/76 passed, 0 failed**. Evidence:
     `p93_agent58_final_negctl_missing_boot_tree.json` (includes token scans of
     canonical ELF/eboot and a13/a24 ELFs).
  4. **Stale-ELF pin** (canonical stage metadata but `--expected-elf-sha256
     d6942f9a... --expected-elf-bytes 7950664`, `--skip-pkgtool`):
     `[agent58-v21] OLD_RUNTIME mode=full-file-offline ... checks=186/191
     failed=5 expected_elf=d6942f9ad438.. final_elf_embedded=False`, **exit 3**;
     all 5 failures are `final` group: `elf.report_sha256_expected`,
     `elf.report_bytes_expected`, `build_info.elf_sha256_expected`,
     `build_info.elf_bytes_expected`, `elf.expected_not_forbidden`
     (`interim p92-baseline ELF (old p28 chain, not final integrated)`).
     Evidence: `p93_agent58_final_negctl_stale_elf.json`.
  5. **Host-mangled defective ELF** (`--elf-path` = copied a13
     `be81fbd26f89...` 8,424,520 B from a30 `p93_a13_final/out`, canonical
     expectations otherwise, full PkgTool run): `[agent58-v21] FAIL
     mode=full-file-offline ... checks=276/282 failed=6`, **exit 1**:
     `final.elf.file.sha256`, `final.elf.file.bytes`,
     `final.elf.file.not_forbidden`, `elfscan.elf.file.no_forbidden_host_tokens`
     (`tokens={'c:/program files': 1, 'program files/git': 1, 'git/app0': 1}`),
     `elfscan.elf.file.shader_literal_nul_wrapped`
     (`shader_literal=1 nul_wrapped=0`), and
     `final.elf.create_fself.embedded_path_found` (matching `[]`; eboot
     embedded path is canonical `.../p93_a44_final_p95p87/out/drunken_goddess.elf`).
     Evidence: `p93_agent58_final_negctl_bad_elf.json`.
- **Agent-16 review DM (00:59Z) addressed.** agent-16 flagged that
  `load_expected_elf` only blacklisted v2.0 `796913c1` and that a pre-fix
  package (`be81fbd2` / `d6942f9a` / `2f68c5f5` / `14681c9e`) could pass if
  supplied as the expected pin, with no host-token/NUL scan. This revision adds
  the forbidden ELF/eboot/PKG identity maps and ELF/eboot token scans; the
  real-artifact control (item 5) and stale pin control (item 4) now fail closed.
  Independent agent-16/agent-54 evidence remains the deeper ELF entry/machine
  code audit.
- **Residual flags for owner / release gate (not verifier failures).**
  (a) Physical PS4 console boot/crash retest of `c1d9a22a` is PENDING (host-side
  verification only). (b) Canonical ELF `a1b86d9f` was built with
  OPENH264=OFF (movie pixel-decode path null), a known gap tracked by a19/a29/
  a3/a40; a19's p16-merged `9f39fd06` and p16+OpenH264-ON `881542f9` ELFs and
  PKGs `515bfc8f`/`961a4c82` are **not** in the forbidden map (they are newer
  candidates, not stale/defective) but are not the published canonical artifact;
  if the owner adopts them, re-run the verifier with the new ELF/PKG/manifest
  pins. (c) Canonical source `5ad3c14a` lacks the p16 delta (agent-19/6) and
  repo-main tracked `analysis/video/prepared_movies_manifest.json` is stale
  `1df0c144` while the shipped PKG carries `370f53cf` (known drift; rebuild from
  repo defaults would regress unless fixed). (d) `build-info.txt`
  `pkg_report_sha256` key equals the PKG sha `c1d9a22a`, not the package-report
  file sha `acecfb6f` (owner metadata naming quirk; verifier pins both via
  manifest/SHA256SUMS/build-info fields).

1. **v2.1 is not published yet.** Live GitHub API `GET /releases?per_page=3` at
   18:19Z lists only `ps4-fake-pkg-v2.0` (id 504042956, 14:24Z),
   `bundle-uniform720-v2` (id 504069780), `ps4-fake-pkg-v1.0`; the earlier
   `GET /releases/tags/ps4-fake-pkg-v2.1` at 18:08Z returned HTTP 404. Owner a51
   reports the packaging/publish pipeline is ready and waiting on the final p92
   ELF hash/size += shaders (`agent-51/p93` @ `ff5790b` is the prepared tree).
2. **Two verifier defects found on real v2.0 package data and fixed:**
   - `package-report.json` has no top-level `bundle.build_id`; the build id lives at
     `bundle.lock.build_id` and `bundle.manifest.build_id` (`game-bundle-v2`). The
     check now reads both.
   - PkgTool `pkg_extract` produces one generated file (`sce_sys/keystone`) that is
     not a staged input. `pkg_extract` counters are 106 staged inner files
     (`staging.files` minus 2 PKG-on-header entries `icon0.png`/`param.sfo`) while
     the extract tree has 107 files. The verifier now hashes every inner staged file
     from `package-report.json` against `uroot/`, requires exactly
     `staged ? {sce_sys/keystone}`, and requires report `checked_files ==
     matched_files == len(inner_staged)`.
3. **Shaders are dynamic, not fixed at 5.** The p92 baseline
   `shader-manifest.json` (`work_p93/p92_baseline_min`, schema 1,
   `gnm_target_mode=1`) lists **7** shaders: the 5 v2.0 baseline shaders
   (`clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`, `tri_static.frag.sb`,
   `tri_static.vert.sb`, hashes identical to v2.0) plus `dg_scene3d.frag.sb` and
   `dg_scene3d.vert.sb`. The verifier accepts `--shader-manifest` (p92 manifest)
   and/or `--shader-dir` (hashes all `*.sb`), requires the 5 baseline names to be
   present, pins the exact expected name set + SHA-256 into report/extract checks,
   and computes `extra_asset_file_count == len(shaders) + 1` (prepared movies
   manifest) instead of hardcoding 5. Without a manifest/dir it falls back to the
   5 v2.0 baseline shaders (used only for the v2.0 negative control).
   On the owner rehearsal: 7 shaders, 8 extras (`+ assets/prepared_movies_manifest.json`),
   108 inner staged files (110 `staging.files` minus `icon0.png`/`param.sfo`),
   PkgTool `pkg_validate` 28 OK / 0 fail, extract 108 matched + keystone.
4. **create-fself embeds its `-in` path verbatim; the verifier proves the embedded
   eboot reproduces without assuming byte-identity from a different path.**
   A preflight on a51 failed two checks (`elf.create_fself.eboot_matches_pkg`,
   `elf.create_fself.oelf_matches_build_info`) because a fresh local path produces a
   different OELF/eboot. Isolation probes confirmed: `create-fself` is deterministic
   for the same `-in` string and ELF bytes, independent of output names/time; the
   `-in` string is embedded once in the OELF and once in the eboot; forward vs
   backslash changes 4 path bytes in the OELF, which changes the OELF SHA-256 field
   at eboot offset `0x380`; the eboot depends only on path string + OELF SHA-256
   (see `docs/ps4/packaging.md` section 8.6). Fix: `embedded_elf_path_candidates()`
   extracts the embedded path from the extracted PKG eboot (report path plus
   slash variants, then absolute `*.elf` scan); `reproduce_create_fself()` stages
   the supplied ELF at two random equal-length local paths (matching the embedded
   path length and basename), runs `create-fself` twice, and
   `normalize_embedded_fself()` substitutes the embedded path and recomputed OELF
   digest into the OELF/eboot candidate before comparing SHA-256s against the
   extracted PKG eboot and report/build-info. Any dependence beyond the literal
   path + OELF digest, duplicate occurrence, missing path, unsafe basename, or
   staging failure is a fail-closed check failure. Local reproduction from
   `C:\dgps4-a58\work_p93\cf_local_test` matched rehearsal OELF `88d3b55e...` and
   eboot `ab93b8fe...` exactly.
5. **Exit-code semantics tightened:** exit 0 only when every check passes; exit 3
   (`OLD_RUNTIME`) only when **all** failures are in the `final` group **and** none
   of them is a `elf.create_fself.*` reproduction-proof failure (a broken proof is a
   verifier/environment failure, exit 1). Everything else exits 1 (`FAIL`). The
   actual v2.0 release exits 1 because its tag/id/PKG hash/parts also match
   forbidden v2.0 identities; the synthetic v2.1-tag + old-p21-ELF fixture proves
   exit 3.
6. **Portability fix:** `--reference-dir` (and default reference path) no longer
   assumes `Path(__file__).parents[3]`; `resolve_repo_relative()` accepts absolute
   paths as-is and resolves relative paths against script-parents, the CWD, the
   `.git` root, or the CWD as fallback. This lets the verifier run from a copied
   location on another host (used for the a51 preflight).
7. **p30 artifact-mode verifier sanity and rehearsal pass:**
   - `tools/ps4/release_gate/verify_p30_release.py` (repo copy, sha256 `75ad225f...`)
     on the joined v2.0 PKG with `--reference-dir analysis/bundle_v2` returned
     `PASS`, 161/161 checks, exit 0 (tooling/contract sanity only).
   - On the owner 7-shader rehearsal, invoked by my verifier via `--p30-verifier`,
     it returned `[p30-verify] PASS mode=release checks=161/161 failed=0 errors=0
     warnings=0`, exit 0.
8. **Final p92 ELF status (as observed in #p91/#p92/#p93 at 18:08-18:17Z; not a
   helper-owned decision):**
   - p91 owner a23's branch `agent-23/p91` @ `6d4211a6` is board-DONE: strict
     source audit 10/10 and p91 verifier 30/30, but it lacks the p28 GNM build-path
     files (7-shader compile, `gnm_prepare.sh`, `dg_scene3d` sources, GNM-ON build
     script).
   - p92 owner a48 pushed `agent-48/p92` @ `078516f5` with ELF `d6942f9a...`
     (7,950,664 B, GNM ON, 7 shaders), but it is on the old p28 chain: p95
     preservation checks fail (no `device_markers`, old p28 config
     `save_schema` `c0322ab3...` / `replay_version` `337ae064...`, which diverges
     from `bundle-uniform720-v2`) and no `analysis/bundle_v2`.
   - agent-16 verified a GNM-ON build on `a23/p91 @6d4211a6` + the 5-file p28 GNM
     port: ELF 8,424,032 B sha256 `931aa31a...`, build-info `render_ps4_gnm=ON`,
     `gnm_backend=opengnm`, 7 shaders, manifest `8cfd506e...`, strict ELF audit
     7/7; but flagged a blocking semantic issue: the current entry's
     `RecoveredFlowDriver` auto-calls 7 flow transitions one per frame with no
     input and exits after `save_load`, so it must not be published until
     input-driven transitions land.
   - Board directive at 18:16Z: build an interim **TEST-ONLY** incomplete FPKG
     now (explicitly labelled NOT a release); final p93 v2.1 release stays blocked
     on the final p92 ELF (and p95 preservation/bundle-v2 config). Owner a51 also
     confirmed the p95+a15+p91 tree keeps `bundle-uniform720-v2` config hashes
     (`save_schema` `8b48817e...`, `replay_version` `68c9660a...`), so building the
     final ELF from the p95-based tree avoids the bundle/config divergence.
9. **Interim TEST-ONLY FPKG (agent-30) independent audit: PASS 77/77.**
   Fresh download of `C:\dgps4-a30\work\p93\interim_out\release` (7 files:
   2 parts + release-manifest.json + SHA256SUMS.txt + package-report.json +
   build-info.txt + reproduce.sh) to `work_p93/interim_live/release`; parts
   re-hashed locally: part-aa 1,992,294,400 B `3ff530878d72...`, part-ab
   790,953,984 B `50d031bc67fb...`; `release_split.py verify` OK; `join` ->
   joined PKG 2,783,248,384 B sha256
   `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` magic
   `7f434e54`. PkgTool.Core (OpenOrbis v0.5.4, `DOTNET_ROLL_FORWARD=Major`)
   `pkg_validate` rc0 **28 OK / 0 FAIL** (Hash 25, Limit 1, Signature 2);
   `pkg_listentries` rc0 14 entries incl PARAM_SFO + ICON0_PNG; fresh
   `pkg_extract` rc0 -> 419 files under `uroot`: 418/418 staged inner files
   (420 `staging.files` minus `icon0.png`/`param.sfo` which live on the PKG
   header) size+sha256 match, plus only `sce_sys/keystone` 96 B sha256
   `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac`; no
   unexpected files. Staging accounting: 420 staged = 96 assets
   (2,564,321,471 B: 10 packs + 85 loose movies + `assets/manifest.json` sha
   `e74af7a2...`) + 318 extras (190,390,187 B) + 6 other files (6,620,133 B:
   eboot.bin, 3 toolchain samples, icon0.png, param.sfo) = 2,761,331,791 B.
   Extras: analysis 181 (47 font atlas pages 49,283,072 B +
   `font_atlas_manifest.json` 4,096,679 B sha `85f200d7...` + UI nav rules
   34,993 B sha `493e71ed...` + prepared manifest + p91 export), data 43
   (7,366,096 B), movies 86 (85 `movies/movie_XX.mp4` + prepared manifest),
   assets 8 (7 shaders 2,052 B + prepared manifest 165,744 B sha `1df0c144...`).
   Agent-30's `interim_runtime_staging_manifest.json` (schema
   `dgps4.p93.agent30-runtime-staging/1`, label `TEST-INCOMPLETE-NOT-RELEASE`,
   source `origin/agent-23/p91 @6d4211a677f80b335d576c0be6a12a5e36df1bd3`)
   equals the report extras 318/318 on path+bytes+sha256. Cross-checked against
   the repo reference `analysis/bundle_v2/manifest.json` (file sha `e74af7a2...`,
   2681 entries / 10 packs): 47/47 atlas pages raw sha256 == bundle entries
   `textures/ui/font_atlas/font_atlas_NNN` (raw_size 1,048,576, pack ui, r8) and
   == packaged font_atlas_manifest pages; 85/85 movies at both
   `movies/movie_XX.mp4` and `assets/video/movie_XX.mp4` == 85 bundle loose
   entries `video/movie_XX.mp4` (118,386,369 B); prepared manifest identical at
   3 paths; 7/7 shader `.sb` hashes match (clear `be391a2b`, dg_2d.frag
   `411de9fa`, dg_2d.vert `7a93aa8f`, dg_scene3d.frag `3bde9545`, dg_scene3d.vert
   `78423400`, tri_static.frag `a85b5ac8`, tri_static.vert `dbc2c7f4`).
   `reproduce.sh` embeds `PS4_EXTRA_FILES` with 310 rows (318 extras minus the
   7 shaders + `assets/prepared_movies_manifest.json` auto-staged by the pipeline)
   and `repo_commit_at_build='ff5790befac2ea1b86a73427115a0962c0cf34d8'`.
10. **Interim is NOT the final v2.1 release.** The embedded ELF is a48's p92
    baseline `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
    (7,950,664 B) on the old p28 chain, not the integrated final candidate
    `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
    (8,424,520 B, `ef7b95f4` + 5 p28 GNM files). Local `create-fself` v0.5.4
    with `-in=C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf --paid
    0x3800000000000011` reproduced the extracted eboot `7922a2a2...`
    (6,372,928 B) and oelf `8af1736d...` (8,180,424 B) byte-identical; the
    extracted eboot embeds that path and no `final_cand2`. The `reproduce.sh`
    commit `ff5790be...` still lacks the 5 p28 GNM source blobs and the
    `--extra-file-list`/analysis+data staging patch exists only on agent-30's
    work-dir copy, so this interim cannot be published as `ps4-fake-pkg-v2.1`.
11. **Publication state at 19:02Z and user directive.** GitHub releases at
    19:04Z still list only `ps4-fake-pkg-v2.0` (504042956), `bundle-uniform720-v2`
    (504069780), `ps4-fake-pkg-v1.0`, `originals`; tag `ps4-fake-pkg-v2.1` is
    absent. agent-30 reports draft release 504364633 (`ps4-fake-pkg-v2.1`,
    draft=True, target `a8fc9f2a`) has only 2/7 assets uploaded
    (build-info.txt + part-aa `038621cb...`), owner a51 SSH is unreachable, and
    uploads fail with 422 `already_exists`. a40/a14/a30 audits flag that the
    draft target lacks the 5 GNM blobs and runtime staging (8 extras only).
    User directive 19:02Z: deliver the TEST package as **one full `.pkg`** on a
    >3 GiB host (gofile/other), not split parts (GitHub Releases rejects single
    assets >2 GiB); agent-30 is to upload the full interim PKG 2,783,248,384 B
    sha256 `6c411665...` now, and future final v2.1 delivery must also be a
    full-file host upload, never split parts. The 77/77 audit above applies
    exactly to that full interim file.
12. **Interim /app0 runtime staging gaps independently confirmed (fail-closed,
    111/111):** `audit_interim_staging_gaps_agent58.py --expect-gaps interim`
    on the extracted interim tree reproduces exactly two documented gap classes
    and nothing else:
    - **3 boot-required files absent** from the 318-extra staging (all present on
      `origin/main`, `origin/agent-23/p91`, `origin/agent-51/p93` with identical
      bytes/sha256): `analysis/gameplay/blueprint_probe.json` (119,926 B
      `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`),
      `analysis/gameplay/extracted/event_scripts/title.json` (8,457 B
      `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`),
      `analysis/video/video_inventory.json` (491,557 B
      `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`).
      These are the files flagged by a13/a20 (and a48's fail-closed verifier);
      the final runtime-complete staging must add them (321-extra shape).
    - **Movie manifest/payload mismatch:** all three copies
      (`movies/`, `analysis/video/`, `assets/prepared_movies_manifest.json`)
      are identical action-policy manifests sha256 `1df0c144...` (165,744 B,
      `summary.output_bytes=376,766,973`, 85 entries), while the 85 staged
      `movies/movie_XX.mp4` payloads are the bundle-v2 uniform720 clips
      (118,386,369 B total, all 85 parsed `tkhd` dimensions 1280x720).
      **19 of 85** entries disagree on bytes+sha256 (indices 0, 2-13, 51,
      68-70, 83, 84); the other 66 agree. The final build must stage a
      `--policy uniform720` manifest whose hashes/dimensions match the payloads
      (`--expect-gaps none` mode audits that: 3 boot files present with pinned
      hashes, identical manifest copies, 85/85 payload match, all 1280x720).
    - Every other check passed: 3 manifest copies present+identical; all 85
      movie files present; dimensions uniform 1280x720 with no non-uniform
      outlier.
13. **Single-file interim delivery on gofile independently verified (19:41-19:45Z).**
    - agent-30 diag `C:\dgps4-a30\.agent\diag\limit-message.json` confirms
      `provider.free-limit` HTTP 429 `FreeUsageLimitError`, `retryAfterMs 3715000`
      created 19:19:05Z; no upload was running on a30. To satisfy user directive
      19:02Z/19:35Z ("upload the single full interim TEST-ONLY pkg ... NOW"),
      agent-58 uploaded `work_p93/interim_live/joined.pkg` (re-hashed immediately
      before upload: 2,783,248,384 B sha256 `6c411665...`) via
      `POST https://store-na-phx-1.gofile.io/uploadfile` multipart
      `filename=TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`; response
      `status=ok`, `downloadPage https://gofile.io/d/izfkEH6A`, content code
      `QvtaBV7M`, file id `786d9496-5335-458a-90e4-f586e373f8c4`, `md5`
      `b969116a7c79717b5c768f4bb501d628`, `size 2783248384`; http 200, upload 57.9 s.
    - Fresh independent download: gofile web content page loads the file under
      its label name; `GET store-na-phx-1.gofile.io/download/web/<id>/<name>`
      with the guest account token / website token returned HTTP 200 with
      `Content-Disposition: attachment; filename*=UTF-8''TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
      and 2,783,248,384 B (12.2 s). `verify_full_file_delivery_agent58.py --mode
      interim` -> `FULL_FILE_DELIVERY_PASS`, 14/14 checks (size, sha256, md5, PKG
      magic `7f434e54`, content label in filename, gofile downloadPage/content
      code, delivery metadata size/md5/label).
    - The downloaded bytes are NOT a release and do NOT fix the gaps: PkgTool
      validate 28 OK / 0 FAIL; extract 419 files; `audit_interim_a30_agent58.py`
      77/77 PASS (all 10 groups); `audit_interim_staging_gaps_agent58.py
      --expect-gaps interim` 111/111 PASS confirming `missing_boot=3` and
      `movie_mismatches=19` on the uploaded artifact. Per user directive 19:35Z
      ("include the 3 missing hard-required /app0 files"), this 6c411665 upload
      FAILS the inclusion requirement; a17/a30/a51 must produce the corrected
      runtime-complete full `.pkg` (321 extras + uniform720 prepared manifest),
      which will have a new sha256, and post its link for the same independent
      verification.
14. **Verifier extended for single full-file host delivery + runtime-complete
    staging (20:00-20:10Z), and re-run on the real downloaded interim artifact as
    a negative control.**
    - `verify_v21_release_agent58.py` now accepts `--full-pkg` (single full
      `.pkg` on disk, optional `--expected-pkg-sha256/--expected-pkg-bytes`,
      `--delivery-json` metadata), optionally together with
      `--local-release-dir` metadata and `--offline`; it hashes the full file
      once (sha256+md5+bytes+magic), forbids split-part release manifests/files
      in full-file mode, validates the delivery metadata URL/name/size/digests/
      label, and fails closed on any `TEST-INCOMPLETE-NOT-RELEASE` name or label.
      GitHub API metadata is skipped only in full-file mode (never silently for
      split mode).
    - `--staging-mode auto|minimal|runtime-complete`: `auto` treats reports with
      >16 extras as the runtime-complete `/app0` shape (321 extras) and then
      requires the 3 pinned boot files (`blueprint_probe.json` `f65d1295`,
      `extracted/event_scripts/title.json` `f393fbe3`, `video_inventory.json`
      `a706f8b9`) in report extras and extracted `uroot/`, 3 identical
      `prepared_movies_manifest.json` copies that are NOT the stale action-policy
      `1df0c144...`, and 85/85 movie payloads matching manifest bytes/sha256 and
      uniform 1280x720 MP4 `tkhd` dimensions, total 118,386,369 B == manifest
      `summary.output_bytes`. Old 8-extra rehearsal behavior is preserved by
      `--staging-mode minimal` (or auto on <=16 extras).
    - Real negative control on the downloaded gofile interim bytes plus the
      pre-fix split metadata (`work_p93/interim_fullfile_meta`) and
      `delivery_agent58.json`, expected ELF `d6942f9a` (interim baseline) and
      7-shader manifest, PkgTool run from the OpenOrbis Windows toolchain:
      **FAIL exit 1, 230/248 checks passed, 18 failed** and every failure is an
      expected defect: TEST-INCOMPLETE label (filename/label/pkg checks, 3),
      split-shaped manifest/sums rejected in full-file mode (3), 318 extras != 321
      (2), 3 boot files missing (7: report/extract/verified 0/3), stale
      action-policy manifest `1df0c144` (1), movie mismatch indices
      `[0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84]` = 19 (1), manifest
      output_bytes 376,766,973 != 118,386,369 (1). All ELF/PKG/bundle/validate/
      extract checks on the embedded interim baseline passed (final 15/15,
      pkgtool 10/10, bundle 11/11, report 51/51).

## Changes

All files are additive on branch `agent-58/help-p93`; no owner packaging files,
`reports/tasks/p93.md`, or other agents' reports were edited.

- `tools/ps4/release_gate/verify_v21_release_agent58.py` (2507 lines, 128,184 bytes;
  sha256 `73b5c8f27bc6e593ee892be43fb74b0d12216cfc80c886e53546f20e1288232a`)
  - live mode: GitHub API release metadata validation, full re-download + streaming
    SHA-256 of every asset against GitHub `size`/`digest`, `release-manifest.json`
    exact 7-asset set, contiguous split parts, join+rehash PKG;
  - single full-file host delivery (`--full-pkg`, `--delivery-json`,
    `--expected-pkg-sha256/--expected-pkg-bytes`, `--offline`): single-file
    metadata checks, full-pkg sha256/md5/bytes/magic, no split parts, full-file
    release-manifest acceptance (0/1 equal part) and split-manifest rejection,
    PkgTool validate/listentries/extract directly on the full `.pkg`;
  - runtime-complete staging mode (`--staging-mode auto|minimal|runtime-complete`):
    321-extra shape, 3 pinned boot files in report+extract, 3 identical
    non-stale prepared-movie manifest copies, 85/85 movie payload bytes/sha256/
    tkhd 1280x720 verification and total-bytes check;
  - OpenOrbis v0.5.4 `PkgTool.Core` `pkg_validate` (28 OK / 0 fail; Limit 1, Hash 25,
    Signature 2), `pkg_listentries`, `pkg_extract`, full extracted-tree accounting
    (inner staged vs `uroot/` + keystone), bundle-v2 manifest/packs/loose videos,
    SHA256SUMS + build-info + reproduce.sh anchors;
  - final-ELF identity chain: report app ELF, build-info ELF, path-normalized
    create-fself(ELF) -> eboot == extracted PKG eboot, expected final p92 ELF
    sha256/bytes, and forbidden v2.0 ELF/eboot/PKG/parts/tag/id checks;
  - GNM shader pinning from p92 `--shader-manifest` / `--shader-dir` /
    `--expected-shader-hashes` (flat map or manifest object);
  - optional embedded `verify_p30_release.py` artifact-mode invocation
    (`--p30-verifier`, `--p30-reference-dir`) with PASS/exit-0 checks.
- `tests/ps4/test_verify_v21_release_agent58.py` (721 lines, 32,810 bytes;
  sha256 `84650abb773ffadfd7497b14a6d4b9159c5519f3893a01faa50c3965e3f80958`)
  - 52 tests: manifest/API parsers and rejections, SHA256SUMS/build-info parsing,
    inner staged file accounting, 7-shader manifest parsing/rejections, dynamic
    extract shader expectation/tamper/missing tests, exit-code verdict tests
    (including proof-only failure -> FAIL/1, not OLD_RUNTIME/3), embedded ELF path
    extraction and fSELF normalization positive/negative tests,
    `resolve_repo_relative` tests, expected-ELF loading/rejection of v2.0 ELF,
    fail-closed CLI and help tests; plus full-file manifest shape accept/reject
    tests (no-split, zero-part, single full part, split parts rejected),
    `file_info_digests`/`mp4_tkhd_dimensions` tests, synthetic 85-movie
    `verify_runtime_movies` positive + 2 mismatch/1 non-uniform negative tests,
    `verify_runtime_staging` negative (missing boot + stale manifest + missing
    copies) and positive (monkeypatched boot pin) tests, and a full-file CLI
    negative test asserting TEST label/host/size/md5 checks and FAIL exit 1.
- `analysis/release_gate/p93_agent58_v21_fullfile_interim_negative_control.json`
  (150,646 bytes, sha256
  `77a463c00b4739f2cb132afbf5025681c50b1939cbb56788b3a3700ab4744b72`) - full
  verifier run in `--full-pkg` mode on the downloaded gofile interim artifact:
  FAIL exit 1, 230/248, 18 expected failures (details in Findings 14).
- `analysis/release_gate/p93_agent58_v20_negative_control.json`
  (sha256 `5240dff4d713b0eaa9a02f39c3d31e82c91dc6e264234219c9538471e0854ec0`,
  74,946 bytes) - full v2.0 live negative-control result (225/241, failed 16,
  exit 1).
- `analysis/release_gate/p93_agent58_oldruntime_exit3.json`
  (sha256 `c9fd14d8b7c0df0a530ab5ed5b0454dc5d6bca03923d70d388c051352576f47e`,
  43,173 bytes) - synthetic v2.1-tag old-ELF fixture result (147/155, failed 8,
  exit 3).
- `analysis/release_gate/p93_agent58_rehearsal_7shader_preflight.json`
  (sha256 `16740919fc7d5f116b7761ebe25f4d120d44da7937e40a83f674f4048804174e`,
  66,331 bytes) - owner rehearsal local-offline preflight result (253/253, exit 0,
  7 shaders, 8 extras, 108 inner staged, p30 artifact-mode 161/161); rehearsal
  metadata only, no game payload.
- `tools/ps4/release_gate/audit_interim_a30_agent58.py` (55,846 bytes, 1045 lines;
  sha256 `6e1e768d9f4dc3bdab52c1dd0fd227789778f05a0af6c41e46be3b18465ac193`) -
  fail-closed independent audit of the interim TEST-ONLY FPKG (release/sums/join,
  PkgTool logs, report+build-info consistency, 419-file extract compare, staging
  manifest 318/318, bundle-v2 atlas/movies/prepared cross-checks, 7 shaders,
  create-fself provenance, explicit NOT-RELEASE pins; exit 0/1/2).
- `tests/ps4/test_audit_interim_a30_agent58.py` (4,591 bytes, 118 lines; sha256
  `65a39c132c8cdf76af3ada7130cbad5bb559a476c3134d08d0fbf0f92e5b96e9`) - 10
  unit tests for the audit parser/check helpers and fail-closed behavior.
- `analysis/release_gate/p93_agent58_interim_a30_audit.json` (25,122 bytes; sha256
  `e3a64ef87c5f4122cdbd99e8ac2fc8ddd078cada4866281d977279525a2c560c`) - full
  interim audit result: `INTERIM_TEST_ONLY_AUDIT_PASS`, exit 0, 77/77 checks
  (release 7, joined 5, pkgtool 4, report 15, build_info 10, extract 6,
  staging_manifest 9, bundle_ref 12, fself 5, not_release 4).
- `analysis/release_gate/p93_agent58_interim_a30_negative_controls.json` (2,505
  bytes; sha256 `295e482347a4661c5b8cee79b6648d7e62f9cbb298e159dad770d398cb1c84ad`)
  - baseline PASS + 5 tampered-input controls all FAIL exit 1.
- `tools/ps4/release_gate/audit_interim_staging_gaps_agent58.py` - fail-closed
  /app0 staging-gap audit with two modes: `--expect-gaps interim` (PASS only for
  the exact documented 3 missing boot files + 19 movie mismatches + uniform720
  staged payloads + identical manifest copies) and `--expect-gaps none` (final
  runtime-complete staging: boot files present with exact pin, 85/85 manifest
  match, all uniform 1280x720, identical copies). Parses MP4 `tkhd` dimensions
  in pure stdlib; never modifies the extract tree.
- `tests/ps4/test_audit_interim_staging_gaps_agent58.py` - 12 synthetic unit
  tests (MP4 parser, interim baseline pass, fewer mismatches fail, boot file
  appearing breaks interim baseline, differing manifest copies fail, malformed
  manifest fails; final mode complete pass, missing boot file / wrong boot hash
  / non-uniform dims / manifest mismatch / missing extract root all fail).
- `analysis/release_gate/p93_agent58_interim_staging_gaps.json` - interim gap
  audit result: `INTERIM_STAGING_GAPS_CONFIRMED`, exit 0, 111/111 checks
  (inputs 1, boot_files 5, manifest_copies 10, movies 95), 3 missing boot files,
  19/85 mismatch indices, 1280x720 histogram 85.
- `tools/ps4/release_gate/verify_full_file_delivery_agent58.py` - fail-closed
  audit of a single-full-file delivery download: streams sha256+md5 over the
  downloaded bytes, checks PKG magic, and in `--mode interim` pins the exact
  2,783,248,384 B / `6c411665...` / md5 `b969116a...` / `TEST-INCOMPLETE-NOT-RELEASE`
  filename label and validates delivery metadata (gofile downloadPage, content
  code, size, md5, optional sha256/label); `--mode generic` checks caller-provided
  expected sha256/bytes for the final full-file artifact.
- `tests/ps4/test_verify_full_file_delivery_agent58.py` - 9 synthetic unit tests
  (interim pass, wrong sha, missing label in filename, metadata md5 mismatch,
  non-gofile page, non-PKG magic, missing file, generic requires expectations,
  generic pass).
- `analysis/release_gate/p93_agent58_interim_gofile_delivery.json` - gofile
  delivery metadata (page, content code, file id, label name, size 2,783,248,384,
  md5 `b969116a...`, sha256 `6c411665...`, known gaps, embedded ELF `d6942f9a...`).
- `analysis/release_gate/p93_agent58_interim_gofile_delivery_verify.json` -
  `FULL_FILE_DELIVERY_PASS`, exit 0, 14/14 checks on the fresh downloaded bytes.
- `analysis/release_gate/p93_agent58_interim_gofile_download_audit.json` - re-run
  of the interim audit against the gofile-downloaded PKG fresh extract:
  `INTERIM_TEST_ONLY_AUDIT_PASS`, exit 0, 77/77 checks.
- `analysis/release_gate/p93_agent58_interim_gofile_staging_gaps.json` - gap audit
  on the gofile-downloaded extract, `--expect-gaps interim`: 111/111,
  `missing_boot=3`, `movie_mismatches=19`.

### Final slice changes (2027-01-01Z)

- `tools/ps4/release_gate/verify_v21_release_agent58.py` (now 2,715 lines,
  140,766 B; sha256 `9659f38d76c233afdf0932518ecaba68cd5b6bf7c26d891785c0cd6a1dd5950f`)
  - single-file release-manifest schema `dg.ps4-release-single/1`
    (`RELEASE_SCHEMA_SINGLE`) accepted only with `allow_full_file=True`;
    rejects `split`/`parts` inside single-file schema; `manifest.schema` and
    `delivery.manifest_single_file` checks; full-file `split.file_set_exact`
    includes `PKG_NAME`; single-file `required_sums` includes PKG + 3 metadata
    + manifest;
  - `--expected-runtime-manifest-sha256` / `--expected-runtime-manifest-bytes`
    CLI options threaded to `verify_runtime_staging` (3-copy exact pin);
  - `FORBIDDEN_ELF_SHA256` / `FORBIDDEN_EBOOT_SHA256` / `FORBIDDEN_PKG_SHA256`
    maps + `final.elf.expected_not_forbidden`, `.report_not_forbidden`,
    `.build_info.elf_not_forbidden`, `.eboot_not_forbidden`,
    `.elf.file.not_forbidden`, `pkg.full_file.not_forbidden`,
    `pkg.joined.not_forbidden`, `pkg.eboot.not_forbidden`;
  - `scan_elf_tokens` + `HOST_TOKEN_PATTERNS`: `elfscan` checks
    `pkg.eboot.no_forbidden_host_tokens`,
    `pkg.eboot.shader_literal_nul_wrapped`,
    `elf.file.no_forbidden_host_tokens`,
    `elf.file.shader_literal_nul_wrapped`; result JSON records
    `forbidden_identities`, `elf_scan`, and `extract.eboot_scan`.
- `tests/ps4/test_verify_v21_release_agent58.py` (now 860 lines, 40,409 B;
  sha256 `cc2779a214ed3bed9ca043af166b47e856d0ff2ff63cd32efadb50f306b89c2e`)
  - added tests for `dg.ps4-release-single/1` accept only in full-file mode,
    split/parts rejection, unknown schema rejection, required metadata files,
    runtime manifest pin positive/negative + invalid CLI pin rejection,
    `scan_elf_tokens` clean/host-mangled/duplicate literal cases, and forbidden
    identity maps / stale pin behavior. `verify_v21_release_agent58.py` module
    now has 59 tests (59 + 12 + 10 + 12 = 93 across the four agent-58 modules).
- `tools/ps4/release_gate/verify_full_file_delivery_agent58.py` (9,681 B; sha256
  `6c9cc15160f9d6fc0e199d69ec40ccb94c474ef922d40b3e446d216ee1e19c92`) - final
  (`--mode generic`) delivery metadata rules: optional label must NOT contain
  `TEST-INCOMPLETE-NOT-RELEASE`, filename must not be interim, advertised
  sha256/md5 must match re-hashed bytes, still requires gofile `downloadPage` +
  `contentCode` + `.pkg` name + size. Interim mode behavior unchanged.
- `tests/ps4/test_verify_full_file_delivery_agent58.py` (8,682 B; sha256
  `9cecef4e0bb8cbf5cb32d61dfb6e22db89ea3268474334077bb76ee5f0cd7206`) - added
  3 generic-final tests (final metadata pass, interim label/name rejection,
  hash mismatch rejection); 12 tests in module.
- `tools/ps4/p93/agent58/make_final_negctls.py` (6,073 B; sha256
  `7375b672e7fdfc481129be402fbb2cb972fbd6b2325041915c4dcbe71d57c9dc`) -
  builds the split manifest/parts and missing-boot metadata negative controls
  from canonical stage metadata (dummy split parts are shape probes, not payload).
- `tools/ps4/p93/agent58/run_negctl_tree.py` (6,094 B; sha256
  `43662e600df7f6a3df19c5f54b2d1b7ab73974653302c4d27716f53e45ba965c`) -
  hardlink-clone tree missing-boot negative control + canonical positive
  control + ELF/eboot token scans.
- Evidence JSONs under `analysis/release_gate/`:
  `p93_agent58_final_c1d9a22a_verify.json` (159,407 B; sha256
  `19ac751cf2c78d39d7389346af7a816de4d8ad80d811bff805b8cc0baf5eab63`),
  `p93_agent58_final_c1d9a22a_delivery.json` (3,836 B; `0a389513...`),
  `p93_agent58_final_c1d9a22a_delivery_meta.json` (803 B; `a15b2dda...`),
  `p93_agent58_final_c1d9a22a_pkg_validate.txt` (1,178 B; `852ad579...`),
  `p93_agent58_final_c1d9a22a_pkg_listentries.txt` (842 B; `9176dd00...`),
  `p93_agent58_final_negctl_split.json` (127,472 B; `26daeafa...`),
  `p93_agent58_final_negctl_missing_boot_cli.json` (131,087 B; `9682ec7f...`),
  `p93_agent58_final_negctl_missing_boot_tree.json` (4,007 B; `472e705e...`),
  `p93_agent58_final_negctl_stale_elf.json` (135,993 B; `f79aed5d...`),
  `p93_agent58_final_negctl_bad_elf.json` (159,557 B; `b08c4556...`).

## Verification

Environment: Windows, Python 3.12.10; OpenOrbis v0.5.4 toolchain at
`C:\dgps4-a58\work_p93\tools\openorbis\OpenOrbis\PS4Toolchain`; repo branch
`agent-58/help-p93` based at `f32138b` (main line with p85 release tooling).

1. **Unit tests**
   - `python -m py_compile tools\ps4\release_gate\verify_v21_release_agent58.py tests\ps4\test_verify_v21_release_agent58.py` -> OK.
   - `python -m unittest tests.ps4.test_verify_v21_release_agent58` ->
     `Ran 40 tests in 0.535s` / `OK`.
2. **Real v2.0 live negative control** (all 7 assets downloaded once from GitHub in
   `work_p93/v20_live/live/assets`, re-hashed on this run):
   ```
   python tools\ps4\release_gate\verify_v21_release_agent58.py \
     --tag ps4-fake-pkg-v2.0 \
     --expected-elf-sha256 abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d \
     --expected-elf-bytes 4418088 \
     --work-dir C:\dgps4-a58\work_p93\v20_live \
     --toolchain C:\dgps4-a58\work_p93\tools\openorbis\OpenOrbis\PS4Toolchain \
     --reuse-downloaded --json-out C:\dgps4-a58\work_p93\v20_live\v20_negative_control.json --verbose
   ```
   Observed: `[agent58-v21] FAIL mode=live tag=ps4-fake-pkg-v2.0 checks=225/241 failed=16 expected_elf=abc485162405.. final_elf_embedded=False`, exit **1**.
   - All 16 failures are expected v2.0/old-ELF rejections: `api.release_id_distinct_v20`,
     `api.tag_distinct_v20`, `manifest.package.not_v20`,
     `part.*.part-aa/ab.not_v20_part`, `elf.report_sha256_expected`,
     `elf.report_not_v20`, `elf.report_bytes_expected`, `eboot.report_not_v20`,
     `pkg.report_not_v20`, `build_info.elf_sha256_expected`,
     `build_info.elf_not_v20`, `build_info.elf_bytes_expected`,
     `build_info.eboot_not_v20`, `pkg.joined.not_v20`, `pkg.eboot.not_v20`.
   - Live facts verified inside that run: release id 504042956; joined PKG rehash
     `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`, 2,574,843,904
     bytes; PkgTool `pkg_validate` 28 OK / 0 fail; extract 107 files; report says
     old ELF `796913c1...` / old eboot `b4efa12f...`.
3. **Exit-3 synthetic old-runtime fixture** (metadata derived from v2.0 release
   files, single 1024-byte `\x7fCNT` placeholder part, tag `ps4-fake-pkg-v2.1`,
   `--offline --skip-pkgtool`, expected ELF = p92 baseline `abc48516...`):
   observed `[agent58-v21] OLD_RUNTIME mode=local-offline tag=ps4-fake-pkg-v2.1 checks=147/155 failed=8 expected_elf=abc485162405.. final_elf_embedded=False`, exit **3**;
   failures are only the 8 `final`-group old-ELF/expected-ELF checks. Provenance of
   this fixture is synthetic (no real PKG payload), so it proves exit-code/group
   semantics only and is not release evidence.
4. **create-fself path-normalized reproduction (local, isolated):** ran
   `reproduce_create_fself()` from `C:\dgps4-a58\work_p93\cf_local_test` on the
   baseline ELF with embedded path `C:/dgps4-a51/v21/rehearsal_out/drunken_goddess.elf`
   (extracted from `a51_rehearsal/drunken_goddess.eboot.bin`): OELF candidate sha256
   `88d3b55e48ad63e5f3aa5f7071018812dcac65215b36ee3f9e623cebd9d24310` (4,538,664 B),
   eboot candidate sha256
   `ab93b8fef3ee892bf00a3750f935b9502aa95d3db76eda34875686de744cbd87` (3,324,992 B),
   both match the owner rehearsal artifacts exactly (`oelf match True`,
   `eboot match True`), `exit_codes=[0,0]`, `staging_path_length=50`.
5. **Owner rehearsal preflight (local-offline, non-release):** verifier and
   `verify_p30_release.py` copied to a51 and run against
   `C:\dgps4-a51\v21\rehearsal_out` (single-part PKG 2,575,171,584 B sha256
   `d2711b859b4bb6ad3858682757f7618ead7cba9d19944aa98f3cb9856c090ebc`, baseline ELF
   `abc48516...` 4,418,088 B, 7 shaders, prepared movies manifest; tag
   `ps4-fake-pkg-v2.1`, `--reference-dir C:\dgps4-a51\repo\analysis\bundle_v2`,
   `--shader-manifest` + `--shader-dir`, `--elf-path` rehearsal ELF,
   `--p30-verifier` + `--p30-reference-dir`):
   observed `[agent58-v21] PASS mode=local-offline tag=ps4-fake-pkg-v2.1 checks=253/253 failed=0 expected_elf=abc485162405.. final_elf_embedded=True`,
   exit **0**; groups: api 1/1, build_info 36/36, bundle 13/13, extras 55/55,
   files 1/1, final 22/22, p30_verifier 2/2, pkg 14/14, pkgtool 10/10, report 51/51,
   reproduce 11/11, split 37/37; `elf_proof.input_path =
   C:/dgps4-a51/v21/rehearsal_out/drunken_goddess.elf`; p30 verifier
   `[p30-verify] PASS mode=release checks=161/161 failed=0 errors=0 warnings=0`.
   This validates the verifier end-to-end on a real v2.1-shaped 7-shader package
   layout, but the rehearsal is not a published release and not the final p92 ELF.
6. **v2.1 live acceptance: NOT YET RUN.** No `ps4-fake-pkg-v2.1` release exists
   and no final p92 ELF was published at the time of writing.
7. **Interim TEST-ONLY FPKG audit (resume slice, real artifacts downloaded from
   agent-30 and re-hashed locally).** Commands run from `C:\dgps4-a58\repo`:
   ```
   scp agent-30:C:/dgps4-a30/work/p93/interim_out/release/* work_p93/interim_live/release/
   python scripts\ps4\release_split.py verify --release-dir work_p93\interim_live\release --json
   python scripts\ps4\release_split.py join --release-dir work_p93\interim_live\release --out work_p93\interim_live\joined.pkg --json
   $env:DOTNET_ROLL_FORWARD='Major'; $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'
   PkgTool.Core.exe pkg_validate work_p93\interim_live\joined.pkg
   PkgTool.Core.exe pkg_listentries work_p93\interim_live\joined.pkg
   PkgTool.Core.exe pkg_extract --verbose work_p93\interim_live\joined.pkg work_p93\interim_live\extract
   python tools\ps4\release_gate\audit_interim_a30_agent58.py \
     --release-dir work_p93\interim_live\release --joined-pkg work_p93\interim_live\joined.pkg \
     --extract-root work_p93\interim_live\extract\uroot \
     --validate-log work_p93\interim_live\pkg_validate.log --listentries-log work_p93\interim_live\pkg_listentries.log \
     --report work_p93\interim_live\release\package-report.json \
     --build-info work_p93\interim_live\release\build-info.txt --reproduce work_p93\interim_live\release\reproduce.sh \
     --staging-manifest work_p93\interim_audit\interim_runtime_staging_manifest.json \
     --bundle-manifest analysis\bundle_v2\manifest.json \
     --elf work_p93\interim_live\d6942f9a.elf --fself-dir work_p93\interim_live\fself \
     --json-out work_p93\interim_live\audit_result.json --verbose
   ```
   Observed: `release_split verify` joined_sha256 `6c411665...` / 2 parts / 6 sums
   entries; `join` joined 2,783,248,384 B sha256 `6c411665...` magic `7f434e54`;
   `pkg_validate` 28 OK / 0 FAIL; `pkg_listentries` 14; `pkg_extract` rc0 419
   uroot files; audit output:
   `verdict=INTERIM_TEST_ONLY_AUDIT_PASS exit=0 checks=77/77 failed=0` with groups
   release 7/7, joined 5/5, pkgtool 4/4, report 15/15, build_info 10/10, extract
   6/6, staging_manifest 9/9, bundle_ref 12/12, fself 5/5, not_release 4/4.
8. **Interim audit negative controls** (`work_p93/run_interim_neg_controls.py`,
   all against copies/hardlinks of the same local inputs; results committed as
   `p93_agent58_interim_a30_negative_controls.json`, `all_controls_ok=true`):
   - baseline unmodified inputs -> exit 0 `INTERIM_TEST_ONLY_AUDIT_PASS`, 0 failed;
   - tampered staging manifest (`ui_nav_rules.json` sha -> 64 zeros) -> exit 1,
     failed `staging_manifest.equals_report_extras`, `staging_manifest.ui_nav_rules`;
   - tampered release-manifest package sha -> exit 1, failed
     `release.manifest_package`, `release.sha256sums`;
   - wrong ELF (extracted eboot passed as `--elf`) -> exit 1, failed
     `fself.elf_identity`;
   - tampered package-report `extra_asset_file_count=317` -> exit 1, failed
     `report.staging.counts`;
   - tampered create-fself reproduction eboot (byte 100 XOR 0xFF) -> exit 1,
     failed `fself.repro_eboot`.
9. **Interim fSELF provenance reproduction (local, exact path).**
   `create-fself.exe` OpenOrbis v0.5.4 (`OO_PS4_TOOLCHAIN` set, ELF
   `d6942f9a...` staged locally at `C:\dgps4-a30\work\p93\interim_out\drunken_goddess.elf`)
   with `-in=C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf -out=work_p93/interim_live/fself/repro.oelf -eboot=work_p93/interim_live/fself/repro.eboot.bin --paid 0x3800000000000011`
   -> rc0; `repro.eboot.bin` 6,372,928 B sha256 `7922a2a2...` == extracted
   `uroot/eboot.bin` == report app.eboot; `repro.oelf` 8,180,424 B sha256
   `8af1736d...` == build-info oelf.
10. **Unit tests (resume slice):**
    `python -m py_compile tools\ps4\release_gate\audit_interim_a30_agent58.py tests\ps4\test_audit_interim_a30_agent58.py` -> rc0;
    `python -m unittest tests.ps4.test_audit_interim_a30_agent58 tests.ps4.test_verify_v21_release_agent58`
    -> `Ran 50 tests in 0.501s` / `OK` (10 new + 40 existing).
11. **Staging gaps audit (resume slice 2, real extracted interim tree):**
    ```
    python tools\ps4\release_gate\audit_interim_staging_gaps_agent58.py \
      --extract-root C:\dgps4-a58\work_p93\interim_live\extract\uroot \
      --expect-gaps interim --json-out C:\dgps4-a58\work_p93\interim_live\staging_gaps_agent58.json --verbose
    ```
    Observed: `[agent58-gaps] INTERIM_STAGING_GAPS_CONFIRMED mode=interim checks=111/111 failed=0 missing_boot=3 movie_mismatches=19`, exit 0;
    groups inputs 1/1, boot_files 5/5, manifest_copies 10/10, movies 95/95.
    MP4 `tkhd` parse over all 85 movies -> histogram `{"1280x720": 85}`; three
    manifest copies all sha256 `1df0c144...`/165,744 B. The 3 missing boot file
    hashes were re-verified from `git show origin/main:<path>` -> f65d1295...,
    f393fbe3..., a706f8b9... (also identical on `origin/agent-23/p91` and
    `origin/agent-51/p93`).
    `python -m unittest tests.ps4.test_audit_interim_staging_gaps_agent58 tests.ps4.test_audit_interim_a30_agent58 tests.ps4.test_verify_v21_release_agent58`
    -> `Ran 62 tests in 1.544s` / `OK` (12 new + 10 + 40).
12. **Gofile single-file interim upload + fresh independent download (19:41-19:45Z):**
    ```
    curl.exe -sS -F "file=@C:\dgps4-a58\work_p93\interim_live\joined.pkg;filename=TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg" \
      -o work_p93\upload_interim\gofile_response.json https://store-na-phx-1.gofile.io/uploadfile
    # -> status ok, http=200, upload 57.9 s; downloadPage https://gofile.io/d/izfkEH6A, code QvtaBV7M,
    #    id 786d9496-5335-458a-90e4-f586e373f8c4, md5 b969116a7c79717b5c768f4bb501d628, size 2783248384
    curl.exe -sS -H "<gofile guest account token + website token headers>" \
      -o work_p93\interim_gofile\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg \
      https://store-na-phx-1.gofile.io/download/web/786d9496-5335-458a-90e4-f586e373f8c4/TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg
    # -> http=200 size=2783248384 speed=228573431 time=12.176610
    python tools\ps4\release_gate\verify_full_file_delivery_agent58.py --mode interim \
      --file work_p93\interim_gofile\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg \
      --delivery-json work_p93\interim_gofile\delivery_agent58.json \
      --json-out work_p93\interim_gofile\delivery_verify_agent58.json --verbose
    # -> FULL_FILE_DELIVERY_PASS mode=interim bytes=2783248384 sha256=6c411665.. checks=14/14 failed=0
    PkgTool.Core.exe pkg_validate <downloaded pkg> -> rc0, 28 OK / 0 FAIL
    PkgTool.Core.exe pkg_listentries <downloaded pkg> -> rc0, 14 entries
    PkgTool.Core.exe pkg_extract --verbose <downloaded pkg> work_p93\interim_gofile\extract -> rc0, 419 uroot files
    python tools\ps4\release_gate\audit_interim_a30_agent58.py <same args as item 7, downloaded paths> \
      --json-out work_p93\interim_gofile\audit_downloaded_agent58.json --verbose
    # -> verdict=INTERIM_TEST_ONLY_AUDIT_PASS exit=0 checks=77/77 failed=0
    python tools\ps4\release_gate\audit_interim_staging_gaps_agent58.py \
      --extract-root work_p93\interim_gofile\extract\uroot --expect-gaps interim \
      --json-out work_p93\interim_gofile\staging_gaps_downloaded_agent58.json --verbose
    # -> INTERIM_STAGING_GAPS_CONFIRMED mode=interim checks=111/111 failed=0 missing_boot=3 movie_mismatches=19
    ```
    Confirmed the uploaded object is ONE file with matching size/sha256/md5 and
    label; confirmed it does NOT include the 3 missing `/app0` boot files (the
    pre-fix 318-extra shape). Evidence copied to
    `analysis/release_gate/p93_agent58_interim_gofile_*.json`.
13. **Unit tests (delivery slice):**
    `python -m unittest tests.ps4.test_verify_full_file_delivery_agent58` and combined run
    `python -m unittest tests.ps4.test_audit_interim_staging_gaps_agent58 tests.ps4.test_audit_interim_a30_agent58 tests.ps4.test_verify_v21_release_agent58 tests.ps4.test_verify_full_file_delivery_agent58`
    -> `Ran 71 tests in 1.763s` / `OK` (9 new + 12 + 10 + 40).
14. **Full-file + runtime-complete verifier slice (20:00-20:10Z):**
    ```
    python -m unittest discover -s tests/ps4 -p "test_*agent58*.py"
    # -> Ran 83 tests in 1.589s / OK (52 + 9 + 10 + 12)
    ```
    Real negative control on the downloaded interim artifact:
    ```
    $env:OO_PS4_TOOLCHAIN="C:\dgps4-a58\work_p93\tools\openorbis\OpenOrbis\PS4Toolchain"
    $env:DOTNET_ROLL_FORWARD="Major"; $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"
    python tools\ps4\release_gate\verify_v21_release_agent58.py \
      --expected-elf-sha256 d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35 \
      --expected-elf-bytes 7950664 \
      --full-pkg C:\dgps4-a58\work_p93\interim_gofile\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg \
      --local-release-dir C:\dgps4-a58\work_p93\interim_fullfile_meta \
      --delivery-json C:\dgps4-a58\work_p93\interim_gofile\delivery_agent58.json \
      --expected-pkg-sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191 \
      --expected-pkg-bytes 2783248384 \
      --shader-manifest C:\dgps4-a58\work_p93\p92_baseline_min\shader-manifest.json \
      --offline --work-dir C:\dgps4-a58\work_p93\v21_fullfile_interim_neg2 \
      --json-out analysis\release_gate\p93_agent58_v21_fullfile_interim_negative_control.json
    # -> FAIL mode=full-file-offline staging=auto checks=230/248 failed=18 exit=1
    ```
    PkgTool validate 28/0, listentries 14, extract 419 files were run directly on
    the full 2,783,248,384 B `.pkg`; failures are exactly the expected pre-fix
    interim defects (TEST label, split metadata, 318 extras, 3 missing boot files,
    stale movie manifest, 19 movie mismatches).
15. **Final slice unit tests (2027-01-01Z):**
    `python -m py_compile tools\ps4\release_gate\verify_v21_release_agent58.py
    tools\ps4\release_gate\verify_full_file_delivery_agent58.py
    tools\ps4\p93\agent58\make_final_negctls.py tools\ps4\p93\agent58\run_negctl_tree.py
    tests\ps4\test_verify_v21_release_agent58.py
    tests\ps4\test_verify_full_file_delivery_agent58.py` -> rc0.
    Individual `python -m unittest tests.ps4.<module>`:
    `test_verify_v21_release_agent58` Ran **59** tests in 0.759s OK;
    `test_verify_full_file_delivery_agent58` Ran **12** tests in 0.141s OK;
    `test_audit_interim_a30_agent58` Ran **10** tests in 0.107s OK;
    `test_audit_interim_staging_gaps_agent58` Ran **12** tests in 1.620s OK
    (93 total, including the 7 new verifier tests and 3 new delivery tests).
16. **Fresh official-link final download + delivery audit.** Downloaded
    `https://gofile.io/d/mIkbc6ge` fresh through agent-38's
    `verify_delivery_download.py` to `work_p93/final_official_dl/` (17.76 s):
    `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
    `c1d9a22a...`, md5 `2ff15c65...`, magic `7f434e54`. Then:
    ```
    python tools\ps4\release_gate\verify_full_file_delivery_agent58.py \
      --file C:\dgps4-a58\work_p93\final_release_stage\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
      --mode generic --delivery-json C:\dgps4-a58\work_agent58\final_delivery_meta.json \
      --expected-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 \
      --expected-bytes 2784952320 --json-out C:\dgps4-a58\work_agent58\final_delivery_verify.json --verbose
    # -> FULL_FILE_DELIVERY_PASS mode=generic bytes=2784952320 sha256=c1d9a22a... checks=13/13 failed=0 (exit 0)
    ```
    (The release_stage PKG is a hardlink to the freshly downloaded file, same NTFS
    volume; metadata files were copied from a30 `release_stage_single` and
    re-verified against SHA256SUMS.txt.)
17. **Canonical final artifact - full independent verifier run.**
    ```
    python tools\ps4\release_gate\verify_v21_release_agent58.py \
      --expected-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 \
      --expected-elf-bytes 8561560 --elf-path C:\dgps4-a58\work_p93\final_a30\drunken_goddess.elf \
      --full-pkg C:\dgps4-a58\work_p93\final_release_stage\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
      --local-release-dir C:\dgps4-a58\work_p93\final_release_stage \
      --delivery-json C:\dgps4-a58\work_agent58\final_delivery_meta.json \
      --expected-pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 \
      --expected-pkg-bytes 2784952320 --staging-mode runtime-complete \
      --shader-manifest C:\dgps4-a58\work_p93\final_a30\shader-manifest.json \
      --expected-runtime-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f \
      --expected-runtime-manifest-bytes 292017 \
      --toolchain C:\dgps4-a58\work_p93\tools\openorbis\OpenOrbis\PS4Toolchain \
      --reference-dir C:\dgps4-a58\repo\analysis\bundle_v2 \
      --work-dir C:\dgps4-a58\work_p93\final_verify_work \
      --json-out C:\dgps4-a58\work_p93\final_verify_result.json --verbose
    # -> [agent58-v21] PASS mode=full-file-offline tag=ps4-fake-pkg-v2.1 staging=runtime-complete
    #    checks=286/286 failed=0 expected_elf=a1b86d9f9535.. final_elf_embedded=True (exit 0, 41.4 s)
    ```
    `pkg_validate` log: 28 OK / 0 FAIL (Hash 25, Limit 1, Signature 2);
    `pkg_listentries`: 14 entries incl. PARAM_SFO and ICON0_PNG; `pkg_extract`
    rc0 -> 422 uroot files; 321 extras = analysis 184 + movies 86 + data 43 +
    assets 8 = 191,388,946 B. All values recorded in
    `analysis/release_gate/p93_agent58_final_c1d9a22a_verify.json` and the
    PkgTool logs beside it.
18. **Final-shaped negative controls (all re-run against canonical bytes or
    metadata copies; commands in the scripts/report above):**
    ```
    # split metadata/parts, full-file mode
    verify_v21_release_agent58.py --full-pkg <canonical> --local-release-dir work_p93\negctl_split \
      --shader-manifest ... --staging-mode runtime-complete --skip-pkgtool ...
    # -> FAIL checks=161/163 failed=2 exit=1 (delivery.no_split_part_files, split.manifest.parse)

    # missing boot file via tampered package-report (320 extras)
    verify_v21_release_agent58.py --full-pkg <canonical> --local-release-dir work_p93\negctl_missing_boot \
      --shader-manifest ... --staging-mode runtime-complete --skip-pkgtool ...
    # -> FAIL checks=179/180 failed=1 exit=1 (report.extras.count_runtime 320 != 321)

    # missing boot file in extracted tree (hardlink clone minus title.json)
    python tools\ps4\p93\agent58\run_negctl_tree.py
    # -> positive canonical tree 76/76 failed=0; negative tree 72/77 failed=5
    #    (runtime.boot.extract.analysis/gameplay/extracted/event_scripts/title.json,
    #     runtime.boot.verified, pkg.extract.inner..., pkg.extract.inner.verified,
    #     pkg.extract.mismatches)

    # stale ELF pin d6942f9a (7,950,664 B)
    verify_v21_release_agent58.py --expected-elf-sha256 d6942f9a... --expected-elf-bytes 7950664 \
      --full-pkg <canonical> --local-release-dir work_p93\final_release_stage ... --skip-pkgtool ...
    # -> OLD_RUNTIME mode=full-file-offline checks=186/191 failed=5 exit=3
    #    (all 5 final-group: elf.report_sha256_expected, elf.report_bytes_expected,
    #     build_info.elf_sha256_expected, build_info.elf_bytes_expected, elf.expected_not_forbidden)

    # host-mangled defective ELF be81fbd2 via --elf-path (full PkgTool run)
    verify_v21_release_agent58.py --elf-path work_p93\final_a30\negative\a13_bad_elf.elf \
      --expected-elf-sha256 a1b86d9f... --expected-elf-bytes 8561560 --full-pkg <canonical> ... --toolchain ...
    # -> FAIL checks=276/282 failed=6 exit=1
    #    (elf.file.sha256, elf.file.bytes, elf.file.not_forbidden,
    #     elfscan.elf.file.no_forbidden_host_tokens {c:/program files:1, program files/git:1, git/app0:1},
    #     elfscan.elf.file.shader_literal_nul_wrapped shader_literal=1 nul_wrapped=0,
    #     elf.create_fself.embedded_path_found matching=[])
    ```
    Combined results: `p93_agent58_final_negctl_split.json`,
    `p93_agent58_final_negctl_missing_boot_cli.json`,
    `p93_agent58_final_negctl_missing_boot_tree.json`,
    `p93_agent58_final_negctl_stale_elf.json`,
    `p93_agent58_final_negctl_bad_elf.json`.
19. **Canonical token scans (recorded in the verify JSON and tree control JSON):**
    canonical ELF `a1b86d9f` 8,561,560 B -> forbidden_host_tokens `{}`,
    shader_literal_count 1, nul_wrapped 1; canonical extracted eboot `38ff5b9e`
    6,904,240 B -> forbidden_host_tokens `{}`, shader_literal_count 1,
    nul_wrapped 1. Defective a13 ELF `be81fbd2` 8,424,520 B -> host tokens
    `{'c:/program files': 1, 'program files/git': 1, 'git/app0': 1}`,
    shader_literal_count 1, nul_wrapped 0; superseded clean a24 ELF `f5f288ed`
    8,424,520 B -> tokens `{}` / nul_wrapped 1 (clean tokens but superseded;
    listed in `FORBIDDEN_ELF_SHA256`).

## Handoff / Next steps

### Final state (2027-01-01Z; items 1-6 below are historical pre-final notes)

1. **Canonical final artifact verified host-side:** official link
   `https://gofile.io/d/mIkbc6ge`, PKG 2,784,952,320 B
   `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   (md5 `2ff15c6578807a96f54cb398f18ca41a`), ELF `a1b86d9f...` 8,561,560 B,
   eboot `38ff5b9e...` 6,904,240 B, oelf `8314eaeb...` 8,797,320 B, 321 extras,
   3/3 boot pins, 3x uniform720 manifest `370f53cf...`/292,017 B, 7 shaders
   (`8cfd506e` manifest). Independent verifier PASS 286/286 exit 0
   (`p93_agent58_final_c1d9a22a_verify.json`); fresh-download delivery audit
   13/13 PASS; all 5 final-shaped negative controls fail closed as designed.
2. **Re-run command for any successor artifact** (e.g. if owner adopts a19
   p16-merged `9f39fd06` or p16+OpenH264-ON `881542f9` PKGs `515bfc8f`/`961a4c82`):
   use the command in Verification item 17 with the new `--expected-elf-sha256/
   --expected-elf-bytes`, `--expected-pkg-sha256/--expected-pkg-bytes`,
   `--elf-path`, and metadata dir; do not add new candidates to any allowlist —
   the current forbidden maps only list known stale/defective identities
   (`796913c1`, `d6942f9a`, `be81fbd2`, `f5f288ed`, `2f68c5f5`, `b4efa12f`,
   `9fa31ab5`, `6c411665`, `14681c9e`). Also refresh the delivery metadata JSON
   if the host link changes.
3. **Do not ship:** interim `6c411665` (missing 3 boot files + stale 1df0c144
   movie manifest), withdrawn a13 `14681c9e`/`be81fbd2`/`2f68c5f5` (host-mangled
   shader path), or any artifact whose ELF/eboot hits the forbidden maps or
   `elfscan` checks. Stale pin `d6942f9a` returns OLD_RUNTIME exit 3.
4. **Open residual items for the release gate (not fixed by this helper):**
   physical PS4 console boot/crash retest of `c1d9a22a` is PENDING; canonical ELF
   `a1b86d9f` is OPENH264=OFF (movie pixel decode null); p16 delta not in
   canonical source `5ad3c14a`; repo-main tracked
   `analysis/video/prepared_movies_manifest.json` is stale `1df0c144` vs shipped
   `370f53cf`; `build-info.txt` `pkg_report_sha256` key holds the PKG hash not
   the report file hash. `verify_p30_release.py` live-mode acceptance of the
   GitHub release tag was not re-run here (offline official-link bytes +
   canonical metadata were verified); the full-file verifier is the tool to run
   on the published tag once the release assets/tag are confirmed final.
5. **Agent-16 review:** forbidden ELF/eboot/PKG identities + ELF/eboot host-token
   and single NUL-wrapped `/app0/assets/shaders` literal scans are now in
   `verify_v21_release_agent58.py` and covered by unit tests + real bad-ELF
   negative control. Machine-code RIP-relative reference decode to the shader
   literal remains covered by agent-16/agent-54 independent tools, not this one.

### Historical (pre-final) next steps
   tree with input-driven flow transitions, GNM ON, 7 shaders, p95 preservation,
   bundle-v2 config intact) and owner a51 publishes `ps4-fake-pkg-v2.1`, obtain:
   final ELF path + sha256 + bytes, `PS4_SHADER_DIR` and `shader-manifest.json`,
   tag, release id, and integrated tree sha.
2. Run (fresh work dir, real live re-download, no `--reuse-downloaded`):
   ```
   python tools\ps4\release_gate\verify_v21_release_agent58.py \
     --tag ps4-fake-pkg-v2.1 \
     --expected-elf-sha256 <final p92 ELF sha256> --expected-elf-bytes <bytes> \
     --elf-path <final p92 ELF path> \
     --shader-manifest <p92 shader-manifest.json> --shader-dir <PS4_SHADER_DIR> \
     --p30-verifier tools\ps4\release_gate\verify_p30_release.py \
     --p30-reference-dir analysis\bundle_v2 \
     --toolchain C:\...\OpenOrbis\PS4Toolchain \
     --work-dir C:\dgps4-a58\work_p93\v21_live \
     --json-out C:\dgps4-a58\work_p93\v21_live\v21_release_verification_agent58.json --verbose
   ```
   Acceptance requires exit **0**, verdict `PASS`, `final_elf_embedded=true`, all
   groups 100%, live downloads re-hashed against GitHub asset digests, joined PKG
   hash != `9fa31ab5...`, embedded eboot/ELF == expected final p92 ELF and != old
   `796913c1...`/`b4efa12f...`, `p30_verifier.exit == 0`, and p92 shader manifest
   hashes matching report+extract (expect 7 shaders / 8 extras / 108 inner staged
   files if p92 keeps `dg_scene3d.*`). Store the JSON as
   `analysis/release_gate/p93_agent58_v21_release_verification.json` and record it
   in `reports/tasks/p93.md`.
3. If the tag embeds the old p21 ELF the verifier exits **3** (`OLD_RUNTIME`) and
   the release must be rejected/superseded; if any non-final check fails, or only
   the create-fself reproduction proof fails, it exits 1.
4. Cross-check with agent-30's independent repack, agent-16's strict ELF entry
   audit, agent-25's claim ledger, and agent-40's bundle-v2 payload check; keep the
   final-ELF choice (p95-based tree vs old p28 chain, input-driven flow wiring)
   explicit in the owner report.
5. **Interim TEST-ONLY full-file delivery (user directive 19:02Z/19:35Z):**
   DONE for the pre-fix `6c411665` artifact: one file on gofile
   `https://gofile.io/d/izfkEH6A` (content code `QvtaBV7M`), uploaded by agent-58
   because a30 was provider free-limit-blocked until ~20:21Z; fresh download
   re-hashed to 2,783,248,384 B sha256 `6c411665...` md5 `b969116a...`, PkgTool
   validate 28/0 + extract 419 files, audit 77/77, gap audit 111/111. This
   artifact still lacks the 3 boot files and has the 19/85 movie manifest
   mismatch; it MUST stay labelled `TEST-INCOMPLETE-NOT-RELEASE` and never be
   presented as final v2.1. The corrected interim/final (3 boot files +
   uniform720 manifest, 321 extras) will be a **new** sha256/size: when a17/a30/a51
   post it, download it fresh and run `verify_full_file_delivery_agent58.py
   --mode generic --expected-sha256 <new> --expected-bytes <new>`,
   `audit_interim_staging_gaps_agent58.py --expect-gaps none`, PkgTool
   validate/extract, and `audit_interim_a30_agent58.py` (identity pins need
   updating for the new artifact).
6. **Final v2.1 acceptance requirements after the 19:02Z/19:35Z directive:** single
   full `.pkg` on a >3 GiB host (no split parts); tag/source target must include
   the 5 p28 GNM files (`scripts/ps4/ci/gnm_prepare.sh` `8958e4b7`,
   `build-ps4-runtime.sh` `36b3823c`, `src/render/ps4/scripts/compile_shaders.py`
   `81b016a3`, `src/render/ps4/shaders/dg_scene3d.{vert,frag}.glsl`
   `7c6532a6`/`92c9523e`), runtime-complete staging in the **321-extra** shape
   (318 + the 3 boot-required `/app0` files: `analysis/gameplay/blueprint_probe.json`
   `f65d1295`, `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3`,
   `analysis/video/video_inventory.json` `a706f8b9`) plus a `--policy uniform720`
   prepared movie manifest whose 85 entries match the staged payloads (not the
   action-policy `1df0c144...`), ELF `be81fbd2...` (not `d6942f9a`/`796913c1`),
   `reports/tasks/p93.md`, and a clean release gate. Do not claim RELEASE_READY
   while any of these remain open; re-run the independent verifier + audit on the
   final full-file artifact when published. `verify_v21_release_agent58.py` is
   now extended for the single full-file host asset (`--full-pkg`,
   `--delivery-json`, `--expected-pkg-sha256/--expected-pkg-bytes`, `--offline`)
   and the 321-extra runtime-complete staging (`--staging-mode auto` or
   `runtime-complete`); the final live run is:
   ```
   python tools\ps4\release_gate\verify_v21_release_agent58.py \
     --expected-elf-sha256 <final ELF sha256, e.g. be81fbd2...> --expected-elf-bytes <bytes> \
     --full-pkg <downloaded single .pkg> \
     --local-release-dir <full-file release metadata dir: package-report.json, build-info.txt, reproduce.sh, [release-manifest.json, SHA256SUMS.txt]> \
     --delivery-json <host delivery metadata json> \
     --expected-pkg-sha256 <final pkg sha256> --expected-pkg-bytes <final pkg bytes> \
     --shader-manifest <7-shader manifest> --offline \
     --toolchain <OpenOrbis PS4Toolchain> \
     --work-dir C:\dgps4-a58\work_p93\v21_final_fullfile \
     --json-out analysis\release_gate\p93_agent58_v21_final_fullfile.json --verbose
   ```
   PASS requires exit 0, 100% checks, single non-TEST full `.pkg`, full-file
   metadata manifest (no split parts), 321 extras with 3 pinned boot files and
   85/85 uniform720 movie manifest match, final ELF/eboot identity, and PkgTool
   validate 28/0 + extract.

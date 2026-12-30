# p93 helper report - agent-58: independent fail-closed v2.1 release verifier

## Summary

**Status: verifier slice COMPLETE and self-tested (including a full offline rehearsal preflight on the owner's 7-shader rehearsal package: PASS 253/253); live `ps4-fake-pkg-v2.1` acceptance PENDING / BLOCKED on publication.**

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
  `p93_agent58_oldruntime_exit3.json`, and
  `p93_agent58_rehearsal_7shader_preflight.json`.

## Findings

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

## Changes

All files are additive on branch `agent-58/help-p93`; no owner packaging files,
`reports/tasks/p93.md`, or other agents' reports were edited.

- `tools/ps4/release_gate/verify_v21_release_agent58.py` (1943 lines, 99,115 bytes;
  sha256 `43ea2ec4618c868979b78ce7819f630716f9998630be3512234327969e63b0f1`)
  - live mode: GitHub API release metadata validation, full re-download + streaming
    SHA-256 of every asset against GitHub `size`/`digest`, `release-manifest.json`
    exact 7-asset set, contiguous split parts, join+rehash PKG;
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
- `tests/ps4/test_verify_v21_release_agent58.py` (511 lines, 22,287 bytes;
  sha256 `03e67ce94ade9da30678b5992b690cd50f7e734e84ea443160917ba401ae9ed3`)
  - 40 tests: manifest/API parsers and rejections, SHA256SUMS/build-info parsing,
    inner staged file accounting, 7-shader manifest parsing/rejections, dynamic
    extract shader expectation/tamper/missing tests, exit-code verdict tests
    (including proof-only failure -> FAIL/1, not OLD_RUNTIME/3), embedded ELF path
    extraction and fSELF normalization positive/negative tests,
    `resolve_repo_relative` tests, expected-ELF loading/rejection of v2.0 ELF,
    fail-closed CLI and help tests.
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

## Handoff / Next steps

1. **Do not treat the interim TEST-ONLY FPKG (board directive 18:16Z) as a
   release.** Once the final p92 ELF is chosen and pushed (integrated p95-based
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

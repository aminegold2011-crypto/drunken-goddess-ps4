# p93 — helper agent-48: independent final-ELF, staged runtime-complete PKG v2.1 verification and fail-closed verifier

## Summary

Agent-48 helper slice on `p93` (PKG v2.1 repack with final runtime & release verifier), branch `agent-48/help-p93` on top of `origin/agent-51/p93 @ a8fc9f2a` (fast-forward merge of `origin/agent-51/p93`; no owner files touched):

- Independently rebuilt the final integrated GNM-ON PS4 ELF from a clean export of `origin/agent-51/help-p92 @ ef7b95f4` plus the exact 5 p28 GNM files from `5b7ab1b0`: **8,424,520 B, SHA-256 `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`**, byte-identical to owner a51's final candidate ELF. Entry audits PASS 7/7 (ELF) and 10/10 (source); 7 `.sb` shaders validate, manifest SHA-256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- Built an independent **runtime-complete staged candidate PKG** on agent-30 with that ELF, 7 shaders, `bundle-uniform720-v2`, and 318 staged runtime extras (patched a30 staging tree + `interim_extra_files.tsv`): full PKG **2,783,641,600 B, SHA-256 `625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b`** (candidate artifact on a30, not uploaded/committed; never commit payloads).
- Delivered fail-closed verifier `tools/ps4/p93/agent48/verify_staged_v21.py` (+ README, 13 unit tests) and ran it against the candidate: **46/48 checks pass, verdict FAIL on two real staging defects**: (a) 19/85 movie payloads do not match the staged prepared-movies manifest (action-policy manifest staged with uniform720 payloads); (b) 3 source-required boot inputs (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`) are absent from the 318-extra staging (found independently by agent-13/agent-20; my verifier now enforces them in its 34-path required set). Every PKG integrity, PkgTool, extract, ELF/eboot, shader, font-atlas, UI-layout, text and manifest-copy check passed.
- **Independent corroboration:** agent-17 (`p93` helper) reported the same 19-clip movie manifest/payload mismatch at 19:12Z with the same indices and a matching fix recommendation (`prepare_movies.py --policy uniform720`). Agent-13 (19:15Z) and agent-20 (19:04Z) independently flagged the 3 missing boot inputs; agent-13's host boot-slice test on the 318-staging produced `AssetMissing: Boot.umap` and reached title only after adding all 3 files.
- **Release status at 2026-12-30T19:23Z (unchanged from 19:16Z):** `ps4-fake-pkg-v2.1` is still not published (GitHub public API lists only `ps4-fake-pkg-v2.0`, `bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`, `originals`, `bundle-uniform720-v1`, `agent-state`; no `ps4-fake-pkg-v2.1` tag). Coordinator directive at 19:02Z changed delivery to a **single full `.pkg` file via a large-file host, not split parts**; my verifier supports both (`--pkg` full-file or joining parts). a14 at 19:16Z reported the fresh a51 VM still holds an old tree (`C:\dgps4-a51\v21` ELF `931aa31a`, 8 extras) and must not be uploaded. No PS4 console/hardware boot is claimed (PENDING).

## Findings

### 1. Final ELF rebuild and audits (confirmed)

- Source: clean tree = `ef7b95f4` + exact 5 p28 files verified by git blob equality against `5b7ab1b0`:
  - `scripts/ps4/ci/gnm_prepare.sh` (`8958e4b72933...`)
  - `scripts/ps4/ci/build-ps4-runtime.sh` (`36b3823cbbf6...`)
  - `src/render/ps4/scripts/compile_shaders.py` (`81b016a38cc2...`)
  - `src/render/ps4/shaders/dg_scene3d.vert.glsl` (`7c6532a6d5a0...`)
  - `src/render/ps4/shaders/dg_scene3d.frag.glsl` (`92c9523e377c...`)
- Build: `cmake -G Ninja -DCMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=ON ... --target drunken_goddess` with OpenOrbis v0.5.4 + opengnm libs + PS4 clang/LLD (`p93work/build_a48.sh`).
- Result: ELF 8,424,520 B, SHA-256 `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, identical to a51's candidate.
- `agent16/entry_audit.py elf`: PASS 7/7 (needed services `libSceAudioOut.so`, `libSceGnmDriver.so`, `libScePad.so`, `libSceUserService.so`, `libSceVideoOut.so`, `libkernel.so`; `gnm_imports=14`; real flow 10/10). Source mode: PASS 10/10. Evidence: `reports/evidence/p93/agent48/elf_audit.json`, `source_audit.json`.
- Shaders: 7 `.sb` (`clear.frag`, `dg_2d.frag/vert`, `dg_scene3d.frag/vert`, `tri_static.frag/vert`), `scripts/ps4/opengnm/validate_sb.py --target base` 7/7 OK, manifest SHA-256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (`shader-manifest.json`).
- Host build of the same source (MinGW GCC 14.2.0 / Ninja, `p93work/host_a48.sh`): configure/build RC=0; `ctest --output-on-failure -j 4`: **190 tests, 189 passed, 1 failed** (`#138 gameplay.scoring_ui`, 9/11 sub-tests passed, 3 failed checks in `game_over_growth_and_choice` / `board_score_bindings_and_count_steps`). This failure is pre-existing in the integration source (also reported by a14/a49 on `f964d46c`), not caused by the GNM files or packaging (`host-ctest-summary.txt`).

### 2. Candidate runtime-complete staged PKG (confirmed hashes)

Built on agent-30 at `C:\dgps4-a30\work\p93_a48\out` (`out\release` for split metadata) with `PS4_ELF` = final ELF above, `PS4_SHADER_DIR` = my 7 `.sb`, `PS4_BUNDLE_DIR=C:/dgps4-a30/work/p93/bundle_v2`, a30 `agent30_runtime_staging.patch` tree, `PS4_EXTRA_FILE_LIST` = 310-line `interim_extra_files.tsv` (stage paths supplied via runtime_inputs + shaders + prepared manifest):

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Full PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,783,641,600 | `625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b` |
| `.pkg.part-aa` | 1,992,294,400 | `63dca00e8e678d686d4d72631d217c6979a2cf38d7bf31eff93c8055e0f45079` |
| `.pkg.part-ab` | 791,347,200 | `fc782f2d757239ca2182cb0e029020fbe50314b0e7dbdf32c7d548862ed7ba73` |
| Embedded ELF | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` |
| `eboot.bin` (fSELF `4f153d1d`) | 6,786,176 | `fd31e862244c07220dba5200b6c0ac09e93b994c2b47776fd60bcc6812ed2d5f` |
| `drunken_goddess.oelf` | 8,657,128 | `d61bfa3530d5a65b0616d8dd75dd84fca171069d599b59cc5f25c48b8c2e17b1` |
| `package-report.json` | 270,262 | `dd88ad39e4ca48783e849e1e79ff54482b58972a7e0f7c692c909fca20f12c5f` |
| `build-info.txt` | 2,643 | `09330bf035d07e6771bcac7bc5e77b68bf3ad1bd6c492a27ad19addc7a68bfd1` |
| `reproduce.sh` | 95,347 | `b426571a9004a6b3af38b97013b3bcee0000f58ba30e4df9086ba72972d1dcdd` |
| `release-manifest.json` | 1,760 | `7089c91a4e6c1e576d9705510f6f415a7455d907c9186ec91d612dab464c971b` |

- `eboot.bin` differs from a51's `d79edd0e...` only because `create-fself` embeds the input ELF path; the embedded ELF is byte-identical `be81fbd2`.
- Staging: 420 staged files, 418 non-header inner-PFS files, extras 318 / 190,390,187 B; `pkg_validate` 28 OK / 0 FAIL (`Limit=1, Hash=25, Signature=2`); `pkg_listentries` 14 entries including `PARAM_SFO`, `ICON0_PNG`; fresh `pkg_extract` produced 419 files = 418 matched + allowed `sce_sys/keystone`.
- **Missing boot-required inputs (confirmed):** the 420 staged files contain none of `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json` (matches a13/a20). The files exist in the final tree with the exact hashes a13 reported: `f65d1295...` / 119,926 B, `f393fbe3...` / 8,457 B, `a706f8b9...` / 491,557 B. Agent-13's host `dg_boot_slice_cli` built from final source on 318-staging: `ok=false AssetMissing: Boot.umap`; +blueprint_probe -> `AssetMissing: CS_Title_NewGame`; +title -> `MediaPlaybackFailed logo: load analysis/video/video_inventory.json`; +all 3 -> `ok=true reached_title=true ticks=2482` trace `f476557f2ade1144`. Fix: append the 3 files to the runtime extras (321 extras).

### 3. Fail-closed verification result: 46/48, FAIL on movie manifest/payload mismatch + missing boot inputs (confirmed)

Command on agent-30 (updated tool `e065d31d...` copied as `a48tools/verify_staged_v21.py`):

```bash
python C:/dgps4-a30/work/p93_a48/a48tools/verify_staged_v21.py \
  --release-dir C:/dgps4-a30/work/p93_a48/out/release \
  --work-dir C:/dgps4-a30/work/p93_a48/verify_work3 \
  --toolchain C:/dgps4-a30/work/p93/openorbis/OpenOrbis/PS4Toolchain \
  --elf C:/dgps4-a30/work/p93_a48/elf/drunken_goddess.elf \
  --validate-sb-script C:/dgps4-a30/work/p93_a48/a48tools/validate_sb.py \
  --json-out C:/dgps4-a30/work/p93_a48/verify_work3/verify.json
```

Output summary: `total=48 passed=46 failed=2 blocking_failed=2 runtime_complete=False mode=runtime-complete verdict=FAIL` (exit 2). Full result: `reports/evidence/p93/agent48/staged-candidate-verify.json`.

Passing (46): release manifest/SHA256SUMS/parts/join, package identity, PkgTool validate/types/listentries/fresh extract, all 418 staged inner-file hashes, extracted eboot, report/build-info cross-checks, ELF = final `be81fbd2` (not v2.0 `796913c1` / rehearsal `abc48516`), optional `ui_nav_rules.json` present, 47 atlas pages / 49,283,072 B, font manifest, 101 UI layout packages + screens/widget inventory/texture index/p18 bindings, 17 text tables, 3 manifest copies identical, 7 shaders + manifest digest.

Failing (2):

1. `runtime.required_files`: `required=34 missing_staged=[analysis/gameplay/blueprint_probe.json, analysis/gameplay/extracted/event_scripts/title.json, analysis/video/video_inventory.json]` (see above).
2. `runtime.movies`: `videos=85 expected=85 mismatched=19` (see below).

- Staged prepared manifest (all three copies: `movies/`, `assets/`, `analysis/video/prepared_movies_manifest.json`) is the committed **action-policy** manifest: 165,744 B, SHA-256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, `summary.output_bytes=376,766,973` (18 copy, 1 remux_faststart, 66 transcode).
- Staged `/app0/movies/movie_XX.mp4` payloads came from `bundle_v2/video` = **uniform720** bundle payloads: 118,386,369 B total (bundle manifest `e74af7a2...`, loose video SHAs match committed `analysis/video/video_fragment_uniform720.json`).
- The 66 transcode clips are identical under both policies (same section 5.1 recipe) and match. **19 clips mismatch** (18 `copy` + 1 `remux_faststart`), indices `0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84`. Examples: `movie_00` manifest 1,265,876 B / `6a3a400293ab...` vs staged 129,552 B / `2d677fa41f4a...`; `movie_68` 83,715,183 vs 20,567,661; `movie_51` 653,777 vs 100,550.
- Runtime behavior (`src/ps4_app/ps4_entry.cpp`, `src/runtime/video_service.cpp`, `video_catalog.cpp`): `resolve_movies_manifest` probes `/app0/movies/prepared_movies_manifest.json` first, then `/app0/assets/prepared_movies_manifest.json`, then `/app0/prepared_movies_manifest.json`, then `/app0/analysis/video/prepared_movies_manifest.json`; `resolvePreparedMoviePath` resolves `/app0/movies/movie_XX.mp4` from the manifest and does not fall back to `assets/video`. `VideoService::preloadImpl` does not hash or compare payload bytes/dimensions at load (only `output.hasAudio` and paths are used; decoder reads stream dimensions), so boot may survive, but the artifact declares false output hashes/bytes/dimensions for 19 clips and any manifest-to-payload parity check fails. This is an integrity/metadata defect, not a proven runtime boot failure.
- Same root cause affects a30's interim TEST PKG staging (identical inputs) and the 8-extra shape (assets manifest vs `assets/video`; plus the 8-extra PKG has no `/app0/movies` or `/app0/analysis`/`data` tree at all).
- Fix options (owner/a30/a44/a23 decision): (a) stage action-policy payloads (`prepare_movies.py` default policy, 376,766,973 B) under `/app0/movies` with the committed manifest; checked a30/a3/a5/a14/a40 — no `C:/dgps4-cache/analysis/video_prepared*` outputs present, a51 unreachable; or (b) generate a uniform720 prepared manifest matching `bundle_v2/video` payloads (`tools/ps4/prepare_movies.py --policy uniform720` on a host with the 85 payloads + ffmpeg, or a probe-derived manifest satisfying `validatePreparedMovieManifest`) and stage identical copies at `movies/`, `assets/`, `analysis/video/prepared_movies_manifest.json` + `PS4_PREPARED_MOVIES_MANIFEST`. The runtime manifest validator is strict (per-video output/verify metadata, summary consistency, `summary.pack_digest_sha256`), so a hand-edited partial manifest is not acceptable.

### 4. Release/delivery state (confirmed observation)

- GitHub public API at 19:23Z: releases are `504042956 ps4-fake-pkg-v2.0`, `504069780 bundle-uniform720-v2`, `503120779 ps4-fake-pkg-v1.0`, `502156281 originals`, `503116286 bundle-uniform720-v1`, `502207801 agent-state`; no `ps4-fake-pkg-v2.1` release/tag. Draft `504364633` remains unpublished/stuck per a30 (2/7 assets, a51 SSH unreachable).
- Coordinator directive 19:02Z: TEST/final package must be delivered as a single full `.pkg` via a large-file host (GitHub Releases rejects >2 GiB assets), never split parts. My candidate full PKG (`625189d9...`, 2,783,641,600 B) and a30's interim TEST PKG (`6c411665...`) are on a30; a30/a51 coordinate upload.

## Changes

New files only (no owner/other-agent files modified):

- `tools/ps4/p93/agent48/verify_staged_v21.py` (SHA-256 `e065d31d7ce129db2c04c9b51aa36251f9e29f14fe446aed6195db3207d9bc2d`): stdlib-only fail-closed verifier, schema `dgps4.p93.agent48-staged-v21-verification/1`; modes `runtime-complete` (default, runtime checks blocking) and `baseline` (runtime completeness non-blocking warnings, shaders still blocking); accepts split release dir (joins parts) or `--pkg` full-file delivery. Required runtime set is 34 paths (including the 3 boot-required inputs); a17's broader audit covers the full source-derived input set.
- `tools/ps4/p93/agent48/README.md` (SHA-256 `03deb1dff49a6d20891e1510790e2972e5f1bbe8349cf4a7252459dfb7d8080e`): usage and invariants.
- `tests/ps4/test_verify_staged_v21_agent48.py` (SHA-256 `c5afd11b9dd16afe22eb96cf653594c9e337d85694d389b7e990ca863f9f9874`): 13 unit tests (SHA256SUMS parsing, staging modes, extract round-trip/mutations, 47-page atlas/101 layouts/17 tables/85 movies synthetic runtime fixture incl. 3 boot inputs, missing movie, atlas corruption, layout/table missing, shader manifest mismatch, manifest-copy divergence/runtime-priority, baseline shape).
- `reports/evidence/p93/agent48/`: `elf_audit.json`, `source_audit.json`, `shader-manifest.json`, `host-ctest-summary.txt`, `staged-candidate-verify.json`, `candidate-release-manifest.json`, `candidate-SHA256SUMS.txt`, `candidate-build-info.txt`, `candidate-package-report.json` (270 KB derived JSON only; no binaries/payloads committed).

## Verification

- ELF rebuild + audits: `p93work/build_a48.sh`, `agent16/entry_audit.py elf` PASS 7/7, source PASS 10/10.
- Shader manifest: `python scripts/ps4/opengnm/validate_sb.py --sb-dir ... --target base --manifest ...` -> 7 OK, SHA-256 `8cfd506e...`.
- Host tests: `cmake --build host_ef7b --parallel 4` RC=0; `ctest --test-dir host_ef7b --output-on-failure -j 4` RC=8, 189/190 pass (only pre-existing `#138 gameplay.scoring_ui`; see `host-ctest-summary.txt`).
- Unit tests: `python -m unittest discover -s tests\ps4 -p "test_verify_staged_v21_agent48.py" -v` -> `Ran 13 tests in 6.674s - OK`; `py_compile` OK.
- Candidate PKG build on a30: `run_a48_final_staged.sh` -> package report ok/full, 318 extras, validate 28/0, extract 418/418, split verify OK.
- Independent verifier run on a30: 48 checks, 46 PASS, 2 FAIL (`runtime.required_files` 3 missing boot inputs; `runtime.movies` 19 mismatched clips), `runtime_complete=False`, exit 2; evidence JSON captured.
- Cross-team corroboration: agent-17 `p93` helper message 19:12Z reports identical 19-clip mismatch and same fix recommendation; agent-13 (19:15Z) and agent-20 (19:04Z) independently report the 3 missing boot inputs and their boot impact.

## Handoff / Next steps

1. Owner a51 / a30 / a44 / a23 add the 3 boot-required files to the runtime extras (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`, 321 extras total), then resolve the movie staging fix: generate the uniform720 prepared manifest from the 85 `bundle_v2/video` payloads (with real FFmpeg/probe metadata, valid `summary.pack_digest_sha256`, and `validatePreparedMovieManifest` passing) and stage identical copies at `movies/`, `assets/`, `analysis/video/prepared_movies_manifest.json`; alternatively regenerate action-policy payloads and stage them at `/app0/movies`. Then rebuild/repack; my verifier requires both fixes and should return 48/48 `runtime_complete=True` with final ELF `be81fbd2`.
2. Apply the full-file delivery directive (single `.pkg` via large-file host, not split parts); verify the hosted file with `--pkg <downloaded.pkg>` (my verifier checks identity SHA-256/bytes, magic, PkgTool validate 28/0, fresh extract 418 hashes + keystone, and runtime staging). Ensure the final release metadata records the full-file SHA-256 and `runtime_complete=true` evidence.
3. Keep `#138 gameplay.scoring_ui` visible as a pre-existing host-test failure in the integration source; it does not block packaging but should be fixed on its own task before claiming green host ctest.
4. PS4 console/emulator boot, GNM rendering, video playback and input flow on hardware remain PENDING; no hardware PASS is claimed by this helper slice.
5. Re-run unit tests after any tool change; evidence files and candidate artifact location are recorded above (`C:\dgps4-a30\work\p93_a48\out`, a30-only; never commit PKG or payloads).

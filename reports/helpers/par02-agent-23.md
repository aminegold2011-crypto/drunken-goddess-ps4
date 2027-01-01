# par02 helper — P02-E build pipeline fidelity (independent verifier agent-23)

## Summary

**Verdict: MISMATCH (port-side build pipeline / artifact provenance).**

Independent verification of parity row **P02-E** (build scripts, compile flags, input tree, stale objects/artifacts, OpenH264, `p16` delta, original-vs-port comparison) finds that the canonical published release artifacts are **not reproducible from their declared source commit** through a clean, self-contained pipeline. The canonical metadata package is internally self-consistent (hash tables match) and its inputs are demonstrably original-derived; the failures are provenance, stale inputs, an uncommitted packaging hotfix, and a source/binary contradiction.

Check counts from `tools/ps4/par02/agent23/verify_p02e_pipeline.py`: **2 PASS, 12 MISMATCH, 1 BLOCKED, 1 INFO**, exit code 1.

Candidate and ref pins verified in this run:

| Ref | Commit |
|---|---|
| `origin/main` | `eb38eb2d671d5b76367386ca4295f88bed61cb78` |
| `5ad3c14a` (declared `repo_commit_at_build`) | `5ad3c14af19980e608cbaf7f840f82773c52d967` |
| `origin/agent-2/p95` tip (merged p93) | `a520f1f10b4615923f5560f90e2937974afea171` |
| `2c594d42` (p95 previous) | `2c594d427ecd8ce812937b0572227aa940326d69` |
| `origin/agent-51/p93` delivery | `d8d0a25f634d0058f6997891dc3a73ffde1f6945` |
| tag `ps4-fake-pkg-v2.1` | `35e15deebadc136b9ad76ed51be3d407c6d2afa2` |
| `origin/agent-30/help-p95` | `c36300114485cf1ad792fda2ec7eca527e2cc92a` |
| `p16` delta `7fbce423` | `7fbce423ac8fcf804cc7fcaa832cff859052bac0` |

Canonical metadata audited from `origin/agent-51/p93` `reports/evidence/p93/release_metadata/`:

| File | Bytes | sha256 |
|---|---:|---|
| `build-info.txt` | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| `reproduce.sh` | 96,268 | `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` |
| `package-report.json` | 272,190 | `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` |
| `release-manifest.json` | 789 | `732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf` |
| `SHA256SUMS.txt` | 646 | `ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3` |

Canonical artifact pins: PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B; ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B; eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, 6,904,240 B; oelf `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3`, 8,797,320 B.

## Findings

### MISMATCH (12)

- **M1 / E-02 — Prebuilt ELF input provenance missing.** `build-info.txt` records `compiler=unused`, `linker=unused`, `cmake=unused`, `cmake_generator=n/a`, `cmake_target=drunken_goddess`, `render_ps4_gnm=ON`, `package_mode=full`, and only ELF *output* hashes (`elf_bytes`/`elf_sha256`), no ELF input path or compile flags. `reproduce.sh` has **0** mentions of `PS4_ELF`, `PS4_EBOOT`, `drunken_goddess.elf` or `fixed_elf` and does **not** export `PS4_RENDER_PS4_GNM`. `scripts/ps4/ci/build-ps4-full-package.sh` sets `NEED_BUILD=1` when neither prebuilt variable is supplied, so replay recompiles via CMake with the wrapper's `PS4_RENDER_PS4_GNM=OFF` default instead of reusing the prebuilt canonical ELF. Note: P02-B (agent-14, delivery `e670cfa6`) separately proved `a1b86d9f` is byte-identical when rebuilt from clean `5ad3c14a` and `2c594d42`; the ELF itself is reproducible, but this package run did not record its compile/packaging input provenance.

- **M2 / E-03 — `build-info.txt` `pkg_report_sha256` is wrong.** It carries `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, which is the **PKG** sha256 (same as `pkg_sha256`), not the actual `package-report.json` sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` (272,190 B).

- **M3 / E-04 — Declared build commit is not in the delivery lineage.** `reproduce.sh` declares `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`, but `git merge-base --is-ancestor` shows it is **not** an ancestor of p93 delivery `d8d0a25f` or tag `35e15dee` (and reverse ancestry is also false). `git diff --shortstat 5ad3c14a d8d0a25f` = `1512 files changed, 19848 insertions(+), 1795203 deletions(-)`; vs p95 tip `a520f1f1` = `138 files changed, 34519 insertions(+), 16831 deletions(-)`. `5ad3c14a` *is* an ancestor of p95 prev `2c594d42` and p95 tip `a520f1f1`. Owner a31's report that the on-host packaging tree matched p93 `d8` lineage plus an uncommitted hotfix is consistent with this, not with `5ad3c14a`.

- **M4 / E-05 — `reproduce.sh` is not self-contained.** It contains 636 occurrences of `C:/dgps4-a30`; `REPO_ROOT` (default `C:/dgps4-a30/work/p93_a44_final_p95p87/tree`, absent locally and absent on agent-30 now), `OO_PS4_TOOLCHAIN`, `PYTHON` (`C:/hostedtoolcache/windows/Python/3.12.10/x64/python`), `PS4_REFERENCE_DIR`, `PS4_SHADER_DIR` (`C:/dgps4-a30/work/p93_a48/shaders`) and `PS4_PREPARED_MOVIES_MANIFEST` (`C:/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`) are host-local defaults. `PS4_BUNDLE_DIR` is a mandatory caller env (`: "${PS4_BUNDLE_DIR:?Set PS4_BUNDLE_DIR to the validated bundle-v2 payload directory}"`). `PS4_EXTRA_FILE_LIST` is mentioned **0** times; instead 313 external mappings are embedded in `PS4_EXTRA_FILES` (all 313 host entries under `C:/dgps4-a30/...`, split analysis/=184, data/=43, movies/=86). Three boot-pin inputs (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`) are sourced from `C:/dgps4-a30/work/p93_a48/tree/...`.

- **M5 / E-06 — Canonical payload uses staged prefixes the clean packager rejects.** `package-report.json` has `staging.file_count=423`, `asset_file_count=96`, `extra_asset_file_count=321`, `staging.extras` length 321: kinds `shader`=7 (`assets/shaders/*.sb`), `extra`=314; prefixes `assets/`=8 (7 shaders + `assets/prepared_movies_manifest.json`), `analysis/`=184, `data/`=43, `movies/`=86. Clean `scripts/ps4/package_full.py` blob `e2059985c8c48bd79f34b24cc67948a193693a2d2790ec6685c06595dfec07de` (75,874 B, identical at `5ad3c14a`, `2c594d42`, p95 prev/tip, p93 `d8`, tag `v2.1`) has `ALLOWED_EXTRA_STAGE_PREFIXES=['assets/', 'movies/']`; `_validate_extra_stage_path('analysis/foo.json')` and `'data/foo.bin'` raise `PackageError: --extra-file staged path must be under assets/ or movies/`. **227 of the 313** `extra_file_at_build` entries are under `analysis/` or `data/` and would be rejected by the clean committed packager.

- **M6 / E-07 — CLI contradiction: `--extra-file-list` is passed by the wrapper but rejected by clean `package_full.py`.** Real CLI probe (`python package_full.py --mode fixture --out <tmp> --extra-file-list does_not_exist_extra_list.tsv`) on pre-fix refs exits **rc=2** with `unrecognized arguments: --extra-file-list` for `5ad3c14a`, `2c594d42`, p95 tip `a520f1f1`, p93 `d8d0a25f`, tag `35e15dee`; `main` `eb38eb2d` also rejects it. Yet on p95 tip, p93 and tag, `scripts/ps4/ci/build-ps4-full-package.sh` contains `--extra-file-list` **2** times and `scripts/ps4/ci/write_reproduce.py` contains it **2** times (supporting `--extra-file-list`). On unmerged `origin/agent-30/help-p95`, `package_full.py` is `ad441057537d769d00744ed4ca051eced790c95796eec3eda8b2f90f4a8cafc9` (76,868 B); its parser accepts `--extra-file-list` and `plan_extra_files(Namespace(... nonexistent list))` raises `PackageError: --extra-file-list not found: ...` without packaging.

- **M7 / E-08 — Canonical PKG was packaged with an uncommitted `package_full.py` hotfix; the committed fix is only on an unmerged branch.** Transfer copy `work/a30xfer/package_full.py` and the tree manifest entry are `954026b3902db8b2ad92f518b477a8aaf828dd003c9a371ef804ec9b7b3eabcb`, 76,855 B, `+22/-3` lines vs clean `e2059985`; it adds `--extra-file-list` and `analysis/`+`data/` staging prefixes. Committed equivalent `327885d2` on `origin/agent-30/help-p95` is `ad441057...`, 76,868 B, differing from the hotfix in only 3 help/docstring lines. Commits `327885d2` (package_full fix), `4b760064` (uniform720 manifest) and `4557c827` (merge) are **not** ancestors of p95 tip `a520f1f1`, p95 prev `2c594d42`, p93 `d8d0a25f`, tag `v2.1` or `main`; all three are ancestors of `origin/agent-30/help-p95` `c3630011`. (That branch's tip commit message claims a clean-worktree successor rebuild, PKG `284a21a2`, 2,785,411,072 B — noted by commit message only, not independently verified here.)

- **M8 / E-09 — In-tree `prepared_movies_manifest.json` is stale on every release/candidate ref.** Tracked `analysis/video/prepared_movies_manifest.json` is `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` (165,744 B, policy `action`, 376,766,973 B, resolutions 66×1280x720 + 1×1320x600 + 18×1920x1080, `pack_digest_sha256=0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d`) on `main`, `5ad3c14a`, p95 tip, p93 `d8` and tag `v2.1`. Canonical `build-info.txt`, `reproduce.sh` and `package-report.json` embed `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, policy `uniform720`, 118,386,369 B, 85/85 1280x720, `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`), staged at `assets/`, `analysis/video/` and `movies/prepared_movies_manifest.json`. Only unmerged a30 commit `4b760064` carries the updated manifest in-tree. The old and new manifests describe the same 85 inputs (`source_manifest` sha `5a3c8e2b...`).

- **M9 / E-11 — Clean default build path is fixture/GNM-OFF and lacks boot-pin validation.** On p95 tip and p93, `scripts/ps4/ci/build-ps4-full-package.sh` defaults `PS4_PACKAGE_MODE=fixture`, `PS4_RENDER_PS4_GNM=OFF`, empty `PS4_SHADER_DIR`, `PS4_PREPARED_MOVIES_MANIFEST`, `PS4_EXTRA_FILE_LIST`; `package_full.py` defaults `--reference-dir` to legacy `analysis/bundle` and has 0 boot-pin/manifest validation references. The canonical build required explicit overrides (`package_mode=full`, `render_ps4_gnm=ON`, `bundle_dir=/c/dgps4-a30/work/p93/bundle_v2`, external shader dir, external uniform720 manifest `370f53cf`, `extra_file_count=321`, `extra_file_list=.../extra_files_313.agent12.tsv` count 313, and prebuilt ELF). `reproduce.sh` does not export `PS4_RENDER_PS4_GNM=ON`, so a replay compile silently uses GNM-OFF.

- **M10 / E-12 — Canonical ELF has no compiled OpenH264/FFmpeg decoder backend, references 3 of 7 staged shaders, and predates `p16` delta.** Verified local canonical ELF `a1b86d9f...` (8,561,560 B, ELF64 x86-64 `ET_DYN`/PIE, entry `760728`): token counts `WelsCreateDecoder=0`, `WelsDestroyDecoder=0`, `WelsDecoderExt=0`, `avcodec_open2=0`, `avcodec_send_packet=0`, `avcodec_receive_frame=0`, `avcodec_version=0`, `avformat_open_input=0`, `ps4_openh264=1`, `ps4_ffmpeg_hook=1`, `PS4 decode hook factory returned null=1`; shader literals `clear.frag.sb=1`, `dg_2d.vert.sb=1`, `dg_2d.frag.sb=1`, `dg_scene3d.vert.sb=0`, `dg_scene3d.frag.sb=0`, `tri_static.vert.sb=0`, `tri_static.frag.sb=0`, `/app0/assets/shaders=1`, `libSceGnmDriver.so=1`; native `p16` rule symbols (`native_soul_endures_recall`, `native_bp_reward_interaction`, `native_notify_fam_defeated_by_skill_item`, `native_grant_key_item`) all 0. All 85 original extracted movies are H.264 per `extracted_manifest.json`. On p95: `src/video/CMakeLists.txt` defaults `DG_VIDEO_ENABLE_OPENH264` to `OFF`; `build-ps4-gnm.sh` forces `-DDG_VIDEO_ENABLE_OPENH264=ON` but only builds smoke targets `dg_ps4_firstlight dg_ps4_ui2d dg_ps4_video_smoke`; `build-ps4-runtime.sh` builds `drunken_goddess` but never sets OpenH264. `p16` delta `7fbce423` (U10 overflow fix per exe `0x144e08170`, U11/U18/U19 native search rules) is an ancestor only of `origin/agent-19/help-p93` and `origin/agent-30/help-p95`, not of `5ad3c14a`, p95 prev/tip, p93, tag or main.

- **M11 / E-13 — p93/tag/main trees lack `dg_scene3d` GLSL sources while payload stages `dg_scene3d.*.sb` from an external dir.** `git ls-tree -r` `.glsl` counts: `5ad3c14a`=11, p95 tip=11, p93 `d8`=9, tag `v2.1`=9, `main`=9; p93/tag/main are missing `src/render/ps4/shaders/dg_scene3d.frag.glsl` and `dg_scene3d.vert.glsl`. `package-report.json` stages 7 shaders including `assets/shaders/dg_scene3d.frag.sb` and `dg_scene3d.vert.sb` from the external `PS4_SHADER_DIR` (`C:/dgps4-a30/work/p93_a48/shaders`), so a clean replay from p93/tag/main cannot rebuild the full staged shader set.

- **M12 / E-14 — Integrated p95 candidate head inherits the p93 flag contradiction.** p95 tip `a520f1f1` merged p93 `d8d0a25f`: `build-ps4-full-package.sh` and `write_reproduce.py` now contain `--extra-file-list` 2 times each (p95 prev `2c594d42`: 0), while `package_full.py` remains old `e2059985...` (rejects the flag rc=2; prefixes only `assets/`, `movies/`). Any clean rebuild from the current p95 candidate head fails at the packaging/extra-list step.

### PASS (2)

- **E-01 — Canonical metadata hashes self-consistent.** Computed sha256 for `package-report.json`, `build-info.txt`, `reproduce.sh`, `release-manifest.json` match `SHA256SUMS.txt`; `release-manifest.json` entries match actual file bytes/sha256; the out-of-git PKG digest `c1d9a22a...` and 2,784,952,320 B cross-check between `SHA256SUMS.txt`, `build-info.txt` and `release-manifest.json`.

- **E-10 — Canonical inputs are original-derived.** Fresh hashes from `C:/dgps4-cache/original`: shipping exe 151,393,064 B `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (PE `MZ`), pak 592,471,391 B `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`, ucas 390,163,568 B `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b`. `analysis/video/extracted_manifest.json` `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b` (401,626 B; 85 movies, 484,012,981 B, all H.264) declares source pak `5ce71aed`/592,471,391 B, and all 85 extracted input sha256/bytes match the uniform720 manifest `370f53cf` inputs. Tracked `analysis/bundle_v2/manifest.json` `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` (1,131,680 B, 10 packs / 2,681 entries / 85 loose) matches `build-info.txt`; all 85 loose video entries match the uniform720 output sha256/bytes. Local `work/bundle_v2` snapshot matches the manifest and all 85 loose files but contains only **6 of 10 packs** (203,040,514 B; missing `packs/audio_bgm.dgpack`, `packs/audio_voice.dgpack`, `packs/textures.dgpack`, `packs/misc.dgpack`), so local bundle completeness is **not** claimed; full pack payload verification belongs to P02-D/P02-A and the canonical PKG.

### BLOCKED (1)

- **E-15 — Independent re-hash of agent-30 final packaging tree not possible now (owner-reported only).** Owner a31 reported (fleet-talk `#par02` 02:40:59Z) hashing `C:/dgps4-a30/work/p93_a44_final_p95p87/tree`: 1,566 files; vs `5ad3c14a` common 1,559 / same 1,330 / changed 229 / tree-only 6 / 5ad-only 1,262; vs p93 `d8d0a25f` 1,559 of 1,563 same, 4 diffs (`tools/ps4/release_gate/verify_p30_release.py` 73,150 B, `tests/ps4/test_p30_release_verifier.py` 34,646 B, `.gitattributes` 755 B, `scripts/ps4/package_full.py` 76,855 B `954026b3` uncommitted hotfix), 25 d8 evidence files absent; tree `.git` is a 49-byte gitfile pointing at dangling `C:/dgps4-a30/repo/.git/worktrees/pkgtree`. **Agent-23 independently probed agent-30 over read-only SSH at 2027-01-01T02:58:50Z** (`ssh agent-30`: user `runnervm4wwbs\rdp`, host `runnervm4wwbs`): `Test-Path "C:\dgps4-a30\work\p93_a44_final_p95p87\tree"` = **False**, parent directory does not exist, and `C:\dgps4-a30\work` contains only freshly created `a30_*` helper files — the canonical tree path is gone, so the exact final-tree hash list cannot be regenerated. A local transfer snapshot `work/a30xfer/a23_tree_manifest.txt` (1,565 entries, 168,238 B, sha256 `f5659187f6e375bc9638b37e3b18da14750404135854a4cea6fa8912d024826f`; package_full entry `954026b3`/76,855 B; build script entry `08b01432`/30,768 B) was compared against git: vs `5ad3c14a` (2,821 ref files) gives **common 1,559 / same 1,330 / changed 229 / tree-only 6 / ref-only 1,262 — matching owner's 5ad counts exactly**; vs p93 `d8` (1,588 ref files) gives common 1,563 / same 1,558 / changed 5 / tree-only 2 / ref-only 25, the 5 diffs being owner's 4 plus the older `scripts/ps4/ci/build-ps4-full-package.sh` (`08b01432`, 30,768 B vs d8 `c70393b4`, 31,408 B). Treat all final-tree numbers as owner-reported, not re-run by agent-23; the core provenance mismatch is proven independently of the final tree by E-04/E-06/E-07/E-08/E-09/E-12/E-13/E-14.

### INFO (1)

- **E-16 — Staging/extract counts recorded for P02-D cross-check.** `package-report.json`: `staging.file_count=423`, `asset_file_count=96`, `extra_asset_file_count=321`, extras length 321 (prefixes assets/ 8, analysis/ 184, data/ 43, movies/ 86; kinds shader 7, extra 314); `validation.pkg_extract.checked_files=421`, `matched_files=421`, `mismatches=[]`; `build-info.txt` `pkg_extract_checked_files=421`/`pkg_extract_matched_files=421`. (423 = 421 inner-PFS files checked + 2 PKG header entries `param.sfo`/`icon0.png`.) Local `work/agent12_verify_work/extract/uroot` is a partial extract snapshot (418 files); this helper does not claim an independent PKG extraction verdict — P02-D owns fresh extraction.

## Changes

Added on branch `agent-23/help-par02` (based on `origin/main` `eb38eb2d`); no existing repo code modified:

- `tools/ps4/par02/agent23/verify_p02e_pipeline.py` — deterministic reproducer for every P02-E check above (git lineage/diffs, metadata hashes, `reproduce.sh` parsing, per-ref clean-tree `package_full.py` parser/CLI probes, manifest/bundle checks, canonical ELF token scan, original cache hash verification, transfer-snapshot tree comparison).
- `reports/evidence/par02/agent23/p02e_results.json` — full machine-readable evidence (refs, checks E-01..E-16, package_full matrix, manifest summaries, original hashes, ELF header/tokens, tree-snapshot comparison).
- `reports/evidence/par02/agent23/p02e_console.txt` — console output of the canonical run.
- `reports/evidence/par02/agent23/agent30_tree_probe.txt` — read-only SSH probe log of agent-30 (E-15).
- `reports/helpers/par02-agent-23.md` — this helper report.

## Verification

Run from `C:\dgps4-a23\repo` (branch `agent-23/help-par02`):

```powershell
python tools\ps4\par02\agent23\verify_p02e_pipeline.py --repo . --original C:\dgps4-cache\original --out reports\evidence\par02\agent23\p02e_results.json
```

Observed output (also in `reports/evidence/par02/agent23/p02e_console.txt`), exit code **1**:

```json
{
  "verdict": "MISMATCH",
  "summary": {"PASS": 2, "MISMATCH": 12, "BLOCKED": 1, "INFO": 1},
  "out": "reports\\evidence\\par02\\agent23\\p02e_results.json"
}
```

Checks E-01 through E-16 printed as listed in the Summary/Findings above. Independent corroborating probes performed in this session: fresh `python bin\ps4-fetch.py ensure` restored `C:\dgps4-cache\original`; fresh hashes of original exe/pak/ucas; `git merge-base --is-ancestor` for `5ad3c14a`, `327885d2`, `4b760064`, `4557c827`, `7fbce423` across candidate refs; `git archive <ref> scripts/ps4` + real `package_full.py` CLI invocation per ref (rc=2 pre-fix); `readelf`-style ELF header/token scan of local canonical ELF `a1b86d9f`; read-only `ssh agent-30` path probe recorded in `agent30_tree_probe.txt`. Cross-team context reused as context only (not re-claimed here): P02-B agent-14 `e670cfa6` (clean rebuilds byte-identical `a1b86d9f`; tag/main lack `5ad3c14a` and build `cbf7fdd3`), P02-D agent-29/59/54 (PASS with caveats on PKG extraction/staging).

## Handoff / Next steps

1. **Land the packaging fix and uniform720 manifest in the release lineage.** Merge/cherry-pick the committed `package_full.py` fix (`327885d2` / `ad441057`) and updated `prepared_movies_manifest.json` (`370f53cf`, commit `4b760064`) onto the canonical p93/p95/main lineage, plus the `p16` delta `7fbce423` (U10 `0x144e08170` overflow fix, U11/U18/U19 native search rules) currently only on `agent-19/help-p93` and `agent-30/help-p95`. Do not reuse the uncommitted `954026b3` hotfix.
2. **Make `reproduce.sh` self-contained.** Export the actual build commit and compiler flags (`PS4_RENDER_PS4_GNM=ON`, CMake toolchain/target), either export `PS4_ELF`/`PS4_EBOOT` with pinned sha256 or record the exact compile command that produces `a1b86d9f`; replace all `C:/dgps4-a30/...` defaults with repo-relative paths or hash-pinned manifest inputs; include the 3 boot-pin files and all 7 shader `.glsl` sources (including `dg_scene3d.{frag,vert}.glsl`) in the committed tree instead of `C:/dgps4-a30/work/p93_a48/shaders`; pass the 313-entry extra list as a tracked hash-pinned TSV rather than embedding host paths.
3. **Fix metadata and release-gate checks.** Correct `build-info.txt` `pkg_report_sha256` to the real `package-report.json` digest; add `elf_input_path`/flags fields; make `build-ps4-full-package.sh` fail closed (no silent `fixture`/`RENDER_PS4_GNM=OFF` on full-package intent), validate boot pins and manifest in `package_full.py`, and reject dirty/untracked source trees (including uncommitted `package_full.py` or dangling `.git` gitfile worktrees) before packaging.
4. **Close the decoder/shader/p16 runtime gaps.** Compile the OpenH264/FFmpeg decoder backend into the actual `drunken_goddess` runtime target (currently enabled only for smoke executables, 0 `Wels*`/`avcodec*` symbols in ELF `a1b86d9f`), ensure `dg_scene3d.*.sb`/`tri_static.*.sb` are referenced by the runtime, and rebuild the ELF after integrating `p16`.
5. **Publish a clean successor and re-verify.** Rebuild PKG/ELF from a clean checkout of the fixed commit with no external agent-30 files, regenerate `reproduce.sh`/`build-info.txt`/`package-report.json` and successor tag/manifest, then rerun `verify_p02e_pipeline.py` and the P02-A/B/D gates. Until then tag `ps4-fake-pkg-v2.1` and current p95 candidate head `a520f1f1` remain **MISMATCH** on P02-E.

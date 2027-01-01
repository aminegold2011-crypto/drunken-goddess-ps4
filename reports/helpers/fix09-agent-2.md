# fix09 — Helper report: downstream bundle/metadata pin refresh + deterministic movie pin checker

Agent: agent-2 (helper), branch `agent-2/help-fix09`, 2027-01-01.
Base: `origin/main` `c51e21314b54c6527e39877aeffbe926511fe54d` merged with owner agent-1's `3fefeec1f50cc216af19452a8ec20819f4054861` (`agent-1/fix09`) in merge commit `a2f4ab8c8b633a2aac4c1e0ab0ae03037eb58a7d` (clean, no conflicts), then helper commit `b20adc607229808af728649539623fd2677a76e0` (14 files, +1693/-88).

## Summary

I did the unlanded downstream consistency slice of fix09 on top of owner `3fefeec1`, and independently verified the owner's core claims on a fresh host build:

1. **Pin refresh for the new canonical x10/x11 artifacts** (`bundle_lock.json`, `budget_report.json`, `budget_report.md`, `bundle_report.json`, `analysis/release_gaps.json`, `docs/RELEASE_GAPS.md`, `docs/architecture/video_runtime.md`, `docs/ps4/bundle_build.md`, `docs/ps4/movie_preparation.md`, `analysis/bundle/README.md`, `tools/assets/README.md`, `scripts/ps4/package_full.py`, and both video fragments' downstream references) so every downstream metadata hash/size/doc row matches the canonical `uniform720` manifest `370f53cf…` and fragments `b6801f6b…`.
2. **New deterministic repo-wide gate** `tools/assets/check_movie_pins.py` (1280 lines, pure stdlib, offline, no payload cache/timestamps) + `tests/assets/test_check_movie_pins.py` (16 tests) that fails on any re-staling of the canonical manifest/fragments/config fragment, x10/x11 lock/report/docs rows, or `package_full.py` reference pins.
3. **Independent verification of owner `3fefeec1`**: own scratch verifier (`independent_verify_agent2.py`, 654 checks, 0 errors) + `check_movie_pins.py` (`[PASS] checks=6945 errors=0`), fresh CMake/clang/Ninja host build + direct test binaries reproducing owner's numbers (`dg_runtime_tests` checks=6701 with pack_digest `a670e088…`, fam integration 16/16, boot sequence 49/49, boot slice 12/12, runtime_app 18/18), plus `check_release_gaps.py` PASS.

PS4 console decode/playback/first-frame remains **PENDING** (no PS4 hardware in this session). Raw original cache `C:\dgps4-cache\original` is not present on this replacement RDP, so original-vs-port comparison here is against the committed owner evidence (original exe VA `0x144e488c0` `BCS_BootNoticeWidget::GetLocalizedLogoMovie` rule), the canonical pinned manifest/fragments, and `reports/tasks/fix09.md`; I did not re-extract raw originals.

## Findings

### Canonical artifacts on the merged tree (recomputed from bytes)
| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/video/prepared_movies_manifest.json` | 292,017 | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` |
| `analysis/video/video_fragment.json` | 58,168 | `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e` |
| `analysis/video/video_fragment_uniform720.json` | 58,168 | `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e` |
| `analysis/config/config_fragment.json` | 2,993 | `af8d1689d59af8ef4a7c9d955f0c138863e3d45219ae0236aa2e9bc1cb59ab3c` |
| `analysis/bundle/bundle_lock.json` (refreshed) | 21,241 | `796a2fa3856ea90a7df7178b2115a72933250ac849410f2abd43b53d99540246` |
| `analysis/bundle/budget_report.json` (refreshed) | 22,408 | `efc2de94094a03ab7fb9c25e8ae59cdc99faa1e1b4b7fbf1b637b445ffca6d1c` |
| `analysis/bundle/budget_report.md` (refreshed) | 12,939 | `7bcc9bda182663ef614ec8c6c471a854d54763569da6973f409596842317a011` |
| `analysis/bundle/bundle_report.json` (refreshed) | 60,932 | `4e0e2071cf22abb6e54a236991b339b3d7c5565f9355005b71219522427c28d8` |

Unchanged canonical pins reconfirmed: `analysis/bundle/manifest.json` 1,111,625 B `2e4720f653ec9286…`, `sha256_index.json` 15,061 B `7a8e888e32fcfda8…`, `SHA256SUMS` 8,165 B `25e61b00f802a3c4…`; `package_full.py` constants `REFERENCE_TOTAL_BYTES=2543275823`, `REFERENCE_PACK_COUNT=10`, `REFERENCE_ENTRY_COUNT=2633`, `REFERENCE_LOOSE_COUNT=85`. Only `REFERENCE_SHA256["bundle_lock.json"]` changed in `package_full.py` (1 line), to `796a2fa3…`.

### Owner `3fefeec1` core claims reproduced independently
- Manifest is pure CRLF (10,923 lines), schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 videos with contiguous indices 0..84, all `transcode`, `summary.escalated=0`, outputs 85/85 passed, failed 0, output bytes 118,386,369, input bytes 484,012,981. Recomputed pack digest from index/action/input sha/output sha/output bytes (independent implementation in `a2_verify_fix09.py`, not importing the repo checker) = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, matching `summary.pack_digest_sha256` and the host `dg_runtime_tests` report.
- Logos 68/69/70 (EN/JP/SC) all map to `movies/movie_68..70.mp4` -> `/app0/movies/movie_68..70.mp4` (single canonical layout, no `/app0/assets/video` duplicate), output 1280x720 High@L4.0, output hashes `6badd1ba…ce05`, `a72717ad…a974`, `bf404489…600a` at 20,567,661 / 20,693,764 / 20,171,956 B, input 1920x1080; fragments' 85 entries match manifest output sha256/bytes and 1280x720 metadata.
- `bundle_report.json` declares 101 artifacts; all 6 local files among them (`bundle_lock.json`, `budget_report.json`, `budget_report.md`, `bundle_report.json`, `manifest.json`, `sha256_index.json`, `SHA256SUMS` when present locally) match their recorded bytes/sha256, and `artifacts == verification.determinism.artifacts`.
- `analysis/release_gaps.json`: 13 `analysis/` artifact records all match bytes/sha256; `bundle_snapshot.action_variant` = raw_video_bytes 118,386,369, projected_total_bytes 2,543,275,823, over_budget_bytes -141,078,737.
- Boot logo selection: `compile_config_data._logo_variant_for_language` matches the recovered original `BCS_BootNoticeWidget::GetLocalizedLogoMovie` (exe VA `0x144e488c0`) semantics on 22 cases (`ja*` -> JP; `zh-Hans*`, exact `zh-CN`/`zh-SG` case-insensitive -> SC; `zh-Hant`, `zh`, `jp`, `ko`, `xja`, `zh-CN-x` -> EN); `data/config/boot_config.json` 15-code table has `ja=JP`, `zh-Hans=SC`, all others EN, and logo movies `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4`; `compile_config_data.py --check` reports all 7 outputs match.
- Fresh host build (clang 20.1.8 from `C:\Program Files\LLVM\bin`, CMake 3.31.6, Ninja, Release, `DG_BUILD_TESTS=ON`, `DG_VIDEO_ENABLE_FFMPEG=OFF`, `DG_RENDER_PS4_GNM=OFF`) built 455/456 steps, exit 0. Direct binaries: `dg_runtime_tests` exit 0 checks=6701 (pack_digest `a670e088…`), `dg_fam_integration_tests` 16/16, `dg_fam_runtime_tests` 15/15, `dg_boot_sequence_tests` 49/49, `dg_boot_slice_tests` 12/12, `dg_runtime_app_tests` 18/18, `dg_tests` 29/29; ctest subset (`dg_boot_sequence_tests`, `dg_boot_slice_tests`, `boot_slice_cli_golden`, `dg_runtime_app_tests`) 4/4 passed, and the **full ctest suite passed 141/141** (0 failures, 25.78 s; owner reported 140/141, likely one environment-sensitive test on their run). This matches owner's claims except the owner's "fam 16/16" corresponds to `dg_fam_integration_tests` (not `dg_fam_runtime_tests`, which has 15).
- `test_build_movie_pack.py`: ran 17 tests OK with 2 `skipped` (prepared payload cache absent, host ffmpeg absent); the file defines 19 `test_` methods, so owner's "19 tests" is file-method count, not executed count — the 2 skips are environment-bound, not failures.

### Residual / not fixed here
- `analysis/bundle/budget_report.md` metadata hashes were hand-refreshed to match payload-derived JSON; the full `~2.5 GiB` payload tree and legacy `analysis/bundle` v1 metadata were **not** regenerated by owner or me. `resolution=overlay` remains for `x01`/`x04`/`x05` as documented in owner report.
- `x264` payload bytes are host-dependent (owner: EPYC 82/85 vs Xeon 85/85); the canonical manifest hashes are the contract, payloads are not committed.
- Logo source is 1080p while the `uniform720` output is 720p (original 1080p over budget) — expected policy tradeoff, documented by owner.
- PS4 console decode/playback/first-frame/crash verification remains PENDING (no console evidence).
- Peer helper agent-34's unmerged branch `agent-34/help-fix09` @ `7ea15da` (on owner `3fefeec1`) hardens `build_movie_pack.py` staged-layout `source_root` derivation and `prepare_movies.py --verify-only` strict contract (+10 tests, report) — not merged into my branch; recommend integrator cherry-pick it with fix09.

## Changes

Branch `agent-2/help-fix09` (`b20adc6` on merge `a2f4ab8`, merge of `origin/main` `c51e213` + owner `3fefeec1`):
- **New**: `tools/assets/check_movie_pins.py` — deterministic, offline, pure-stdlib checker (`--json`, `--repo-root`, exit 0/1): canonical manifest bytes/hash/CRLF/policy/digest/logos; both video fragments vs manifest; config fragment hash; x10/x11 bundle lock/report/docs rows and artifact self-consistency; `package_full.py` reference pins; budget/release-gaps arithmetic; boot-config logo rule; stale-token scan over active files (reports excluded; historical `docs/ps4/movie_preparation.md` excluded from the negative stale scan because it deliberately preserves pre-fix09 tokens, while its current claims are checked positively). Result: `checks=6945 errors=0`.
- **New**: `tests/assets/test_check_movie_pins.py` — 16 tests: repo PASS, `--json` shape/exit codes, and negative controls (mutated/stale manifest hash, fragment mismatch, stale x10/x11/bundle pins, stale doc rows, stale `package_full` reference, logo rule matrix, etc.). Result: `Ran 16 tests ... OK`.
- **Refreshed pins/docs**: `analysis/bundle/bundle_lock.json`, `budget_report.json`, `budget_report.md`, `bundle_report.json`, `analysis/bundle/README.md`, `analysis/release_gaps.json`, `docs/RELEASE_GAPS.md`, `docs/architecture/video_runtime.md`, `docs/ps4/bundle_build.md`, `docs/ps4/movie_preparation.md`, `tools/assets/README.md`, `scripts/ps4/package_full.py` (1-line reference sha only).
- **Evidence**: `reports/evidence/fix09/agent2/` — `check_movie_pins.txt`, `test_check_movie_pins.txt`, `check_release_gaps.txt`, `test_package_full_movies.txt`, `test_build_movie_pack.txt`, `test_build_game_bundle.txt`, `test_check_asset_pipeline.txt`, `test_build_manifest.txt`, `test_compile_config_data.txt`, `compile_config_data_check.txt`, `independent_verify_agent2.py`, `independent_verify_agent2.json`, `host_build_ctest.txt`, `ctest_full.txt` (all captured at commit `b20adc6`, fresh `.txt`/`.json`; old untracked `.log` files removed).
- `board/tasks.json` untouched (`git diff origin/main HEAD -- board/tasks.json` = 0 lines).

## Verification

All commands run in `C:\dgps4-a2\repo` at `b20adc6` (Windows, Python 3.12.10). Evidence is in `reports/evidence/fix09/agent2/`:
- `python tools\assets\check_movie_pins.py` -> `[PASS] check_movie_pins v1.0: checks=6945 errors=0`, exit 0.
- `python tests\assets\test_check_movie_pins.py` -> `Ran 16 tests`, OK, exit 0.
- `python C:\Users\RDP\AppData\Local\Temp\opencode\a2_verify_fix09.py C:\dgps4-a2\repo` (independent scratch verifier, 654 checks) -> `ok True checks 654 errors []`, exit 0; JSON copied to `independent_verify_agent2.json`.
- `python tools\ci\check_release_gaps.py` -> `Summary: 6 passed, 0 failed (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8, docs_links_checked=296, report_bytes=12889)`, `RESULT: PASS`.
- `python tests\ps4\test_package_full_movies.py` -> `Ran 7 tests`, OK.
- `python tests\assets\test_build_movie_pack.py` -> `Ran 17 tests`, OK (2 skipped: payload cache/ffmpeg absent; 19 `test_` methods defined).
- `python tests\assets\test_build_game_bundle.py` -> `Ran 8 tests`, OK.
- `python tests\assets\test_check_asset_pipeline.py` -> `Ran 14 tests`, OK.
- `python tests\assets\test_build_manifest.py` -> `Ran 18 tests`, OK.
- `python tests\assets\test_compile_config_data.py` -> `Ran 32 tests`, OK; `python tools\assets\compile_config_data.py --check` -> `OK: 7 outputs match compiled bytes (5 payloads + index + fragment)`.
- Fresh host CMake/Ninja/clang build + direct binaries + `ctest -j 4 --output-on-failure` -> `100% tests passed, 0 tests failed out of 141`; see `host_build_ctest.txt` and `ctest_full.txt`.
- `python -m py_compile tools\assets\check_movie_pins.py tests\assets\test_check_movie_pins.py scripts\ps4\package_full.py` -> exit 0; `git diff --cached --check` -> exit 0; `git merge-tree` merge of `c51e213` + `3fefeec1` clean.

## Handoff / Next steps

- Integrator: merge/cherry-pick `agent-2/help-fix09` (it already contains main `c51e213` + owner `3fefeec1`, so fast-forward/merge brings both my 14-file slice and owner fix09). Branch head `b20adc6` plus this report/evidence commit.
- Keep `tools/assets/check_movie_pins.py` in CI/host validation lane, alongside `tools/ci/check_release_gaps.py` and `tools/assets/test_check_movie_pins.py`.
- Re-run `python tools\assets\check_movie_pins.py` after any future change to manifest/fragments/config/bundle metadata or `package_full.py` constants; update canonical pins in the checker only when the manifest is genuinely regenerated.
- Optional: cherry-pick agent-34's `7ea15da` verify-only/pack hardening; backport the single `/app0/movies` layout + manifest staging + `validate_loose_on_mount=false` + boot logo rule to `p95`/`p93` as owner noted; obtain PS4 console decode/playback/first-frame and crash-free boot evidence on hardware before claiming release.

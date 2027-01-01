# p95 helper agent-30 — release-packaging closure: clean-worktree successor single-file v2.1 rebuild + fail-open fix + independent host audit

## Summary

Unique p95 helper slice (non-overlapping with owner/a19/a22 gate reruns):
**release-packaging closure** — rebuild a corrected successor single-file v2.1 PKG from committed source on `agent-30/help-p95` (clean detached worktree at `327885d2`) and independently audit it host-side against pinned expectations and peer-captured original-game evidence.

What this delivers:

- Committed `scripts/ps4/package_full.py` `--extra-file-list` TSV support and `analysis/`/`data/` extra staging prefixes (`327885d2`, + unit test) — closes a **real clean-checkout fail-open** where `PS4_EXTRA_FILE_LIST` was silently ignored, producing a green-gate PKG (`d0cd69e6`, 28/0 validate, 108/108 extract) missing all 313 TSV extras / 3 boot pins / shaders / manifest.
- Committed the uniform720 prepared-movie manifest `370f53cf…` (292,017 B, byte-exact CRLF via `.gitattributes -text -eol`) in-tree (`4b760064`), so a repo-default rebuild no longer stages stale `1df0c144`.
- Merged the p93 final v2.1 delivery `d8d0a25f` (`4557c827`), bringing the `PS4_EXTRA_FILE_LIST` build-script/`write_reproduce.py` support onto the p95+p87+p16 candidate (`7fbce423`).
- Rebuilt on D: from committed branches only (worktree with `.git`): PKG `284a21a2a29725badf05caf719116143b9cad0f5bdc8a58ebd42547c050c39cb`, **2,785,411,072 B**, ELF `881542f9…` (p16 post-closure + OpenH264 ON), eboot `d2c4e5d8…`, 422 uroot files, 3 boot pins, 3× manifest `370f53cf…`, 7 shaders, 321 extras, `reproduce.sh` with real 40-hex `repo_commit_at_build='327885d25d1b2cb16d2cc2852abacc0d2c242a04'`.
- Independent verification: p30 release verifier **PASS 160/160** (single-file mode), agent-30 audit **PASS 20/20**, ELF token scan **PASS**, boot-slice host differential **PASS** (successor reaches title ticks=2482 trace=`f476557f2ade1144` 12/12; negative control minus 3 boot pins and interim `6c411665` extract both reproduce `AssetMissing: missing asset: Boot.umap` ticks=1 trace=`8aa089cfd8f274bd`).

**Truthful verdict: BLOCKED / PENDING_CONSOLE.** No physical PS4 console run exists (PS4 console evidence is PENDING 12/12), the successor commit/PKG is not on `main`, tagged, or published, and owners a2 (p95) / a51 (p93) must adopt these commits, refresh the live-release expectation manifest, and obtain real console evidence before any `RELEASE_READY` claim. Host-only proof is not console proof. Nothing was uploaded/published and no owner branches were modified.

## Findings

### 1. Clean-checkout fail-open confirmed and fixed (`327885d2`)

`d8d0a25f`/`35e15dee` added `PS4_EXTRA_FILE_LIST` handling to `scripts/ps4/ci/build-ps4-full-package.sh` and `scripts/ps4/ci/write_reproduce.py`, but `scripts/ps4/package_full.py` had neither the `--extra-file-list` argument nor `analysis/`/`data/` in `ALLOWED_EXTRA_STAGE_PREFIXES` (only `assets/`, `movies/`). A clean checkout builds with exit 0 and green gate results:

| Attempt | Tree commit | Result |
| --- | --- | --- |
| 1 | `4b760064` (no list support) | rc=0, PKG `d0cd69e61137784f5b4dd549386d41f5011f5bc75148f49b9e6be66580a7ab20`, 2,579,365,888 B, `pkg_validate` 28/0, `pkg_extract` 108/108 — **FAIL-OPEN**: 313 TSV extras / 3 boot pins / 7 shaders absent; would crash on console like the interim class (`AssetMissing Boot.umap`). |
| 2 | `4557c827` | rc=1 `package_full.py: error: unrecognized arguments: --extra-file-list` (build script already passed it). |
| 3 | `327885d2` (fix + test) | rc=0 `BUILD_OK`; PKG `284a21a2…` 2,785,411,072 B, 321 extras, 422 uroot files. |

The fix adds `--extra-file-list TSV` parsing (`HOST<TAB>STAGE_REL`, blank/`#` lines skipped, missing/malformed lines and unsafe prefixes raise `PackageError` fail-closed), allows `("assets/", "movies/", "analysis/", "data/")`, updates help text, and adds `test_plan_extra_file_list_tsv_analysis_and_data_prefixes` in `tests/ps4/test_bundle_reference.py`. Note: agent-22 had captured equivalent staging logic only as an uncommitted patch `staging_agent30_plus_count_fix.patch` on `origin/agent-22/help-p93` @ `867ad25a`; it was never on `main` or the p95 candidate.

### 2. Successor clean rebuild (`D:\dg30_p95_successor`, commit `327885d2`)

Built with OpenOrbis v0.5.4 toolchain (`3c7cd5bb…`), `PS4_ELF` = a19 ELF `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` (9,092,056 B, built from p16 post-closure + `-DDG_VIDEO_ENABLE_OPENH264=ON`), bundle-v2 (`game-bundle-v2`, label `bundle-uniform720-v2`), 7 GNM `.sb` shaders, in-tree manifest `370f53cf…`, TSV `extra_files_313.agent12.tsv`.

- PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: **2,785,411,072 B**, sha256 `284a21a2a29725badf05caf719116143b9cad0f5bdc8a58ebd42547c050c39cb`, magic `7f434e54`
- ELF `881542f9…` 9,092,056 B; eboot `d2c4e5d8c26db7857c2830137ea931c3fd3f10ed95606888b3732a8083d271bc` 7,382,448 B; oelf `0eb12e27…` 9,329,960 B
- `pkg_validate`: 28 OK (Limit 1, Hash 25, Signature 2), 0 FAIL; `pkg_extract`: verified 421/421 staged inner-PFS files
- staging: 423 entries (analysis 184, assets 104, movies 86, data 43, sce_sys 3, sce_module 2, eboot.bin 1); `extra_asset_file_count=321`, `extra_asset_total_bytes=191,388,946`
- bundle totals: 10 packs / 2,681 entries / 85 loose / 2,563,189,791 B (pack 2,444,803,422 + loose 118,386,369), budget 2,684,354,560 (headroom 121,164,769), reference verified, 85/85 loose hashes verified
- `build-info.txt` sha256 `c750615b…`, `package-report.json` sha256 `fd3afde5…`, `reproduce.sh` sha256 `3dec3ebd…`, `release-manifest.json` sha256 `999eda05…`, `SHA256SUMS.txt` 646 B with `# full_package=IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg bytes=2785411072 sha256=284a21a2…`
- `reproduce.sh`: `PS4_PACKAGE_MODE=full`, `PS4_SPLIT_RELEASE=0`, `PS4_SPLIT_CHUNK_BYTES=1992294400`, `# repo_commit_at_build='327885d25d1b2cb16d2cc2852abacc0d2c242a04'` (real 40-hex; fixes a19 `961a4c82` `unknown` defect), 313 extra entries, `prepared_movies_manifest_sha256=370f53cf…`, `elf_sha256`/`eboot_sha256` recorded.

### 3. Independent p30 single-file verification: PASS 160/160

`verify_p30_release.py` on the staged single-file release dir (`make_release_stage_single.py`): manifest schema `dg.ps4-release-single/1`, no split parts, exactly 6 entries (PKG + 5 metadata files), manifest/sums/pkg bytes and sha256 all match actual files on disk, `reproduce` commit/split/mode checks, build-info/report/bundle-reference checks all pass — **`PASS mode=release checks=160/160 failed=0 errors=0 warnings=0`**.

### 4. Independent agent-30 audit (`tools/ps4/p95/agent30/verify_successor_a30.py`, 20/20 PASS)

Evidence: `reports/evidence/p95/agent30/successor_audit.json` (tool sha256 `6c068e784f566ade659fc463a671a477268ed2ca4d13248d4a718de5139fffcf`).

- uroot extracted from rebuilt PKG: 422 files — analysis 184, assets 104, movies 86, data 43, sce_module 2, sce_sys 2, root `eboot.bin` (421 staged + `sce_sys/keystone` 96 B not in staging, same as a22)
- boot pins exact: `analysis/gameplay/blueprint_probe.json` `f65d1295…` 119,926 B; `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3…` 8,457 B; `analysis/video/video_inventory.json` `a706f8b9…` 491,557 B
- uniform720 manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B) at all 3 paths: `analysis/video/`, `assets/`, `movies/`
- 7 shaders exact pinned sha256/bytes: clear.frag 240, dg_2d.frag 340, dg_2d.vert 228, dg_scene3d.frag 384, dg_scene3d.vert 308, tri_static.frag 248, tri_static.vert 304
- 313/313 TSV destinations in uroot with sha256/bytes equal to host sources (0 mismatches); extras total 321 (313 TSV + 7 shaders + 1 env-staged `assets/prepared_movies_manifest.json`) = 191,388,946 B
- movies: 85/85 manifest outputs present in uroot with exact sha256/bytes; recomputed pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` matches; totals 484,012,981 B input → 118,386,369 B output; input resolutions 2560x1440×66, 1920x1080×18, 1320x600×1; outputs 1280x720 High@L4.0 ×85; `video_inventory` 85/85 names+input sha256 matched
- ELF: a19 `elf_token_scan.py` re-run **PASS** (`elf_token_scan_a19_tool.json`): bytes 9,092,056, sha `881542f9…`, zero Windows host tokens, no `C:/Program Files/Git/app0/assets/shaders`, exactly 1 clean NUL-wrapped `/app0/assets/shaders` (offset 0x5a9205); OpenH264 markers: `WelsCreateDecoder`=2, `ps4-openh264-software-decode`=1, `OpenH264 v2.6.0`=1. Note: a19's own `elf_token_scan_881542f9.json` was not on its branch; this run regenerates the evidence.
- eboot: magic `4f153d1d`, embedded ELF at 0x120 (`e_machine=62`), 1 clean NUL-wrapped shader token at 0x5a8ee5. Honest observation: one host path string `D:/dg30_p95_successor/out/drunken_goddess.elf` appears at offset 0x6d0549 in create-fself SELF metadata (provenance only; embedded ELF has zero host tokens, no runtime /app0 path impact).
- source tree: `.git` present; `src/gameplay/search_collection.cpp` sha256 `6a7ee7e5…` contains U10 wrap fix (`win_plus_one_bits`/`win_sum`, exe comment `0x144e08212`); `src/gameplay/search_native_rules.cpp` present sha256 `14114924…` (p16 post-closure delta from `7fbce423`).

### 5. Boot-slice host check (a44 CLI, sha256 `a0011ee6…`)

| Sample | Expected | Observed | Result |
| --- | --- | --- | --- |
| successor uroot (422 files) | title_ok | rc=0, reached_title=true, ticks=2482, trace=`f476557f2ade1144`, final_phase=title, assets 12/12 | PASS |
| negative control (hardlink copy minus only the 3 boot pins) | interim_fail | rc=1, `AssetMissing: missing asset: Boot.umap`, ticks=1, trace=`8aa089cfd8f274bd`, reached_title=false, assets 0/12 | PASS (matches crash signature) |
| interim `6c411665` extract (`work/p93/interim_indep_extract/uroot`) | interim_fail | missing exactly the 3 boot pins, stale manifest `1df0c144…` 165,744 B, rc=1, `AssetMissing: missing asset: Boot.umap`, ticks=1, trace=`8aa089cfd8f274bd`, assets 0/12 | PASS (reproduces user-reported crash on host boot-slice) |

This confirms at artifact level that the crash-class interim package fails because `/app0` is missing the 3 boot pins (plus stale manifest; prior a19 evidence also records the interim ELF `d6942f9a` mangled shader dir), and the successor package carries the fix. **This is host boot-slice evidence only; no PS4 console run was performed.**

### 6. Original-game comparison (peer-captured evidence only)

Original game files are **not provisioned on agent-30** (`C:\dgps4-cache` does not exist), so no local re-run against original binaries/media is claimed; citations are pinned in `reports/evidence/p95/agent30/original_compare_citations.json`:

- `origin/agent-19/help-p93` @ `5b60baba`: original Shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B; U10 probe PASS 39/39, gate VA `0x144e08212..0x144e08241`, file offset 81819666, hex `8b8774020000ffc083f8017cd185db7ecd398f380200007cc5486396a800000085d27eba4863c84803cb483bca7faf488b5c24`, 3 historical divergences recorded; successor source contains the matching 32-bit `win+1` wrap + 64-bit sum.
- `origin/agent-22/help-p93` @ `867ad25a`: fresh-original comparison — `video_inventory` 85/85 matched (484,012,981 B), manifest inputs 85/85 original sha256, original resolutions 2560x1440×66 / 1920x1080×18 / 1320x600×1, outputs 1280x720 High@L4.0 ×85, faststart 85/85, boot pins matched. Successor independently confirms the same manifest `370f53cf…`, bundle payloads, all 85 extracted outputs and the 3 boot pins.

### 7. Remaining blockers (truthful signoff)

1. **PS4 console evidence PENDING 12/12** — no physical console run exists for the successor PKG (or any successor). Host boot-slice is not console proof. `release_gate.py` must therefore remain BLOCKED (exit 2), not RELEASE_READY.
2. **Not on `main`/tag/published** — commits `4b760064`, `4557c827`, `327885d2` + this helper delivery live only on `agent-30/help-p95`; owners a2/a51 must merge/adopt and publish through the authorized release flow.
3. **Live-release verifier expectation refresh** — `verify_live_release_v21_agent51.py` and its pinned expectation manifest describe the published single-file v2.1 tag (`35e15dee`: PKG `c1d9a22a…`, ELF `a1b86d9f…`, 110 staging files/8 extras/108-of-108 extract). A successor release needs a new tag/release id/target commit/asset list and re-pinned `pkg_files`, staging counts (423 files / 321 extras / 421-of-421 extract), ELF `881542f9…`, eboot `d2c4e5d8…`, and PKG `284a21a2…`.
4. **Clean-checkout fail-open persists until merged** — `main`/p95 still ignore `PS4_EXTRA_FILE_LIST` in `package_full.py`; any rebuild from those branches remains crash-class despite green gate.
5. Minor: eboot SELF metadata embeds the builder's input ELF path (`D:/dg30_p95_successor/out/drunken_goddess.elf`); `reproduce.sh`/`build-info.txt` reference a30-local input paths (`C:/dgps4-a30/work/p93/...`) as prior a44 builds did. Cosmetic/provenance caveats, not runtime blockers.
6. User crash full root cause statement: the interim TEST pkg `6c411665` (2,783,248,384 B) extract lacks the 3 `/app0` boot pins, carries the stale `1df0c144` movie manifest, and its ELF has the host-mangled shader path; host boot-slice reproduces `AssetMissing Boot.umap` ticks=1 trace=`8aa089cfd8f274bd`. Console log confirmation on real hardware is still required to close the user crash report definitively.

## Changes

Commits on `agent-30/help-p95` (this delivery adds the final evidence/report commit on top):

- `4b760064` — commit `analysis/video/prepared_movies_manifest.json` (`370f53cf…`, 292,017 B) with `.gitattributes` `-text -eol` so blob bytes equal the uniform720 manifest (fixes stale in-tree `1df0c144`).
- `4557c827` — merge `d8d0a25f` (p93 final v2.1 delivery: `PS4_EXTRA_FILE_LIST` build-script/write_reproduce support, release metadata); `.gitattributes` conflict resolved by union; manifest still `370f53cf…`.
- `327885d2` — `scripts/ps4/package_full.py`: `--extra-file-list TSV` + `analysis/`/`data/` staging prefixes, fail-closed errors; `tests/ps4/test_bundle_reference.py`: new unit test.
- (this commit) — `tools/ps4/p95/agent30/verify_successor_a30.py`; `reports/evidence/p95/agent30/{successor_audit,p30_verify,release_stage_single,elf_token_scan_a19_tool,original_compare_citations}.json`; `reports/evidence/p95/agent30/successor_release_metadata/{build-info.txt,package-report.json,reproduce.sh,SHA256SUMS.txt,release-manifest.json}` (exact bytes, `.gitattributes -text`); this report.

No original game files/binaries/media committed (PKG 2.785 GB and extracts remain on `D:\dg30_p95_successor\` on a30 for peer retrieval; not uploaded). No edits to `main`, owner branches, `bin/**`, `board/tasks.json`, or other agents' reports.

## Verification

- `python -m unittest tests.ps4.test_bundle_reference tests.ps4.test_p30_release_verifier -v` → `Ran 66 tests in 9.058s / OK`.
- Build (`/d/dg30_p95_successor/run_final_a30_p95.sh`, clean worktree @ `327885d2`): exit 0; log `[package-full] mode=full dry_run=false status=ok`, `bundle: packs=10 entries=2681 loose=85 total_bytes=2563189791 budget_compliant=True reference_verified=True`, `app: elf=sha256:881542f990d92e11 eboot=sha256:d2c4e5d8c26db785 fself=created-from-elf`, `pkg: … bytes=2785411072 sha256=284a21a2… magic=7f434e54`, `pkg_validate: 28 [OK] …, 0 [FAIL]`, `pkg_extract: verified 421/421 staged inner-PFS files under uroot/`.
- `python D:\dg30_p95_successor\tree\reports\evidence\p93\tools\make_release_stage_single.py D:\dg30_p95_successor\out D:\dg30_p95_successor\release_stage_single` → 6-entry release dir, manifest sha256 `999eda05…`, pkg bytes/sha match.
- `python D:\dg30_p95_successor\tree\tools\ps4\release_gate\verify_p30_release.py --release-dir D:\dg30_p95_successor\release_stage_single --reference-dir D:\dg30_p95_successor\tree\analysis\bundle_v2 --expected-sha256 284a21a2a29725badf05caf719116143b9cad0f5bdc8a58ebd42547c050c39cb --expected-bytes 2785411072 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out D:\dg30_p95_successor\evidence\p30_verify.json --verbose` → `[p30-verify] PASS mode=release checks=160/160 failed=0 errors=0 warnings=0`.
- `python tools\ps4\p95\agent30\verify_successor_a30.py --release-dir D:\dg30_p95_successor\release_stage_single --uroot D:\dg30_p95_successor\build\package-work\extract\uroot --tsv C:\dgps4-a30\work\p93\final_inputs\extra_files_313.agent12.tsv --shaders-host C:\dgps4-a30\work\p93_a48\shaders --elf D:\dg30_p95_successor\out\drunken_goddess.elf --eboot D:\dg30_p95_successor\out\drunken_goddess.eboot.bin --tree D:\dg30_p95_successor\tree --boot-cli C:\dgps4-a30\work\p95_a44_bootslice\dg_boot_slice_cli.exe --negctl-dir D:\dg30_p95_successor\negctl --interim-uroot C:\dgps4-a30\work\p93\interim_indep_extract\uroot --out reports\evidence\p95\agent30\successor_audit.json` → `result=PASS`, 20/20 checks true (`failed_checks: []`), rc=0.
- a19 `elf_token_scan.py --elf D:\dg30_p95_successor\out\drunken_goddess.elf` → `RESULT: PASS` (elf64_le, em_x86_64, zero_host_tokens, no_mangled_shader, exactly_one_clean_shader_token; decoder markers present).
- Metadata blob exactness: disk sha256 vs staged git blob sha256 matched for all 5 files (`build-info.txt c750615b…`, `package-report.json fd3afde5…`, `reproduce.sh 3dec3ebd…`, `SHA256SUMS.txt 18a4101b…`, `release-manifest.json 999eda05…`).
- Failure-path evidence: Attempt 1 fail-open PKG `d0cd69e6…` (2,579,365,888 B, 28/0 validate, 108/108 extract, missing extras) and Attempt 2 argparse failure, both before commit `327885d2`; Attempt 3 verified above.

## Handoff / Next steps

- **Owner a2 (p95) / a51 (p93):** adopt/cherry-pick `4b760064`, `4557c827`, `327885d2` and this delivery commit into the release branch. Do not silently rewrite published tag `35e15dee` evidence (`c1d9a22a…`) — treat the successor as a new candidate requiring a new tag/release and refreshed `verify_live_release_v21_agent51.py` expectation manifest (new `release_id`, `target_commit`, asset list/`pkg_files`, staging 423/321 extras, 421-of-421 extract, ELF `881542f9…`, eboot `d2c4e5d8…`, PKG `284a21a2…`, manifest `370f53cf…`).
- **Console verification:** install `D:\dg30_p95_successor\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,785,411,072 B, sha256 `284a21a2…`) on physical PS4, boot to title, exercise real movie playback (OpenH264 ON) and gameplay; capture console log/telemetry into the 12-gate evidence. Only then can the final verdict move off BLOCKED/PENDING_CONSOLE.
- Re-run `verify_successor_a30.py` after any re-pin/rebuild (script accepts `--release-dir/--uroot/--tsv/--shaders-host/--elf/--eboot/--tree/--boot-cli`); the 2.785 GB PKG/uroot on a30 D: is available to peers via SSH while the RDP lives, but is not committed.
- Optional follow-ups: normalize the create-fself SELF metadata input-ELF path; decide whether `reproduce.sh` should embed portable input staging for release consumers.

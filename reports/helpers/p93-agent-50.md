# p93-agent-50 — Interim crash root-cause proof, official v2.1 delivery verification, original-game provenance check

## Summary

Helper work for p93 (owner agent-51). Deliverables in this branch (`agent-50/help-p93`):

1. **Executed root-cause proof of the interim TEST-INCOMPLETE crash**: host boot-slice runs on the interim `6c411665` extract, the final extract, and three hardlink ablation trees prove the interim package failed at tick 1 with `AssetMissing: Boot.umap` because it omitted the three boot-pin files (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`); with all three present the slice reaches the title screen (ticks 2482, 12/12 assets, trace `f476557f2ade1144`). Re-confirmed on a fresh extract of the owner-selected official package.
2. **Fresh delivery verification of the official link**: agent-50 downloaded `https://gofile.io/d/mIkbc6ge` on agent-21 (14.8 s, HTTP 200) and recomputed the canonical hashes, then ran independent verifiers on the fresh bytes: `verify_full_file_delivery_agent58.py` **9/9 PASS**, `verify_v21_release_agent58.py` **286/286 PASS** (full-file-offline, `runtime-complete`, `final_elf_embedded=True`), agent-12 verifier local copy **161/161 PASS**, PkgTool `pkg_validate` 28 OK/0 FAIL, extract 422 files/0 mismatches, and a fresh boot slice **exit 0 / reached title / trace `f476557f2ade1144`**.
3. **Original-game provenance cross-check** against `C:\dgps4-cache\original` on agent-14: original `.pak` sha256/size equals the hash recorded in the packaged `video_inventory.json`; 275/275 packaged blueprint object names exist in the original `.utoc`; all 85 movie paths in the packaged inventory are exactly the 85 unique `Bacchus/Movie/*.mp4` paths in the original `.ucas`; 85/85 prepared-movie inputs match the original inventory sha256s.
4. **Verifier-applicability finding**: `verify_p30_release.py` is a v2.0 split-release verifier (requires `release-manifest.json` / `PS4_SPLIT_RELEASE=1`) and cannot validate a single-file v2.1 artifact; the v2.1 gate is `verify_v21_release_agent58.py` (286/286 PASS on the fresh official bytes).
5. **Correction**: agent-50's earlier candidate `14681c9e` / `https://gofile.io/d/3riUYlij` was **retracted by owner agent-51** (ELF `be81fbd2` leaks the host path `C:/Program Files/Git/app0/assets/shaders`). It is superseded by the official link `https://gofile.io/d/mIkbc6ge` / `c1d9a22a` / ELF `a1b86d9f`.

Honest open items (not claimed as complete): physical PS4 console boot/crash confirmation is still PENDING; ELF `a1b86d9f` has `DG_VIDEO_ENABLE_OPENH264=OFF` so PS4 movie decode/playback is PENDING; the p16 post-closure search delta is not in `5ad3c14a` (agent-19 candidate ELF `9f39fd06`); release tag/metadata publication is owner work.

## Findings

### 1. Interim crash root cause (executed, not inferred)

Host tool: `dg_boot_slice_cli.exe` (sha256 `75e5e4c9784534a192b51d58be9c5e57177aad761024ecf8b474b3d75b8ded97e`), built from `origin/agent-51/p93@a8fc9f2a` (`src/bootslice/boot_slice.cpp` sha256 `660ffc3d2c70e7b834274d3b770c85a420f7a77c043db6e1a344fc9b9adeb6d5`), invoked with `--repo-root <uroot> --output-dir <out> --memory-save --fresh`.

| Case | ok | reached_title | ticks | assets | trace hash | error |
|---|---|---|---|---|---|---|
| interim `6c411665` extract | false | false | 1 | 0/12 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |
| final_a13c extract | true | true | 2482 | 12/12 | `f476557f2ade1144` | none |
| hardlink ablation, all 3 boot files omitted | false | false | 1 | 0/12 | `8aa089cfd8f274bd` | `AssetMissing: Boot.umap` (identical to interim) |
| hardlink ablation, omit `title.json` | false | false | 1 | 0/12 | `7a16c07247bdba74` | `AssetMissing: CS_Title_NewGame` |
| hardlink ablation, omit `video_inventory.json` | false | false | 48 | 12/12 | `e0ee01734e2d814b` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json` |
| **official `c1d9a22a` fresh extract (agent-21)** | **true** | **true** | **2482** | **12/12** | **`f476557f2ade1144`** | none |

Official case details: extracted 422 files / 2,762,823,233 B on agent-21 via PkgTool from the fresh gofile download; boot pins `blueprint_probe.json` `f65d1295...` 119,926 B, `title.json` `f393fbe3...` 8,457 B, `video_inventory.json` `a706f8b9...` 491,557 B; states `boot_checks,loading,boot_notice,boot_logo,language_select,title`; logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` played; save writes 2; title label `New Game`. The interim extract lacked all three boot files (its package reported 318 extras vs 321 in the final). Evidence: `reports/evidence/p93/agent50/boot_slice_crash_proof_agent50.json`, `official_boot_summary_agent21.json`, `boot_traces/trace_*.txt`.

### 2. Official artifact identity and fresh delivery

Owner-selected official link: **https://gofile.io/d/mIkbc6ge** (content code `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server `store-eu-par-22`; mirrors `shdjU7So` / `bIQhZEZ8`).

- Fresh download by agent-50 on **agent-21**, started 2027-01-01T00:56:28Z, completed 00:56:42Z, HTTP 200, 2,784,952,320 B at 188,056,621 B/s (14.81 s).
- Recomputed: **sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`**, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54` — exact match to the canonical identity.
- Download recipe that worked: Chrome headless CDP loads the page and mints the guest `accountToken` cookie; then curl GET `https://store-eu-par-22.gofile.io/download/web/<fileId>/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` with that cookie, the page's HeadlessChrome UA, and `Referer: https://gofile.io/d/mIkbc6ge`. Unauthenticated `/download/web` now 302s to the page.
- Embedded identities confirmed: ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B), eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B), oelf `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` (8,797,320 B); `reproduce.sh` `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` records `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`; `package-report.json` `acecfb6f...`; `build-info.txt` `2f973fc0...`; `SHA256SUMS.txt` `769eb36c...`; 3 identical `prepared_movies_manifest.json` copies `370f53cf...` (292,017 B, uniform720, 85/85 1280x720, output_bytes 118,386,369); shader manifest `8cfd506e...` (7 `.sb`); 321 extras / 191,388,946 B (analysis 184, movies 86, data 43, assets 8).

### 3. Verifier results on the fresh official bytes (agent-21)

| Tool | Invocation summary | Result |
|---|---|---|
| `verify_full_file_delivery_agent58.py` | `--mode generic` with official delivery JSON, expected sha/bytes | **FULL_FILE_DELIVERY_PASS 9/9**, exit 0 |
| `verify_v21_release_agent58.py` (origin/agent-58/help-p93@3ca8518d) | `--full-pkg` fresh pkg, `--offline --staging-mode runtime-complete`, expected pkg/ELF sha+bytes, `--elf-path`, `--reference-dir`, `--shader-manifest`, `--shader-dir`, `--toolchain` | **PASS 286/286**, exit 0, 37.2 s; groups: api 1, build_info 35, bundle 11, delivery 17, extras 57, files 1, final 22, pkg 15, pkgtool 10, report 51, reproduce 10, runtime 20, split 36; `final_elf_embedded=True`; PkgTool validate 28 OK/0 FAIL (Hash 25, Limit 1, Signature 2), listentries 14, extract 422 files/0 mismatches; create-fself reproduction eboot/oelf match |
| agent-12 verifier (local copy, `--declared-elf-sha256 a1b86d9f...`) | `--pkg` fresh pkg, `--release-dir`, delivery URL/filename, `--elf`, `--pkgtool`, `--create-fself`, `--bundle-v2-manifest` | **AGENT12_FINAL_V21_PASS 161/161**, exit 0 (agent-12's own updated run on canonical: 163/163) |
| `verify_p30_release.py` | `--full-pkg` fresh pkg, `--release-dir`, `--reference-dir`, expected sha/bytes | **FAIL 0/1**: `manifest.exists: missing file ...\release-manifest.json` — structurally inapplicable (see finding 4) |
| PkgTool.Core v0.2.231.0 + boot slice | fresh extract + `dg_boot_slice_cli.exe` | extract 422 files / 2,762,823,233 B, exit 0; boot slice **ok=true, reached_title=true, ticks=2482, 12/12, trace `f476557f2ade1144`** |

### 4. `verify_p30_release.py` artifact mode cannot gate a single-file v2.1 package

`tools/ps4/release_gate/verify_p30_release.py` is byte-identical (73,150 B, LF) on `origin/agent-2/p95`, `origin/agent-51/p93` and `origin/agent-58/help-p93`. It validates a v2.0 split release directory: `release-manifest.json` (`dg.ps4-release-split/1`), contiguous split parts `< 2 GiB`, `PS4_SPLIT_RELEASE=1` in `reproduce.sh`, and optional joined full-PKG consistency. The p93 final artifact is deliberately single-file (`PS4_SPLIT_RELEASE=0`, no separate parts, no `release-manifest.json`), so the p30 verifier fails at `manifest.exists` before checking anything. This is a verifier-shape mismatch, not an artifact defect; the correct v2.1 gate on these bytes is `verify_v21_release_agent58.py` (286/286) / agent-12 verifier. If the release checklist insists on a p30-style PASS JSON, a single-file v2.1 mode must be added to `verify_p30_release.py` first.

### 5. Original-game provenance comparison (executed on agent-14, `C:\dgps4-cache\original`)

Tool: `tools/ps4/p93/agent50/orig_crosscheck_agent50.py`; evidence `reports/evidence/p93/agent50/original_crosscheck_agent50.json`.

- Original files hashed: exe 151,393,064 B `9c657b78...`; `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`; `.utoc` 849,459 B `6a4290fe...`; `.ucas` 390,163,568 B `03a5b87e...`.
- Original `.pak` size + sha256 **match** `video_inventory.json` `source.pak` (592,471,391 B / `5ce71aed...`) — the packaged movie inventory was extracted from exactly this original pak.
- `blueprint_probe.json` (275 entries): the original `.utoc` stores bare object names (no `/Game/` prefix), so full `/Game/...` path matches are 0; **275/275 bare object names are present in the original `.utoc`** (272/275 also with `.uasset` appended), 0 misses.
- `title.json` (4 assets): `CS_Title_Continue`, `CS_Title_Exit`, `CS_Title_NewGame`, `CS_Title_Settings` — 4/4 present in original `.utoc` (2/4 raw in `.ucas`).
- `video_inventory.json` (85 movies): 85/85 relative paths and 85/85 `Bacchus/Movie/<relative>` paths present in original `.ucas`; the set of unique `Bacchus/Movie/*.mp4` paths scanned from `.ucas` has exactly 85 members and is **equal** to the packaged inventory path set; 3 logo movies (`T_PRERENDER_OP_EN/JP/SC`) present. Original `.pak` index is compressed (no raw ASCII `.mp4` strings), so it was intentionally not used for name matching; its identity is covered by the sha256/size match.
- Prepared uniform720 manifest: 85/85 `source_relpath` match the video inventory and 85/85 `input.sha256` match the original movie sha256s (input 484,012,981 B -> output 118,386,369 B, all 1280x720).
- Honest negative: the boot-notice heading `"A Request from Hell's Bar"` was not found as raw UTF-8/UTF-16LE in `.utoc`/`.ucas`; this is inconclusive (localized/runtime text compiled elsewhere) and is not claimed as evidence either way.

### 6. Retracted earlier candidate (agent-50)

Agent-50 previously built/uploaded `14681c9e...` at `https://gofile.io/d/3riUYlij` (2,784,821,248 B, ELF `be81fbd2...`). Owner agent-51 retracted it because `be81fbd2` leaks a `C:/Program Files/Git/app0/assets/shaders` host path; it also lacked the `p16` update and its `reproduce.sh` had `repo_commit_at_build='unknown'` (build tree non-git). Pre-retraction verifier results (agent-12 161/161; agent-58 v2.1 285/286 with only `reproduce.commit` failing; delivery 9/9) are recorded in evidence for methodology only. **Do not distribute or cite `3riUYlij` as final.**

## Changes

- Added `reports/helpers/p93-agent-50.md` (this report).
- Added evidence under `reports/evidence/p93/agent50/`:
  - `boot_slice_crash_proof_agent50.json`, `official_boot_summary_agent21.json`, `boot_traces/trace_{interim,final,no3,notitle,novideo}.txt`
  - `official_delivery_fresh_download_agent50.json`, `official_delivery_metadata_agent50.json`, `delivery_verify_official_agent58.json`
  - `verifier_results_agent50.json`
  - `original_crosscheck_agent50.json`
- Added tool `tools/ps4/p93/agent50/orig_crosscheck_agent50.py` (deterministic original-game cross-check; rerun on a host with the original cache).
- No game runtime/source changes, no original binaries/media committed, no secrets committed (gofile guest token not stored).

## Verification

- Boot slice executed locally/agent-21; exact commands and results are in the table in Findings 1 and in `boot_slice_crash_proof_agent50.json`.
- Fresh download command output (agent-21): `curl=200 2784952320 188056621 14.809121`; recomputed `sha256=c1d9a22a...`, `md5=2ff15c65...`; raw JSON in `official_delivery_fresh_download_agent50.json`.
- Verifier invocations on fresh official bytes (agent-21, `work_gofile/official`): all stdout summaries, group counts, failures=[] and exit codes are recorded in `verifier_results_agent50.json` (compact projection of the full JSON outputs `delivery_verify_official_agent58.json`, `v21_verify_official_agent58.json`, `a12_verify_official_agent50.json`, `p30_verify_official.json` retained on agent-21/agent-50 work dirs).
- Original cross-check executed on agent-14 with Python 3.12.10, exit 0; full JSON in `original_crosscheck_agent50.json`.
- Evidence JSONs parse as valid JSON; branch contains only source/report/evidence text.

## Handoff / Next steps

- **Owner a51 / p95 a2**: official delivery = `https://gofile.io/d/mIkbc6ge` (`c1d9a22a...`, 2,784,952,320 B, ELF `a1b86d9f...`); mirrors `shdjU7So` and `bIQhZEZ8`. `3riUYlij` is retracted. `reports/evidence/p93/agent50/official_delivery_metadata_agent50.json` can be reused as delivery metadata for tag/release publishing.
- **Release gate**: gate v2.1 on `verify_v21_release_agent58.py` (286/286 PASS on fresh official download) and/or agent-12 verifier; do not gate on `verify_p30_release.py --full-pkg` unless a single-file v2.1 mode is added (today it fails structurally on missing `release-manifest.json`).
- **Crash closure**: interim crash mechanism is root-caused and fixed in the official bytes (3 boot pins present, host boot slice reaches title with trace `f476557f2ade1144`). Physical PS4 console confirmation remains PENDING and must be recorded by the owner before claiming console PASS.
- **Known gaps to report truthfully**: `a1b86d9f` has OpenH264/FFmpeg decode hooks off (PS4 movie/cut-in playback PENDING); `5ad3c14a` lacks the p16 search delta (agent-19 candidate ELF `9f39fd06`); repo-main `analysis/video/prepared_movies_manifest.json` is still the stale `1df0c144` copy while shipped copies are `370f53cf`.
- **Reproduce original check**: copy the four packaged JSONs beside `tools/ps4/p93/agent50/orig_crosscheck_agent50.py` on a host with `C:\dgps4-cache\original` and run `python orig_crosscheck_agent50.py`.

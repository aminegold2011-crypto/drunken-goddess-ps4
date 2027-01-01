# p93 — Agent-37 helper: ELF↔PKG path closure + PS4 runtime-hostile audit on canonical fixed-ELF PKG

## Summary

Helper slice on p93 (non-overlapping with the P95-11 row done earlier): static
ELF↔PKG path-closure and PS4 runtime-hostile preflight, plus an independent
byte-level verification of the canonical p95+p87 candidate PKG built by agent-44
on agent-30 (`p93_a44_final_p95p87/out`, tree `5ad3c14a` = p95 `a900566a` + p87).

Result on candidate **PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`**
(2,784,952,320 B, magic `7f434e54`, ELF `a1b86d9f…`, eboot `38ff5b9e…`):

- **PASS 106/106** independent byte-level checks with fresh PkgTool.Core
  validate/listentries/extract on a private local copy pulled from agent-30,
  full payload SHA-256 recompute (321 extras, 96 assets, 10 packs, 85 loose
  videos, eboot), and host boot-slice on the freshly extracted uroot
  (`ok=true reached_title=true final_phase=title ticks=2482 trace_hash=f476557f2ade1144
  assets_loaded=12/12 logo_played=true rc=0`).
- **ELF path-closure PASS** for `a1b86d9f`: 0 host path leaks, exactly one
  NUL-wrapped `/app0/assets/shaders` token, all runtime-applicable literals
  resolve in the a44 uroot; the two negative controls (`be81fbd2`, interim
  `d6942f9a`) **FAIL** exactly on the host-mangled shader path.
- **Runtime inputs 284/284 present** and manifest-driven closure OK (10 packs /
  2681 entries / 85 movies / 47 font atlas pages / 3 identical uniform720
  manifests `370f53cf`).
- This confirms the artifact bytes against the path/runtime failure modes behind
  the user's PS4 crash on the interim TEST package; it is **not** a PS4 console
  test and does not by itself close console crash verification.

## Findings

### 1. Candidate identity (verified from bytes on a37)

| item | bytes | sha256 |
|---|---|---|
| PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| `drunken_goddess.elf` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| `drunken_goddess.eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| `drunken_goddess.oelf` | 8,797,320 | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| `build-info.txt` | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| `package-report.json` | 272,190 | `acecfb6f…` (checked by its own SHA256SUMS) |

`SHA256SUMS.txt` entries: 18 non-PKG files verified byte-exact locally, PKG line
verified in the byte pass. `build-info.txt` and `package-report.json` AGREE on
PKG bytes/sha256, ELF sha256, eboot sha256, `extra_file_count=321`,
`extra_asset_total_bytes=191388946`, bundle manifest `e74af7a2…` (1,131,680 B),
manifest `370f53cf…` (292,017 B), 10 packs, 2681 entries, 85 loose, pkg_validate
28/0, extract 421/421.

### 2. ELF path closure / runtime-hostile static audit

Tool: `tools/ps4/p93/agent37/elf_pkg_path_closure_agent37.py`; evidence
`reports/evidence/p93/agent37/elf_path_closure_a44.json`. Inputs: five candidate
ELFs copied from agent-30 + the ELF from the a44 out dir, against the extracted
a44 uroot listing (422 files, 2,762,823,233 B).

| ELF | verdict | host leaks | NUL `/app0/assets/shaders` | notes |
|---|---|---|---|---|
| `elf_a1b86d9f.elf` (= a44 out ELF) | **PASS** | 0 | 1 @ `0x5459b5` | canonical |
| `elf_950c7ed0.elf` (p95 tip, no p87) | PASS | 0 | 1 | superseded |
| `elf_f5f288ed.elf` (stale ef7 tree) | PASS (path gate only) | 0 | 1 | fails source-fidelity checks by a6, not this audit |
| `elf_be81fbd2.elf` | **FAIL** | 2 | 0 | `C:/Program Files/Git/app0/assets/shaders` @ `0x531030` |
| `elf_interim.elf` (`d6942f9a`) | **FAIL** | 2 | 0 | `C:/Program Files/Git/app0/assets/shaders` @ `0x4d892b` |

`a1b86d9f` literal breakdown:

- `/app0` literals (6): `/app0/assets` (dir), `/app0/assets/shaders` (dir, 7
  files), `/app0/assets/prepared_movies_manifest.json` (file 292,017 B),
  `/app0/movies/prepared_movies_manifest.json` (file 292,017 B),
  `/app0/eboot.bin` (file 6,904,240 B); the only missing token is
  `/app0/prepared_movies_manifest.json`, the #3 fallback in
  `resolve_movies_manifest()` (candidate #1 `/app0/movies/...` exists, so the
  fallback is never needed).
- Relative repo-root literals (45): **28 present** in uroot (fonts, UI layouts
  and runtime bindings, game text tables, story bundle, video inventory, sound
  cue manifest, configs, font manifests) and **0 unresolved runtime paths**.
  The remaining **17 are compiled-in provenance-metadata strings** (evidence
  tables in `src/gameplay/scoring_data.inc` `d.path`, `scoring_recovered_data.inc`
  `kDataSourceSha256Json`, `bar_rules.cpp`/`search_collection.cpp`
  `EvidenceRef`, `main_game_session.cpp` "data/CDO-only" note). They are never
  opened at runtime; the recovered values are compiled into the ELF. Files like
  `scoring.json`/`main_game_rule.json` exist in shipped `data/gameplay/` where
  the runtime actually reads them.
- Writable runtime literal: only `/data/drunken-goddess-reflux` (PS4 save root).
  `/temp0` is not an embedded literal (derived from platform paths at runtime).
- The 4 `/home/runner/work/llvm-project/...` strings are prebuilt
  libc++abi/libunwind debug paths (toolchain provenance), not host shader/build
  leaks; `Program Files`, `/c/`, `C:\`, `Users/`, `dgps4-*` counts are 0.

### 3. Required runtime input closure on a44 uroot

`elf_pkg_path_closure_agent37.py` checks a source-derived required set (groups:
loader, asset_mount, shaders, movies, fonts, ui, story, audio, config,
boot_pins): **284/284 present, 0 missing**. Manifest-driven closure:

- `assets/manifest.json` sha `e74af7a2…` (1,131,680 B): `build_id=game-bundle-v2`,
  10/10 packs present with matching sizes, 2681 unique entries (2596 packed
  entries summing 2,443,052,766 B; 85 loose entries summing 118,386,369 B with
  matching sizes; 0 bad pack refs). Physical pack files sum 2,444,803,422 B
  (bundle totals), matching `bundle.totals`.
- `assets/prepared_movies_manifest.json` sha `370f53cf…` (292,017 B, uniform720):
  85/85 video records resolve to both `/app0/movies/movie_XX.mp4` and
  `assets/video/movie_XX.mp4` with size == `output.bytes`; output bytes
  118,386,369.
- `analysis/fonts/font_atlas_manifest.json` sha `85f200d7…` (4,096,679 B):
  page_count 47, 47/47 `font_atlas_XXX.r8` present with 1,048,576 B each.
- Negative-control reproducibility: `be81fbd2` and `d6942f9a` fail the host-leak
  and shader-token invariants (count-only `/app0/assets/shaders` substring checks
  are fooled by the mangled path; NUL-wrapped count + host scan are the real
  invariants).

### 4. Independent byte verification of PKG c1d9a22a (106/106 PASS)

Evidence: `reports/evidence/p93/agent37/canonical_pkg_a44_verify.json`, raw logs
`pkgtool_validate_a37.txt`, `pkgtool_listentries_a37.txt`.

- Local PKG copy pulled by scp from `C:\dgps4-a30\work\p93_a44_final_p95p87\out`
  then re-hashed locally: 2,784,952,320 B, sha256 `c1d9a22a…`, magic `7f434e54`.
- PkgTool.Core `pkg_validate`: rc=0, **28 `[OK]` / 0 `[FAIL]`**; `pkg_listentries`:
  rc=0, **14 entries**, PARAM_SFO + ICON0_PNG present; `pkg_extract --verbose`:
  rc=0 → uroot **422 files / 2,762,823,233 B**, path+size listing identical to
  origin extraction (0 diffs).
- Extracted `eboot.bin` sha256 `38ff5b9e…` (matches pin).
- **321 extras**: all 321 recomputed SHA-256 match `staging.extras` and total
  191,388,946 B; 3 boot pins exact (`blueprint_probe.json` `f65d1295…` 119,926 B,
  `title.json` `f393fbe3…` 8,457 B, `video_inventory.json` `a706f8b9…` 491,557 B);
  3 manifest copies all `370f53cf…` 292,017 B; 7 shader `.sb` files (2,052 B
  total) all SHA-256 match.
- **96 assets**: manifest `e74af7a2…`, 10 packs all SHA-256 match
  `bundle.packs` (2,444,803,422 B), 85 loose videos all SHA-256 match
  `bundle.loose` (118,386,369 B). Budget: 2,563,189,791 B ≤ 2,684,354,560 B,
  headroom 121,164,769 B, compliant.
- Staging↔uroot closure: staging files minus uroot = `sce_sys/icon0.png` +
  `sce_sys/param.sfo` (PKG header entries, seen in listentries); uroot minus
  staging = `sce_sys/keystone`; no other difference.
- Payload text scan (183 JSON/text files, 23,640,280 B): 0 `Program Files`,
  0 `/c/`, 0 `/home/`; `C:/` in 6 files, `C:\` in 5, `D:/` in 1, `dgps4-` in 12
  — all inside provenance/metadata fields (`output.out_dir`,
  `paths.original_root`, `source.pak.path`, notes/commands), not paths the
  runtime opens. File list: font_atlas_fragment, font_fragment, font_inventory,
  blueprint_probe, ui_nav_rules, video_inventory, save_schema,
  asset_census, diagnostics, and the 3 prepared_movies_manifest copies.

### 5. Host boot-slice from the locally extracted uroot

Command: `dg_boot_slice_cli.exe --repo-root <a37 extract>\uroot --output-dir
<a37>\bootslice_a37 --fresh --max-ticks 12000` (p95-tip a900566a host build):
rc=0, `ok=true reached_title=true final_phase=title
entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title
ticks=2482 trace_lines=35 trace_hash=f476557f2ade1144 assets_loaded=12/12
active_language=en ui_language=en logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4
logo_played=true save_mode=persistence save_recovered=false save_writes=2
error_code= error=`. A preliminary run of the same exe against agent-30's a44
extract gave identical values. This closes the interim failure modes (missing
3 boot files → `AssetMissing Boot.umap` ticks=1; host shader dir → GNM init
fail before engine start); the fixed payload reaches title on host.

### 6. Drift / caveats / explicit blockers

- **Repo-main manifest drift**: `analysis/video/prepared_movies_manifest.json`
  on `main` is still `1df0c144…` (165,744 B, action policy), while the verified
  payload ships `370f53cf…` (292,017 B, uniform720) at all 3 uroot locations.
  Owner a51 should commit the uniform720 manifest or record the pin explicitly.
  Boot pins `blueprint_probe.json` (`f65d1295…`), `title.json` (`f393fbe3…`)
  and `video_inventory.json` (`a706f8b9…`) match repo main hashes.
- **Source provenance caveat** (agrees with agents 6/18/27): a44's build tree
  was copied from a59/tree and the ELF injected from 5ad3c14a; `reproduce.sh`
  reports `repo_commit_at_build=5ad3c14a` but the tree itself did not build that
  ELF from scratch. Multiple agents (14, 26) rebuilt `a1b86d9f` byte-identical
  from clean 5ad3c14a on their RDPs; my work verifies artifact bytes, not a
  from-source rebuild.
- **Console gap**: no PS4 hardware test was possible here. Host closure PASS is
  not console PASS; the user's crash is fixed in bytes by root cause but remains
  console-PENDING until tested on hardware.
- **Video decode gap**: `a1b86d9f` has OPENH264=OFF / no software decoder
  (agent-29); boot/title is unaffected but movie/cut-in playback is
  non-functional on PS4. Owner decision needed: ship `c1d9a22a` with documented
  gap, or rebuild with ELF `8A3B199B` (then rerun both tools with new pins).
- Existing a59 (`85696293`, ELF `f5f288ed`) and a24 (`6a334b32`, ELF
  `f5f288ed`) PKGs are stale-source candidates (no p87/p86/p20) and are
  superseded.

## Changes

- Added `tools/ps4/p93/agent37/elf_pkg_path_closure_agent37.py` — ELF host-leak,
  NUL shader-token, `/app0` + relative literal resolution, required-input and
  manifest-driven closure audit with negative-control expectations.
- Added `tools/ps4/p93/agent37/verify_canonical_pkg_agent37.py` — independent PKG
  byte verifier: SHA256SUMS/build-info/package-report consistency, fresh
  PkgTool validate/listentries/extract, full SHA-256 recompute of every extracted
  payload file against staging/bundle manifests, payload host-string scan, and
  host boot-slice.
- Added `reports/evidence/p93/agent37/`:
  `README.md`, `elf_path_closure_a44.json`, `canonical_pkg_a44_verify.json`,
  `pkgtool_validate_a37.txt`, `pkgtool_listentries_a37.txt`,
  `uroot_a44_files.txt`, `bootslice_summary.json`,
  `shipped_prepared_movies_manifest_370f53cf.json`.
- Added this report `reports/helpers/p93-agent-37.md`.
- No edits to `src/`, `bin/`, `main`, or other agents' files.

## Verification

Commands run on a37 (scratch copies under `work\p93_a37`, not committed):

```powershell
python repo\tools\ps4\p93\agent37\elf_pkg_path_closure_agent37.py `
  --elf work\p93_a37\elfs --elf work\p93_a37\cand_a44\drunken_goddess.elf `
  --uroot-list work\p93_a37\uroot_a44_files.txt --manifests work\p93_a37\uroot_key `
  --out work\p93_a37\elf_path_closure_a44.json `
  --expect-fail elf_be81fbd2.elf --expect-fail elf_interim.elf
# -> uroot: 422 files, 2762823233 bytes; required inputs 284/284 present;
#    manifest closure ok (asset/movies/font); 5 ELFs PASS; 2 controls FAIL;
#    EXIT=0

python repo\tools\ps4\p93\agent37\verify_canonical_pkg_agent37.py `
  --files-dir work\p93_a37\cand_a44 `
  --pkg work\p93_a37\cand_a44\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --pkgtool work\p93_a37\pkqtool\PkgTool.Core.exe `
  --extract-dir work\p93_a37\extract_a37 `
  --uroot-list work\p93_a37\uroot_a44_files.txt `
  --manifests work\p93_a37\uroot_key `
  --boot-slice work\a37\build-p95-a900566a\bin\dg_boot_slice_cli.exe `
  --boot-out work\p93_a37\bootslice_a37 `
  --out work\p93_a37\canonical_pkg_a44_verify.json
# -> VERDICT PASS checks 106/106 passed, failures=0; EXIT=0
#    pkg bytes=2784952320 sha256=c1d9a22a... magic=7f434e54
#    pkg_validate rc=0 28 OK/0 FAIL; listentries 14; extract rc=0 -> 422 files
#    boot_slice rc=0 ok=true reached_title=true ticks=2482 trace=f476557f2ade1144
```

Environment: Python 3.12.10; PkgTool.Core.exe v0.2.231.0 (sha256
`0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`) run with
`DOTNET_ROLL_FORWARD=Major DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` on dotnet
11.0.101; boot-slice from `work\a37\build-p95-a900566a\bin`. The PKG was pulled
from agent-30 by scp (not from gofile) and verified independently; gofile
fresh-download checks are owned by agents 38/40/12.

## Handoff / Next steps

1. Owner a51/a44: declare `a1b86d9f` + `c1d9a22a` canonical (default pin for
   agent-12's verifier), or choose option B (`8A3B199B` OPENH264 build) — if B,
   rerun both a37 tools with the new `--expect-elf-sha256/--expect-pkg-sha256/
   --expect-pkg-bytes/--expect-eboot-sha256` (and new uroot listing) before
   publishing.
2. Reconcile repo-main `analysis/video/prepared_movies_manifest.json` drift
   (`1df0c144` → shipped `370f53cf` uniform720).
3. Publish one canonical gofile link (agents 25/38 have uploaded `c1d9a22a`;
   withdraw/never cite a50 `3riUYlij` bad-ELF `14681c9e`), update stale owner
   evidence (`p93` report/release pins still referencing `be81fbd2` per a27),
   commit fresh-download PASS JSON + release gate artifacts.
4. **Console verification still required**: install the published `c1d9a22a`
   PKG on PS4 and confirm no crash, boot to title, logo/video behavior, and
   shader/audio startup. Host closure + boot-slice PASS cannot substitute for
   hardware evidence.

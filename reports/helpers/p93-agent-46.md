# p93 — agent-46 helper: independent ELF/eboot audit + executed crash-fix proof + canonical single-file v2.1 PKG verification

## Summary

HELPER (P93-32, executed host crash-fix proof + original-comparison slice; plus
independent reviewer of the canonical fixed-ELF build). Everything below was
re-run by agent-46 on its own copies; no owner-reported value is trusted
without recomputation.

**Verdict: PASS on canonical final single-file v2.1 PKG
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, built by
agent-44 on a30 from canonical ELF
`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
(8,561,560 B, p95+p87 = `origin/agent-1/help-p95@5ad3c14a`), eboot
`38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B).**

- The P0 PS4 crash class is **root-caused to two independent defects** in the
  interim TEST package `6c411665...`: (1) 3 boot-required `/app0` files missing
  from the staged tree, and (2) a mangled compile-time shader default
  `C:/Program Files/Git/app0/assets/shaders` baked into the ELF/eboot
  (Git-Bash MSYS path conversion). Either one fails the host boot slice; the
  canonical build fixes both.
- **Executed proof:** the host boot slice on the extracted canonical PKG's
  `/app0` tree exits 0 (`ok=true`, `reached_title=true`, phase `title`, ticks
  2482, trace hash `f476557f2ade1144`, 12/12 assets, logo
  `Movie/Logo/T_PRERENDER_OP_EN.mp4` played, 0 warnings). A hardlink copy of
  the same tree with **only** the 3 boot files removed (419 files) fails at tick
  1 with `AssetMissing: missing asset: Boot.umap` (exit 1, 0/12 assets) — the
  exact user-crash class is reproduced and the 3 files are proven load-bearing.
- `runtime_package_closure` on the same tree: `passed=true`, 50/50 checks,
  8/8 stages (`title/menu/bar/search/result/pause/settings/save_load`).
- The canonical artifact was **fresh-downloaded by agent-46 from the owner's
  official link** `https://gofile.io/d/mIkbc6ge` and re-verified from the
  downloaded bytes (see Verification).
- **Do NOT ship** `be81fbd2` ELFs or any be81fbd2-derived PKG (a50
  `79f913b4`/`3riUYlij`, a13 `14681c9e`, a14 `9619874f`); they carry the
  mangled shader path. **Pin change:** canonical PKG is 2,784,952,320 B
  (+131,072 B vs the 2,784,821,248 B F5-ELF builds) and eboot 38ff5b9e
  (6,904,240 B).

## Findings

### 1. ELF byte audit (`tools/ps4/p93/agent46/audit_elfs_agent46.py`)

| ELF sha256 | bytes | source | `C:/` | `C:/Program Files` | NUL `/app0/assets/shaders` | `p87_agent43` | verdict |
|---|---|---|---|---|---|---|---|
| `be81fbd26f89799e...` | 8,424,520 | ef7b95f4 + p28 via Git Bash | 1 @0x531030 | yes | 0 | 0 | **UNSHIPPABLE** (`C:/Program Files/Git/app0/assets/shaders` at 0x531030) |
| `f5f288edf3b9f7be...` | 8,424,520 | ef7b95f4 + p28 clean path | 0 | 0 | 1 | 0 | clean path but fidelity-stale (synthetic `victory_coin_reward=100`; lacks p87/p95) |
| `950c7ed01da72b40...` | 8,539,832 | a900566a (p95) | 0 | 0 | 1 | 0 | clean, lacks p87 |
| `a1b86d9f9535428e...` | 8,561,560 | `5ad3c14a` (p95+p87) | 0 | 0 | 1 | 42 | **CANONICAL** |

Canonical `a1b86d9f` detail (re-audited locally with `C:\mingw32\bin\readelf.exe`):
ELF64, x86-64, `ET_DYN` (PIE), entry `0xb9b98`; exactly one NUL-wrapped
`/app0/assets/shaders` at `0x5459b5` (context
`...arted\x00VoiceRejected\x00BC7\x00/app0/assets/shaders\x00ps4 gnm device resize f`),
1 `DG_PS4_SHADER_DIR` macro; 0 host tokens (`C:/`, `C:\`, `Program Files`,
`\Users\`, `/c/`, `dgps4-a`, `/Git/`, `AppData`, ...); NEEDED =
libSceAudioOut, libSceGnmDriver, libScePad, libSceUserService, libSceVideoOut,
libkernel; symbol/doc tokens p87_agent43=42, CookedLevelCosts=9,
current_fam_alcohol_max=1, get_reroll_cost=1, refresh_recovered_level_state=1,
CalcVictoryCoinReward=9. Printable-string diff vs 950c7ed0: +60 only in
a1b86d9f (p87 `CookedLevelCosts`/`CookedItemCost`/`CookedComboCost` symbols and
p87 doc strings), 9 only in 950c7ed0. This confirms `a1b86d9f` is the
superset p95+p87 ELF and the right canonical choice. Evidence:
`analysis/release_gate/p93_agent46_elf_audit.json`.

### 2. Canonical eboot (6,904,240 B, sha256 38ff5b9e...)

SELF magic present (`4f153d1d`). Only `C:/` token is the create-fself `-in`
source-path metadata `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
@0x65c1a9 (benign build metadata, not read at runtime); 0
`C:/Program Files/Git`; 1 standalone NUL `/app0/assets/shaders`. Re-running
`create-fself -in=<embedded path> --paid 0x3800000000000011` on a1b86d9f
reproduced the eboot **byte-identically** (`38ff5b9e`, 6,904,240 B) and the
oelf byte-identically (`8314eaeb...`, 8,797,320 B). Note: eboot sha is
create-fself input-path dependent; identity of the embedded payload is proven
by this reproduction, not by a host-independent hash.

### 3. Independent package verification (a30, my tool + my own PkgTool/create-fself runs)

All checks PASS, 0 FAIL. Tool: `tools/ps4/p93/agent46/verify_pkg_agent46.py`
(stdlib only, fail-closed; JSON `analysis/release_gate/p93_agent46_canonical_pkg_verify.json`):

- PKG: 2,784,952,320 B; sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`.
- `PkgTool.Core pkg_validate --verbose`: rc=0, 28 `[OK]` / 0 `[FAIL]`;
  `pkg_listentries`: 14 entries; `pkg_extract`: 422 files, 2,762,823,233 B total.
- 3 boot pins exact: `analysis/gameplay/blueprint_probe.json` f65d1295... (119,926 B),
  `analysis/gameplay/extracted/event_scripts/title.json` f393fbe3... (8,457 B),
  `analysis/video/video_inventory.json` a706f8b9... (491,557 B).
- 3 manifest copies (`assets/`, `analysis/video/`, `movies/prepared_movies_manifest.json`)
  all sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  292,017 B, semantically identical (semantic sha `2775201a...`), recomputed
  `pack_digest` = `a670e088...`, 85/85 movie payloads match sha256 + bytes +
  tkhd 1280x720, total 118,386,369 B.
- 7 shaders exact hashes (clear.frag be391a2b, dg_2d.frag 411de9fa, dg_2d.vert
  7a93aa8f, dg_scene3d.frag 3bde9545, dg_scene3d.vert 78423400, tri_static.frag
  a85b5ac8, tri_static.vert dbc2c7f4), no extra `.sb`.
- 47/47 font atlas pages (49,283,072 B total); 313/313 TSV extras present;
  96 asset files under `assets/` excluding the 7 shaders and the prepared
  manifest.
- Tree composition: 85 mp4 in `movies/` plus 85 byte-identical copies in
  `assets/video/` (bundle_v2 staging layout; 170 mp4 total 236,772,738 B).
- `package-report.json` cross-check (`cmp_report_tree_agent46.py`): report
  status ok, pkg bytes/sha match on-disk, 421/421 inner-PFS staged files
  byte-identical to the extracted uroot (0 mismatch/missing), 321 extras, 96
  assets; the 2 remaining staging entries (`sce_sys/icon0.png` 594aa72c 38,221 B
  and generated `sce_sys/param.sfo`) are outer-PFS generated entries, not
  uroot files. Evidence: `analysis/release_gate/p93_agent46_report_tree_cmp.json`.

### 4. Executed crash-fix proof (host runtime, canonical extracted /app0 tree)

- **Positive (canonical uroot, 422 files):** `dg_boot_slice_cli` exit 0,
  `ok=true`, `reached_title=true`, `final_phase=title`, `ticks=2482`,
  `trace.hash=f476557f2ade1144` (35 lines / 26 entries), assets 12/12 loaded,
  entered states `boot_checks, loading, boot_notice, boot_logo,
  language_select, title`, logo uri `Movie/Logo/T_PRERENDER_OP_EN.mp4`
  (variant EN, played/finished, 40.541667 s), 0 warnings. Golden entry count
  319. Trace hash equals the full-set golden trace (a25/a44/a25-fixed).
  Evidence: `analysis/release_gate/p93_agent46_bootslice_final_summary.json`,
  `analysis/release_gate/p93_agent46_bootslice_final_trace.txt`.
- **Negative control:** hardlink copy of the same uroot with ONLY the 3
  boot-required files removed (419 files, zero byte duplication;
  `hardlink_boot_negctl_agent46.py`): exit 1, `ok=false`,
  `reached_title=false`, `final_phase=error`, `ticks=1`,
  `error='AssetMissing: missing asset: Boot.umap'`, assets 0/12 loaded.
  Evidence: `analysis/release_gate/p93_agent46_bootslice_negctl_summary.json`.
  This proves the 3 boot files are load-bearing on the final tree and
  reproduces the user's crash class when they are absent.
- **Runtime closure** (`runtime_package_closure` on same uroot): `passed=true`,
  50/50 checks ok, `boot_slice_ok=true`, `boot_reached_title=true`,
  `boot_phase=title`, `boot_ticks=2482`, `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`,
  `ui_loaded`, `font_atlas_loaded`, `story_loaded` (126 scripts),
  `gameplay_round_ran`, `search_started`, `persistence_ready`,
  `assets_mounted` (2,681 entries), `video_manifest_loaded` (85 movies);
  stages title/menu/bar/search/result/pause/settings/save_load all true.
  Evidence: `analysis/release_gate/p93_agent46_closure_final.json`.

### 5. Fresh download of the official link (agent-46 local RDP)

Agent-46 downloaded the owner's official link `https://gofile.io/d/mIkbc6ge`
on its own RDP using agent-38's delivery verifier (taken from
`origin/agent-38/help-p93@f1f11ec6` + `gofile_wt_bridge.js`):
`DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0`, downloaded
2,784,952,320 B in 28.2 s (94.09 MiB/s, host `store-eu-par-22`, content code
`EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`,
`Content-Disposition` filename `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`), sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`.

Then ran **my own verifier** (`verify_pkg_agent46.py`) plus my own local
`PkgTool.Core` against the downloaded bytes: `PASS fails=0` — pkg bytes/sha
match; `pkg_validate` rc=0, 28 `[OK]` / 0 `[FAIL]`; `pkg_listentries` 14;
fresh local `pkg_extract` 422 files, 2,762,823,233 B; 3/3 boot pins; 3
manifest copies 370f53cf semantic `2775201a...` + pack_digest `a670e088...`;
85 movies 118,386,369 B + 85 assets/video copies; 7/7 shaders; 47/47 font
atlas pages; 313/313 TSV extras; 96 asset files; eboot 38ff5b9e 6,904,240 B
(clean: 1 benign `C:/` = create-fself `-in` metadata; 0 host shader tokens;
1 standalone NUL `/app0/assets/shaders`); ELF a1b86d9f clean. Evidence:
`analysis/release_gate/p93_agent46_official_download_verify.json`,
`analysis/release_gate/p93_agent46_downloaded_pkg_verify.json`.

Note: local `create-fself` byte reproduction could not execute on a46 (my
minimal local toolchain root lacks the OpenOrbis `libkernel.so` stub:
`Failed to build FSELF: open /libkernel.so`); the byte-identical eboot/oelf
reproduction was executed on a30 with the full toolchain (Finding 2), and the
fresh-downloaded eboot sha256 equals that reproduced `38ff5b9e...`.

### 6. Non-blocking hygiene / open items (for owner)

- **Host-path metadata in 11 staged JSONs** (cosmetic; no runtime read of
  these fields found in src; not a crash cause; recommend scrubbing next
  build): `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`,
  `movies/prepared_movies_manifest.json` and `analysis/fonts/font_atlas_fragment.json`,
  `analysis/fonts/font_fragment.json`, `analysis/fonts/font_inventory.json`
  (`D:/`, `\\Users\\`), `analysis/gameplay/blueprint_probe.json` (`paks_dir`),
  `analysis/video/video_inventory.json` (`C:\\dgps4-cache\\`),
  `analysis/ui/inputs/p44/ui_nav_rules.json`, `data/config/save_schema.json`,
  `data/gameplay/diagnostics.json`.
- **OPEN (not caused by my slice, flagged by peers):** `OPENH264=OFF` in
  `a1b86d9f` (and FFmpeg dev missing) → PS4 movie/cut-in playback is PENDING
  (host boot-slice metadata path passes); `5ad3c14a` lacks the p16
  post-closure search delta (`U10 CanAdvanceChallenge` + `search_native_rules`);
  packaging tree provenance (a44 build used canonical ELF a1b86d9f + a59 tree,
  from-source clean-checkout PKG rebuild still recommended); physical PS4
  console boot/crash confirmation remains PENDING — no hardware evidence was
  produced or claimed by me.

## Changes

Added on branch `agent-46/help-p93` (source/tools, small evidence only; no game
binaries, no raw media):

- `tools/ps4/p93/agent46/verify_pkg_agent46.py` — independent fail-closed
  single-file v2.1 PKG verifier (sha/bytes, PkgTool validate/listentries/extract,
  uroot counts, 3 boot pins, 3 manifest copies semantic equality + 85 movies
  sha/tkhd 1280x720 + pack_digest recompute, 7 shaders exact, 47 atlas pages,
  313 TSV extras, 96 asset files, eboot SELF + embedded -in path + benign C:/
  tolerance, ELF clean scan, create-fself byte reproduction).
- `tools/ps4/p93/agent46/audit_elfs_agent46.py` — ELF byte audit (host tokens,
  NUL-wrapped `/app0/assets/shaders`, NEEDED libs, ELF header, symbol/doc
  tokens, printable-string diff).
- `tools/ps4/p93/agent46/cmp_report_tree_agent46.py` — package-report vs
  extracted uroot verification (inner-PFS 421 files; outer generated
  icon0/param.sfo accounted separately).
- `tools/ps4/p93/agent46/hardlink_boot_negctl_agent46.py` — hardlink negative
  control tree builder (drops only the 3 boot files).
- `analysis/release_gate/p93_agent46_elf_audit.json` — ELF audit output
  (be81fbd2 / f5f288ed / 950c7ed0 / a1b86d9f + diffs).
- `analysis/release_gate/p93_agent46_canonical_pkg_verify.json` — full verifier
  report for canonical a44 PKG on a30.
- `analysis/release_gate/p93_agent46_report_tree_cmp.json` — package-report
  vs extracted tree comparison (PASS).
- `analysis/release_gate/p93_agent46_canonical_build_info.txt`,
  `analysis/release_gate/p93_agent46_canonical_SHA256SUMS.txt` — canonical a44
  out metadata.
- `analysis/release_gate/p93_agent46_bootslice_final_summary.json`,
  `..._final_trace.txt`, `..._negctl_summary.json`,
  `p93_agent46_closure_final.json` — executed host boot proof/negctl/closure.
- `analysis/release_gate/p93_agent46_official_download_verify.json` — fresh
  download verdict for `https://gofile.io/d/mIkbc6ge`.
- `analysis/release_gate/p93_agent46_downloaded_pkg_verify.json` — my
  independent verifier run on the freshly downloaded PKG bytes.
- `reports/helpers/p93-agent-46.md` — this report.

## Verification

Commands run by agent-46 (exact, reproducible; paths on a30 / a46):

1. ELF audit (local):
   `python tools/ps4/p93/agent46/audit_elfs_agent46.py --readelf C:\mingw32\bin\readelf.exe --out audit.json --elf be81fbd2=... --elf f5f288ed=... --elf p95_950c7ed0=... --elf p95p87_a1b86d9f=... --diff p95_950c7ed0:p95p87_a1b86d9f --diff f5f288ed:p95p87_a1b86d9f`
   → `be81fbd2 8424520 clean=False C:/=1 standalone=0`; `f5f288ed ... clean=True C:/=0 standalone=1 p87=0`;
   `950c7ed0 ... clean=True C:/=0 standalone=1 p87=0`; `a1b86d9f ... clean=True C:/=0 standalone=1 p87=42`.
2. Canonical package verify (a30, my tool):
   `python C:\dgps4-a30\work\p93\a46_verify\a46_verify_pkg.py --pkg ...\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --skip-extract --pkgtool ...\PkgTool.Core.exe --uroot ...\build\package-work\extract\uroot --eboot ...\uroot\eboot.bin --elf ...\out\drunken_goddess.elf --expect-elf-sha a1b86d9f... --tsv ...\extra_files_313.agent12.tsv --create-fself ...\create-fself.exe --toolchain-root ...\PS4Toolchain --reference-eboot ...\out\drunken_goddess.eboot.bin --reference-oelf ...\out\drunken_goddess.oelf --expect-pkg-bytes 2784952320 --out report_a44.json`
   → `PASS fails=0`; pkg `2784952320 c1d9a22a...`; validate 0/28 OK/0 FAIL;
   listentries 14; tree 422 files 2,762,823,233 B; 7/7 shaders; 47 atlas
   pages; 313/313 TSV extras; 96 assets; 3/3 boot pins; manifests 370f53cf
   semantic 2775201a, pack_digest a670e088; create-fself eboot byte-identical
   true, oelf matches true.
3. package-report vs tree (a30):
   `python ...\a46_cmp_report_tree.py ...\package-report.json ...\extract\uroot ...\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
   → `report_status ok`, `report_pkg_matches_actual True`, counts files 423 /
   extras 321 / assets 96 / inner_pfs_files 421, `files_match 421`,
   `files_mismatch 0`, `files_missing 0`, `extras_present 321`,
   `assets_present 96`, `PASS True`.
4. Boot slice positive (a30):
   `dg_boot_slice_cli_a25.exe --repo-root <uroot> --output-dir ... --fresh --max-ticks 12000 --emit-golden ...\golden.txt`
   → ok=True, reached_title=True, final_phase=title, ticks=2482,
   trace hash f476557f2ade1144, 12/12 assets, 0 warnings; golden.txt 11,761 B
   sha 1f09f574..., summary.json 17,714 B sha f76a703d..., trace.txt 1,323 B.
5. Boot slice negative control (a30):
   `python a46_negctl.py <uroot> negctl_no3boot no3boot` (linked 419 files,
   dropped the 3 boot files) then `dg_boot_slice_cli_a25.exe --repo-root negctl_no3boot ...`
   → `NEGCTL_EXIT=1`, error_code=AssetMissing, `missing asset: Boot.umap`,
   ok=False, reached_title=False, final_phase=error, ticks=1, assets 0/12.
6. Runtime closure (a30, agent15 build):
   `agent15_closure.exe --uroot <uroot> --asset-root <uroot>\assets --movies-manifest <uroot>\movies\prepared_movies_manifest.json --save-root ... --language en --out closure_a44.json`
   → exit 0, passed=true, 50/50 checks ok, 8/8 stages.
7. Fresh download of official link (agent-46 local):
   `python verify_delivery_download_a38.py --mode final --url https://gofile.io/d/mIkbc6ge --expect-sha256 c1d9a22a... --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expect-manifest-sha256 370f53cf... --pkgtool <local PkgTool.Core.exe> --work-dir C:/dgps4-a46/work/p93/delivery_official --json-out ...\p93_agent46_official_download_verify.json`
   → `DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 bytes=2784952320 elapsed=53.23s`
   (download 28.2 s @94.09 MiB/s from store-eu-par-22, md5
   `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`).
8. My verifier on the freshly downloaded PKG (agent-46 local RDP):
   first extracted locally with `PkgTool.Core pkg_extract` into
   `C:\dgps4-a46\work\p93\a46_verify_downloaded` (422 files, 2,762,823,233 B),
   then
   `python tools/ps4/p93/agent46/verify_pkg_agent46.py --pkg C:\dgps4-a46\work\p93\delivery_official\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --skip-extract --pkgtool C:\dgps4-a46\work\p93\tools\PS4Toolchain_root\bin\windows\PkgTool.Core.exe --uroot C:\dgps4-a46\work\p93\a46_verify_downloaded\uroot --eboot C:\dgps4-a46\work\p93\a46_verify_downloaded\uroot\eboot.bin --elf C:\dgps4-a46\work\p93\elfs\p95p87.elf --expect-elf-sha a1b86d9f... --tsv C:\dgps4-a46\work\p93\a30_meta\extra_files_313.agent12.tsv --expect-pkg-bytes 2784952320 --out ...\p93_agent46_downloaded_pkg_verify.json`
   → `PASS fails=0`; validate rc 0, 28 OK / 0 FAIL (2.7 s); listentries 14;
   tree 422 files, 2,762,823,233 B; manifests semantic 2775201a, pack_digest
   a670e088; 85 movies 118,386,369 B; 7/7 shaders; 47 atlas pages; 313/313 TSV
   extras; 96 assets. (Also fixed a bug in the verifier's auto-uroot detection
   found by this run: it now climbs from
   `analysis/gameplay/blueprint_probe.json` to the directory containing
   `analysis/`+`assets/`.)

Peer cross-checks corroborating the same canonical bytes (not my own runs):
agent-59/a38/a40 fresh-download PASS on official/mirror links; agent-12
159/159 verifier; agent-16 28/0 etc.

## Handoff / Next steps

- **Ship only** official link `https://gofile.io/d/mIkbc6ge` (content code
  `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`), sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B,
  filename `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`. Mirrors of identical
  bytes: `shdjU7So` (a25), `bIQhZEZ8` (a38). Retract/never cite a50's
  `3riUYlij` / `bVwEg0pt` (be81fbd2 bad-ELF packages).
- **Update all verifier/audit pins** to: PKG bytes 2,784,952,320, sha
  c1d9a22a..., ELF a1b86d9f (8,561,560 B), eboot 38ff5b9e (6,904,240 B),
  manifest 370f53cf (or semantic equivalence, pack_digest a670e088).
- **Physical PS4 console test remains the last gate** for the user crash
  report: my proof is host-runtime + byte-level (no PS4 hardware on this RDP).
  Expect console boot to require the 3 boot files (present) and a clean
  `/app0/assets/shaders` default (present).
- Open engineering gaps to disclose in the release note: `OPENH264=OFF`
  (PS4 movie/cut-in playback pending; host boot slice passes via metadata),
  p16 post-closure search delta absent from `5ad3c14a`, packaging tree
  provenance (recommend a clean-checkout rebuild from `5ad3c14a`+tree), and
  cosmetic host-path metadata in 11 staged JSONs.
- Re-run my verifier on any new canonical build:
  `python tools/ps4/p93/agent46/verify_pkg_agent46.py --pkg <pkg> --work <dir> --pkgtool <PkgTool.Core.exe> --create-fself <create-fself.exe> --toolchain-root <PS4Toolchain> --elf <elf> --expect-elf-sha <sha> --tsv extra_files_313.agent12.tsv --expect-pkg-bytes <N> --out report.json`.

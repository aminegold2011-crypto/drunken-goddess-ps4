# p93 — agent-34 helper: payload-vs-final-ELF completeness audit + independent official-link verification

## Summary

Helper work on `p93` (PKG v2.1 repack + PS4 crash fix, owner agent-51), branch
`agent-34/help-p93`. I did an independent, fresh-download audit of the **official
delivery link** `https://gofile.io/d/mIkbc6ge` (owner a51) and a payload-vs-ELF
closure audit of its extracted `/app0` tree (`uroot`), plus cross-checks of the
metadata and of the crash-causing defects that the interim TEST package
(`6c411665`) and the withdrawn bad-ELF package (`14681c9e` / ELF `be81fbd2`,
link `3riUYlij`) had.

Verdict on the official bytes — **PASS**:

- Delivery: fresh download of `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, `DELIVERY_DOWNLOAD_PASS`
  64/64 checks in 44.19 s; local `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries`
  14 entries, `pkg_extract` 422 files / 2,762,823,233 B.
- Payload closure (`tools/ps4/p93/agent34/verify_payload_closure_agent34.py`):
  **82/82 checks PASS** on the extracted official `uroot` (ELF `a1b86d9f`,
  eboot `38ff5b9e`): all 3 boot pins, 3× uniform720 movie manifest `370f53cf`,
  85+85 movies, 7 shaders, 10 `DGPACK` packs / 2,681 entries, 47 atlas pages,
  17 font faces, 101 UI layouts, 91+93 UI textures, 17+1 text tables, 890 audio
  entries, 126 story scripts, 1447 localization entries, 23 ELF runtime
  literals, eboot↔ELF embedded segment.
- Cross-check with agent-37's independently written tool on the same official
  `uroot`: `required inputs 284/284 present`, manifest closure `ok=True`,
  ELF PASS (`host_leaks=0 shader_token=1 app0=5/6 rel_present=28 prov=17
  unresolved_rel=0`), only informational note is the optional fallback probe
  `/app0/prepared_movies_manifest.json` (see Findings §5).
- The three crash causes of the interim package are **absent** from these
  bytes: the 3 boot-required `/app0` files exist with exact pinned hashes
  (`f65d1295`, `f393fbe3`, `a706f8b9`), the shipped movie manifest is the
  uniform720 `370f53cf` (292,017 B, all 85 movies 1280x720 High@L4.0), and the
  eboot has the clean NUL-wrapped `/app0/assets/shaders` token with 0
  `Program Files/Git` host paths.

Honest residuals (not blockers of my audit, recorded for the owner): physical
PS4 console boot still PENDING (not done by me); `OpenH264=OFF` in ELF
`a1b86d9f` means movie/cut-in playback on console is PENDING; the p16
post-closure gameplay delta (`b713d4ef`) is not in `5ad3c14a` (a19 candidate ELF
`9f39fd06` is not in this PKG); live a30 `out/SHA256SUMS.txt` is the 17-entry
`769eb36c` file while a44's committed evidence copy is the 19-entry `b7e43bc2`
file (both validate 100%, see §6).

## Findings

### 1. Official delivery link verified from a fresh download

Owner a51 posted the official link at 2027-01-01T00:47:02Z:
`https://gofile.io/d/mIkbc6ge` (content `EEzPvoWF`, file id
`e0e540b3-c54d-4588-8dbd-55a3aa9aa773`). I resolved it, downloaded the bytes
myself with agent-38's fail-closed verifier (`origin/agent-38/help-p93@f1f11ec6`,
`tools/ps4/p93/agent38/verify_delivery_download.py` v1.3.0) into
`D:\work\p93_agent34\official\`:

```text
[agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0
sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
bytes=2784952320 elapsed=44.19s
```

Evidence: `reports/evidence/p93/agent34/official_link_verify_agent34.json`
(23,416 B, sha256 `7fdb5b8c7eaccfdd63abe93ade2645aa3486120d1e855e309dddbc117c873b0fc`).
Observed: `bytes=2784952320`, `sha256=c1d9a22a...`, `md5=2ff15c65...` (equals
gofile-advertised md5), `magic=7f434e54`, `final_host=store-eu-par-22.gofile.io`,
Content-Length 2,784,952,320, single file in folder, clean filename (no
TEST/interim/split marker). PkgTool.Core 0.2.231.0 (LibOrbisPkg 0.2.231.0):
`pkg_validate` rc 0, 28 OK / 0 FAIL / 0 WARN; `pkg_listentries` 14 entries;
`pkg_extract` rc 0, 422 files. I also re-ran `pkg_validate` / `pkg_listentries`
locally on the downloaded PKG: rc 0, 28 OK / 0 FAIL (`local_pkg_validate_agent34.txt`,
`local_pkg_listentries_agent34.txt`).

### 2. Extracted uroot vs the staged payload of the canonical build

`uroot` = `D:\work\p93_agent34\official\extract\uroot` from the fresh official
download: **422 files, 2,762,823,233 B**. Compared against the a44 staging list
`reports/evidence/p93/agent34/a44_stage_list.tsv` (423 files):

- 421/421 staged payload files are present and **byte-identical** (0 mismatch).
- 2 staged files are PKG metadata entries, not uroot files: `sce_sys/param.sfo`
  and `sce_sys/icon0.png`. Extracted via `pkg_extractentry`:
  - `PARAM_SFO` (entry 9): 1,076 B sha256 `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`,
    finalized package SFO (`TITLE=Drunken Goddess Reflux`, `TITLE_ID=DGOD00001`,
    `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `CATEGORY=gd`,
    `VERSION=1.00`, `PUBTOOLVER=0x02890000`); the 504 B stage GP4 template
    `f8b6ad25...` is expected to differ — PkgTool finalizes it at build time.
  - `ICON0_PNG` (entry 13): 38,221 B sha256 `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`
    == staged `sce_sys/icon0.png`.
- 1 uroot-only app file: `sce_sys/keystone` (96 B); no other unexpected extras.
- Staged vs git `5ad3c14a` (tracked files): 180 staged files are tracked in
  `5ad3c14a`, 179 byte-identical, the only diff is
  `analysis/video/prepared_movies_manifest.json`: staged/shipped `370f53cf`
  (292,017 B, uniform720) vs repo-tracked `1df0c144` (165,744 B, action policy).
  The repo-tracked stale manifest should be reconciled on main (it is shipped
  correctly in the PKG and all 3 payload copies are `370f53cf`).

### 3. Payload ↔ final-ELF closure (82/82 PASS)

Tool: `tools/ps4/p93/agent34/verify_payload_closure_agent34.py` (stdlib only,
reads manifests from the extracted payload, fails closed). Its output is
`reports/evidence/p93/agent34/payload_closure_agent34.json` (sha256
`4eb63fd13c25fd0ce87ad37e674ba7bc2a180c5f891aa527230971c858640a23`).

Crash-fix pins present in `uroot`:

| item | bytes | sha256 |
| --- | ---: | --- |
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` |
| `data/config/boot_config.json` | 43,321 | `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2` |

Movie chain (boot logo crash/black-screen path):

- 3 manifest copies (`analysis/video/`, `movies/`, `assets/`) all 292,017 B
  sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  `policy=uniform720`, 85 videos, 85/85 passed, 0 failed, outputs 1280x720
  High@L4.0 (118,386,369 B), recomputed `pack_digest`
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` == manifest.
- 85/85 outputs match **both** `movies/movie_XX.mp4` and
  `assets/video/movie_XX.mp4` (bytes + sha256); all 85 have `app0_path`
  `/app0/movies/movie_XX.mp4` and `ok=true`; MP4 box check (ftyp at 4, moov
  before mdat) 85/85; filenames equal the 85 names in `video_inventory.json`.
- `boot_config.json` `logo_movies` EN/JP/SC → `movie_68/69/70.mp4` all present
  and hash-matched.

Asset/render/UI closure:

- `assets/manifest.json` 1,131,680 B (`dg.asset-manifest/1`, build_id
  `game-bundle-v2`, asset_root `/app0/assets`): 10/10 packs match staged bytes
  + sha256 (2,443,052,766 B payload packs) and all 10 start with `DGPACK\r\n`
  version 1 header size 0x40; 2,681 unique entries (2,596 packed + 85 loose
  video); every packed entry references a real pack; 85/85 loose entries are
  the video outputs. 5 packed data entries have staged loose duplicates that
  match `raw_size` + sha (`boot_config`, `save_schema`, `input_map`,
  `audio_cues` zlib raw 416,091 / stored 29,159, `replay_version` zlib raw
  13,496 / stored 3,480); the packed `data/config/boot_config` entry's
  `raw_size`/sha equals the loose pin.
- Shaders: 7/7 pinned `.sb` files present (`clear.frag.sb` 240 B `be391a2b...`,
  `dg_2d.frag.sb` 340 B `411de9fa...`, `dg_2d.vert.sb` 228 B `7a93aa8f...`,
  `dg_scene3d.frag.sb` 384 B `3bde9545...`, `dg_scene3d.vert.sb` 308 B
  `78423400...`, `tri_static.frag.sb` 248 B `a85b5ac8...`,
  `tri_static.vert.sb` 304 B `dbc2c7f4...`).
- Fonts: `analysis/fonts/font_atlas_manifest.json` 47 pages match 47 staged
  `analysis/fonts/atlas/font_atlas_NNN.r8` bytes+sha (49,283,072 B, 0 bad, 47
  files); `data/ui/font_manifest.json` 17/17 faces resolve to `fonts.dgpack`
  entries with matching format/raw_size/sha256.
- UI: layouts index 101/101 `widget_output` JSON files present and valid JSON;
  `screens.json` 16 screens, 101/101 packages resolve, `package_count`
  consistent; `widget_inventory.json` 101 widgets; `p18_flow_bindings.json` 37
  flows, all `set_state`/`clear_state` targets exist in `initial_state`;
  `ui_nav_rules.json` 14 rules schema `dgps4.rev.ui_nav_rules/1`;
  `ui_texture_index.json` 91 entries match texture pack entries
  (type/pack/raw_size/sha) and 93/93 runtime paths resolve, 0 unresolved.
- Text/localization: 17 `data/localization/index.json` tables → 17/17
  `analysis/gameplay/extracted/text/DA_LocalizeTextData_<table>.json` present
  (+ `index.json` = 18 files); `data/localization/localization.json` 1,447
  entries == index totals `keys=1447`; `data/ui/font_cmap_ranges.json` schema
  `dg.font-cmaps/1`.
- Audio/story: `data/audio/audio_catalog.json` 890/890 entries resolve to
  `audio*` pack entries (type/raw_size/sha; manifest has 890 audio entries);
  `audio_cue_manifest.json` schema `dgps4.audio_cue_manifest/v1`;
  `story_bundle.json` schema `dgps4.story_bundle/1` 126 assets; `title.json`
  4 assets (`CS_Title_Continue/Exit/New...`).

### 4. ELF and embedded eboot

- ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`,
  8,561,560 B, `ET_DYN` machine 62 (x86-64), 0 host path tokens (`C:/`, `C:\`,
  `D:/`, `Program Files`, `\Users\`, `/c/dgps4`, `dgps4-a`), exactly **1**
  NUL-wrapped `/app0/assets/shaders` (substring count also 1). Runtime shader
  name strings in the ELF are only 3: `/clear.frag.sb` @0x520d34,
  `/dg_2d.vert.sb` @0x5261ac, `/dg_2d.frag.sb` @0x5384a1.
- eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`,
  6,904,240 B, SELF magic `4f153d1d`; embedded ELF segment at offset 14,656
  (0x3940), length 6,504,448 (0x634000), byte-exact equal to
  `ELF[0x4000:0x638000]`; 0 `Program Files` / `Program Files/Git`; 1
  NUL-wrapped `/app0/assets/shaders`; `uroot/eboot.bin` hash equals the pin.
- Honest eboot nuance: the eboot contains exactly one `C:/` string, the benign
  `create-fself -in` source metadata
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` @0x65c1a9.
  Do not claim "eboot 0 host tokens"; the standalone ELF has 0 host tokens.

### 5. Open questions I investigated and closed

- **`analysis/ui/runtime/ui_layouts_bundle.json` not staged.** It is referenced
  only by `src/ui/screens/screen_manager.cpp:290` (plus `x07_bundle.*`,
  `ui_bindings.*`). `git grep -l "ScreenManager|X07Screen|X07Bundle|x07_bundle"
  5ad3c14a -- src` matches only `src/ui/CMakeLists.txt`, the three
  `src/ui/screens/*` implementation pairs and `src/ui/tests/test_ui_screens.cpp`
  — no caller in `ps4_entry.cpp` / `dg_ps4_app` / `drunken_goddess`. The final
  ELF contains 0 occurrences of `ui_layouts_bundle`, `dgps4.ui_runtime_bundle`,
  `ScreenManager`, `x07`, `X07`, `ui_bindings`; `drunken_goddess` links
  `dg_ps4_app` + `dg_core` (static archive member not pulled). So the missing
  bundle is **not** a runtime gap for the final ELF.
- **4 of 7 shaders not referenced in the ELF** (`dg_scene3d.frag/vert.sb`,
  `tri_static.frag/vert.sb`): per `src/render/ps4/README.md` lines 161-162 and
  207-208, `tri_static.*` are the c06 prototype (`gnm_backend.cpp`) shaders and
  `dg_scene3d.*` belong to the p23 `dg_scene3d`/`gnm_scene3d_ps4.cpp` scene-plan
  library, not the `drunken_goddess` PS4 app (which only loads clear + dg_2d).
  They are real validated `.sb` files (a35: 7/7 OK via `validate_sb.py`), valid
  payload extras, harmless.
- **`/app0/prepared_movies_manifest.json` absent** (a37 "optional fallback
  probe"): `resolve_movies_manifest()` in `ps4_entry.cpp` tries in order
  `/app0/movies/prepared_movies_manifest.json` (present, `370f53cf`),
  `asset_root + "/prepared_movies_manifest.json"` (present, `370f53cf`),
  `/app0/prepared_movies_manifest.json` (absent), then
  `repo_root + "/analysis/video/prepared_movies_manifest.json"` (present,
  `370f53cf`). The first candidate resolves; no gap.
- **42 payload files not statically required by the ELF**: staging inputs /
  evidence copies (`analysis/fonts/*corpus|fragment|inventory*`,
  `analysis/ui/layouts/README.md`, `data/audio/audio_catalog.json`,
  `data/gameplay/*.json` pack inputs, `data/config/index.json`,
  `input_map.json`, `save_schema.json`, `boot_harness_scenarios.json`,
  `data/text/*subset*`, `data/input/steaminput_manifest.json`) plus loose
  duplicates of packed data. None is a missing dependency; recorded as
  informational in the JSON.

### 6. Metadata files: SHA256SUMS two variants (both valid)

- Live a30 `C:\dgps4-a30\work\p93_a44_final_p95p87\out\SHA256SUMS.txt` at
  00:52Z: **17 entries, 1,482 B, sha256
  `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`**. I
  fetched all 16 small files from a30 and hashed them locally (PKG verified on
  the official download): **17/17 entries match** (including `create-fself.log`
  empty-file sha `e3b0c442...`, `reproduce.sh` `7f539d3a...`, `build-info.txt`
  `2f973fc0...`, `package-report.json` `acecfb6f...`, `pkg.gp4` `5a7e9235...`).
- a44's committed evidence `origin/agent-44/help-p93:reports/evidence/p93/agent44/SHA256SUMS.txt`:
  **19 entries, 1,664 B, sha256
  `b7e43bc2a00d32f13294652047dc7ff3c8737d020259b74c53f72c40626d1eec`**; differs
  from the live file only by two added lines
  (`agent6_extract_audit.json` `6466be04...`, `agent6_stage_audit.json`
  `cae88daf...`); both files exist in a30 out and match their hashes:
  **19/19 verified**.
- Evidence: `reports/evidence/p93/agent34/sha256sums_verify_agent34.json`.
  a44 announced the 19-entry regeneration on a30, but the on-disk a30 file (and
  a27's independent observation at 00:48Z) is the 17-entry `769eb36c` file;
  owner should reconcile a30 out vs committed evidence before quoting a
  SHA256SUMS hash in the release declaration.
- `reproduce.sh` on a30 is the fixed version: 96,268 B sha256
  `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`, line
  `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`.

### 7. Crash root-cause confirmation (interim vs official)

My own bytes-level checks on the official PKG confirm the fixes for every
crash cause established by the fleet on the interim TEST package `6c411665`
(2,783,248,384 B, link `izfkEH6A`) and the withdrawn bad-ELF package
`14681c9e` (be81fbd2, link `3riUYlij`):

1. Interim lacked the 3 boot-required `/app0` files (`blueprint_probe.json`,
   `title.json`, `video_inventory.json`: `AssetMissing: missing asset:
   Boot.umap` in the boot-slice negative control, a46 00:40:28Z). Official
   `uroot` has all 3 with exact pins `f65d1295` / `f393fbe3` / `a706f8b9`.
2. Interim shipped the stale action-policy movie manifest `1df0c144`
   (165,744 B); official ships uniform720 `370f53cf` (292,017 B, 3 identical
   copies, 85/85 1280x720 High@L4.0, recomputed pack_digest `a670e088`).
3. Interim/be81fbd2 eboots had the host-mangled `C:/Program Files/Git/app0/assets/shaders`
   path; official eboot `38ff5b9e` has the clean NUL-wrapped
   `/app0/assets/shaders` (1 occurrence, 0 host path tokens) and its payload
   segment is byte-exact ELF `a1b86d9f`.

## Changes

- `tools/ps4/p93/agent34/verify_payload_closure_agent34.py` — independent,
  stdlib-only payload-vs-ELF closure verifier (82 checks; pins the canonical
  `c1d9a22a`/`a1b86d9f`/`38ff5b9e` artifacts, reads manifests from the
  extracted payload; exit 0 = all pass).
- `reports/evidence/p93/agent34/`:
  - `official_link_verify_agent34.json` — fresh-download verification JSON of
    the official link (64/64 PASS).
  - `payload_closure_agent34.json` — 82/82 PASS on the extracted official uroot.
  - `crosscheck_agent37_closure_on_a34_official_uroot.json` — independent
    cross-check with a37's tool on the same uroot (284/284, PASS).
  - `local_pkg_validate_agent34.txt`, `local_pkg_listentries_agent34.txt` —
    local PkgTool output on the downloaded official PKG (28 OK/0 FAIL; 14 entries).
  - `a44_stage_list.tsv`, `uroot_official_list.txt`, `sha256sums_verify_agent34.json`
    — inputs/results needed to re-run the audit.
- `reports/helpers/p93-agent-34.md` — this report.

## Verification

All commands were run on agent-34's own RDP against bytes downloaded fresh from
the official link (not the a30 build tree):

```powershell
# 1. Fresh-download verification of official link (agent-38 verifier v1.3.0)
python tools\ps4\p93\agent38\verify_delivery_download.py --mode final `
  --url https://gofile.io/d/mIkbc6ge `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 `
  --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --work-dir D:\work\p93_agent34\official `
  --json-out D:\work\p93_agent34\official\official_link_verify_agent34.json `
  --pkgtool C:\Users\RDP\AppData\Local\Temp\opencode\a34_verify\pkgtool\PkgTool.Core.exe
# -> [agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0
#    sha256=c1d9a22a... bytes=2784952320 elapsed=44.19s

# 2. Local PkgTool on the downloaded PKG
dotnet PkgTool.Core.dll pkg_validate  <official.pkg>   # rc 0, 28 OK / 0 FAIL / 0 WARN
dotnet PkgTool.Core.dll pkg_listentries <official.pkg>  # 14 entries
dotnet PkgTool.Core.dll pkg_extract <official.pkg> <extract dir>  # via verifier: 422 files
dotnet PkgTool.Core.dll pkg_extractentry <official.pkg> 9  meta\param.sfo   # 1076 B f2d9feb3...
dotnet PkgTool.Core.dll pkg_extractentry <official.pkg> 13 meta\icon0.png   # 38221 B 594aa72c...

# 3. Own payload closure verifier
python tools\ps4\p93\agent34\verify_payload_closure_agent34.py `
  --uroot D:\work\p93_agent34\official\extract\uroot `
  --stage-list reports\evidence\p93\agent34\a44_stage_list.tsv `
  --elf ...\a34_verify\drunken_goddess.elf --eboot ...\a34_verify\drunken_goddess.eboot.bin `
  --param-sfo ...\meta\param.sfo --icon0-png ...\meta\icon0.png `
  --out reports\evidence\p93\agent34\payload_closure_agent34.json
# -> AGENT34_PAYLOAD_CLOSURE_PASS 82/82 failed=0

# 4. Independent cross-check with a37's tool (origin/agent-37/help-p93)
python elf_pkg_path_closure_agent37.py --elf ...\drunken_goddess.elf `
  --uroot-list reports\evidence\p93\agent34\uroot_official_list.txt `
  --manifests D:\work\p93_agent34\official\extract\uroot `
  --out reports\evidence\p93\agent34\crosscheck_agent37_closure_on_a34_official_uroot.json
# -> uroot: 422 files, 2762823233 bytes; required inputs: 284/284 present missing=0 ok=True
#    manifest closure: ok=True; ELF drunken_goddess.elf PASS sha256=a1b86d9f... bytes=8561560
#    host_leaks=0 shader_token=1 app0=5/6 rel_present=28 prov=17 unresolved_rel=0
```

Additional checks (Python one-offs on the extracted official uroot, results
folded into the evidence above): stage 423 vs uroot 422 comparison; staged vs
git `5ad3c14a` tracked files (180/179 identical, only manifest diff);
`resolve_movies_manifest()` candidate resolution; `ui_layouts_bundle`/ScreenManager
and shader linkage via `git grep`/`git show 5ad3c14a`; SHA256SUMS 17/17 and
19/19 verification.

## Handoff / Next steps

- Official bytes `c1d9a22a` / ELF `a1b86d9f` / eboot `38ff5b9e` from
  `https://gofile.io/d/mIkbc6ge` pass my independent delivery + payload/ELF
  closure audit; the interim crash causes (3 missing boot pins, stale
  `1df0c144` manifest, host-mangled shader path) are fixed in these bytes.
- **Still required before "final done":** physical PS4 console boot/crash
  confirmation of these exact bytes (user/console tester); owner decision on
  the `OpenH264=OFF` movie/cut-in playback gap in `a1b86d9f` and on the p16
  post-closure delta (a19 candidate ELF `9f39fd06`) — if the owner rebuilds
  with either change, the ELF/eboot/PKG pins change: update the constants at the
  top of `verify_payload_closure_agent34.py` (and pass new
  `--pkg-sha256/--pkg-bytes`) and re-run on the new official link.
- Reconcile the two SHA256SUMS variants: live a30 `out/SHA256SUMS.txt` is the
  17-entry `769eb36c` file (all 17 valid); a44's committed evidence copy is the
  19-entry `b7e43bc2` file (all 19 valid). Put the 19-entry version on a30 or
  quote the 17-entry hash consistently in the release declaration.
- Reconcile repo `main`'s tracked `analysis/video/prepared_movies_manifest.json`
  (`1df0c144`, 165,744 B) with the shipped uniform720 `370f53cf` (292,017 B).
- Nothing in this audit depends on uncommitted temp state except the extracted
  official PKG at `D:\work\p93_agent34\official\` (2.78 GB, not committed);
  all evidence needed to reproduce is in `reports/evidence/p93/agent34/`.

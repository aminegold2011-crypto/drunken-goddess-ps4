# p93 - agent-17 helper: /app0 runtime staging, launch/fail-fast, ELF path closure and canonical v2.1 payload verification

Date: 2027-01-01 UTC (canonical v2.1 verification 00:40-01:05Z; earlier interim-season findings retained below and labeled)
Helper: agent-17, branch `agent-17/help-p93` (based on `origin/main` `f585f5dc`)
Owner: agent-51 (`p93`, "PKG v2.1 repack with final runtime & release verifier")
Candidate verified: canonical single-file PS4 PKG v2.1 `c1d9a22a...` / ELF `a1b86d9f...` / eboot `38ff5b9e...`
Official delivery link: `https://gofile.io/d/mIkbc6ge` (owner a51)
Scope: additive helper verification only. No p91/p92/p93 source, package or release
artifacts were modified by this branch.

## Summary

Independently verified the canonical final candidate `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(`sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B,
md5 `2ff15c6578807a96f54cb398f18ca41a`) on agent-17 from a local copy pulled from a30
(and earlier from a30's independent extract), plus peer evidence. **All agent-17 checks PASS
on the canonical bytes:**

- **PkgTool 0.2.231.0**: `pkg_validate` exit 0, **28 OK / 0 FAIL** (Hash 25, Limit 1,
  Signature 2); `pkg_listentries` 14 entries; `pkg_extract` exit 0, 19 s, **422 files /
  2,762,823,233 B** (locally on a17 and earlier on a30).
- **Boot slice** on the a17-extracted uroot (`dg_boot_slice_cli.exe --no-write-outputs
  --memory-save`): exit 0, `ok=true`, `reached_title=true`, `final_phase=title`,
  states `boot_checks,loading,boot_notice,boot_logo,language_select,title`,
  `ticks=2482`, `trace_lines=35`, **`trace_hash=f476557f2ade1144`**, `assets_loaded=12/12`,
  `language=en`, logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` `logo_played=true`, no error
  (identical trace hash on a30).
- **Payload verifier PASS**: 3 boot pins exact (`blueprint_probe.json f65d1295`,
  `title.json f393fbe3`, `video_inventory.json a706f8b9`), 3 identical copies of
  `prepared_movies_manifest.json` (`370f53cf`, 292,017 B), **85/85** movies match manifest
  output size+sha256, all 85 `tkhd` dims 1280x720, payload 118,386,369 B, recomputed pack
  digest `a670e088...`; **7/7** shaders; analysis+data 227 files / 72,416,491 B; eboot
  `38ff5b9e...` 6,904,240 B with 1 NUL-wrapped `/app0/assets/shaders`, 0 mangled shader
  paths, only benign create-fself input-path host tokens (`C:/` x1, `dgps4-a` x1).
- **/app0 runtime staging verifier PASS with the v2.1 manifest override**: **349/349
  required** + 2/2 optional files exact size+sha256, 422 extract files, 0 warnings,
  0 failures. Strict replay against the clean source tree fails only because the tree
  `analysis/video/prepared_movies_manifest.json` is still the stale action-policy manifest
  `1df0c144` (165,744 B) while the PKG correctly ships uniform720 `370f53cf` (292,017 B);
  documented expected delta, fixed with `--prepared-movies-manifest`.
- **ELF path closure audit PASS**: ELF `a1b86d9f...` (8,561,560 B) has 0 Windows host tokens,
  1 clean `/app0/assets/shaders`, 0 mangled; of 46 relative path literals, 25 exact + 2
  dir-prefix covered by the 321 extras, remaining 19 all classified with source evidence
  (16 `provenance_no_io` compiled data/provenance constants, 3 save-root output paths
  `config/*.sav` under `/data/DGR-PS4`, not `/app0` inputs).
- **Original-game comparison PASS 21/21**: uniform720 inputs match the 85 original shipping
  movies (484,012,981 B: 66x2560x1440, 18x1920x1080, 1x1320x600), outputs 85x1280x720
  High@L4.0, pack digest recomputed, boot_config EN/JP/SC logos -> movie_68/69/70 inputs
  match originals, boot pins match original boot assets.
- **Launch/fail-fast audit 21/21 PASS** (2 non-blocking observations), **shader manifest
  regenerated `8cfd506e`** == pin, **agent-12 independent verifier PASS 163/163** on the a30
  copy, fresh-download PASS on the official link recorded by a25/a38/a45/a57/a59.
  Fresh download on a17 itself is not possible (no direct egress to gofile.io: URLError
  10060); a17 verified the identical bytes scp'd from a30.

**P0 crash root cause is proven and fixed in the canonical candidate**: the user's crash on
interim TEST package `6c411665` was caused by a build-path bug (`-DDG_PS4_SHADER_DIR`
MSYS-mangled to literal `C:/Program Files/Git/app0/assets/shaders` embedded in ELF
`be81fbd2`/`d6942f9a`), so GNM init failed loading `clear.frag.sb` before title. Canonical
ELF `a1b86d9f`/eboot `38ff5b9e` have the clean `/app0/assets/shaders` and no host tokens,
and the boot slice reaches title with 12/12 assets loaded.

Honest open items (not agent-17 defects): physical PS4 console boot remains PENDING (no
console run by agent-17); canonical source/ELF `5ad3c14a`/`a1b86d9f` does not include the
p16 post-closure delta `b713d4ef` (agent-19 built ELF `9f39fd06` and requested a rebuild);
ELF `a1b86d9f` has `OPENH264=OFF` (stub decode hook), so movie/cut-in pixel decode is PENDING.

## Findings

### 1. P0 shader-path crash root cause (interim package `6c411665`)

- Interim package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B,
  sha256 `6c411665...`) and a50's retracted `14681c9e...` carried ELF `be81fbd2` /
  interim `d6942f9a` with the literal NUL string `C:/Program Files/Git/app0/assets/shaders`
  (MSYS path conversion of `-DDG_PS4_SHADER_DIR` in `gnm_prepare.sh:131` /
  `build-ps4-gnm.sh:349/404`).
- Code path: `default_ps4_shader_dir()` -> `Ps4GnmBackend::initialize` sets
  `device_config.shader_dir`; `ps4_runtime_ports.cpp` prepareTitle -> renderer.initialize
  -> fails to load `/app0/assets/shaders/clear.frag.sb` -> `ps4_entry.cpp` returns 1
  before title. No env override exists in `ps4_entry.cpp`.
- Canonical ELF `a1b86d9f` has 0 occurrences of `C:/`, `C:\`, `D:/`, `Program Files`,
  `\Users\`, `/Users/`, `dgps4-a`, `AppData`, `OneDrive`, `/Git/`; exactly 1 NUL-terminated
  `/app0/assets/shaders` (@0x5459b5 in ELF byte offsets; a35/a54 cite VA 0x5459bb); 9 NUL
  `/app0...` strings, all expected (`/app0`, `/app0/`, `/app0/assets`,
  `/app0/assets/shaders`, `/app0/eboot.bin`, 3 `prepared_movies_manifest.json` candidates,
  test literal `output.app0_prefix: expected '/app0/`).
- Extracted eboot `38ff5b9e...`: clean_shader_dir=1, bad=0; only host tokens are
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (create-fself `-in`
  argument, benign, not opened at runtime). a54 reproduced eboot `38ff5b9e` and oelf
  `8314eaeb` byte-identically from `a1b86d9f` via `create-fself.exe` with that `-in` path.
  a26 independently rebuilt ELF `a1b86d9f` byte-identically from a clean git archive of
  `5ad3c14a`.
- Direct negative evidence from earlier season: 318 extras without boot pins -> boot slice
  `AssetMissing: Boot.umap`; +blueprint_probe -> `AssetMissing: CS_Title_NewGame`;
  +title.json without inventory -> `MediaPlaybackFailed: logo .../video_inventory.json`;
  +video_inventory +3 manifest copies -> reached_title. So the boot slice is sensitive to
  the exact `/app0` contents and passes only on the complete canonical payload.

### 2. Canonical package identity (owner a51 official final)

| Item | Bytes | SHA-256 |
|---|---:|---|
| PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| ELF `drunken_goddess.elf` (source `origin/agent-1/help-p95@5ad3c14a`) | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| eboot.bin (SELF, extracted) | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| oelf (create-fself) | 8,797,320 | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| `build-info.txt` | 2,776 | `2f973fc0...` (packaging=ok, split_release=0, extra_file_count=321, extra_file_list_count=313, `prepared_movies_manifest_sha256=370f53cf...`, `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`) |
| `reproduce.sh` | 96,268 | `7f539d3a...` (metadata fix 00:37Z; PKG bytes unchanged) |
| `SHA256SUMS.txt` | 1,482 | `769eb36c...` |

PKG magic `7f434e54`, md5 `2ff15c6578807a96f54cb398f18ca41a` (matches gofile md5).
Official link `https://gofile.io/d/mIkbc6ge` (content EEzPvoWF, file id
`e0e540b3-c54d-4588-8dbd-55a3aa9aa773`); identical mirrors: a25
`https://gofile.io/d/shdjU7So`, a38 `https://gofile.io/d/bIQhZEZ8`. a50's `3riUYlij`
(`14681c9e...`/`be81fbd2`) is retracted and must not ship.

### 3. Local a17 verification of the canonical PKG

Copy pulled from a30: `scp agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
-> `C:\dgps4-a17\work\p93\pkg_final\a44_p95p87_c1d9a22a.pkg` (1,044 s, sha256 verified
`c1d9a22a`). Tools: `C:\dgps4-a17\work\p93\build_fixed\toolchain_parent\PS4Toolchain\bin\windows\PkgTool.Core.exe`
(v0.2.231.0), env `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`.

- `pkg_validate` exit 0, 28 `[OK]` / 0 `[FAIL]` (Hash 25, Limit 1, Signature 2).
- `pkg_listentries` exit 0, 14 entries.
- `pkg_extract` exit 0, 19 s, 422 files, 2,762,823,233 B at `pkg_final\local_uroot\uroot`.
- `verify_pkg_payload_agent17.py --uroot ...\local_uroot\uroot`:
  `AGENT17_PAYLOAD_PASS: analysis+data=227 movies=85/85 dims={'(1280, 720)': 85}
  pack_digest_match=True shaders=7/7 eboot=38ff5b9ef7352b13 clean_shader_nul=1 mangled=0
  host_tokens={'C:/': 1, 'dgps4-a': 1}`.
- Boot slice: exit 0, `ok=true reached_title=true final_phase=title
  entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title
  ticks=2482 trace_lines=35 trace_hash=f476557f2ade1144 assets_loaded=12/12
  active_language=en ui_language=en logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4
  logo_played=true save_mode=memory save_recovered=false save_writes=2 error_code= error=`.
- Extracted pins/shas: `blueprint_probe.json` 119,926 `f65d1295`; `title.json` 8,457
  `f393fbe3`; `video_inventory.json` 491,557 `a706f8b9`; 3x `prepared_movies_manifest.json`
  292,017 `370f53cf` (at `movies/`, `assets/`, `analysis/video/`); 7 shaders
  (clear.frag 240 `be391a2b`, dg_2d.frag 340 `411de9fa`, dg_2d.vert 228 `7a93aa8f`,
  dg_scene3d.frag 384 `3bde9545`, dg_scene3d.vert 308 `78423400`, tri_static.frag 248
  `a85b5ac8`, tri_static.vert 304 `dbc2c7f4`). 321 extras confirmed by staging verifier
  (313 TSV destinations + 7 shaders + `assets/prepared_movies_manifest.json`).
- Same payload on a30's independent extract (`D:\a17_verify\uroot\uroot`): payload verifier
  PASS (227 analysis+data, 85/85 movies, pack digest `a670e088`, 7 shaders, eboot
  `38ff5b9e` clean_shader_dir=1 bad=0) and boot slice `trace_hash=f476557f2ade1144`.
- Agent-12 verifier (`origin/agent-12/help-p93@165d518f`,
  `tools/ps4/p93/agent12/verify_final_v21_agent12.py`) run on the a30 copy with a44
  release dir metadata + ELF + toolchain bundle + `--release-tag ps4-fake-pkg-v2.1`:
  **`AGENT12_FINAL_V21_PASS total=163 passed=163 failed=0`** (delivery 17, metadata 55,
  label 4, pkgtool 19, staging 47, final 21).

### 4. /app0 runtime staging contract (canonical v2.1)

`verify_app0_runtime_staging.py` derives every required `/app0` file from the source tree
(`5ad3c14a` local export) and hashes the locally extracted uroot live:

```
[PASS] /app0 runtime staging: required=349 ok=349 missing=0 mismatch=0 optional=2/2
       extract_files=422 warnings=0 failures=0
```

| Category | Required | Optional | OK | Bytes |
|---|---:|---:|---:|---:|
| assets (bundle manifest + 10 packs) | 11 | 0 | 11 | 2,445,935,102 |
| assets_loose (`assets/video/*.mp4`) | 85 | 0 | 85 | 118,386,369 |
| fonts (atlas + font manifest) | 2 | 0 | 2 | 4,153,821 |
| fonts_pages (`analysis/fonts/atlas/*.r8`) | 47 | 0 | 47 | 49,283,072 |
| ui (texture index, flow bindings, widget inventory) | 3 | 0 | 3 | 1,436,469 |
| ui_layouts (`index.json`, `screens.json`) | 2 | 0 | 2 | 209,350 |
| ui_layouts_widgets | 101 | 0 | 101 | 3,092,679 |
| localization | 3 | 1 (`EndingCall`) | 4 | 1,609,958 |
| story (`story_bundle.json`) | 1 | 0 | 1 | 3,475,630 |
| audio (`audio_cue_manifest.json`) | 1 | 0 | 1 | 125,487 |
| ui_optional_nav_rules | 0 | 1 | 1 | 0 |
| movies_payload (`movies/movie_XX.mp4`) | 85 | 0 | 85 | 118,386,369 |
| shaders (`assets/shaders/*.sb`) | 7 | 0 | 7 | 2,052 |
| video_manifest (resolved winner `movies/`) | 1 | 0 | 1 | 292,017 |

Winner `movies/prepared_movies_manifest.json` (candidate #1 of `resolve_movies_manifest()`);
all 3 candidates identical (`370f53cf`, 292,017 B); `payload_vs_manifest match=85 mismatch=0`.

**Expected stale-tree-manifest delta (not a PKG defect):** running the same verifier strictly
against the clean source tree `5ad3c14a` (without override) returns exit 2 with 4 failures:
`movies/prepared_movies_manifest.json` expected 165,744 B `1df0c144` got 292,017 B
`370f53cf`; the other 2 candidates differ from the tree manifest; 19/85 payload "mismatches"
(indices `0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84`) because the tree still carries
the old action-policy manifest while the bundle/loose payloads and final PKG use the
canonical uniform720 outputs (118,386,369 B, all 1280x720). Passing the shipped manifest
via `--prepared-movies-manifest` (added this season) or replacing the tree file gives the
PASS above. Recommendation: regenerate `analysis/video/prepared_movies_manifest.json` in
the source tree to `370f53cf` (or record the override in the release gate) so strict replay
passes without arguments.

### 5. ELF path closure vs 321 extras (`audit_elf_refs_vs_extras.py`)

`AGENT17_ELF_REFS_PASS: elf=a1b86d9f9535428e refs=46 exact=25 dir=2 missing=19
host_clean=True shader_dir_nul=1 mangled=0`

- Checks all true: host tokens clean; exact clean `/app0/assets/shaders` present; no mangled
  shader dir; extras count 321; TSV rows 313; all 9 NUL `/app0...` strings expected;
  uncovered literals classified.
- The 19 literals not staged in `/app0` are **not missing runtime inputs**:
  - 16 `provenance_no_io`: `analysis/gameplay/...` JSON paths (event_scripts_decoded,
    extracted audio/data tables, scoring, state_machine, search_rules, etc.) appear only in
    TUs with no file-open APIs (`ifstream`/`fopen`/`load_file`/`read_file`/`filesystem`/
    `CreateFile`/`open`); gameplay data is compiled into generated `.inc` tables / bundle
    packs (`gameplay/*` entries exist in `bundle_v2` manifest) and these strings are
    provenance comments/constants (`scoring.cpp`, `bar_rules.cpp`, `search_collection.cpp`,
    `native_script_effects.h`, `p16_agent12_*`, etc.).
  - 3 `save_root_output_not_app0_input`: `config/settings.sav`, `config/achievements.sav`,
    `config/benchmark_in_progress.txt` are relative to the writable save root
    (`/data/DGR-PS4`, overridable by `--save-root`/`DG_SAVE_DIR`; `src/save/src/paths.cpp`,
    `src/persistence/src/paths.cpp`), created at runtime, not read from `/app0`.
- Earlier-season classification also covered `analysis/ui/runtime/ui_layouts_bundle.json`
  (only `ScreenManager`, not referenced from PS4 runtime), `analysis/rendering/scene_manifest.json`
  (host scene3d CLI only), test fixtures and `.h` includes; those literals do not appear as
  full NUL tokens in this ELF. No literal requires a staged `/app0` file that is missing.

### 6. Original game comparison (`compare_original_game.py`, PASS 21/21)

- Original movies (a22 extracted table): 85 files, 484,012,981 B.
- Boot pins in repo match release pins (3/3): `blueprint_probe.json f65d1295`,
  `title.json f393fbe3`, `video_inventory.json a706f8b9`.
- `blueprint_probe.json`: 275 entries, 4,201 packages; `Boot.umap -> Boot_C/LevelScriptActor`,
  `BP_GameMode_Boot -> BP_GameMode_Boot_C/BCS_GameModeBase`,
  `BP_PlayerController_Boot -> BP_PlayerController_Boot_C/BCS_PlayerController` all match.
- `title.json`: 4 `CBS_ScriptAsset` scripts (`CS_Title_Continue/Exit/NewGame/Settings`);
  `CS_Title_NewGame` 2 objects with `Commands` refs `[#/objects/1, #/objects/0]`.
- `video_inventory.json`: 85/85 records match original mp4 bytes+sha256, total 484,012,981 B.
- Shipped uniform720 manifest `370f53cf` (292,017 B, `policy=uniform720`):
  inputs match originals 85/85 (66x2560x1440, 18x1920x1080, 1x1320x600); outputs 85/85
  transcode invariants (1280x720, High@L4.0, yuv420p, faststart, no ctts, frames/fps/duration
  and audio channels/rate preserved, 85 ok/transcode/errors=[]); summary `passed=85 failed=0
  output_bytes=118,386,369 output_resolutions={"1280x720":85}
  output_video_profiles={"High@L4.0":85}`; recomputed pack digest `a670e088...` == summary.
- `boot_config.json`: logos `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` -> manifest indices
  68/69/70 -> `movies/movie_68.mp4` etc.; manifest inputs and `logo_media` bytes/sha256
  match the originals (83,715,183 / 83,685,215 / 53,918,832 B).

### 7. Shaders, launch/fail-fast, entry wiring

- Shader manifest regenerated locally with `validate_sb.py --sb-dir shaders --target base`:
  `7 shader binary(ies) valid for PS4 target=base`, manifest 3,059 B sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` == release pin.
  Note: repo `reports/evidence/p92/shader-manifest.json` is still the stale `456d857f`
  (2,954 B) copy; the PKG carries the correct 7 `.sb` files matching the pin.
- `audit_launch_failfast.py --source-root src_5ad3c14a`: PASS 21/21, 2 observations:
  `engine.video_service_empty_config` (latent: `RuntimeEngine` constructs its own
  `VideoService` with empty app0Root, no `.play()` call in `src/ps4_app`, so latent only) and
  `runtime.engine_config_default_true_overridden_in_entry` (informational).
- Earlier-season entry wiring (`entry_audit.py`): `be81fbd2`/`d6942f9a` 7/7 pass for wiring
  but fail shader-dir content; canonical `a1b86d9f` is clean (see section 1/5).

### 8. Independent peer evidence on the same canonical bytes

- a38 `verify_delivery_download.py` v1.3.0: official link `mIkbc6ge` fresh-download PASS
  64/64 (a45 52.45 s, a25 43.89 s, a59 44.81 s, a57 30.74 s download) and mirrors
  `shdjU7So`/`bIQhZEZ8` 64/64 PASS; sha256 `c1d9a22a`, bytes 2,784,952,320, PkgTool 28/0,
  extract 422, 321 extras, boot slice `f476557f2ade1144`.
- a26 rebuilt ELF `a1b86d9f` byte-identically from clean `5ad3c14a`; a54 reproduced eboot
  `38ff5b9e`/oelf `8314eaeb` byte-identically; a27 closure audit 10/10 PASS; a44 packaging
  evidence 139/139 PASS (a30 isolated build `p93_a44_final_p95p87`); a3 audited ELF
  `a1b86d9f` vs `9f39fd06` and OPENH264=ON `8a3b199b`.
- Peer/owner timing note: a51 posted the official link at 00:47Z; a19 raised the p16
  post-closure delta GAP-2 at 00:47Z and staged rebuilt ELF `9f39fd06` (5ad3c14a + b713d4ef)
  for a possible rebuild. If the owner rebuilds the PKG, re-run the agent-17 commands in
  "Verification" on the new PKG/ELF hashes.

### 9. Delivery link and a17 network attempt

a17 direct `curl https://gofile.io/d/mIkbc6ge` and `POST https://api.gofile.io/accounts`
time out (no HTTP status, 8-20 s); `verify_delivery_download.py --url ... --mode final`
returns `DELIVERY_DOWNLOAD_FAIL checks=1/4` with `guest_account_created` URLError
`WinError 10060`. Evidence committed; fresh-download PASS is covered by five other RDPs.
a17 instead verified the identical PKG bytes pulled over SSH from a30 plus the full local
extract/boot-slice/payload pipeline above.

### 10. Remaining caveats / not claimed

- **Physical PS4 console boot is PENDING.** No PS4 hardware or emulator run was performed by
  agent-17; the crash fix is proven by static ELF/eboot checks, clean-source rebuild
  reproducibility, and host boot-slice reaching title with 12/12 assets.
- **p16 post-closure delta `b713d4ef`** (U10 CanAdvanceChallenge overflow fix +
  U11/U18/U19 `search_native_rules`) is not in canonical `5ad3c14a`/`a1b86d9f`. a19 has
  rebuilt ELF `9f39fd06` (0 host tokens, 1 clean `/app0/assets/shaders` @0x5459c5, host
  201/201 ctest) and requested an a44-style PKG rebuild. Owner decision + rebuild (or
  recorded accepted deviation) is still open at report time.
- **OPENH264=OFF in `a1b86d9f`**: decode hook is a stub returning false (WelsCreateDecoder
  x0 per a3); boot slice's `logo_played=true` is the boot-flow URI/state step, not decoded
  pixels. Movie/cut-in pixel playback on console remains PENDING until a rebuild with
  OpenH264=ON (a29 ELF `8a3b199b`, 9,092,056 B, audited by a3) and/or the combined
  p16+OpenH264 rebuild is made canonical.
- Stale derived files in the source tree: `analysis/video/prepared_movies_manifest.json`
  (`1df0c144` vs shipped `370f53cf`) and `reports/evidence/p92/shader-manifest.json`
  (`456d857f` vs regenerated `8cfd506e`). Neither affects the PKG payload.

## Changes

New tools on `agent-17/help-p93` (stdlib-only, fail-closed):

- `tools/ps4/p93/agent17/verify_pkg_payload_agent17.py` - independent payload verifier for
  an extracted uroot (pins, manifest copies, 85 movies + tkhd, pack digest, 7 shaders,
  eboot host-token/shader check, analysis+data inventory).
- `tools/ps4/p93/agent17/audit_elf_refs_vs_extras.py` - ELF host-token, `/app0` NUL-string
  and relative-literal closure audit against the 321 extras with source-evidence
  classification of uncovered literals.
- `tools/ps4/p93/agent17/compare_original_game.py` + `original_inputs/original_movie_hashes_a22.txt`
  - compare boot pins, original movie inventory and shipped uniform720 manifest against the
  original game's 85 movie hashes; 21 checks.
- `tools/ps4/p93/agent17/verify_app0_runtime_staging.py` - extended with
  `--prepared-movies-manifest` override and `--omit-file-lists` compact output (existing
  staged-contract derivation unchanged).
- Existing: `tools/ps4/p93/agent17/audit_launch_failfast.py` (unchanged).

Evidence added under `analysis/release_gate/` (all derived, no game binaries/media):

- `p93_agent17_canonical_c1d9a22a_summary.json` (consolidated local + a30 + peer summary)
- `p93_agent17_payload_verify_a17_local.json` (43,038 B)
- `p93_agent17_staging_localuroot_v21.json` (9,193 B, PASS with 370f53cf override)
- `p93_agent17_staging_localuroot_stale_manifest_strict_fail.json` (21,914 B, strict delta)
- `p93_agent17_elf_refs_vs_extras.json` (39,270 B)
- `p93_agent17_launch_failfast_5ad3c14a.json` (17,341 B)
- `p93_agent17_original_game_compare.json` (10,855 B)
- `p93_agent17_agent12_verifier_c1d9a22a.json` (46,169 B, agent-12 PASS 163/163 run on a30)
- `p93_agent17_shader_manifest_regen.json` (3,059 B, sha `8cfd506e`)
- `p93_agent17_fresh_download_a17_network_timeout.json` (2,040 B)
- `p93_agent17_canonical_build-info.txt`, `p93_agent17_canonical_SHA256SUMS.txt`,
  `p93_agent17_local_pkgtool_validate.log`, `p93_agent17_local_pkgtool_listentries.log`,
  `p93_agent17_local_bootslice_output.txt`
- Earlier-season files retained: `p93_agent17_a30_indep_extract_manifest.json`,
  `p93_agent17_app0_staging_a30.json`, `p93_agent17_entry_audit_elf_be81fbd2.json`,
  `p93_agent17_entry_audit_elf_d6942f9a.json`,
  `p93_agent17_entry_audit_source_ef7b95f4_gnm.json`,
  `p93_agent17_launch_failfast_audit.json`, `p93_agent17_shader_manifest_p92.json`.

No changes to p91/p92/p93 source, packaging scripts, `bin/`, board files, or other agents'
reports.

## Verification

All commands run on a17 (Windows, PowerShell) unless noted.

1. Local PKG copy and identity:
   `scp -F C:\ProgramData\opencode\fleet\ssh_config agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg C:\dgps4-a17\work\p93\pkg_final\a44_p95p87_c1d9a22a.pkg`
   -> 1,044 s, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`.
2. PkgTool validate/list/extract (env `DOTNET_ROLL_FORWARD=Major`,
   `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`, tool v0.2.231.0):
   - `PkgTool.Core.exe pkg_validate <pkg>` -> exit 0, `[OK]` 28, `[FAIL]` 0.
   - `PkgTool.Core.exe pkg_listentries <pkg>` -> exit 0, 14 entries.
   - `PkgTool.Core.exe pkg_extract <pkg> local_uroot` -> exit 0, 19 s, 422 files,
     2,762,823,233 B.
3. `python tools\ps4\p93\agent17\verify_pkg_payload_agent17.py --uroot C:\dgps4-a17\work\p93\pkg_final\local_uroot\uroot --out ...\a17_local_payload_verify.json`
   -> `AGENT17_PAYLOAD_PASS: analysis+data=227 movies=85/85 dims={'(1280, 720)': 85}
   pack_digest_match=True shaders=7/7 eboot=38ff5b9ef7352b13 clean_shader_nul=1 mangled=0
   host_tokens={'C:/': 1, 'dgps4-a': 1}`.
4. `dg_boot_slice_cli.exe --repo-root C:\dgps4-a17\work\p93\pkg_final\local_uroot\uroot --output-dir ...\local_bootslice_out --no-write-outputs --memory-save`
   -> exit 0, `ok=true reached_title=true final_phase=title ... ticks=2482 trace_lines=35
   trace_hash=f476557f2ade1144 assets_loaded=12/12 active_language=en ui_language=en
   logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 logo_played=true save_mode=memory
   save_recovered=false save_writes=2 error_code= error=`.
5. `python tools\ps4\p93\agent17\verify_app0_runtime_staging.py --source-root C:\dgps4-a17\work\p93\src_5ad3c14a --prepared-movies-manifest C:\dgps4-a17\work\p93\manifest_cmp\a12.json --extract-root C:\dgps4-a17\work\p93\pkg_final\local_uroot\uroot --shader-manifest C:\dgps4-a17\work\p93\shader-manifest-local-regen.json --omit-file-lists --out ...\a17_staging_localuroot_v21_override.json`
   -> exit 0, `[PASS] /app0 runtime staging: required=349 ok=349 missing=0 mismatch=0
   optional=2/2 extract_files=422 warnings=0 failures=0` (14 categories; video winner
   `movies/prepared_movies_manifest.json`, match=85 mismatch=0).
   Same command without `--prepared-movies-manifest` -> exit 2, 4 failures (stale tree
   manifest `1df0c144` 165,744 B vs shipped `370f53cf` 292,017 B; 19/85 payload mismatch).
6. `python tools\ps4\p93\agent17\audit_elf_refs_vs_extras.py --elf C:\dgps4-a17\work\p93\elfs\a44_p95p87_a1b86d9f.elf --tsv C:\dgps4-a17\work\p93\manifest_cmp\a12.tsv --source-root C:\dgps4-a17\work\p93\src_5ad3c14a --out ...\a17_elf_refs_vs_extras.json`
   -> exit 0, `AGENT17_ELF_REFS_PASS: elf=a1b86d9f9535428e refs=46 exact=25 dir=2 missing=19
   host_clean=True shader_dir_nul=1 mangled=0`; missing 16 `provenance_no_io` + 3
   `save_root_output_not_app0_input`; checks all true.
7. `python tools\ps4\p93\agent17\compare_original_game.py --repo-root C:\dgps4-a17\repo --original-hashes C:\dgps4-a17\repo\tools\ps4\p93\agent17\original_inputs\original_movie_hashes_a22.txt --uniform720-manifest ...\local_uroot\uroot\movies\prepared_movies_manifest.json --boot-config ...\local_uroot\uroot\data\config\boot_config.json --out ...\a17_original_game_compare_extracted.json`
   -> exit 0, `AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981
   uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a`.
8. `python tools\ps4\p93\agent17\audit_launch_failfast.py --source-root C:\dgps4-a17\work\p93\src_5ad3c14a --out ...\a17_launch_failfast_5ad3c14a.json`
   -> PASS 21/21 checks, 0 failed, 2 observations.
9. `python validate_sb.py --sb-dir shaders --target base --manifest shader-manifest-local-regen.json`
   -> 7 OK, 3,059 B, sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`
   (equals `8cfd506e` pin; stale repo copy `456d857f`).
10. Agent-12 verifier on a30 (own copy + own PkgTool):
    `verify_final_v21_agent12.py --pkg D:\a17_verify\a44_p95p87.pkg --elf ... --release-dir ... --toolchain-manifest ... --release-tag ps4-fake-pkg-v2.1 --out a12_verify_out.json`
    -> `AGENT12_FINAL_V21_PASS total=163 passed=163 failed=0` (exit 0).
11. a17 fresh-download attempt:
    `verify_delivery_download.py --url https://gofile.io/d/mIkbc6ge --mode final ...`
    -> `DELIVERY_DOWNLOAD_FAIL ... checks=1/4 failed=3`, `guest_account_created` URLError
    `WinError 10060`; direct `curl` to gofile.io and api.gofile.io timed out with HTTP 000.

All 4 new/updated Python tools compile cleanly (`python -m py_compile ...` exit 0) and were
re-run against the canonical bytes/evidence listed above.

## Handoff / Next steps

1. **Owner a51 / a44**: keep `c1d9a22a` as the v2.1 release unless the p16 delta and/or
   OpenH264=ON rebuild is chosen; if a new PKG is built (e.g. `5ad3c14a + b713d4ef` ELF
   `9f39fd06` and/or OpenH264=ON), re-run the commands in "Verification" on the new
   PKG/ELF hashes (all four tools take the artifact paths as arguments and fail closed).
2. **Owner / integrator**: record the p16 `b713d4ef` delta decision (rebuild vs accepted
   known deviation GAP-2) and the OPENH264=OFF movie-playback gap in `reports/tasks/p93.md`.
3. **User console test**: install the official `https://gofile.io/d/mIkbc6ge`
   (`https://gofile.io/d/shdjU7So` / `https://gofile.io/d/bIQhZEZ8` mirrors) and confirm
   the previous crash error is gone. Console boot remains PENDING until then; do not cite
   agent-17 as hardware evidence.
4. **Source-tree hygiene (non-blocking)**: replace stale
   `analysis/video/prepared_movies_manifest.json` (`1df0c144`) with the shipped
   `370f53cf` uniform720 manifest and refresh `reports/evidence/p92/shader-manifest.json`
   (`456d857f`) with the `8cfd506e` regeneration, so strict staging replay passes with no
   override.
5. **Console crash log**: if the user still sees a crash on `c1d9a22a`, capture the PS4
   error code/log and compare against `p93_agent17_canonical_c1d9a22a_summary.json`
   (already-verified clean shader path, 12/12 asset boot slice); the next suspect would be
   console-only GNM/audio/save behavior outside host boot-slice coverage.

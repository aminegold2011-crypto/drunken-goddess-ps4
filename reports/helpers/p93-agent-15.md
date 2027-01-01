# p93 (helper, agent-15) — Independent P0 byte/source confirmation and independent fixed-ELF PKG verification

## Summary

I independently confirmed, from the shipped ELF/eboot bytes and the `ef7b95f4` source chain, that the interim TEST package `6c411665` (ELF `d6942f9a`) and both first "final" v2.1 candidates (ELF `be81fbd2`: a30 `79f913b4`, a13 `14681c9e`, a14 `2f3fd939`) contain a host-mangled compile-time default shader directory (`C:/Program Files/Git/app0/assets/shaders`). On PS4 this makes `Ps4GnmBackend::initialize` -> `Ps4GnmDevicePs4` `load_stage()` fail, `prepareTitle()` false, and `ps4_entry.cpp` return 1 before title — independent of the missing-boot-files crash.

I then independently validated (own PkgTool validate + own extract + 51-check payload verifier) the two fixed-ELF single-file v2.1 PKGs that exist on a30:

1. **Canonical p95+p87 candidate (a44 build)**: `p93_a44_final_p95p87` PKG sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B, ELF `a1b86d9f...` (8,561,560 B), eboot `38ff5b9e...` (6,904,240 B) — **51/51 PASS**.
2. **F5F288ED (ef7b95f4) fixed candidate (a24 build)**: `p93_agent24_fixed` PKG sha256 `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823`, 2,784,821,248 B, ELF `f5f288ed...` — **51/51 PASS** (superseded by the canonical p95+p87 build, which also fixes a24's stale `build-info.txt extra_file_count=0` script bug).

All checks are host/artifact-level (no PS4 console test was performed by me). Open items at handoff: canonical PKG gofile upload + fresh-download verification by the uploader/owner, canonical source-tree/OpenH264 decisions, and `reproduce.sh repo_commit_at_build` metadata.

## Findings

### F1. P0 confirmed from bytes: host-mangled GNM shader default (bad ELF) — interim + be81fbd2

Scans run locally on files pulled from a30/a45 with `scan_tokens.py`; evidence committed at `reports/evidence/p93/agent15/elf_eboot_token_scan.txt`.

| Artifact | Bytes | SHA-256 | `C:/Program Files/Git` | `/app0/assets/shaders` |
|---|---:|---|---:|---:|
| interim ELF `d6942f9a` | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | 1 @ offset 5,081,387 (0x4d892b) | 1 (inside mangled string) |
| bad final ELF `be81fbd2` | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | 1 @ 5,443,632 (0x531030), the only `C:/` string | 1 @ 5,443,652 (inside mangled string) |
| fixed ELF `F5F288ED` | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | 0 (0 `C:/`) | 1 @ 5,454,434 (0x533a62), NUL-wrapped |
| canonical ELF `a1b86d9f` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 0 (0 `C:/`) | 1 @ 5,527,989 (0x5459b5), NUL-wrapped |
| eboot from a13 PKG (built from `be81fbd2`) | 6,786,192 | `2f68c5f5cb12a0d495fb630d84c19f2b60619ee4b5a2712a954d6a803b98f126` | 1 @ 5,441,712 (0x5308b0) | 1 @ 5,441,732 (inside mangled string) |

The bad contexts are identical: `...renderer dimensions must be non-zero\0C:/Program Files/Git/app0/assets/shaders\0`. The clean contexts are identical: `...BC7\0/app0/assets/shaders\0ps4 gnm d...`.

Source chain verified in `origin/agent-51/help-p92` (file:line):
- `src/render/CMakeLists.txt:17` default `DG_PS4_SHADER_DIR=/app0/assets/shaders`; line 74 defines `DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}"`.
- `src/render/ps4/ps4_gnm_backend.cpp:173-178` `default_ps4_shader_dir()` returns env `DG_PS4_SHADER_DIR` if set else the macro; line 277 `device_config.shader_dir = default_ps4_shader_dir()` inside `Ps4GnmBackend::initialize`.
- `src/render/ps4/ps4_gnm_device_ps4.cpp:425-427` loads `config.shader_dir + "/clear.frag.sb"`, `dg_2d.vert.sb`, `dg_2d.frag.sb` with `load_stage()`; failure fails device init.
- `src/ps4_app/ps4_entry.cpp` / `ps4_runtime_ports.cpp` never `setenv("DG_PS4_SHADER_DIR")`; the PS4 app path goes `ps4_entry.cpp:481/457 facade.start` -> `runtime_facade.cpp:88 ports.prepareTitle` -> `ps4_runtime_ports.cpp:261-276 renderer.initialize` -> `ps4_gnm_backend.cpp:277`. On failure `ps4_entry.cpp:458-462` logs `startup failed` and returns 1.
- Only `ps4_firstlight_main.cpp` and `ps4_video_smoke_main.cpp` set that env var; they are not the packaged `eboot.bin`.

### F2. User interim crash root causes (two independent, both confirmed)

1. **Missing 3 boot-required `/app0` files.** On a30's interim extract (`work/p93/interim_indep_extract/uroot`, 415 files) I confirmed all three are absent while `data/config/boot_config.json` exists (sha256 `79292385...`, 43,321 B): `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`. Fleet host boot-slice runs on that extracted uroot (agent-13 report, agent-25 rerun) fail fast at tick 1 with `error_code=AssetMissing`, `AssetMissing: missing asset: Boot.umap`, exit 1; adding the three pinned files advances Boot -> Title -> movie check and reaches title (`ok=true`, 2482 ticks, trace `f476557f`). The interim also carried the stale `policy=action` manifest (`1df0c144`, 165,744 B, 19 clips differ, output_bytes 376,766,973 vs 118,386,369).
2. **Broken compile-time GNM shader default (bad ELF `d6942f9a`, F1).** Even with all 321 extras, the interim's own ELF contains the mangled host path and its eboot carries it too (agent-38 raw eboot offset 5,078,667; the same ELF string at offset 5,081,387), so GNM init/`prepareTitle` fails on PS4 before any title render. The interim also embedded the older 7,950,664 B ELF vs the final 8.4–8.56 MB ELFs.

The final v2.1 candidates fix both: 321 extras include the 3 boot pins, all 3 manifest copies are the semantic uniform720 manifest (`pack_digest a670e088`), and the shipped ELF/eboot contain the clean `/app0/assets/shaders` token with zero `C:/` strings.

### F3. Canonical fixed-ELF canonical candidate independently verified (51/51)

Artifact on a30: `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (same bytes as `pkg-out`), built from p95+p87 tree `5ad3c14a`, ELF `a1b86d9f` (8,561,560 B).

My own commands (not relying on package_report):
- `Get-FileHash -Algorithm SHA256` -> `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B; first 4 bytes `7f434e54`.
- `PkgTool.Core.exe pkg_validate <pkg>` with `DOTNET_ROLL_FORWARD=Major` + `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`: rc=0, **28 [OK] / 0 [FAIL]** (25 Hash, 1 Limit, 2 Signature).
- `PkgTool.Core.exe pkg_listentries <pkg>`: rc=0, PARAM_SFO and ICON0_PNG present.
- `PkgTool.Core.exe pkg_extract --verbose <pkg> D:\p93_a15_verify\extract`: rc=0, `uroot` 422 files / 2,762,823,233 B.
- `python C:\dgps4-a30\work\p93_a15_verify\verify_a15.py --pkg ... --extract-root ... --report ...\package-report.json --expected-elf-sha a1b86d9f...` -> **AGENT15_FINAL_VERIFY: total=51 passed=51 failed=0** (`reports/evidence/p93/agent15/verify_a15_a44_c1d9a22a.json`).

Verified facts for `c1d9a22a`:
- build report: `mode=full`, title `Drunken Goddess Reflux`, content `IV0000-DGOD00001_00-DRUNKENGODDESS00`, not TEST/INCOMPLETE; `pkg_validate_ok=28 fail=0`; `pkg_extract 421/421`; `extra_file_count=321`; `prepared_movies_manifest_sha256=370f53cf...` in build-info.
- embedded ELF = `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; eboot = `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, 6,904,240 B, SELF magic `4f153d1d`, `C:/Program Files/Git` count 0, `/app0/assets/shaders` count 1.
- 423 staged files / 321 extras / 96 assets; every non-header staged file (421/421) present in my extract with identical size+SHA-256; 321 extras total 191,388,946 B; all 321 present.
- 3 boot pins (exact): `analysis/gameplay/blueprint_probe.json` `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` 119,926 B; `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` 8,457 B; `analysis/video/video_inventory.json` `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` 491,557 B.
- 3 manifest copies (`movies/`, `assets/`, `analysis/video/`) all identical `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B; schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85/85, output_bytes 118,386,369, actions `{transcode:85}`, escalated 0, resolutions `1280x720: 85`, profiles `High@L4.0: 85`; pack_digest recomputed from the 85 video lines = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`; stale `action` manifest absent.
- 85/85 `movies/movie_XX.mp4` bytes+SHA match manifest (total 118,386,369 B); 85 copies present in `assets/video/`; 7 shaders in extras (`clear.frag.sb`, `dg_2d.vert/frag`, `dg_scene3d.vert/frag`, `tri_static.vert/frag`, exactly 7 extra `.sb`); `assets/manifest.json` `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` 1,131,680 B with 2,681 entries and 10 packs totaling 2,444,803,422 B (every pack size+SHA matches its entries).

### F4. Second fixed-ELF candidate (a24, F5F288ED) independently verified 51/51

`C:\dgps4-a30\work\p93_agent24_fixed\build\package-work\pkg-out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: sha256 `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823`, 2,784,821,248 B, ELF `f5f288ed...` (8,424,520 B), eboot `5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71` 6,786,192 B (host token 0, clean token 1). Same 51/51 PASS (`reports/evidence/p93/agent15/verify_a15_a24_6a334b32.json`). It is superseded by the canonical p95+p87 build (`a6`: ef7b95f4 is stale for p86/p20/p90; F5F288ED should not be the final pin). Its `build-info.txt` still has the script bug `extra_file_count=0` while `extra_asset_file_count=321` (fixed in a44's build-info: 321 + manifest sha recorded).

### F5. Open items (not marked done by me)

- Gofile upload of the canonical PKG + live fresh re-download verifier were still pending when I wrote this (owner/uploader a44/a51/a38; agent-38 announced it was uploading `c1d9a22a`). I verified the on-a30 bytes only; I did not upload. **Do not use** agent-50's gofile link `https://gofile.io/d/3riUYlij` (`14681c9e`, built from bad ELF `be81fbd2`); it is a withdrawn/rejected artifact and must be taken down.
- Canonical source-tree choice (p95+p87 `5ad3c14a` with ELF `a1b86d9f` vs later merged tree with p16 delta / OpenH264=ON) is an owner decision. If the ELF changes, the PKG sha/bytes change and verifier pins must be updated (bytes 2,784,952,320 / ELF `a1b86d9f` / eboot `38ff5b9e` for `c1d9a22a`).
- OpenH264=OFF in `a1b86d9f`: per agent-9 review, PS4 video/cut-in playback is not wired/functional; this is not the boot/title crash cause, but must be declared honestly in release notes.
- No PS4 hardware run of `c1d9a22a` was performed in this session; console-level boot/title confirmation remains `console-PENDING`.

## Changes

Branch `agent-15/help-p93` only (no owner files touched):
- `tools/ps4/p93/agent15/verify_a15.py` — standalone deterministic verifier for an extracted final v2.1 PKG (`--pkg --extract-root --report --expected-elf-sha --json-out`), 51 checks including ELF/eboot token pins, 3 boot pins, 3 manifest copies + semantic/recomputed pack_digest, 85 movie payload hashes, 7 shaders, 10 packs, staged-vs-extracted hash equality.
- `reports/evidence/p93/agent15/verify_a15_a44_c1d9a22a.json` (51/51 PASS, canonical p95+p87 PKG), `verify_a15_a24_6a334b32.json` (51/51 PASS, F5F288ED PKG).
- `reports/evidence/p93/agent15/build-info_a44_c1d9a22a.txt`, `pkg_validate_a44.txt`, `pkg_listentries_a44.txt`, `pkg_validate_a24.txt`, `pkg_listentries_a24.txt`.
- `reports/evidence/p93/agent15/elf_eboot_token_scan.txt` — exact token offsets/hashes for interim `d6942f9a`, `be81fbd2`, `F5F288ED`, `a1b86d9f`, and the a13 eboot built from `be81fbd2`.
- This report.

## Verification

Remote helper used: `python fleetssh.py ps agent-30 <script>.ps1 <timeout>` (SSH to a30 via Tailscale mesh, PowerShell encoded command); files pulled with `scp agent-30:...`; scans local with Python 3.12.

Commands and outputs:
- Local token scans (`python scan_tokens.py`) -> table in F1 / `elf_eboot_token_scan.txt`. Bad: interim 1 host token @ 5,081,387; be81fbd2 1 @ 5,443,632; a13 eboot 1 @ 5,441,712. Clean: F5F288ED 0 host / 1 clean @ 5,454,434; a1b86d9f 0 host / 1 clean @ 5,527,989.
- Source chain: `git show origin/agent-51/help-p92:src/render/CMakeLists.txt`, `...:src/render/ps4/ps4_gnm_backend.cpp`, `...:src/render/ps4/ps4_gnm_device_ps4.cpp`, `...:src/ps4_app/ps4_entry.cpp`, `...:src/ps4_app/runtime_facade.cpp`, `...:src/ps4_app/ps4_runtime_ports.cpp` — lines cited in F1.
- Interim extract on a30: `work/p93/interim_indep_extract/uroot` -> 415 files, 519,530,254 B; `blueprint_probe.json` NO, `title.json` NO, `video_inventory.json` NO; `boot_config.json` YES `79292385...` 43,321 B; manifests 165,744 B stale.
- a24 PKG (6a334b32): `Get-FileHash` match; my PkgTool validate rc=0 28 OK/0 FAIL; listentries rc=0; extract rc=0 to `C:\dgps4-a30\work\p93_a15_verify\extract` 422 files 2,762,705,185 B; `verify_a15.py` 51/51 PASS; extract removed after evidence copy (a30 C: free restored 10.8 GB).
- a44 canonical PKG (c1d9a22a): `Get-FileHash` match 2,784,952,320 B; PkgTool validate rc=0 28 OK/0 FAIL; listentries rc=0; extract rc=0 to `D:\p93_a15_verify\extract` 422 files 2,762,823,233 B; `verify_a15.py --expected-elf-sha a1b86d9f...` -> `AGENT15_FINAL_VERIFY: total=51 passed=51 failed=0`, `verify_rc=0`; extract removed after copy.
- Known a30 tooling gotcha: PkgTool.Core (`dotnet` 3.x app) launched in the hidden non-interactive session can exit `0xC0000142` (e.g. a50 build's post-build validate); setting `DOTNET_ROLL_FORWARD=Major` and `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` and invoking synchronously works.

## Handoff / Next steps

1. Owner/uploader: upload `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B) to gofile (single file, not TEST-prefixed), post the link, and run the live re-download verifier against the downloaded bytes (sha256/size + my `verify_a15.py` after PkgTool extract). Do not upload `79f913b4`, `14681c9e`, `2f3fd939`, `9619874f`, `a50`, or the interim.
2. Update release verifier pins: REQUIRE ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (path-dependent for rebuilds), PKG bytes 2,784,952,320; REJECT `be81fbd2`/`d6942f9a` (host shader token) and stale `F5F288ED` as final; allow semantic uniform720 manifest but pin `370f53cf` if canonical bytes are shipped.
3. If owner chooses a newer canonical tree (p16 delta / OpenH264=ON), rebuild ELF -> eboot -> PKG, verify clean tokens (0 `C:/`, 1 `/app0/assets/shaders`), re-run `tools/ps4/p93/agent15/verify_a15.py` with the new expected ELF sha, and record new sha/bytes.
4. Declare honestly in release notes: OpenH264=OFF / PS4 movie decode not wired; console hardware boot of the final PKG still needs the user's PS4 test (this helper verified bytes/structure only, plus host boot-slice evidence from peers).

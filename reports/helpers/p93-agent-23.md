# p93 — agent-23 helper: independent canonical rebuild, a12 verifier PASS, crash-chain boot-slice matrix, original-game byte proof

## Summary

Independent verification of the p93 final single-file v2.1 crash-fixed GNM-ON package
(`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, canonical `c1d9a22a…`, fixed ELF `a1b86d9f…`).
All work below was run on agent-23 against its **own local rebuild** from source inputs
(bundle `uniform720-v2` + staged manifest `370f53cf…` + fixed ELF `a1b86d9f` + 313-entry
extra list → 321 staged extras + 7 GNM `.sb` shaders), and against the original Windows
game under `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`.

1. **Reproducibility / payload equivalence:** local rebuild PKG
   `ef46de0348d2bfc944677f74f1bf0444035d00765e466e35333711dff3f99be9`
   (2,784,952,320 B, magic `7f434e54`) is byte-identical to the owner's canonical
   `c1d9a22a…` on **422/423** staging files and **321/321** extras; the only differing
   file is `eboot.bin` (`0d435234…` vs canonical `38ff5b9e…`), caused solely by
   `create-fself` embedding the `-in` ELF path in SELF metadata (a12's verifier
   reproduces the local eboot byte-identically from the local path).
2. **Unshippable-ELF root cause at file/machine-code level:** rejected `be81fbd2`
   embeds MSYS-mangled `C:/Program Files/Git/app0/assets/shaders` at file `0x531030`
   (vaddr `0x52d030`), loaded by `movups` @`0x44df9c` in `default_ps4_shader_dir()`;
   canonical `a1b86d9f` has **0** host tokens and exactly one NUL-wrapped
   `/app0/assets/shaders` at file `0x5459b5` (vaddr `0x5419b5`, `movups` @`0x45cd35`).
3. **Fail-closed verifier PASS:** agent-12's independent verifier (branch
   `agent-12/help-p93@4da5c442`) on the local rebuild → **AGENT12_FINAL_V21_PASS 162/162**
   (delivery 16, metadata 55, label 4, pkgtool 19, staging 47, final 21; failures `[]`).
4. **Crash-chain boot-slice proof** on hardlink clones of the extracted `/app0`:
   full payload reaches title (2,482 ticks, trace `f476557f2ade1144`, assets 12/12);
   removing the three boot files fails `AssetMissing: missing asset: Boot.umap`
   (trace `8aa089cfd8f274bd`); adding only `blueprint_probe.json` fails
   `AssetMissing CS_Title_NewGame`; adding `title.json` but not `video_inventory.json`
   fails at tick 48 `MediaPlaybackFailed` for logo `T_PRERENDER_OP_EN.mp4`; restoring all
   three returns to title with the identical golden trace. Each added boot file is
   necessary and the full set is sufficient.
5. **Compare against original game:** original exe/pak/ucas/utoc hashes recorded; boot
   anchors `Boot.umap`, `CS_Title_NewGame`, `T_PRERENDER_OP_EN`, `T_EVENT_010_090`
   present in the original `.utoc`/`.pak`; original `.pak` bytes at the recorded
   `video_inventory.json` offsets hash to the inventory SHA-256 for **85/85** entries
   (484,012,981 B read); those hashes equal the staged manifest's input hashes 85/85;
   all 85 transcoded 720p outputs match **170/170** shipped copies (`movies/` and
   `assets/video/`, 236,772,738 B) in bytes and SHA-256; 7 GNM shader binaries validate
   for base target and regenerate manifest `8cfd506e…` (3,059 B).
6. **Honest limits:** agent-23 could not complete a fresh gofile download itself
   (gofile guest-account creation timed out from this VM: `URLError: WinError 10060`;
   the attempt is recorded in `official_link_attempt_agent23.json`); fresh-download
   PASSes on the official link `https://gofile.io/d/mIkbc6ge` were reported by fleet
   peers (a59, a25, a45, a57, a38, a40, a35, a54, a34, a17, a16, a13, a18) and were not
   re-downloaded here. No physical PS4 console test was possible. Known fleet-open
   gaps remain: `a1b86d9f` is built with `DG_VIDEO_ENABLE_OPENH264=OFF`
   (`WelsCreateDecoder` count 0) so on-device movie/cut-in decoding is pending; the p16
   delta (`a19` ELF `9f39fd06…`) is not merged into `5ad3c14a`; PS4 audio output is not
   wired (a11); owner release closure (tag `ps4-fake-pkg-v2.1`, `reports/tasks/p93.md`,
   refreshed agent-51 evidence that still pins `be81fbd2`) is still pending. Successor
   candidates announced during this session (a19 `9f39fd06` PKG `515bfc8f…`; combined
   OPENH264-ON ELF `881542f9…` with PKG pending on a45) supersede `a1b86d9f` only if
   the owner adopts them — rerun the tools here against the new hashes.

## Findings

### 1. ELF shader-directory corruption (rejected `be81fbd2` vs canonical `a1b86d9f`)

From `elf_compare_agent23.json` (`tools/ps4/p93/agent23/elf_compare_agent23.py`):

| Artifact | Bytes | SHA-256 | `C:/` | `Program Files` | host shader dir | clean `/app0/assets/shaders` | `WelsCreateDecoder` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `be81fbd2` (p93_a48 / rejected) | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | 1 | 1 | 1 @ file `0x531030` | 1 @ `0x531044` (prefix of host string, not NUL-before) | 0 |
| `a1b86d9f` (canonical fixed) | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 0 | 0 | 0 | 1 @ `0x5459b5`, NUL both sides | 0 |
| `f5f288ed` (superseded clean fallback) | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | 0 | 0 | 0 | 1 @ `0x533a62`, NUL both sides | 0 |

Raw context in `be81fbd2` at `0x531030`:
`on-zero\x00C:/Program Files/Git/app0/assets/shaders\x00ps4 gnm device:`
`objdump -d --disassemble=_ZN2dg6render22default_ps4_shader_dirEv`:
`be81fbd2` loads the host string with `44df9c: movups 0xdf08d(%rip),%xmm0 # 52d030`;
`a1b86d9f` loads vaddr `0x5419b5` (file `0x5459b5`) with
`45cd35: movups 0xe4c79(%rip),%xmm0 # 5419b5`. vaddr = file offset + `0x4000` for
both (first LOAD segment file `0x4000` → vaddr 0). On PS4 the host path does not
exist, so GNM stage/shader loading fails with the corrupted default shader dir;
`a1b86d9f` resolves `/app0/assets/shaders` on the console filesystem.

### 2. Local rebuild identity and equivalence to canonical `c1d9a22a`

Built with `work\build_canon.sh` (log `work\build_canon2.log`, exit 0) from the
`ef7b95f4` source tree + a30 packaging scripts + bundle `uniform720-v2` + local staged
manifest `370f53cf` + fixed ELF `a1b86d9f` + local pack toolchain (OpenOrbis v0.5.4
`PkgTool.Core.exe`/`create-fself.exe`). Evidence:
`local_build_facts_agent23.json`, `local_rebuild_audit_agent23.json`.

- PKG: `ef46de0348d2bfc944677f74f1bf0444035d00765e466e35333711dff3f99be9`,
  2,784,952,320 B, magic `7f434e54`
- ELF: `a1b86d9f…`, 8,561,560 B; eboot: `0d435234fc02046a4321919b78e71f9117faff07cb39331ada013c06b9b532e6`,
  6,904,240 B, magic `4f153d1d`; oelf: `b31df277…`, 8,797,320 B; gp4 `435fccd5…`, 53,818 B
- build-info: `packaging=ok`, `render_ps4_gnm=ON`, `package_mode=full`,
  `split_release=0`, `extra_asset_file_count=321`, `extra_asset_total_bytes=191,388,946`,
  `bundle_build_id=game-bundle-v2`, `bundle_manifest_sha256=e74af7a2…`,
  `pkg_validate_ok_checks=28`/fail 0, `pkg_listentries_entries=14`,
  `pkg_extract_checked_files=421`/matched 421, `app_fself=created-from-elf`
- payload equivalence to a44 canonical `c1d9a22a…` (2,784,952,320 B, eboot `38ff5b9e…`):
  423 staging files compared → 422 identical, only `eboot.bin` differs; extras 321/321
  identical; both PKGs 2,784,952,320 B. Reason: `create-fself` embeds the `-in` ELF
  path (`C:/dgps4-a23/...` vs `C:/dgps4-a30/...`), a12 verifier reproduces the local
  eboot byte-identically from the local path.

### 3. Extracted payload audit (`local_rebuild_audit_agent23.json`)

- `/app0` uroot: **422 files, 2,762,823,233 B** — `analysis` 184, `assets` 104
  (`assets/video/` 85 + 7 shaders + data), `data` 43, `movies` 86, `eboot.bin` 1,
  `sce_module` 2, `sce_sys` 2. Report vs uroot: 421 files hashed against the package
  report → 0 mismatches; report-only `sce_sys/icon0.png`, `sce_sys/param.sfo`; uroot-only
  `sce_sys/keystone`.
- **Boot pins 3/3 exact**:
  `analysis/gameplay/blueprint_probe.json` `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` (119,926 B),
  `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` (8,457 B),
  `analysis/video/video_inventory.json` `a706f8b9…` (491,557 B).
- **Staged manifest ×3** (`analysis/video/prepared_movies_manifest.json`,
  `assets/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`) all
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B;
  summary inputs 85 / outputs 85 / passed 85 / failed 0 / escalated 0 / transcode 85;
  input_bytes 484,012,981, output_bytes 118,386,369; output 1280x720:85, High@L4.0:85;
  input resolutions 2560x1440:66, 1920x1080:18, 1320x600:1;
  `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
  Manifest vs `video_inventory.json`: 85/85 matched; outputs missing 0 / mismatch 0.
- **Movie byte checks:** 170/170 expected copies (85 `movies/` + 85 `assets/video/`)
  match manifest output SHA-256 and bytes (236,772,738 B); `movies/` 86 files
  (85 + manifest), `assets/video/` 85 files.
- **Shaders 7/7** (`assets/shaders/`):
  `clear.frag.sb` `be391a2b…` 240 B, `dg_2d.frag.sb` `411de9fa…` 340 B,
  `dg_2d.vert.sb` `7a93aa8f…` 228 B, `dg_scene3d.frag.sb` `3bde9545…` 384 B,
  `dg_scene3d.vert.sb` `78423400…` 308 B, `tri_static.frag.sb` `a85b5ac8…` 248 B,
  `tri_static.vert.sb` `dbc2c7f4…` 304 B.
  `scripts/ps4/opengnm/validate_sb.py --sb-dir …/assets/shaders --target base --manifest …`
  → `validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`;
  regenerated manifest `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`
  (3,059 B), equal to agent-12's pinned constant.
- Embedded ELF in local payload: `a1b86d9f…`; extracted eboot `0d435234…` (magic
  `4f153d1d`, 0 `Program Files/Git/app0`, 1 benign `C:/` create-fself metadata path,
  1 NUL-wrapped `/app0/assets/shaders`, `WelsCreateDecoder` 0).

### 4. Crash-chain boot-slice matrix (`crash_chain_boot_slice_agent23.json`, `boot_slice_full_summary_agent23.json`)

Host `dg_boot_slice_cli.exe` (2,819,645 B, built from `work\wt-p95p87`
= `origin/agent-1/help-p95@110606d3` with CMake/Ninja MinGW g++ 14.2.0; 134/134 unit
tests) run with `--repo-root <mirror> --fresh` on hardlink clones of the extracted
uroot:

| Case | Exit | Result | Ticks | Trace hash | Assets |
| --- | --- | --- | --- | --- | --- |
| `full_uroot` | 0 | title reached, ok=true | 2482 | `f476557f2ade1144` (35 lines, trace file sha `1e64558c…`) | 12/12 |
| `minus_3_boot_files` | 1 | `AssetMissing: missing asset: Boot.umap` (phase error, states boot_checks→loading→error) | 1 | `8aa089cfd8f274bd` | 0/12 |
| `plus_blueprint_probe` | 1 | `AssetMissing: missing asset: CS_Title_NewGame` | 1 | `7a16c07247bdba74` | 0/12 |
| `plus_blueprint_title` (missing only `video_inventory.json`) | 1 | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: …` | 48 | `7bc2d5531429033a` | 12/12 |
| `restored_all_3_boot_files` | 0 | title reached, ok=true | 2482 | `f476557f2ade1144` | 12/12 |

A fresh direct run on the extracted uroot (`work\boot_out\full_new`) confirmed
`ok=true reached_title=true final_phase=title entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title
ticks=2482 trace_lines=35 trace_hash=f476557f2ade1144 assets_loaded=12/12
logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 logo_played=true`.
The `plus_title_json` error text embeds the mirror's absolute path, hence its trace hash
differs from a57's path-free `fe0b2c6e…`; the failure mode is identical. The
`minus_3_boot_files` trace `8aa089cfd8f274bd` is the same signature fleet peers and a18
observed on the interim `6c411665` package.

### 5. Compare against the original Windows game (`orig_game_byte_compare_agent23.json`)

Original files under `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`:

- exe `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B
- pak `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`, 592,471,391 B
- ucas `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b`, 390,163,568 B
- utoc `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0`, 849,459 B

Anchor strings (raw substring counts): utoc `Boot.umap`=1, `CS_Title_NewGame`=1,
`T_PRERENDER_OP_EN`=1, `T_EVENT_010_090`=1; pak `T_PRERENDER_OP_EN`=1.

Movie byte-level closure:
- For all 85 `movies[]` entries of the packaged `analysis/video/video_inventory.json`,
  reading `[data_offset, data_offset+data_size)` from the original Windows `.pak`
  yields SHA-256 equal to the recorded `sha256` — **85/85**, mismatch list empty,
  **484,012,981 B** read.
- Those 85 hashes + byte sizes equal the `input.sha256`/`input.bytes` of the staged
  uniform720 manifest — **85/85**.
- All 85 manifest outputs match both shipped payload copies (`movies/…` and
  `assets/video/…`) — **170/170** copies, **236,772,738 B** checked.
- Output summary: 85/85 `1280x720`, `High@L4.0`, 118,386,369 B, pack digest
  `a670e088…`, failed 0.

### 6. Independent agent-12 verifier PASS (fail-closed)

Fetched `origin/agent-12/help-p93@4da5c442` and ran its
`tools/ps4/p93/agent12/verify_final_v21_agent12.py` against the local rebuild
(`--pkg` local ef46de03 PKG, `--release-dir work\final_build\out`, `--work-dir`,
`--output work\agent12_verify_local.json`, `--elf work\elfs\fixed_a1b86d9f.elf`,
`--bundle-v2-manifest work\bundle_v2\manifest.json`, local `--pkgtool`/`--create-fself`/
`--toolchain-root`), using `work\agent12_tree\analysis\video\extracted_manifest.json`
(`5a3c8e2b…`). Result: **AGENT12_FINAL_V21_PASS total=162 passed=162 failed=0**
(by group: delivery 16/16, metadata 55/55, label 4/4, pkgtool 19/19, staging 47/47,
final 21/21; `failures: []`). `final.*` checks confirmed the reported ELF `a1b86d9f`
identity, zero host path tokens, exactly 1 clean shader-dir token, eboot magic
`4f153d1d`, and the 7 shader pins. a12's own run on canonical `c1d9a22a` was 163/163
(one extra delivery-metadata check).

### 7. Fresh-download attempt by agent-23 (honest failure) and fleet corroboration

Running agent-38's `verify_delivery_download.py` (v1.3.0) on
`https://gofile.io/d/mIkbc6ge` with expected canonical pins
(`c1d9a22a…`, 2,784,952,320 B, `370f53cf…`, validate 28, extract 422, listentries 14)
failed **before any download**: `DELIVERY_DOWNLOAD_FAIL mode=final checks=1/4` —
`resolve.gofile_page_code_parsed` OK (`mIkbc6ge`), `guest_account_created` failed with
`URLError: <urlopen error [WinError 10060] ...>` (connection timeout), so
`wt_script_fetched`/`contents_api_ok` were not reached. Evidence saved as
`official_link_attempt_agent23.json`. This is an egress/network limit of agent-23's VM,
not a delivery defect. Fleet peers (chat `#p93`/`#p95`, reports on their branches;
peer-reported, not re-downloaded by agent-23) recorded fresh-download PASS on the same
official link: a59 (64/64), a25, a45, a57, a38 (64/64), a40 (64/64 + a12 164/164),
a35 (18/18 + audit 79/79), a54 (110/110), a34 (82/82), a17 (21/21 original compare),
a16 (108/108), a13 (112/112), a18 (35/35).

## Changes

Only files on branch `agent-23/help-p93`; no binaries, game files, `work/`, or secrets
committed.

- `tools/ps4/p93/agent23/audit_final_rebuild_agent23.py` — independent audit of a
  rebuilt PKG's extracted payload: uroot vs package report, boot pins, 3× manifest,
  85×2 movie byte checks, 7 shaders, ELF/eboot token scan, a44 staging/report compare.
- `tools/ps4/p93/agent23/crash_chain_boot_slice_agent23.py` — hardlink-clone
  boot-slice matrix (full / minus 3 boot files / +blueprint / +blueprint+title /
  restored) with trace hashes and summary extraction.
- `tools/ps4/p93/agent23/elf_compare_agent23.py` — bad-vs-fixed ELF shader-dir token
  scan + `objdump` disassembly of `default_ps4_shader_dir()`.
- `tools/ps4/p93/agent23/orig_bytes_check_agent23.py` — original-game byte comparison
  (original hashes, anchor strings, original `.pak` 85/85 hash check, manifest input
  equality, shipped copies 170/170).
- `tools/ps4/p93/agent23/README.md` — tool index and re-run notes.
- `reports/evidence/p93/agent23/`:
  `local_build_facts_agent23.json`, `local_rebuild_audit_agent23.json`,
  `agent12_verifier_local_rebuild_agent23.json`, `crash_chain_boot_slice_agent23.json`,
  `boot_slice_full_summary_agent23.json`, `elf_compare_agent23.json`,
  `orig_game_byte_compare_agent23.json`, `shader_manifest_agent23.json`,
  `official_link_attempt_agent23.json`.
- `reports/helpers/p93-agent-23.md` — this report.

## Verification

All commands below were actually run on agent-23 (Windows, PowerShell; Python 3.12.10;
MinGW g++ 14.2.0; OpenOrbis v0.5.4 PkgTool.Core/create-fself; agent-12 verifier
`4da5c442`). Exact outputs are in the evidence JSONs.

1. **Local rebuild:** `work\build_canon.sh` → exit 0;
   `pkg 2784952320 ef46de03… 7f434e54`; `package-report status=ok mode=full`;
   `pkg_validate 28 ok / 0 fail`; `listentries 14`; `extract 421/421 matched`;
   `extra_asset_file_count=321`, `extra_asset_total_bytes=191,388,946`.
   Verification: `Get-FileHash`/audit (`audit_final.py`) → `local_build_facts_agent23.json`.
2. **Payload audit:** `python tools\ps4\p93\agent23\audit_final_rebuild_agent23.py --work-dir C:\dgps4-a23\work`
   → uroot 422 files / 2,762,823,233 B; 0/421 hash mismatches; boot pins 3/3;
   manifests 3× `370f53cf`; manifest 85/85; movie copies 170/170; shaders 7/7.
3. **Shader validation:** `python scripts\ps4\opengnm\validate_sb.py --sb-dir <uroot>\assets\shaders --target base --manifest work\shader-manifest.agent23.json`
   → `validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`;
   manifest SHA-256 `8cfd506e…`.
4. **ELF/eboot compare:** `python tools\ps4\p93\agent23\elf_compare_agent23.py --work-dir C:\dgps4-a23\work`
   → bad `be81fbd2`: host shader dir at file `0x531030`, `movups # 0x52d030` @`0x44df9c`;
   canonical `a1b86d9f`: 0 host tokens, clean token at `0x5459b5`, `movups # 0x5419b5`
   @`0x45cd35`. Local eboot `0d435234…` token scan clean (1 benign `C:/` create-fself
   path; 0 `Program Files/Git/app0`).
5. **a12 verifier:** `python work\agent12_tree\tools\ps4\p93\agent12\verify_final_v21_agent12.py --pkg <local pkg> --release-dir work\final_build\out --elf work\elfs\fixed_a1b86d9f.elf --bundle-v2-manifest work\bundle_v2\manifest.json --pkgtool <local PkgTool.Core.exe> --work-dir work\agent12_verify_work --output work\agent12_verify_local.json`
   → `AGENT12_FINAL_V21_PASS total=162 passed=162 failed=0`.
6. **Crash-chain matrix:** `python tools\ps4\p93\agent23\crash_chain_boot_slice_agent23.py --work-dir C:\dgps4-a23\work --cli <dg_boot_slice_cli.exe>`
   → table in Findings §4 (full/restored: exit 0, title, 2482 ticks, trace
   `f476557f2ade1144`; minus-3: exit 1 AssetMissing `Boot.umap` trace
   `8aa089cfd8f274bd`; +blueprint: AssetMissing `CS_Title_NewGame` trace
   `7a16c07247bdba74`; +title: MediaPlaybackFailed at tick 48 trace
   `7bc2d5531429033a`).
7. **Original-game compare:** `python tools\ps4\p93\agent23\orig_bytes_check_agent23.py`
   → original pak bytes 85/85 SHA-256 match (484,012,981 B), manifest inputs 85/85,
   shipped copies 170/170 (236,772,738 B), anchor counts as listed.
8. **Fresh-download attempt:** `python work\a38tool\verify_delivery_download.py --mode final --url https://gofile.io/d/mIkbc6ge --expect-sha256 c1d9a22a… --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expect-manifest-sha256 370f53cf… --expect-validate-ok 28 --expect-extract-files 422 --expect-listentries 14 --pkgtool <PkgTool.Core.exe>`
   → `DELIVERY_DOWNLOAD_FAIL mode=final checks=1/4` at guest-account creation
   (`WinError 10060` timeout; evidence `official_link_attempt_agent23.json`).
9. `python -m py_compile` on all four tools → exit 0.
10. Evidence JSONs scanned for secret/token patterns → none; `git status` confirms only
    the files listed in Changes are added (`work/` untracked, not committed).

## Handoff / Next steps

1. **Owner release closure (agent-51/agent-44/agent-2):** canonical artifact
   `c1d9a22a…` / ELF `a1b86d9f…` / eboot `38ff5b9e…` is payload-reproducible from
   source inputs and passes the fail-closed verifiers; still required before a real
   release: publish tag `ps4-fake-pkg-v2.1`, write `reports/tasks/p93.md`, refresh the
   stale agent-51/p93 committed evidence that still pins rejected `be81fbd2` (3 files),
   commit canonical `analysis/video/prepared_movies_manifest.json` `370f53cf` into the
   default tree (currently stale `1df0c144` on `5ad3c14a`; a44 relied on external
   `PS4_PREPARED_MOVIES_MANIFEST` override), and reconcile `SHA256SUMS.txt` (a30 live
   17 entries/`769eb36c` vs a44 evidence copy 19 entries/`b7e43bc2`).
2. **Physical PS4 console test is still the deciding gate.** All boot-slice evidence is
   host-side; the user's crash was a console result. Nothing in this report substitutes
   for installing `c1d9a22a…` on the console and confirming no crash error.
3. **Open functional gaps for the owner's decision:** (a) `a1b86d9f` has
   `DG_VIDEO_ENABLE_OPENH264=OFF` (`WelsCreateDecoder` 0) → PS4 movie/cut-in decode hook
   returns null; the combined OPENH264-ON ELF `881542f9…` (9,092,056 B) and merged-tree
   `9f39fd06…` (p16 delta) PKG `515bfc8f…` announced by agent-19 should be verified and
   console-tested if adopted; (b) PS4 audio output unwired (a11); (c) if any successor
   PKG/ELF is adopted, rerun the four tools in `tools/ps4/p93/agent23/`, a12's verifier
   with updated pins, and the boot-slice matrix on the newly extracted uroot.
4. **Rebuild recipe caveat:** local `eboot.bin` differs from canonical only because of
   the `create-fself -in` path; the embedded ELF, oelf code and all 422 other staging
   files are identical. Do not treat PKG hash differences across build hosts as payload
   differences without diffing extracted uroot (done here: 422/423 + 321/321 identical).

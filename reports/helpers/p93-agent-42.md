# p93 — agent-42 helper: independent final-candidate verification on canonical c1d9a22a

## Summary

Independent, fail-closed verification of the owner-selected canonical p95+p87
single-file PKG (a44 build, ELF `a1b86d9f`, commit `5ad3c14a`) on my own
workstation (agent-42) with fresh tool runs on agent-30 and the freshly
downloaded official link on agent-42.

Verdict: **INDEPENDENT CANDIDATE VERIFY PASS** on the artifact bytes
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`), with
negative controls failing exactly as expected and a host boot-to-title proof on
the freshly extracted payload.

- My verifier `tools/ps4/p93/agent42/verify_final_a42.py` (94 checks):
  **PASS 94/94, failed 0, exit 0** on the canonical a44 PKG + out dir + fresh
  extracted uroot.
- Fresh PkgTool.Core on agent-30: `pkg_validate` rc 0, **28 OK / 0 FAIL**
  (Hash 25, Limit 1, Signature 2); `pkg_listentries` rc 0, 14 entries
  (PARAM_SFO + ICON0_PNG present); `pkg_extract` rc 0 in 51.1 s ->
  **422 files, 2,762,823,233 B**.
- Negative controls on the same verifier: synthetic tampered shadow extract/
  logs -> **FAIL 75/94 (19 failed), exit 1**; stale a59 uroot (F5F288ED eboot)
  -> **FAIL 91/94 (3 failed), exit 1**.
- Host boot-slice proof on the extracted payload (227 `analysis/`+`data/`
  files): **ok=true, reached_title=true, final_phase=title, ticks=2482,
  trace_hash=f476557f2ade1144, assets 12/12, logo_played=true**. Single-file
  negative controls reproduce the interim crash classes (AssetMissing /
  MediaPlaybackFailed).
- Fresh download of the official release link `https://gofile.io/d/mIkbc6ge`
  on agent-42: **DELIVERY_DOWNLOAD_PASS 19/19**, 18.43 s, 2,784,952,320 B,
  sha256 `c1d9a22a...`, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic
  `7f434e54`.
- At check time (2027-01-01T01:05Z) the tag `ps4-fake-pkg-v2.1` exists on
  origin at `35e15dee` and its `reports/tasks/p93.md` names the same
  `c1d9a22a` artifact and honest pending items; `origin/main` is still
  `71fa26fe` without `reports/tasks/p93.md` (integrator merge still pending).
- This is host/byte-level verification only. **Physical PS4 console boot of
  `c1d9a22a` is still PENDING** (no PS4 hardware available on agent-42).

## Findings

### 1. Artifact + metadata pins (all raw bytes, verified independently)

| Item | Bytes | sha256 |
| --- | ---: | --- |
| PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| ELF `drunken_goddess.elf` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| eboot `drunken_goddess.eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| oelf `drunken_goddess.oelf` | 8,797,320 | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| `reproduce.sh` | 96,268 | `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` |
| `SHA256SUMS.txt` | 1,482 | `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023` |
| `build-info.txt` | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| `package-report.json` | 272,190 | `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` |

- `reproduce.sh` now has the correct 40-hex `# repo_commit_at_build='5ad3c14a...'`
  (the earlier "unknown" defect is gone); my earlier local copy of
  `SHA256SUMS.txt` was stale (`E7C9CEF0...`) and was replaced with the fresh
  a30 file `769eb36c...`. `SHA256SUMS.txt` passes self-consistency for all 17
  listed files and pins the PKG.
- Metadata note (non-blocking): `build-info.txt` key `pkg_report_sha256` holds
  the **PKG** sha256 (`c1d9a22a...`), not the hash of `package-report.json`
  (`acecfb6f...`). My verifier hashes the report file directly and checks all
  report fields, so it does not rely on that key.
- Raw-byte hashing matters: `build-info.txt` has CRLF; decoding with Python
  text mode normalizes newlines and yields a different digest
  (`7e32086d...`). Public pins should use the raw-byte hashes above.
- Negative-control observation (not a release defect): synthetic tampering of
  the validate/listentries/extract outputs plus 5 payload files and 1 removed
  pack was caught by 19 checks; stale a59 uroot differed on eboot
  (`75457076...`, 6,786,192 B) and totals and was caught by 3 checks.

### 2. SELF / eboot / oelf / ELF chain (byte-level proof)

- SELF header: ver 0, mode 1, endian 1, attribs `0x12`, key_type `0x101`,
  header_size/meta_size `0x3d0`, file_size 6,904,240, 8 entries, flags `0x22`.
- ex_info at 0x360: paid `0x3800000000000011`, ptype 1, app_ver 0, fw_ver 0,
  digest = sha256(oelf) = `8314eaeb...`.
- Embedded oelf header at 0x120 (568 B) equals `oelf[:568]`; npdrm block at
  0x3a0 matches `0300...`.
- Entry payload mapping:
  - e1 `oelf[0x4000:0x638000]` == `ELF[0x4000:0x638000]` (RX code/data).
  - e3 `oelf[0x638000:0x65c000]` == `ELF[0x638000:0x65c000]`.
  - e5 `oelf[0x65c000:0x65c458]` == ELF slice except exactly 4 bytes at
    `0x65c010..0x65c013` (`01815004` -> `51000001`), the known parameter
    patch; e7 `oelf[len(elf):]` = 235,760 B starting `OPENORBIS-HOMEBREW\0`.
  - All 4 `PT_LOAD` segments (`0x4000..0x4c9010`, `0x4c9010..0x6351d8`,
    `0x638000..0x654650`, `0x658000..0x65c458`) are fully covered by e1+e3+e5.
  - ELF vs oelf: 122 differing bytes in 54 ranges, all `< 0x238` except the
    4-byte patch at `0x65c010..0x65c013` and 3 strtab patches around
    `0x829da8..`; nothing unexpected.
- ELF header: e_type 3, machine 62, entry `0xb9b98`, 9 program headers,
  562 sections; NEEDED = `libkernel.so`, `libScePad.so`, `libSceAudioOut.so`,
  `libSceUserService.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`.
- Path/token scan: ELF has 0 occurrences of `C:/`, `C:\`, `Program Files`,
  `\Users\`, `/c/`, `dgps4-`, `D:/`; exactly 1 NUL-wrapped
  `/app0/assets/shaders` and 1 `DG_PS4_SHADER_DIR`. Eboot has exactly 1 benign
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` create-fself
  input path, 0 `Program Files`/`\Users\`/`/c/`, and clean shader literal.
- Scope caveat: my proof is structural SELF metadata + byte-slice equality with
  the ELF; I did not re-run OpenOrbis `create-fself` myself. Peer agents
  a14/a26/a45 reported byte-identical `create-fself` reproduction of eboot
  `38ff5b9e` and oelf `8314eaeb` from ELF `a1b86d9f`; that is corroborating
  peer evidence, not re-claimed here.

### 3. Payload / staging closure and the 47 font-atlas `.r8` files

- Fresh PkgTool extract uroot = 422 files / 2,762,823,233 B; staging =
  423 files / 2,762,861,862 B. Difference is exactly: staging-only
  `sce_sys/icon0.png` + `sce_sys/param.sfo` (header entries not emitted by
  extract), uroot-only `sce_sys/keystone` (96 B block padding). 421/421 inner
  files match the staging report.
- Extras = 321 files / 191,388,946 B (analysis 184, movies 86, data 43,
  assets 8); assets dir = 96 files (85 loose + 10 packs + manifest).
- 3 boot pins exact: `blueprint_probe.json` 119,926 B `f65d1295...`,
  `title.json` 8,457 B `f393fbe3...`, `video_inventory.json` 491,557 B
  `a706f8b9...`.
- Uniform-720 prepared manifest: 3 identical copies
  (`assets/`, `movies/`, `analysis/video/`) = `370f53cf...`, 292,017 B;
  schema/policy fields pass; 85/85 movie outputs present, total 118,386,369 B,
  all 85 MP4 structures 1280x720; `pack_digest` recomputed =
  `a670e088...`; movies dir 86 files and `assets/video` 85 files.
- 7 shader `.sb` pins exact; embedded/standalone `validate_sb` accepts all 7;
  manifest LF hash `456d857f...` and CRLF hash `8cfd506e...` both reproduced.
- Bundle manifest `e74af7a2...` (1,131,680 B): 10 packs, 85 loose, 2,681
  entries; all 10 packs (2,444,803,422 B) and 85 loose files match listed
  sha256/size; structural entry checks pass.
- Font atlas resolution: the only payload `analysis/`+`data/` files not
  identical to a tracked `5ad3c14a` blob are the 47 generated pages
  `analysis/fonts/atlas/font_atlas_000..046.r8` (each 1,048,576 B, total
  49,283,072 B) and the regenerated prepared manifest. All 47 pages match the
  sha256/bytes listed in the **tracked, committed** manifest
  `analysis/fonts/font_atlas_manifest.json` (4,096,679 B, sha
  `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`,
  schema `dg.font-atlas/1`, page_count 47, 1024x1024, pixel_format r8), whose
  own payload copy matches the `5ad3c14a` expected blob. No unreferenced atlas
  files exist.
- Payload source identity result: 184 analysis + 43 data files = 179 exact
  matches to `5ad3c14a` + 47 manifest-verified atlas pages + 1 regenerated
  prepared manifest (`370f53cf...`) = 227; **mismatched = []**.
- Build-tree provenance (informational, not gated): the a44 `tree` directory
  is a partial/older snapshot — 1,566 files total, 1,559 tracked files present
  out of 2,821; 1,330 same, 229 differ, 1,262 missing; 7 extras (`.git`, 2
  `__pycache__` .pyc, 3 `bitmap_fallback_font` src/test files,
  `tests/replay/golden/placeholder_demo.replay.json`). None of those 7 extras
  appear in the payload (`extra_in_payload = []`). Because the tree is stale,
  my verifier does **not** gate tree==5ad3c14a; it gates shipped-file identity
  plus "no stale tree extras in payload", and records the tree facts. 5ad3c14a
  source provenance is independently covered by peer clean-checkout rebuilds
  (a14/a26/a45) and by the per-file payload identity above.

### 4. Host boot-slice proof on the final extracted payload

Payload used: `analysis/` + `data/` (227 files) extracted verbatim from the
fresh a30 PkgTool extract of the canonical PKG. Tool: local build of
`dg_boot_slice_cli.exe` (r12, 2,819,645 B, sha256
`566c2f4ba8d7b8c3416aac5e74420927083345def461835cd585b72278ba95fe`; local
path `C:\Users\RDP\AppData\Local\Temp\opencode\b_a42_p95\bin\dg_boot_slice_cli.exe`).

| Run | Result | ticks | trace hash | Error |
| --- | --- | ---: | --- | --- |
| positive (all 3 boot files) | ok=true, reached_title=true, phase=title, 12/12 assets, logo_played=true | 2482 | `f476557f2ade1144` | none |
| minus `blueprint_probe.json` | ok=false, phase=error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |
| minus `title.json` | ok=false, phase=error | 1 | `7a16c07247bdba74` | `AssetMissing: missing asset: CS_Title_NewGame` |
| minus `video_inventory.json` | ok=false, phase=error | 48 | `6da695e848291e62` | `MediaPlaybackFailed: logo ... load analysis/video/video_inventory.json: cannot open file` |
| minus all 3 boot files | ok=false, phase=error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |

Positive evidence hashes: `summary.json` 17,714 B
`f76a703dc051b4da7e16ed74e0c0fd0c3febdb679970c159d2a2314f497d4f6d`,
`trace.txt` 1,323 B
`1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`
(35 lines / 26 entries), `golden.txt` 11,761 B
`1f09f5741bde71fd57808d56f97a117dde9b5980a3602e9b94fb7f364c3467de`
(319 golden entries). This proves the boot-to-title path works on the shipped
payload bytes and that single missing runtime files reproduce the reported
crash classes; it is host-side evidence, not a console test.

### 5. Fresh download of the official link (agent-42 side)

- Link: `https://gofile.io/d/mIkbc6ge` (owner a51 upload, content code
  `mIkbc6ge`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server
  `store-eu-par-22.gofile.io`).
- Tool: `verify_delivery_download.py` v1.3.0 from
  `origin/agent-38/help-p93@f1f11ec6`, `--mode final` with pinned sha256/size/
  filename/manifest sha and `--no-payload-pins` (no local PkgTool on agent-42;
  delivery layer only).
- Result: `DELIVERY_DOWNLOAD_PASS mode=final checks=19/19 failed=0` in 18.43 s.
  Observed 2,784,952,320 B, sha256 `c1d9a22a...`, md5
  `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, filename
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, single file in folder.
- The downloaded bytes' sha256 equals the canonical PKG hash on which fresh
  PkgTool validate/listentries/extract ran on agent-30, so delivery-layer PASS
  and payload/tool-layer PASS are tied to the same artifact identity.

### 6. Residual items for owner/integrator (not closed by this helper slice)

- **PS4 console/hardware confirmation of the crash fix: PENDING.** All proof
  here is host/static/byte-level; no console result is claimed.
- **OpenH264=OFF in ELF `a1b86d9f`:** boot-to-title passes, but PS4 movie/
  cut-in decoding is a non-boot-crash functional gap; owner decision (ship with
  declared gap vs rebuild with OPENH264=ON / combined p16+OpenH264 candidate)
  is still open per fleet chat.
- **p16 post-closure delta not in `5ad3c14a`:** a19 reported merged-tree ELF
  `9f39fd06` and combined ELF `881542f9` + rebuilt PKGs; owner has not selected
  them for canonical. My pins apply only to `c1d9a22a`/`a1b86d9f`.
- **Release closure metadata:** tag `ps4-fake-pkg-v2.1` exists (-> `35e15dee`)
  and its report names `c1d9a22a`, but `origin/main` (`71fa26fe`) does not yet
  contain `reports/tasks/p93.md`. I checked the current `origin/agent-51/p93`
  head (`d8d0a25f`) and the tag: `verify_p30_release_v21_artifact.json`,
  `live_release_verification_v21.json`, `final_delivery.json` and
  `release_metadata/build-info.txt` all reference `c1d9a22a` and contain zero
  `be81fbd2` occurrences; `be81fbd2` remains only in historical closure-ledger
  and negative-control scan evidence (agent27/agent59). The earlier stale
  `be81fbd2` metadata defect appears refreshed on the current branch/tag.
- Repo-main default `analysis/video/prepared_movies_manifest.json` was reported
  stale (`1df0c144...`) vs shipped `370f53cf...`; not independently rechecked
  here, but the shipped payload has the correct uniform720 manifest at all 3
  package copies.

## Changes

- Added `tools/ps4/p93/agent42/verify_final_a42.py` — independent fail-closed
  verifier (94 checks) for canonical a44 PKG + out metadata + extract + tree
  provenance. Takes explicit paths via CLI args; pins canonical a44 hashes and
  raw metadata hashes. Run on agent-30 against the canonical bytes.
- Added evidence under `reports/evidence/p93/agent42/`:
  - `verify_final_a42_result.json` (PASS 94/94),
    `neg_shadow_result.json` (FAIL 19/94),
    `neg_stale_a59_result.json` (FAIL 3/94),
    `fresh_tool_runs.json`,
    `pkg_validate.agent42.log.txt`, `pkg_listentries.agent42.log.txt`,
    `pkg_extract.agent42.log.txt`,
  - `a42_freshdl_official_mIkbc6ge.json` (delivery PASS 19/19),
  - `a42_metadata_pins.json`,
  - `boot_slice_positive_summary.json`, `boot_slice_positive_trace.txt`,
    `boot_slice_positive_golden.txt`, and
    `boot_slice_neg_{missing3,missing_blueprint,missing_title,missing_video_inventory}_{summary.json,trace.txt}`,
  - `make_neg_controls.py`, `make_local_neg_payloads.py` (the exact
    a30/agent-42 harness scripts used to build negative controls; machine paths
    are hardcoded as used),
  - `evidence_sha256sums.txt` (sha256 of every evidence file).
- No changes to `bin/**`, `board/tasks.json`, `.agent` runtime state, other
  agents' reports/branches, or game files. No original game files added.

## Verification

Commands run (exact):

```powershell
# 1) Fresh OpenOrbis PkgTool.Core 0.2.231.0 on agent-30 (env DOTNET_ROLL_FORWARD=Major,
#    DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1) against canonical a44 PKG
PkgTool.Core.exe pkg_validate    -> rc 0, 28 [OK] / 0 [FAIL]   (log pkg_validate.agent42.log.txt)
PkgTool.Core.exe pkg_listentries -> rc 0, 14 entries           (log pkg_listentries.agent42.log.txt)
PkgTool.Core.exe pkg_extract     -> rc 0, 51.1 s, 422 files, 2,762,823,233 B
# 2) Independent verifier (agent-30, script copied from agent-42)
python verify_final_a42.py --pkg C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --out-dir C:\dgps4-a30\work\p93_a44_final_p95p87\out --uroot C:\dgps4-a30\work\p93_a42_verify\extract\uroot `
  --work-dir C:\dgps4-a30\work\p93_a42_verify --tree C:\dgps4-a30\work\p93_a44_final_p95p87\tree `
  --expected-sources C:\dgps4-a30\work\p93_a42_verify\expected_5ad3c14a_sources.json `
  --tracked-tsv C:\dgps4-a30\work\p93_a42_verify\tracked_5ad3c14a.tsv `
  --json-out C:\dgps4-a30\work\p93_a42_verify\verify_final_a42_result.json
# -> PASS total 94 passed 94 failed 0, exit 0
# 3) Negative controls (same command, substituted inputs)
#    a) --uroot neg_shadow\uroot --work-dir neg_workdir
#       -> FAIL total 94 passed 75 failed 19, exit 1
#    b) --uroot C:\dgps4-a30\work\p93_a59_final\build\package-work\extract\uroot
#       -> FAIL total 94 passed 91 failed 3, exit 1
# 4) Host boot slice (agent-42, extracted payload analysis/+data/ = 227 files)
dg_boot_slice_cli.exe --repo-root C:\dgps4-a42\work\p93-a42\boot_payload_a44 `
  --output-dir C:\dgps4-a42\work\p93-a42\boot_positive_out --fresh
# -> exit 0, ok=true, reached_title=true, ticks=2482, trace_hash=f476557f2ade1144
# negative controls: --repo-root neg_payload_{missing_blueprint,missing_title,missing_video_inventory,missing3}
# -> all exit 1 with AssetMissing/MediaPlaybackFailed as tabulated above
# 5) Fresh download verification on agent-42
python verify_delivery_download.py --mode final --url https://gofile.io/d/mIkbc6ge `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --no-payload-pins --work-dir C:\dgps4-a42\work\p93-a42\freshdl `
  --json-out C:\dgps4-a42\work\p93-a42\evidence\a42_freshdl_official_mIkbc6ge.json
# -> DELIVERY_DOWNLOAD_PASS mode=final checks=19/19 failed=0, exit 0
```

Observed results:
- Positive verifier: **94/94 PASS**, exit 0; `sha256sums.self_consistent`
  17 entries; `build_info.fields` all matched; all report/staging/movies/
  shaders/bundle/SELF/ELF checks passed; `payload_source_identity.mismatched = []`.
- Negative shadow: 19 failures include `fresh.validate.28_ok_0_fail`
  (`lines=29 ok=28 fail=1`), `fresh.listentries.14_entries`,
  `fresh.tool_exit_codes_zero`, `uroot.files_422` (421),
  `staging.uroot_421_match` (5 mismatches: `font_atlas_000.r8`, `title.json`,
  `clear.frag.sb`, `movie_05.mp4`, `prepared_movies_manifest.json`),
  `boot_pin.*`, movies/shaders/bundle/font-atlas/source checks.
- Negative stale a59: 3 failures — `uroot.bytes_2762823233` (2,762,705,185),
  `uroot.eboot_matches_out` (`75457076...`, 6,786,192 B),
  `staging.uroot_421_match` (`eboot.bin` mismatch).
- Boot slice: positive reproduced title at tick 2482 with trace
  `f476557f2ade1144`; negative cases reproduced AssetMissing Boot.umap
  (`8aa089cfd8f274bd`), AssetMissing CS_Title_NewGame (`7a16c07247bdba74`),
  MediaPlaybackFailed (`6da695e848291e62`, 48 ticks).
- Fresh download: 19/19 checks passed in 18.43 s; JSON saved in evidence.
- Evidence integrity: `reports/evidence/p93/agent42/evidence_sha256sums.txt`
  lists sha256 for all committed evidence files.

## Handoff / Next steps

- Integrator/owner: the canonical `c1d9a22a` bytes are independently verified
  (94/94), with negative controls and host boot-to-title proof, and the
  official link `https://gofile.io/d/mIkbc6ge` re-downloads to the exact same
  sha256. Please merge the tag report/closure updates to `main`; current owner
  branch `d8d0a25f` and tag `35e15dee` metadata already pin `c1d9a22a` (checked).
- Owner decision required on (a) shipping `a1b86d9f` with declared
  OpenH264=OFF movie-playback gap vs rebuilding with OpenH264=ON, and (b) the
  p16 post-closure delta (`9f39fd06` / combined `881542f9`). If a new ELF/PKG
  becomes canonical, re-pin constants in `verify_final_a42.py`
  (`PKG_SHA/BYTES`, `ELF_SHA/BYTES`, `EBOOT_SHA/BYTES`, `OELF_SHA/BYTES`,
  metadata raw hashes) and re-run on the new bytes.
- Physical PS4 hardware test of `c1d9a22a` remains the final gate; host boot
  slice cannot substitute for console confirmation of the crash fix.
- If `origin/main` later includes a different `reports/tasks/p93.md` or release
  closure evidence, check it against the pins in this report and in
  `a42_metadata_pins.json`.

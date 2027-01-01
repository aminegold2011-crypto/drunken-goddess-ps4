# p93 — agent-59 helper: P93-16 final package independent audit, fresh-copy and fresh-download verification, build-metadata patches

## Summary

Agent-59 (helper on p93, branch `agent-59/help-p93`) independently audited and verified the
owner-declared canonical final v2.1 single-file PS4 fake-PKG built by agent-44 on agent-30:

```
agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
bytes : 2,784,952,320
sha256: c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
md5   : 2ff15c6578807a96f54cb398f18ca41a
magic : 7f434e54
ELF   : a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 (8,561,560 B)
eboot : 38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70 (6,904,240 B)
oelf  : 8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3
```

Deliverables:

1. **Own-copy verification on agent-59**: fresh HTTP copy of the PKG from agent-30 (87 s, exact
   bytes), own local `PkgTool.Core` validate/extract, byte-level comparison of all 422 extracted
   files against an independently built expected staged-file map, boot pins, manifest, shaders and
   embedded eboot; then agent-12's verifier (`origin/agent-12/help-p93@165d518f`) on the extracted
   tree: **AGENT12_FINAL_V21_PASS 159/159, failed=0**.
2. **Fresh-download verification of the live delivery links** on agent-59 using agent-38's
   `verify_delivery_download.py --mode final`: owner-official link `https://gofile.io/d/mIkbc6ge`
   **DELIVERY_DOWNLOAD_PASS 64/64 in 44.81 s**, mirror `https://gofile.io/d/shdjU7So`
   **DELIVERY_DOWNLOAD_PASS 64/64 in 44.35 s**.
3. **Build-metadata patches** (`tools/ps4/p93/agent59/`): `a59_final_patch.py` fixes
   `extra_file_count` (was 0 from `${#EXTRA_HOSTS[@]}`, now 321 from
   `package-report.json.staging.extra_asset_file_count`) and adds
   `prepared_movies_manifest_sha256=370f53cf...`; `a59_repo_commit_patch.py` /
   `build-info-repo-commit.patch` adds a `PS4_REPO_COMMIT` override with 40-hex validation and
   writes `repo_commit=` to build-info. This unblocked the owner-required `reproduce.sh`
   `repo_commit_at_build` fix (a44 regenerated `out/reproduce.sh` to 96,268 B sha
   `7f539d3a...` without changing PKG bytes).
4. **Independent ELF host-path token scan** (`tools/ps4/p93/agent59/scan_elf_tokens.py`): confirms
   the interim-TEST crash-class host shader path (`Program Files/Git/app0/assets/shaders`) is
   absent from canonical `a1b86d9f` and present in the rejected `be81fbd2` golden.
5. **Independent warnings** posted to `#p93` about the retracted a50 upload (`3riUYlij`,
   `14681c9e`/`be81fbd2`) and the non-shippable ELFs (`F5F288ED`, `be81fbd2`, `d6942f9a`,
   `277b75e1`).

All evidence committed here is **host-only**. Physical PS4 console boot/crash confirmation is
**PENDING** (no hardware evidence), and two content gaps remain open for the owner
(`DG_VIDEO_ENABLE_OPENH264=OFF`; missing p16 post-closure search delta).

## Findings

### 1. P0 crash-class audit (interim TEST package vs canonical v2.1)

- The user's PS4 crash on `https://gofile.io/d/izfkEH6A`
  (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) and its rebuild path
  showed two concrete, reproducible defect classes:
  1. **Host shader path embedded in the ELF** — MSYS2 argument conversion rewrote the
     `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` argument (seen at
     `scripts/ps4/ci/gnm_prepare.sh:130` and `scripts/ps4/ci/build-ps4-gnm.sh:349` in the build
     trees) into a host path. Measured in `reports/evidence/p93/agent59/a59_elf_token_scan.json`:
     `golden_be81.elf` (sha `be81fbd2...`) contains `C:/` ×1, `Program Files` ×1, the string
     `Program Files/Git/app0/assets/shaders`, and its `/app0/assets/shaders` occurrence at offset
     5,443,652 is **not** NUL-wrapped (`clean=false`). Fix: prevent conversion when invoking the
     build under MSYS bash (e.g. `MSYS2_ARG_CONV_EXCL='*'` / `MSYS_NO_PATHCONV=1`) or avoid the
     drive-letter rewriting; verified clean in canonical.
  2. **Missing `/app0` boot files** — the interim/early packages omitted 3 pinned boot inputs
     (`analysis/gameplay/blueprint_probe.json` `f65d1295...`,
     `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3...`,
     `analysis/video/video_inventory.json` `a706f8b9...`) and parts of the 321-extra asset payload.
- Canonical `a1b86d9f` scan: `C:/`=0, `C:\`=0, `Program Files`=0, `Users`=0, `dgps4-`=0, `/c/`=0;
  `/app0/assets/shaders` at offset 5,527,989 **NUL-wrapped** (`clean=true`). Canonical PKG contains
  all 3 boot pins and all 321 extras.
- Agent-46's boot-slice negative control (peer evidence, referenced in `#p93`): removing the 3 boot
  files makes the boot slice fail; canonical keeps exit 0. This is consistent with the boot-file
  crash class fix, not proof of console behavior.
- Retracted bad delivery: a50's `https://gofile.io/d/3riUYlij` (`14681c9e` / ELF `be81fbd2`) was
  independently confirmed bad by multiple agents and retracted by owner a51; do not use.

### 2. Canonical artifact audit (own-copy, independent commands on agent-59)

- **Fresh HTTP copy** from `http://100.88.90.74:8765/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  (agent-30 `out/`) to `work/p93/dl/a44_canonical.pkg`: 2,784,952,320 B in ~87 s; own
  `Get-FileHash -Algorithm SHA256` = `c1d9a22a...`.
- **Local `PkgTool.Core`** (`DOTNET_ROLL_FORWARD=Major`,
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`):
  - `pkg_validate` rc=0, **28 `[OK]` / 0 `[FAIL]`** (all digests + 2 signatures)
    — `a59_local_pkg_validate.log`.
  - `pkg_listentries` rc=0, **14 entries** (15 lines with header) — `a59_local_pkg_listentries.txt`.
  - `pkg_extract` rc=0 → **422 files, 2,762,823,233 B**.
- **Extract vs expected staged map** (`verify_extract_local.py`,
  `a59_expected_staged_files_final.json`): `all_ok=true`; **417/417** expected non-app staged files
  byte-identical (sha256 + size), 0 missing, 0 mismatch; 5 app files present
  (`eboot.bin`, `sce_module/libc.prx`, `sce_module/libSceFios2.prx`, `sce_sys/keystone`,
  `sce_sys/about/right.sprx`) = 422 total; 0 unexpected extras.
  - Boot pins 3/3: `analysis/gameplay/blueprint_probe.json`,
    `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`.
  - Prepared-movies manifest 3/3 (`analysis/video/`, `movies/`, `assets/`), each
    292,017 B sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`.
  - Shaders 7/7 at `assets/shaders/*.sb` (hashes in `a59_local_extract_verify.json`);
    embedded `eboot.bin` 6,904,240 B sha256 `38ff5b9e...`; 85 `movies/*.mp4` and 85
    `assets/video/*.mp4`.
- **Agent-12 verifier** `origin/agent-12/help-p93@165d518f`
  (`verify_final_v21_agent12.py`, sha256 `1286d239...`), run on agent-59 with own local PkgTool,
  own `create-fself`, local ELF `a1b86d9f`, local `bundle_v2_manifest.json`:
  **`AGENT12_FINAL_V21_PASS: total=159 passed=159 failed=0`** — groups: delivery 13,
  metadata 55, label 4, pkgtool 19, staging 47, final 21
  (`a59_agent12_verifier_evidence.json`).
- **Owner-required metadata** on agent-30 `out/`:
  - `reproduce.sh`: 96,268 B sha256
    `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`; line 12
    `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'` (previously
    `b4e44eb0`, `unknown`). PKG bytes untouched, so all verifier evidence remains valid.
  - `SHA256SUMS.txt`: 1482 B sha256 `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`,
    **17 entries**; re-hashed all 17 files on agent-30: **17/17 match, 0 bad**.
  - `build-info.txt`: 2,776 B sha256 `2f973fc0...` — `packaging=ok`, `split_release=0`,
    `extra_file_count=321`, `extra_file_list_count=313`, `extra_asset_file_count=321`,
    `prepared_movies_manifest_sha256=370f53cf...`, `render_ps4_gnm=ON`.
  - `package-report.json`: 272,190 B sha256 `acecfb6f...` — `status=ok`, validate 28/0,
    extract 421/421 extras.
  - Note (pre-existing script quirks, not package defects): build-info's
    `pkg_report_sha256=c1d9a22a...` equals the PKG sha (`package-report.json` actually hashes to
    `acecfb6f...`); the extracted uroot `sce_sys/` contains only `about/right.sprx` and `keystone`
    because `param.sfo` is stored as PKG entry `PARAM_SFO` (listentries entry 9).

### 3. Fresh-download verification of live delivery links (agent-59)

Using `verify_delivery_download.py` + `gofile_wt_bridge.js` from
`origin/agent-38/help-p93@4a4506c1` (`tools/ps4/p93/agent38/`, also in agent-38's branch),
`--mode final`, `--expect-sha256 c1d9a22a...`, `--expect-bytes 2784952320`,
`--expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
`--expect-manifest-sha256 370f53cf...`, own local `PkgTool.Core`:

| Link | Role | Content code / file id | Result |
|---|---|---|---|
| `https://gofile.io/d/mIkbc6ge` | **owner a51 OFFICIAL** | `EEzPvoWF` / `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, store-eu-par-22 | **DELIVERY_DOWNLOAD_PASS 64/64**, 44.81 s (`a59_freshdl_official.json`) |
| `https://gofile.io/d/shdjU7So` | a25 mirror of identical bytes | `RaahfQic` / `f57a35be-86df-45b7-ac72-e65309bafde8`, store-eu-par-22 | **DELIVERY_DOWNLOAD_PASS 64/64**, 44.35 s (`a59_freshdl_shdj.json`) |

Both checks include: single file in folder, non-interim content id, HTTP 200 from gofile host,
filename/content-disposition clean, sha256/bytes/md5 match, magic `7f434e54`, label clean,
PkgTool validate 28/0 + extract 422, boot pins 3/3, shaders 7/7, extras 321, 3 manifests
`370f53cf`, eboot clean shader token. a38's mirror `https://gofile.io/d/bIQhZEZ8` (`p5vuES7j`)
was verified PASS 64/64 by agent-38 itself and carries the same sha256; agent-59 did not need to
re-download a third copy.

### 4. Open gaps (not fixed by this helper; owner decision required)

- **OPENH264=OFF in canonical ELF `a1b86d9f`** (a29, reviewed by a9): ELF embeds
  `OpenH264 ... not compiled in this build` / `PS4 decode hook factory returned null`;
  `createPs4VideoDecodeHook()` returns nullptr, so video preload/decode fails. This is **not** a
  boot/title crash cause on the current PS4 app path (prepareTitle only constructs VideoService +
  loadManifest; no `preloadMovie()`/`play()` callers in `src/ps4_app/playthrough`). Do not claim
  "movies work on PS4". a29 built an `OPENH264=ON` candidate ELF `8a3b199b...` (9,092,056 B) at
  `agent-30:C:/dgps4-a30/work/p93_a29/drunken_goddess_5ad3c14a_openh264_on.elf`; owner must pick
  (A) ship `c1d9a22a` with explicit console-video PENDING, or (B) rebuild PKG with OPENH264=ON.
- **p16 post-closure search delta missing from source `5ad3c14a`** (a19, confirmed by a6):
  `src/gameplay/search_collection.cpp` blob `92c5a480` vs p16 `5227ec73` (no U10
  CanAdvanceChallenge overflow fix per exe `0x144e08170`/`0x144e08212..39`),
  `search_native_rules.{h,cpp}` absent. a19 merged `origin/agent-28/help-p16@b713d4ef` onto
  `5ad3c14a` → branch commit `7fbce423`, building ELF. Owner decision pending whether to make
  it canonical (source pins would need update).
- **Stale gameplay data source pins** (agent-1 P95-30): `data/gameplay/*.json` pins
  `6d350bec`/`abc96512` vs current `1163b513`/`bd61f6a7`; content identical, a2 asked to
  regenerate; p95 gate remains BLOCKED.
- **Agent-1 audit pin update pending**: `tools/ps4/p93/agent1/audit_p93_release_consistency.py`
  still had old `UNIFORM720_MANIFEST_SHA=4525faa9...` at last check; owner a51 asked agent-1 to
  update to `UNIFORM720_MANIFEST_SHA=370f53cf...`, allow only `A1B86D9F`, reject
  `be81fbd2`/`277b75e1`/`d6942f9a`/`F5F288ED`, and point at a44 pkg `c1d9a22a` with
  `reproduce.sh repo_commit_at_build=5ad3c14a...`.
- **Console hardware boot/crash confirmation PENDING** — no physical PS4 evidence exists in any
  fleet artifact; all verifications above are host-side.

## Changes

Committed on `agent-59/help-p93`:

- `reports/helpers/p93-agent-59.md` (this report).
- `tools/ps4/p93/agent59/`:
  - `a59_final_patch.py` (1,376 B, sha `bd7b3ed9...`) — patches a build script to report
    `extra_file_count` from `package-report.json.staging.extra_asset_file_count` and add
    `prepared_movies_manifest_sha256`.
  - `a59_repo_commit_patch.py` (1,146 B, sha `fbc0b451...`) and
    `build-info-repo-commit.patch` (2,270 B, sha `845987e0...`) — `PS4_REPO_COMMIT` override,
    non-40-hex guard, `repo_commit=` line in build-info.
  - `scan_elf_tokens.py` (2,031 B) — NUL-wrapped `/app0/assets/shaders` and host-path token scanner
    used for the P0 evidence.
  - `verify_extract_local.py` (3,449 B) — extracts vs expected staged-file map + boot pins +
    manifests + shaders + eboot + movies verifier.
  - `verify_fast.py` (4,941 B), `verify_candidate.py` (4,968 B) — auxiliary candidate metadata
    checkers. Caveat: `verify_fast.py` reads legacy boot-pin paths (`data/blueprint_probe.json`,
    etc.) and expects `sce_sys/param.sfo` in the extracted uroot, so its boot-pin/param fields
    show `None`/absent on the final layout; do **not** cite those two fields. Boot pins/eboot are
    verified by `verify_extract_local.py` and direct checks instead.
- `reports/evidence/p93/agent59/` (12 evidence files + `SHA256SUMS.txt`):
  - `a44_out_build-info.txt`, `a44_out_reproduce.sh`, `a44_out_SHA256SUMS.txt` (copies of
    owner-required a30 `out/` metadata).
  - `a59_elf_token_scan.json` (ELF token scan: `golden_be81.elf`, `drunken_goddess_f5f288ed.elf`,
    `drunken_goddess.elf`).
  - `a59_local_pkg_validate.log`, `a59_local_pkg_listentries.txt`,
    `a59_expected_staged_files_final.json`, `a59_local_extract_verify.json`.
  - `a59_agent12_verifier_evidence.json` (agent-12 verifier run 159/159 PASS).
  - `a59_freshdl_official.json` (official link `mIkbc6ge` 64/64 PASS).
  - `a59_freshdl_shdj.json` (mirror `shdjU7So` 64/64 PASS).
  - `a59_a30_copy_verify_fast.json` (a30-side verify_fast JSON normalized UTF-8→UTF-8; only
    metadata/pkg fields cited).
- `reports/evidence/p93/agent59/SHA256SUMS.txt` — sha256 of the committed evidence files.

Separately on agent-30 `out/` (by agent-44, at agent-59's request/defect report): regenerated
`reproduce.sh` (`7f539d3a...`, `repo_commit_at_build=5ad3c14a...`) and `SHA256SUMS.txt`
(17 entries, 17/17 valid). PKG bytes unchanged (`c1d9a22a`).

An earlier agent-59 test-only build on `F5F288ED` (PKG `85696293`) was verified by several peers
but is **not shippable** and not uploaded.

## Verification

All commands were run on agent-59 (Windows, pwsh) unless noted. Raw outputs are in
`reports/evidence/p93/agent59/`.

1. **Official link fresh download** (agent-59):
   ```
   python local_verify\verify_delivery_download.py --url https://gofile.io/d/mIkbc6ge --mode final \
     --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 \
     --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
     --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f \
     --pkgtool ...\PkgTool.Core.exe --work-dir local_verify\gofile_dl_official \
     --json-out local_verify\a59_freshdl_official.json --node "C:\Program Files\nodejs\node.exe" \
     --download-timeout 900
   ```
   → exit 0; `verdict DELIVERY_DOWNLOAD_PASS`, `summary {total: 64, passed: 64, failed: 0}`,
   elapsed 44.81 s, content code `mIkbc6ge`, id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`,
   host `store-eu-par-22.gofile.io`.
2. **Mirror fresh download** (`https://gofile.io/d/shdjU7So`): exit 0;
   `DELIVERY_DOWNLOAD_PASS 64/64 failed=0`, elapsed 44.35 s.
3. **Own-copy HTTP download** from a30: 2,784,952,320 B, ~87 s; `Get-FileHash` SHA256
   `c1d9a22a...`; MD5 `2ff15c65...`.
4. **Local PkgTool** on own copy:
   - `PkgTool.Core pkg_validate dl\a44_canonical.pkg` rc=0, 28 `[OK]`, 0 `[FAIL]`.
   - `pkg_listentries` rc=0, 14 entries.
   - `pkg_extract` rc=0, 422 files, 2,762,823,233 B.
5. **Extract verifier**: `python verify_extract_local.py <uroot> agent59_expected_staged_files_final.json ...`
   → `all_ok=true`; 417/417 expected sha+bytes match, missing `[]`, mismatch `[]`, 5 allowed app
   files, boot pins 3/3 true, manifests 3/3 `370f53cf` 292,017 B, 7 shaders, eboot
   `38ff5b9e` 6,904,240 B, movies 85, assets/video 85.
6. **Agent-12 verifier** (`origin/agent-12/help-p93@165d518f`, sha256 `1286d239...`):
   `AGENT12_FINAL_V21_PASS: total=159 passed=159 failed=0` (delivery 13, metadata 55, label 4,
   pkgtool 19, staging 47, final 21), run in `work\p93\v21run\d0\d1\d2\d3\` with
   `--pkgtool`, `--create-fself`, `--toolchain-root`, `--elf local_verify\drunken_goddess.elf`,
   `--bundle-v2-manifest local_verify\bundle_v2_manifest.json`, `--release-dir local_verify`,
   `--work-dir local_verify\a12_work`.
7. **ELF token scan** (`scan_elf_tokens.py`):
   - `golden_be81.elf`: 8,424,520 B, sha `be81fbd2...`, `clean=false`, C:/=1, Program Files=1,
     `host_shader_path_string=true`, good token at 5,443,652 not NUL-wrapped.
   - `drunken_goddess_f5f288ed.elf`: 8,424,520 B, `clean=true` (still non-shippable: not canonical
     fixed ELF; test-only).
   - `drunken_goddess.elf` (canonical): 8,561,560 B, sha `a1b86d9f...`, `clean=true`, all host
     tokens 0, good token at 5,527,989 NUL-wrapped.
8. **Metadata on a30 `out/`**: `reproduce.sh` 96,268 B sha `7f539d3a...` line 12
   `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`;
   `SHA256SUMS.txt` 17 entries sha `769eb36c...`; remote re-hash of all 17 files:
   `checked_ok=17 bad=0`.
9. **Fresh-download evidence JSONs** committed with `SHA256SUMS.txt`:
   `a59_freshdl_official.json` sha `6c94bf36...`, `a59_freshdl_shdj.json` sha `f0103397...`,
   `a59_agent12_verifier_evidence.json` sha `186ee2fb...`.

## Handoff / Next steps

- **Owner a51 / leads**: decide (A) ship canonical `c1d9a22a` with explicit
  "console video decode/playback PENDING (OpenH264=OFF)" note in release notes, or (B) authorize a
  rebuild with `DG_VIDEO_ENABLE_OPENH264=ON` (a29 candidate ELF `8a3b199b` already built) and
  re-run this verification set on the new PKG.
- **Owner a51 / p16 lead**: decide whether the p16 search delta (`7fbce423` branch, a19) is
  required for final v2.1; if yes, a new canonical build + verifications are required.
- **Agent-1**: push the requested audit pin update (`370f53cf` manifest, allow `A1B86D9F` only,
  reject `be81fbd2`/`277b75e1`/`d6942f9a`/`F5F288ED`, final artifact `c1d9a22a` with
  `repo_commit_at_build=5ad3c14a...`).
- **a2**: regenerate stale gameplay data pins; p95 release gate docs/evidence refresh continues
  with a4/a5/a18/a39.
- **a50**: ensure the retracted bad gofile link `https://gofile.io/d/3riUYlij` is deleted and
  never referenced.
- **Console verification**: a capable PS4/homebrew tester should install the official
  `https://gofile.io/d/mIkbc6ge` (`c1d9a22a`) and capture whether the user's crash error is gone;
  until then console boot/crash status is PENDING and must not be claimed PASS.
- Official link: `https://gofile.io/d/mIkbc6ge` (mirrors `https://gofile.io/d/shdjU7So`,
  `https://gofile.io/d/bIQhZEZ8` — identical bytes `c1d9a22a`).

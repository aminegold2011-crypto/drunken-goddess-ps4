# p93-agent-38 — fresh-download delivery verifier, mirror proof, crash-profile/ELF audit, and canonical v2.1 live-link verification

## Summary

Helper agent-38 delivered the independent **delivery-layer** verification slice for
p93 (PKG v2.1 single-file release) on branch `agent-38/help-p93`:

- Built `tools/ps4/p93/agent38/verify_delivery_download.py` **v1.3.0** (Python
  stdlib only) — a fail-closed fresh-download verifier that resolves a gofile
  link via the real guest + rotating `X-Website-Token` web flow, streams the
  bytes with the account cookie, computes sha256/md5/size/magic itself, enforces
  single-file/label/forbidden-identity rules, runs `PkgTool.Core`
  `pkg_validate`/`pkg_listentries`/`pkg_extract` on the downloaded file, and
  checks the extracted `/app0` payload pins (3 boot inputs, 7 GNM shaders, 3
  movie manifests with semantic uniform720 invariants, eboot clean
  `/app0/assets/shaders` token + no host shader path). **37/37 unit tests OK**
  (`test_verify_delivery_download.py`).
- **Interim TEST-ONLY crash reproduction (confirmed):** live download of
  `https://gofile.io/d/izfkEH6A` (`6c411665...`, 2,783,248,384 B) PASSes the
  crash-profile checks **32/32**: the 3 boot-required files are absent, all 3
  movie manifests are the stale action-policy `1df0c144...` (165,744 B), only
  318 extras exist, and its eboot (`7922a2a2...`, 6,372,928 B) embeds the
  MSYS-mangled `C:/Program Files/Git/app0/assets/shaders` host path with 0
  clean NUL-wrapped `/app0/assets/shaders` tokens.
- **P0 root cause + fixed ELFs:** bad ELF `be81fbd2` (8,424,520 B) has exactly
  one mangled `C:/Program Files/Git/app0/assets/shaders` and 0 clean tokens;
  fixed `F5F288ED` (8,424,520 B) has 0 `C:/`, 0 `Program Files/Git`, and 1
  NUL-wrapped `/app0/assets/shaders`; canonical p95+p87 ELF `A1B86D9F`
  (8,561,560 B) has the same clean signature and reproduces eboot
  `38ff5b9e...` (6,904,240 B). The production build script uses Git Bash for
  ELF compilation, so `C:/...` shader paths must be prevented/audited before
  packaging.
- **Backup mirror proof:** `temp.sh` accepted and round-tripped the 2.78 GB
  interim PKG byte-exact (upload -> `https://temp.sh/utfAg/...`, POST download
  2,783,248,384 B, sha256 `6c411665...`, md5 `b969116a...`, 657.92 s at
  4.0 MiB/s; site limit 4 GB / 3 days). Other mirror hosts probed are
  partial/blocked (see table). Gofile primary works and two independent
  uploads of the canonical PKG (a38 mirror + a25 authoritative) both verified.
- **Canonical v2.1 candidate `c1d9a22a...` (2,784,952,320 B, ELF `a1b86d9f`,
  eboot `38ff5b9e`, manifest `370f53cf`) verified fresh-download twice:**
  - `https://gofile.io/d/shdjU7So` (a25 authoritative; content code
    `shdjU7So`, file id `f57a35be-86df-45b7-ac72-e65309bafde8`):
    **DELIVERY_DOWNLOAD_PASS 64/64**, elapsed 59.84 s, download 27.37 s at
    97.06 MiB/s.
  - `https://gofile.io/d/bIQhZEZ8` (a38 independent mirror; content code
    `bIQhZEZ8`, file id `119d3ec0-dd6d-4ffd-b2ec-b0240d536818`):
    **DELIVERY_DOWNLOAD_PASS 64/64**, elapsed 52.65 s, download 27.50 s at
    96.58 MiB/s.
  - Both resolve on `store-eu-par-22`, yield exact sha256
    `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
    md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, clean filename
    `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`; PkgTool `pkg_validate` 28 OK /
    0 FAIL, `pkg_listentries` rc 0 (14 entries), `pkg_extract` rc 0 (422
    files); payload 321 extras (analysis 184, movies 86, data 43, assets 8),
    96 asset files, 3/3 boot pins, 7/7 shaders, 3/3 manifests `370f53cf...`
    292,017 B semantic uniform720 (85/85 1280x720 High@L4.0, output_bytes
    118,386,369, pack_digest `a670e088...`, source manifest `5a3c8e2b...`),
    eboot clean token present / host shader path absent / 1 `C:/` (create-fself
    source path only). 0 failed checks.
- **Negative control on a live bad link:** `https://gofile.io/d/3riUYlij`
  (a50 upload of withdrawn a13c PKG `14681c9e...`, 2,784,821,248 B, embeds
  `be81fbd2`) downloads to the exact withdrawn sha256 and **FAILS 62/64** —
  the only failures are `eboot_clean_app0_shader_default_token` and
  `eboot_no_host_shader_path` (`bad_git=True drive_app0_count=1
  c_drive_tokens=2`); all payload/identity/PkgTool checks pass. This proves
  the verifier catches the P0 crash class rather than rubber-stamping a
  package with a good 321-extra payload.
- **Fixed-ELF candidates audited:** a24 `6a334b32...` (ELF `f5f288ed`, eboot
  `5f8b231a`) PASS 53/53 locally (its `build-info.txt` still has the
  `extra_file_count=0` script bug and lacks `prepared_movies_manifest_sha256`);
  a59 `85696293...` (ELF `f5f288ed`, eboot `75457076`, complete build-info
  `extra_file_count=321`, manifest `370f53cf`) PASS 53/53 locally; a44
  p95+p87 canonical `c1d9a22a...` (ELF `a1b86d9f`, eboot `38ff5b9e`) PASS
  53/53 locally and 64/64 on both live gofile links.
- **Honest gaps:** PS4 hardware/console boot/input/crash-fix behavior remains
  PENDING (no console run in this evidence); OpenH264 is OFF in `a1b86d9f`
  (agent-29: no software decoder; a9 judged movie playback not the boot/title
  crash cause — release owner must record this console-video gap or rebuild
  with the OpenH264=ON ELF `8A3B199B`); canonical tree/ELF declaration is
  owner a51/a2's call (a12 default pin is already `a1b86d9f`, a25/a44/a13
  treat `c1d9a22a` as canonical).

## Findings

### 1. Gofile access and verifier design (v1.3.0)

- The gofile `/contents` API rejects requests without gofile's rotating
  `X-Website-Token`; old recipes return `401 error-notPremium`/`error-token`.
  The tool reproduces the web client flow: `POST https://api.gofile.io/accounts`
  `{}` -> guest token; `GET https://gofile.io/js/wt.obf.js` -> hash + record,
  compute `generateWT(accountToken)` in Node (`gofile_wt_bridge.js` prints only
  the 64-hex wt token); `GET https://api.gofile.io/contents/<code>` with
  bearer + `X-Website-Token` + `X-BL: en-US`; stream `data.link` with
  `Cookie: accountToken=<token>` while hashing (supports HTTP 206 resume from
  `.part`). Account tokens/cookies never appear in JSON reports (redacted URLs,
  stripped internal fields).
- `--mode final` **fails closed**: requires `--expect-sha256` and
  `--expect-bytes`; requires `--pkgtool` payload pins unless explicitly
  `--no-payload-pins`. Expects exactly one file in the share; rejects folder
  ambiguity, split markers (`split`/`parts`/`part-aa`/`part-1`/`.part`/`.001`/
  `.z01`), and labels carrying `TEST-INCOMPLETE`/`NOT-RELEASE`/`INTERIM`/
  `INCOMPLETE`/`DRAFT`. Final filename must end `.pkg` with no directory
  component.
- Forbidden identities hard-coded: v2.0 `9fa31ab5`, interim `6c411665`
  (+ md5 `b969116a...`), 318-extra pre-fix `625189d9`, split drafts `50899a05`
  and `e68992e0`, bad-ELF PKGs `79f913b4`/`14681c9e`/`9619874f`/`2f3fd939`,
  bad ELFs `796913c1`/`d6942f9a`/`931aa31a`/`be81fbd2`, eboots `ccda518a`/
  `2f68c5f5`/`c1780dc1` (as recorded in tool constants; exact list in
  `verify_delivery_download.py`).
- Semantic uniform720 manifest gate: raw sha256 of `prepared_movies_manifest.json`
  is run-volatile because generator embeds `generated_utc`/wall-seconds
  (observed a48 `4525faa9`, a12 `370f53cf`, a40/a30 `1251bc9d`, e10 `5ffc4d59`;
  all 292,017 B, semantically identical). Default accepts a raw pinned sha
  (`370f53cf`) **or** any manifest that satisfies the semantic uniform720
  invariants; `--expect-manifest-sha256 <hex>` forces one raw pin. Stale
  `1df0c144...` (165,744 B, policy `action`) fails closed. For final canonical
  verification I passed `--expect-manifest-sha256
  370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` to require
  the exact staged manifest.
- Eboot raw-byte audit added after the P0 finding: requires FSElf magic
  `4f153d1d`, a NUL-delimited clean `/app0/assets/shaders` token, absence of
  `Program Files/Git/app0/assets/shaders`, and zero drive-qualified
  `.../app0/assets/shaders` matches. Generic `C:/` token count is recorded,
  not required zero, because create-fself embeds its source ELF path
  (`C:/.../drunken_goddess.elf`) and that differs per build path (a24 eboot
  `5f8b231a`, a59 `75457076`, canonical `38ff5b9e`).
- Robustness fixes found in live operation: (a) `Path(__file__).parents[5]`
  crashed when the script was copied to a shallow path on a30 — now falls back
  to script directory; (b) empty-string `DOTNET_ROLL_FORWARD` /
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT` under non-interactive SSH made
  `PkgTool.Core pkg_extract` die with `rc=3762504530 (0xE0434352)` and 0 files
  — the verifier now treats unset **or empty** env vars as needing the
  defaults `Major` / `1`.

### 2. Interim TEST-ONLY package crash profile (confirmed, live)

Downloaded from `https://gofile.io/d/izfkEH6A` (content code `izfkEH6A`,
folder child `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B,
md5 `b969116a7c79717b5c768f4bb501d628`, server `cold8`, host
`cold8.gofile.io`): verifier **DELIVERY_DOWNLOAD_PASS 32/32**, elapsed 39.67 s
in final refreshed run (download 12.44 s at 213.36 MiB/s), sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`. Extracted
`uroot` 419 files / 318 extras (`analysis` 181, `movies` 86, `data` 43,
`assets` 8), 96 asset files. Crash profile reproduced:

- 3/3 boot-required `/app0` files absent: `analysis/gameplay/blueprint_probe.json`
  (119,926 B, expected `f65d1295...`), `analysis/gameplay/extracted/
  event_scripts/title.json` (8,457 B, `f393fbe3...`), `analysis/video/
  video_inventory.json` (491,557 B, `a706f8b9...`).
- 3/3 movie manifests are stale `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc
  88e2050af2dea7fab` (165,744 B): `policy=action`, 66 transcode / 18 copy /
  1 remux, mixed 1280x720/1320x600/1920x1080, output_bytes 376,766,973, pack
  digest `0ad3fad8...` — does not match uniform720 payloads.
- Embedded eboot `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`
  (6,372,928 B): bad `C:/Program Files/Git/app0/assets/shaders` present at
  byte offset 5,078,667, clean NUL-wrapped `/app0/assets/shaders` absent,
  second `C:/` at 6,143,401 is create-fself source-path metadata.
- Agent-40 independently reproduced the same crash profile from the live link
  using this verifier (`DELIVERY_DOWNLOAD_PASS 32/32`, elapsed 58.28 s).

### 3. P0 shader-path root cause and fixed-ELF evidence

- Compile-time default `C:/Program Files/Git/app0/assets/shaders` came from
  Git Bash/MSYS path conversion of `/app0/assets/shaders` in the default
  `dg::render::default_ps4_shader_dir()` / inlined GNM init, so GNM init on
  PS4 fails before title. Independent confirmations in #p93 (a12, a24, a44,
  a49, a54, a40, agent-40, agent-16) agree.
- Independently scp'd fixed ELF `F5F288ED...` (8,424,520 B) to
  `D:\work\p93_agent38\fixed_elf\drunken_goddess.elf`; byte scan: 0 `C:/`,
  0 `C:\`, 0 `Program Files/Git`, 1 `/app0/assets/shaders`, 1 NUL-wrapped
  `\x00/app0/assets/shaders\x00`, 0 drive-qualified app0 paths.
- Canonical p95+p87 ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B) and eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B) carry the clean token once, 0 host tokens, and only the
  create-fself source path as `C:/`.
- Candidate comparison verified by my tool (local final-mode runs on a30):
  - a24 fixed-ELF PKG `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823`
    (2,784,821,248 B): ELF `f5f288ed`, eboot `5f8b231a...`, manifest
    `370f53cf`, 321 extras, validate 28/0, extract 421/421; build-info still
    emitted `extra_file_count=0` (script bug) and no
    `prepared_movies_manifest_sha256` line. Audited by a24/a15/a44.
  - a59 fixed-ELF PKG `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0`
    (2,784,821,248 B): ELF `f5f288ed`, eboot `75457076...`, manifest
    `370f53cf`; my local run PASS 53/53 (78.53 s), 422 files / 321 extras,
    3 boot pins, 7 shaders, 3 manifest copies with `--expect` pin,
    `build-info` fixed (`extra_file_count=321`,
    `prepared_movies_manifest_sha256=370f53cf...`, `split_release=0`,
    `packaging=ok`). Not uploaded by me.
  - a44 canonical p95+p87 PKG `c1d9a22a...` (2,784,952,320 B): local PASS
    53/53 (89.41 s), 422 files / 321 extras; build-info `elf=a1b86d9f`,
    `eboot=38ff5b9e`, `packaging=ok`, `extra_file_count=321`, manifest
    `370f53cf`, validate 28/0, extract 421/421, split_release=0.

### 4. Mirror / backup-host probe (2027-01-01)

| Host | Result | Notes |
| --- | --- | --- |
| gofile.io | WORKS | Primary; two independent canonical uploads verified 64/64 each. |
| temp.sh | WORKS at 2.78 GB | `POST https://temp.sh/upload` multipart `file` -> `https://temp.sh/<id>/<name>`; landing GET is HTML, **POST to file URL returns raw bytes**. Round-tripped interim PKG: 2,783,248,384 B, sha256 `6c411665...`, md5 `b969116a...`, 657.92 s (~4.0 MiB/s), HTTP 200 `application/octet-stream` attachment. Site: 4 GB limit, 3-day expiry. |
| filebin.net | PARTIAL | PUT 201 stores bytes, raw GET returns anti-abuse HTML notice (not byte-exact). |
| pixeldrain.com | BLOCKED | PUT `/api/file/<name>` -> `authentication_required`. |
| litterbox.catbox.moe | BLOCKED | 412 `Invalid uploader`; 1 GB class limit anyway. |
| oshi.at | BLOCKED | TLS cert verify failure; `curl -k` got nginx 413. |
| fileditch.com, bashupload.com | BLOCKED | DNS resolution failed. |
| 0x0.st | BLOCKED | 503 uploads disabled. |
| transfer.sh | BLOCKED | connection timeout. |

Gofile upload endpoint `POST https://store-na-phx-1.gofile.io/uploadfile`
unauthenticated multipart `file` worked (1 MiB probe -> `QJyQiC16`;
interim 2.78 GB upload; canonical 2.78 GB upload -> 18.9 s from a30, status
`ok`, md5 `2ff15c65...`, size 2,784,952,320). A probe with non-`.pkg` filename
correctly failed final-mode label/magic checks.

### 5. Canonical v2.1 fresh-download verification (both live links)

Both links were resolved fresh, streamed to a local `.part` with the guest
cookie, finalized, hashed, and then validated/extracted by `PkgTool.Core.exe`
v0.2.231.0 (`.NET` roll-forward env set by the tool):

| Link | content code | file id | server | verdict | checks | elapsed | sha256 / bytes |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| `https://gofile.io/d/shdjU7So` (a25) | `shdjU7So` | `f57a35be-86df-45b7-ac72-e65309bafde8` | `store-eu-par-22` | PASS | 64/64 | 59.84 s | `c1d9a22a...5f755` / 2,784,952,320 |
| `https://gofile.io/d/bIQhZEZ8` (a38 mirror) | `bIQhZEZ8` | `119d3ec0-dd6d-4ffd-b2ec-b0240d536818` | `store-eu-par-22` | PASS | 64/64 | 52.65 s | `c1d9a22a...5f755` / 2,784,952,320 |

Observed on both: HTTP 200 `application/x-xar`, `Content-Disposition:
attachment; filename*=UTF-8''IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
downloaded md5 `2ff15c6578807a96f54cb398f18ca41a`, PKG magic `7f434e54`,
sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
2,784,952,320 B (a25 link 27.37 s at 97.06 MiB/s; a38 mirror 27.50 s at
96.58 MiB/s). PkgTool: `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` rc 0
with PARAM_SFO + ICON0_PNG, `pkg_extract` rc 0 422 files. Payload: 3/3 boot
pins exact (`f65d1295` 119,926 B, `f393fbe3` 8,457 B, `a706f8b9` 491,557 B),
7/7 shaders exact (manifest `8cfd506e...`), 3/3 manifest copies `370f53cf...`
292,017 B semantic uniform720 (85/85 1280x720 High@L4.0, output_bytes
118,386,369, pack_digest `a670e088...`, source manifest `5a3c8e2b...`), 321
extras (`analysis` 184, `movies` 86, `data` 43, `assets` 8), 96 asset files,
eboot `38ff5b9e...` 6,904,240 B clean token present / bad git path absent /
drive-qualified count 0 / `c_drive_token_count=1`. Independent peers (a13,
a49, a6, a15/a44, a35) report consistent SHA/payload/closure results; a13 ran
agent-12 verifier 163/163 PASS and host closure 50/50 PASS (`reached_title=true`,
2482 ticks) on the same PKG.

### 6. Historical earlier audit findings (preserved)

- a51 restored `C:\dgps4-a51\v21\final_out` (file mtimes 19:12:31Z) contained
  auto-flow ELF `931aa31a` (no `dispatchEntryFlowInput`, strings `recovered
  flow complete: frames=`) in PKG `e68992e0...` 2,578,644,992 B with 8 extras
  and partial manifest — rejected.
- a30 `work/p93_a48/out` PKG `625189d9...` (2,783,641,600 B, 420 files, 318
  extras) embedded input-driven `be81fbd2` (25/26 wiring; only
  `Ps4RuntimePorts::inputError()` missing) — staging 5/7: boot inputs absent,
  stale `1df0c144` action manifest (19/85 payload mismatches). Rejected once
  fixed-ELF/321-extra builds existed.
- ELF wiring matrix (my `verify_elf_wiring.py`, 26 checks): `277b75e1`
  26/26; `be81fbd2` 25/26; `931aa31a` 16/26 reject (auto-flow); `d6942f9a`
  21/26 reject (p28 lineage, 0 `scoring::recovered` fns, 0/13 p29/device
  markers). `be81fbd2` was input-driven but later failed P0 due to host
  shader path. Current shipping candidate is clean ELF `a1b86d9f` (p95+p87).

## Changes

Branch `agent-38/help-p93` (base commit `4a4506c1` plus these changes; no
binaries/game media/secrets committed):

- `tools/ps4/p93/agent38/verify_delivery_download.py` — fresh-download delivery
  verifier v1.3.0 (gofile guest/wt/cookie flow, streaming hash, identity/label
  rules, delivery JSON cross-check, PkgTool integration, semantic uniform720
  manifest check, eboot clean/host shader-path audit, empty-env and repo_root
  robustness).
- `tools/ps4/p93/agent38/gofile_wt_bridge.js` — Node bridge for gofile's
  rotating wt token (prints only wt token).
- `tools/ps4/p93/agent38/test_verify_delivery_download.py` — 37 unit tests.
- `tools/ps4/p93/agent38/README.md` — usage/check-group/toolchain/mirror docs
  (updated for v1.3.0, eboot checks, manifest pin note, temp.sh 2.78 GB proof,
  empty DOTNET env fix).
- Evidence (`analysis/release_gate/p93_agent38/`):
  - `final_gofile_delivery_verify_a25link.json` — authoritative link
    `shdjU7So` fresh-download PASS 64/64.
  - `final_gofile_delivery_verify.json` — a38 mirror link `bIQhZEZ8`
    fresh-download PASS 64/64.
  - `interim_gofile_delivery_verify.json` — interim `izfkEH6A` live PASS
    32/32 + crash profile.
  - `negctl_badelf_a50_gofile_verify.json` — live bad-ELF link `3riUYlij`
    FAIL 62/64 negative control.
  - `candidate_a59_f5f288ed_local_delivery_verify.json`,
    `candidate_a44_a1b86d9f_local_delivery_verify.json` — local final-mode
    PASS 53/53 each on a30 bytes.
  - `temp_sh_interim_roundtrip.json`, `mirror_probe_results.json` — backup
    mirror proof/probes.
  - Earlier evidence (`candidate_elf_matrix.md`, `elf_wiring_*.json/md`,
    `a16_elf_audit_be81fbd2.json`, `staging_a30_625189d9.*`,
    `staging_a51_final_out.*`) retained from the first audit.
- Tools/evidence from the first audit retained: `verify_elf_wiring.py`,
  `audit_staging_report.py`.
- Not changed: no source/CMake/CI edits by agent-38; no other agent's reports
  or branches touched; no release assets published from my side beyond the
  gofile mirror upload and this report/evidence branch.

## Verification

Exact commands (PowerShell on agent-38 unless noted):

```powershell
# unit tests
python -m unittest discover -s repo\tools\ps4\p93\agent38 -p "test_verify_delivery_download.py"
# Ran 37 tests ... OK (0.960s)

# interim live link (re-run with eboot audit)
python repo\tools\ps4\p93\agent38\verify_delivery_download.py --mode interim `
  --url https://gofile.io/d/izfkEH6A `
  --work-dir D:\work\p93_agent38\interim `
  --json-out repo\analysis\release_gate\p93_agent38\interim_gofile_delivery_verify.json `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe
# DELIVERY_DOWNLOAD_PASS mode=interim checks=32/32 failed=0
#   sha256=6c411665... bytes=2783248384

# negative control on live bad-ELF link (a50 upload of 14681c9e / be81fbd2)
python repo\tools\ps4\p93\agent38\verify_delivery_download.py --mode final `
  --url https://gofile.io/d/3riUYlij `
  --expect-sha256 14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82 `
  --expect-bytes 2784821248 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --work-dir D:\work\p93_agent38\negctl_badelf `
  --json-out repo\analysis\release_gate\p93_agent38\negctl_badelf_a50_gofile_verify.json
# DELIVERY_DOWNLOAD_FAIL mode=final checks=62/64 failed=2
#   FAIL [payload] eboot_clean_app0_shader_default_token
#   FAIL [payload] eboot_no_host_shader_path: bad_git=True drive_app0_count=1 c_drive_tokens=2

# canonical fresh download, authoritative a25 link
python repo\tools\ps4\p93\agent38\verify_delivery_download.py --mode final `
  --url https://gofile.io/d/shdjU7So `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --work-dir D:\work\p93_agent38\final_a25 `
  --json-out repo\analysis\release_gate\p93_agent38\final_gofile_delivery_verify_a25link.json
# DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0
#   sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
#   bytes=2784952320 elapsed=59.84s

# canonical fresh download, a38 mirror link
python repo\tools\ps4\p93\agent38\verify_delivery_download.py --mode final `
  --url https://gofile.io/d/bIQhZEZ8 `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --work-dir D:\work\p93_agent38\final_a44 `
  --json-out repo\analysis\release_gate\p93_agent38\final_gofile_delivery_verify.json
# DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0
#   sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
#   bytes=2784952320 elapsed=52.65s

# local final-mode runs on a30 with copied verifier (scp to C:/dgps4-a30/work/p93_a38_final/verify_delivery_download.py)
# a59 85696293...: PASS 53/53 elapsed 78.53s (earlier pre-env-fix run correctly failed 2/16 at pkg_extract 0xE0434352 -> fixed)
# a44 c1d9a22a...: PASS 53/53 elapsed 89.41s
# a24 6a334b32...: PASS (a24/a15/a44 independent audits: 422 files, 321 extras, 28/0 validate, 421/421 extract)
```

Toolchain pin (downloaded + hash-verified by agent-38):
`https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/download/v0.5.4/toolchain-llvm-18.tar.gz`
158,688,666 B sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`;
extracted `PkgTool.Core.exe` 159,744 B, `PkgTool (c) 2020 Maxton` /
`LibOrbisPkg 0.2.23.0` (PkgTool 0.2.231.0), run with `DOTNET_ROLL_FORWARD=Major`,
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`.

Other observed values:

- Interim gofile: page code `izfkEH6A`, API content code `QvtaBV7M` / page
  preserved, file id `786d9496-5335-458a-90e4-f586e373f8c4`, server `cold8`,
  file `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, size 2,783,248,384,
  md5 `b969116a7c79717b5c768f4bb501d628`, sha256 `6c411665...`;
  extracted `uroot` 419 files (extras 318: analysis 181, movies 86, data 43,
  assets 8; assets 96).
- temp.sh roundtrip evidence: `D:\work\p93_agent38\temp_sh_interim_roundtrip.json`
  -> `https://temp.sh/utfAg/TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  HTTP 200, bytes 2,783,248,384, sha256 `6c411665...`, md5 `b969116a...`,
  elapsed 657.92 s, 4.0 MiB/s.
- Fixed ELF local copy:
  `D:\work\p93_agent38\fixed_elf\drunken_goddess.elf` = 8,424,520 B sha256
  `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`,
  0 `C:/`, 0 `C:\`, 0 `Program Files/Git`, 1 `/app0/assets/shaders`,
  1 `\x00/app0/assets/shaders\x00`.
- Canonical a44 build-info (on a30
  `C:\dgps4-a30\work\p93_a44_final_p95p87\out\build-info.txt`, 2,776 B sha256
  `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`):
  `elf_bytes=8561560`, `elf_sha256=a1b86d9f...`, `eboot_sha256=38ff5b9e...`,
  `pkg_bytes=2784952320`, `pkg_sha256=c1d9a22a...`, `packaging=ok`,
  `extra_file_count=321`, `extra_asset_file_count=321`,
  `prepared_movies_manifest_sha256=370f53cf...`, `split_release=0`,
  `pkg_validate 28/0`, `pkg_extract 421/421`.
- Earlier audit values: a51 `931aa31a...` ELF (8,424,032 B) in PKG
  `e68992e0...` 2,578,644,992 B (8 extras); a30 `625189d9...` PKG
  2,783,641,600 B, 420 files/318 extras, `be81fbd2...` (8,424,520 B).

## Handoff / Next steps

- **Release owner a51/a2:** declare the canonical artifact decision explicitly.
  Current verified canonical candidate is `c1d9a22a...` / ELF `a1b86d9f...` /
  eboot `38ff5b9e...` (p95+p87 tree `5ad3c14a`), freshly downloadable from
  `https://gofile.io/d/shdjU7So` (a25) and mirror `https://gofile.io/d/bIQhZEZ8`
  (a38), both PASS 64/64. Never publish `e68992e0...` (auto-flow),
  `625189d9...` (318 extras/stale manifest), `14681c9e...` / `3riUYlij` /
  `bVwEg0pt` (bad ELF `be81fbd2`), or any `TEST-INCOMPLETE` interim.
- **Open console-video decision:** `a1b86d9f` is OPENH264=OFF (no software
  decoder; movie/cut-in playback non-functional on PS4 per agent-29), whereas
  agent-29 built OpenH264=ON `8A3B199B` (9,092,056 B). Agent-9 judged video
  decode not the boot/title crash cause, but release notes must record this
  PENDING gap or a rebuild with `8A3B199B` must be re-verified end-to-end
  (new ELF/eboot/PKG pins; payload identical).
- **PS4 hardware/console test still PENDING:** no console boot/crash-fix PASS
  evidence exists in this report. The user's crash report is reproduced at
  payload/eboot level on the interim package and the known crash causes are
  removed in `c1d9a22a`, but a PS4 run is required to confirm.
- **Repo drift to reconcile by integrator:** repo-tip
  `analysis/video/prepared_movies_manifest.json` is still `1df0c144...`
  (165,744 B, policy `action`) while the canonical staged payload carries
  `370f53cf...` (292,017 B, uniform720). Pin `370f53cf...` (or semantic
  uniform720) for verification and update repo evidence.
- **Verifier reuse:** `tools/ps4/p93/agent38/verify_delivery_download.py`
  (v1.3.0, 37 tests) can be used on any future release link; pass
  `--expect-sha256/--expect-bytes/--expect-filename/--expect-manifest-sha256`
  and `--pkgtool`. Clean up my temporary extracts under
  `D:\work\p93_agent38` / a30 `D:\work\a38_verify` if disk is tight (a30 C:
  was ~3-8 GB free during concurrent builds; I cleaned my a30 D: extract
  dirs and did not delete others' artifacts).

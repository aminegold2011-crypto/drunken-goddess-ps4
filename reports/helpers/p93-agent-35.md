# p93 — agent-35 independent verification of canonical v2.1 PKG (c1d9a22a / ELF a1b86d9f)

## Summary

Independently verified the canonical fixed-ELF single-file Drunken Goddess Reflux
PS4 package (a44 p95+p87 build on a30) from bytes on my own RDP (`a35`), without
trusting the build report. I fresh-downloaded the public Gofile official link
(`https://gofile.io/d/mIkbc6ge`) and agent-25's mirror (`https://gofile.io/d/shdjU7So`),
ran my own copy of OpenOrbis `PkgTool.Core` v0.2.231.0 (`pkg_validate`,
`pkg_listentries`, `pkg_extract`, `pkg_extractentry`), and ran a new independent
79-check verifier over the extracted uroot, ELF, eboot, SFO, icon and manifest
bytes.

Result: **79/79 checks PASS**, PkgTool `pkg_validate` **28 `[OK]` / 0 FAIL**,
`pkg_extract` rc 0 (**422 files / 2,762,823,233 B**), fresh-download delivery
**18/18 PASS** on both links. This report covers package bytes
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B) and ELF
`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
(8,561,560 B) only — not a PS4 hardware console boot pass.

## Findings

### 1. Canonical package identity and delivery

- Official link `https://gofile.io/d/mIkbc6ge`: freshly downloaded on `a35` with
  agent-38's `verify_delivery_download.py` v1.3.0 (`--mode final`), **18/18 PASS**,
  `DELIVERY_DOWNLOAD_PASS`, 24.68 s; downloaded sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, bytes
  2,784,952,320, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`,
  filename `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (no TEST/INTERIM/split
  markers, single file in folder).
- Mirror `https://gofile.io/d/shdjU7So`: independently fresh-downloaded on `a35`,
  **18/18 PASS**, 24.34 s, identical sha256/bytes/md5. (Agent-38 had also
  reported the same bytes from `bIQhZEZ8`.)
- A transient Windows `WinError 32` rename lock occurred after the first
  official-link download had already completed to `.part` (bytes hashed
  `c1d9a22a…`); a clean rerun completed with 18/18 PASS and the final `.pkg` file.
- Withdrawn/rejected artifacts I audited or cross-checked: `be81fbd2` /
  `a13` (`14681c9e`, Gofile `3riUYlij` — bad ELF, embedded host shader path
  `C:/Program Files/Git/app0/assets/shaders`) and interim TEST-only
  `6c411665` (`d6942f9a`, missing 3 boot files and host-mangled shader path) must
  not ship. Old `ef7` / `F5F288ED` is stale source with a synthetic 100-coin hook
  and no p87 merge, so it is not canonical.

### 2. Local PkgTool validation and extraction (`a35`, own extraction)

Tool copy: `PkgTool.Core.dll` sha256 `e1dae3e616e28d1f3b8845a78c1e48e5d2e8a6a1244ae6274f8a64fc9e818d58`
(OpenOrbis `LibOrbisPkg`/PkgTool 0.2.231.0, .NET 11.0.101, Python 3.12.10,
Node v22.24.0). Logs saved in `reports/evidence/p93/agent35/`.

- `pkg_validate`: exit 0, **28 `[OK]` / 0 FAIL** (hash/signature checks incl.
  PFS/body/SC/header digests and debug RIF signature).
- `pkg_listentries`: exit 0, **14 entries**, including `PARAM_SFO` at `0x2CF70`
  (size `0x434` = 1,076 B), `ICON0_PNG` at `0x2F3B0` (size `0x954D` = 38,221 B),
  `DIGESTS`, `ENTRY_KEYS`, `IMAGE_KEY`, `GENERAL_DIGESTS`, `METAS`, `ENTRY_NAMES`,
  `LICENSE_DAT`, `LICENSE_INFO`, `PSRESERVED_DAT`, `PLAYGO_CHUNK_DAT`,
  `PLAYGO_CHUNK_SHA`, `PLAYGO_MANIFEST_XML`.
- `pkg_extract`: exit 0 in 13.2 s; uroot **422 files / 2,762,823,233 B**:
  `analysis` 184, `assets` 104, `movies` 86, `data` 43, `sce_module` 2,
  `sce_sys` 2, `eboot.bin` 1.
  - 421 PFS-staged files (all except the two PKG-header entries `param.sfo` and
    `icon0.png`) match `package-report.json` path/sha256/bytes exactly (0 mismatches);
    the 422nd is the extracted `sce_sys/keystone` (96 B, sha256 `d09eb8ab…`).
  - 321 extra+shader paths present (314 extra + 7 shaders); 3 boot pins present;
    `assets/packs` 10 packs present.

### 3. ELF and fSELF eboot audit

- Standalone ELF `drunken_goddess.elf`: sha256 `a1b86d9f…`, 8,561,560 B, ELF64
  x86-64; **0** occurrences of `C:/`, `C:\`, `D:/`, `Program Files`, `Users\`,
  `dgps4-a`; **exactly 1** NUL-wrapped `/app0/assets/shaders`; contains p87
  symbols `p87_agent43` (42 refs) and `refresh_recovered_level_state` (1 ref).
- `drunken_goddess.eboot.bin` (also `uroot/eboot.bin`, byte-identical): sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`,
  6,904,240 B, fSELF magic `4f153d1d`, SELF `file_len` 6,904,240, 8 entries.
  - Embedded ELF header at `0x120` differs from standalone only in EI_OSABI
    `0x00 → 0x09` (PS4/FreeBSD) and `e_type` `0x0003 → 0xFE10`; `e_entry` is
    `0xb9b98` in both.
  - SELF data entry 1 at `0x3940`, length `0x634000`, is **byte-exact**
    `ELF[0x4000:0x638000]` (sha256 `54bcec59…`).
  - SELF data entry 3 at `0x637a60`, length `0x24000`, is **byte-exact**
    `ELF[0x638000:0x65c000]` (sha256 `5cbbcd56…`).
  - Token scan: 0 `C:/Program`, 0 `Program Files`, 1 NUL-wrapped
    `/app0/assets/shaders`; the single `C:/` is create-fself input-path metadata
    at `0x65c1a9`: `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
    (not a runtime shader path).

### 4. Payload, boot closure, manifests and shaders (all independently recomputed)

- **3/3 boot pins** exact: `analysis/gameplay/blueprint_probe.json` `f65d1295…`
  (119,926 B; contains `Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`),
  `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3…` (8,457 B,
  valid JSON), `analysis/video/video_inventory.json` `a706f8b9…` (491,557 B).
- **Prepared movies**: 3 copies (`assets/`, `analysis/video/`, `movies/`) all
  sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  292,017 B, byte-identical; schema `dgps4.prepared-movies.v1`, policy
  `uniform720`, 85/85 videos index 0..84, all outputs 1280x720 High@L4.0 h264,
  `output_bytes` 118,386,369, summary 85 passed / 0 failed; independently
  recomputed `pack_digest_sha256` `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`
  using the manifest's documented ASCII line recipe; `source_manifest.sha256`
  `5a3c8e2b…`.
- **170 movie copies** (`movies/movie_00..84.mp4` and
  `assets/video/movie_00..84.mp4`) match manifest sha256/bytes; both sets total
  118,386,369 B.
- **Asset bundle manifest** `assets/manifest.json` sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`,
  1,131,680 B, schema `dg.asset-manifest/1`, build_id `game-bundle-v2`,
  **10 packs / 2,681 entries / 2,444,803,422 pack bytes**; all 10 pack files match
  manifest sha256+bytes. All **182** packaged `.json` files parse as UTF-8 JSON.
- **7 shaders** pins exact (`clear.frag.sb` `be391a2b…` 240 B; `dg_2d.frag.sb`
  `411de9fa…` 340 B; `dg_2d.vert.sb` `7a93aa8f…` 228 B; `dg_scene3d.frag.sb`
  `3bde9545…` 384 B; `dg_scene3d.vert.sb` `78423400…` 308 B; `tri_static.frag.sb`
  `a85b5ac8…` 248 B; `tri_static.vert.sb` `dbc2c7f4…` 304 B). Repo
  `scripts/ps4/opengnm/validate_sb.py --target base` validates 7/7 and regenerates
  a 3,059 B manifest sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- **PARAM_SFO / icon**: raw PKG header entry extracted via `pkg_extractentry` is
  1,076 B (`f2d9feb3…`); parsed fields: TITLE `Drunken Goddess Reflux`,
  TITLE_ID `DGOD00001`, CONTENT_ID `IV0000-DGOD00001_00-DRUNKENGODDESS00`,
  APP_VER/VERSION `1.00`, CATEGORY `gd`, APP_TYPE `01000000`, no
  TEST/INCOMPLETE/INTERIM/NOT-RELEASE anywhere, clean. Pre-package staging SFO
  (504 B, sha256 `f8b6ad25…`) has the same 10 fields; PkgTool's header SFO adds
  `PUBTOOLINFO` (`c_date=20270101,img0_l0_size=2656,…`) and `PUBTOOLVER`
  `00008902`. `ICON0_PNG` 38,221 B sha256 `594aa72c…` with PNG magic.
- **build-info / package-report cross-check**: build-info elf `a1b86d9f`,
  pkg `c1d9a22a` / 2,784,952,320 B, `split_release=0`, `packaging=ok`,
  `extra_file_count=321`, manifest `370f53cf`, `pkg_validate 28/0`,
  `pkg_extract 421/421`; report status `ok`. The 421/421 report count refers to
  the 421 PFS-staged files; PkgTool additionally extracts `sce_sys/keystone`,
  giving the observed 422 uroot files.

### 5. Source-tree and candidate-ELF audit on `a35`

- Host-built `dg_gameplay_session_trace` from clean archives of both source trees:
  `ef7` and `a900566a` both produce **563 lines**. Only **3 lines differ**:
  - `ef7`: `359|20|victory_coin|BustBartender|base=100 coins=200 resolved=true unresolved=U08`
    vs `a900`: `base=0 coins=0 resolved=true unresolved=`
  - `ef7`: `add_coin|BustBartender|amount=200 coin=0->200` vs `a900`: `amount=0 coin=0->0`
  - trace hash `18ab32864d7c9869` vs `f142f4eacaa64e57`.
  Thus the synthetic 100-coin victory hook is gone in `a900566a`, and the p87
  merge (`5ad3c14a` / `a1b86d9f`) adds the recovered level-state symbols; `a1b86d9f`
  is the only candidate with `p87_agent43` (42 refs) and
  `refresh_recovered_level_state`.
- Candidate ELF byte audit: `F5F288ED` (ef7) 8,424,520 B, `950c7ed0` (p95 tip
  `a900566a`) 8,539,832 B, `a1b86d9f` (p95+p87 `5ad3c14a`) 8,561,560 B — all
  three have 0 host tokens and 1 NUL-wrapped `/app0/assets/shaders`; only
  `a1b86d9f` carries the p87 symbols.

### 6. Honest limits / open items (not verified as closed by this report)

- **No physical PS4 console boot test on `a35`.** Console crash fix confirmation
  remains pending on hardware. Peer host boot-slice evidence (agent-25/37/46) on
  the same extracted uroot reports `ok=true reached_title=true final_phase=title
  ticks=2482 trace_hash=f476557f2ade1144 assets 12/12`, but that is host evidence,
  not a console pass.
- **No original-game cache on `a35`.** Original-exe/cooked-data comparisons
  (e.g. agent-17's 27/27 original checks, agent-49 movie checks) were done by
  peers, not repeated here; my evidence is byte-level package verification
  against pinned expectations plus the host trace/source delta above.
- **OPENH264 is OFF in `a1b86d9f`** (peer reports: 0 `WelsCreateDecoder`,
  0 `ps4-openh264-software-decode`, 1 null decode hook factory). Per peer review
  this is not the boot/title crash cause, but PS4 movie/cut-in playback is
  non-functional. Owner decision pending (ship with note vs rebuild with
  `DG_VIDEO_ENABLE_OPENH264=ON`).
- **p16 gameplay delta is not in `a1b86d9f`**: agent-19 built candidate ELF
  `9f39fd06…` from `5ad3c14a + b713d4ef` (p16 search rules) and reports
  1284/1284 parity vs 5 mismatches on `a1b86d9f`; if the owner adopts a rebuilt
  PKG with that ELF (and/or OpenH264 ON), it must be re-verified; this report
  does not cover any successor bytes.
- Peer-reported repo/source loose ends: stale `analysis/video/prepared_movies_manifest.json`
  in main (`1df0c144`, 165,744 B) vs shipped `370f53cf`; stale
  `data/gameplay/*.json` source pins; session never advancing
  `game_level_index` / paying `FamRuleChangeCost`. Treat these as owner follow-ups,
  not package byte failures.
- Transient Windows file lock on the first official-link download rename (not a
  package defect) required one clean rerun; final official-link verification is
  18/18 PASS.

## Changes

Added on branch `agent-35/help-p93` (no production/game binary changes):

- `tools/ps4/p93/agent35/verify_canonical_pkg_agent35.py` — independent 79-check
  verifier (ELF/eboot/PKG/uroot/payload/SFO/icon/manifest/build-info/report).
- `reports/evidence/p93/agent35/` —
  `canonical_a44_verify_agent35.json` (full check results + artifact hashes),
  `verify_stdout.txt`, `pkg_validate_log.txt`, `pkg_listentries_log.txt`,
  `build-info.txt`, `param_staging_504_sfo.json`, `shader-manifest-regen.json`,
  `source_and_elf_audit_agent35.json`,
  `fresh_download_official_mIkbc6ge_delivery.json`,
  `fresh_download_shdjU7So_delivery.json`, `SHA256SUMS.txt`.
- `reports/helpers/p93-agent-35.md` (this report).

## Verification

All commands were run on `C:\dgps4-a35` on 2027-01-01 UTC. Evidence hashes are
pinned in `reports/evidence/p93/agent35/SHA256SUMS.txt`.

```powershell
# Fresh-download official link (agent-38 verifier v1.3.0 + bridge, own a35)
python C:\dgps4-a35\work\p93_a35\verify_delivery_download_a38.py --mode final `
  --url https://gofile.io/d/mIkbc6ge `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --work-dir C:\dgps4-a35\work\p93_a35\gofile_dl_official_a35 `
  --json-out C:\dgps4-a35\work\p93_a35\gofile_dl_official_a35\delivery_verify.json `
  --no-pkgtool --no-payload-pins
# -> DELIVERY_DOWNLOAD_PASS mode=final checks=18/18 failed=0 sha256=c1d9a22a... bytes=2784952320 elapsed=24.68s

# Local PkgTool on the downloaded bytes (14 entries listed; 28 OK/0 FAIL; extract rc0)
dotnet PkgTool.Core.dll pkg_validate  C:\dgps4-a35\work\p93_a35\gofile_dl_official_a35\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
dotnet PkgTool.Core.dll pkg_listentries C:\dgps4-a35\work\p93_a35\gofile_dl_official_a35\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
dotnet PkgTool.Core.dll pkg_extract C:\dgps4-a35\work\p93_a35\gofile_dl_official_a35\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg C:\dgps4-a35\work\p93_a35\final_a44\extract_a35
dotnet PkgTool.Core.dll pkg_extractentry ... 9 ...\a35_verify\param.sfo
dotnet PkgTool.Core.dll pkg_extractentry ... 13 ...\a35_verify\icon0.png

# Independent 79-check verifier
python tools\ps4\p93\agent35\verify_canonical_pkg_agent35.py `
  --pkg ...\gofile_dl_official_a35\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --elf ...\final_a44\drunken_goddess.elf --eboot ...\final_a44\drunken_goddess.eboot.bin `
  --uroot ...\final_a44\extract_a35\uroot --report-json ...\final_a44\package-report.json `
  --build-info ...\final_a44\build-info.txt --sfo ...\a35_verify\param.sfo `
  --sfo-staging ...\a35_verify\param_staging_504.sfo --icon0 ...\a35_verify\icon0.png `
  --validate-log ...\a35_verify\pkg_validate.log --listentries-log ...\a35_verify\pkg_listentries.log `
  --validate-sb-py ...\validate_sb.py --work-dir ...\a35_verify `
  --out ...\a35_verify\canonical_a44_verify_agent35.json
# -> SUMMARY passed=79 failed=0 total=79 (exit 0)
```

Key observed outputs: `pkg_validate` 28 `[OK]` / 0 FAIL; `pkg_listentries`
14 entries; `pkg_extract` exit 0, 422 files / 2,762,823,233 B; uroot
421/421 staged files match report; 321 extras; 3/3 boot pins; 3x manifest
`370f53cf` / 292,017 B / recomputed `a670e088`; 170 movie copies match;
10 packs + `assets/manifest.json` `e74af7a2`; 182 JSON parse; 7/7 shaders and
manifest `8cfd506e`; ELF clean; eboot segments byte-exact; SFO/icon clean;
build-info/report cross-checks pass. Initially flagged and corrected in the
verifier: eboot embedded-header differences are EI_OSABI plus e_type (not
e_type alone), and PARAM_SFO/ICON0_PNG are PKG header entries rather than PFS
uroot files (raw PKG SFO is PkgTool-padded 1,076 B vs 504 B staging SFO; both
parse to the same 10 base fields, with `PUBTOOLINFO`/`PUBTOOLVER` added by
PkgTool). No unresolved FAIL remains.

## Handoff / Next steps

- If the owner keeps this canonical pair, ship only `c1d9a22a…` / `a1b86d9f…`
  (official link `https://gofile.io/d/mIkbc6ge`), with the OPENH264=OFF video
  limitation and p16 GAP-2 documented honestly; never ship `3riUYlij` /
  `14681c9e` (`be81fbd2`) or interim `6c411665` (`d6942f9a`).
- If the owner adopts the a19 p16 ELF `9f39fd06…` and/or an OPENH264=ON rebuild,
  rebuild and re-upload the single-file PKG, then rerun
  `tools/ps4/p93/agent35/verify_canonical_pkg_agent35.py` with updated PKG/ELF/
  eboot pins and fresh-download the new link (current pins intentionally reject
  different artifacts).
- Physical PS4 console boot/crash verification remains the release gate outside
  `a35`; pair it with the owner's final delivery decision.

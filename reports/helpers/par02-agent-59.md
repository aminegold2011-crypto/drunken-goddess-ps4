# par02 agent-59 — P02-D Shader/ELF embedding consistency (independent verification)

## Summary

Row **P02-D** of `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`:
"extract the candidate PKG and verify embedded ELF + 7 shader blobs
(8cfd506e / current) match declared source pins; negative control must reject
stale ELF/shaders."

**Verdict: PASS (host-side PKG extraction + embedding/pin chain), with 4
provenance mismatches/caveats flagged below (M1–M4).** The single-file candidate
PKG `c1d9a22a…` was freshly extracted with OpenOrbis PkgTool 0.2.231.0; its
`eboot.bin` (`38ff5b9e…`, 6,904,240 B, fSELF magic `4f153d1d`) is reproduced
byte-for-byte by OpenOrbis `create-fself.exe` from the pinned linker ELF
`a1b86d9f…` (8,561,560 B) via intermediate OELF `8314eaea…` (8,797,320 B), and
all 7 GNM shader `.sb` blobs match the 7-entry manifest and the p93
`package-report.json` `staging.extras` pins. The declared manifest hash pin
`8cfd506e…` is the Windows CRLF serialization of the manifest; the committed git
blob is the LF serialization `456d857f…` with byte-identical content (M1).
8/8 negative controls were rejected (3 stale ELFs with their regenerated
OELF/eboot, 4 shader tamper/substitution/missing cases, 1 tampered manifest).

This session independently re-did the row because the owner split P02-D across
two agents (`a29+a59`): fresh extraction, a committed fail-closed verifier
(`tools/ps4/par02/verify_p02d_embed.py`), 421/421 staged-file re-hash, manifest
regeneration, byte-exact `create-fself` reproduction from the pinned ELF, fSELF
segment parsing, and 8 negative controls. It corroborates agent-29's separate
P02-D PASS (`reports/helpers/par02-agent-29.md`, 51/51 checks) on the same pins;
nothing below is copied from that report.

Scope honesty: the original game (`C:\dgps4-cache\original`, 108 files) is the
Windows UE5.8 shipping build which ships **no** PS4 ELF/fSELF or GNM `.sb`
blobs (0 files with those extensions), so P02-D is a port-PKG ↔ declared-source-pin
consistency audit, not a behavioral/visual parity claim. PS4 console runtime
testing is out of scope for this row and was not performed (console PENDING).

## Findings

### 1. Pinned inputs and declared sources

| item | value |
|---|---|
| Candidate PKG | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (identical at `work\p95_a59\p30_stage\…` and `work\p93\dl\a44_canonical.pkg`) |
| Linker ELF | 8,561,560 B, sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| OELF | 8,797,320 B, sha256 `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| eboot.bin (fSELF) | 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, magic `4f153d1d` |
| Shader manifest pin (declared) | sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (3,059 B, CRLF) |
| Shader manifest git blob | sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073` (2,954 B, LF) |
| Source commit / build tree | `5ad3c14af19980e608cbaf7f840f82773c52d967` (`C:/dgps4-a30/work/p93_a44_final_p95p87/tree`) |
| Verification refs | `origin/agent-51/p93` @ `d8d0a25f634d0058f6997891dc3a73ffde1f6945` (release tag `35e15def`), `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`, `origin/main` base `eb38eb2d671d5b76367386ca4295f88bed61cb78` |

Declared-pin files read from git refs (`git -C repo show`) into
`work\par02_a59\inputs\` (and committed inputs copy):

- p93 @ d8d0a25f: `package-report.json` 272,190 B sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`
  (`app.elf.sha256=a1b86d9f…`, `app.elf.bytes=8561560`, `app.eboot.sha256=38ff5b9e…`,
  `app.eboot.bytes=6904240`, `app.fself="created-from-elf"`, `app.oelf=null`;
  `staging.extras` has 7 `kind=shader` entries matching the manifest);
  `build-info.txt` 2,776 B `2f973fc0…`; `final_delivery.json` 2,331 B
  `4bdaa760…` (`embedded_elf_sha256=a1b86d9f…`, `shader_manifest_sha256=8cfd506e…`);
  `release_metadata/SHA256SUMS.txt` 646 B `ff70bcb4…`;
  `verify_p30_release_v21_artifact.json` 37,201 B `624cb67f…`.
- p95 @ 2c594d42: `reports/evidence/p92/shader-manifest.json` 2,954 B
  `456d857f…` (committed as `reports/evidence/par02/agent59/inputs/shader-manifest.json`);
  `scripts/ps4/opengnm/validate_sb.py` 10,593 B
  `7ebb240104cd99f3bb412f2d5a0025042bafe485f2622ad7b7af06458c9a7b15`
  (identical to `origin/main`).

### 2. Fresh PKG extraction and staging audit

Toolchain: `PkgTool (c) 2020 Maxton / LibOrbisPkg 0.2.231.0 / PkgTool version 0.2.231.0`,
run with `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`,
`OO_PS4_TOOLCHAIN=work\p93\openorbis\OpenOrbis\PS4Toolchain`.

- `pkg_validate`: rc 0, **28 `[OK]`, 0 `[FAIL]`** (hash, entry limit, PKG header
  digest/signature, debug RIF signature; 3.157 s).
- `pkg_listentries`: rc 0, **14 PKG entries**, includes `PARAM_SFO` and `ICON0_PNG`.
- `pkg_extract`: rc 0, **422 files** under `uroot/` (31.406 s on the recorded
  full rerun; a prior identical manual run took 14.4 s).
- Extracted `eboot.bin`: 6,904,240 B, sha256 `38ff5b9e…`, magic `4f153d1d`.
- Staging-pin audit (`package-report.json` `staging.files`, 423 entries):
  **421/421 common files match size + sha256, 0 mismatches**.
  - Declared-but-not-extracted: `sce_sys/icon0.png`, `sce_sys/param.sfo` — both
    are PKG header entries (`ICON0_PNG`, `PARAM_SFO`) not files in `uroot/`.
    Side probe via `pkg_extractentry`: `ICON0_PNG` = 38,221 B sha256
    `594aa72c…` matches the staging pin; `PARAM_SFO` = 1,076 B sha256
    `f2d9feb3…` does **not** byte-match the 504 B generated-SFO staging pin
    `f8b6ad25…` (PSF writer re-serialization: entry contains `DGOD00001` /
    `1.00` tail fields). We do not claim a byte match for the SFO header entry.
  - Extracted-but-not-declared: `sce_sys/keystone` only.

### 3. Embedded eboot ↔ OELF ↔ ELF chain (byte-exact reproduction)

- ELF token scan: `C:/Program Files/Git` count **0**; `/app0/assets/shaders`
  count **1** (NUL-terminated 1) at file offset **5,527,989**, context
  `BC7 | /app0/assets/shaders | ps4 gnm device resi`.
- `create-fself.exe -in "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf" -out exact.oelf -eboot exact.eboot.bin`
  with the pinned ELF copied to that canonical staging path: rc 0 → OELF
  `8314eaea…` 8,797,320 B and eboot `38ff5b9e…` 6,904,240 B, **byte-identical to
  the extracted PKG `eboot.bin`**. `create-fself` embeds the `-in` argument
  verbatim in the fSELF `PT_SCE_COMMENT`; using a backslash-form argument
  (`C:\dgps4-a30\…`) produced different outputs (oelf `9cc86277…`, eboot
  `fb0a4c2c…`), so the forward-slash canonical path string is part of the
  reproduced bytes.
- fSELF parse of reproduced eboot: magic `4f153d1d`, 8 entries, `file_size`
  0x6959b0 = 6,904,240; embedded ELF header at `0x120` (288) equals
  `OELF[:0x240]`; exinfo at `0x360` (864) has digest at `0x380..0x3a0` equal to
  `sha256(OELF)` = `8314eaea…`; embedded header fields equal the linker ELF:
  `e_entry=760728`, `e_phoff=64`, `e_shoff=8525592`, `e_phnum=9`, `e_shnum=562`.
- Segment coverage (fSELF data entries vs OELF phdrs):

| fSELF entry | fSELF offset | size | OELF phdr | OELF offset | equals OELF | vs candidate ELF |
|---|---|---|---|---|---|---|
| 1 | 0x3940 (14,656) | 0x634000 (6,504,448) | 0 | 0x4000 | exact | exact `ELF[0x4000:0x638000]` |
| 3 | 0x637a60 (6,519,392) | 0x24000 (147,456) | 1 | 0x638000 | exact | exact `ELF[0x638000:0x65c000]` |
| 5 | 0x65ba80 (6,666,880) | 0x458 (1,112) | 2 | 0x65c000 | exact | 4-byte diff at slice `0x10..0x13`: `01 81 50 04` → `51 00 00 01` (create-fself `.data.sce_process_param` patch) |
| 7 | 0x65c0c0 (6,668,480) | 0x398f0 (235,760) | 8 | 0x82a398 (8,561,560) | exact | appended SCE metadata tail beyond ELF length |

### 4. Shader blobs (7/7) and manifest

All 7 extracted `assets/shaders/*.sb` match manifest fields, p93
`staging.extras` (7 shader entries) and `validate_sb.py` structural/GNM/PS4
CRC32 checks (rc 0, 7 OK lines; 0.063 s):

| file | bytes | sha256 | crc32 |
|---|---|---|---|
| clear.frag.sb | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | 0xeb175efc |
| dg_2d.frag.sb | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | 0x1fd77411 |
| dg_2d.vert.sb | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | 0xe5383e57 |
| dg_scene3d.frag.sb | 384 | `3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb` | 0x169ca031 |
| dg_scene3d.vert.sb | 308 | `7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3` | 0x6fd7c30e |
| tri_static.frag.sb | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | 0x05ed0bb7 |
| tri_static.vert.sb | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | 0x95bb75e0 |

- Manifest regeneration: `validate_sb.py --sb-dir extract\uroot\assets\shaders --manifest regen_shader_manifest.json`
  on Windows produces 3,059 B CRLF sha256 `8cfd506e…` = declared pin; its
  LF-normalised bytes are 2,954 B sha256 `456d857f…` = committed git blob.
  Raw committed blob sha256 (`456d857f…`) is **not** `8cfd506e…`; the pin
  convention is CRLF-normalised (both hashes verified; content identical
  ignoring line endings).
- Validator gap: `validate_sb.py` `REQUIRED_SHADERS` lists only 5 shaders.
  It returns rc 0 for (a) a valid-but-wrong swap `dg_scene3d.frag.sb ← tri_static.frag.sb`
  and (b) a missing `dg_scene3d.frag.sb` (6 OK lines). The manifest 7-name
  per-file pin rejects both; exact 7-file coverage is enforced by the verifier.

### 5. Negative controls (8/8 rejected, exit re-check expected)

| control | mutation | result |
|---|---|---|
| stale ELF `be81fbd2…` (8,424,520 B, mangled host-path token 1) | regenerate fSELF from stale ELF | pin rejected; derived OELF `dea66b7b…`, eboot `103a20ad…` ≠ `38ff5b9e…` |
| stale ELF `d6942f9a…` (7,950,664 B, mangled token 1) | regenerate fSELF | pin rejected; derived OELF `c67af17f…`, eboot `dfe20412…` ≠ pin |
| stale ELF `f5f288ed…` (8,424,520 B, mangled 0, shader literal 1) | regenerate fSELF | pin rejected (hash/size mismatch); derived OELF `f95106b7…`, eboot `da88e682…` ≠ pin |
| tamper `clear.frag.sb` byte[120] `0x00→0xff` | 1-byte flip in GCN code | manifest sha mismatch (`8b1ad1ce…`); `validate_sb` rc 1: `FAIL clear.frag.sb: PS4 CRC32 mismatch (stored 0xeb175efc, computed 0xff68cae0)` |
| swap `dg_scene3d.frag.sb ← tri_static.frag.sb` | valid shader substituted | `validate_sb` rc 0 (validator gap); manifest rejects size 384→248, sha `3bde9545…`→`a85b5ac8…` |
| remove `dg_scene3d.frag.sb` | missing optional-to-validator shader | `validate_sb` rc 0 with 6 OK (validator gap); manifest 7-name coverage rejects missing `dg_scene3d.frag.sb` |
| remove `clear.frag.sb` | missing required shader | `validate_sb` rc 1 `missing required shader(s): clear.frag.sb`; manifest rejects |
| tamper manifest `clear.frag.sb` sha `be391a2b…→0e391a2b…` | stale/bad manifest | raw/CRLF sha `43ba4ae9…`, LF sha `6786e710…` ≠ pins; per-blob mismatch rejects |

Stale-ELF input hashes: `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`,
`d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`,
`f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`.

### 6. Provenance caveats / mismatches flagged (M1–M4)

Recorded in `reports/evidence/par02/agent59/provenance_caveats.json`:

- **M1 (medium):** declared manifest pin `8cfd506e` is line-ending dependent
  (CRLF); committed blob is LF `456d857f`. Same content; pin evidence should
  state the CRLF convention (`.gitattributes` normalises to LF).
- **M2 (low):** `reports/evidence/p92/SHA256SUMS.txt` (1,944 B sha
  `171c107c…`) is stale: pins old PKG `d5df89cd…`, old ELF `d6942f9a…`, old
  eboot `9c01f334…`, and lists only 5 of 7 shaders (omits both `dg_scene3d.*`).
  Not canonical pin evidence for `c1d9a22a`.
- **M3 (medium):** `dg_scene3d.frag.glsl` / `dg_scene3d.vert.glsl` are absent on
  `origin/main` (`eb38eb2d`) and on `origin/agent-51/p93` (`35e15def`/`d8d0a25f`)
  — 9 `.glsl` files there vs 11 on `5ad3c14a` and p95 `2c594d42`. The 7-blob
  manifest includes both `dg_scene3d` blobs, so it cannot be rebuilt from the
  release-branch or main tree; it is reconstructible from `5ad3c14a`/p95.
  This is a source-tree provenance gap, not a PKG byte mismatch.
- **M4 (medium):** `origin/agent-2/p95:reports/evidence/p93/final_elf_build_info.json`
  (3,283 B sha `18d316b9…`) is stale: pins ELF `be81fbd2…` (8,424,520 B, old
  v21 path) while carrying manifest pin `8cfd506e…`. Canonical evidence for
  `c1d9a22a` is p93 `build-info.txt` / `package-report.json` /
  `final_delivery.json` and p95 owner README (`a1b86d9f` / `38ff5b9e` / `8314eaea`).
- Tool gap: `validate_sb.py` should require all 7 manifest names (or CI should
  pair it with manifest coverage); currently it misses `dg_scene3d.*`.

### 7. Original-vs-port scope check

`C:\dgps4-cache\original`: 108 files; shipping exe
`PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
cooked pak `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak`
592,471,391 B sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`.
Zero `.elf`, `.oelf`, `.sb` or `eboot.bin` files exist in the original tree, so
the embedded ELF/OELF/eboot and GNM `.sb` blobs cannot be compared to an
original PS4 artifact; P02-D verifies the port PKG against declared port source
pins only. Original-vs-port logic/behavior parity belongs to P02-A/C and the
other parity tracks.

## Changes

- Added `tools/ps4/par02/verify_p02d_embed.py` (45,145 B, 1,061 lines, git blob
  `25db7529c973bc515c4c1b50347ff4e314de8620`): stdlib-only, fail-closed
  verifier performing all checks above (fresh `pkg_validate`/`pkg_listentries`/
  `pkg_extract`, 421-file staging re-hash, 7-shader manifest+CRC check and
  manifest regeneration, canonical-path `create-fself` reproduction, fSELF
  parse/segment chain, token scan, stale-ELF/shader/manifest negative controls).
  Usage: `python tools/ps4/par02/verify_p02d_embed.py --pkg … --elf … --manifest …
  --package-report … --pkgtool … --create-fself … --validate-sb … --work-dir …
  --json-out … [--negative-controls --stale-elf …]`. It restores/cleans the
  canonical staging path on exit.
- Added `reports/evidence/par02/agent59/verify_p02d_embed.json` (25,674 B sha256
  `68d5c0afc49844a0a4a19b79c94dba79753034c5a0981c8fd19990b2ece4eb1e`).
- Added `reports/evidence/par02/agent59/provenance_caveats.json` (6,028 B sha256
  `2a88da209661a2d1552e9bfcd03d47cb1a2dd15c51b1b1bcdf39ef3f198708ba`).
- Added `reports/evidence/par02/agent59/inputs/shader-manifest.json` (2,954 B
  sha256 `456d857f…`, LF git blob as committed).
- Added this report. No product/runtime code changed; no original binaries or
  media committed; branch `agent-59/help-par02`.

## Verification

Executed on 2026-01-01 (twice; identical verdict):

```
python repo\tools\ps4\par02\verify_p02d_embed.py ^
  --pkg work\p95_a59\p30_stage\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
  --elf work\p93\local_verify\drunken_goddess.elf ^
  --manifest work\par02_a59\inputs\shader-manifest.json ^
  --package-report work\par02_a59\inputs\package-report.json ^
  --pkgtool work\p93\openorbis\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe ^
  --create-fself work\p93\openorbis\OpenOrbis\PS4Toolchain\bin\windows\create-fself.exe ^
  --validate-sb work\par02_a59\inputs\validate_sb.py ^
  --work-dir work\par02_a59\run ^
  --json-out repo\reports\evidence\par02\agent59\verify_p02d_embed.json ^
  --negative-controls ^
  --stale-elf work\p93\elf\drunken_goddess.elf ^
  --stale-elf work\p93\ellf_a45\p92_final.elf ^
  --stale-elf work\p93\ellf_a45\drunken_goddess_f5f288ed.elf
```

Observed output (rc 0):

```
P02D_VERIFY PASS checks=21/21 failed=0
  NEG stale_elf_be81fbd2: rejected=True
  NEG stale_elf_d6942f9a: rejected=True
  NEG stale_elf_f5f288ed: rejected=True
  NEG shader_tamper_clear_byte: rejected=True
  NEG shader_swap_valid_dg_scene3d_frag: rejected=True
  NEG shader_missing_dg_scene3d_frag: rejected=True
  NEG shader_missing_clear_frag: rejected=True
  NEG manifest_tampered_clear_entry: rejected=True
```

An earlier invocation using a backslash `--elf-stage-path`-equivalent `-in`
argument failed only the three reproduction/chain checks (`checks=18/21`),
which is how the verbatim embedding of the `-in` string was observed; with the
forward-slash canonical path all 21/21 checks pass. Supporting manual probes
(not part of the committed tool): `pkg_extractentry` for header entries;
`validate_sb.py` direct runs on tampered/swap/missing shader dirs (results in
the negative-controls table); `git show origin/agent-51/p93:…` and
`origin/agent-2/p95:…` for the declared-pin files; SHA-256 of the original
cache exe/pak and extension count (0 PS4 blobs).

Not verified (explicit): PS4 console boot/run of `c1d9a22a` (out of scope,
console PENDING); runtime consumption of `/app0/assets/shaders`; visual or
behavioral parity of the 7 GNM shaders against original UE5.8 rendering;
correctness of the source code behind the ELF (P02-A/B/C/E).

## Handoff / Next steps

- Owner agent-31: cite this report and
  `reports/evidence/par02/agent59/verify_p02d_embed.json` in
  `reports/tasks/par02.md` as an independent P02-D **PASS (host-side)** on
  candidate `c1d9a22a`, corroborating agent-29's P02-D PASS. Record M1–M4 in the
  track's mismatch list; none is a PKG byte/content mismatch, they are evidence
  provenance/documentation issues.
- Recommended follow-ups (non-blocking for P02-D verdict):
  1. State the manifest pin convention explicitly (CRLF `8cfd506e` vs committed
     LF blob `456d857f`) or record both hashes in release metadata.
  2. Annotate/replace stale `reports/evidence/p92/SHA256SUMS.txt` (old PKG/ELF/eboot,
     5/7 shaders) and stale p95 `reports/evidence/p93/final_elf_build_info.json`
     (ELF `be81fbd2`) so they cannot be mistaken for canonical pins.
  3. Restore `dg_scene3d.frag.glsl` / `dg_scene3d.vert.glsl` on
     `origin/main`/release branch (or record build-tree pin `5ad3c14a`) so the
     7-shader manifest is rebuildable from the shipped branch tree.
  4. Extend `validate_sb.py` to enforce all 7 manifest shader names (or wire the
     manifest check into the release gate) to close the 5/7 `REQUIRED_SHADERS`
     gap.
  5. Note for P02-E/owner: header `PARAM_SFO` (1,076 B `f2d9feb3…`) is a PSF
     re-serialization of the 504 B generated SFO pin (`f8b6ad25…`); do not treat
     the SFO as byte-identical to staging.
- P02-D row is complete from agent-59; agent-59 is available for another
  unclaimed par02 row/verification if the owner assigns one.

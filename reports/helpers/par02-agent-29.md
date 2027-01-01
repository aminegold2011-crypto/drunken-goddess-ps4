# par02 agent-29 helper — P02-D Shader/ELF embedding consistency

## Summary

Claimed row **P02-D** of `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` ("extract the
candidate PKG and verify embedded ELF + 7 shader blobs (8cfd506e / current) match
declared source pins; negative control must reject stale ELF/shaders").

**Verdict: PASS for the canonical published artifact** `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B),
extracted with LibOrbisPkg PkgTool and checked against the declared pins in
`origin/agent-51/p93` @ `d8d0a25f` (`reports/evidence/p93/final_delivery.json`,
`release_metadata/build-info.txt`, `release_metadata/package-report.json`,
source commit `5ad3c14af19980e608cbaf7f840f82773c52d967`) and the shader manifest
`origin/agent-2/p95` @ `2c594d42` / `5ad3c14a`: `reports/evidence/p92/shader-manifest.json`.

All **51/51** positive checks pass: the extracted `eboot.bin` (`38ff5b9e…`) is a
valid FSElf whose embedded ELF header/phdrs, loadable segments and appended SCE
metadata match the declared oelf (`8314eaeb…`) and linker ELF (`a1b86d9f…`) byte
for byte (modulo only the documented create-fself SCE transforms), and all 7
GNM shaders match their pinned sizes, sha256, PSSL/GNM/OrbShdr fields and PS4
CRC32. Three negative controls **reject** stale ELF, a 1-byte mutated shader, and
a stale manifest (exit 1 each). The standalone linker ELF is not stored inside
the PKG; only its fully patched/embedded form is (details below). Console
runtime behavior is out of scope for this row and was not tested on PS4.

## Findings

### Artifact provenance and pins

- Candidate artifact: `https://gofile.io/d/mIkbc6ge` single-file fake-PKG v2.1,
  2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`; source commit
  `5ad3c14af19980e608cbaf7f840f82773c52d967` (built from tree
  `C:/dgps4-a30/work/p93_a44_final_p95p87/tree`). Tag `ps4-fake-pkg-v2.1` is
  `35e15dee` and is not an ancestor of `5ad3c14a`; the artifact was built from
  `5ad3c14a`, not from the newer p95 head `2c594d42`.
- PkgTool validation (`pkg_validate`): 28 `[OK]`, 0 `[FAIL]` (hashes, entry
  limit, PKG header signature/digest, debug RIF signature). `pkg_extract`
  produced **422 files**, 2,762,823,233 B under `uroot/`.
- Pinned anchors re-hashed directly from the extracted tree:
  - `eboot.bin` 6,904,240 B `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (FSElf magic `4f153d1d`)
  - `assets/shaders/*.sb` — all 7 match (table below)
  - `assets/manifest.json` 1,131,680 B `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` (matches staged entry in `package-report.json`)
  - three copies of `prepared_movies_manifest.json` (each 292,017 B `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`): `assets/`, `analysis/video/`, `movies/`
  - `sce_module/libc.prx` 52,800 B `39ad53672bb0b14895f8465eb1619478ab935f5afe5dbf69c15f02cfc0a75ce6`, `sce_sys/keystone` 96 B `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac`
- Shader manifest serialization: the git blob at `5ad3c14a` and p95 is
  2,954 B LF sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`
  (git blob `aa35beeebebe04d46a52792973b3bd05d1489f1f`). Windows CRLF
  serialization is 3,059 B sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, which is
  the `8cfd506e` pin recorded by p93 (`shader_manifest_sha256`). Both were
  verified; `.gitattributes` declares the manifest `text=auto eol=lf`.

### FSElf ↔ ELF embedding (extracted `eboot.bin`)

- FSElf header: 8 entries starting at `0x7a0`; `file_size` field = 0x6959b0 =
  6,904,240 B = actual `eboot.bin` size. Entries 0/2/4/6 are all-zero blocks
  (0x31a0, 0x120, 0x20, 0x1e0 B) and the only gap (`0x65bed8..0x65bee0`) is 8
  zero bytes; entry 7 ends exactly at EOF.
- Embedded ELF header + 9 program headers at `eboot[0x120:0x358]` are byte-equal
  to `oelf[0:0x238]`. Against the linker ELF, header diffs are exactly OSABI
  `0→9` and `e_type` `3→0xfe10` (bytes 7, 0x10, 0x11); program headers differ in
  107 bytes (PT_LOAD/PT_DYNAMIC/PT_SCE* re-encoding).
- FSElf header offset `0x380..0x3a0` equals sha256(oelf) = `8314eaeb…`.
- Entry 1 (`0x634000` B @ `0x3940`) == `ELF[0x4000:0x638000]` == `oelf[0x4000:0x638000]` exactly.
- Entry 3 (`0x24000` B @ `0x637a60`) == `ELF[0x638000:0x65c000]` == oelf slice exactly.
- Entry 5 (`0x458` B @ `0x65ba80`) == `oelf[0x65c000:0x65c458]`; it differs from
  `ELF[0x65c000:0x65c458]` in exactly 4 bytes at slice offset `0x10..0x13`:
  `01 81 50 04` → `51 00 00 01` (the create-fself patch in section
  `.data.sce_process_param`, vaddr `0x658000`, file off `0x65c000`).
- Entry 7 (`0x398f0` = 235,760 B @ `0x65c0c0`) == `oelf[0x82a398:]`, the appended
  SCE metadata tail.
- Full PT_LOAD sweep: all 4 loadable segments' file bytes are covered by entries
  1/3/5, 0 uncovered bytes, only offsets `0x65c010..0x65c013` differ (the 4-byte
  patch). oelf vs linker ELF: 122 prefix diffs = 110 header/phdr + 4 process-param
  + 8 section-header bytes, 0 other diffs, plus 0x398f0 appended bytes.
- **Caveat:** the standalone linker ELF `a1b86d9f…` (8,561,560 B) is not itself a
  file in the PKG; `package-report.json` records `app.elf.sha256=a1b86d9f…`,
  `app.fself=created-from-elf`, `app.oelf=null`. The PKG stores the derived
  `eboot.bin`; the linker ELF/oelf artifacts used for comparison come from the
  p93 build output (`work/p93_a29/elf/…`, oelf extracted on agent-30).
- Linker ELF string hygiene: `/app0/assets/shaders` occurs exactly once, at
  offset 5,527,989, NUL-wrapped, with zero host-path tokens (`C:/Program Files`,
  `Program Files/Git`, `C:/`, `C:\`, `dgps4-a`, `dgps4-cache` all 0).

### 7 shader blobs (extracted `assets/shaders/`)

All 7 `.sb` files pass the pinned manifest fields and my independent PSSL/GNM/
OrbShdr/PS4-CRC32 parser; `validate_sb.py` from p93 independently reports 7/7 OK
for target=base (GNM target mode 1), exit 0.

| file | bytes | sha256 | stage | gcn | crc32 |
|---|---:|---|---:|---:|---|
| clear.frag.sb | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | 2 | 68 | `0xeb175efc` |
| dg_2d.frag.sb | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | 2 | 164 | `0x1fd77411` |
| dg_2d.vert.sb | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | 1 | 60 | `0xe5383e57` |
| dg_scene3d.frag.sb | 384 | `3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb` | 2 | 208 | `0x169ca031` |
| dg_scene3d.vert.sb | 308 | `7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3` | 1 | 116 | `0x6fd7c30e` |
| tri_static.frag.sb | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | 2 | 76 | `0x05ed0bb7` |
| tri_static.vert.sb | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | 1 | 152 | `0x95bb75e0` |

### Source pins

- At `5ad3c14a` all 11 GLSL files under `src/render/ps4/shaders/` match the
  recorded blob/sha256/byte pins, and the p95 candidate head `2c594d42` has
  byte-identical blobs for all 11. The 7 compiled `.sb` stages all have matching
  GLSL sources at `5ad3c14a`/p95.
- Evidence hazard (not a P02-D failure): `origin/agent-51/p93` and current
  `origin/main` (`eb38eb2d`) contain only 9 of the 11 GLSL files (missing
  `dg_scene3d.frag.glsl` blob `316c4a45c1…` and `dg_scene3d.vert.glsl` blob
  `6a29538dd8…`); the 9 present blobs are identical to `5ad3c14a`. Also
  `reports/evidence/p93/release_metadata/build-info.txt` on p95 (2,547 B sha
  `41fb2e91…`) differs from p93's build-info and carries stale `be81fbd2` pins;
  p93's own copy (2,776 B `2f973fc0…`) is the one matching `release-manifest.json`.

## Changes

Added only scripts/reports (no game binaries, media, or PKGs committed):

- `tools/parity/agent29/verify_p02d_embedding.py` (48,556 B, sha256
  `30912a76cc231e86c6b9002e54cfda438907b4b72d2c42a2b1dc397445912ddb`): self-contained
  stdlib checker for PKG/eboot/FSElf/oelf/ELF/shader/manifest/source pins;
  exit 0 = PASS, 1 = FAIL (`python -m py_compile` rc=0).
- `reports/evidence/par02/agent29/verify_p02d_canonical_c1d9a22a.json` — positive run (51/51 PASS).
- `reports/evidence/par02/agent29/negctl_stale_elf_be81fbd2.json` — stale-ELF negative control (41/51, 10 failed).
- `reports/evidence/par02/agent29/negctl_stale_shader_mutated.json` — mutated-shader negative control (50/51, 1 failed).
- `reports/evidence/par02/agent29/negctl_stale_manifest.json` — stale-manifest negative control (48/51, 3 failed).
- `reports/evidence/par02/agent29/validate_sb_canonical_c1d9a22a.txt` — upstream validator run log (exit 0, 7/7).
- `reports/evidence/par02/agent29/pkg_validate_c1d9a22a.txt` and `pkg_listentries_c1d9a22a.txt` — PkgTool logs (28 OK/0 FAIL).

## Verification

All commands run 2027-01-01 UTC on agent-29 (Windows, Python 3, .NET 11.0.101).

1. PKG verify/extract (LibOrbisPkg PkgTool.Core, `DOTNET_ROLL_FORWARD=Major`,
   `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`):
   - `PkgTool.Core.exe pkg_validate D:\par02_a29\canonical_c1d9a22a.pkg` → rc 0, 28 OK/0 FAIL.
   - `PkgTool.Core.exe pkg_extract D:\par02_a29\canonical_c1d9a22a.pkg D:\par02_a29\extract_c1d9a22a\uroot` → rc 0 in ~24 s, 422 files.
2. Positive checker run:
   ```
   python repo\tools\parity\agent29\verify_p02d_embedding.py ^
     --pkg D:\par02_a29\canonical_c1d9a22a.pkg ^
     --uroot D:\par02_a29\extract_c1d9a22a\uroot ^
     --elf C:\dgps4-a29\work\p93_a29\elf\drunken_goddess_5ad3c14a.elf ^
     --oelf D:\par02_a29\drunken_goddess_a1b86d9f.oelf ^
     --shader-manifest D:\par02_a29\shader_manifest_pin_8cfd506e.json ^
     --repo C:\dgps4-a29\repo ^
     --json-out repo\reports\evidence\par02\agent29\verify_p02d_canonical_c1d9a22a.json
   ```
   Output: `P02-D embedding audit: PASS (51/51 checks passed, 0 failed)`, rc 0.
   Manifest input was produced by converting the LF git blob at `5ad3c14a` to
   CRLF; sha256 `8cfd506e…` (3,059 B), LF sha256 `456d857f…` (2,954 B).
3. Upstream shader validator (p93 `validate_sb.py`):
   `python validate_sb.py --sb-dir D:\par02_a29\extract_c1d9a22a\uroot\assets\shaders`
   → exit 0, 7 OK lines identical to the table above.
4. Negative control A — stale ELF `drunken_goddess_ef7_mangled_BAD.elf` (8,424,520 B
   `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`):
   same command with `--elf …ef7_mangled_BAD.elf` → **FAIL** rc 1, 10 failed checks:
   `elf.bytes`, `elf.sha256`, `elf.shader_default_token` (host-mangled
   `…C:/Program Files/Git/app0/assets/shaders` at offset 5,443,652, not NUL-wrapped),
   `elf.host_tokens` (`C:/Program Files`=1, `Program Files/Git`=1, `C:/`=1),
   `eboot.fself_ehdr_sce_transform`, `eboot.entry1_matches_elf_text`,
   `eboot.entry3_matches_elf_relro`, `eboot.entry5_vs_elf_delta`,
   `eboot.pt_load_coverage`, `oelf.derivation_delta`.
5. Negative control B — 1-byte mutation of `dg_scene3d.frag.sb` (offset 130
   `^=1`, new sha256 `2d895668894b5f768d08bf1f205754a6e0840ed6e50c11e91dde7ceb59567da8`)
   via `--shader-dir D:\par02_a29\negctl_shaders_mutated` → **FAIL** rc 1,
   `shader.dg_scene3d.frag.sb`: sha256 mismatch and PS4 CRC32 mismatch (stored
   `0x169ca031`, computed `0xec0a17d0`).
   Note: an earlier mutation at offset 150 (`0xfc→0xfd`) kept the stored PS4
   CRC32 unchanged (the nonstandard CRC index-fold table can ignore certain
   byte values) and both my structural parser and upstream `validate_sb.py`
   accepted it — only the pinned sha256 caught it. The sha256 pin is therefore
   required; CRC alone is not a mutation proof.
6. Negative control C — stale manifest with tampered
   `tri_static.vert.sb` sha256/crc32 (`negctl_manifest_stale.json`, 3,060 B
   `403d897a…`): **FAIL** rc 1, 3 failed checks: `manifest.digests`,
   `manifest.entries`, `shader.tri_static.vert.sb`.

## Handoff / Next steps

- P02-D evidence is ready for the par02 owner to fold into
  `reports/tasks/par02.md`: canonical artifact passes ELF/embedding + 7-shader
  consistency, and all three stale/negative controls are rejected.
- Keep the two provenance caveats in the consolidation: (1) the canonical PKG is
  built from `5ad3c14a` and the p95 head `2c594d42` advances only non-build
  release-analysis/data files (no `src/`, `include/`, `cmake/` changes), so the
  shader/ELF source pins were independently confirmed identical at both; (2) the
  standalone linker ELF is not a file inside the PKG — the FSElf `eboot.bin` is
  verified equivalent to it via the 4-byte SCE patch and appended oelf tail.
- Flag for the build/release owners: `origin/agent-51/p93` and `origin/main`
  still miss the two `dg_scene3d` GLSL files, and p95's copy of
  `reports/evidence/p93/release_metadata/build-info.txt` disagrees with p93's
  (`41fb2e91…` vs `2f973fc0…`, stale `be81fbd2` pins). Merge/correct those so
  P02-D can be re-run against a merged main; the checker script is reproducible
  with the command in Verification step 2.
- Not covered by this row: independent rebuild of the ELF from the canonical
  tree (P02-B), PS4 console boot/rendering of these shaders (no console run in
  this session), and the successor clean-worktree PKG `284a21a2…` (not
  downloaded/verified here).

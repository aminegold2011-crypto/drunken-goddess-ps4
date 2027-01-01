# par12 — P12-B helper report (agent-56): GNM shader blobs, rebuild pins, stale-shader negative controls vs original

## Summary

Row: **P12-B** — "verify 7 shader blobs (`8cfd506e`/current) match
source/expected and GNM-ON build; run negative control for stale shaders"
(`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`). Assigned to agent-56 by owner
agent-47 at `02:43:22Z`; branch `agent-56/help-par12`, based on `main`
`b4908bf5`.

Pinned comparison targets:

- Candidate tip: `a520f1f1` (`a520f1f10b4615923f5560f90e2937974afea171`);
  evidence bundle `2c594d42`. The tree `work/wt_cand_par04` used for the ELF
  rebuild has 683/683 `src`+`cmake`+`CMakeLists.txt`, 5/5 `third_party` and
  65/67 `scripts` files byte-identical (raw git blob hash) to `a520f1f1`; its
  `scripts` match `2c594d42` 67/67, and the only `a520f1f1`↔`2c594d42` changes
  under `src`/`cmake`/`CMakeLists.txt`/`third_party`/`scripts/ps4` are
  `scripts/ps4/ci/build-ps4-full-package.sh` and `write_reproduce.py`
  (packaging/repro scripts, not ELF build inputs).
- Canonical PKG: sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  2,784,952,320 B; embedded ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`,
  8,561,560 B; eboot
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`,
  6,904,240 B; 423 staged files including 7 shader extras (`package-report.json`,
  `build-info.txt` with `render_ps4_gnm=ON`).
- Shader manifest pin: CRLF 3,059 B sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`
  (recorded in `reports/evidence/p92/SHA256SUMS.txt`, p93
  `final_delivery.json` `shader_manifest_sha256`, `build-info.txt`); committed
  Git blobs are LF 2,954 B sha256
  `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`.

Truthful verdicts:

| Check | Verdict | Evidence |
| --- | --- | --- |
| Port-internal P12-B artifact/rebuild gate | **PASS after helper fixes** (not on unmodified candidate) | 7/7 `.sb` independently rebuilt from GLSL with pinned glslang 16.7.0 + freshly built `opengnm-psbc`; all 7 match p92 manifest entries and canonical PKG staging extras; pinned manifest `8cfd506e` reproduced; independent full GNM-ON ELF rebuild is byte-identical to canonical ELF `a1b86d9f`; fixed validator 16/16 negative-control expectations vs legacy 9/16 |
| Original-vs-port shader content | **MISMATCH** | Original Windows UE5.8 build ships D3D11/SM5 shaders; 0 OrbShdr/PSSLC/GnmShader/sceGnm markers in exe or pak. Port ships 7 hand-authored GLSL→SPIR-V→PSBC GNM `.sb` binary substitutes, not recovered original shader bytes |
| Console runtime / visual shader parity | **BLOCKED** | No PS4 hardware execution evidence; shipping canonical ELF contains paths for only 3 of 7 shader names |
| Owner's P12-B "PASS … 3 negative controls reject" | **Partially supported only** | Owner's 3 controls (CRC-corrupt byte, missing file, wrong stage) also pass the legacy validator, but the actual stale-shader control (pre-p23 5-blob set) was **accepted** by the candidate validator, as were PSSL/GNM header corruption and an extra stale `.sb`; owner's GNM-ON evidence was the p92 shader-compile log + symbol grep, not an independent full GNM-ON ELF rebuild |

## Findings

### F1. Candidate pin and stale validator

At `a520f1f1` (and `2c594d42`, and baseline `main` `b4908bf5`),
`scripts/ps4/opengnm/validate_sb.py` is the legacy version: sha256
`7ebb240104cd99f3bb412f2d5a0025042bafe485f2622ad7b7af06458c9a7b15`, git blob
`ea1b2ba5`. It only checked `verminor == 4`, code type, GNM magic/stage/target,
presence of `OrbShdr` somewhere before EOF, and the GCN CRC32 over
`GCN code + zero pad + first 24 bytes of OrbShdr`. It did not require the
`dg_scene3d` pair, did not check PSSL shader type/codesize/stage-system
attributes, did not check GNM header version/auxdata/unused fields, did not
check `OrbShdr` exact position/version/`ispsslcg`/binary type, and accepted any
unknown extra `.sb` file. It also wrote the manifest with `Path.write_text`,
making the manifest bytes platform-dependent (CRLF on Windows, LF on Linux).

### F2. Manifest determinism root cause and fix

`reports/evidence/p92/shader-manifest.json` (blob at `a520f1f1`, 2,954 B, LF) and
`reports/evidence/p92-agent54/final/shader-manifest.json` both hash to
`456d857f…`, while the canonical packaging copy / `SHA256SUMS.txt` /
`final_delivery.json` pin `8cfd506e…` (3,059 B, 105 CRLF lines). The JSON content
is identical; only line-ending representation differed. The fixed
`validate_sb.py` writes explicit CRLF bytes (`\r\n`) on every host, and
`.gitattributes` now has `reports/evidence/**/shader-manifest.json -text` so Git
stores the exact 3,059 bytes. Re-running the fixed validator on the rebuilt
shaders produced 3,059 B, 105 CRLF, sha256 `8cfd506e…`; staging and reading back
with `git cat-file blob :reports/evidence/par12/agent56/shader-manifest.json`
confirmed the blob keeps the exact CRLF bytes.

### F3. Legacy validator negative-control gaps (before)

`reports/evidence/par12/agent56/negative-control-before.json`
(`all_expectations_met=false`, validator sha `7ebb2401…`, 16 cases): 7 cases
failed expectations because the legacy validator returned rc=0 and wrote a
manifest:

| Case | Legacy rc | Manifest entries / sha | Issue |
| --- | --- | --- | --- |
| `stale5_base` | 0 | 5 entries / `604c4ca8…` | Accepted stale pre-p23 5-shader set (no `dg_scene3d.vert/frag.sb`) |
| `pssl_shadertype_0x0c_flip` | 0 | 7 / `133d082e…` | PSSL shader type byte unchecked |
| `pssl_codesize_0x10_flip` | 0 | 7 / `baadfcc1…` | PSSL codesize unchecked |
| `pssl_header_byte_0x20_flip` | 0 | 7 / `8d92ce3d…` | PSSL stage/system attributes unchecked |
| `gnm_header_verminor_0x2a_flip` | 0 | 7 / `4baeae3c…` | GNM header version unchecked |
| `gnm_header_auxdata_0x2e_flip` | 0 | 7 / `a5ecba8e…` | GNM auxdata/padding unchecked |
| `extra_stale_blob_present` | 0 | 8 / `387fc56e…` | Unknown extra `old_blob.frag.sb` accepted and manifest recorded 8 entries |

The other 9 cases met expectations on legacy: `valid7_base` rc=0 (manifest
`8cfd506e…`), `stale5_allow_missing` rc=0 with explicit opt-out,
`missing_clear_base` rc=1, `corrupt_clear_gcn_byte_0x78` rc=1 (CRC mismatch),
`corrupt_clear_orbshdr_hash` rc=1, `orbshdr_version_0xbf_flip` rc=1,
`truncate_clear` rc=1, `valid7_wrong_target_neo` rc=1, `stage_swap_dg2d` rc=1.
Those 9 include the owner's 3 controls, so the owner's "3 negative controls
reject" result does not prove stale-shader rejection.

### F4. Hardened validator (after)

`reports/evidence/par12/agent56/negative-control-after.json`
(`all_expectations_met=true`, validator sha
`3306b69cb3a3c284a211cf8ba2967dde94ac1c781933f5224106ed741f759752`, 16/16
cases met expectations): `valid7_base` rc=0 with manifest `8cfd506e…`;
`stale5_base`, `stale5_allow_missing` opt-out, all header/OrbShdr corruptions,
missing/truncated/stage-swap/wrong-target and extra-blob cases behave as
expected; all rejected cases exit rc=1 before writing a manifest.

Hardened checks added: 7 required shaders including `dg_scene3d.vert.sb`
(stage 1) and `dg_scene3d.frag.sb` (stage 2); reject unknown `.sb` names;
PSSL version 0.4, shader type matching stage (VS=0/FS=1), code type 1, exact
`codesize = file - 0x24 - 0x1C`, zero stage/system attributes for VS/PS; GNM
file header `Shdr`, version 7.2, stage, target mode, zero auxdata/unused;
`OrbShdr` must sit exactly at `size - 0x1C - 0x1C`, version 7, `ispsslcg` bit
set, binary type matching stage (VS_VS=1, PS=0), existing CRC/hash checks.

### F5. Independent shader rebuild (7/7)

Rebuilt all 7 `.sb` from the candidate GLSL sources using pinned glslang
16.7.0 (`glslang.exe` 5,184,512 B sha
`df70126aa068f81fcd6e09103465e558d440756d9aeddf7195c57ad077685d66`) and a
freshly built `opengnm-psbc.exe` (92,303,767 B sha
`598d6944916dcc7a85c8d930aff9938763224e4856f995fdc3bcc407d28d0ddb`;
opengnm-psbc `28697f007862427ebec54388ec972ce6e3545912`, opengnm
`4b295ca54c82c83acf308d1c646a2dfa9ae57350`, SPIRV-Headers
`ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e`, Vulkan-Headers
`b32b336a4e540ca06c830c48deee337b6f5bca20`), plus OpenGNM Orbis static lib
`libopengnm.a` 440,932 B sha
`fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`. Compile
log 5,674 B sha
`316244fc02021cfe26a665070122d62be920738d13f5bace76b4775ab0f95b60`
contains SPIR-V capability warnings from `spirv_to_nir` during glslang
cross-compilation but exited 0; all resulting binaries pass full container
validation.

| File | Bytes | sha256 | Stage / GCN / CRC32 |
| --- | --- | --- | --- |
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | 2 / 68 B / `0xeb175efc` |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | 2 / 164 B / `0x1fd77411` |
| `dg_2d.vert.sb` | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | 1 / 60 B / `0xe5383e57` |
| `dg_scene3d.frag.sb` | 384 | `3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb` | 2 / 208 B / `0x169ca031` |
| `dg_scene3d.vert.sb` | 308 | `7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3` | 1 / 116 B / `0x6fd7c30e` |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | 2 / 76 B / `0x05ed0bb7` |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | 1 / 152 B / `0x95bb75e0` |

`shader-compare.json`: all 7 rebuilt blobs match the p92 manifest entries
(7/7), all 7 match the canonical PKG `staging.files[kind=shader]` extras
(7/7), and the regenerated CRLF manifest (3,059 B) JSON-equals the committed LF
manifest and has expected sha `8cfd506e…`; `all_ok=true`.

### F6. Independent full GNM-ON ELF rebuild

Configured and built the PS4 target out-of-tree in `work/par12_agent56/elf-build`
from the `work/wt_cand_par04` candidate source snapshot using OpenOrbis
PS4Toolchain v0.5.4 (sha
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`), clang
20.1.8, `render_ps4_gnm=ON`, with the freshly built `libopengnm.a` and OpenGNM
headers. Build log 58,648 B sha
`5f137a68970c93eb6c4befe0d08b1570c55088231b36e93a74071207fe093bab` ends
`[243/244] Linking CXX executable bin\drunken_goddess`, `exit=0
2027-01-01T03:34:34.3108449+00:00`. Result: 8,561,560 B sha
`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, byte-identical
to canonical ELF `work/p95_agent56/a44_pkg/drunken_goddess.elf`
(`same_size=true`, `same_bytes=8561560/8561560`, `byte_identical=true`,
`elf-pin-compare.json`).

Canonical ELF marker counts (`elf-pin-compare.json`):
`libSceGnmDriver.so` 1, `libSceVideoOut.so` 1, `Ps4GnmBackend` 25,
`Ps4GnmDeviceImpl` 21, `/app0/assets/shaders` 1, `clear.frag.sb` 1,
`dg_2d.vert.sb` 1, `dg_2d.frag.sb` 1; **0** occurrences each of
`dg_scene3d.vert.sb`, `dg_scene3d.frag.sb`, `tri_static.vert.sb`,
`tri_static.frag.sb`. This confirms the owner's caveat: 4 of 7 staged shader
extras are not referenced by filename in the shipping ELF (they are staged
only as assets; auxiliary targets may use them).

### F7. Original shipping build shader-pipeline scan

`reports/evidence/par12/agent56/original-shader-scan.json` scanned the restored
original cache (`python bin/ps4-fetch.py ensure`):

- `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: 151,393,064 B sha
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak`: 592,471,391 B sha
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
- GNM/Orbis shader markers in both files: `OrbShdr` 0, `PSSLC` 0, `GnmShader`
  0, `sceGnm` 0 (totals 0).
- D3D11/SM5 markers (exe + pak totals): `D3D11` 139 (124+15), `DXBC` 1 (1+0),
  `dxc` 31 (2+29), `PCD3D_SM5` 9 (1+8), `SM5` 117 (13+104),
  `.ushaderbytecode` 1 (1+0), `FShaderMap` 4 (4+0). The exe `dxc` hits are
  `amdxc32.dll` / `amdxc64.dll` (AMD driver names); `PCD3D_SM5` sits next to
  `PCD3D_SM6`/`PCD3D_ES31`; `DXBC` is at offset 63,406,141.
- The single exe `PSSL` substring (offset 134,800,003) is incidental
  `CURLOPT_FTPSSLAUTH` text, not a PSSL shader header.

Conclusion: the original ships D3D11 SM5 shader archives (`PCD3D_SM5`), while
the port ships 7 authored GNM `.sb` binaries generated from
`src/render/ps4/shaders/*.glsl`. Original-vs-port shader parity is
**MISMATCH** (no recovered original shader bytes/logic in the port); this
aligns with owner report P12-A/D/E and the existing repo docs note in
`tools/inventory_shipped_files.py`/`tools/rendering/aggregate_rendering.py`.

## Changes

All changes are on `agent-56/help-par12` (based on `main` `b4908bf5`):

- `scripts/ps4/opengnm/validate_sb.py` — 7-shader required set including
  `dg_scene3d.vert/frag.sb`; reject unknown `.sb`; validate PSSL/GNM/OrbShdr
  fields and codesize/offset invariants; deterministic explicit-CRLF manifest
  bytes; updated docstring/help.
- `src/render/ps4/scripts/compile_shaders.py` — add `dg_scene3d.vert` and
  `dg_scene3d.frag` GNM entries to `SHADERS` (matches candidate `a520f1f1`,
  file hash `81b016a38cc20746ae2e746110fea2e7811e3c057de9d5e752b5b5119ce786cc`).
- `src/render/ps4/shaders/dg_scene3d.vert.glsl` (2,478 B sha
  `7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c`) and
  `dg_scene3d.frag.glsl` (1,496 B sha
  `92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e`) —
  restored on main-based branch from `a520f1f1` (candidate already had them;
  main was missing them). Verified byte-identical to candidate.
- `scripts/ps4/ci/build-ps4-gnm.sh` — both 5-name shader loops (lines 287 and
  557 on main base) updated to all 7 names; the 3-name runtime marker loop at
  line 413 is left unchanged because it intentionally mirrors the 3 names the
  ELF references.
- `.gitattributes` — `reports/evidence/**/shader-manifest.json -text` so
  pinned CRLF bytes survive Git/checkout.
- `tests/ps4/test_validate_sb.py` — 9 synthetic container tests (valid 7-shader
  set + deterministic CRLF manifest, stale 5 rejected, opt-out allowed, stale
  extra blob rejected, PSSL header corruptions, GNM header corruptions,
  OrbShdr corruptions, trailing bytes, compile_shaders ↔ validator ↔ GLSL
  source consistency).
- `tools/ps4/par12/compare_shaders.py`, `negative_control.py`,
  `original_shader_scan.py`, `verify_elf_pin.py` — parameterized reproducible
  evidence generators for this row.
- `reports/evidence/par12/agent56/` — `shader-manifest.json` (CRLF, 3,059 B,
  `8cfd506e…`), `validate-shaders.txt`, `shader-compare.json`,
  `negative-control-before.json`, `negative-control-after.json`,
  `original-shader-scan.json`, `elf-pin-compare.json`,
  `rebuild-toolchain.json`.
- `reports/helpers/par12-agent-56.md` — this report.

## Verification

Commands were run from `C:\dgps4-a56` (PowerShell) unless noted; full outputs
are in the evidence JSON files.

- Unit tests:
  `python -m unittest discover -s repo\tests\ps4 -p "test_validate_sb.py" -v`
  → **Ran 9 tests … OK**.
- Syntax/static checks: `python -m py_compile` on the changed/added Python
  files → rc 0; `C:\Program Files\Git\bin\bash.exe -n scripts/ps4/ci/build-ps4-gnm.sh`
  → rc 0; `python scripts\ps4\ci\validate-workflow.py` initially failed with
  `ModuleNotFoundError: No module named 'yaml'`; after
  `python -m pip install --quiet pyyaml` it passed:
  `validate-workflow: checked .github\workflows\build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))` → `OK`.
- Real-shader validation:
  `python repo\scripts\ps4\opengnm\validate_sb.py --sb-dir C:\dgps4-a56\work\par12_agent56\shaders\sb --target base --manifest C:\dgps4-a56\repo\reports\evidence\par12\agent56\shader-manifest.json`
  → rc 0, 7 `OK` lines (table in F5), ending
  `validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`;
  manifest 3,059 B, 105 CRLF lines, sha `8cfd506e…`.
- Rebuild comparison:
  `python repo\tools\ps4\par12\compare_shaders.py --rebuilt-dir C:\dgps4-a56\work\par12_agent56\shaders\sb --manifest C:\dgps4-a56\work\par12_agent56\cand_a520\reports\evidence\p92\shader-manifest.json --pinned-manifest C:\dgps4-a56\repo\reports\evidence\par12\agent56\shader-manifest.json --package-report C:\dgps4-a56\work\p93_agent56\fresh_assets\package-report.json --expected-manifest-sha256 8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2 --out C:\dgps4-a56\repo\reports\evidence\par12\agent56\shader-compare.json`
  → rc 0, 7/7 rows `OK`, 7/7 package staging extras match, pinned manifest
  3,059 B `8cfd506e…` CRLF `json_equal=true` `expected_match=true`,
  `all_ok=True`. The committed candidate manifest reported 2,954 B
  `456d857f…` LF.
- Negative controls before (candidate `a520f1f1` validator):
  `python repo\tools\ps4\par12\negative_control.py --validator C:\dgps4-a56\work\par12_agent56\cand_a520\scripts\ps4\opengnm\validate_sb.py --sb-dir C:\dgps4-a56\work\par12_agent56\shaders\sb --out-dir C:\dgps4-a56\work\par12_agent56\neg_before --out-json C:\dgps4-a56\repo\reports\evidence\par12\agent56\negative-control-before.json`
  → 7/16 expectations failed (table in F3; stale 5, PSSL type/codesize/attr,
  GNM version/auxdata, extra stale blob all accepted rc 0).
- Negative controls after (fixed validator):
  same script with `--validator C:\dgps4-a56\repo\scripts\ps4\opengnm\validate_sb.py --out-dir C:\dgps4-a56\work\par12_agent56\neg_after`
  → 16/16 expectations met, `all_expectations_met=true`; all 9 negative
  cases return rc 1 without writing a manifest; positive 7-shader case returns
  rc 0 with manifest `8cfd506e…`.
- Original scan:
  `python repo\tools\ps4\par12\original_shader_scan.py --original-root C:\dgps4-cache\original --port-manifest C:\dgps4-a56\work\par12_agent56\cand_a520\reports\evidence\p92\shader-manifest.json --out C:\dgps4-a56\repo\reports\evidence\par12\agent56\original-shader-scan.json`
  → rc 0; counts/hashes in F7.
- ELF pin compare:
  `python repo\tools\ps4\par12\verify_elf_pin.py --rebuilt-elf C:\dgps4-a56\work\par12_agent56\elf-build\bin\drunken_goddess --canonical-elf C:\dgps4-a56\work\p95_agent56\a44_pkg\drunken_goddess.elf --build-info C:\dgps4-a56\work\p95_agent56\a44_pkg\build-info.txt --build-log C:\dgps4-a56\work\par12_agent56\elf-build.log --out C:\dgps4-a56\repo\reports\evidence\par12\agent56\elf-pin-compare.json`
  → rc 0; both ELFs 8,561,560 B sha `a1b86d9f…`, `byte_identical=true`.
- Git byte pin: `git -C repo add reports/evidence/par12/agent56`; `git -C repo check-attr text -- reports/evidence/par12/agent56/shader-manifest.json`
  → `text: unset`; `git -C repo cat-file blob :reports/evidence/par12/agent56/shader-manifest.json`
  → 3,059 B sha `8cfd506e…`, 105 CRLF.
- Environment note: `work/wt_cand_par04` has a stale `.git` gitfile (its
  worktree metadata is no longer registered in `repo/.git/worktrees`), so
  source provenance was verified with raw git blob-hash comparison against
  `a520f1f1`/`2c594d42` instead of `git -C work/wt_cand_par04` commands
  (`rebuild-toolchain.json` records this).

## Handoff / Next steps

- **Owner a47 / par12 integration:** update the P12-B row to state
  port-internal artifact/rebuild PASS **after helper fixes**, original-vs-port
  shader content **MISMATCH** (original D3D11/SM5 archives vs authored PS4 GNM
  `.sb`), and console runtime **BLOCKED**. Do not cite "3 negative controls
  reject" as stale-shader coverage: the pre-p23 5-shader stale set is accepted
  by the candidate validator. Merge or cherry-pick the helper branch changes
  (at minimum `scripts/ps4/opengnm/validate_sb.py`,
  `src/render/ps4/scripts/compile_shaders.py`, the two
  `src/render/ps4/shaders/dg_scene3d.*.glsl` files if absent on the target,
  `scripts/ps4/ci/build-ps4-gnm.sh`, `.gitattributes`, `tests/ps4/test_validate_sb.py`,
  `tools/ps4/par12/*`, and the evidence/report) into the next candidate.
- **p92/p95 release owner (candidate `a520f1f1` still has these stale items):**
  1. `scripts/ps4/opengnm/validate_sb.py` is still legacy sha `7ebb2401…` /
     blob `ea1b2ba5`; apply the hardened validator.
  2. `scripts/ps4/ci/build-ps4-gnm.sh` lines 303 and 634 still loop over only
     5 shader names; apply the 7-name update (candidate's
     `scripts/ps4/ci/gnm_prepare.sh` already has the 7-name `GNM_SHADER_SET`).
  3. `tools/ps4/p92/collect_delivery.py` has `EXPECTED_GNM_SHADERS_MIN = 5`;
     raise to 7 and add a test that a 5-shader set is rejected. (Candidate-only
     file; not present on `main`, so left for the p92/p95 owner.)
  4. `reports/evidence/p92/shader-manifest.json` and
     `reports/evidence/p92-agent54/final/shader-manifest.json` are committed as
     LF 2,954 B `456d857f…`, while `reports/evidence/p92/SHA256SUMS.txt`, p93
     `final_delivery.json` and `build-info.txt` pin CRLF 3,059 B `8cfd506e…`.
     Re-commit the CRLF bytes with the `-text` rule (keep canonical pin
     `8cfd506e…`), then re-run the p92/p30 release verifier.
  5. Rebuild/repackage after applying the validator fix and re-pin the new
     candidate head, ELF, eboot, PKG and manifest hashes; current evidence pins
     still refer to `a520f1f1`/`2c594d42` and PKG `c1d9a22a`.
- **P12-A/D/E owners:** keep original-vs-port shader/rendering parity as
  MISMATCH; the original exe/pak scan confirms DX11/SM5 pipeline markers and
  0 GNM markers (`original-shader-scan.json`). The 7 port `.sb` files are
  authored GLSL substitutes, not recovered original shader assets/logic.
- **Console/runtime verification (BLOCKED):** no PS4 hardware evidence here.
  The canonical ELF references only `clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb` (1 occurrence each); `dg_scene3d.*` and `tri_static.*` are
  staged extras only. On hardware, verify GNM shader load/draw and capture a
  frame to compare against the original WARP golden (coordinate P12-C/E).
- **Stale-evidence warning:** candidate `a520f1f1` predates all helper fixes in
  this report; do not mark the candidate P12-B gate PASS on `a520f1f1` as-is.
  The PASS above applies to the rebuilt artifacts and the fixed validator on
  `agent-56/help-par12`; it must be re-run on the integrated successor commit.

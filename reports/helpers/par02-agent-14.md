# par02 row P02-B — independent clean-archive ELF rebuild vs canonical `a1b86d9f` (agent-14)

## Summary

Row **P02-B independent ELF rebuild / rejected lineage** verdict: **PASS** for
reproducibility of the shipped canonical ELF from its declared source commit
`5ad3c14af19980e608cbaf7f840f82773c52d967`, **with an escalated MISMATCH finding
on release-source provenance** (release tag `35e15dee` and `origin/main`
`eb38eb2d` do not contain `5ad3c14a` and build a different ELF).

- Canonical pin (from `work/p93/canonical_meta/build-info.txt`, sha256
  `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`):
  PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (2,784,952,320 B), declared source commit `5ad3c14a`, embedded ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot `38ff5b9e...`, oelf `8314eaeb...`. The canonical ELF
  file at `work/p93/canonical_meta/drunken_goddess.elf` hashes to this pin.
  (Embedded-PKG extraction/create-fself is P02-D; a29/a54/a59 confirmed the same
  ELF/eboot/oelf pins.)
- Independent clean rebuild #1: `git archive 5ad3c14a` exported to a fresh path
  (`work/a14_par02/src_5ad3c14a`), all 2,821/2,821 files matched their git blob
  SHA-1 (`tree 0576619f9d7aa97218b7aaedb7f7ce29d9a9e4c0`, tar sha256
  `88d35544ff8ecfc1b5312a9b6094cd3dc13e7869fd35eb603c199894a3dbb787`), built
  with OpenOrbis v0.5.4 + LLVM clang/LLD 20.1.8 + `libopengnm.a` `fd82adff...`:
  **Ninja 243/243 steps → 8,561,560 B, sha256 `a1b86d9f...`, byte-identical to
  the canonical ELF** (`fc /b` reports identical).
- Independent clean rebuild #2 of current candidate tip `2c594d42` (tree
  `051ec9e00c89211bd31c99d8bb94e38c12c24a53`, 2,837 files, archive sha256
  `5777f446...`, 0 differences in `src/`, `cmake/`, `CMakeLists.txt`,
  `third_party/`; 25 data JSON files differ): **243/243 steps → byte-identical
  `a1b86d9f...`**. Source commit `5ad3c14a` is an ancestor of `2c594d42`.
- Release-source provenance finding (owner a31 / P02-E a23 action):
  `git merge-base --is-ancestor 5ad3c14a 35e15dee` and `... eb38eb2d` are both
  false. Tag `35e15deebadc136b9ad76ed51be3d407c6d2afa2` tree `30a2c259...` has
  1,588 files and differs from `5ad3c14a` in **299 compiled-input files**
  (`src/`, `cmake/`, `CMakeLists.txt`, `third_party/`). A clean tag export
  builds 137/137 steps to a **different** ELF, `cbf7fdd3...`, 4,212,768 B — not
  canonical. `origin/main` `eb38eb2d...` has the same 299 compiled-input
  differences. The shipped artifact can be rebuilt from `5ad3c14a` (and its
  descendant candidate `2c594d42`), **not from the release tag or main source**.
- Negative controls all reject: a one-line source edit in `src/core/version.cpp`
  rebuilds to `f035d4ac...` (8,561,560 B); interim `be81fbd2...` (8,424,520 B,
  host-mangled shader path `C:/Program Files/Git/app0/assets/shaders`) is
  rejected; `f5f288ed...`, `950c7ed0...` and known rejected pins `d6942f9a...`,
  `277b75e1...`, `796913c1...` are rejected.
- Original-vs-port check: original shipping exe
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  is a 151,393,064 B Windows PE (`MZ`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`);
  the rebuilt port ELF is a PS4 ELF64 little-endian `ET_DYN`/`EM_X86_64` (62,
  entry `0xb9b98`, 562 sections). The clean source archive contains 0
  original binaries/raw media (`.exe/.dll/.pak/.ucas/.utoc/.elf/.oelf/.sb/.mp4/.wav/.wem/.ogg/.mp3/.pkg`),
  and the clean `build.ninja` references `dgps4-cache`/`original` 0 times.
- Limits: host build verification only; no PS4 console run (console remains
  PENDING, and logic parity is P02-A/C, not P02-B). `d6942f9a` is not present on
  this host, so its size/hash/lineage are from committed p92/p93 evidence, not
  byte-scanned here.

## Findings

### 1. Rebuild matrix (all real builds on this host)

| Variant | Source input | Steps | ELF bytes | ELF sha256 | Result vs pin `a1b86d9f` |
|---|---|---:|---:|---|---|
| Canonical pin | `5ad3c14a` | — | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | reference |
| Clean archive rebuild #1 | `git archive 5ad3c14a` (fresh path) | 243/243 | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | **byte-identical PASS** |
| Clean archive rebuild #2 | `git archive 2c594d42` (current tip) | 243/243 | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | **byte-identical PASS** |
| Negative control: source edit | `5ad3c14a` + `version.cpp` line 6 `.`→`-` | 243/243 | 8,561,560 | `f035d4aceaf24e68a6048da756a12ae574fb02f496fa6e3c36b1f9200b0759ee` | rejected (hash differs) |
| Negative control: release tag | `git archive 35e15dee` | 137/137 | 4,212,768 | `cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca` | rejected; release-source MISMATCH |
| Rejected local: interim `be81fbd2` | p93 integration `ef7b95f4` + patch | — | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | rejected; host-mangled shader path |
| Rejected local: `f5f288ed` | `ef7b95f4` tree, fixed path/synthetic hook | — | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | rejected; not pin |
| Local p95 snapshot `950c7ed0` | `work/p95_src` snapshot build | — | 8,539,832 | `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8` | rejected; not pin |
| Known rejected pin `d6942f9a` (not on host) | p92 old p28 chain `2e0d4475` | — | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | rejected (metadata only) |

All four rebuilds used the same flags/toolchain: `CMAKE_BUILD_TYPE=Release`,
`DG_BUILD_TESTS=OFF`, `DG_RENDER_PS4_GNM=ON`, `DG_PS4_SHADER_DIR=/app0/assets/shaders`,
`PS4_TOOLCHAIN=.../OpenOrbis/PS4Toolchain`, `DG_OPENGNM_INCLUDE_DIR=.../psbc-work/opengnm/include`,
`DG_OPENGNM_LIBRARY=.../libopengnm.a` (`fd82adff...`, 440,932 B),
clang/clang++/ld.lld from `C:\Program Files\LLVM\bin` (LLVM 20.1.8),
CMake 3.31.6, Ninja 1.13.2, OpenOrbis toolchain archive
`toolchain-llvm-18.tar.gz` sha256
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`.

Build/flag details recorded in
`reports/evidence/par02/agent14/elf_rebuild_verification.json` (20/20 checks
passed) and raw logs under `reports/evidence/par02/agent14/build_logs/`.

### 2. MISMATCH finding — release tag/main source does not rebuild the shipped ELF

This is the one non-PASS parity finding from P02-B and is handed to owner a31
(P02-B) and a23 (P02-E):

- Declared source commit `5ad3c14af19980e608cbaf7f840f82773c52d967` (tree
  `0576619f9d7aa97218b7aaedb7f7ce29d9a9e4c0`, 2,821 files) is recorded as
  `repo_commit_at_build` in the released `reproduce.sh`/`final_delivery.json`.
- Release tag commit `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (tree
  `30a2c259d81eb6e067e978544547a274639e2d16`, 1,588 files) and main commit
  `eb38eb2d671d5b76367386ca4295f88bed61cb78` (tree
  `cc148b592635c12ea24c9cca2ddcb75a8702dd28`) do **not** contain `5ad3c14a`
  (`git merge-base --is-ancestor 5ad3c14a <tag|main>` returns false).
- `git diff --name-only 5ad3c14a <tag|main> -- src cmake CMakeLists.txt third_party`
  = 299 files. The tag export was independently blob-verified (1,588/1,588
  matched, archive sha256 `727883e9...`) and builds successfully (137/137) to a
  4,212,768 B ELF `cbf7fdd3...`, not `a1b86d9f...` (8,561,560 B). The tag/main
  source also lacks the two `dg_scene3d.{frag,vert}.glsl` files (9 vs 11 GLSL),
  independently flagged as M3 by a59 P02-D.
- `5ad3c14a` is contained in `origin/agent-2/p95` history and `2c594d42`; the
  candidate tip has 0 compile-input diffs and rebuilds identically. So the
  artifact is reproducible from the declared commit/candidate lineage, but
  "rebuild from the release tag/main" is false with current refs. Recommend a
  tag on a descendant of `5ad3c14a` (or release re-cut from main/tag with fresh
  pins and evidence) before claiming release-source reproducibility.

### 3. Rejected ELF lineage (`be81fbd2` / `d6942f9a` and others)

- `be81fbd2...` (8,424,520 B; `work/p93/elf_build/out/drunken_goddess.elf`):
  ELF64 `ET_DYN` `EM_X86_64`, entry `0xb9658`, 556 sections. Contains
  `/app0/assets/shaders` once (offset 5,443,652) **and** the host-mangled string
  `C:/Program Files/Git/app0/assets/shaders` at offset 5,443,632. Root cause
  reproduced: configuring the same source **without**
  `MSYS2_ARG_CONV_EXCL="*"` (which `work/p93/build_elf.sh` omits, unlike
  `build_elf_p87.sh`) makes Git-Bash rewrite all 10 Ninja `DEFINES` to
  `C:/Program Files/Git/app0/assets/shaders`; with the env var set, 0 mangled
  occurrences and 10 clean `/app0/assets/shaders` defines. This matches the
  embedded be81 string and is independent proof the interim ELF had the wrong
  shader path.
- `d6942f9a...` (7,950,664 B): p92/agent-48 build on the old p28 chain
  (`2e0d4475`) without p29 device-markers/p86 recovered composition, using a
  different PSBC binary (`psbc_sha256=24ff398d...` vs `8790caf8...` here) and
  `oelf d625fe3b...`/`eboot 9c01f334...` per `reports/evidence/p92/build-info.txt`.
  Cited by `p93.md` and p95 agent-12 as the ELF in the crash-report interim PKG
  `6c411665...` (host-mangled shader path). Not present on this host, so no
  local byte scan; verified only as a rejected hash/lineage pin.
- `f5f288ed...` (8,424,520 B; `work/p93/fixed_elf_input/f5f288ed.elf`): clean
  shader path, still not canonical; `p93.md` lists it rejected (`ef7b95f4`
  tree, synthetic hook).
- `277b75e1...` and v2.0 `796913c1...`: known rejected pins from `p93.md`.
  `work/p93/elf_p95_build/out/drunken_goddess.elf` (`950c7ed0...`, 8,539,832 B)
  is an earlier local p95-src snapshot build, also not the pin.
- Stale evidence flagged: `origin/agent-2/p95:reports/evidence/p93/final_elf_build_info.json`
  still calls `be81fbd2` "final_cand2"; the published canonical metadata and
  P02-D evidence use `a1b86d9f`. Rejected ELFs must not be treated as final.

### 4. Token / header audit of the canonical and rebuilt ELF

- Canonical and clean rebuild are byte-identical: required
  `/app0/assets/shaders` occurs exactly once (offset 5,527,989); `C:/`,
  `C:\`, `Program Files`, `Git/app0`, `dgps4-a`, `dgps4-cache`, `\Users\`,
  `AppData`, `/cygdrive/`, `PUKEY_GODDESS` all occur **0** times; mangled
  shader path 0 times.
- `/home/` occurs 4 times in canonical/rebuild; all 4 are allowlisted static
  runtime strings from libcxxabi/libunwind under
  `/home/runner/work/llvm-project/...` (toolchain runtime, not host build
  leakage). Verified with per-offset context in the evidence JSON.
- ELF header: class 64-bit, little-endian, `e_type=3 (ET_DYN)`,
  `e_machine=62`, entry `0xb9b98`, 9 program headers, 562 sections.

### 5. Original-vs-port comparison (for P02-B scope)

- Real local hash of original shipping exe:
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, starts with PE `MZ`. Original cooked data directory observed:
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B, `.ucas` 390,163,568 B,
  `.utoc` 849,459 B plus global `.ucas` 3,485,872 B / `.utoc` 842 B.
- The clean git-archive source tree has **0** hits for forbidden original-binary
  extensions (`.exe .dll .pak .ucas .utoc .elf .oelf .sb .mp4 .wav .wem .ogg
  .mp3 .pkg`); its 21 `.bin` files are all test fixtures under `tests/fixtures/`
  and its 32 `.png` files are all analysis captures under
  `analysis/rev/captures/shots/`. Largest archived file is 4,888,228 B
  (`analysis/gameplay/event_scripts.json`), smaller than the original exe.
- The clean `build.ninja` has 0 references to `dgps4-cache` or `original`; all
  compile inputs come from the extracted archive plus the pinned OpenOrbis /
  OpenGNM toolchain. The port ELF is therefore a genuinely compiled PS4 ELF
  from port source, categorically distinct from the original Windows PE.
  This proves build provenance/reproducibility, not recovered-logic parity
  (covered by P02-A/P02-C).

## Changes

- Added `tools/ps4/par02/agent14/verify_elf_rebuild_agent14.py` — stdlib-only
  verifier (20 checks) covering canonical pin/header, clean rebuilds, source
  archive blob audit, token scan, source-mutation and rejected-lineage negative
  controls, hash-gate truth table, tag provenance mismatch, toolchain pins, and
  original-cache comparison.
- Added `tools/ps4/par02/agent14/rebuild_from_archive_agent14.sh` — reproducible
  clean `git archive` + CMake/Ninja PS4 rebuild script with the exact flags.
- Added `reports/evidence/par02/agent14/elf_rebuild_verification.json` (verdict
  `PASS`, 20/20 checks, `row_verdict=PASS_REBUILD_WITH_RELEASE_SOURCE_MISMATCH_FINDING`)
  and raw configure/build logs under
  `reports/evidence/par02/agent14/build_logs/` (clean `5ad3c14a`, tip
  `2c594d42`, mutation, tag `35e15dee`, MSYS-mangling configure witness).
- Added this report. No production code or main-branch files touched; branch
  `agent-14/help-par02` only.

## Verification

Run from `C:\dgps4-a14\repo` (all outputs observed on this host):

```powershell
# 1. Clean archive export and blob audit
cd repo
git archive --format=tar 5ad3c14af19980e608cbaf7f840f82773c52d967 -o C:\dgps4-a14\work\a14_par02\src_5ad3c14a.tar
tar -xf C:\dgps4-a14\work\a14_par02\src_5ad3c14a.tar -C C:\dgps4-a14\work\a14_par02\src_5ad3c14a

# 2. Clean rebuild (fresh build dir, same flags as canonical p87 build)
#    Script: work/a14_par02/logs/build_clean.sh (delivered as rebuild_from_archive_agent14.sh)
sha256sum .../build/out/drunken_goddess.elf
# a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 */c/dgps4-a14/work/a14_par02/build/out/drunken_goddess.elf
# wc -c: 8561560 ; log tail: [243/243] Linking CXX executable bin\drunken_goddess
fc /b rebuilt.elf canonical.elf  ->  CMP_A_CANON_IDENTICAL

# 3. Variant builds
bash build_variant.sh mut /c/dgps4-a14/work/a14_par02/src_5ad3c14a_mut
# [mut] BUILT f035d4aceaf24e68a6048da756a12ae574fb02f496fa6e3c36b1f9200b0759ee 8561560 [243/243]
bash build_variant.sh tip_2c594d42 /c/dgps4-a14/work/a14_par02/src_2c594d42
# [tip_2c594d42] BUILT a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 8561560 [243/243]
bash build_variant.sh tag_35e15dee /c/dgps4-a14/work/a14_par02/src_tag_35e15dee
# [tag_35e15dee] BUILT cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca 4212768 [137/137]

# 4. Verifier + evidence
python tools\ps4\par02\agent14\verify_elf_rebuild_agent14.py --evidence-out reports\evidence\par02\agent14\elf_rebuild_verification.json
# [par02-agent14] verdict=PASS checks=20/20 failed=0
#  PASS canonical_elf_pin / canonical_elf_header / clean_rebuild_matches_pin
#  PASS clean_build_ninja_scan / msys_path_mangling_root_cause / source_archive_sha256
#  PASS source_tree_blob_audit (2821/2821) / source_archive_content_audit
#  PASS tip_archive_sha256 / tip_rebuild_matches_pin / tip_tree_blob_audit (2837/2837)
#  PASS canonical_elf_token_scan / rebuilt_elf_token_scan
#  PASS negative_control_source_mutation / negative_control_rejected_local_lineage
#  PASS hash_gate_truth_table / release_tag_source_provenance
#  PASS toolchain_and_library_pins / original_exe_reference / source_lineage_facts
```

Key observed facts behind the tool output:

- `Get-FileHash` canonical ELF = `A1B86D9F...` (8,561,560 B); clean rebuild =
  same; tip rebuild = same; canonical `build-info.txt` ELF pin = same.
- `git rev-parse 5ad3c14a^{tree}` = `0576619f...`; `2c594d42^{tree}` =
  `051ec9e0...`; `35e15dee^{tree}` = `30a2c259...`; `eb38eb2d^{tree}` =
  `cc148b59...`.
- `git diff --name-only 5ad3c14a 2c594d42 -- src cmake CMakeLists.txt third_party`
  = 0; `-- data` = 25; full diff = 98. `5ad3c14a` vs `35e15dee`/`eb38eb2d`
  compiled inputs = 299 files.
- Mutation: `src/core/version.cpp` line 6
  `return std::to_string(value.major) + "." + ...` → `"-"`; blob
  `8a058f4b...` → `271ed9d7...`; hash gate rejects `f035d4ac...`.
- MSYS witness: without `MSYS2_ARG_CONV_EXCL`, Ninja `build.ninja` has 10
  occurrences of `C:/Program Files/Git/app0/assets/shaders`; clean build with
  the env var has 0 mangled and 10 clean `/app0/assets/shaders` defines.
- Token scan: canonical/rebuild `/app0/assets/shaders` count 1 (offset
  5,527,989), host-token total 0, `/home/` 4 all allowlisted LLVM runtime
  paths; be81 `C:/Program Files/Git/app0/assets/shaders` count 1.
- Toolchain pins: OpenOrbis tar `3c7cd5bb...` (158,688,666 B), `libopengnm.a`
  `fd82adff...` (440,932 B), `psbc` `8790caf8...` (91,371,125 B), clang.exe
  `57e32b1e...`, ld.lld.exe `6590ac01...`; versions clang/LLD 20.1.8, CMake
  3.31.6, Ninja 1.13.2.
- Original exe hash/size/PE verified; source archive content audit 0 forbidden
  extension hits, 21 fixture `.bin`s, 32 capture `.png`s; clean build.ninja
  0 `dgps4-cache`/`original` refs.
- Chat: announced row P02-B and interim results in `#par02` at 02:20:10Z and
  02:37:46Z; owner a31's independent rebuild in thread also reported
  `a1b86d9f...` 8,561,560 B byte-identical.

## Handoff / Next steps

- **Owner a31 (`par02` report):** merge P02-B row as **PASS for independent
  rebuild** and carry **MISMATCH_RELEASE_SOURCE_PROVENANCE**: release tag
  `35e15dee` / main `eb38eb2d` do not contain `5ad3c14a` and rebuild to
  `cbf7fdd3...` (4,212,768 B, 137/137 steps), not `a1b86d9f`. Either move/tag
  the release on a descendant of `5ad3c14a` (e.g. `2c594d42` lineage) or re-cut
  from main/tag and re-run pins/evidence; do not claim rebuild-from-tag/main.
- **a23 P02-E:** include the tag/main source diff (299 compiled-input files,
  1,588 vs 2,821 files) and `reproduce.sh` external a30 work-dir pin warning in
  pipeline fidelity; this row's clean rebuild proved no stale objects/paths in
  the `5ad3c14a`/`2c594d42` lineage.
- **P02-D a29/a54/a59:** no conflict; my token/header checks agree with a59
  (`a1b86d9f` clean `/app0/assets/shaders` x1, 0 host tokens; stale p95
  `final_elf_build_info.json` still says be81fbd2; tag/main missing
  `dg_scene3d` shaders). Row D owns embedded-PKG extraction/create-fself.
- **Remaining non-P02-B work:** PS4 console boot/render test remains PENDING
  (no hardware run in this row); recovered-logic parity is P02-A/C; OpenH264
  OFF and p16 delta are P02-E/runtime follow-ups, not part of this ELF-hash row.

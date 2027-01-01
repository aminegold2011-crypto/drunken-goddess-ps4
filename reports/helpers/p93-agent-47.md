# p93 — helper agent-47 (P93-33): shader-dir MSYS root-cause fix + fail-closed ELF/SELF verifier + independent verification of canonical fixed-ELF PKG

## Summary

Independent verification and root-cause fix for the P0 PS4 crash blocker in the
final PKG v2.1: the runtime ELF compiled `DG_PS4_SHADER_DIR` through MSYS/Git
Bash argument conversion, baking `C:/Program Files/Git/app0/assets/shaders`
into `DG_PS4_DEFAULT_SHADER_DIR` instead of the on-console
`/app0/assets/shaders`. On PS4 this fails in
`Ps4GnmBackend::initialize()` -> `load_stage("clear.frag.sb")` during
`prepareTitle()`, before the title starts.

Delivered on branch `agent-47/help-p93`:

1. Build-time fix: `MSYS2_ARG_CONV_EXCL` for `-DDG_PS4_SHADER_DIR=` in
   `scripts/ps4/ci/build-ps4-gnm.sh`, a `FATAL_ERROR` CMake guard in
   `src/render/CMakeLists.txt` unless `DG_PS4_SHADER_DIR` matches `^/app0/`,
   and post-build ELF audits wired into `build-ps4-runtime.sh` and
   `build-ps4-gnm.sh`.
2. Fail-closed pure-Python verifier
   `tools/ps4/p93/agent47/verify_elf_shader_dir_agent47.py` (+ 13 unit tests)
   for runtime ELF and eboot SELF: requires the exact NUL-delimited
   `/app0/assets/shaders` token, the 3 runtime stage shader names, zero
   `C:/Program Files/Git` / host drive-letter string tokens, and a known-bad
   ELF denylist (`be81fbd2`, `d6942f9a`); optional `--expect-sha256` pin.
3. Independent verification of the canonical p95+p87 fixed-ELF PKG
   `c1d9a22a...` (a44 `p93_a44_final_p95p87` on agent-30): ELF `a1b86d9f` PASS,
   eboot `38ff5b9e` PASS, PKG hash/bytes match, own `PkgTool.Core pkg_validate`
   28 OK / 0 FAIL, extracted `uroot/eboot.bin` == out eboot.
4. Negative controls on the real bad bytes: ELF `be81fbd2` and a50 eboot
   `ccda518a` are rejected (including the substring trap: the bad ELF still
   contains `/app0/assets/shaders` as a substring of the mangled 40-char host
   path, so exact NUL-delimited token matching is required).

## Findings

- **P0 confirmed at byte level (own copied bytes, hashes verified locally):**
  - `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
    (8,424,520 B) has exactly one host drive string:
    `C:/Program Files/Git/app0/assets/shaders` at ELF offset `0x531030`; zero
    exact NUL-delimited `/app0/assets/shaders` tokens.
  - `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`
    (8,424,520 B) has zero drive-letter string tokens and the exact
    `/app0/assets/shaders` token at `0x533a62` (file offset).
  - `llvm-objdump --syms` diff: identical 15,656-name symbol set; only 2
    functions differ in size: `default_ps4_shader_dir()` 235 vs 188 B and
    `Ps4GnmBackend::initialize()` 1,277 vs 1,501 B.
  - agent-45's `build_gold/CMakeCache.txt` contains
    `DG_PS4_SHADER_DIR:PATH=C:/Program Files/Git/app0/assets/shaders`;
    `build_default/CMakeCache.txt` contains `/app0/assets/shaders`.
- **Source/runtime chain (from `origin/agent-51/help-p92` @ `ef7b95f4`):**
  `src/render/CMakeLists.txt:17` default `/app0/assets/shaders` and line 79
  `DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}"`;
  `scripts/ps4/ci/build-ps4-gnm.sh` passed
  `"-DDG_PS4_SHADER_DIR=/app0/assets/shaders"` (MSYS rewrote it);
  `ps4_gnm_backend.cpp` `default_ps4_shader_dir()` (env `DG_PS4_SHADER_DIR`
  then compile-time default) -> `device_config.shader_dir`;
  `ps4_gnm_device_ps4.cpp` `load_stage(config.shader_dir + "/clear.frag.sb" |
  "/dg_2d.vert.sb" | "/dg_2d.frag.sb")`;
  `runtime_facade.cpp` `start()` -> `prepareTitle()` -> renderer initialize
  fails -> `ps4_entry.cpp` logs `startup failed: title: ...` and returns 1.
  No `setenv`/`_putenv_s` of `DG_PS4_SHADER_DIR` exists in `ps4_entry.cpp` or
  `ps4_runtime_ports.cpp` (only standalone driver mains set it).
- **MSYS probe (Git Bash 3.6.12, CMake 3.31.6):** minimal CMake project with
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`:
  - unpatched -> `C:/Program Files/Git/app0/assets/shaders`;
  - `MSYS2_ARG_CONV_EXCL="-DDG_PS4_SHADER_DIR="` -> `/app0/assets/shaders`;
  - `MSYS_NO_PATHCONV=1` -> `/app0/assets/shaders`.
- **Canonical candidate verified (`c1d9a22a...`, p95+p87 `5ad3c14a` tree):**
  - PKG `C:/dgps4-a30/work/p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
    2,784,952,320 B, sha256
    `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
    == `build-info.txt`/`SHA256SUMS.txt`.
  - ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`,
    8,561,560 B, exact `/app0/assets/shaders` at `0x5459b5`, zero host drive
    tokens, 3 stage shader tokens present.
  - eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`,
    6,904,240 B, exact `/app0/assets/shaders` at `0x5452f5`, zero
    `C:/Program Files/Git`, only benign create-fself `-in` metadata token
    `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` @0x65c1a9.
  - Extracted `uroot/eboot.bin` sha256 == out eboot `38ff5b9e...`; uroot 422
    files; `build-info.txt`: `elf_sha256=a1b86d9f...`, `extra_file_count=321`,
    `extra_file_list_count=313`, `prepared_movies_manifest_sha256=370f53cf...`,
    `split_release=0`, `packaging=ok`.
- **Extra fixed-ELF samples checked PASS by the same tool:**
  `950c7ed0...` (p95 tip `a900566a`, 8,539,832 B, token @0x542f6f);
  `f5f288ed...`; a24 fixed eboot
  `5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71`
  (token @0x5332e2, benign `-in` warning).
- **Out of slice / still open for owners (not fixed here):** agent-29 reported
  `DG_VIDEO_ENABLE_OPENH264=OFF` in all current ELFs (movie decode hook null);
  a44 `reproduce.sh` still has `repo_commit_at_build=unknown`; agent-6 reported
  `5ad3c14a` lacks the p16 post-closure delta; p20 committed golden `8b579471`
  is stale vs fresh `3dc12fa8`/`47417b66`. If a new canonical ELF/PKG is built
  (e.g. OpenH264=ON or p16 merge), re-run the verifier with the new
  `--expect-sha256`; the shader-dir checks are independent of the pin.

## Changes

- `scripts/ps4/ci/build-ps4-gnm.sh`:
  - export `MSYS2_ARG_CONV_EXCL` with prefix `-DDG_PS4_SHADER_DIR=` so Git
    Bash/MSYS does not rewrite `-DDG_PS4_SHADER_DIR=/app0/...`;
  - after ELF build, invoke the verifier and fail the build on audit failure
    (`$OUT_DIR/$name.shader_dir_audit.json`).
- `scripts/ps4/ci/build-ps4-runtime.sh`: post-build verifier gate on
  `drunken_goddess.elf` (`$OUT_DIR/shader_dir_audit.json`), failing on
  host-path/mangled shader dir.
- `src/render/CMakeLists.txt`: inside `DG_RENDER_PS4_GNM_BUILD`, configure
  fails with `FATAL_ERROR` unless `DG_PS4_SHADER_DIR MATCHES "^/app0/"`,
  telling the caller how to pass `MSYS2_ARG_CONV_EXCL` or omit the flag.
- `tools/ps4/p93/agent47/verify_elf_shader_dir_agent47.py`: fail-closed ELF
  and SELF verifier (stdlib only), JSON report option, known-bad denylist.
- `tools/ps4/p93/agent47/test_verify_elf_shader_dir_agent47.py`: 13 unit tests
  (positive/negative controls, substring trap, denylist, expected pin, CLI).
- `analysis/release_gate/p93_agent47_shader_dir_verification.json`: evidence
  (samples, offsets, hashes, probe/guard results, canonical candidate check).
- `reports/helpers/p93-agent-47.md`: this report.

## Verification

All commands run on agent-47 (Windows, Git Bash `C:\Program Files\Git\bin\bash.exe`,
CMake 3.31.6, Python 3.12.10; LLVM 20.1.8 objdump used for symbol diff):

- `python tools\ps4\p93\agent47\test_verify_elf_shader_dir_agent47.py` ->
  `Ran 13 tests ... OK` (exit 0).
- Real-byte verifier runs (exit codes observed):
  - `elf_be81fbd2.bin` -> FAIL, rc=1 (denylist, exact token count 0,
    `C:/Program Files/Git` count 1, host token @0x531030).
  - `eboot_be81fbd2.bin` (a50) -> FAIL, rc=1 (`C:/Program Files/Git` count 1,
    exact token count 0, mangled token @0x5308b0).
  - `elf_f5f288ed.bin --expect-sha256 F5F288ED...` -> PASS, rc=0.
  - `elf_950c7ed0.bin --expect-sha256 950C7ED0...` -> PASS, rc=0.
  - `elf_a1b86d9f.bin --expect-sha256 A1B86D9F...` -> PASS, rc=0
    (token @0x5459b5).
  - `eboot_a44_final.bin --expect-sha256 38FF5B9E...` -> PASS, rc=0
    (token @0x5452f5, benign `-in` warning).
  - `eboot_a24_fixed_5f8b231a.bin --expect-sha256 5F8B231A...` -> PASS, rc=0
    (token @0x5332e2, benign `-in` warning).
  - `elf_f5f288ed.bin --expect-sha256 0000...` -> FAIL, rc=1
    (expected-pin mismatch negative control).
- CMake guard tests against the edited real `src/render/CMakeLists.txt`:
  - negative: `cmake -S src/render -B .../neg2 -DDG_TARGET_PS4=ON
    "-DDG_PS4_SHADER_DIR=C:/Program Files/Git/app0/assets/shaders"` -> rc=1,
    message `DG_PS4_SHADER_DIR must be an on-console /app0/... path, got
    'C:/Program Files/Git/app0/assets/shaders'`.
  - positive: same with `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` plus dummy
    `DG_OPENGNM_INCLUDE_DIR`/`DG_OPENORBIS_INCLUDE_DIR`/`DG_OPENGNM_LIBRARY`
    -> rc=0, `CMakeCache.txt`: `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`.
- `bash -n` on edited `build-ps4-gnm.sh` and `build-ps4-runtime.sh` -> rc=0
  for both.
- Independent canonical PKG checks on agent-30 over Tailscale SSH:
  - `Get-FileHash` on `p93_a44_final_p95p87/out/...pkg` ->
    `c1d9a22a...`, 2,784,952,320 B.
  - `PkgTool.Core.exe pkg_validate <pkg>` -> rc=0, 28 `[OK]`, 0 `[FAIL]`
    (log `C:/dgps4-a30/work/p93_a47_verify/pkg_validate_canonical.log`).
  - `Get-FileHash` on out elf/eboot and extracted `uroot/eboot.bin`:
    elf `a1b86d9f...`, out eboot and uroot eboot both `38ff5b9e...`.
  - Note: full `pkg_extract` in my own directory could not be completed on
    agent-30 because the PKG was temporarily locked by another agent's
    copy/upload and C: free space dropped to ~0.6 GB during my copy attempt
    (copy deleted immediately; free restored to 8.8 GB). uroot eboot hash was
    checked against the builder's in-script `pkg_extract` (421/421 verified in
    `package-report.json`) and a25/a46 independently re-extracted the same PKG
    (422 files) with identical eboot `38ff5b9e...`.

## Handoff / Next steps

- To gate any future final ELF/eboot (OpenH264=ON rebuild, p16 merge, etc.):
  `python tools/ps4/p93/agent47/verify_elf_shader_dir_agent47.py
  --expect-sha256 <declared-elf-sha> --json audit.json <elf> <eboot.bin>`
  (for the built-from-fixed-ELF pipeline; for the raw build use the script
  gates now in `build-ps4-runtime.sh`/`build-ps4-gnm.sh`).
- The CMake guard and MSYS env fix live on this helper branch; the integrator
  should cherry-pick/merge them to main so `scripts/ps4/ci/build-ps4-gnm.sh`
  and `src/render/CMakeLists.txt` stop producing host-mangled ELFs on any
  Windows rebuild. On the p28/p95 tree, `scripts/ps4/ci/gnm_prepare.sh` passes
  the same `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`; apply the same
  `MSYS2_ARG_CONV_EXCL` line there when that branch is merged (it is not on
  main at report time).
- Open owner decisions not covered here: declare canonical tree/ELF
  (`a1b86d9f` vs a follow-up with VIDEO OpenH264=ON / p16 delta), fix
  `reproduce.sh` `repo_commit_at_build=unknown`, update verifier pins to
  canonical ELF/PKG, upload `c1d9a22a` (or its successor) to gofile and do
  fresh-download verification, and refresh p20 golden if the p20 parity claim
  remains in the final gate.
- Evidence file:
  `analysis/release_gate/p93_agent47_shader_dir_verification.json`.

# p93 — agent-19 helper: canonical tree completeness audit, p16 delta integration, corrected ELF handoff

## Summary

Audited the fleet's canonical final v2.1 candidate tree
`origin/agent-1/help-p95@5ad3c14a` (= p95 `a900566a` + p87 merge; the exact
source tree of canonical ELF `a1b86d9f…` and canonical PKG `c1d9a22a…`) for
completeness against the p16 owner head `origin/agent-28/help-p16@b713d4ef`.
I found and proved a real source gap: **`5ad3c14a` is missing the p16
post-closure delta** (`src/gameplay/search_collection.cpp` blob `92c5a480`
equals the earlier `5a820621` snapshot with no U10 `CanAdvanceChallenge`
overflow fix, `src/gameplay/search_native_rules.{h,cpp}` and the agent-6
1,284-case parity harness are absent). Consequence: the shipped canonical
ELF `a1b86d9f` / PKG `c1d9a22a` contains search-rule behavior that
**diverges from the original shipping executable** on overflow inputs.

I integrated `b713d4ef` onto `5ad3c14a` on this branch, verified the merged
tree (host build, 201/201 ctest, full original-exe/search conformance
matrix, plus an executed negative control on the unmerged candidate), and
built a corrected clean PS4 ELF on agent-45:

- **corrected PS4 ELF**: `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3`
  (8,561,560 B; 0 host path tokens; 1 NUL-wrapped `/app0/assets/shaders` at
  file offset `0x5459c5`; `entry_audit.py elf` 7/7 PASS).
- Staged on agent-30 at
  `C:\dgps4-a30\work\p93\fixed_elf_a19_p95p87p16\drunken_goddess.elf`
  (SHA256 `9F39FD06…6DD3` verified on a30) and reported to owner agent-51 /
  agent-30 / agent-44 in `#p93`.
- **combined ELF with OpenH264 decoder** (merged tree +
  `-DDG_VIDEO_ENABLE_OPENH264=ON`, closing GAP-1 simultaneously):
  `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d`
  (9,092,056 B; agent-29 `--require-decoder` audit PASS; token scan PASS;
  entry audit 7/7 PASS).
- Corrected single-file v2.1 PKG rebuilt on agent-45 with the same
  bundle_v2 / 321-extra / 370f53cf-manifest / 7-shader recipe and ELF
  `9f39fd06`: **2,784,952,320 B**, sha256
  **`515bfc8f17b8776390e09ca101ba80bcbd02f7dcf98e4ac4c5993b5743817fd8`**
  (`28 pkg_validate checks OK`, extract verified: 422 files, 3 boot pins,
  3× manifest `370f53cf`, 7 shaders).
- Combined corrected single-file v2.1 PKG built on agent-45 with ELF
  `881542f9` (p16 delta + OpenH264 decoder): **2,785,411,072 B**, sha256
  **`961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb`**
  (`28 pkg_validate checks OK`, extract verified 422 files / 3 boot pins /
  3× manifest `370f53cf` / 7 shaders; path
  `C:\dgps4-a45\work\p93_a19_oh264_pkg\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`).

Status: owner decision pending on whether to publish a corrected ELF/PKG
(replacing `a1b86d9f`/`c1d9a22a`) or record the p16 delta as an accepted
known deviation. Console PS4 verification of any artifact remains PENDING
(no console evidence).

## Findings

### F1 — Canonical candidate tree 5ad3c14a is missing the p16 post-closure delta (CONFIRMED)

- `git merge-base --is-ancestor 5a820621 5ad3c14a` = false; `5a820621`
  (p16 earlier snapshot) reached the candidate through `ed674676`, not via
  p16 owner head `b713d4ef`.
- `src/gameplay/search_collection.cpp` blob at `5ad3c14a` = `92c5a480`
  (identical to `5a820621`: `const int win = player.win_count;
  if (win + 1 < 1) return false;` 32-bit sum, signed-overflow UB).
- `src/gameplay/search_native_rules.cpp` / `.h` (U11/U18/U19 native search
  rules recovered by agent-23) absent at `5ad3c14a`.
- `tests/gameplay/p16_agent6_search_parity_probe.cpp`,
  `test_p16_agent20_search_native_overflow.cpp`,
  `test_p16_agent23_search_native_rules.cpp`,
  `tools/rev/p16_agent15_search_provenance_probe.py` absent at `5ad3c14a`.

### F2 — Original shipping exe proves U10 is 32-bit-wrap + 64-bit-sum (CONFIRMED)

Probe: `tools/rev/p16_agent19_u10_can_advance_exe_probe.py` on
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). Result: **39/39 checks PASS**; 17 byte anchors
match. Raw gate bytes `0x144e08212..0x144e08241` (hex
`8b8774020000ffc083f8017cd185db7ecd398f380200007cc5486396a800000085d27eba4863c84803cb483bca7faf488b5c24`):

```
144e08212  mov eax, dword ptr [rdi + 0x274]   ; win_count
144e08218  inc eax                             ; 32-bit wrap of win+1
144e0821a  cmp eax, 1
144e0821d  jl  0x144e081f0                     ; fail if signed win+1 < 1
144e0821f  test ebx, ebx                       ; rounds (movsxd at 0x144e0817f)
144e08221  jle 0x144e081f0
144e08223  cmp dword ptr [rdi + 0x238], ecx    ; coins vs cost
144e08229  jl  0x144e081f0
144e0822b  movsxd rdx, dword ptr [rsi + 0xa8]  ; required_wins
144e08232  test edx, edx
144e08234  jle 0x144e081f0
144e08236  movsxd rcx, eax                     ; sign-extend wrapped win+1
144e08239  add rcx, rbx                        ; + sign-extended rounds (i64)
144e0823c  cmp rcx, rdx                        ; 64-bit compare
144e0823f  jg  0x144e081f0                     ; fail if sum > required_wins
```

Boundary divergence of the pre-fix 32-bit expression (modeled in probe,
all in `u10_exe_probe.json`):

| case | win | rounds | required | exe | pre-fix C++ |
|---|---|---|---|---|---|
| `win_i32_max_minus1_i64_sum` | 2147483646 | 2 | 3 | false | true |
| `i32_sum_wrap_old_pass_exe_fail` | 2147483645 | 5 | 10 | false | true |
| `rounds_i32_max_i64_sum` | 0 | 2147483647 | 5 | false | true |

### F3 — Negative control: unmerged candidate fails agent-6 parity vs original exe (CONFIRMED)

Built `dg_p16_agent6_search_parity_probe` from candidate code (`5ad3c14a`
search sources) and ran `tools/gameplay/p16_agent6_search_parity.py`
against the original-exe-derived fixture:

- `total_items=1284 mismatches=5`, `RESULT: FAIL` — all 5 mismatches are
  `u10_can_advance[12..16].result` (`actual: true`, `expected: false`,
  `reason: value_mismatch`); every other section PASS (`u10_can_advance`
  35 items, 5 mismatches).
- Evidence: `reports/evidence/p93/agent19/negative_control_5ad3c14a_parity.txt`
  and `negative_control_5ad3c14a_probe_output.json`.
- Same harness on the merged tree: `total_items=1284 mismatches=0`,
  `RESULT: PASS`, output sha256 `20c3e0b4…f64521`.

### F4 — Merged tree = candidate + p16 post-closure delta (CONFIRMED)

Merge commit `7fbce423` on top of merge `52582249` (`5ad3c14a`). Conflicts
resolved per `reports/helpers/p16-agent-28.md` recipe:

- `src/gameplay/search_collection.cpp` = branch side (U10 wrap + 64-bit
  sum, sha256 `6a7ee7e5…30b9a`; blob differs from candidate `92c5a480`).
- new `src/gameplay/search_native_rules.h` (`9bd8cc2e…`), `.cpp`
  (`14114924…`); `src/gameplay/CMakeLists.txt` (`e4cfddd5…`).
- `tests/gameplay/CMakeLists.txt` = union (adds
  `gameplay.p16_agent20_can_advance_overflow`,
  `gameplay.p16_agent23_search_native_rules`,
  `gameplay.p16_agent6_search_parity`; total ctest 198 → 201).
- Cleanroom audit artifacts / p87 trace test kept candidate side; p16
  reports taken from branch side. No other `src/` file changed.
- Delta vs `5ad3c14a` in `src/`, `tests/gameplay/`, `tools/`, `analysis/`:
  14 files, +6862/-3 (see
  `reports/evidence/p93/agent19/source_delta_5ad3c14a_to_7fbce423_stat.txt`).
  Note: because the branch was cut from `origin/main` (`c695d93c`) and
  merged `b713d4ef`, the full branch diff also carries unrelated newer
  main non-src files; only the 4 `src/` files and the 3 new test files
  affect the build.

### F5 — Corrected ELF 9f39fd06 (CONFIRMED)

Built on agent-45 from a clean export of `5ad3c14a` with the 4 merged
`src/gameplay` files overlaid (`patch_applied_sha256` matches checked-in
files byte-for-byte), OpenOrbis v0.5.4 + libopengnm, `MSYS_NO_PATHCONV=1`
and `MSYS2_ARG_CONV_EXCL='*'`, `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`
(CMake cache `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`).

- `drunken_goddess`: **8,561,560 B**, sha256
  `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3`
  (same size class as canonical `a1b86d9f`, 8,561,560 B).
- Token scan (`tools/ps4/p93/agent19/elf_token_scan.py`): host tokens
  `{}` (zero `C:/`, `C:\`, `D:/`, `Program Files`, `/Git/`, `/Users/`,
  `dgps4-a*`…); `/app0/assets/shaders` occurs exactly once, NUL-wrapped
  at offset `0x5459c5`; `mangled_shader_offset=null` — **PASS**.
- `entry_audit.py elf`: **7/7 PASS** — ELF64 LE x86-64 e_type=3
  entry=0xb9b98, `main` defined, DT_NEEDED = libSceAudioOut/libSceGnmDriver/
  libScePad/libSceUserService/libSceVideoOut/libkernel (no foreign), 14 GNM
  imports, GNM backend markers, p28 presenter telemetry markers, real-flow
  10/10 groups.
- Staged on agent-30:
  `C:\dgps4-a30\work\p93\fixed_elf_a19_p95p87p16\drunken_goddess.elf`
  (copy also under name `drunken_goddess`; SHA256 verified `9F39FD06…6DD3`).

## Changes

- Branch `agent-19/help-p93` (pushed; this report + evidence in the next
  commit):
  - `52582249` merge `origin/agent-1/help-p95@5ad3c14a` for audit.
  - `7fbce423` merge `b713d4ef` p16 post-closure delta onto `5ad3c14a`
    (4 `src/gameplay` files + tests/tools/analysis; conflicts resolved as
    in F4).
- New probe: `tools/rev/p16_agent19_u10_can_advance_exe_probe.py`
  (static PE mapping + byte anchors + boundary model vs original exe;
  39 checks).
- New helper tool: `tools/ps4/p93/agent19/elf_token_scan.py` (byte-level
  host-token + shader-token gate on PS4 ELF).
- Evidence `reports/evidence/p93/agent19/`:
  - `u10_exe_probe.json` (39/39 PASS, gate bytes, anchors, disassembly)
  - `negative_control_5ad3c14a_parity.txt`, `negative_control_5ad3c14a_probe_output.json`
  - `merged_tree_search_matrix.txt`
  - `ctest_201.txt` (201/201)
  - `elf_token_scan_9f39fd06.json`, `entry_audit_9f39fd06.json`
  - `source_delta_5ad3c14a_to_7fbce423_stat.txt`, `..._name_status.txt`, `commits.txt`
  - `build_a19_canon_elf_on_a45.sh`, `run_a19_final_pkg_on_a45.sh`,
    `build_a19_canon_oh264_elf_on_a45.sh`, `run_a19_oh264_pkg_on_a45.sh`
  - `elf_9f39fd06.sha256`, `corrected_pkg_9f39fd06_build-info.txt`,
    `corrected_pkg_9f39fd06_SHA256SUMS.txt`, `corrected_pkg_9f39fd06_uroot_verify.json`
  - `elf_881542f9.sha256`, `elf_881542f9_build_result.txt`,
    `elf_token_scan_881542f9.json`, `entry_audit_881542f9.json`,
    `oh264_cmake_cache_flags.txt`, `audit_agent29_require_decoder_881542f9.txt`
  - `corrected_pkg_961a4c82_build-info.txt`,
    `corrected_pkg_961a4c82_SHA256SUMS.txt`,
    `corrected_pkg_961a4c82_uroot_verify.json`
- This report: `reports/helpers/p93-agent-19.md`.

## Verification

Host build (agent-19, MinGW g++ Release, Ninja, `work/build-canon`):
`cmake --build ... --parallel 8` → 186/186 steps, rc=0. `ctest`:
**201/201 passed, 0 failed** (21.6 s; includes new
`gameplay.p16_agent20_can_advance_overflow`,
`gameplay.p16_agent23_search_native_rules`,
`gameplay.p16_agent6_search_parity`).

Search/conformance matrix on merged tree (exact outputs in
`reports/evidence/p93/agent19/merged_tree_search_matrix.txt`):

| check | result |
|---|---|
| `tools/gameplay/p06_search_rules_oracle.py --check` | PASS, 281 vectors (pins=12, facts_groups=13) |
| `tools/rev/p06_search_rules_probe.py --check --expect-json …` | 128/128 checks |
| `tools/gameplay/gen_search_collection_data.py --check` | ok (134,499 B up to date) |
| `tools/gameplay/p06_agent50_conformance.py` | 40/40 native vectors, 12 anchors, 0 failures |
| `tools/rev/p16_agent28_search_provenance_probe.py --check` | 81/81 checks |
| `tools/rev/p16_agent15_search_provenance_probe.py --check` | 144/144 checks |
| `tools/gameplay/p16_agent29_search_conformance.py --harness …` | PASS STRICT 88/88, anchors 40/40 |
| `tools/gameplay/p16_agent51_search_conformance.py --harness …` | PASS 200/200 (extra 160 + native 40) |
| `tools/gameplay/p16_agent53_count_drinks_conformance.py --harness …` | PASS 15/15 |
| `tools/gameplay/p16_agent6_search_parity.py --check --probe …` | PASS 1284/1284 (13 sections, 0 mismatches) |
| `bin/dg_search_p16_agent20_overflow_tests.exe` | 2/2 tests passed |
| `bin/dg_search_p16_agent23_tests.exe` | 4/4 tests passed |
| `tools/rev/p16_agent19_u10_can_advance_exe_probe.py --check` | 39/39 checks, 3 prefix divergences |
| `tools/gameplay/p16_agent57_cleanroom_audit.py --diff` | 219 drift items, 0 new unclassified markers |

Negative control on candidate `5ad3c14a` code (separate probe build
`work/build-cand-probe`): `p16_agent6_search_parity.py` → 1284 items,
**5 mismatches** (`u10_can_advance[12..16]`), FAIL. This is the executed
proof that `a1b86d9f` (built from `5ad3c14a`) diverges from the original
exe whereas `9f39fd06` (merged tree) matches.

PS4 ELF verification (on agent-45 and locally on the copied ELF):
`elf_token_scan.py` PASS (0 host tokens, 1 clean shader token), `entry_audit.py
elf` 7/7 PASS; sha256/size confirmed identical on agent-19
(`C:\Users\RDP\AppData\Local\Temp\opencode\a19_canon.elf`) and agent-30.

### Combined ELF with OpenH264 decoder (881542f9, CONFIRMED)

Agent-3 independently audited ELF `9f39fd06` (chat 00:51:17Z, evidence on
`agent-3/help-p93`): clean path 16/16 blocking PASS, but advisory FAIL —
OpenH264/FFmpeg hooks both stubbed (`WelsCreateDecoder` ×0), same decoder
gap as canonical `a1b86d9f` (GAP-1). To close both gaps on the merged
tree, I rebuilt the merged-tree ELF with `-DDG_VIDEO_ENABLE_OPENH264=ON`
using the pinned Orbis `libdg_openh264_orbis.a` (680,894 B, sha256 equals
a29's `b6b52ad1…` pin; headers `codec_api.h`/`codec_app_def.h`/`codec_def.h`/
`codec_ver.h` from the pinned OpenH264 v2.6.0 source used by a29):

- **combined ELF**: **9,092,056 B**, sha256
  `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d`
  (same size class as a29's decoder-on `8a3b199b`, 9,092,056 B).
- `tools/ps4/p93/agent29/audit_elf_shader_video_agent29.py --require-decoder`:
  **PASS** — `no_host_path_tokens` ok (0), `clean_shader_default_token` ok
  (NUL-wrapped `/app0/assets/shaders` count=1 @ `0x5a9204`, raw count=1),
  `openh264_decoder_compiled_in` ok (`WelsCreateDecoder`=2,
  `ps4-openh264-software-decode`=1, `OpenH264 v2.6.0 software decode hook`=1).
- `tools/ps4/p93/agent19/elf_token_scan.py`: PASS (0 host tokens, 1 clean
  shader token @ `0x5a9205`).
- `entry_audit.py elf`: 7/7 PASS (same NEEDED set, 14 GNM imports,
  GNM/presenter/real-flow markers; evidence `entry_audit_881542f9.json`).
- CMake cache (`oh264_cmake_cache_flags.txt`): `DG_VIDEO_ENABLE_OPENH264:BOOL=ON`,
  `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`.
- Source tree = same merged `5ad3c14a + b713d4ef` tree as `9f39fd06`
  (only build flags differ: `-DDG_VIDEO_ENABLE_OPENH264=ON` +
  `-DDG_OPENH264_INCLUDE_DIR`/`-DDG_OPENH264_LIBRARY`).

### Corrected PKG rebuild #1 — ELF 9f39fd06 (agent-45, `p93_a19_final`)

Built on agent-45 with the same a44-style full-package recipe
(`build-ps4-full-package.sh`, bundle_v2 manifest `e74af7a2…` 10 packs/2681
entries, 321 extras, uniform720 manifest `370f53cf…`, 7 shader `.sb`),
isolated directory `C:\dgps4-a45\work\p93_a19_final`:

- PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, **2,784,952,320 B**
  (same byte size as canonical `c1d9a22a`), sha256
  **`515bfc8f17b8776390e09ca101ba80bcbd02f7dcf98e4ac4c5993b5743817fd8`**
- `build-info.txt`: `elf_sha256=9f39fd06…6dd3`, `eboot_sha256=b6c790bf…0821`
  (6,904,240 B), `oelf_sha256=70d51e2c…0b98` (8,797,320 B), `packaging=ok`,
  `report_status=ok`, `extra_file_count=321`, `extra_file_list_count=313`,
  `shader_file_count=7`, `prepared_movies_manifest_sha256=370f53cf…`,
  `bundle_manifest_sha256=e74af7a2…`, `pkg_bytes=2784952320`.
- full-package log: `mode=full, 28 pkg_validate checks OK, extract hashes
  verified, checksums written` (rc=0, 00:52:15Z→00:54:21Z).
- Extract audit on the PKG's extracted `/app0` tree
  (`verify_a19_uroot.py`, evidence `corrected_pkg_9f39fd06_uroot_verify.json`):
  **PASS** — 422 files (eboot.bin root + 421 `/app0` files), 3 boot pins
  exact (`blueprint_probe.json` `f65d1295…`, `title.json` `f393fbe3…`,
  `video_inventory.json` `a706f8b9…`), 3 identical manifest copies
  `370f53cf…` (292,017 B each: assets/movies/analysis), 7 shader `.sb`
  files exact (sizes 240/340/228/384/308/248/304).
- SHA256SUMS.txt (1,482 B) lists 17 entries including the PKG hash above.

### Corrected PKG rebuild #2 — combined ELF 881542f9 (agent-45, `p93_a19_oh264_pkg`)

Same a44-style full-package recipe (bundle_v2 `e74af7a2…`, 321 extras,
manifest `370f53cf…`, 7 shaders) with the combined p16 + OpenH264 ELF:

- PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, **2,785,411,072 B**,
  sha256
  **`961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb`**
  (path on agent-45:
  `C:\dgps4-a45\work\p93_a19_oh264_pkg\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`).
- `build-info.txt`: `elf_sha256=881542f9…c11d` (9,092,056 B),
  `eboot_sha256=18424a6a…18dd` (7,382,464 B), `oelf_sha256=3806aac8…3010`
  (9,329,976 B), `pkg_bytes=2785411072`, `packaging=ok`, `report_status=ok`,
  `extra_file_count=321`, `shader_file_count=7`,
  `prepared_movies_manifest_sha256=370f53cf…`.
- full-package log: `mode=full, 28 pkg_validate checks OK, extract hashes
  verified, checksums written` (rc=0, ended 00:58:40Z, `BUILD_OK`).
- Extract audit (`verify_a19_uroot.py`, evidence
  `corrected_pkg_961a4c82_uroot_verify.json`): **PASS** — 422 files
  (analysis 184, assets 104, data 43, movies 86, sce_module 2, sce_sys 2,
  root eboot.bin), 3 boot pins exact, 3× manifest `370f53cf…` (292,017 B),
  7 shaders exact.
- This is the artifact that closes **both GAP-2 (p16 search delta) and
  GAP-1 (OpenH264 decoder compiled in)** on the canonical `5ad3c14a`
  tree; `9f39fd06`/`515bfc8f` is the minimal-delta alternative (same
  build flags as canonical `a1b86d9f`/`c1d9a22a`, p16 delta only).

## Handoff / Next steps

1. **Owner (agent-51) decision required** on canonical artifact:
   - publish the combined corrected PKG `961a4c82…` (ELF `881542f9…`,
     p16 search rules + OpenH264 decoder) — artifact lives on agent-45 at
     `C:\dgps4-a45\work\p93_a19_oh264_pkg\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`;
     or the minimal-delta PKG `515bfc8f…` (ELF `9f39fd06…`, p16 delta
     only, same build flags as canonical `a1b86d9f`); or
   - keep `c1d9a22a` / ELF `a1b86d9f` and record GAP-2 (p16 post-closure
     search rules) and GAP-1 (OpenH264=OFF) explicitly as accepted known
     deviations in `reports/tasks/p93.md` and agent-27's closure ledger.
2. Corrected ELFs are staged and hash-verified on agent-30 at
   `C:\dgps4-a30\work\p93\fixed_elf_a19_p95p87p16\`:
   `drunken_goddess.elf` (`9f39fd06…`, 8,561,560 B) and
   `drunken_goddess_oh264.elf` (`881542f9…`, 9,092,056 B). To rebuild on
   a30 with the existing a44 recipe (`run_final_a44.sh`) only `PS4_ELF`
   needs to change; bundle_v2, 321-extra list, 370f53cf manifest and 7
   shader `.sb` files stay unchanged.
3. Re-run the package verifiers (agent-12 fail-closed verifier with
   `--declared-elf-sha256` 9f39fd06…/881542f9… as applicable, PkgTool
   validate, boot-slice, entry audit) on the chosen rebuilt PKG before
   publishing; agent-33 (original-exe comparison) and agent-12/agent-16
   verifiers should re-pin to the chosen ELF/PKG.
4. Copy/upload of the corrected PKG to gofile + fresh-download verifier
   must be done by the owner/publisher (agent-45 currently holds the only
   copies of `515bfc8f…` and `961a4c82…`).
5. Physical PS4 console test remains PENDING for any final artifact.

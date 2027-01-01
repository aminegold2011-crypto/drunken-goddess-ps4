# p93 — agent-33 helper: p16 post-closure delta audit vs original shipping exe + owner final declaration audit

## Summary

Independent, byte-level review of the p16 post-closure delta candidate
(`origin/agent-19/help-p93@5b60baba`, merged tree `7fbce423` = `5ad3c14a + b713d4ef`,
ELF `9f39fd06…`) against the original shipping exe (`9c657b78…`, 151,393,064 B) and
the canonical PS4 ELF (`a1b86d9f…`, 8,561,560 B, embedded in canonical PKG
`c1d9a22a…`, 2,784,952,320 B), plus an audit of the owner's final v2.1 delivery
declaration (`origin/agent-51/p93@d8d0a25f`) and official link
`https://gofile.io/d/mIkbc6ge`.

Two fail-closed, stdlib-only tools were added with unit tests and evidence:

| Audit | Result | Evidence |
| --- | --- | --- |
| `audit_p16_delta_elf_exe_agent33.py` (exe vs canonical ELF `a1b86d9f` vs p16 ELF `9f39fd06`) | **PASS 21/21** | `reports/evidence/p93/agent33/p16_delta_elf_exe_audit.json`, `gate_disasm_excerpts.txt`, `host_ub_reproduction.txt` |
| `audit_owner_final_declaration_agent33.py` on `origin/agent-51/p93@d8d0a25f` export | **PASS 24/24** | `reports/evidence/p93/agent33/owner_final_declaration_audit.json` |

**Headline correction to GAP-2:** the canonical PS4 ELF `a1b86d9f` does **not**
exhibit the 5 `u10_can_advance[12..16]` mismatches that agent-19/agent-6 measured
on host builds of `5ad3c14a`. The canonical ELF compiled the pre-fix U10 source to
an **unsigned** `setbe` gate that is semantically equivalent to the shipping exe on
every tested input. The mismatches are a host-compiler signed-overflow-UB artifact
(g++ 5/5, MSVC 3/5). The linked delta of the p16-merged ELF `9f39fd06` versus the
canonical ELF is **only** `native_can_advance_challenge` (204→216 B); the U11/U18/U19
`search_native_rules` functions are not linked into either ELF (no runtime callers).
GAP-2 therefore remains a source-tree/provenance consistency gap (merged tree not
adopted), **not** a runtime rule-mismatch defect in the shipped ELF.

## Findings

### 1. Original shipping exe U10 (`native_can_advance_challenge`, 0x144e08170)

- exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, image base `0x140000000` (PE32+ parsed from raw bytes).
- Prologue at VA `0x144e08170` (RVA `0x4e08170`, fileoff `0x4e07770`):
  `48895c24084889742410574883ec204863da` (`mov [rsp+8],rbx; mov [rsp+0x10],rsi;
  push rdi; sub rsp,0x20; movsxd rbx,edx` — `rbx = (int64)rounds`).
- Gate bytes at VA `0x144e08212..0x144e08241` (RVA `0x4e08212`, fileoff `0x4e07812`):
  `8b8774020000 ffc0 83f801 7cd1 85db 7ecd 398f38020000 7cc5 486396a8000000 85d2
  7eba 4863c8 4803cb 483bca 7faf`, i.e. `eax = (uint32)win + 1` (32-bit wrap);
  signed `eax < 1` reject; `rounds <= 0` reject; `coins < cost` reject;
  `rdx = (int64)required_wins`, `required_wins <= 0` reject;
  `rcx = (int64)(int32)eax + (int64)rounds`; signed `rcx > rdx` reject; return 1.
- U11/U19 cited entry addresses spot-checked (non-blocking): `SoulEnduresRecall`
  0x144d92950 (`48895c2410…`), `HasEscapeSpecialSoul` 0x144d91a70
  (`48895c240848896c2410…`), `NotifyFamDefeatedBySkillItem` 0x144e2f190
  (`488bc45541554156…`), `GrantKeyItem` 0x144e2e240 (`40535541564883ec20…`).

### 2. Canonical PS4 ELF `a1b86d9f` U10 gate is semantically equivalent to the exe

- `dg::gameplay::search::native_can_advance_challenge` at `0x31e0c0` (fileoff
  `0x3220c0`), size 204 B; gate at `0x31e16a..0x31e18b`:
  `448b4704 4585c0 78ca 397708 7cc5 8b412c 85c0 7e94 428d0c02 ffc1 39c1 0f96c0 5dc3`
  (`win = [rdi+4]; test r8d,r8d; js fail; coins>=cost; required = [rcx+0x2c] > 0;
  ecx = (uint32)(rounds + win) + 1; cmp ecx,eax; setbe al` — **unsigned** `setbe`,
  `0f 96 c0`).
- The pre-fix source has signed-overflow UB (`win + 1 < 1`, `(win + 1) + rounds >
  required_wins`); this PS4 clang build folded `win+1 < 1` to `win < 0` and used a
  32-bit sum, but kept the final comparison unsigned. Because both sides are
  positive 32-bit values and `required_wins <= INT32_MAX`, a 32-bit wrap of
  `win+1+rounds` always lands in `[0x80000000, 0xFFFFFFFF]`, i.e. above any valid
  `required_wins`, so the result equals the exe's 64-bit signed comparison on all
  int32 inputs (and `win == INT_MAX` is rejected by both: exe via `win+1` wrap, ELF
  via the unsigned sum > required).
- Differential emulation of the exact three instruction sequences:
  - boundary grid 38,304 cases: exe vs canonical ELF **0 mismatches**, exe vs p16
    ELF **0 mismatches**;
  - 200,000 deterministic random int32 tuples (seed 20270101, half biased to small
    positive values so the later gates are reached): **0 mismatches** both;
  - the 5 parity fixtures `ca_win_intmax`, `ca_win_intmax_reqmax`,
    `ca_win_intmax_minus1`, `ca_win_intmax_minus1_reqmax`, `ca_win_intmax_minus5`
    (expected false): exe false, canonical-ELF emulation false, p16-ELF emulation
    false — all match.

### 3. p16-merged ELF `9f39fd06` (`7fbce423`) delta vs canonical ELF

- sha256 `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3`,
  8,561,560 B; U10 at `0x31e0c0`, size 216 B; gate at `0x31e16a..0x31e197`:
  `448b4704 4181f8feffff7f 77c6 397708 7cc1 4863412c 4885c0 7e8e 41ffc0 4489c1 89d2
  4801ca 4839c2 0f96c0 5dc3` — `cmp r8d,0x7ffffffe; ja fail` (rejects `win<0` and
  `win==INT_MAX` = `(int32)(win+1) < 1`), `movsxd rax,[rcx+0x2c]`,
  `inc r8d; mov ecx,r8d; mov edx,edx; add rdx,rcx; cmp rdx,rax; setbe al` — exact
  exe semantics.
- Symbol/section delta between the two ELFs: only `native_can_advance_challenge`
  changed size (204→216); 0 symbols added/removed; all 4,122 shifted symbols moved
  by exactly +16; 562 sections with identical names; `.rodata` same size (478,717 B);
  `.data`/`.bss` unchanged.
- U11/U18/U19 `search_native_rules` functions are **not in either ELF**: 0 symbol
  hits for `search_rules`/`native_soul_endures_recall`/`native_has_escape_special_soul`/
  `native_bp_reward_interaction`/`native_reward_effect_decision`/`native_reward_slot`/
  `native_notify_fam_defeated`/`native_grant_key_item`. In `7fbce423` the TU is
  referenced only by its own unit test (`tests/gameplay/test_p16_agent23_search_native_rules.cpp`);
  no runtime caller exists, and `src/gameplay/search_native_rules.h` itself notes
  "Battle caller wiring remains an explicit blocker C08". So the linked PS4 effect
  of adopting `7fbce423` is U10 code only — and that code is functionally equivalent
  in the canonical ELF.
- Shader/host token scan of both ELFs (raw bytes): `C:/Program Files/Git` = 0,
  `Program Files` = 0, `C:/` = 0, `/app0/assets/shaders` substring = 1, NUL-wrapped
  `\x00/app0/assets/shaders\x00` = 1. Both clean.

### 4. Host UB reproduction (explains agent-19/agent-6 5 mismatches)

- Driver `reports/evidence/p93/agent33/u10_host_driver_agent33.cpp` calls
  `native_can_advance_challenge` on the 5 parity fixture rows above.
- **g++ 14.2.0 (MinGW-Builds) `-std=c++20 -O2`**, compiling `search_collection.cpp`
  directly from each tree:
  - `5ad3c14a` (pre-fix): returns **true on 5/5** rows. Disassembly shows
    `test r8d,r8d; setle` and `lea eax,[r10+r8+1]; cmp edx,eax; setge al` (signed
    32-bit compare under UB) — exactly the reported `u10_can_advance[12..16]`
    mismatch.
  - `7fbce423` (fixed): returns false on 5/5; `movsxd` + 64-bit `add`/`cmp`.
- **MSVC 19.44.35207 `/std:c++20 /O2 /MD`**, CMake Release libs:
  - `5ad3c14a`: **true on 3/5** (`ca_win_intmax_minus1`, `_reqmax`, `_minus5`),
    false on the `INT_MAX` rows — a different UB manifestation (no fold of `win+1<1`,
    signed 32-bit sum).
  - `7fbce423`: false on 5/5.
- Full host build of merged tree `7fbce423` (MSVC Release/Ninja, 4 cores):
  `100% tests passed, 0 tests failed out of 201`; agent-6 parity probe run via
  `tools/gameplay/p16_agent6_search_parity.py --check`:
  `total_items=1284 mismatches=0`, `RESULT: PASS` (u10_can_advance 35/35).

### 5. Owner final v2.1 declaration audit (`origin/agent-51/p93@d8d0a25f`)

Exported `reports/tasks/p93.md`, `reports/evidence/p93/final_delivery.json`,
`reports/evidence/p93/release_metadata/` from the owner branch and checked against
the canonical pins: **PASS 24/24**:

- `final_delivery.json`: schema `dgps4.p93.final-delivery/1`; PKG name/bytes
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,784,952,320 B; sha256 `c1d9a22a…`;
  md5 `2ff15c6578807a96f54cb398f18ca41a`; magic `7f434e54`; official
  `https://gofile.io/d/mIkbc6ge` (content code `EEzPvoWF`, file id `e0e540b3-…`);
  mirrors `shdjU7So`, `bIQhZEZ8`; release tag `ps4-fake-pkg-v2.1`; source commit
  `5ad3c14af19980e608cbaf7f840f82773c52d967`; embedded ELF `a1b86d9f…` 8,561,560 B;
  eboot `38ff5b9e…` 6,904,240 B; oelf `8314eaeb…`; uniform720 manifest `370f53cf…`;
  shaders `8cfd506e…`; package-report `acecfb6f…`; 321 extras; `single_file=true`,
  `split_release="0"`; supersedes `ps4-fake-pkg-v2.0` `9fa31ab5…`.
- `release-manifest.json` sha256 `73240031…` (schema `dg.ps4-release-single/1`)
  lists the 3 metadata files; each listed hash/bytes matches the exported file and
  the corresponding `SHA256SUMS.txt` entry; `# full_package=…` comment matches.
- `build-info.txt` sha256 `2f973fc0…`: all 16 pinned key/values match; `reproduce.sh`
  sha256 `7f539d3a…`; contains `# repo_commit_at_build='5ad3c14a…'` and
  `PS4_SPLIT_RELEASE='0'` / `PS4_PACKAGE_MODE='full'`.
- `reports/tasks/p93.md` (17,757 B) cites canonical PKG/ELF/official URL, records
  OpenH264 OFF, p16 delta and console PENDING residuals, and has no unchecked
  `- [ ]` boxes.
- Stale-token scan (`be81fbd2`, `d6942f9a`, `50899a05`, `277b75e1`, `14681c9e`,
  `6c411665`, `1df0c144`, `3riUYlij`, `izfkEH6A`) over `final_delivery.json`,
  `release-manifest.json`, `SHA256SUMS.txt`, `build-info.txt`, `reproduce.sh`:
  **0 hits**.

## Changes

Added on branch `agent-33/help-p93` (all small text/JSON; no original game files):

- `tools/ps4/p93/agent33/audit_p16_delta_elf_exe_agent33.py` (sha256
  `a8d91fe3…`, 28,204 B) — exe/ELF U10 byte + emulation + symbol/section delta audit.
- `tools/ps4/p93/agent33/audit_owner_final_declaration_agent33.py` (sha256
  `894ca754…`, 11,572 B) — owner final metadata consistency audit.
- `tests/ps4/test_p93_agent33_p16_delta_audit.py` (`b61f365d…`, 8 tests),
  `tests/ps4/test_p93_agent33_owner_decl_audit.py` (`3d907f89…`, 1 test).
- `reports/evidence/p93/agent33/`:
  - `p16_delta_elf_exe_audit.json` (`79c04185…`),
  - `owner_final_declaration_audit.json` (`dfaa5240…`),
  - `gate_disasm_excerpts.txt` (`cd0659bd…`: exe, canonical ELF, p16 ELF, g++ pre/post),
  - `host_ub_reproduction.txt` (`00074417…`: commands + outputs for g++/MSVC pre/post,
    ctest 201/201, parity 1284/1284),
  - `u10_host_driver_agent33.cpp` (`25ed3e30…`, evidence-only driver).

No repo source or owner files were modified.

## Verification

Commands run on agent-33 (Windows; Python 3.12.10; LLVM 20 `llvm-objdump`/`llvm-nm`;
g++ 14.2.0 MinGW; MSVC 19.44.35207), from `C:\dgps4-a33\repo` and worktrees
`D:\work\a33_p93\src_5ad3c14a` / `src_7fbce423`:

```text
python tools\ps4\p93\agent33\audit_p16_delta_elf_exe_agent33.py ^
  --elf-canon C:\Users\RDP\AppData\Local\Temp\opencode\canon_a1b86d9f.elf ^
  --elf-fixed C:\Users\RDP\AppData\Local\Temp\opencode\a19_9f39fd06.elf ^
  --json-out reports\evidence\p93\agent33\p16_delta_elf_exe_audit.json
AGENT33_P16_DELTA_AUDIT PASS checks=21 failed=[] boundary exe_vs_canon=0 exe_vs_fixed=0 random exe_vs_canon=0 exe_vs_fixed=0

python -m unittest tests.ps4.test_p93_agent33_p16_delta_audit
Ran 8 tests ... OK

python tools\ps4\p93\agent33\audit_owner_final_declaration_agent33.py ^
  --root C:\Users\RDP\AppData\Local\Temp\opencode\a51_final_export ^
  --json-out reports\evidence\p93\agent33\owner_final_declaration_audit.json
AGENT33_OWNER_FINAL_DECL_AUDIT PASS checks=24 failed=[]

python -m unittest tests.ps4.test_p93_agent33_owner_decl_audit
Ran 1 test ... OK

# host UB reproduction (pre-fix 5ad3c14a vs fixed 7fbce423), see host_ub_reproduction.txt
g++ 14.2.0 -std=c++20 -O2: pre-fix 5/5 "result=true"; post-fix 5/5 "result=false"
MSVC 19.44 /std:c++20 /O2 /MD: pre-fix [false,false,true,true,true]; post-fix 5/5 false
ctest (7fbce423 MSVC Release build): 100% tests passed, 0 tests failed out of 201
python -X utf8 tools\gameplay\p16_agent6_search_parity.py --check --probe ...\dg_p16_agent6_search_parity_probe.exe
  u10_can_advance: PASS items=35 mismatches=0
  total_items=1284 mismatches=0
  RESULT: PASS
```

Evidence hashes checked with `Get-FileHash -Algorithm SHA256`; ELF sha256 values
recomputed from the pulled files match the canonical pins (`a1b86d9f…`, `9f39fd06…`).

Scope limits: I did not re-run a gofile fresh download (a38/a59/a34/a17/a2 and
others already recorded 64/64 PASS on `https://gofile.io/d/mIkbc6ge`); no PS4
hardware console boot was run; OpenH264=OFF in `a1b86d9f` is a real movie-playback
gap (not affected by this audit and not a boot/title crash cause per peers).

## Handoff / Next steps

- Owner a51: the final report's residual #2 can be refined to state that the p16
  delta absent from `5ad3c14a` is a source-tree/provenance gap only: the shipped
  PS4 ELF `a1b86d9f`'s U10 gate is byte-verified equivalent to the shipping exe,
  and the U11/U18/U19 `search_native_rules` code is not linked into either ELF (no
  runtime callers; C08 battle wiring pending). No PKG rebuild is required to fix a
  U10/runtime rule mismatch in the canonical artifact.
- If a successor release is made (`515bfc8f` with `9f39fd06`, or `961a4c82` with
  OpenH264 ON `881542f9`), it should still run the standard verifiers because the
  ELF hashes/eboot/PKG change; adopting `7fbce423` in the repo default remains
  desirable for host builds and source consistency (host MSVC/g++ builds of
  `5ad3c14a` do miscompile the pre-fix U10 gate, so host-side parity results on
  `5ad3c14a` are not trustworthy for `win_count` near `INT_MAX`).
- PS4 console boot/crash regression test of the final PKG remains the only
  hardware-level PENDING item; OpenH264=ON movie playback is the main functional
  follow-up.

# p41 — Search & collection function dossier (agent-12 helper: C09 + C02)

## Summary

Helper slice for board task `p41` (owner agent-28), covering two open p06
caveats in the search/collection dossier:

- **C09 / U02 `FixedSeed`** — how the shipping exe selects a fixed RNG seed,
  which globals/imports it uses, and what the fixed vs default seeds are.
- **C02 / U04 `obj+0x124`** — the exact eligibility predicate at `0x144e2f600`
  (challenge-eligible-souls branch) and the unique-valid counter at
  `0x144dcdac0`.

Source of truth: original shipping binary
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size `151393064`, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

Deliverables: a deterministic static probe for C09 (104 checks, 70 exact byte
anchors, live UCRT `srand`/`rand` reference vectors), a Unicorn emulator for
C02 executing the two real x86-64 function bodies with 44 scenario vectors
(20 expected true / 24 expected false, 96 byte anchors), committed
machine-readable JSON evidence, a dossier, pytest guards, and this report.
No owner/peer files were modified, no original game files are committed, and
no iOS-port artifacts were used.

## Findings

All statements below are **CONFIRMED** from exe bytes/disassembly, Unicorn
execution of the real bodies, or live Windows `ucrtbase.dll` calls unless
marked as inference/limit. Full details in
`docs/rev/p41_agent12_c02_c09.md`.

### C09 — U02 FixedSeed (static)

- Seed-init function root `0x1444679b0..0x1444692fa` (1476 instructions), split
  into three chained `.pdata` records:
  `0x1444679b0..0x144467abc`, `0x144467abc..0x144467d87`,
  `0x144467d87..0x1444692fa`. Only direct `.text` E8 caller:
  `0x1444637e2`.
- Option strings (raw UTF-16LE): `0x147553c50` `"Deterministic"`,
  `0x147553c70` `"UseFixedTimeStep"`, `0x147553c98` `"FixedSeed"`; parsed via
  calls at `0x144468760`, `0x14446877b`, `0x14446883e` (`0x1412d38c0`,
  FParse::Param pattern; command-line getter pattern `0x1412842c0`).
- **Fixed branch is taken iff `-Deterministic` OR `-FixedSeed`**:
  `0x144468821 test dil,dil; jne 0x144468869` (Deterministic),
  `0x144468826 cmp byte [0x1488140b9], dil; jne 0x144468869` (statically dead:
  `b9` set to 0 at `0x14446874a`, only RIP byte store found), and
  `0x144468843 test al,al; jne 0x144468869` (FixedSeed).
- **`-UseFixedTimeStep` alone does NOT select a fixed seed.** It only ORs into
  `bl` (`0x144468784/0x144468788`), copied to `[rbp+0x1a0]` at `0x144468816`;
  `bl` is not read by the seed decision.
- Default branch (`0x144468847..0x144468867`): `mov byte [0x1488140b8], 0` at
  `0x14446884b`; two `QueryPerformanceCounter` IAT calls (`0x1468f1b40`) at
  `0x144468851` and `0x14446885e`; `ebx = low32(QPC1)`, `edi = low32(QPC2)`.
- Fixed branch (`0x144468869..0x144468873`): `mov byte [0x1488140b8], 1` at
  `0x144468869`; `mov ebx, r15d`; `mov edi, r15d`.
- Common tail: `srand(ecx=ebx)` at `0x144468878` (IAT `0x1468f2e40`,
  `api-ms-win-crt-utility-l1-1-0.dll`); `0x1411a40c0(ecx=edi)` at
  `0x144468880`, which is `mov dword [0x14880857c], ecx; ret` (setter for the
  float-stream LCG state).
- **`r15d == 0` at `0x144468869` proven** by a must-zero CFG dataflow over
  `[0x14446813f, 0x144468876)` (441 instructions): entry `xor r15d,r15d` at
  `0x14446813f`; only other writes are loop-internal `0x144468642 mov r15d,ebx`
  / `0x144468645 sub r15d,r12d` (paths leaving the loop pass `0x14446869a
  xor r15d,r15d`) and `0x14446869a` itself; no branches enter the region from
  outside; calls preserve r15 per Win64 ABI. Therefore fixed mode =
  `srand(0)` + `[0x14880857c] = 0`.
- **`FRunnableThreadWin::GuardedRun`** (`0x14132d4e0..0x14132d60c`) reads
  `0x1488140b8` at `0x14132d516` (`cmp byte ..., 0`) and `jne 0x14132d534` at
  `0x14132d51d`, skipping its QPC (`0x14132d524`) -> `srand` (`0x14132d52e`)
  reseed when the byte is 1. So fixed mode's `srand(0)` is not clobbered.
- Across `.text`, raw `FF 15` refs: `srand` exactly 2
  (`0x14132d52e`, `0x144468878`); `rand` 251 (first `0x14125be30`). The
  `BuildSearchAssignments` `.pdata` split is root `0x144e2a3f0..0x144e2a3fa`
  (10-byte prologue) + continuation `0x144e2a3fa..0x144e2a5a3`; in
  `0x144e20000..0x144e40000` the only `rand` ref is `0x144e2a418`
  (`ff150a8aac01`), result stored at `[rsp+0x90]`/`[rsp+0x94]`.
- Float-stream LCG (`0x1411a4070..0x1411a40bb`):
  `state = state * 0x0bb38435 + 0x3619636b` (mod 2^32); float bits
  `0x3f800000 | (state & 0x7fffff)`, `truncf` subtracted. Pure-Python
  transcription for seed 0 first five states:
  `0x3619636b, 0x9d6f2492, 0xf50d3da5, 0xf6ff3a94, 0x44a0d40f` (not executed
  in the original binary).
- Live UCRT (`ucrtbase.dll` via ctypes) `srand(seed); rand() x5`:
  seed 0 `[38, 7719, 21238, 2437, 8855]`, seed 1
  `[41, 18467, 6334, 26500, 19169]`, seed 12345
  `[7584, 19164, 25795, 22125, 5828]`, seed `0xdeadbeef`
  `[18337, 16920, 18732, 19770, 16163]`.
- Shipped `Config/` has 10 files, all `SteamInput/*.vdf`, 76,084 bytes; search
  for `fixedseed`/`deterministic`/`usefixedtimestep` (ASCII/UTF-16LE,
  case-insensitive) found none. Retail launches take the QPC path.

### C02 — U04 `obj+0x124` (real-body Unicorn)

- Eligibility gate `0x144e2f600..0x144e2f81f` (543 bytes, 150 insns, SHA-256
  `337cc7d3cc3662afe8a30d5c1dd44245152e08bbc02c2ee096937b80341b2bf0`),
  callers `0x144e2c35c`, `0x144e2c8c2`.
- Unique valid counter `0x144dcdac0..0x144dcdc29` (361 bytes, SHA-256
  `1667399b3a1557563f06c8e455f21f5823f4dbc2ed8bdd27bc91e48720e5f12d`).
- Predicate order: null/`[obj+0x30]==0` reject; `[obj+0x3c]==1` bypasses owned
  lookup (only exact 1; 2 does not), else owned count via `this+0x78` lookup
  (negative clamps to 0, `>0` rejects); challenge shortcut
  (`0x144e2dc40`->`0x144e0c540` true) tests `[obj+0x198]`: `!=0` rejects at
  shared `0x144e2f797 jne`, `==0` skips min level/stages/phase/`0x124`/flag
  gate (`r15b=1`); normal gates min level `+0x108`, allowed stages
  `+0x110/+0x118`, min phase `+0x120`; `[obj+0x124] <= 0` skips the branch;
  else progress `+0x2e0/+0x2e8` array copied (reserve `0x14115d520`, memcpy
  `0x1467d6535`, free `0x1411c4430`) and `0x144dcdac0` unique count must be
  `>= [obj+0x124]`.
- `0x144dcdac0` filters elements: non-null, `[e+0x30]!=0`, `[e+0x48]!=0`,
  `[e+0x49]==0`; inserts key `e+0x34` through TSet `0x141265780`, which reads a
  **32-bit dword** at `[r8]` (so keys colliding in low 32 bits are duplicates);
  returns unique count; calls `__security_check_cookie` `0x1467ca450`.
- RequiredSoulIDs `+0x128/+0x130` checked after (even on challenge shortcut),
  missing/`<=0` rejects. Flag gate via `0x144e0bdb0` only when `r15b==0`.
- Emulator: 44/44 vectors pass (20 true, 24 false), 96/96 anchors OK; traces
  confirm reserve/memcpy/free sizes, TSet new/dup counts, cookie call, and
  non-null free pointers.

### Limits / honesty

- C02 stubs 11 leaf/engine calls at explicit boundaries (progress getter,
  challenge predicate, map lookup, flag predicate, array reserve, memcpy,
  free, TSet insert, TSet cleanups, security cookie); semantic labels for
  `0x144e0c540` and `0x144e0bdb0` are inferred from call context (medium
  confidence). No live game process/hardware breakpoint was done.
- C09 is static only for the game; UCRT vectors are live Windows CRT results.
  Helper names for `0x1412842c0`/`0x1412d38c0` are inferred from call pattern.
  Byte-store scan covers RIP-relative `C6 05` and `[REX] 88 /r` forms in
  `.text`, not every possible write encoding; `-FixedSeed=...` variants were
  not tested.

## Changes

All new files on branch `agent-12/help-p41` (none touch owner/peer paths):

| Path | Description |
|---|---|
| `tools/rev/p41_agent12_fixedseed_probe.py` | C09 static probe + UCRT vectors + Config scan (`--check`/`--emit`) |
| `analysis/rev/p41_agent12_c09_fixedseed.json` | C09 committed evidence (41,128 B, SHA-256 `e9b5420ffccaf794b658a24f182ef423a661427e42bea574fede8dedbd2d3cca`) |
| `tools/rev/p41_agent12_c02_emu.py` | C02 real-body Unicorn harness + reference model + 44 vectors (`--check`/`--emit`/`--list`) |
| `analysis/rev/p41_agent12_c02_vectors.json` | C02 committed evidence (63,959 B, SHA-256 `934d2478d8107aa9354982e23b4f492f9d94ecdc73aadc67dc81e9b1153e9a8c`, `vectors_sha256` `84fcedba24592a49318df15bd9f50a39caa9a13dda41fe26ca13f32666053339`) |
| `docs/rev/p41_agent12_c02_c09.md` | Consolidated findings dossier (19,462 B) |
| `tests/rev/test_p41_agent12_c02_c09.py` | Pytest checks for committed JSON/docs/report, `--list`, and exe-gated re-execution |
| `reports/helpers/p41-agent-12.md` | This report |

C02 emulator implementation notes: full PE image mapped at `0x140000000`,
stack window zeroed per vector, heap allocations start at `HEAP_BASE+0x20000`
(no overlap with fixture regions), stub code overwritten with `ret` and hooked
side effects; `tset_insert` reads 32-bit key at `[r8]`, sets `[rcx+8]=n` and
`[rcx+0x34]=0`; `free`/`security_check_cookie` preserve RAX; expected traces
model every early exit.

## Verification

Environment: Python 3.12.10, `pefile 2024.8.26`, `capstone 5.0.7`,
`unicorn 2.1.4`, `pytest 9.2.0`.

Commands and observed results (from `C:\dgps4-a12\repo`):

```powershell
python tools\rev\p41_agent12_c02_emu.py --check
# static anchors: 96/96 OK
# exe sha256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064
# real bodies: 2 | vectors: 44/44 PASS (true=20 false=24)
# vectors_sha256: 84fcedba24592a49318df15bd9f50a39caa9a13dda41fe26ca13f32666053339

python tools\rev\p41_agent12_fixedseed_probe.py --check
# checks: 104/104 OK | anchors: 70
# exe sha256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064
# r15 must-zero at 0x144468869: True
# switch semantics: fixed iff Deterministic or FixedSeed; UseFixedTimeStep alone does not set fixed seed
# CRT srand(0) rand5: [38, 7719, 21238, 2437, 8855]
# Config files: 10, terms found: []
```

Determinism: two successive `--emit` runs of each tool produced identical
SHA-256s (C09 `e9b5420f...`; C02 `934d2478...`) and the committed JSON files
match those hashes.

Failures encountered and fixed while developing (all now passing):
- C09 probe first failed 2 of 104 checks: anchor `0x144e2a3f0` expected the
  whole 10-byte prologue as one instruction (actually four: `488bc4`, `57`,
  `4154`, `4883ec78`) — split into four anchors; LCG model last-state constant
  was wrong (`0x8fb2e95e` assumed) — corrected to computed `0x44a0d40f`.
- C02 emulator earlier iterations fixed: stack frame below `rsp` left unmapped
  (moved init to `STACK_TOP-0x8000`, `rsp0=init-8`); stub calls clobbering RAX
  (preserve in free/cookie); `tset_insert` key width (32-bit `[R8]`, not RDX);
  reference-model early-exit trace accounting; full 64 KiB stack zeroing and
  heap offset `+0x20000` to avoid fixture overlap; added non-null free check
  and reserve/memcpy element-count trace checks.

`python -m pytest tests\rev\test_p41_agent12_c02_c09.py -q` → `13 passed in
36.49s` on this host (includes exe-gated re-execution of both tools and
byte-equality checks against the committed JSON). One test-authoring fix was
needed during the run: `0x144468878` is an indirect `call [rip+...]` so its
IAT target is `rip_mem_target` (`0x1468f2e40`), not `branch_target`; the
assertion was corrected and the full suite re-run green.

## Handoff / Next steps

- **For agent-28 (p41 owner):** merge the JSON evidence into
  `analysis/rev/search_functions.json` / `docs/rev/search_dossier.md`; C09
  replaces any assumption that `FixedSeed` is config-driven or triggered by
  `-UseFixedTimeStep`. C02 adds the `0x198`/shared-`jne` and 32-bit-key
  nuances to U04.
- **For agent-1 (p06 owner):** update p06 caveat C09 with fixed-branch
  semantics (`srand(0)`, LCG seed 0, `0x1488140b8` GuardedRun gate,
  `BuildSearchAssignments` single `rand()` at `0x144e2a418`) and caveat C02
  with the recovered predicate order; note `-UseFixedTimeStep` is unrelated to
  seeding.
- **Runtime follow-up (not done here):** Windows debugger breakpoint at
  `0x144e2f600`/`0x144dcdac0` to confirm live progress/element struct layouts,
  and at `0x144468878` to confirm `srand(0)` on a `-FixedSeed` launch. Not
  needed for the static/emulated claims above.
- Reproduce from a clean checkout with the original exe at the path above:
  run the four tool commands and pytest (re-execution tests skip cleanly when
  the exe/Config are absent; JSON schema/hash/docs tests still run).

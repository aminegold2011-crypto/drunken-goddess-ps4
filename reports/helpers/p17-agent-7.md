# p17 - agent-7 helper: exe closure slice for FinishExecute, FamDefeatSealedOnCheer, BCS_ChobiContext accessors, CBS ctor defaults

## Summary

Independent shipping-exe closure slice on task `p17` (owner agent-3, branch
`agent-7/help-p17`, base `620561e`). New helper files only; no owner or peer
files were modified.

Scope was the residual p09 unknowns assigned to this helper slice:

| ID | Unknown | Outcome in this slice |
| --- | --- | --- |
| `P09_U10` | `CBS_Command_FinishExecute` native body | **Resolved.** Exact thunk, body, finish engine, post-exec, pump, reset, delayed-wait helper and BCS finish hook are decoded and checked against the shipping PE. |
| `P09_U4` | `BCS_ChobiCondition_FamDefeatSealedOnCheer` target `0x144d9cac0` | **Resolved chain; semantic names open.** Full null-checked object chain and class getter are decoded; the human names of `MGS+0xb8`, `obj+0x340` and byte `+0x121` are not statically bound. |
| `P09_U7` | `BCS_ChobiContext` condition accessor identity | **Resolved accessor graph; target object classes open.** Command/condition validators, context class/ctor, three weakptr target accessors, typed wrappers and six condition evaluators are decoded. The exact classes stored at context `+0x1e0/+0x1e8/+0x1f8` remain open. |
| `P09_U6` | Constructor / CDO defaults | **Native ctor defaults reconfirmed; cooked CDO dump open.** Six constructors' vtable stores and field defaults are independently decoded; cooked CDO values were not dumped. |

Deliverable probe performs **271** independent exe-derived checks with **0
failures**, regenerates the committed JSON byte-exactly under `--check`, and
the new unittest suite passes **11/11** tests.

## Findings

### Source verification

- Executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - Size: `151393064` bytes
  - SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Cross-reference dossier `analysis/gameplay/eventscript_vm_recovered.json`
  SHA-256 `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642`
  (used only for residual unknown IDs and condition names; all facts below
  are re-derived from the PE).
- Tools: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26. Probe follows
  `.pdata` RUNTIME_FUNCTION records and handles functions split into
  contiguous `.pdata` fragments. All addresses are VAs with image base
  `0x140000000`.

### P09_U10 - `CBS_Command::FinishExecute` (CONFIRMED)

Native function table at `0x147562800` (10 entries of `{ASCII name ptr, fn VA}`):

| Native name | VA |
| --- | --- |
| `BuildDetailsTitle` | `0x144480f80` |
| `Execute` | `0x144481480` |
| `FinishAfterSeconds` | `0x144481740` |
| `FinishExecute` | `0x1444817c0` |
| `FinishOnNextTick` | `0x1444817e0` |
| `GetContextAs` | `0x144481900` |
| `GetDebugLabel` | `0x144481ac0` |
| `GetDetailsChipColor` | `0x144481b80` |
| `GetInstance` | `0x144481c30` |
| `RunSectionThenFinish` | `0x144483850` |

`FinishExecute` thunk (`0x1444817c0`, 26 bytes, 7 insns, leaf/no pdata):
`mov rax,[rdx+0x20]; xor r8d,r8d; test rax,rax; setne r8b; add r8,rax;
mov [rdx+0x20],r8; jmp 0x144486980`. It advances the bytecode pointer at
`FFrame+0x20` by 1 iff non-null, then tail-jumps to the native body.

`FinishOnNextTick` thunk (`0x1444817e0`) has the identical 26-byte / 7-insn
prefix and tail-jumps to `0x1444869f0`, an 8-byte leaf
`xorps xmm1,xmm1; jmp 0x144486710`.

`FinishExecute` native body `0x144486980` (`.pdata` `0x144486980-0x1444869eb`,
107 bytes, 31 insns, single chunk):
- Returns immediately if `byte [cmd+0x4c] != 0`.
- Resolves weakptr at `cmd+0x30` through `0x141504aa0`; requires a non-null
  execution context `ctx`.
- Requires `dword [ctx+0x114] == dword [cmd+0x40]`,
  `dword [ctx+0x118] == dword [cmd+0x44]`, `qword [ctx+0xc8] == cmd`, and
  `byte [ctx+0x110]` in `{1,2}`.
- Sets `byte [cmd+0x4c] = 1`, loads `r8d = [cmd+0x40]`, `r9d = [cmd+0x44]`,
  and tail-jumps to `0x14448a680(ctx, cmd, r8d, r9d)`.
- Recorded fields: `0x40, 0x44, 0x4c, 0xc8, 0x110, 0x114, 0x118` (immediates
  `0x20, 0x30`).

Finish engine `0x14448a680` (`.pdata` `0x14448a680-0x14448a78a`, 266 bytes,
74 insns, single chunk):
- Calls in order: `0x141402360`, `0x14448a1d0`, `0x144488b70`, `0x1414d0a20`
  (GC AddRef / post-exec / resume pump / Release).
- Fields `0xc, 0xc8, 0x110, 0x114, 0x118, 0x128, 0x131`; immediates
  `0x10, 0x20, 0x10200000`; rip refs `0x14891bb00`, `0x14891bb08` (GC check).
- Contract: after GC-flag check and AddRef, validates `ctx+0x114 == r8d`,
  `ctx+0x118 == r9d`, `ctx+0xc8 == cmd`, and state `ctx+0x110` in `{1,2}`;
  sets `ctx+0x110 = 1`; if `ctx+0x131 == 0` clears dword `ctx+0x128`; calls
  post-exec `0x14448a1d0(ctx, cmd, generation, sequence)`; if true calls
  `0x144488b70(ctx)`; releases `ctx`.

Post-exec `0x14448a1d0` (282 bytes, 75 insns, 5 contiguous `.pdata` chunks
`0x14448a1d0-0x14448a1da`, `-0x14448a215`, `-0x14448a29c`, `-0x14448a2a9`,
`-0x14448a2ea`):
- Calls `0x141402360`, `0x144486310`, `0x144489b50`, `0x1414d0a20`,
  `0x144488c50`.
- Fields `0xc, 0x40, 0x44, 0x4c, 0x58, 0xb8, 0xc8, 0x110, 0x114`; immediates
  `0x10, 0x20, 0x10200000`; rip refs `0x14891bb00`, `0x14891bb08`.
- Contract: validates `cmd`, generation/sequence, sets `cmd+0x4c = 1`, calls
  reset helper `0x144486310(cmd)`, clears `ctx+0xc8`, sets `ctx+0x110 = 1`,
  dispatches leave listeners via `0x144489b50(ctx+0x58, ctx, cmd)`, releases,
  and returns 1 iff generation is unchanged, state is not 3/4, and either
  `ctx+0xb8 == 0` or `0x144488c50(ctx, generation) != 0`.

Resume pump `0x144488b70` (210 bytes, 55 insns, 3 contiguous `.pdata` chunks
`0x144488b70-0x144488b9f`, `-0x144488c2f`, `-0x144488c42`):
- Calls `0x141402360`, `0x14448b2d0`, `0x1414d0a20`.
- Fields `0xc, 0x110, 0x131, 0x132`; rip refs `0x14891bb00`, `0x14891bb08`.
- Contract: if reentrancy flag `ctx+0x131 != 0`, set `ctx+0x132 = 1` and
  return. Otherwise GC-check/AddRef, save and set `ctx+0x131 = 1`, loop
  `ctx+0x132 = 0; while (ctx+0x110 == 1 && 0x14448b2d0(ctx) != 0)`, repeat if
  `ctx+0x132 != 0 && ctx+0x110 == 1`, restore `ctx+0x131`, release.

Reset helper `0x144486310` (295 bytes, 82 insns, 7 contiguous `.pdata`
chunks through `0x144486437`): calls `0x141504aa0`, `0x142fb0e70`,
`0x142f3cdc0`, `0x142f42cc0`, `0x141177390`, indirect `[rax+8]`,
`0x141505fd0`, `0x141176cc0`; fields include `0x38, 0x4d, 0x50, 0x58, 0x68,
0x70, 0x78`.

Delayed-wait helper `0x144486710` (623 bytes, 148 insns, 4 contiguous `.pdata`
chunks through `0x14448697f`): calls reset `0x144486310`, weakptr resolve
`0x141504aa0`, `GetWorld` via indirect `[rax+0x170]`,
`0x14141a2a0`, weakptr assign `0x141502df0`, `0x142fb0e70`, `0x144485fc0`,
`0x144485d00`, `0x1411688d0`, `0x141166460`, `0x141168230`, `0x141161720`,
plus indirect timer/delegate calls; contains `mov byte ptr [rbx + 0x4d], 1`
and a RIP reference to `0x144486980` (FinishExecute body) as timer callback.
Fields include `0x4d, 0x50, 0x58, 0x135, 0x170`.

BCS finish hook `0x144d56700` (53 bytes, 14 insns, single `.pdata` chunk
`0x144d56700-0x144d56735`):
- If `byte [rcx+0x90] != 0`, tail-jump to `0x144d56560`.
- Otherwise set `byte [rcx+0x90] = 1`, call `0x144d56560`, then tail-jump to
  `0x144486980` (FinishExecute body). Recorded field `0x90`.

Structural-only (not lifted line by line, not needed for the FinishExecute
entry contract):
- `0x14448b2d0` (pump iteration, 1557 bytes, 413 decoded insns, end
  `0x14448b8e5`): fields `0xc, 0x10, 0x28, 0x30, 0x38, 0x40, 0x44, 0x4c, 0x50,
  0xc0, 0xc8, 0xf0, 0xf8, 0x100, 0x108, 0x10c, 0x110, 0x114, 0x118`; calls
  include indirect vtable `[rax]`/`[rax+0x50]`, `0x14448a2f0`, `0x14448ad50`,
  `0x1444886f0`, `0x1444882b0`, `0x144486260` and timer/world helpers.
- `0x144488c50` (pump post-step, 696 bytes, 162 decoded insns, end
  `0x144488f08`): calls `0x141402360`, `0x14447c820`, `0x141505fd0`,
  `0x144489c70`, `0x14447a580`, `0x1413ee610`, `0x141504aa0`, `0x1444886f0`,
  `0x141303e40`, `0x1414d0a20`; fields include `0x110, 0x114, 0x118, 0x128`.

### P09_U4 - `BCS_ChobiCondition_FamDefeatSealedOnCheer` target (CONFIRMED chain)

Evaluator `0x144d914a0` is a single-instruction leaf `jmp 0x144d9cac0`.

Target `0x144d9cac0` (`.pdata` `0x144d9cac0-0x144d9cb13`, 83 bytes, 25
insns):
- Returns false if argument `rcx == 0`, else calls vtable slot `[rax+0x170]`
  (`GetWorld`, confirmed `0x144487200` in earlier p09 work) and returns false
  if null.
- Calls `0x144d49b10(world)`; returns false if null.
- Reads `[result+0xb8]`, returns false if null; reads `[obj+0x340]`, returns
  false if null; returns `byte [obj+0x121] != 0`.
- Recorded fields: `0xb8, 0x121, 0x170, 0x340`.

Resolver `0x144d49b10` (127 bytes, 40 insns):
- Calls `0x144d01be0` (class lookup), `0x14141a2a0` (class/object check), then
  `0x144d01be0` again; fields `0x30, 0x38, 0x9e8`; loads
  `lea rcx, [rdi+0x9e8]` and tail-jumps `0x142f072e0` (subsystem lookup).
- `0x144d01be0` is the `BCS_MainGameSubsystem` class getter: UTF-16 name at
  `0x147915e60` = `BCS_MainGameSubsystem`, class slot `0x148afdf80`,
  secondary slot `0x148afdf88`, metadata `0x1478e77d0`, ctor wrapper
  `0x144d0f260`, class size immediate `0x6c8`; calls `0x1413ec640`,
  `0x1414edc40`.

**Remaining gap (explicit):** semantic property/class names for
`MGS+0xb8`, `object+0x340`, and byte `+0x121` are not statically bound by this
probe. Field offsets, null checks, and bool contract are confirmed.

### P09_U7 - `BCS_ChobiContext` accessor / weak-target graph (CONFIRMED graph)

Leaf dispatch wrappers (5 bytes, single `jmp`):
- `0x144d56740` -> `0x144d616a0` (command root/context accessor)
- `0x144d56780` -> `0x144d61720` (condition context accessor)

Validators (both 117 bytes, 36 insns, fields `0x10, 0x30, 0x38`):
- `0x144d616a0`: calls `0x144ce7f70`, `0x14141a2a0`, `0x144486a90`,
  `0x144ce7f70`.
- `0x144d61720`: calls `0x144ce7f70`, `0x14141a2a0`, `0x144487040`,
  `0x144ce7f70`.
- Both validate `BCS_ChobiContext` through class getter `0x144ce7f70`.

Context class:
- Getter `0x144ce7f70` (225 bytes, 42 insns): UTF-16 name at `0x1478b5670` =
  `BCS_ChobiContext`, class slot `0x148afcde8`, secondary slot `0x148afcdf0`,
  metadata `0x1478b0b70`, ctor wrapper `0x144ceec80`, class size `0x200`;
  calls `0x1413ec640`, `0x1414edc40`.
- Primary ctor `0x144ceec80` (144 bytes, 28 insns, bounded before
  `0x144ceed10`): calls base ctor `0x14447e9a0`, writes vtable `0x1478b5348`,
  initializes `0x1b4 = 0x80`, `0x1b8 = 0xffffffff`, and zeroes/initializes
  `0x188, 0x190, 0x1a8, 0x1b0, 0x1bc, 0x1c8, 0x1d0, 0x1d8, 0x1e0, 0x1e8,
  0x1f0, 0x1f8`.
- Secondary ctor `0x144ceed10` (59 bytes, 18 insns): calls base ctor
  `0x142ef1070`, writes vtable `0x1478b5bd0`, zeroes `0x38, 0x40, 0x48,
  0x50`.

Weakptr/typed accessors:
- Weak context gate `0x144d56750` (41 bytes, 13 insns): calls `0x141504aa0`
  (weakptr resolve), field `0x135`, displacement immediate `0x30`; checks
  `byte [resolved+0x135] != 0`.
- Weak target resolvers (12-byte leaves, 2 insns each) all tail-jump to
  `0x141504aa0`:
  - `0x144d56ca0`: `add rcx, 0x1e0` (target A)
  - `0x144d56dc0`: `add rcx, 0x1e8` (target B)
  - `0x144d56d30`: `add rcx, 0x1f8` (target C)
- Typed wrappers:
  - `0x144d56c10` (121 bytes, 36 insns): fields `0xc, 0x5d, 0xb8`, resolves
    weakptr `0x141504aa0`, GC/class validity check on byte `[obj+0x5d]`, returns
    `[obj+0xb8]`.
  - `0x144d56cb0` (121 bytes, 36 insns): fields `0xc, 0x5d, 0xb0`, same pattern
    returning `[obj+0xb0]`.
  - `0x144d56d40` (128 bytes, 38 insns): fields `0xc, 0x5d, 0x60`; immediate
    `0x1e8`; resolves `ctx+0x1e8` via `0x141504aa0`, validates, then resolves
    weakptr `[obj+0x60]` via a second `0x141504aa0` call.
  - `0x144d56ae0` (293 bytes, 85 insns): fields `0xc, 0x5d, 0x60, 0x1e8, 0x2e8`;
    resolves `ctx+0x1e8`, calls vtable slot `[rdx+0x2e8]`, re-resolves through
    `0x141504aa0` (4 call sites), reads `[obj+0x60]`.

Condition evaluators (all 16 insns / 50 bytes when comparing, 14 insns / 46
bytes when `movzx`):

| Condition class | Evaluate VA | Accessor | Read | Contract |
| --- | --- | --- | --- | --- |
| `BCS_ChobiCondition_BarDrinkUsed` | `0x144d90970` | `0x144d56dc0` (`ctx+0x1e8`) | `byte [obj+0x212]` | nonzero |
| `BCS_ChobiCondition_SearchResumed` | `0x144d92880` | `0x144d56dc0` (`ctx+0x1e8`) | `byte [obj+0x1f0]` | nonzero |
| `BCS_ChobiCondition_FamRoomDocumentsRead` | `0x144d91630` | `0x144d56dc0` (`ctx+0x1e8`) | `byte [obj+0x211]` | nonzero |
| `BCS_ChobiCondition_NewGame` | `0x144d924e0` | `0x144d56d30` (`ctx+0x1f8`) | `byte [obj+0x198]` | zero-extended value |
| `BCS_ChobiCondition_AfterRetry` | `0x144d90910` | `0x144d56d30` (`ctx+0x1f8`) | `byte [obj+0x199]` | zero-extended value |
| `BCS_ChobiCondition_LevelAdvanced` | `0x144d92410` | `0x144d56ca0` (`ctx+0x1e0`) | `byte [obj+0x45a]` | zero-extended value |

Each evaluator calls `[0x144d56780, accessor]` in that exact order and has a
single memory-field offset equal to its read byte offset.

**Remaining gap (explicit):** exact classes/identities of the objects reached
through context weak fields `+0x1e0` (target A: also reads `+0xc0`, `+0x45a`,
`+0x66b`, and `[+0xb0]/[+0xb8]`), `+0x1e8` (target B: `+0x1f0`, `+0x211`,
`+0x212`, weak `+0x60`, vtable slot `+0x2e8`), and `+0x1f8` (target C:
`+0x198`, `+0x199`) remain unbound. A scan of all 5059 direct call sites of
weakptr assign `0x141502df0` in `.text` found only 3 sites with a preceding
`lea` of `+0x1e0/+0x1e8/+0x1f8` (`0x1426b4064`, `0x1426b8f64`, `0x144f634c9`),
all unrelated locals/objects; no direct assignment site into
`BCS_ChobiContext` was found.

### P09_U6 - native ctor defaults (CONFIRMED, CDO not dumped)

All six constructors begin with allocation helper `0x1414f2300`, then call
their base ctor and store a vtable pointer plus immediate/zero defaults:

| Class | Ctor VA | Insns / `.pdata` bytes | Base ctor | Vtable | Native defaults |
| --- | --- | --- | --- | --- | --- |
| `CBS_Command_Wait` | `0x14448f1b0` | 14 / 54 | `0x14447e910` | `0x147564a20` | dword `+0x80 = 0x0` (`Seconds = 0.0f`) |
| `CBS_Command_Weight` | `0x14448f210` | 17 / 70 | `0x14447e910` | `0x147564d28` | dword `+0x80 = 0x3f800000` (`Weight = 1.0f`); qword `+0x88 = 0`, `+0x90 = 0` |
| `CBS_Condition_ArgInt` | `0x14448f390` | 17 / 56 | `0x14447e970` | `0x147565610` | qword `+0x38 = 0`; byte `+0x40 = 0`; dword `+0x44 = 0` |
| `CBS_Condition_ResultIndex` | `0x14448f6f0` | 15 / 55 | `0x14447e970` | `0x147566188` | byte `+0x38 = 0`; dword `+0x3c = 1` |
| `CBS_Command_Jump` | `0x14448e430` | 18 / 73 | `0x14447e910` | `0x1475637f0` | qwords `+0x80/+0x88/+0x90 = 0`; byte `+0x98 = 0` (`bBackward = false`) |
| `CBS_Condition_Random` | `0x14448f660` | 14 / 51 | `0x14447e970` | `0x147565ea8` | dword `+0x38 = 0x3f000000` (`prob = 0.5f`) |

Note `0x14448f390`, `0x14448f6f0`, `0x14448f660` are **CBS_Condition**
derivatives, not commands; the probe names them accordingly.

**Remaining gap (explicit):** cooked CDO serialized values for these classes
were not dumped. The native constructors above are the authoritative defaults
for runtime-constructed objects; cooked CDO overrides remain unverified.

### Auxiliary schema cross-check (temporary, NOT committed, NOT part of exe probe)

A timeboxed CUE4Parse usmap dump was generated into
`C:\Users\RDP\AppData\Local\Temp\p17_a7\extra_schema.json` (49,982 bytes,
SHA-256 `79fc8db404f5ca6093f4311d2585fc077f50fdb0f346a29245eaed455094b2fb`;
generated from the shipping exe, usmap SHA-256
`d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`, 12
classes / 3 enums; generator string in dump:
`tools/gameplay/p17_agent2_schema_dump`, CUE4Parse `1.2.2.202612`). It was
used only as auxiliary context and is not committed or required by the probe:

- `BCS_ChobiContext` super is `CBS_ExecutionContext`, with **0 own
  UPROPERTYs** and 6 total (`NamedObjects`, `WorldContextObject`,
  `OptionalObject`, `Args`, `ResultTag`, `ResultIndex`). Therefore the weak
  fields `+0x1e0/+0x1e8/+0x1f8` are native-only non-reflected members, which
  explains why schema PDBF/reflection offsets do not name them.
- `BCS_MainGameSubsystem` has 52 own properties / 55 total (including
  `MainGameDirector`, `Player`, `Bartender`, `CurrentPhase`, `Board`,
  `MainGameRule`, `CurrentFamSkill`, `bIsEventScene`,
  `bLevelAdvancedOnThisStart`, `FamRuleGauge`), but property offsets are not
  bound to `+0xb8/+0x340/+0x121` by this dump.
- `CBS_Condition` exposes only `bNegate` and `ActiveInstance`; `CBS_Command`
  exposes only `RequiredContextClass`, `ActiveInstance`, `TimerWorld`. The
  derived condition fields (`Key`/`Op`/`Value` for ArgInt, `Op`/`Value` for
  ResultIndex, `Rank`/`prob` for Random) are absent from the usmap; the native
  ctor offsets remain the source of truth.

## Changes

New files only (branch `agent-7/help-p17`, base `620561e`):

- `tools/gameplay/p17_agent7_exe_closure_probe.py` (1088 lines) —
  deterministic pefile+capstone probe with `--build` and `--check`; verifies
  exe size/SHA-256, walks `.pdata`, decodes the U10/U4/U7/U6 functions, emits
  deterministic JSON.
- `analysis/gameplay/p17_agent7_exe_closure.json` (74,661 bytes, SHA-256
  `2195734f5fe8d0e3d003f9c58d66e35dbf48628702ad060c7716252f63ef4c86`) —
  closure manifest schema `p17_agent7_exe_closure/v1`, 271 checks, 0 failures,
  explicit `remaining` gaps per section.
- `tests/gameplay/test_p17_agent7_exe_closure.py` (273 lines, 11 tests) —
  asserts manifest scope/hashes, U10 table/thunk/body/engine/hook, U4 chain,
  U7 accessor graph and six condition evaluators, U6 ctor defaults, explicit
  remaining gaps, and re-runs `--check`.
- `reports/helpers/p17-agent-7.md` — this report.

No owner files, no peer helper files, no game binaries, and no generated
temporary schema/usmap files were committed.

## Verification

All commands run from `C:\dgps4-a7\repo` on branch `agent-7/help-p17`:

1. Build manifest (initial iteration had 15 probe check failures due to an
   incomplete expected native-table count, false-positive stack/rip field
   extraction, and un-trimmed contiguous `.pdata` groups; all were corrected
   by extending the table to 10 entries, excluding `rsp`/`rbp`/`rip` field
   matches, and bounding helpers at explicit end VAs):

   ```text
   python tools\gameplay\p17_agent7_exe_closure_probe.py --build
   wrote analysis/gameplay/p17_agent7_exe_closure.json (74661 bytes, sha256 2195734f5fe8d0e3d003f9c58d66e35dbf48628702ad060c7716252f63ef4c86)
   checks=271 failures=0 closure_sections=4
   ```

2. Byte-exact regeneration check:

   ```text
   python tools\gameplay\p17_agent7_exe_closure_probe.py --check
   OK analysis/gameplay/p17_agent7_exe_closure.json sha256 2195734f5fe8d0e3d003f9c58d66e35dbf48628702ad060c7716252f63ef4c86
   checks=271 failures=0 closure_sections=4
   [p17-agent7-check] OK
   ```

3. New unittest suite:

   ```text
   python -m unittest tests.gameplay.test_p17_agent7_exe_closure -v
   Ran 11 tests in 15.713s
   OK
   ```

4. Regression checks against owner/p09 baseline:

   ```text
   python tools\gameplay\verify_eventscript_vm_recovered.py
   VERIFY PASS: 134/134 checks passed

   python -m unittest tests.gameplay.test_eventscript_vm_recovered -v
   Ran 15 tests in 0.928s
   OK

   python -m unittest tests.gameplay.test_p17_agent2_layout_closure tests.gameplay.test_p17_agent36_bcs_state_handlers -v
   Ran 26 tests in 12.537s
   OK
   ```

5. Exe identity re-verified inside every probe run: size `151393064`,
   SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
   dossier SHA-256
   `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642`.

## Handoff / Next steps

- **U10 (`FinishExecute`)** is closed for the native entry/body contract. If
  full tick-queue fidelity is later needed, lift `0x14448b2d0` (413 insns) and
  `0x144488c50` (162 insns) line by line; note `0x14448b2d0` includes indirect
  vtable dispatch (`[rax]`, `[rax+0x50]`) and is the command-dispatch loop
  called from the resume pump. Agent-40's independent p41 chat report also
  cites `0x14448b2d0`/`0x14448a1d0`/`0x14448a260`/`0x14448a27b` for the
  `RunScript` failure path, consistent with the map here.
- **U4 semantic names:** next probe should attach a debugger breakpoint at
  `0x144d9cae4`/`0x144d9caf0` and print `UObject::GetClass()`/name for
  `MGS+0xb8` and the object at `+0x340`, or map UClass property offsets in the
  exe registration block and correlate with the 52 `BCS_MainGameSubsystem`
  schema properties. Until then, only the structural chain and bool contract
  should be treated as confirmed.
- **U7 target classes:** set hardware watchpoints on
  `BCS_ChobiContext+0x1e0/+0x1e8/+0x1f8` during a real `/Script` or a
  representative game phase, or trace writes to the context object in the
  native game code, to identify the classes for targets A/B/C. The usmap has
  no properties for these fields, so a cooked-data-only derivation will not
  resolve them.
- **U6 cooked CDO:** dump the six classes' cooked CDOs (uasset property
  export) and compare against the native ctor defaults above; also check
  whether the derived condition fields are intentionally absent from usmap
  because they are native UPROPERTY-less members.
- No blockers outside these explicitly listed residual semantic/CDO items.

# p06 — Helper report (agent-13): AcquireSoul award path, eligibility, search draw RNG, BuildSearchAssignments wrapper, T_SRS_G_NoGradient

## Summary

Recovered and verified the original `BCS_SoulSubsystem` award/eligibility/search
assignment paths by executing the shipping executable's real bytes under
Unicorn (with explicitly bounded stubs for engine/IO/allocator edges), and
resolved the reported missing `T_SRS_G_NoGradient` asset.

All artifacts are new, helper-only files; no owner or peer files were modified.
The evidence is committed as derived JSON (no game binaries/images/media):

- 17 `AcquireSoul` (0x144e293e0) vectors — rules, clamping, rejection paths,
  recent-list cap, spawn-gate append, broadcast calls.
- 14 eligibility (0x144e2f600) vectors.
- 7 `DrawSearchAssignments` (0x144e2c080) vectors, including grouped uniform
  pick 0x144e2f820 with shared nonzero `group_key`.
- 2 `BuildSearchAssignments` (0x144e2a3f0) wrapper vectors covering the
  `rand()` seed pair, prev-assignment lifecycle, map filter, and DemoBuild
  mismatch path.
- `T_SRS_G_NoGradient`: RESOLVED — present in cooked IoStore data
  (`ac42cb88106d1c54`), decoded as a 99-byte 512×1 opaque-white RGBA PNG, bound
  by both `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search`.

Executable identity used for every run:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Findings

### 1. AcquireSoul — 0x144e293e0 (confirmed on original bytes)

Signature from call sites: `void AcquireSoul(this, soul_id)`; `rax` is not a
success flag (rejected paths leave arbitrary values such as `0x0` or the soul
pointer `0x20003c00`).

Checks before any state mutation:

1. `FindSoulByID` via direct call at `0x144e2940b` to `0x144e2d440` (stubbed).
   Null soul → return.
2. `soul[+0x30]` enabled byte == 0 → return.
3. Category `soul[+0x3c]`: when `!= 1` (non-unique), lookup `soul_id` in
   acquired-count map `this+0x78` (`0x1418274d0` stub + real inline probe).
   Count is int32, negative clamps to 0 (`cmovs`), `> 0` → return. Category
   `1` (unique) skips this check and can be acquired again, still incrementing
   its count.
4. `GetProgress` (`0x144e2dc40`, stub) must be non-null. Base required coin =
   `soul[+0xf0]` (int32; negative base results in 0 after clamp).
5. Rate multiplier = float at `GetEffectiveRateStruct(progress)+0x40`
   (`0x144e0ab30`, stub). If non-finite (`_finite` check) or `< 0`, fallback to
   `1.0f` (raw `0000803f` at `0x146926338`).
6. Required coin = `clamp(floor(double(base) * double(mult)), 0, 2147483647)`
   using `roundpd ..., 1` around `0x144e29480` and double constant at
   `0x14695a190` (`0000c0ffffffdf41`). Confirmed: 33 × 1.5 → 49; 100 × 1.25 →
   125; INT_MAX × 2.0 → INT_MAX.
7. Coins at `progress+0x238`. `coins < required` → return; equality succeeds
   (leaves 0).

Success path:

- Snapshot take (2 calls to `0x144e2a860`) + diff (1 call to `0x144e2b520`),
  stubbed; format `%d:%d->%d` at `0x14793d288`.
- If `required > 0`, `SetCoin(progress, coins - required)` via `0x144e12810`
  (stub clamps/writes); zero required skips `SetCoin`.
- Acquired-count map increment for `soul_id` (unique category also increments;
  pre-existing `-3` becomes `-2`, i.e. no `max(0)` on this path).
- Recent list append helper `0x144e31de0`: appends `soul_id`, cap 5, oldest
  dropped (`[1,2,3,4,5]` + new → `[2,3,4,5,new]`).
- Spawn list `this+0x108`: appends `soul_id` only when gate `0x144e36370`
  on `soul+0x1d8` returns false. Gate returns true iff
  `|f32 - 1.0| <= eps`, dwords at `+4/+8/+0xc` are 0, dword `+0x10 <= 0`, dword
  `+0x30 == 0`; nonzero dword at `+4` forces false (append).
- Broadcast `SOUL_GET` (`0x14793d270`) with payload pointer to the soul object
  via `0x142302eb0`; state update `0x144e32490`; progress hook `0x144e06500`.
  Key-item grant branch (`0x144e2e240`) is present but not exercised; stubbed.

### 2. Eligibility — 0x144e2f600(this, obj, level, phase) (confirmed)

Returns `1` iff all gates pass:

- `obj[+0x30]` enabled != 0.
- Non-unique (`obj[+0x3c] != 1`) rejects when acquired count `> 0`; unique
  ignores ownership.
- `level >= obj[+0x108]`; if stage list `obj[+0x110]/[+0x118]` non-empty,
  `level` must be in it.
- `phase >= obj[+0x120]`.
- Every ID in `RequiredSoulIDs` (`obj+0x128/+0x130`) has count `>= 1` in
  `this+0x78`.
- `obj[+0x138]` required flag satisfied via `FinalFlagSatisfied` (`0x144e0bdb0`,
  stub).
- If `HasFinalLevelFlag` (`0x144e0c540`, stub) is true, `obj[+0x198]` must be 0.
- GAP: challenge-gate field `obj+0x124` branch exists (calls 0x144dcdac0 /
  0x14115d520, stubbed) but is not vector-covered.

### 3. DrawSearchAssignments — 0x144e2c080(this, out, param3, seed_ptr) (confirmed)

RNG: only dword at `[seed_ptr+4]` evolves; `[seed_ptr]` is untouched.

```
new   = (old * 0x0bb38435 + 0x3619636b) mod 2^32
frac  = float((new >> 9) | 0x3f800000) - 1.0f
index = trunc(frac * n)
```

LCG sites in JSON: draw `0x144e2c47a/481`, `0x144e2c6a9/6b9`,
`0x144e2c9a8/9af`, `0x144e2ca38/a49`; pick `0x144e2fee6/ff03`,
`0x144e2ff4b/ff59`.

- Entry reads `progress` (`0x144e2dc40`), `level = [progress+0x19c]`,
  `phase = [progress+0x274]`, level data from `GetLevelData` (`0x144e0aec0`),
  and performs the gated DemoBuild/RefreshSources check (`[this+0x3c0]`,
  `[this+0x3c1]` vs `0x144480680`).
- Pass 1 (AppearOn objects; executes for any `param3`): mode byte `obj+0x100`
  matrix — `param3 == 0`: modes 1 and 2 accepted, 0 and 3 rejected;
  `param3 != 0`: modes 0 and 2 accepted, 1 and 3 rejected. Distinct nonzero
  bytes from `AppearOn` (`ptr obj+0x148`, `count obj+0x150`) preserving
  first-occurrence order; if a single distinct byte, index 0 with no RNG;
  if ≥2, one LCG index over count. If `param3 == 0`, Draw returns after pass 1.
- Pass 2 (`param3 != 0`): level byte list (`ptr +0x60`, `count +0x68`) filtered
  nonzero, not assigned in pass 1, deduped; forward Fisher-Yates with
  `j = i + rng(n-i)` for `i in 0..n-2`; `limit = clamp(min(+0x58, n), ≥0)`,
  `cap = clamp(+0x5c, 0, 100)`.
- Candidate lists over spot map `this+0x320` (stubbed iteration order = input
  vector order):
  - A: category 0, appear-on flag `obj+0x140 == 0` and no appear-on list,
    weight int32 `obj+0xf4 > 0`, mode 0 or 2, eligible.
  - B: category 1 with same predicates.
- Per slot while A or B non-empty: `roll = rng(100)`; if `roll < cap` take A
  when non-empty else B; otherwise take B when non-empty else A.
  - A pick (0x144e2f820): group by nonzero `group_key` u64 at `obj+0xf8`;
    key 0 forms its own group; group weight = max member weight; roll
    `rng(sum group weights)` over groups in first-seen order, then roll
    `rng(member_count)` uniformly (second LCG step consumed even for a
    one-member group). Allocator thunk `0x1411d0190` called twice per pick
    (size 80, align 4) for group hash storage.
  - B pick: weighted, `rng(sum(max(0, weight)))` and linear walk.
  - Output record 12 bytes: byte at +0, spot_id u64 at +4 (raw_hex 24 chars).
- Output `out` is a TArray: ptr +0, count +8.

### 4. BuildSearchAssignments — 0x144e2a3f0(this, out, param3, unused) (wrapper confirmed; callees stubbed)

Full 170-instruction disassembly is in the JSON
(`static_facts.build_search_disassembly_144e2a3f0`).

1. `0x144e2a418`: `call qword ptr [rip+0x1ac8a0a]` (bytes `ff150a8aac01`) →
   IAT `0x1468f2e28` = `api-ms-win-crt-utility-l1-1-0.dll!rand` (verified via
   pefile import table). `eax` is copied to BOTH `[rsp+0x90]` and
   `[rsp+0x94]`; `r9 = &[rsp+0x90]` is passed to
   `DrawSearchAssignments(this, out, param3, seed_pair)` at `0x144e2a43e`.
   Since Draw evolves only `[seed+4]`, the LCG starts from the `rand()` value
   and `[seed]` remains the original value.
2. Previous assignment at `this+0x190` saved; if non-null → AddRef
   (`0x141402360`); new assignment via `0x144e291f0(this, 0, 0x40, 0)` stored
   at `this+0x190`; optional init `0x14141a2a0(new)` is guarded by global byte
   `0x1489189c0` (`.data`, offset `0x2ec9c0` >= raw size `0x1cb600` →
   zero-initialized BSS, not file-backed → skipped). Container `this+0x140`
   reset path: if `[+0x48] <= 1` call `0x144c6a610`; zero `[+8]`; if `[+0xc]`
   call `0x1411400d0`; `[+0x30] = -1`, `[+0x34] = 0`; clamp `[+0x2c]` to `0x80`
   with `0x141151160` if out of range; if newly constructed flag bl then
   `0x144e32f80` and `[+0x48] = 1`.
3. Loop 1 over out records (stride 12, count `[out+8]`): per record calls
   `0x144e27e50(this+0x140, 0, &pair{record_ptr, record_ptr+4}, 0)`.
4. Loop 2 over same records: if `[this+0x3c0] != 0` and `[this+0x3c1] !=
   DemoBuild()` (`0x144480680` returns 0), call `0x144e29da0(this)` per record.
   Then `0x144c67fe0(this+0x320, record.id)`; if found and `[value_ptr] != 0`,
   append `[value_ptr]` to a qword TArray (grow `0x14113f360`, elemSize 8).
5. `0x144e30f80(this, this+0x190, &mapped_values, 0)` (finalize), then if prev
   exists `0x144e33a40(this, prev)` (reapply); free mapped array
   (`0x1411c4430`); release prev (`0x1414d0a20`); return `out`.

Vectors:

- `build_01`: rand=0x13572468 → seed pair `[0x13572468, 0x13572468]`; records
  `(5,0x81),(7,0x82),(8,0x83)`; prev non-null → AddRef/Reapply/Release logged;
  finalize values `[0xabcd0081,0xabcd0082,0xabcd0083]`.
- `build_02`: prev null; `[this+0x3c1]=1` vs DemoBuild 0 → RefreshSources
  called 4 times (1 at Draw entry + 3 loop records); map values: 0x91 nonzero
  kept, 0x92 zero skipped, 0x93 missing skipped → finalize count 1
  `[0xabcd0091]`.

CRT `rand()` seeding chain (static, confirmed): `srand` IAT `0x1468f2e40` has
two call xrefs; the game one at `0x144468878` follows a UTF-16 `FixedSeed`
string check (`0x147553c98`), two `KERNEL32!QueryPerformanceCounter` calls
(`0x1468f1b40`), and calls `srand(low32(qpc1))`; the second QPC low dword is
stored via `0x1411a40c0`. The FixedSeed branch passes `r15d` to `srand()`.
Unresolved: r15d source and whether the built-in config sets `FixedSeed`.
Practical consequence: native process runs reseed CRT `rand()` from a timer;
new search-assignment layouts are non-deterministic per process unless fixed
seed is configured.

### 5. T_SRS_G_NoGradient (RESOLVED: not missing)

- Asset `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`
  exists in cooked package `ac42cb88106d1c54` (`.uasset` 1,490 B + `.ubulk`
  3,584 B) and texture inventory (`UTexture2D`, 512×1, 10 mips,
  `PF_B8G8R8A8`, sRGB true).
- Decoded PNG: 99 bytes, sha256
  `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`,
  IHDR 512×1 RGBA (color type 6, bit depth 8), sBIT `[8,8,8,8]`, scanline
  filter type 1, all 512 pixels exactly `(255,255,255,255)`, no CRC failures.
- `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search` each have 16 texture
  parameters; every one binds this texture; parent refs 3; material list
  includes `M_PP_SRSCelOutline`, `M_SRS_BASE_CelShader`, `M_SRS_BASE_Translucent`.
- 0 ASCII/UTF-16 occurrences of the name or `StylizedRenderingSystem` in the
  shipping exe (expected; resolved through cooked imports).
- Semantics (high-confidence hypothesis, not material-graph proof): 1D
  all-white texture is the neutral “no gradient” lookup returning 1.0 across U
  with alpha 1.0; exact shader arithmetic was not decompiled. Port should use
  the original 99-byte PNG, not a placeholder.

## Changes

New files only (all on `agent-13/help-p06`):

| file | bytes | notes |
|---|---|---|
| `tools/rev/p06_agent13_emu.py` | 100,817 | Unicorn harness for original bodies; `--check` / `--emit` |
| `tools/rev/p06_agent13_nogradient_check.py` | 21,910 | NoGradient PNG/IoStore/material/exe verifier |
| `analysis/rev/p06_agent13_emu_vectors.json` | 105,149 | emitted evidence, sha256 `038809402e733bc0e868c594aa106316cef6147872563e81711ad03d2e25d866` |
| `analysis/rev/p06_agent13_nogradient.json` | 11,565 | emitted evidence, sha256 `10ae308849d9f5c230bfba98825e4c0e28a5dec382fc22b3b49a197fd1274293` |
| `tests/rev/test_p06_agent13_soul_award_draw.py` | 25,204 | 16 offline unittest cases over emitted JSON + independent pure-Python models |
| `docs/gameplay/p06_agent13_soul_award_draw.md` | 14,822 | rules, evidence, stub boundaries, reproduction |
| `reports/helpers/p06-agent-13.md` | — | this report |

No original game files are committed; `docs/gameplay/search_runtime.md` was
not edited (the new doc notes it supersedes the SplitMix64/undecompiled note
there).

### Stub boundaries (explicit)

- Allocator/free: `0x1411c4430` no-op; FMemory thunk `0x1411d0190` →
  deterministic bump allocator (size/align logged).
- TArray/TSet/TMap destroy/grow/shrink/clear + map Find/FindOrAdd → Python
  memory/dict models; TSet<uint8> insert fills exact sparse fields for inline
  probing.
- Value stubs: GetProgress (`0x144e2dc40`), FindSoulByID (`0x144e2d440`),
  GetEffectiveRateStruct (`0x144e0ab30`), GetLevelData (`0x144e0aec0`),
  HasFinalLevelFlag (`0x144e0c540`), FinalFlagSatisfied (`0x144e0bdb0`),
  RefreshSources (`0x144e29da0`), DemoBuild (`0x144480680`).
- Acquire side effects: SnapshotTake/Diff (`0x144e2a860`/`0x144e2b520`),
  SetCoin (`0x144e12810`), AfterAcquireStateUpdate (`0x144e32490`), Broadcast
  (`0x142302eb0`), ProgressAfterAcquire (`0x144e06500`), GrantKeyItem.
- CRT: `_finite` IAT patched to IEEE trampoline; memmove/memcpy/stack-cookie
  stubbed.
- Build wrapper: `rand` IAT `0x1468f2e28` patched to a logged trampoline
  returning the vector's `rand_value`; post-draw callees `0x144e291f0`,
  `0x144e27e50`, `0x144c67fe0`, `0x144e30f80`, `0x144e33a40`,
  `0x141402360`, `0x1414d0a20`, `0x144c6a610`, `0x141151160`, `0x144e32f80`,
  `0x14141a2a0` logged stubs. Draw itself runs its real body.

## Verification

Commands run on 2026-12-30 (Windows RDP `agent-13`, Python 3.12.10, capstone
5.0.7, pefile 2024.8.26, unicorn 2.1.4):

1. `python repo\tools\rev\p06_agent13_emu.py --check`
   - prints exe sha256 `9c657b78…aa082` size 151393064; exit 0.
   - `acquire vectors: 17 passed`; `eligibility vectors: 14 passed`;
     `draw vectors: 7 passed`; `build vectors: 2 passed`.
   - All vectors assert emulator outputs equal independent Python model /
     expected values; Build vectors also assert `return_is_out`, `rand_calls=1`,
     seed pair, finalize values/counts, RefreshSources counts and prev lifecycle.
2. `python repo\tools\rev\p06_agent13_emu.py --emit` and re-emit →
   `analysis/rev/p06_agent13_emu_vectors.json` 105,149 bytes, identical sha256
   on both emits (`03880940…5d866`).
3. `python repo\tools\rev\p06_agent13_nogradient_check.py --check`
   - `IDAT compressed=26 decompressed=2049 all_white=True
     distinct=[[255, 255, 255, 255]]`; `package_id=ac42cb88106d1c54
     manifest_verified=[True, True]`; `materials_binding=[...5...]
     mi_bindings_each={'MI_PP_SRSOutline': 16, 'MI_PP_SRSOutline_Search': 16}
     parent_refs=3`; `exe_name_occurrences={all 0}`; `search_mode_claims_missing=True`;
     `status: RESOLVED: not missing; cooked package present and decoded`.
   - `--emit` → `analysis/rev/p06_agent13_nogradient.json` 11,565 bytes, stable
     sha256 `10ae3088…74293` across two emits.
4. `python -m unittest tests.rev.test_p06_agent13_soul_award_draw -v`
   (from `repo\`) → `Ran 16 tests ... OK` (exit 0). Covers JSON schema/identity,
   all AcquireSoul success/rejection rules, eligibility vector matrix,
   constants/LCG sites, Draw vectors vs independent model, grouped
   `group_key` max-weight semantics, Build static facts (call graph, 170-line
   disassembly, BSS global, import resolution), Build vectors, rand/srand
   seeding chain, listed stub boundaries, and NoGradient PNG/IoStore/material/
   exe-scan/conclusion facts.

## Handoff / Next steps

- Owner agent-1 can fold these rules into `p06` docs/implementation; the
  evidence JSON is self-contained and the unittest only needs the committed
  JSON (no original exe required).
- Remaining open items for the owner/follow-up:
  - `0x144e2f600` challenge-gate field `obj+0x124` branch (not vector-covered).
  - AcquireSoul key-item grant loop `0x144e2e240` (present, unexercised).
  - Build callee internals (`0x144e291f0`, `0x144e27e50`, `0x144c67fe0`,
    `0x144e30f80`, `0x144e33a40`, `0x144e32f80`) belong to agent-18/p41.
  - `r15d` source in the FixedSeed branch of the seeding init and whether
    config sets `FixedSeed`.
  - NoGradient shader-level use (material graph not decompiled; neutral-white
    lookup is a hypothesis).
- Cross-check: agent-11 independently covered SoulAvailableGate / handle glue /
  ClearSearchAssignments; agent-18 covers Build post-draw callees; agent-34
  covers U04 rate boost assets.

# p06 agent-39 closing slice: U04 eligibility `+0x124` branch (C02) and ResultIndex ctor/defaults (C06/C03)

Helper slice for p06 owner handoff, additive to `origin/agent-1/p06` (`160112a`).
Source of truth: original shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`).

## Deliverables

- `tools/rev/p06_agent39_probe.py` — raw-PE anchor check (24 anchors) plus Unicorn
  emulation of the original x64 bytes for eligibility (`0x144e2f600`), special-drink
  count helper (`0x144dcdac0`), compare helper (`0x14448d300`), ResultIndex eval
  (`0x14448f730`) and ResultIndex ctor (`0x14448f6f0`).
- `analysis/rev/p06_agent39_vectors.json` — 163 deterministic vectors
  (86,622 bytes, SHA-256 `61fee3f9db3bb07391f037634e627f6f2b6ffe1029f45650896c900266f10507`).
- `tools/rev/p06_agent39_owner_crosscheck.py` — independent replay of the owner
  oracle/probe/vectors against the native emulator and the original PE.
- `analysis/rev/p06_agent39_owner_crosscheck.json` — owner cross-check result
  (21,395 bytes, SHA-256 `dc4062410d7311a0394af40ce3473dfaa350e348d7ed875a4cbab70214117a43`).
- `tests/rev/test_p06_agent39.py` — standalone tests (no owner files required).

No owner files are edited. No original binaries or assets are committed.

## C02 — eligibility `obj+0x124` branch (confirmed by disassembly + emulation)

Function `0x144e2f600` takes `(rcx=this, rdx=soul, r8d=level, r9d=phase)` and
returns `al`. Exact control flow (all branches emulated; see `scratch`-free anchor
list in the probe):

```text
if soul == null or byte[soul+0x30] == 0: return false
if byte[soul+0x3c] != 1:                          # unique category is value 1
    p = map_lookup(this+0x78, qword[soul+0x34])   # 0x1418274d0
    if p != null and max(s32[p], 0) > 0: return false
progress = get_progress(this)                     # 0x144e2dc40 (call 1)
if progress != null and HasFinalLevelFlag(progress):   # 0x144e0c540
    final_mode = true
    if s32[soul+0x198] != 0: return false         # early reject at 0x144e2f686..0x144e2f797
    goto required_souls
final_mode = false
if s32[soul+0x108] > level: return false          # min level
if s32[soul+0x118] != 0 and level not in s32[soul+0x110][0:count]: return false
if s32[soul+0x120] > phase: return false          # min phase
if s32[soul+0x124] > 0:                           # 0x144e2f6e4 cmp / jle 0x144e2f79d
    progress = get_progress(this)                 # call 2
    if progress == null: return false
    count = s32[progress+0x2e8]
    src   = qword[progress+0x2e0]
    dst   = TArray<T*> copy of src[0:count]       # alloc 0x14115d520, memcpy 0x1467d6535
    n = special_drink_count(&dst)                 # 0x144dcdac0
    if n < s32[soul+0x124]: return false          # signed compare, 0x144e2f776
    free dst if count != 0                        # 0x1411c4430
required_souls:
for key in qword[soul+0x128][0:s32[soul+0x130]]:  # 8-byte IDs
    p = map_lookup(this+0x78, key)
    if p == null or max(s32[p], 0) <= 0: return false
if final_mode: return true                        # skips soul+0x138 check
if qword[soul+0x138] != 0:
    progress = get_progress(this)                 # call 3 when reached
    if progress == null: return false
    if !keyed_flag_lookup(progress, qword[soul+0x138]): return false  # 0x144e0bdb0
return true
```

Key confirmed details:

- `byte[soul+0x3c] == 1` skips the acquired-map ownership check; every other byte
  value (tested 0 and 2) performs the map check and rejects if the stored count is
  positive. Negative and zero counts pass. This matches owner's `unique` rule.
- `s32[soul+0x124] <= 0` skips the whole C02 branch (no progress requirement, no
  helper call, no allocation). Positive values require progress and count unique
  special drinks.
- Final-level mode (`progress != null && HasFinalLevelFlag(progress)`) is entered
  **before** the min-level, allowed-levels, min-phase, C02 and `+0x138` checks:
  at mode entry it rejects when `s32[soul+0x198] != 0`; otherwise it still runs
  RequiredSoulIDs, then returns true without checking `+0x138`. The `r15b` flag is set at `0x144e2f686`
  and tested at `0x144e2f7e2` (`test r15b,r15b; jne return_true`).
- `0x144e2f6e4`: `cmp dword ptr [rdi+0x124], esi; jle 0x144e2f79d`
  (bytes `39b7240100000f8ead000000`).
- C02 local TArray (on stack at `rsp+0x40`): `ptr=0`, `count=s32[progress+0x2e8]`,
  `capacity=0`. When count is nonzero: `0x14115d520(ecx=8, edx=8, r8d=count,
  r9d=0, &ptr, count, &capacity)` then `0x1467d6535(dst=ptr, src=src, n=count*8)`.
  Zero count skips both alloc and memcpy and still calls the helper with an empty
  array. Cleanup calls `0x1411c4430(ptr)` whenever `sil & 1` and `ptr != 0`.
- Emulated allocation/cleanup evidence (aux fields in the committed vectors):
  - `elig_c02_req1_count0`: no alloc, helper called, `tset_unique=0`, reject.
  - `elig_c02_req4_count4`: 1 alloc of 32 bytes, memcpy 1, helper 1, 4 unique keys,
    free 1, `all_freed=true`, accept.
  - `elig_c02_req4_count5`: 1 alloc of 40 bytes, 5 unique keys, freed, accept.
  - `elig_c02_req4_count3`: 1 alloc of 24 bytes, 3 unique keys, freed, reject.
  - `elig_c02_dup_ids_req4_fail`: input 4 elements `[10,10,20,20]` → 4 inserts,
    2 unique keys, reject; `..._req2_pass` same input accepts.
  - `elig_c02_filter_mixed_req2_fail`: 6-element mixed list → 2 inserts, 1 unique
    key, reject.

### Helper `0x144dcdac0` (special-drink count), pdata bounds `0x144dcdac0..0x144dcdc29`

It iterates the copied 8-byte pointers, skips nulls, then accepts an element only
when `byte[elem+0x30] != 0`, `byte[elem+0x48] != 0` and `byte[elem+0x49] == 0`.
The key is the dword at `elem+0x34`, inserted into a stack TSet via
`0x141265780(rcx=&TSet, rdx=&tmp, r8=&key, r9d=0)`. Return value is the set size
(`[rbp-0x11] - [rbp+0x1b]`, `edi-r14d` at `0x144dcdbfb`/`0x144dcdc00`); observed
emulated return values 0/1/2/3/4/5 match the unique count. The helper uses dedup
by ID, not raw element count.

### Field-layout evidence and confidence

- **Confirmed by raw bytes and emulation**: all offsets above, helper filter and
  key offsets, and the control-flow order.
- **High-confidence semantic mapping**: `progress+0x2e0/+0x2e8` is
  `TArray<BCS_DrinkDataAsset*>` (8-byte stride, dereferenced element pointer with
  `dword[+0x34]` compared in `0x144e06618`/`0x144e0c980`); `+0x30/+0x48/+0x49/+0x34`
  match `BCS_DrinkDataAsset` cooked property order (`bIsEnabled`, `bIsSpecial`,
  `bDrawOnlyByTransform`, `DrinkID`) and the uses in `0x144dee180`.
  Anchors: `progress_unlocked_drink_array` (`0x144e06622`), `progress_unlocked_drink_deref`
  (`0x144e06640`), `drink_layout_0x30/0x48/0x49/0x34` (`0x144dee5cc/645/612/668`).
- **High-confidence structural / medium-confidence property name**:
  `soul+0x190` ptr / `soul+0x198` count stride `0x28` is read by `AcquireSoul`
  `0x144e293e0` at `0x144e299c7`; cooked `AcquireEffect.GrantKeyItems` is nonempty
  only for `DA_Soul_Special_Gold01` and `DA_Soul_Special_Silver01`, so the final-level
  reject at `soul+0x198 != 0` is consistent with rejecting souls that grant key
  items on the final level. Direct serialized property-to-offset proof is still
  absent; the emulator labels this input `grant_key_items`.
- **Owner-supplied semantics**: `0x144e0bdb0` is a keyed save-flag lookup
  (`TipAcquired`/`RabbitMemoAcquired`); `soul+0x138` is the required tip/flag key.
  Native emulation confirms the call/branch behavior (`flag_lookup` count 1) and
  that the key is a 64-bit value compared against zero.
- **Label caution**: `soul+0x124` is named `required_special_drinks` here and
  `required_special_drinks` in our reference model based on behavior; its exact
  cooked property name was not extracted in this slice (owner marks the branch
  unproven). `soul+0x3c` is labeled `category` with unique == 1.

## C06/C03 — `CBS_Condition_ResultIndex` ctor, defaults, eval, compare

The owner caveat cites ctor `0x144479600`; that address is wrong. Raw PE bytes at
`0x144479600` are `4c8bdc4883ec7884c90f85a300000048...` (unrelated function; this
slice anchors it as `bogus_c06_address`). The real constructor is
`0x14448f6f0` (pdata `0x14448f6f0..0x14448f727`), anchored by owner's own probe as
`u17_resultindex_ctor` (`40534883ec20488bd9e8022c06fd488bd0488bcbe867f2feff...`).

Ctor `0x14448f6f0` behavior (confirmed by Unicorn diff from `0xCC`-filled object):

- calls `0x1414f2300(this)` (pre-ctor hook), then base condition ctor
  `0x14447e970(this)` (which itself calls `0x1414e9bf0`, sets
  `byte[obj+0x28]=0` and qword `[obj+0x2c..0x33]=0` and base vtable);
- writes vtable pointer `0x147566188` to `[obj+0x00]`;
- writes `byte[obj+0x38]=0` (`Op` default 0);
- writes `dword[obj+0x3c]=1` (`Value` default 1);
- returns `rax=obj`.

Exact observed diff for object at `0x2001a000` (all other bytes remain `0xCC`):
`+0x00: 8861564701000000` (= `0x147566188`), `+0x28: 00`,
`+0x2c..+0x33: 0000000000000000`, `+0x38: 00`, `+0x3c: 01000000`.
Call counts: `pre_ctor=1`, `base_ctor=1`, `base2=1`.

Important pointer correction: `0x147566428` is **not** the object vtable pointer;
it is the address where the eval function pointer `0x14448f730` is stored
(`0x147566188 + 0x2a0`). UTF-16 `CBS_Condition_ResultIndex` is at `0x147566438`.

Eval `0x14448f730` (pdata `0x14448f730..0x14448f751`): calls `0x144487040(cond)`
to get the evaluation context; null context returns false; otherwise calls
`0x144487810(ctx)` for the current index, reads `byte[cond+0x38]` and
`dword[cond+0x3c]`, then calls compare helper `0x14448d300(cl=op, edx=index,
r8d=value)`. After running the real ctor then eval on the untouched object:
`idx=1` → true (`0 == 1` default), `idx=2` → false.

Compare helper `0x14448d300`: `cmp cl,5; ja false` then base-relative jump table
at `0x14448d34c`: op 0 `==`, 1 `!=`, 2 signed `<`, 3 `<=`, 4 `>`, 5 `>=`; values
6 and 255 return false. Verified over 64 vectors including signed boundaries
(`2147483647` vs `-2147483648`, `-1` vs `0`, equal pairs).

## Emulation vector summary

`python tools\rev\p06_agent39_probe.py --check`:

```text
exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size_ok=True sha256_ok=True
anchors 24/24 passed
vectors 163/163 passed by_rule={"compare_op": 64, "cond_result_index": 32, "cond_result_index_after_ctor": 2, "resultindex_ctor": 1, "soul_eligibility": 64}
RESULT: PASS
```

`--emit analysis\rev\p06_agent39_vectors.json` wrote 86,622 bytes, SHA-256
`61fee3f9db3bb07391f037634e627f6f2b6ffe1029f45650896c900266f10507`;
`--check --expect-json` reports `CHECK OK`.

## Independent cross-check of owner p06 (agent-1) deliverables

Run against `origin/agent-1/p06` worktree (`160112a`):

```text
owner vectors: 91870 bytes sha256=e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4 ok=True count=267
owner oracle --check: rc=0 ok=True
owner probe --check: rc=0 ok=True checks=128/128 failed=0
owner eligibility replay: 11/11 agree
oracle_vs_native disagreements: c02_required_drinks_no_progress,c02_required_drinks_progress_empty,final_level_skips_min_level,final_level_skips_phase,final_level_skips_allowed_levels,final_level_skips_required_flag
C06 audit: correct=0x14448f6f0 in_probe=True docs_still_cite_0x144479600=True
RESULT: PASS
```

Confirmed findings:

1. Owner deliverables are internally consistent: oracle `--check` PASS with
   12/12 pins and 13 fact groups, committed vectors 267 bytes-exact with SHA-256
   above, probe raw-PE checks 128/128. In a full owner checkout the oracle and
   probe both pass; in an extracted partial root the oracle fails only on missing
   evidence files while its vectors remain identical.
2. All 11 owner `soul_eligibility` vectors replay identically on native Unicorn
   (11/11 agree). Owner U04 has 21 vectors total (11 `soul_eligibility`, 10
   `required_coin`); U17 has 35 (28 `compare_op`, 4 `cond_result_index`, 3
   `cond_game_level`).
3. The owner oracle omits the C02 `soul+0x124` branch. Its source mentions `0x124`
   only in a docstring explicitly marking the branch excluded/unproven, and has no
   `required_special_drinks` model. Owner vectors contain no C02 cases. Native
   divergence is shown for requirement > 0 with no progress (owner true / native
   false) and with zero unlocked special drinks (owner true / native false); the
   met control agrees only because the owner ignores the requirement.
4. The owner oracle's final-level ordering diverges from native code. Owner checks
   min-level/allowed-levels/min-phase before the final check and applies the
   `+0x138` required flag before/independent of final mode; native enters final
   mode first, skips those stage gates and C02, rejects on `+0x198 != 0`, still
   checks RequiredSoulIDs, and skips `+0x138`. Six probe cases document the
   divergence (min-level, phase, allowed-levels, required-flag cases: owner false,
   native true). The single owner final-level vector (`U04_elig_final_flag_block`)
   agrees because it sets only `has_final_level_flag=true` and
   `final_level_flag=1`.
5. C06/C03 address: owner probe anchors the correct ctor `0x14448f6f0` as
   `u17_resultindex_ctor`; owner docs/analysis/report cite `0x144479600` and have
   zero mentions of `0x14448f6f0`. The caveat numbering is also inconsistent:
   docs table assigns C03 to the U17 ResultIndex ctor (and C06 to U18 native
   effects), while the report and U17 section in the docs cite C06/C03 swaps.
   Regardless of ID, the cited address is not the ctor; the ctor/defaults are
   closed by this slice.

## Limitations / blockers

- No Orbis/GNM/host-runtime execution was performed; this is static + Unicorn
  emulation of original x64 code and committed test/vector verification only.
- Exact serialized property names for `soul+0x124` and `soul+0x198` are not proven
  from reflection (structural behavior and cooked correlations are documented
  above). Next probe: map these offsets through the cooked `souls` asset dump /
  usmap property serializer if exact property names are required.
- Owner oracle/vectors were audited read-only; no owner files were modified.
  Follow-up for the owner/integrator: fold C02 + final-level ordering + corrected
  ctor address into the p06 oracle/docs/vectors and add the six divergence cases.
- C03/C06 caveat labels remain inconsistent in owner docs/report; integrator
  should reconcile them when merging the corrected address.

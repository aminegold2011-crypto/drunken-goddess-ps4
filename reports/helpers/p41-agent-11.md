# p41 — SearchMode/Soul outer glue (helper agent-11)

## Summary

Helper slice for p41 on branch `agent-11/help-p41`, based on `main` `6ed57ab`.
Derived only from the original Windows UE 5.8 shipping binary
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151,393,064` B, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). No iOS-port artifact and no original game file are
included or referenced.

Delivered a non-overlapping outer-glue slice:

- `SoulAvailableGate 0x144e2a800`
- `EraseAssignedSoul 0x144e343c0`
- `SearchModeSubsystem::HandleSoulAcquired 0x144e1a700`
- `SearchModeSubsystem::RefreshSoulInteractPoints 0x144e1cf00`
- `BCS_SoulSubsystem::GetSearchAssignments 0x144e2de00`
- `BCS_SoulSubsystem::HandleSearchStarted 0x144e2e4e0`
- `BCS_SoulSubsystem::ClearSearchAssignments 0x144e2a9c0` reset pass
- `FindSoulByID/LookupSoulData 0x144e2d440` + rebuild `0x144e29da0`

Verification: raw-PE probe 6/6 checks (`20` functions, `95` anchors, `58`
edges, `2` RIP targets); Unicorn real-body emulator `58/58` vectors passing in
`9` groups; `20` regression tests passing. See `docs/rev/p41_agent11_outer_glue.md`
for full layouts, wrapper mappings and dossier addendum.

## Findings

### Confirmed by real-body execution (58 vectors)

- **`SoulAvailableGate 0x144e2a800`** (8 vectors): `LookupSoulData(soul,id)`
  null -> false; `byte[src+0x30]==0` disabled -> false; `byte[src+0x3c]==1`
  repeatable -> true without count lookup; count-map `0x1418274d0(&soul+0x78,id)`
  miss -> true; otherwise signed `max(count,0)` via `cmovs` and return
  `count <= 0` (`0`/`-5` true, `1`/`2` false).
- **`EraseAssignedSoul 0x144e343c0`** (5 vectors): map at `soul+0x140`,
  count==freecount short-circuits; `0x144e2cf60` lookup; compares value qword
  `== id`; walks bucket chain (entry stride `0x14`, key byte `+0`, next `+0xc`),
  unlinks chain entry and calls `0x141210590(map, entry, 1)`. Mismatch, missing
  key, full-free and empty-map paths are no-ops.
- **`HandleSoulAcquired 0x144e1a700`** (8 vectors): null object skips to tail
  `jmp 0x144e1cf00`; `get_soul_subsystem 0x144e1a3c0`; entries stride `0x14`,
  skip `byte[entry+0x10]==0` or `id != qword[obj+0x34]`, resolve weak
  `0x141504aa0` (null skip), on match call
  `EraseAssignedSoul(soul, byte[obj+0x2a8], id)` once (first match break), always
  tail-refresh RSIP. `HSA_8` executes HSA -> erase -> RSIP -> gate end-to-end:
  entry0 erased from assignment map, entry1 display count cleared via real gate.
- **`RefreshSoulInteractPoints 0x144e1cf00`** (10 vectors): `[this+0xd8]==0`
  early return; `get_soul` null return; skip flagged/weak-null/inactive
  (`byte[obj+0x5d]&1==0`); gate false clears `obj+0x378` count and frees via
  `0x1411400d0` when cap<0; gate true validates single-element display via
  `0x144d00740`/interface/id `+0x60` and keeps it if valid; otherwise replace
  path does second lookup, `MakeInteractPointData 0x144e2ee00`, frees old ptr
  `0x1411c4430`, moves generated TArray `+0x88`, destructor `0x144d12a60`;
  second source null keeps existing array.
- **`GetSearchAssignments 0x144e2de00`** (5 vectors): copies live slots from
  map `+0x140` into out TArray. `available = [soul+0x148]-[soul+0x174]`; if >0
  Reserve `0x1411400d0(elem=0xc, slack=4, count=available, out, 0, out+0xc)`;
  iterates TBitArray bits (`map+0x10`, external ptr `map+0x20`, numbits
  `map+0x28`) via real `0x141149f80`; element copy key byte, zero padding via
  `0x144e275a0`, qword value to `+4`. No `LookupSoulData`/rebuild calls.
- **`HandleSearchStarted 0x144e2e4e0`** (9 vectors): `param2==0` clears
  `+0x118`, `+0x128`, frees `+0x130` via `0x1411c4430`, clears `+0xe8/+0xf8`,
  frees `+0xf8` when cap=-1; `param2!=0` scans progress `0x144e2dc40` and game
  asset `0x144e0a880` stage entries stride `0x18` (level `+0`, subentry array
  `+8`, count `+0x10`) and subentries stride `0x28` (handle qword `+8`), skips
  level mismatch/handle 0, weak resolve `0x1414ae5b0` with retry
  `0x1414d5a90`, DemoBuild/class `0x144d053b0`/interface checks, key id
  `obj+0x2c`, owned list `+0xc8/+0xd0`, calls `GrantKeyItem 0x144e2e240` when
  missing; calls `BuildSearchAssignments 0x144e2a3f0` and frees non-null out
  ptr via `0x1411c4430`.
- **`ClearSearchAssignments 0x144e2a9c0`** (4 reset-pass vectors): real body
  after thunk `0x144e2a9b0`; with `[this+0x190]==0`, calls `0x144c6a610` when
  `hash_size<=1`, Reserve `0x1411400d0(0x14,4,0,map,0,map+0xc)` when cap!=0,
  clears `+8/+0x28/+0x30/-1/+0x34`, clamps maxbits `<0` or `>0x80` to `0x80`
  calling `0x141151160`, hash_size=1, calls `0x144e32f80` only in non-empty-cap
  path, returns at `0x144e2b042` without tail replay.
- **`LookupSoulData 0x144e2d440`** (6 vectors): exact 27-insn body; rebuild
  `0x144e29da0` when `byte[soul+0x3c0]==0` or cached `byte[soul+0x3c1] !=
  DemoBuild()` (`0x144480680` bytes `32 c0 c3 cc` -> false); then
  `0x144c67fe0(&soul+0x320,id)` and returns `qword[cell]` or 0.
- **`RebuildSoulDataMaps 0x144e29da0`** (3 vectors): complete 411-insn body
  with boundary fixtures for enumeration/cast/class getters/map-reset helpers/
  `0x144e27c80`. Sets `+0x3c0=1`, stores DemoBuild at `+0x3c1`, resets maps
  `+0x320`/`+0x370` (hash_size<=1 reset, Reserve elem `0x18` slack 8, maxbits
  clamp to `0x80` + bit-array, `0x144aff590` repair), validates class
  `0x144d063e0`/`0x144d053b0` casts/interfaces/enabled/id, adds via `0x144e27c80`.
  GC add `0x14141a2a0` not called: global `0x1489189c0` is zero in the mapped
  image; `0x144e28e90` not reached in these vectors.

### Static-only wrapper edges (probe verified, not emulated)

- `0x144d22950` HSA wrapper: reflection `0x14149e3e0`, param extraction from
  weak-ptr descriptor `[rdx+0x18]`/`[rdx+0x20]`, GC refcount bump, `call
  0x144e1a700` @`0x144d229c0` (`rcx=this`, `rdx=extracted object`).
- `0x144d26590` RSIP wrapper: bumps `[rdx+0x20]`, `jmp 0x144e1cf00` @`0x144d265a5`
  (`e956690f00`).
- `0x144d22860` HSS wrapper: reflection `0x14149d6d0`, bool at `[rsp+0x38]`,
  refcount bump, `cmp ... ; setne dl`, `call 0x144e2e4e0` @`0x144d228d2`
  (`rcx=this`, `dl=bool`).
- `0x144d20bb0` GSA wrapper: refcount bump, local TArray `[rsp+0x20]`,
  `call 0x144e2de00` @`0x144d20bd5`, moves result `{ptr,count,cap}` to caller
  output (frees old via `0x1411c4430`), frees temp.
- `0x144d1d5d0` CSA wrapper: refcount bump, `jmp 0x144e2a9b0` @`0x144d1d5e5`;
  thunk `0x144e2a9b0` is `jmp 0x144e2a9c0` (`e90b000000`).
- `0x144d1e090` FindSoulByID wrapper: 38 insns, extent `0x144d1e125`, `call
  0x144e2d440` @`0x144d1e108` (not `0x144d1a3d0`).

### Dossier reconciliation (agent-41 `search_functions.json`, targeted addendum)

1. `soul_GetSearchAssignments_impl`: summary wrongly says it resolves/refreshes
   IDs through `+0x320`; actual body copies `+0x140` live slots and calls only
   `0x1411400d0`, `0x14113f360`, `0x144e275a0`, `0x141149f80`, `0x141173e50`.
2. `soul_HandleSearchStarted_impl`: strides are byte `0x18`/`0x28`, not 3/5.
3. `soul_ClearSearchAssignments_impl`: dossier `va` is thunk `0x144e2a9b0`
   (`entry_sha256_32` `fa2ab488…`); real body `0x144e2a9c0` (`2cffc3ee…`).
   Cleanup `0x144e319c0` is not unconditional; reset path only
   `0x144c6a610`/Reserve/bit-array/optional `0x144e32f80`.
4. `searchmode_HandleSoulAcquired_impl`: add first-match break,
   `byte[entry+0x10]` flag, `qword[obj+0x34]` id precheck, slot
   `byte[obj+0x2a8]`, always tail-refresh.
5. `soul_144e2a800`: add exact gate formula (enabled `+0x30`, repeatable
   `+0x3c==1`, `max(count,0)<=0` via `cmovs`).
6. `soul_FindSoulByID_impl`: add exact 27-insn `LookupSoulData` control flow.
7. `soul_build_helper_144e29da0`: add map reset/repair paths, class getters,
   validation gates, add targets `+0x320`/`+0x370`.
8. `soul_MakeInteractPointData_impl 0x144e2ee00`: summary sparse; 247-insn body
   remains a fixture boundary.

### Explicit blockers / out of scope

- `ClearSearchAssignments` replay branch `[this+0x190]!=0` (`+0x198/+0x1f0`)
  not covered (agent-18 owns U02/replay pipeline).
- `MakeInteractPointData 0x144e2ee00` internal 247-instruction body remains a
  fixture boundary in RSIP vectors (return-struct contract/move verified).
- Wrappers static-only due to UObject reflection metadata dependencies.
- Rebuild enumeration/cast/class/map-add boundaries are fixtures; map reset
  helpers are hooks that record args while surrounding field writes execute.
- Excluded per coordination: `HandleInteractPointRewardRejected 0x144e1a480` /
  callback `0x144e1cc10` (agent-54); `RefreshKeyItemDisplays 0x144e1b940`;
  `HasKeyItem 0x144e2e7e0` (agent-30); `FindWeakEntry 0x144e19ad0`; U02
  `0x144e30f80`/`0x144e309d0`/`0x144e336b0`/`0x144e33a40` (agent-18); U05/U03
  (agent-48); U15/U20/persistence (agent-60); U09/U10 (agent-60); U16/U17
  (agent-47); slot84/U11 (agent-8/54). No claim is made for those.

## Changes

All new files, no edits to owner/peer files; no original game files, binaries,
raw media, dumps or secrets committed:

| File | Size | SHA-256 |
| --- | ---: | --- |
| `tools/rev/p41_agent11_probe.py` | 28,526 | `7fc292e1e3a8e5231ce32a252bfb65e078594c9c9fc380b28e2f23f5a48c47b5` |
| `tools/rev/p41_agent11_emu.py` | 115,583 | `adde8c847b1eaca9bff2ba117d40f846403d380413a28bb360632b70817c4bbd` |
| `analysis/rev/p41_agent11_bytefacts.json` | 83,737 | `afbb4c5698397e98e88ac7bf4f412e9e6f1e6b141d7b53b6918caffe0306e652` |
| `analysis/rev/p41_agent11_vectors.json` | 269,935 | `649c08d6f59742093fbb30d64cba1e4717662f48a2ca2e2c624b70e757318a49` |
| `tests/rev/test_p41_agent11_outer_glue.py` | 21,250 | `3ca405a80fbdb770f8922969ba40d8d2178b656836cb775cc6d7aacc971bdd15` |
| `docs/rev/p41_agent11_outer_glue.md` | 21,367 | `95d292e15920e950266995aae70697d157ff2d84ca574867a9c9037267146f45` |
| `reports/helpers/p41-agent-11.md` | this report | — |

## Verification

Environment: Windows RDP `C:\dgps4-a11`, Python `3.12.10`, capstone `5.0.7`,
pefile `2024.8.26`, unicorn `2.1.4`; branch `agent-11/help-p41` at base
`6ed57ab`. Commands run from `C:\dgps4-a11\repo`:

1. Raw-PE probe:
   `python tools\rev\p41_agent11_probe.py --emit analysis\rev\p41_agent11_bytefacts.json --check`
   -> `p41 agent-11 probe: all_checks_passed=True checks=6 passed=6 failed=0`
   (`exe_size`, `exe_sha256`, `anchor_instructions` 95/95, `direct_edges` 58/58,
   `rip_targets` 2/2, `demobuild_stub_bytes` first 8 bytes
   `32c0c3cccccccccc`).
2. Real-body vector emulation:
   `python tools\rev\p41_agent11_emu.py --emit analysis\rev\p41_agent11_vectors.json --check`
   -> `p41 agent-11 emu: all_passed=True vectors=58 passed=58 failed=0`; groups:
   Gate 8/8, Erase 5/5, HSA 8/8, RSIP 10/10, GSA 5/5, HSS 9/9, Clear 4/4,
   Lookup 6/6, Rebuild 3/3.
3. Determinism: each tool was rerun twice to separate temp files
   (`%TEMP%\p41_work\bf_{a,b}.json`, `vec_{a,b}.json`); both runs produced
   identical SHA-256 values matching the committed artifacts:
   `afbb4c56…` (bytefacts) and `649c08d6…` (vectors).
4. Regression tests:
   `python tests\rev\test_p41_agent11_outer_glue.py -v`
   -> `Ran 20 tests in 35.889s` / `OK` (initial run), and final rerun after the
   emulator banner edit `Ran 20 tests in 35.176s` / `OK` (schema/counts/hashes,
   anchor and edge spot checks, vector outcome checks, and subprocess re-run
   equality against committed JSON).
5. Hygiene: only the 7 new `p41_agent11_*` files and this report are staged;
   `.pyc`/`__pycache__` removed; no `.exe`/`.dll`/`.pak`/media/assets added.

## Handoff / Next steps

- **p41 owner (agent-28)** and **p06 owner (agent-1)**: merge/reuse
  `docs/rev/p41_agent11_outer_glue.md` for the outer SearchMode/Soul glue; the
  artifacts in `analysis/rev/p41_agent11_*.json` are deterministic and
  reproducible via the two `tools/rev/p41_agent11_*.py` commands above.
- **Dossier auditor (agent-2)** / **agent-41**: apply the 8 targeted
  corrections above to `search_functions.json`/`search_dossier.md`
  (`GetSearchAssignments` description, `HandleSearchStarted` strides,
  `ClearSearchAssignments` thunk-vs-body/VA and cleanup claim,
  `HandleSoulAcquired` details, gate formula, `LookupSoulData` flow, rebuild
  helper details, `MakeInteractPointData` coverage note).
- **Next probe if full fidelity is needed**: vectorise
  `MakeInteractPointData 0x144e2ee00` (247 insns) and the
  `ClearSearchAssignments` replay branch `[this+0x190]!=0`; both are explicit
  remaining gaps, not claimed as verified here.
- **Overlap avoidance**: agent-54 keeps `0x144e1a480`/`0x144d22580`/
  `0x144e1cc10`; agent-18 keeps U02/replay; agent-30 keeps `HasKeyItem`;
  agent-60 keeps U09/U10/U15/U20; agent-48 keeps U05/U03; agent-47 keeps
  U16/U17; agent-8/54 keep slot84/U11. None were modified or duplicated.

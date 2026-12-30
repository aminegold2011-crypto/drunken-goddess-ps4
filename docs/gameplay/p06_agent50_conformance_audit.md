# p06 agent-50 — recovered native search/collection vs host rules conformance audit

**Task:** p06 "Recover exact search/collection rules and missing-event behavior" (helper slice, agent-50)
**Branch:** `agent-50/help-p06` (base `origin/main` `6ed57abf0df3c502e2e0d39bbe39e04c95f47ef4`)
**Scope:** cross-check recovered shipping-exe rules against the current host reference implementation in `src/gameplay/search_collection.*`, `src/gameplay/search_runtime.*`, `src/gameplay/search_collection_data.inc` and tests; deliver a recovered-vs-host divergence matrix, deterministic conformance vectors, an independent native model, empirical host observations, and a proposed owner patch payload. No owner/host file was modified; all deliverables are new `p06_agent50_*` files plus `tests/rev/test_p06_agent50_conformance.py` and `reports/helpers/p06-agent-50.md`.

## Evidence classes

| Class | Meaning in this document |
| --- | --- |
| **Confirmed native** | Read from shipping-exe bytes / Unicorn execution of shipping-exe bodies by delivered helper dossiers: agent-13 (`AcquireSoul` 0x144e293e0, eligibility 0x144e2f600, Draw 0x144e2c080, Build 0x144e2a3f0, 40 vectors), agent-11 (glue), agent-12 (U08 targeting), agent-23/agent-60 (U09/U10/U15/U20/persistence), agent-45 (decoded scripts), agent-47 (U14/U19/U21), agent-48/agent-58 (persistence fields/U05/U03), agent-55 (U13). |
| **Confirmed host** | Obtained by compiling `tools/gameplay/p06_agent50_host_probe.cpp` against the current host `src/gameplay/search_collection.cpp` (+ headers) with g++ and running it; raw output archived in `analysis/gameplay/p06_agent50_host_observations.json`. |
| **Hypothesis / blocker** | Explicitly listed in "Blockers and limits" (challenge gate obj+0x124 branch, level-data cooked field mapping, FixedSeed srand source). |

Source of truth exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size `151,393,064` bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

## Deliverables (all new files)

| File | sha256 | Purpose |
| --- | --- | --- |
| `tools/gameplay/p06_agent50_conformance.py` | `e041528252bc8af45b2962584a1f1d83c6793b22c72a5681c6079b5ee92811f3` | stdlib-only independent native model (acquire/eligibility/draw/build) + host observation/divergence checks + host source-anchor drift checks; `--check` exits 0 only when all pass |
| `tools/gameplay/p06_agent50_host_probe.cpp` | `ed89fb9e8afab1c58e24d5700aa57e02d8d647e42ed4bbe4a8c49731ea84b91a` | standalone C++ probe against current host sources emitting the host observations JSON (no CMake edit) |
| `analysis/gameplay/p06_agent50_conformance_vectors.json` | `2921446275435690ce3f46ad8eabb5ac96232e07cc2a6b35ed8f3f046795ce62` | 40 normalized native vectors (17 acquire, 14 eligibility, 7 draw, 2 build) + 12 divergence cases (D01–D12) |
| `analysis/gameplay/p06_agent50_host_observations.json` | `34af5ca114aab399ebc04630cedc6c1ceb52f77a4917d2dfe447d93d2fe835fc` | actual output of the compiled host probe at base `6ed57ab` |
| `analysis/gameplay/p06_agent50_owner_patch_payload.json` | `273f2c9dca8e566c30cc3e0db4ab76afd8fe98b35a0111588c512712f05dd5cf` | structured proposed owner fold-in payload: 8 patches (P01–P08), 3 blockers (B01–B03) |
| `tests/rev/test_p06_agent50_conformance.py` | `d1df6fe4f89c38b2ebba89097f6204de1e19907ab697244c431042be4a7329f3` | 8 stdlib unittest tests (no pytest dependency) |

## Commands run and observed results

Host probe build/run (MinGW g++ on this VM, host sources untouched):

```powershell
g++ -std=c++20 -O1 -I src -I src\save\include tools\gameplay\p06_agent50_host_probe.cpp src\gameplay\search_collection.cpp -o $env:TEMP\p06_agent50_host_probe.exe
& $env:TEMP\p06_agent50_host_probe.exe > analysis\gameplay\p06_agent50_host_observations.json
```

Deterministic harness:

```text
> python tools\gameplay\p06_agent50_conformance.py --check
[rng] PASS seed=0x12345678 bound=100 count=5 native_lcg=[58, 86, 47, 67, 30] (state=0x4e837367) host_splitmix=[35, 67, 99, 69, 4]
[divergence] PASS 8 host-vs-native divergence checks
[source-anchors] PASS 12 host-source anchors
[native-vectors] PASS 40/40
[summary] native_vectors=40/40 divergence_cases=12 host_divergence_checks=8 source_anchors=12 failures=0
```

Tests:

```text
> python tests\rev\test_p06_agent50_conformance.py
Ran 8 tests in 0.062s
OK
```

## Native vector conformance (40/40)

The normalized vectors were extracted from agent-13's Unicorn vectors of shipping-exe bodies (`analysis/rev/p06_agent13_emu_vectors.json`, branch `agent-13/help-p06` @`2153566`). Normalization notes are recorded in the JSON `source.attribution.normalization_notes`:

- Acquire expected values come from emulator outputs (`rax`, `coins_after`, `effective_required_coin_decision`, `acquired_map_increment`, `recent_ids_after`, `spawn_ids_after`, `set_coin_calls`).
- Eligibility vectors 09/10 omitted the required-soul map stub counts from serialized inputs; `required_soul_counts` `{119:1,136:0}` / `{119:1,136:1}` were added from those vector descriptions/emulator stub setup.
- Build vectors seed Draw with `seed_state = rand_value` because `BuildSearchAssignments` copies CRT `rand()` into both dwords of the seed pair and Draw evolves only `seed+4`.

The independent Python model matches all 40 observed vectors, including exact final LCG states for every draw vector: `draw_01` `0x956d2a43`, `draw_02` `0x0c8fced5`, `draw_03` `0x1a62fff4`, `draw_04` `0xc0c97251`, `draw_05` `0xefba202a`, `draw_06` `0x9c2545bd`, `draw_07` `0x734b2f29`; and build wrapper mapped value lists for `build_01` (`0xabcd0081..83`) and `build_02` (`0xabcd0091` only after zero/missing slot filtering).

## Recovered-vs-host divergence matrix

Severity is impact on faithful behavior if the host rules are used as-is. All "host evidence" line numbers are against base `6ed57ab`.

| ID | Rule/area | Native (confirmed evidence) | Host (current behavior, evidence) | Proof | Severity |
| --- | --- | --- | --- | --- | --- |
| D01 | Assignment/draw RNG & determinism | `Build` 0x144e2a3f0 seeds with CRT `rand()` IAT 0x1468f2e28 (QPC-based srand, FixedSeed branch at 0x144468878); Draw LCG `new=(old*0x0bb38435+0x3619636b) mod 2^32`, `frac=float((new>>9)|0x3f800000)-1.0f`, `idx=trunc(frac*n)` | SplitMix64 `state+=0x9E3779B97F4A7C15` + mix; `uniform(b)=next_u64()%b`; fixed seeds `draw_seed=0x4452415731380001` etc. (`search_collection.cpp:797-809`, `search_runtime.h:122-130`, `search_runtime.cpp:325-332`) | seed `0x12345678` uniform(100)x5: native `[58,86,47,67,30]` vs host `[35,67,99,69,4]` (probe + harness) | critical |
| D02 | Acquire cost rate multiplier | `AcquireSoul` 0x144e293e0: `required=clamp(floor(double(max(0,soul+0xf0))*double(rate)),0,INT_MAX)`; rate `f32[0x144e0ab30(progress)+0x40]`, non-finite or <0 -> `1.0f`; `required==0` skips SetCoin | Charges `max(0,soul.required_coin)` directly, no rate input/multiplier (`search_collection.cpp:1389-1391`, `1243`) | probe base 33, native rate 1.5: native required 49 vs host spent 33 from coins 100 (host 67) | critical |
| D03 | Unique category re-acquire | Owned rejection only when category != 1; category 1 skips owned check and increments count map (acquire_07, elig_08) | `acquire_soul` rejects any `state.owns_soul(soul_id)` -> AlreadyOwned; eligibility sets already_owned unconditionally (`search_collection.cpp:1365-1373`, `1194-1198`) | probe: first acquire ok, second ok=false error=AlreadyOwned coins=45; native second acquire expected ok and 10 total spent | high |
| D04 | Acquire gating | `AcquireSoul` checks only soul found, `soul+0x30` enabled, non-unique owned count, coins >= scaled required; never reads AppearOn/level/phase/tips/drinks | `acquire_soul` calls `evaluate_soul_availability` which enforces appear_on vs last_result, levels, level_win_count, required souls/drinks/tips, affordability; rules `acquire_soul` never checks `enabled` (`search_collection.cpp:1374-1382`, `1192-1249`) | probe: Win-only soul on Lose -> host ok=false NotAvailable reasons=[appear_on]; native AcquireSoul succeeds (required 0) | critical |
| D05 | Affordability boundary | Rate scaling makes base 100 at rate 1.25 cost 125, so coins 120 rejects | Host checks/charges unscaled 100, so coins 120 succeeds leaving 20 | probe: native required 125 > coins 120 reject vs host ok spent 100 | high |
| D06 | Recent soul history | Append to `+0x118` (0x144e31de0), cap 5 dropping oldest (acquire_09: `[1,2,3,4104]`; acquire_10: `[2,3,4,5,4105]`); persistence read trims to 5 | `RuntimeOptions.recent_soul_history_limit=16`; `note_soul_acquired` removes duplicates, inserts front (unique, newest-first), truncates (`search_runtime.h:126-130`, `search_runtime.cpp:835-848`) | probe runtime_options=16; vectors acquire_09/10 prove cap 5 | medium |
| D07 | Draw/assignment algorithm structure | Draw 0x144e2c080 passes: AppearOn mode matrix + dedupe; forward Fisher-Yates over filtered level bytes; limit/cap clamps; A=category0 grouped-uniform by u64 group_key (`obj+0xf8`, key 0 own group, group weight=max member, then rng(member_count)); B=category1 weighted; 12-byte records {byte, id}; stop when both pools empty | `build_soul_assignments` puts fixed-spot souls first then SplitMix shuffle of non-fixed `draw_weight>0` over 7 plain spots; `draw_souls` samples weighted soul pool by `uniform(1e6)/1e6*total` without replacement (`search_runtime.cpp:126-174`, `search_collection.cpp:1280-1342`) | 9 vectors match native model exactly; probe `draw_souls` seed 0x12345678 weights [15,5] count 1 -> `ProbeA` via SplitMix weighted pool (different algorithm) | critical |
| D08 | Eligibility predicates | 0x144e2f600: enabled, non-unique acquired count<=0, level>=obj+0x108, level in obj+0x110 list if nonempty, phase>=obj+0x120, RequiredSoulIDs counts>=1, obj+0x138 FinalFlagSatisfied, HasFinalLevelFlag -> obj+0x198==0; obj+0x124 branch blocker | `evaluate_soul_availability`: owned_souls/ever lists, appear_on vs active_result_name (empty=>Win), min/allowed game level, level_win_count, required souls (owned ref), unlocked special drink count, required tip, hook, affordability; no phase/final-flag predicates (`search_collection.cpp:1192-1249`, `search_collection.h:336-383`) | 14/14 eligibility vectors match native model; host availability on Win-only/Lose gives appear_on reason | high |
| D09 | Level advance & key return | Gate 0x144e2e820: level+0x90!=0; level+0x91!=0 requires soul+0x31a approval and skips win threshold else win+add>=level+0xa8; keys level+0x98 in owned +0xc8. TryAdvance 0x144e35b20 strips new level+0x70 keys. Return target = win + (ClearedRound<CurrentRound) (0x144e2b060/0x144e35a30) | `check_level_advance` uses level.advance.enabled/required_key_items/required_level_win_count/require_script_approval + script_approved_levels; `record_level_win` matches exact new win count against key_items_returned_on_win; `advance_level` resets win count/rounds (`search_collection.cpp:1564-1690`) | source audit (host behavior asserted by existing tests; no new synthetic probe) | high |
| D10 | Persistence schema / rabbit flag | `BCS_SearchSaveState` 12 fields incl. int32 PlayerAlcohol/FamAlcohol, RabbitAssignments `{SpotName,MemoID,bFound@0x10}`, bRabbitFound, bInProgress/bWin/Remaining@+0x28c/Max@+0x290/SoulAssignments@+0x298/RabbitSpotName@+0x2a8/bFamRoomDocumentsRead@+0x2c8/bBarDrinkUsed@+0x2c9; soul maps save+0x1f0 (counts), +0x240 owned minus returned +0xe8, +0x250 ever, +0x260 pending, +0x270 recent cap5; SaveDataVersion 0x13 | `face_down` boolean inverted meaning vs `bFound`; alcohol doubles; `lock_drink`/`reset_glass_location` search fields; owned/ever derived from counts>0 or recent (`search_runtime.cpp:176-205`, `446-716`, `search_runtime.h`) | source audit against agent-48/agent-58 field maps + probe catalog/face_down anchor | high |
| D11 | U14 missing event/asset | DemoBuild stub 0x144480680 bytes `32 c0 c3 cc` false; CS_Serach_ConfirmFinishSearch case0 DemoBuild+KEY_GOLD -> CS_EVENT_060_00 absent from exe/scripts/assets => dead branch. `T_SRS_G_NoGradient` exists: package ac42cb88106d1c54, 99-byte 512x1 RGBA8 opaque white PNG sha256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`, 16 texture slots in MI_PP_SRSOutline / _Search | SearchState.demo_build settable; `resolve_stool_flow` keeps DemoBuild+KEY_GOLD reachable -> Event060DemoGoldMissing + EventScriptMissing(CS_EVENT_060_00); limitations U14 still lists both missing (`search_collection.cpp:517-524`, `1762-1765`, `search_collection_data.inc:4074`) | probe stool flow: demo_gold branch missing_asset=true script CS_EVENT_060_00; live state branch FamTalkNormal | medium |
| D12 | Search counters / alcohol | OnUpdateAlcohol 0x144e20da0 formula `clamp((s32[cfg+0x124] idiv s32[G+0x208])+1, 1, s32[G+0x204])`, guards sm+0x1f2/+0x213, writes +0x74/+0x78, broadcasts +0x90/+0x80 on change; ReduceSearchCount 0x144e1b8d0 no lower clamp + broadcast +0x80; ClearSearchCount 0x144e1a020; resume gate save+0x28>=7 & save+0x280!=0 | `set_alcohol` clamps doubles [0,kMaxCounter]; `set_search_counts` clamps [0,kMaxCounter] and remaining<=max when max>0; no formula/reduce-to-negative/broadcast implementation (`search_runtime.cpp:334-345`, `search_collection.h:336-383`) | source audit + agent-30/agent-60 U09 vectors | medium |

## Proposed owner fold-in

`analysis/gameplay/p06_agent50_owner_patch_payload.json` contains 8 patches (P01 owner oracle fold of 40 vectors; P02 native RNG/draw; P03 acquire rules; P04 eligibility; P05 level advance/key return; P06 persistence/rabbit fields; P07 U14 dead-branch/texture; P08 counters/alcohol) with native evidence, proposed host changes, acceptance commands, and 3 recorded blockers:

- **B01** eligibility `obj+0x124` challenge-gate branch (stubs 0x144dcdac0/0x14115d520) is not vector-covered.
- **B02** cooked JSON field mapping for `GetLevelData` 0x144e0aec0 offsets `+0x58` limit / `+0x5c` weight cap / `+0x60/+0x68` level bytes is not yet mapped; vectors supply the values directly.
- **B03** `FixedSeed` branch srand argument source (`r15d` at 0x144468869) unresolved; exact process determinism only when FixedSeed is configured.

Additional confirmation limits:

- Host behavior for D09/D10/D12 is source-audit based (not all rules could be exercised through `search_collection.cpp` alone without linking `search_runtime.cpp` and save payload code); D01–D07, D11 have direct probe/harness evidence.
- The gate epsilon in `0x144e36370` was not extracted; vectors only distinguish exact `1.0f` from zero/nonzero dword `+4`, so the model uses `abs(rate-1.0)<=1e-6` as a vector-compatible predicate.
- Native vectors are static/Unicorn-derived evidence from agent-13 plus independent Python reimplementation here; no live original-game process or PS4 hardware execution was performed in this slice.

## Host source drift anchors

`p06_agent50_conformance.py` asserts 12 exact host-source strings still present (SplitMix64 comment/`% bound`, unscaled cost, owned check, affordability, weighted draw `uniform(1000000)`, dead DemoBuild stool branch, U14 limitation, `recent_soul_history_limit = 16`, runtime front-insert, `face_down = true`, stale `BuildSearchAssignments not decompiled` doc line). When the owner applies the patches above, update these anchors and the expected divergence observations together with the new host tests; until then the harness fails loudly on host drift.

## Handoff / next steps

1. Owner agent-1: fold `conformance_vectors.json` native vectors + oracle expectations into `analysis/gameplay/search_rules_recovered.json` / owner tests and apply P02–P08 in priority order (P02/P03/P04 first; they affect gameplay correctness).
2. Resolve B01 (challenge gate) and B02 (level-data cooked field names) during p06 integration; B03 only matters for exact FixedSeed repro.
3. Re-run `python tools/gameplay/p06_agent50_conformance.py --check` after host changes; expected new failures are the intended divergence checks (which then get replaced by host-native parity assertions).

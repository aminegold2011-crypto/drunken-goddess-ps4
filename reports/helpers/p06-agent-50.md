# p06 — agent-50 helper: recovered native vs host search/collection conformance audit

## Summary

Helper slice on p06 (owner agent-1): cross-checked the recovered shipping-exe search/collection rules against the current host reference implementation in `src/gameplay/search_collection.*`, `search_runtime.*`, `search_collection_data.inc` and tests. Delivered a 12-rule divergence matrix (D01–D12), 40 normalized native conformance vectors (17 acquire, 14 eligibility, 7 draw, 2 build), an independent stdlib Python model that reproduces all 40 Unicorn-observed exe vectors, a standalone C++ probe that empirically measures current host behavior (8 findings), an 8-patch proposed owner payload with 3 blockers, a stdlib unittest suite, and this report. All files are new `p06_agent50_*` files plus `tests/rev/test_p06_agent50_conformance.py` and this report; no owner/host file was edited. Base `origin/main` `6ed57abf0df3c502e2e0d39bbe39e04c95f47ef4`; branch `agent-50/help-p06`.

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064, image base `0x140000000`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`. Native vectors were captured by agent-13's Unicorn execution of shipping-exe bodies (`agent-13/help-p06` @`2153566`, `analysis/rev/p06_agent13_emu_vectors.json`); agent-50 independently reimplemented the rules in Python and replayed them. Host observations were produced by compiling and running `tools/gameplay/p06_agent50_host_probe.cpp` against the current host sources on this VM. No live game process and no PS4 hardware were run.

## Findings

Confirmed divergences (full evidence table with exe VAs, host file:line refs and proof in `docs/gameplay/p06_agent50_conformance_audit.md`):

- **D01 critical — assignment/draw RNG & seeding.** Native `BuildSearchAssignments` 0x144e2a3f0 seeds via CRT `rand()` IAT 0x1468f2e28 into both seed-pair dwords; `DrawSearchAssignments` 0x144e2c080 evolves only `seed+4` with LCG `new=(old*0x0bb38435+0x3619636b) mod 2^32`, `frac=float((new>>9)|0x3f800000)-1.0f`, `idx=trunc(frac*n)`. Host uses SplitMix64 with fixed seeds and `next_u64()%bound`. Probed seed `0x12345678` uniform(100)×5: native `[58,86,47,67,30]` (final state `0x4e837367`) vs host `[35,67,99,69,4]`.
- **D02 critical — soul cost multiplier ignored.** Native `AcquireSoul` 0x144e293e0 computes `required=clamp(floor(double(max(0,soul+0xf0))*double(rate)),0,2147483647)` with rate at `f32[0x144e0ab30(progress)+0x40]` and non-finite/negative fallback `1.0f`; host charges `max(0,required_coin)` unscaled. Probe: base 33, native rate 1.5 => native required 49 vs host spent 33 from 100 coins (67 left).
- **D03 high — unique-category reacquire.** Native category 1 skips the owned-count check and increments counts (acquire_07, elig_08); host rejects any owned soul with `AlreadyOwned` (probe second acquire ok=false error=`AlreadyOwned`, coins 45).
- **D04 critical — acquisition gating.** Native `AcquireSoul` checks only soul found, enabled, non-unique owned count and coins; host calls `evaluate_soul_availability` (AppearOn vs last_result, levels, wins, required souls/drinks/tips). Probe: Win-only soul on Lose rejected by host `NotAvailable` reasons `[appear_on]` while native AcquireSoul succeeds.
- **D05 high — affordability boundary.** Base 100 × rate 1.25 = 125 rejects at coins 120 natively; host accepts and spends 100 (probe host_coins_after=20).
- **D06 medium — recent soul history.** Native append old→new cap 5 (acquire_09/10); host `RuntimeOptions.recent_soul_history_limit` defaults to 16 and `note_soul_acquired` front-inserts unique (probe options value 16).
- **D07 critical — draw/assignment structure.** Native passes: AppearOn mode-matrix pass, filtered level-byte Fisher-Yates, limit/cap clamps, category0 grouped-uniform by `group_key` `obj+0xf8` (group weight = max member weight, then `rng(member_count)`), category1 weighted, 12-byte records; host `build_soul_assignments`/`draw_souls` shuffle fixed seeds and sample a weighted soul pool (`uniform(1000000)/1e6*total`). All 7 draw vectors + 2 build vectors match the native model exactly (including final states `0x956d2a43`, `0x0c8fced5`, `0x1a62fff4`, `0xc0c97251`, `0xefba202a`, `0x9c2545bd`, `0x734b2f29`); host probe `draw_souls` weights [15,5] seed 0x12345678 count 1 picked `ProbeA` via SplitMix.
- **D08 high — eligibility predicate sources.** Native 0x144e2f600 uses acquired-count map (`>=1` for RequiredSoulIDs), level/phase gates, `obj+0x138` FinalFlagSatisfied, HasFinalLevelFlag→`obj+0x198`; host uses owned/ever lists, appear_on vs active_result (empty=>Win), level_win_count, required special drinks/tips, affordability; no phase/final-flag gates. 14/14 eligibility vectors pass.
- **D09 high — level advance/key return.** Native `LevelAdvanceGate` 0x144e2e820 uses `level+0x90/+0x91`, approval `soul+0x31a` skips win threshold, threshold `win+add>=level+0xa8`, keys `level+0x98` in `soul+0xc8`; `TryAdvance` 0x144e35b20 strips new `level+0x70`; return target `win+(ClearedRound<CurrentRound)` 0x144e2b060/0x144e35a30. Host uses catalog advance flags/exact win count match/script_approved_levels.
- **D10 high — persistence/rabbit fields.** Native `BCS_SearchSaveState` (descriptor 0x1478dd960) 12 fields with int32 alcohol and rabbit `bFound`; RabbitAssignments stride 0x14 `{SpotName,MemoID,bFound@0x10}`; soul maps `/0x1f0` counts, `/0x240` owned minus returned `/0xe8`, `/0x250` ever, `/0x260` pending, `/0x270` recent cap5; SaveDataVersion 0x13. Host uses `face_down` inverted semantics, doubles for alcohol, lock_drink/reset_glass_location search fields, derived owned/ever lists.
- **D11 medium — U14 missing event/asset.** Native DemoBuild stub 0x144480680 bytes `32 c0 c3 cc` return false; CS_Serach_ConfirmFinishSearch case0 DemoBuild+KEY_GOLD→CS_EVENT_060_00 is a dead branch absent from exe/scripts/assets. `T_SRS_G_NoGradient` is resolved, not missing: 99-byte 512x1 RGBA8 opaque white PNG sha256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e` in IoStore package ac42cb88106d1c54 bound to 16 slots of MI_PP_SRSOutline/_Search. Host probe shows `resolve_stool_flow` keeps `Event060DemoGoldMissing` + `EventScriptMissing(CS_EVENT_060_00)` reachable when `demo_build=true` plus KEY_GOLD, and catalog U14 still lists both missing.
- **D12 medium — counters/alcohol.** Native OnUpdateAlcohol 0x144e20da0 formula `clamp((s32[cfg+0x124] idiv s32[G+0x208])+1, 1, s32[G+0x204])` writes +0x74/+0x78 with +0x90/+0x80 broadcasts; ReduceSearchCount 0x144e1b8d0 has no lower clamp; ClearSearchCount 0x144e1a020 broadcasts +0x80/+0xa0. Host adapter only clamps doubles/ints via `set_alcohol`/`set_search_counts`.

Blockers/limits recorded: **B01** eligibility `obj+0x124` challenge branch (stubs 0x144dcdac0/0x14115d520, not vector-covered); **B02** cooked field mapping for `GetLevelData` 0x144e0aec0 offsets `+0x58/+0x5c/+0x60/+0x68` (limit/weight cap/level bytes) not yet mapped; **B03** `FixedSeed` srand source `r15d` at 0x144468869 unresolved. Host D09/D10/D12 are source-audit divergences; D01–D07/D11 have direct empirical probe/vector evidence.

## Changes

New files only (all on `agent-50/help-p06`):

| File | sha256 | Notes |
| --- | --- | --- |
| `tools/gameplay/p06_agent50_conformance.py` | `e041528252bc8af45b2962584a1f1d83c6793b22c72a5681c6079b5ee92811f3` | native model + host divergence/checks + source anchors; `--check` |
| `tools/gameplay/p06_agent50_host_probe.cpp` | `ed89fb9e8afab1c58e24d5700aa57e02d8d647e42ed4bbe4a8c49731ea84b91a` | standalone host probe; compiles against current host sources |
| `analysis/gameplay/p06_agent50_conformance_vectors.json` | `2921446275435690ce3f46ad8eabb5ac96232e07cc2a6b35ed8f3f046795ce62` | 40 native vectors + RNG comparison + 12 divergence cases |
| `analysis/gameplay/p06_agent50_host_observations.json` | `34af5ca114aab399ebc04630cedc6c1ceb52f77a4917d2dfe447d93d2fe835fc` | actual host probe output (catalog 54 souls, 29 spots, 8 rabbits, 5 levels, 3 key items, 12 drinks) |
| `analysis/gameplay/p06_agent50_owner_patch_payload.json` | `273f2c9dca8e566c30cc3e0db4ab76afd8fe98b35a0111588c512712f05dd5cf` | 8 proposed patches P01–P08 + blockers B01–B03 |
| `docs/gameplay/p06_agent50_conformance_audit.md` | — | full matrix with exe VAs, host file:line refs, commands/results, confidence labels |
| `tests/rev/test_p06_agent50_conformance.py` | `d1df6fe4f89c38b2ebba89097f6204de1e19907ab697244c431042be4a7329f3` | 8 unittest tests (stdlib only; pytest not installed on VM) |
| `reports/helpers/p06-agent-50.md` | — | this report |

## Verification

Commands actually run and observed output:

```powershell
g++ -std=c++20 -O1 -I src -I src\save\include tools\gameplay\p06_agent50_host_probe.cpp src\gameplay\search_collection.cpp -o $env:TEMP\p06_agent50_host_probe.exe
& $env:TEMP\p06_agent50_host_probe.exe > analysis\gameplay\p06_agent50_host_observations.json
python tools\gameplay\p06_agent50_conformance.py --check
python tests\rev\test_p06_agent50_conformance.py
```

Results:

- Host probe emitted valid JSON (`host_checks_ok: true`); key observations: RNG `[35,67,99,69,4]`; acquire rate case spent 33 (native 49); unique second acquire false/AlreadyOwned/coins 45; afford case coins 120 ok spent 100 (native needs 125 -> reject); appear-on-Lose ok=false/NotAvailable/`[appear_on]`; draw_souls picked `ProbeA`; recent limit 16, draw_seed `0x4452415731380001`; stool demo gold branch `Event060DemoGoldMissing` script `CS_EVENT_060_00` missing_asset=true.
- Harness: `[rng] PASS ... native_lcg=[58, 86, 47, 67, 30] (state=0x4e837367) host_splitmix=[35, 67, 99, 69, 4]`; `[divergence] PASS 8 host-vs-native divergence checks`; `[source-anchors] PASS 12 host-source anchors`; `[native-vectors] PASS 40/40`; `[summary] ... failures=0`; exit 0.
- Unit tests: `Ran 8 tests in 0.062s` / `OK` (run twice: direct script and subprocess `--check` inside test).
- A first harness run failed with `TypeError: object of type 'int' has no len()` on reject `broadcast_calls` normalization; fixed to compare integer `broadcast_calls == 0`, then all checks passed.

## Handoff / Next steps

1. Owner agent-1: fold the 40 normalized vectors into the owner oracle (`analysis/gameplay/search_rules_recovered.json`) and apply P02/P03/P04 first (RNG + draw, acquire cost/gating, eligibility), then P05–P08 from `analysis/gameplay/p06_agent50_owner_patch_payload.json`.
2. Resolve B01 (challenge gate `obj+0x124`) and B02 (cooked field names for level `+0x58..+0x68`) before finalizing the level-data portion of the draw rewrite; B03 only affects exact FixedSeed reproducibility.
3. When host files change, update the 12 source anchors and expected host observations in `p06_agent50_conformance.py` / `vectors.json` together with new host parity tests; rerun `python tools/gameplay/p06_agent50_conformance.py --check` until it passes against the updated host.
4. Existing host test suites were not rebuilt in this slice (no host files changed); owner/integrator should run the full `dg_search_runtime_tests` target after applying patches.

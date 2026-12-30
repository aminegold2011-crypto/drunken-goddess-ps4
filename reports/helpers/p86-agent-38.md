# p86 — Helper report agent-38 (scoring/result adapters + edge parity vectors)

## Summary

Independent verification of owner agent-5's delivered `p86` tree
(`origin/agent-5/p86` @ `3249452b`, which includes helper merges
`agent-47/help-p86` @ `2e3b7054` and `agent-29/help-p86` @ `06ca3f75`) plus an
additive, deterministic edge/tie/rounding vector corpus for the recovered p07
scoring/result runtime.

Branch: `agent-38/help-p86`, based directly on `3249452b` (owner tree).
All owner claims reproduced on a fresh host build: baseline ctest **161/161**,
`p07_validate.py --exe` **OVERALL PASS**, conformance **414/414 + 72/72**,
clean-room audit **new=0**, trace hash `9b591e95711a7b4e` / seed-12345
`2107e5fbaadcf063`.

Additive deliverable: **246** new edge vectors (36 runners, 6 categories) in
`analysis/gameplay/p86_agent38_edge_vectors.json`, generated deterministically
by `tools/gameplay/p86_agent38_edge_vectors.py` from the recovered p07 oracle,
and matched **246/246 exact** by the C++ `dg_p16_agent5_scoring_conformance`
harness. With the two new ctests, full ctest is **163/163**.

## Findings

### Owner tree verification (all reproduced)

- Scoring facade/result adapters are genuinely rebound to recovered logic:
  `src/gameplay/scoring.cpp` drives `scoring_recovered.*`; `src/scoring_ui/*`
  resolves only real localized tables (no English fallback), and the owner
  session test covers the recovered `BustBartender` victory-coin default
  (`victory_coin|BustBartender|base=0 coins=0 resolved=true` in the full-round
  trace; synthetic `victory_coin_reward=100` hook is gone).
- `analysis/gameplay/r15_full_round_trace.txt` is **31,956 bytes**, sha256
  `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131`,
  containing `hash=9b591e95711a7b4e`; `gameplay.session_controller`
  (29/29 checks) passes including the seed-12345 golden `2107e5fbaadcf063`.
- Conformance canonical pins are consistent with the `b6fd9a2` vector corpus:
  `canonical_bytes=164377`, `canonical_sha256=41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`,
  414 vectors / 60 runners / 30 units, `--self-reference` 414/414 PASS.
- Clean-room audit `--diff`: `findings baseline=231 current=220; anchors
  removed/resolved=74; moved=121; new=0`; `new unclassified generic markers: 0`.
  Resolved anchors include `SCOR-CPP-*`, `SCOR-EV-*`, `SCOR-HDR-*`,
  `UI-FALLBACK-EN-*`, `UI-HDR-R17`, `UI-CHOICE-COST`, `SESS-CPP-HDR-01`,
  `SESS-SYN-COIN`, `SESS-POL-U16`, `SESS-T23-COMMENT`.
- `gen_scoring_data.py --check` is current: `src/gameplay/scoring_data.inc`
  52,699 bytes, sha256
  `45ebc740f4c3197e10a934d7f63861acc1585475bb09da7e1ad8aa913b0572a4`.
- `tests/gameplay/test_p16_agent4_result_ui_audit.py`: 20/20 unittest OK.

### Additive edge-vector coverage (agent-38)

- 246 vectors across categories `P86_EDGE_BOUNDS` (47), `P86_EDGE_OVERKILL`
  (29), `P86_EDGE_RANK` (17), `P86_EDGE_ROUNDING` (50), `P86_EDGE_SESSION` (40),
  `P86_EDGE_TIES` (63), exercising 36 distinct vector-runner functions:
  - floor/float32 rounding and NaN/Inf fallbacks in
    `apply_coin_gained_multiplier` (`0.5*1 -> 0`, `0.99999994` edge,
    `nan/inf -> fallback`), `calc_drink_deck_bonus` (`same==2` truncates
    `7.5 -> 7`, `same==3` doubles with int32 wrap `3*715827882 -> 0`),
    `effective_total_xp` (hard multiplier 0/tiny/negative/NaN paths, int32
    clamp, f32 precision floor), `rank_req_value` (cvtss2si round-half-even
    `10.25/10.75 -> 11`), `overkill_widget_sequence` (zero/negative dt,
    slide/fade duration boundaries).
  - exact ties/boundaries in `calc_level_for_xp` and `cumulative_xp_table`
    (normal 30 / hard 33 level-2 thresholds at `-1/0/+1`, hard-negative row
    fallback, row/rule-null, `MaxPlayerLevelOverride` 0/negative/>rows),
    `wb_coin_step`/`wb_coin_tick_sequence` (`ceil(diff/25)` at multiples of
    25), `make_signed_number_text` (`0`, `±999/±1000`, int32 min/max, leading
    space), `add_battle_xp` (early-outs, int32 saturation, LP carry), `add_coin`
    / `set_coin` (clamp/overflow/zero-event/cap boundaries), `apply_level_row`
    clamping, `get_difficulty` (final-level/demo/rule-count), growth
    notify/reset and retry option/text edges, advance-condition exact win ties
    and final-level cleared ties, `is_fam_overkill`/`calc_victory_coin_reward`
    at the strict `> 10` margin (`24-14=10` true, `23-14=9` false, status byte
    block, int32 excess wrap), rank thresholds (percent/offset/fixed/monotonic
    max) and trick-rank tie/clamp behavior.
- All 246 expected outputs were produced by the committed recovered oracle
  (`tools/gameplay/p07_scoring_model.py` via `p07_vectors.py::RUNNERS`) and
  the C++ runtime matched every one **exactly** (`failed=0`, `float_near_miss=0`).
  This validates the C++ recovered implementation against the oracle on these
  edges; the oracle's own exe evidence remains the 414-vector p07 dossier
  (88/88 exe fingerprints + 14/14 data checks PASS). No console/hardware PASS
  is claimed.

### Harness input-schema limitation observed (not a scoring mismatch)

- During development, a vector using string `"nan"` inside a `rule` override
  (`{"0x84": "nan"}`) failed in the C++ JSON adapter with
  `ERROR: Rule override value must be numeric: 0x84` (`src/gameplay/scoring_recovered.cpp:373`).
  JSON cannot encode NaN/Inf numbers and `Rule(const JsonValue&)` accepts only
  JSON numbers/bools/null, while Python `Rule` coerces `"nan"` via `float()`.
  This is an input-encoding asymmetry in the vector adapter, not a scoring
  runtime divergence: dedicated NaN/Inf multiplier paths are covered by
  existing vectors `H7_U08_018/019` and new `A38_R11/D14` (NaN multiplier
  fallback) which pass exactly on both sides. The corpus uses only
  JSON-representable rule overrides (the NaN rule-override case was replaced
  by a finite tiny-positive multiplier `1e-9 -> floor 0`).

### Remaining explicit blockers (unchanged, not hidden)

Owner's documented partial items remain open and are not claimed as passed:
p07 `U10` (`B_OVERKILL_RUNTIME`), `U11` (`B_RULE_UNSERIALIZED`), `U12`
(`B_COIN_END_SEMANTIC`), `U13` (`B_BOARD_DURATION`), `U14`
(`B_BP_BYTECODE`/`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`), `U16`
(`B_RETRY_OPTION_BYTES`/`B_SHOW_GROWTH_LEFT`), `U17`
(`B_DIFFICULTY_SAVE`/`B_DIFFICULTY_FINAL_LEVEL`), `U19`
(`B_RANK_HELPER`/`B_RANK_PERCENT_BRANCH`), `U20`
(`B_AUDIO_ORDER`/`B_RUNTIME_CAPTURE`); session policy-gated transitions
T06/T08/T10/T19/T23–T25/T27/T29/G09/G13 and T12/T13 predicates; and the 10
b14 hypothesis provenance rows in `scoring_data.inc`.

## Changes

All files are additive on top of `3249452b`; no source in other helpers' or
owner's slices was modified.

- `tools/gameplay/p86_agent38_edge_vectors.py` (new, 39,843 bytes, sha256
  `142c753eb2797775b487151d10b6ea5c62ef5d7dd3fc96a62aff74588608e0b7`) —
  deterministic generator/checker (`--write`, `--check`, `--print-summary`)
  computing expected outputs from `p07_scoring_model.py` via
  `p07_vectors.py::RUNNERS`.
- `analysis/gameplay/p86_agent38_edge_vectors.json` (new, 114,689 bytes,
  sha256 `67502b6a750cd6e35c67032c622ca5db8ab82e008d7c190ea89a76dca4713c48`) —
  schema `dgps4.gameplay.p86_agent38_edge_vectors.v1`, 246 vectors.
- `tests/gameplay/test_p86_agent38_edge_vectors.py` (new, 5,805 bytes, sha256
  `647943a3edbc7db7777ab54cf8833061207d51fd20de5c08f0af1dc29d76af9f`) —
  4 unittest cases: generator `--check`, schema/counts/unique IDs, recompute
  all expected outputs from committed inputs, and key edge-semantics locks.
- `tests/gameplay/CMakeLists.txt` (+14 lines, sha256
  `221bea361f861517a876b217142b8261d33fbe45507c3e59c4cb42c90147143f`) —
  additive, existence-gated ctests `gameplay.p86_agent38_edge_conformance`
  (C++ harness with the new corpus) and `gameplay.p86_agent38_edge_vectors`
  (unittest).

## Verification

Environment: Windows agent-38 RDP; g++ 14.2.0 (MinGW x86_64-posix-seh-rev2),
CMake 3.31.6, Ninja 1.13.2, Python 3.12.10. Original exe fetched with
`python bin\ps4-fetch.py ensure`: sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064 bytes.

Commands and observed outputs:

```text
cmake -S repo -B build-p86 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
cmake --build build-p86 -j 8
  -> clean build (505 targets), no errors
ctest --test-dir build-p86 -C Release --output-on-failure -j 8   (owner tree, before additive ctests)
  -> 100% tests passed, 0 tests failed out of 161
python tools\gameplay\p07_validate.py --exe <shipping exe>
  -> [data] hashes 5/5 PASS
     [vectors] 414/414 PASS units=30
     [dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS
     [constants] 111/111 PASS
     [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
     OVERALL PASS
python tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a38\build-p86\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
  -> records=486 parse_errors=0; p07_414 414/414 exact; extra 72/72 exact; [result] PASS
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus --self-reference
  -> canonical_bytes=164377 canonical_sha256=41d5367e...bdd36; vectors=414 runners=60 units=30; PASS
     [reference] checked=414 passed=414 failed=0 PASS
python tools\gameplay\p16_agent57_cleanroom_audit.py --diff
  -> findings baseline=231 current=220; anchors removed/resolved=74; moved=121; new=0
     new unclassified generic markers: 0
python tools\gameplay\gen_scoring_data.py --check
  -> up to date: src/gameplay/scoring_data.inc (52699 bytes, sha256 45ebc740...)
python -X utf8 -m unittest tests.gameplay.test_p16_agent4_result_ui_audit
  -> Ran 20 tests ... OK
ctest --test-dir build-p86 -R "^gameplay.session_controller$" -V
  -> Summary: 29/29 tests passed, 0 failed checks
python tools\gameplay\p86_agent38_edge_vectors.py --check --print-summary
  -> vectors=246 bytes=114689 sha256=67502b6a...4713c48; CHECK OK
python tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a38\build-p86\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p86_agent38_edge_vectors.json
  -> exit=0 records=660 parse_errors=0; p07_414 414/414 exact; extra 246/246 exact; float_near_miss=0; [result] PASS
python -X utf8 -m unittest tests.gameplay.test_p86_agent38_edge_vectors -v
  -> Ran 4 tests ... OK
cmake --build build-p86 -j 8   (reconfigure picks up new ctests)
ctest --test-dir build-p86 -C Release --output-on-failure -j 8
  -> 100% tests passed, 0 tests failed out of 163
git diff --check
  -> clean
```

Trace artifacts verified directly:

- `analysis/gameplay/r15_full_round_trace.txt`: 31,956 bytes, sha256
  `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131`,
  `hash=9b591e95711a7b4e`.
- Seed-12345 hash `2107e5fbaadcf063` asserted by
  `tests/gameplay/test_main_game_session_scenario.cpp:196` and passing in
  `gameplay.session_controller`.

## Handoff / Next steps

1. Integrator: `agent-38/help-p86` is additive on top of owner tree `3249452b`.
   If useful, cherry-pick the 4 additive paths (generator, JSON corpus,
   unittest, CMake ctest block) or simply take the report as independent
   verification; no owner/helper source files are touched, so there is no
   conflict with `agent-5/p86` (the CMake hunk appends after the existing
   `gameplay.p16_agent5_scoring_conformance` block).
2. Remaining p07/session blockers listed above stay open until runtime/exe
   captures (`B_*`) are available; the new edge corpus adds oracle-vs-C++
   differential coverage for ties/rounding/bounds but does not close those
   live-capture items.
3. Optional follow-up for tooling owners: allow JSON-representable NaN/Inf
   encoding (or explicit string coercion) in `Rule(const JsonValue&)` if
   rule-override NaN/Inf vectors are ever needed; currently such inputs throw
   `Rule override value must be numeric` in `src/gameplay/scoring_recovered.cpp:373`.

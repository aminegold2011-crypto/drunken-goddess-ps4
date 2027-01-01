# fix06 — helper verification (agent-29)

## Summary

Independent helper work on `fix06` against owner branch `origin/agent-28/fix06`
at `22cdb8c84696256e855a4f49a8539983e8848fa5` (owner report
`reports/tasks/fix06.md`), delivered on branch `agent-29/help-fix06`.

Delivered on the helper branch:

1. **U11 raw-PE evidence (agent-29 unique contribution).** Added exact
   original-exe anchors and the full 497-byte function digest for
   `HasEscapeSpecialSoul` (`0x144d91a70`, pdata range
   `0x144d91a70-0x144d91c61`, sha256
   `a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca`) to
   `tools/rev/p06_search_rules_probe.py`; probe checks grew 128 -> **138/138
   PASS**. Regenerated `analysis/rev/p06_search_rules_probe.json` (40,359 B,
   sha256 `c05dd225a7080e89512bb66ba6141f9edcf41a641072f10fbe3cf81ade303dd1`),
   updated the probe pins in the p06 test/doc and the recovered dossier
   `raw_pe_probe_json` metadata, then refreshed the cleanroom inventory pin
   (`analysis/gameplay/p16_agent57_cleanroom_inventory.json` sha256
   `988a8b4d546790d1bb2c782a16181812424688f0095aa948b59c2dca35a53bbf`,
   271,119 B).
2. **Reconciled the U11 oracle/vector fix with agent-52.** The original exe
   proves `HasEscapeSpecialSoul` is an all-entries AND loop with one qword key
   per entry (`obj+0x34`), not an OR over `soul_ids`. Agent-52 had independently
   reached the same conclusion and pushed `27c02804` (+ report `f82fd42f`) on
   `origin/agent-52/help-fix06`. To avoid two parallel fixes, I adopted the
   exact 12 overlapping U11 files from `27c02804` (oracle, vectors, direct
   tests, dossier JSON/Markdown, p16 conformance constant/extra vectors,
   `search_collection.cpp`, p16 catalog test) and layered the agent-29 probe
   evidence and refreshed pins on top.
3. **Fixed pre-existing p16_agent38 parity regressions on the owner tree.**
   On clean owner `22cdb8c8`, `tests.parity.test_p16_agent38_parity` failed 3
   tests because (a) the synthetic `search_flow` golden recorded a second
   N=5 challenge skip as success even though original `0x144e13590` rejects
   `(win+1)+N > required_wins` (10 required, win=5, N=5), and the emitter
   crashed with `KeyError: 'coins'` on that failure; (b) `fam_flow` still
   pinned the pre-`04095f67` D1 `new_cached_max` values (1/2) instead of the
   real cache-hit value 0. Fixed emitter, host hook, regenerated corpus and
   updated pins; all p16_agent38 parity/runner/host tests now pass.

Host-side evidence is complete and reproducible. PS4 hardware execution
remains **PENDING** (no console run in this task); residual unresolved
mechanics remain **35** (search 10, scoring 9, bar 16), unchanged from the
owner report.

## Findings

### Original exe: `HasEscapeSpecialSoul 0x144d91a70` (confirmed)

- Exact pdata range `0x144d91a70-0x144d91c61` = 497 bytes, sha256
  `a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca`.
- `0x144d91b34`: `cmp dword [rax+0x240],0; je 0x144d91c44` (`0f84` at
  `0x144d91b3b`) — empty entry array returns false.
- Loop 1 (stride `0x28`, entries at `+0x238`): calls resolution
  `0x1414ae5b0` (`e8` at `0x144d91b63`), checks class descriptor
  `0x144d063e0` (`e8` at `0x144d91b9e`), and requires
  `qword[entry_obj+0x34] != 0` (`0x144d91bc5`, `48 83 7f 34 00 74 78`).
- Loop 2: for every entry key loaded from `obj+0x34` (`0x144d91c27`), calls
  `IsSoulAcquired 0x144e2ea20` (`e8` at `0x144d91c2e`); map at `+0x78`,
  missing/negative/zero count fails, true iff count > 0.
- Success `mov al,1; jmp` at `0x144d91c40`, any failure `xor al,al` at
  `0x144d91c44`. All entries must pass (AND); one key per entry, not a
  `soul_ids` list.
- The oracle model now uses `soul_key_34` plus explicit `resolved`/`class_ok`
  (default False); vector corpus has 3 escape vectors (`all_acquired`,
  `partial`, `unresolved_entry`).

### Original exe: challenge skip gate `0x144e13590` (confirmed)

- Gate `(win+1)+N <= required_wins` is checked before mutation at
  `0x144e1364c-0x144e13652`; new win count is `(win+1+N)-1 = win+N`
  (`lea edx,[rdi-1]` feeding `SetLevelWinCount 0x144e12a30`).
- `advance_challenge_rounds` in `tools/gameplay/p06_search_rules_oracle.py`
  matches the exe. The stale synthetic p16_agent38 search golden was wrong:
  with `required_wins=10`, first N=5 skip succeeds (coins 600, win 5), second
  N=5 skip fails `exceeds_required_wins` with no mutation (coins 600, win 5,
  `challenge_advances=1`).

### FAM `reroll_cost` cache-hit erratum D1 (confirmed)

- After agent-50 `04095f67`, the cache-hit `jge` path (`0x144df0c67..0x144df0c87`)
  skips both stores, so `new_cached_max` stays `cached_max` (0 in the pinned
  cases) instead of being rewritten to `count`. Old golden had 1 and 2;
  regenerated golden has 0 for `epoch_match_count1_free1` and
  `epoch_match_count2_free1`; `epoch_mismatch_count5_free1` remains 5.

### Baseline regression reproduced on clean owner tree

On a detached worktree at `22cdb8c8` (`C:\dgps4-a29\work\verify-owner`, since
removed), `python -m unittest tests.parity.test_p16_agent38_parity` failed 3
tests: `test_replays_execute_byte_identically_to_goldens` (FAM actual
`159be268...` vs golden `0a69921f...`),
`test_write_corpus_regenerates_committed_files_byte_for_byte`
(`KeyError: 'coins'` at `tools/parity/p16_agent38_emit.py`), and
`test_separate_manifest_gate_passes_with_documented_coverage_gaps`.

## Changes

- Adopted from `27c02804` (agent-52 U11 fix, exact content):
  - `tools/gameplay/p06_search_rules_oracle.py`
  - `analysis/gameplay/p06_search_rules_vectors.json` (118,624 B, 311 vectors,
    sha256 `bdecaa6420c4246b3f6e1e15183ec2ef7aa2405e1d28ef74513294cbae7c1a88`)
  - `analysis/gameplay/p16_agent51_extra_vectors.json` (131,689 B, sha256
    `128168648d714f39b856e210bba8888a146c5c6d953ae3ac75801074b36a2b0e`)
  - `src/gameplay/search_collection.cpp`, `tests/gameplay/test_p16_agent17_search_catalog.cpp`
  - `tools/gameplay/p16_agent51_search_conformance.py`,
    `docs/gameplay/p16_agent51_search_conformance.md`,
    `analysis/gameplay/search_rules_recovered.json` (U11 rule text),
    `docs/gameplay/search_rules_recovered.md` (U11 rule text),
    `tests/gameplay/test_p06_search_rules.py` (U11 oracle/vector tests)
- Agent-29 additions:
  - `tools/rev/p06_search_rules_probe.py`: 5 U11 byte anchors, 4 rel32
    targets (including 6-byte `0f84` support), `fn:U11_HasEscapeSpecialSoul`
    digest; `analysis/rev/p06_search_rules_probe.json` regenerated (138/138).
  - `tests/gameplay/test_p06_search_rules.py`: probe pins updated to 138
    checks / new JSON sha256, plus assertions for the 10 U11 anchor IDs and
    their targets/digest.
  - `docs/gameplay/search_rules_recovered.md`: probe counts/hashes and U11
    anchor description.
  - `analysis/gameplay/search_rules_recovered.json`: `raw_pe_probe_json`
    40,359 B / `c05dd225...` / 138/138 and `host_verification` 138/138 only
    (sha256 `12e82bc575b2d2b8283dbf3b6ec9ce4f92e00207e042009f2a0220ea242d831a`).
  - `analysis/gameplay/p16_agent57_cleanroom_inventory.json`: pinned
    `search_rules_recovered.json` hash/bytes updated (inventory sha256
    `988a8b4d546790d1bb2c782a16181812424688f0095aa948b59c2dca35a53bbf`).
  - `docs/gameplay/p16_agent57_cleanroom_audit.md`: baseline inventory and
    source pins plus refresh changelog entry.
- p16_agent38 parity regression fix:
  - `tools/parity/p16_agent38_emit.py`: both N=5 challenge skips handled by
    one loop; failed calls record actual post-call state and diagnostics and
    emit no score delta.
  - `tools/parity/p16_agent38_host.cpp`: C++ `advance_challenge_rounds` now
    mirrors `native_advance_challenge_rounds` (all gates including
    `max_level > 1`, level match, enabled record, cost, win+1 sign, N>0,
    non-negative cost, coins, required_wins>0, `(win+1)+N <= required_wins`);
    score deltas emitted only on success.
  - Regenerated `p16_agent38_search_flow.jsonl` (75 records, 10,755 B,
    sha256 `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`),
    `p16_agent38_fam_flow.jsonl` (77 records, 11,299 B, sha256
    `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`),
    and `p16_agent38_manifest.json` (3,200 B, sha256
    `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`);
    scoring trace unchanged (169 records, sha256 `2db2e45e...`).
  - `tests/parity/test_p16_agent38_parity.py`: updated expected records/hashes,
    manifest sha, challenge assertion sequence (`[False, True, False]`,
    reasons `cost_mismatch` / `` / `exceeds_required_wins`, coins
    `[1000, 600, 600]`, wins `[0, 5, 5]`, `challenge_advances=1`), and added
    `new_cached_max` assertions (0/0/0/5).
  - `tests/parity/test_p16_agent38_host.py`: host parity expects
    `compared_record_pairs=74` (75 golden records minus rejected skip scores).

## Verification

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. Tools: Python 3.12.10, pefile 2024.8.26, capstone 5.0.7,
g++ 14.2.0 (MinGW), CMake 3.31.6, Ninja.

| Command | Result |
| --- | --- |
| `python tools\rev\p06_search_rules_probe.py --check --expect-json analysis\rev\p06_search_rules_probe.json` | PASS, JSON matches, `checks 138/138 passed; failed=0` |
| `python tools\gameplay\p06_search_rules_oracle.py --check` | `RESULT: PASS`, 311 vectors, sha256 `bdecaa64...c1a88`, pins 14/14, facts_groups 14 |
| `python tools\gameplay\p16_agent51_search_conformance.py --audit-corpus --audit-native --check-extra --selftest` | all 4 PASS (corpus 118,624 B sha `bdecaa64...`; native 40/40, 12 divergence cases; extra 160 vectors, model_pass 160; selftest 28 checks) |
| `python -m unittest tests.gameplay.test_p06_search_rules tests.gameplay.test_p16_agent51_search_conformance tests.gameplay.test_p16_agent57_cleanroom_audit` | Ran 66 tests, OK (skipped=1) |
| `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_runner tests.parity.test_p16_agent38_host` | Ran 37 tests, OK (71.4 s) |
| `python -m unittest tests.rev.test_p06_agent50_conformance` | Ran 9 tests, OK |
| `python -m unittest tests.ps4.test_fix06_ps4_gameplay_path_check` | Ran 21 tests, OK |
| `python tools\ps4\fix06\ps4_gameplay_path_check.py` | `RESULT PASS`, `cmake_ps4_define PASS`, `ps4_gameplay_entry PASS`, `ps4_guard_scan PASS files=565 host_only_skipped=47 violations=0` |
| `python tools\ps4\fix06\audit_fix06_ps4_closure.py --tree .` | PASS (exit 0), closure 34 targets / 124 sources (124 C/C++), host-only outside closure True |
| `python -m unittest tests.ps4.test_fix06_ps4_closure_audit` | Ran 47 tests, OK |
| `cmake -S tests\gameplay -B C:\dgps4-a29\work\build-gameplay -G Ninja -DCMAKE_CXX_COMPILER=g++ && cmake --build ... && ctest --test-dir ... --output-on-failure` | built all 52 build steps; **22/22 gameplay ctest passed** (includes search_collection, p06 vectors, p16_agent17 catalog, p16_agent51 conformance, p16_agent29 exe conformance) |

The probe JSON and all dossier/corpus/manifest hashes were re-read from disk
after the final edit and match the pins above.

## Handoff / Next steps

- Merge `agent-29/help-fix06` into the fix06 integration branch (or use it to
  replace the overlapping agent-52 U11 patch if that was not yet merged). The
  U11 oracle/vector/runtime content is byte-identical to agent-52 `27c02804`;
  this branch additionally carries the 10 U11 raw-PE anchors/digest, probe
  metadata pins, cleanroom inventory refresh, and the p16_agent38 parity fix.
  `analysis/gameplay/search_rules_recovered.json` and
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json` differ from
  agent-52's versions only by the probe metadata/hash pins described above.
- PS4 console runtime is still unverified: no PS4 hardware run was performed
  here. Agent-52's report records an Orbis ELF build (GNM off) on their
  branch; the final release gate still needs a real PS4 boot/playthrough and
  crash check (user-reported interim package crash) before claiming console
  PASS.
- Remaining root residuals are unchanged: search `unresolved_mechanics()` has
  10 residual slots (`U01,U02,U05,U07,U08,U11,U12,U18,U19,U21`, all
  `resolved_with_residual` — e.g. U11's recovered predicates are now exe-aligned
  and its remaining caveat is battle-side effect combination math), scoring 9
  (`U10-U14,U16,U17,U19,U20`), bar_rules 16, total 35. Agent-17's scoring
  U10-U20 work and the bar_rules rows are outside this helper patch and remain
  open for owners/other helpers.

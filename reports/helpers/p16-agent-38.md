# p16 — agent-38 p14 parity extension for search / scoring / Fam

## Summary

Additive p14-parity extension for the p16 recovered runtime modules, all in new
`p16_agent38_*` files (main `tools/parity/goldens/manifest.json` and p14 corpus
untouched; scoring conformance vectors remain agent-5's):

- Separate synthetic corpus `tools/parity/p16_agent38_goldens/` with three
  canonical `dg-parity-trace-v1` reference traces (search 77 records, scoring
  169 records, Fam 77 records; 323 records total) and replay specs using the
  existing p14 `command` producer (`argv` contains `{replay}`, `{out}`,
  `{repo}`). Separate manifest `tools/parity/p16_agent38_manifest.json` marks
  every entry `source: "synthetic"`, provenance
  `synthetic-p16-recovered-{search,scoring,fam}-rules`, `tolerance_profile:
  "exact"`, `gate: true`. Traces are derived from the committed p06/p07/p08
  Python recovered models via `tools/parity/p16_agent38_emit.py`; they are
  **model reference traces, not original executable captures and not port
  output** (no `source: "original"`, no `original_exe_sha256`).
- Standalone C++17 host hook: `tools/parity/p16_agent38_host_hook.h`
  (process contract + trace writer) and `tools/parity/p16_agent38_host.cpp`
  (scenario bindings). Bindings call the real recovered C++ runtimes:
  - `p16_agent38_scoring_flow` -> `dg::gameplay::scoring::recovered`
    (`gameplay/scoring_recovered.h`, agent-36/help-p16 @ `c09d52a`)
  - `p16_agent38_fam_flow` -> `dg::gameplay::fam`
    (`gameplay/fam_skill_runtime.h`, agent-15/help-p16 @ `2a0b3a4`)
  - `p16_agent38_search_flow` -> unavailable until agent-1/help-p16 publishes
    a recovered search runtime API (reports `unavailable` + exit 3; never
    fabricates a trace).
- Python runner `tools/parity/p16_agent38_runner.py` with subcommands
  `list`, `probe`, `run`, `run-all`; explicit `--host-binary` (or
  `--host-command`); probes contract version `1` and scenario list, requires
  emitted header `source == "port"`, validates via `tools/parity/schema.py`
  and diffs via `tools/parity/diff.py` (`exact` default). Exit codes: 0 pass,
  1 parity/validation failure, 2 usage/harness error, 3 blocked.
- Stdlib unittest coverage: `tests/parity/test_p16_agent38_parity.py`,
  `tests/parity/test_p16_agent38_runner.py`, `tests/parity/test_p16_agent38_host.py`.

No original game binaries, cooked data, media, or secrets committed; iOS port
not used. Host verification is Windows/MinGW host-only; PS4 hardware PENDING.

## Findings

- Separate-corpus gate coverage: screens covered are `search` (search trace),
  `bar_round` (all three), `result` (scoring trace). Documented gaps remain
  `boot`, `title`, `menu`, `save`, `load`, `settings`, so
  `run_parity.py gate --manifest tools/parity/p16_agent38_manifest.json`
  passes with `--allow-coverage-gaps` (`gate_passed=3 gate_failed=0
  sources={'original': 0, 'synthetic': 3}`) and deliberately fails strict
  coverage without that flag. All entries are `gate: true`.
- Curated recovered-model edge values pinned by the corpus and tests include:
  - search: LCG seed 305419896 -> 2506959427 / unit 0.5836969614028931;
    Fisher-Yates `C,E,D,B,A`; acquire reasons `acquired`,
    `already_acquired`, `insufficient_coin`, `disabled`, `not_found`,
    `no_progress`; confirm-finish commands `ShowBlackBelt` and
    `RunScript` targets `CS_EVENT_040_00`, `CS_EVENT_070_00`,
    `CS_EVENT_120_00`, `CS_Search_FamTalk_Normal`; key grant reasons
    `granted`, `not_found`, `challenge_gate`; level advance removes
    `KEY_SILVER`; challenge wins 5/10 yield coin 600/200; summary
    `rng_draws=6`, `soul_acquisitions=3`, `key_grants=1`,
    `level_advances=1`, `challenge_advances=2`, `steps=17`.
  - scoring: cumulative XP tables normal max 1372 / level2 30, hard max 1934
    / level2 33; CalcLevelForXP boundaries 29/30, 62/63, 32/33, 70/71;
    AddBattleXP 29/34/100 -> total 163 level 5, level-up params 0/3/1;
    zero-XP early-out keeps total 10 and sets broadcast_flag 1; victory coin
    overkill scaled 720 vs blocked status flag 165, negative level multiplier
    0, null fallback 30, exact margin 90 vs below margin 39; deck bonus 45 /
    58 / 87 / 8 / 0; signed text `+5`, `+ 5`, `+0`, `+ 0`, `-5`, `- 5`,
    `-28`, `- 28`; WB_Coin step 28, 97 ticks to 1000, down tick
    100->97; summary `body_records=167`, `final_xp=163`, `final_level=5`,
    `wb_coin_ticks=97`, `steps=126`.
  - Fam: transform-only third special excludes `three_special_unlocked`
    (false); 4/10 below 50% false, 5/10 exact true, ignore-alcohol true,
    max 0 false; F32 weight scaling `1/3 = 0.3333333432674408`, clamp 1.0,
    max 0 guard 0.0; weighted picks rand15 1234 -> 1, 32767 -> 3, RNG pick
    state 12345 -> 2044445496; combiner errors `[0,1]/[0,2]/[0,3] -> 0`
    (3 reference mismatches reproduced), cut-in branch 0 `fullscreen_movie`
    vs 4 `in_scene_cutin`; gauge overflow/carry (add 4 -> overflow 3,
    reset carry gauge 1); blessing skip flags/skip_applied, count cap 16
    no-op, alcohol clamp 99; costs 135 / 90 / 90 / 600000000, rule change
    270 / 36 / 45 / 180, reroll 0 / 0 / 45 / 0; selector singles 1 and 5,
    explicit combo 1+2 cost 77, random-pair boundary 1+2, chance hit 77 /
    miss single 1, eligible ids `1,2,3,5`, weight scale id2
    `0.800000011920929`; summary `rng_draws=2`, `gauge_broadcasts=7`,
    `selector_combos=3`, `selector_singles=3`, `steps=9`.
- Host contract (`p16_agent38_host_hook.h`): `--p16-contract-version` prints
  `1`; `--p16-list-scenarios` prints
  `<scenario>\t<available|unavailable>\t<detail>`; `--p16-emit <scenario>
  --out <path> [--repo <root>]` writes a validated `source: "port"` trace
  atomically. Unavailable scenarios exit 3 (`UNAVAILABLE scenario=...`);
  unknown scenario / bad usage exit 2; runtime error exits 1. Base tree
  (without agent-36/agent-15 headers) compiles and reports all three
  scenarios unavailable, exit 3 on emit.
- Against branch snapshots: scoring matches 168/168 paired body records with
  0 mismatches (422 numeric fields, 26 float fields compared; actual canonical
  sha256 `9d1fdb7086d3789d6a7d284946ceac09d28c4894b4d3e58e49042abac659122e`,
  file sha256 `bf4b4ff3dccb011ae11d0a990f6ee1d36fbca82593bdc4799887f670c7f3088e`);
  Fam matches 76/76 paired body records with 0 mismatches (281 numeric
  fields, 22 float fields; actual canonical sha256
  `1483a4be80c7b0f42113d34f1415d61b42df4f6f72ccbede02d17852597d8928`,
  file sha256 `e38ac5907fe6eea2f9ecde63fc2d20dadcccc00c95ac342c9d47d8090458f05f`).
  Canonical sha differs from golden only because header `source`/`provenance`/
  `evidence`/description fields differ (`port` vs `synthetic`); diff `exact`
  ignores those header metadata fields and compares normative header fields
  and all body records.

## Changes

New files only (no edits to existing repo files):

- `tools/parity/p16_agent38_emit.py` (72,483 B, sha256
  `ff7f0ffdd0e81b9ce641e0a934175383e6536985f7b53a0fdab919a8a1b04f69`):
  deterministic recovered-model trace emitter (`--replay SPEC --out OUT
  [--repo ROOT]`, `--write-corpus --repo ROOT`), imports committed
  `tools/gameplay/{p06_search_rules_oracle,p07_scoring_model,fam_runtime_model}.py`,
  validates every record through `tools.parity.schema`, writes canonical
  sorted-key compact JSONL.
- `tools/parity/p16_agent38_manifest.json` (3,200 B, sha256
  `873241e28124472f606346f6d688068902075d832dca7977ee27e07661e15595`).
- `tools/parity/p16_agent38_goldens/p16_agent38_search_flow.jsonl`
  (77 records, 10,937 B, sha256
  `4e11974a170714ac3c1a6d428a11e9f10771d5348366c34346f7514badeb13ce`).
- `tools/parity/p16_agent38_goldens/p16_agent38_scoring_flow.jsonl`
  (169 records, 19,664 B, sha256
  `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`).
- `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl`
  (77 records, 11,298 B, sha256
  `1a1c123c7690db3df5513ba070e731a083337cc19c04d8e46a5356ee2e4169c6`).
- `tools/parity/p16_agent38_goldens/replays/{p16_agent38_search_flow,
  p16_agent38_scoring_flow,p16_agent38_fam_flow}.replay.json` (522 / 550 /
  519 B; `producer: "command"`, tick_rate 60, ticks 18 / 127 / 10, timeout
  30 s, argv `python tools/parity/p16_agent38_emit.py --replay {replay} --out
  {out} --repo {repo}`).
- `tools/parity/p16_agent38_host_hook.h` (23,602 B, sha256
  `ec5ba9c5c9ec62e5c7fd6860b97ae7dbd8010b41cc16ed9aa62878a474059b87`):
  header-only trace writer and host CLI contract.
- `tools/parity/p16_agent38_host.cpp` (42,609 B, sha256
  `2464327140d96d65a40b3a220f6fcfe65346fd2849feacd387bd7ce9942f10ea`):
  standalone host harness with guarded real scoring/Fam bindings and
  honest unavailable search scenario.
- `tools/parity/p16_agent38_runner.py` (35,092 B, sha256
  `7cb6cd7aa6fdd99c4a97cd64a39274e9b60e321a01f286069195da7d31443579`):
  manifest registry, host contract probe, trace validation/parity run,
  deterministic JSON reports (`dg-parity-p16-agent38-{list,probe,run,run-all}-v1`),
  mismatch list capped at 25, no absolute temp paths/timestamps in reports.
- `tests/parity/test_p16_agent38_parity.py` (28,064 B, sha256
  `01f2574227640b0a4c96dc908447f0229ae802473870467cc50d5ffb8f789856`):
  manifest/provenance/sha pins, replay spec + byte-identical replay
  execution, gate behavior, temp-repo byte-for-byte corpus regeneration,
  emitter malformed-input errors, curated model edge assertions.
- `tests/parity/test_p16_agent38_runner.py` (24,218 B, sha256
  `50ec2fb7a46ab4d115656c1cf5fae6a723a8a5b9654825868b695f9b09eb845d`):
  fixture-host end-to-end tests for list/probe/run/run-all, port-source
  requirement, mismatch/numeric profile, invalid traces, missing output,
  timeout, exit 3 blocked, missing binary, contract mismatch, list errors,
  deterministic reports, `--out`/`--json-out`, usage exit 2.
- `tests/parity/test_p16_agent38_host.py` (15,888 B, sha256
  `4465632eb86041a55f2e77b96efb8dbc652e989ab6cdc6d632cb96aabaf26be2`):
  compiles/exercises base host contract, trace-writer selftest, and
  conditionally compiles/runs real scoring/Fam bindings when their recovered
  headers are present (skips cleanly in the base tree, no compiler -> skip).

## Verification

All commands run in `C:\dgps4-a38\repo` unless noted.

```powershell
python tools\parity\p16_agent38_emit.py --write-corpus --repo .
# regenerated 7 committed files byte-for-byte; manifest sha256 matches pin above

python tools\parity\run_parity.py validate --trace tools\parity\p16_agent38_goldens\p16_agent38_fam_flow.jsonl
# (and search/scoring) -> VALID for all 3
python tools\parity\run_parity.py validate-manifest --manifest tools\parity\p16_agent38_manifest.json --allow-gaps
# VALID entries=3 gate=3 sources={'synthetic': 3} records=323
# coverage_gaps=['boot','title','menu','save','load','settings'] (exit 0)
python tools\parity\run_parity.py gate --manifest tools\parity\p16_agent38_manifest.json --allow-coverage-gaps
# PARITY GATE PASS; total=3 gate_passed=3 gate_failed=0 sources={'original': 0, 'synthetic': 3}
# coverage_gaps=['boot','title','menu','save','load','settings']
python tools\parity\run_parity.py gate --manifest tools\parity\p16_agent38_manifest.json
# exit 1 only due coverage gaps (all 3 entries pass replay/diff)
python tools\parity\run_parity.py replay --replay tools\parity\p16_agent38_goldens\replays\<id>.replay.json
# all 3 REPLAYED with committed sha256 (search 4e11974a..., scoring 2db2e45e..., fam 1a1c123c...)

python -m unittest discover -s tests\parity -p "test_*.py" -v
# Ran 90 tests in 14.397s - OK (skipped=3)
# skipped: existing dg_runtime host smoke; conditional scoring/Fam host-binding tests
# (their runtimes are on separate agent branches, not this base)

# Base host compile (MinGW g++ 14.2.0; zero warnings):
g++ -std=c++17 -O2 -Wall -Wextra -Itools\parity tools\parity\p16_agent38_host.cpp -o <tmp>\p16_agent38_host.exe
<p16_agent38_host.exe> --p16-contract-version   # 1
<p16_agent38_host.exe> --p16-list-scenarios     # all 3 unavailable with precise detail
<p16_agent38_host.exe> --p16-emit p16_agent38_scoring_flow --out <tmp>\x.jsonl
# exit 3; UNAVAILABLE scenario=p16_agent38_scoring_flow: compile with src/gameplay/scoring_recovered.h ...
python tools\parity\p16_agent38_runner.py run --scenario p16_agent38_scoring_flow --host-binary <base host>
# exit 3 BLOCKED reason=host_scenario_unavailable
python tools\parity\p16_agent38_runner.py run --scenario p16_agent38_scoring_flow --host-binary <missing.exe>
# exit 3 BLOCKED reason=host_binary_missing

# Combined host compiled against recovered branch snapshots extracted to temp:
#   origin/agent-36/help-p16 @ c09d52a -> src/gameplay/scoring_recovered.{h,cpp},
#     scoring_recovered_data.inc, src/gameplay/data/json.{h,cpp}
#   origin/agent-15/help-p16 @ 2a0b3a4 -> src/gameplay/fam_skill_runtime.{h,cpp},
#     fam_skill_runtime_data.inc
g++ -std=c++17 -O2 -Wall -Wextra -I<combined\src> -Itools\parity `
  tools\parity\p16_agent38_host.cpp `
  <combined\src>\gameplay\scoring_recovered.cpp `
  <combined\src>\gameplay\data\json.cpp `
  <combined\src>\gameplay\fam_skill_runtime.cpp `
  -o <combined>\p16_agent38_host.exe
# compiled with zero warnings
python tools\parity\p16_agent38_runner.py probe --host-binary <combined>\p16_agent38_host.exe
# PARITY P16 PROBE OK contract_version=1; fam/scoring available, search unavailable
python tools\parity\p16_agent38_runner.py run-all --host-binary <combined>\p16_agent38_host.exe --json-out <tmp>\run_all.json
# exit 3 (blocked due search only):
#   passed=2 failed=0 blocked=1
#   fam:     PASS paired=76  mismatches=0 golden_sha256=1a1c123c... actual_sha256=1483a4be...
#   scoring: PASS paired=168 mismatches=0 golden_sha256=2db2e45e... actual_sha256=9d1fdb70...
#   search:  BLOCKED reason=host_scenario_unavailable (agent-1 search binding pending)
```

The corpus regeneration test rebuilds a minimal repository in a temp directory
and compares all 7 committed corpus files byte-for-byte. `git status --short`
shows only the new `p16_agent38_*` files and tests above; main manifest,
`goldens/`, `src/gameplay/*`, and other agents' files are unchanged.

## Handoff / Next steps

- Branch `agent-38/help-p16` is ready for owner review/merge; it contains only
  new additive files and does not modify shared build files.
- After merging agent-36/help-p16 (`scoring_recovered.*`) and
  agent-15/help-p16 (`fam_skill_runtime.*`) into the integration tree, compile
  `tools/parity/p16_agent38_host.cpp` with `src` on the include path and the
  two recovered `.cpp` files (plus `src/gameplay/data/json.cpp`) linked, then
  run:
  `python tools\parity\p16_agent38_runner.py run-all --host-binary <host exe>`.
  It should report scoring/Fam PASS and search BLOCKED until the search
  binding lands.
- Search blocker: `agent-1/help-p16` was not on origin as of 2026-12-30
  11:40Z. Once agent-1 publishes a recovered search runtime header/namespace,
  add a guarded `#if __has_include("gameplay/<search header>")` binding in
  `tools/parity/p16_agent38_host.cpp` (mirroring the scoring/Fam adapters,
  emitting the same event/state/rng/score fields as `build_search_flow` in
  `tools/parity/p16_agent38_emit.py`) and flip the scenario to available.
  No golden trace or runner change is needed; the search golden (77 records)
  and replay already exist and pass.
- `p16_agent38_host.cpp` is standalone (no CMake target changed by this
  helper slice); integrator may add a CMake target or use the exact g++
  command above. Host verification is host-only; PS4 hardware remains PENDING.

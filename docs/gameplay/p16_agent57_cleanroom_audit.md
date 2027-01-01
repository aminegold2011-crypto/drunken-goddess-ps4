# p16 agent-57 — clean-room / placeholder / guess audit (search, scoring, result UI, session, Fam)

## Summary

This is the slice-8 helper audit for **p16** ("Replace clean-room search/scoring/Fam
modules with exact recovered logic"). It inventories every clean-room, placeholder,
hypothesis, host-policy, reference-policy and stale-evidence marker in the 22
wave-1..4 runtime files that cover search, scoring, result UI, main-game session
wiring, Fam runtime/catalog/host/render-bridge and the shared skill data model,
and maps each finding to the recovered dossier (p06 search U01-U21, p07 scoring
H1-H10/U01-U20, p08 Fam runtime/rule-0010/manifest-gaps/open-blockers).

Baseline inventory: `analysis/gameplay/p16_agent57_cleanroom_inventory.json`
(sha256 `988a8b4d546790d1bb2c782a16181812424688f0095aa948b59c2dca35a53bbf`,
271,119 B: merged p95/p87 refresh + agent-52 U07/C01 closure + fix06 U11 pin
and agent-29 probe metadata pin),
generated deterministically by `tools/gameplay/p16_agent57_cleanroom_audit.py`
at baseline commit `0b1f53703fc81e9db1e57f6b3ee78656155089d7`
(`origin/agent-60/p16`, 2026-12-30T11:02:01Z).

| Metric | Value |
| --- | --- |
| Target files | 22 (25,818 lines, 1,026,682 bytes) |
| Findings | 231 (180 curated, 41 `unresolved_mechanics` entries, 10 generated hypotheses) |
| Mapped to a recovered rule | 169 |
| Missing anchors / moved lines | 0 / 0 |
| High severity | 77 |
| Generic marker lines | 192 (167 claimed by findings, 25 allowlisted, **0 unclassified**) |
| Migration gaps | 4 open (Fam runtime, search rules, scoring rules, result UI) |

This audit does **not** modify runtime code; it is the removal/migration inventory
for owner agent-60 and the module owners agent-1 (search), agent-15 (Fam),
agent-36 (scoring), agent-48 (result UI) and agent-4/agent-38 (result-UI
verification/parity).

## Scope

Target files, by module:

| Module | Files |
| --- | --- |
| `search` | `src/gameplay/search_collection.h`, `search_collection.cpp`, `search_collection_data.inc`, `search_runtime.h`, `search_runtime.cpp` |
| `scoring` | `src/gameplay/scoring.h`, `scoring.cpp`, `scoring_data.inc` |
| `result_ui` | `src/scoring_ui/scoring_ui.h`, `scoring_ui.cpp` |
| `session` | `src/gameplay/main_game_session.h`, `main_game_session.cpp` |
| `fam` | `src/gameplay/fam_runtime.h`, `fam_runtime.cpp`, `fam_runtime_host.h`, `fam_runtime_host.cpp`, `fam_asset_catalog.h`, `fam_asset_catalog.cpp`, `fam_manifest.cpp`, `fam_render_bridge.h`, `fam_render_bridge.cpp` |
| `data_model` | `src/gameplay/data/model.h` (shared skill/Fam comments) |

Excluded because other helpers own them or they are outside slice 8:
`src/gameplay/bar_rules.*` (p15/bar owner), `src/ui/**` and extracted layouts,
EventScript VM, PS4 app/GNM code, existing tests, and other agents' reports.
No original game binaries/media are read or committed; the tool reads only the
committed source files and the three committed recovered JSON dossiers.

## Baseline

- Branch: `agent-57/help-p16`, based on owner base `origin/agent-60/p16` @
  `0b1f53703fc81e9db1e57f6b3ee78656155089d7` (working tree clean before this audit).
- Recovered dossiers pinned by sha256 in the inventory:
  - `analysis/gameplay/search_rules_recovered.json`
    `12e82bc575b2d2b8283dbf3b6ec9ce4f92e00207e042009f2a0220ea242d831a` (82,924 B)
    (refreshed after agent-52 C03 ctor `0x14448f6f0` closure + U10/U06
    updates and then U07/C01 input-modifier recovery; fix06-agent-52 aligned
    U11 `HasEscapeSpecialSoul` to the exe all-entries AND loop; fix06-agent-29
    added the U11 raw-PE probe anchors and updated the probe metadata: 14
    oracle pins)
  - `analysis/gameplay/scoring_recovered.json`
    `4dd09a445f1672f57a3f031dd1e77973bb3fcfad483d22ec765eb89af6aa8341` (80,687 B)
    (refreshed after agent-45 resolved p07 U18 `MakeSignedNumberText` comma
    grouping and agent-10 resolved H5/U05 base LP; p07 H5/U05 findings now
    resolve as `resolved`, 16 open blockers)
  - `analysis/gameplay/fam_runtime_recovered.json`
    `cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8` (137,106 B; refreshed with p87 Fam rule/level recovery)
    (refreshed after agent-21 corrected the inverted p08 Femme rule predicate
    in `runtime_model.femme.rule` and `0x144dd55f0` semantics)
  - Note: the target-file snapshot and anchors remain the `0b1f537` baseline;
    these three recovered-dossier pins track the current merged recovered JSON,
    and recovered statuses/titles are re-joined from the dossier (agent-45:
    p07 U18 resolved; agent-52: p06 U17 recovered; agent-10: p07 H5/U05
    resolved).
- Every target file's full sha256, byte size and line count is recorded under
  `targets` in the inventory JSON.

## How to run

```powershell
# human summary (no drift required)
python tools\gameplay\p16_agent57_cleanroom_audit.py

# byte-exact check against the committed baseline inventory (exit 1 on drift)
python tools\gameplay\p16_agent57_cleanroom_audit.py --check

# drift summary after recovered code is merged (exit 0, lists changed files,
# removed/resolved anchors, moved anchors, new findings and new generic markers)
python tools\gameplay\p16_agent57_cleanroom_audit.py --diff

# regenerate the committed inventory from the current tree
python tools\gameplay\p16_agent57_cleanroom_audit.py --write-inventory

# full inventory JSON to stdout
python tools\gameplay\p16_agent57_cleanroom_audit.py --json
```

Tests:

```powershell
python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit -v
python -m pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py -q
```

## Method

1. **Curated catalog** (180 entries): exact-substring anchors on baseline source
   lines with line hints, occurrence index, category, severity, action, recovered
   rule key and concrete removal/resolution instruction. Anchors are searched by
   substring, so merges that shift lines report `line_moved` instead of losing
   the finding.
2. **Dynamic table detectors**: regex `^\s*\{"(U\d\d)", "([^"]*)"` over
   `search_collection.cpp` (21 entries) and `scoring.cpp` (20 entries) plus
   `h.id = "H\d+"; h.topic = ...` over `scoring_data.inc` (H1-H10). Each whole
   multi-line initializer block is claimed by its entry finding. Recovered
   status/title is joined from the dossier JSON.
3. **Recovered mapping**: `recovered_rule` uses namespaced keys `p06:Uxx`,
   `p07:Hx`/`p07:Uxx`, `p08:runtime_model.<section>`, `p08:manifest_gap_N`,
   `p08:open_blocker:<id>`, `p08:rule_0010`, `p08:legacy_placeholders`,
   `p08:cutin_conditions`, `p08:manifest_gaps`. Catalog validation fails if any
   key does not exist in the dossier.
4. **Generic sweep**: 20 case-insensitive patterns (`clean_room`, `placeholder`,
   `hypothesis`, `guess`, `unresolved`, `not_recovered`, `unknown_semantics`,
   `host_policy`, `reference_only`, `synthetic`, `todo`, `provisional`,
   `unconfirmed`, `fallback`, `assumption`, `heuristic`, `stub`, `hardcoded`,
   `not_implemented`, `reconstruction`) over all target lines. Lines not claimed
   by a finding must match an explicit allowlist rule (JSON default-value
   helpers, error strings, telemetry field names, section banners, confidence
   stringifier, fallback telemetry, "never invents a fallback" policy,
   host-test SplitMix64 note, and recovered-slice caveat notes; 16 rules in the
   baseline inventory, 17 in the tool after the U07 TArray-caveat note). Any
   leftover is emitted under `generic_sweep.unclassified` and is expected to be
   zero.

## Inventory results

### By module

| Module | Findings | `replace_with_recovered` | `update_stale_fact` | `keep_explicit_blocker` | `verify_against_recovered` | `remove_clean_room` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `search` | 70 | 29 | 30 | 0 | 9 | 2 |
| `scoring` | 74 | 23 | 35 | 11 | 3 | 2 |
| `result_ui` | 8 | 3 | 1 | 0 | 4 | 0 |
| `session` | 49 | 1 | 5 | 27 | 14 | 2 |
| `fam` | 26 | 1 | 6 | 9 | 6 | 4 |
| `data_model` | 4 | 1 | 0 | 0 | 3 | 0 |
| **Total** | **231** | **58** | **77** | **47** | **39** | **10** |

Severity: high 77, medium 122, low 27, info 5.

Categories: unresolved_marker 54, hypothesis 47, unresolved_table 41, host_policy
26, clean_room_header 23, stale_fact 12, placeholder 8, reference_policy 7,
fallback_behavior 7, disabled_asset 3, manifest_gap 2, hook_boundary 1.

Mapped rule families: p06 search 69 findings, p07 scoring 75, p08 Fam 25,
unmapped (session/Fam headers/result UI) 62. Recovered status distribution:
recovered 44, resolved 48, recovered_with_caveats 22, partial 31, blocker 12,
recovered_missing_asset_resolved 3, manifest-gap summary 5, blocked loop default
2, disabled placeholder 2, unmapped 62.

### Recovered coverage

All recovered dossier items have at least one mapped finding:

- **p06 search U01-U21** - 21/21. Statuses: recovered U01, U02, U03, U06, U09,
  U10, U13, U15, U16, U17, U20; recovered_missing_asset_resolved U14;
  recovered_with_caveats U04, U05, U07, U08, U11, U12, U18, U19, U21.
- **p07 scoring** - 30/30 (H1-H10 and U01-U20). Resolved H1-H5, H7, H8 and
  U01-U09, U15, U18; partial H6, H9, H10 and U10-U14, U16, U17, U19, U20.
- **p08 Fam** — `rule_0010` (resolved disabled placeholder),
  `legacy_placeholders` (0005/0016 disabled; 0018 enabled no-cutin; 0010 omitted
  from rule list and Suggest switch, must not alias 0018), `runtime_model`
  sections (`weight_scaling`, `script_flow`, `gauge`, `activation`), all
  `manifest_gaps` reconciliation, `manifest_gap_11` blocked loop default, and open
  blockers `chooser_execution`, `fullscreen_movie_layer`,
  `engine_media_flipbook`, `blueprint_rig_lipsync`, `audio_voice`.

## Per-module highlights

### Search (`search_collection.*`, `search_runtime.*`, `search_collection_data.inc`)

High-severity findings (all mapped to p06):

- **U13 movement speed**: `search_collection.h:294` `data_move_speed_known=false`
  and `search_collection_data.inc:4058` "Data_PlayerSearch floats not decoded".
  Recovered MoveSpeed=280.0f, CameraRotationSpeedRate=1.5f, BP base 105,
  quantizer 50..130 step 10.
- **U09 search count**: `search_collection.h:369` counter "semantics unresolved".
  Recovered `OnUpdateAlcohol 0x144e20da0`: `max(1, min(floor(alcohol/5)+1, 4))`
  (agent-8 confirms; matches p06), plus `ReduceSearchCount`, `ForceEndSearch`,
  `IsCanSearch`, `SkipNextSearchCostReduction`.
- **U02 RNG**: `search_collection.h:484`, `search_collection.cpp:798` SplitMix64
  host policy, and `search_runtime.h:13-14,60-61,66`,
  `search_runtime.cpp:639` host assignment/seed policy. Recovered CRT rand LCG
  `new=(old*0x0bb38435+0x3619636b) mod 2^32`, frac/grouping,
  `BuildSearchAssignments 0x144e2a3f0`, `DrawSearchAssignments 0x144e2c080`.
- **U16 Base FText**: `search_collection.h:951` `unresolved_glass_label`,
  `search_collection.cpp:2021` emits `@text:Base:c4ca4238a0b923820dcc509a6f75849b`,
  evidence table rows 406/528. Recovered: key is MD5("1"), source string `"1"`,
  literal label `"1"` (agent-47 p41 confirms export31 `SetGlassLabel`); remove
  unresolved token field and clean-room fallback wording.
- **U10 challenge advance**: `search_collection.cpp:1920-1921` and
  `search_collection.cpp:1925-1947` reference policy (5/10 rounds, 400/800
  coins, insufficient-coin early return) replaceable via
  `RuleHooks::challenge_advance`; evidence row `SRCH-EV-FAMTALK` and unresolved
  entry `SRCH-UNRES-U10` (`search_collection.cpp:497`). Recovered
  skip table hard-coded in `BCS_GameLevelDataAsset` ctor (5->400, 10->800),
  `CanAdvanceChallenge 0x144e08170`, `AdvanceChallengeRounds 0x144e13590`.
- **U14 stool branch**: evidence row `search_collection.cpp:382` and unresolved
  entry lines 520-521 ask to recover the missing `CS_EVENT_060_00` package and
  add a flat gradient fallback. p06 resolves: `CS_EVENT_060_00` is absent and
  `DemoBuild` is hard-coded false, so the branch is unreachable and must not be
  fabricated; `CS_EVENT_060_01` exists; `T_SRS_G_NoGradient` is present (512x1).
- **U06/U17/U20/U01/U03**: stale evidence and unresolved-table entries at
  `search_collection.cpp:384,420,422,424,428,434,450-551`; inferred comments at
  `search_collection.cpp:2344` (SetPlayerInFamRoom hardcoded clear) and
  `search_collection.cpp:2440` (`remain_life_case = 1; // inferred`). Recovered
  serialized boolean at command+0x98, propertyless default `Op=Equal Value=1`
  for RemainLife/GameLevel conditions, key strip/return win-count group
  selection, omitted AppearOn default 0, and save resume semantics (agent-58:
  `BCS_SearchSaveState` 0x1478dd960 size 0x50 inside `BCS_SaveGame`
  0x1478e05b0 size 0x2d0 version 0x13).
- **runtime host policies**: `search_runtime.h:82,98,128` and
  `search_runtime.cpp:596,682,697,855,1085` (plain-soul spots, rabbit
  face_down, recent-acquired cap, idle appear state, owned/ever derivation,
  level win-count mirror). Use p06 fixed spots (Gold/Silver -> WallMirror,
  Ice01-03 -> ToiletMirror; 5 guaranteed), recovered rabbit/memo transitions and
  save fields; recent history cap 5 from `ReadFromSaveData 0x144e31ec0`.
- **U07 recovered with caveat**: `SRCH-UNRES-U07` at
  `search_collection.cpp:480` (IMC input modifier parameters), `recovered_status`
  `recovered_with_caveats`, action `update_stale_fact`. Agent-52 closed C01
  statically (probe 174/174 checks, 24 exe windows) and by host emulation
  (25,052 checks / 0 mismatches) for the IMC_Search chains and modifier
  `ModifyRawValue` math; the unresolved entry now documents the recovered
  semantics and the remaining caveat (runtime population of the LookSettings
  sensitivity TArrays `+0xd8`/`+0xe8` is unknown; CDO arrays empty => 1.0f
  fallback and invert false).
- `search_collection_data.inc:4074` `catalog.limitations` still repeats b10-era
  stale claims (Kismet not disassembled, PropertyBag floats not decoded, Base
  FText unresolved, EVENT_060 missing).

### Scoring (`scoring.*`, `scoring_data.inc`)

- **Clean-room framing/hooks**: `scoring.h:1,37,371,606,665-666`,
  `scoring.cpp:1,12,345,1371,1378`; `HypothesisRef::hypothesis` field
  (`scoring.h:54`) and blanket `ScoringHooks` comment. p07 resolved H1-H4, H7, H8
  and U01-U04, U06-U09, U15, U18; agent-36 helper branch `agent-36/help-p16` @
  `c09d52a` already provides recovered `src/gameplay/scoring_recovered.{h,cpp}`
  (408/408 vectors) with `use_money=false`, `hide_retry_button`,
  `retry_text_resolved=true`.
- **Reference display key**: `scoring.cpp:156,158`
  `reference_level_param_display_key` provisional mapping -> p07 H4/U04 resolved.
- **Stale evidence table** (`scoring.cpp:360-514`): rows still say difficulty
  preview native (U06), HardModifiers CDO unknown (U07), cumulative XP hypothesis
  (U01), level indexing hypothesis (U02), AddBattleXP native (U03), Growth
  params native (U04), victory reward Blocked (U08), deck bonus formula unknown
  (U09), Overkill widget not probed (U10), board PlayRate unresolved (U13),
  signed number native (U18), rank reference-only (U19), LevelIndex inferred
  (U15) and `UseMoney=true` (H10/`scoring.cpp:421`, contradicting recovered
  result-UI contract `UseMoney=false`).
- **`unresolved_mechanics` table** (`scoring.cpp:548-660`, 20 entries): U01-U04,
  U06-U09, U15, U18 resolved -> remove/replace; U05, U10-U14, U16, U17, U19,
  U20 partial -> keep only explicit blockers (B_LP_START, B_OVERKILL_RUNTIME,
  B_RULE_UNSERIALIZED, B_COIN_END_SEMANTIC, B_BOARD_DURATION, B_BP_BYTECODE,
  B_BUST_BRANCH, B_RUNTIME_CAPTURE, B_RETRY_OPTION_BYTES, B_SHOW_GROWTH_LEFT,
  etc.). Agent-45 resolved U18 grouping (`B_SIGNED_ASNUMBER`): default
  `FNumberFormattingOptions::Default` `UseGrouping=1` comma-groups every 3 digits
  (`+1,234`, `-2,147,483,648`), so `SCOR-UNRES-U18` is now `resolved` /
  `replace_with_recovered` and `SCOR-EV-NUMBER` is `resolved`.
- **Generated hypotheses H1-H10** (`scoring_data.inc:588-687`): H1-H4, H7, H8
  resolved (7 entries to delete); H5, H6, H9, H10 partial (keep explicit facts
  only). `scoring_data.inc:1185` `g.level_index_inferred = true` (U15).
- **Runtime defaults**: `scoring.h:606` `cumulative_hypothesis_=true`,
  `scoring.h:665`/`scoring.cpp:1371` `use_money=true`,
  `scoring.h:666`/`scoring.cpp:1378` `retry_text_resolved=false`.
  Recovered contract: UseMoney=false, hide-retry byte +0x340 -> empty, nonempty
  override +0x330 -> override, else `SYS_05BTN_TTL_000`; `retry_text_resolved`
  true in agent-36 recovery while native `IsLevelUpOnly` remains partial (U16).
- **Hooks with stale defaults**: `scoring.h:406,409,503,520,804`
  (`hard_modifier_value`, `victory_coin_reward`, `grant_resolved`,
  `LpResolution::resolved`, `runs_add_coin_battle_win`).

### Result UI (`src/scoring_ui/scoring_ui.{h,cpp}`)

- `scoring_ui.h:22` header points at old `reports/tasks/r17.md` unknowns.
- `scoring_ui.h:64` / `scoring_ui.cpp:201` `fallback_en` fourth text source:
  p06 U21 recovered 200 BAR_TALK keys across 17 loc tables (en/ja extracted,
  other 13 languages source-table only); do not invent English fallback text.
- `scoring_ui.h:145` choice cost field marked unknown (`use_money_count=10`);
  `scoring_ui.cpp:346` switcher index selected by `choice.use_money`.
- `scoring_ui.h:177` / `scoring_ui.cpp:459-460` extracted `+28` placeholder
  cleared and coin row left Collapsed until U09 hook: p07 H8/U09 resolved.
  Recovered contract (agent-4): show `HorizontalBox_59` +
  `TextBlock_CoinBonus=MakeSignedNumberText(bonus)` (`+N` / `-N`, `+0`/`+ 0`,
  INT_MIN `-2,147,483,648`, comma grouping via `UseGrouping=1` for `|N| >= 1000`);
  open SE always,
  challenge SE only same-alcohol count == 3; Overkill widget
  SlideIn=0.15/OffsetX=-120/Fade=0.2, BandPosition [24,200]/[300,40], CDO
  [36,290]/[430,34], BandBrush `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi`,
  Font_Heading 20, `SYS_05BTN_ING_070`; Board CountUpPlayRate =
  `CountUpLength*EndTime/Duration` fallback 1.0 when Duration<=0
  (`B_BOARD_DURATION`); WB_Coin step `max(1,(abs(goal-current)+24)/25)`,
  0.02 s timer, `IsLose current>goal`, gain label `+{value}`.

### Main-game session (`main_game_session.{h,cpp}`)

- Clean-room/reconstruction headers (`main_game_session.h:1,3,6,15,48`,
  `main_game_session.cpp:1`), `TransitionConfidence::Hypothesized`
  (`main_game_session.h:146,180`, `main_game_session.cpp:166,168`) and
  hypothesized transition rows `main_game_session.cpp:178-214` (T06, T08, T10,
  T19, T23, T24, T25, T27, T29, G09, G13).
- `SessionPolicies` block (`main_game_session.h:464-512`) and
  `default_session_policies()` (`main_game_session.cpp:462-505`): Cheer
  launch hypothesized, T12/T13 fast-path predicate not decoded (default takes
  T13), T13 accept predicate hypothesized (`main_game_session.cpp:1243`),
  G10 `GetRetryOpenLevelOptions` native unresolved (p07 U16 partial,
  `0x144e65a70` recovered), U16 retry override policy; gauge reset assumption
  after main-path suggestion (`main_game_session.cpp:1265-1271`).
- Runtime assumptions/traces: T08 dynamic fallback `SelectGlassPlayer` with
  `hypothesized` markers (`main_game_session.cpp:1083,1271,1469`), Turn.End
  source unresolved Q3 (`main_game_session.cpp:1118`), `total_tp = 1` host
  default (`main_game_session.cpp:1299`), T23 constant 0 hypothesized
  (`main_game_session.cpp:1633`), Ending_02/ending family hypothesized Q2
  (`main_game_session.cpp:77,1944-1946`), G09 hypothesized native body
  (`main_game_session.cpp:2024`).
- Synthetic test/scenario policies (`main_game_session.cpp:2244-2256`):
  classify_drink 10/30 weak/strong (bar U01), `victory_coin_reward=100`
  (p07 U08 resolved -> remove), suggest_rules_fast_path every 3rd cheer
  (T12/T13 undecoded). These must remain clearly test-only; the 100-coin
  reward hook is stale and should use recovered CalcVictoryCoinReward.
- SplitMix64 session RNG (`main_game_session.h:539`) should defer to recovered
  p06 U02 LCG for gameplay draws; keep deterministic RNG only in test harnesses.

### Fam runtime, host, catalog, manifest, render bridge, data model

- Clean-room headers: `fam_runtime.h:2`, `fam_runtime_host.h:1`,
  `fam_asset_catalog.h:1`, `fam_render_bridge.h:1`; reconstruction comments
  `fam_runtime.h:24,35,671`, `fam_render_bridge.h:13`.
- `fam_runtime.h:33-47` b17 unknowns: bytecode not decoded; 23/62 media DAs use
  `UseMediaPlayerSetting` (`manifest_gap_11` blocked_engine_loop_default);
  cut-in branch still caller-selected (`fam_runtime.h:45`) although p08
  recovered `cutin_conditions` (`FamTrickCutIn 0x144d91840`, default
  `Op=Equal Value=None`, fullscreen iff category 0, combo if FamTableLevel>=4
  -> Combo2 else Combo1, trailing level==4 idle). `fam_runtime.h:14,347,495,571`
  hold flipbook fallback, gap list, carried-metadata unknowns and chooser
  fallback `DA_FamAnim_Idle_A_00` (open blocker `chooser_execution`).
- `fam_runtime_host.h:16,28,127` synthetic test payloads, r19 known gaps
  (depth/alpha/chroma, x08 GLB, DGFV-only; `fullscreen_movie_layer` blocker) and
  `chooser_fallback` telemetry.
- `fam_asset_catalog.h:228,285` fallback telemetry/comment;
  `fam_asset_catalog.cpp:977` / `fam_manifest.cpp:278-279,810,1160` loop-source
  unresolved parse, chooser fallback validation, manifest gaps array.
- `data/model.h:76` says `WeightScaling` formula unresolved -> p08
  `runtime_model.weight_scaling` recovered at `0x144ded240`; `model.h:59,109,386`
  disabled legacy placeholders (Fam 0005/0016/0010; legacy V1 skill IDs 6-8
  distinct from V2 0006-0008).
- No C++ runtime implementation of the p08 `runtime_model` exists in
  `src/gameplay/fam_*`: rules live only in
  `tools/gameplay/fam_runtime_model.py` and the recovered dossier (gap
  `GAP-FAM-RPMODEL`). The Fam `.cpp` files have 0 findings; their generic hits
  are JSON default-value helpers and fallback telemetry lines on the explicit
  allowlist (`json_default_helper` 10, `fallback_telemetry` 2). The issue there
  is missing recovered rule code, not stale comments.

## Migration gaps (owner handoff)

| Gap | Module | Summary | Handoff |
| --- | --- | --- | --- |
| `GAP-FAM-RPMODEL` | fam | p08 recovered runtime rules (eligibility, weight scaling, weighted picker, selector, combiner, activation, gauge, blessing, femme, lock_random_trick_type, costs, alcohol_max, cutin_conditions, script_flow) not ported to C++; only Python model/dossier exists | agent-15 + agent-60 |
| `GAP-SEARCH-RULES` | search | baseline still uses SplitMix64 host RNG, reference challenge policy, `@text:Base` glass token, `data_move_speed_known=false`, U01-U21 unresolved table; U07 IMC_Search modifier semantics are now recovered with the runtime sensitivity-TArray population caveat (CDO 1.0f fallback) | agent-1 + agent-60 |
| `GAP-SCORING-RULES` | scoring | baseline still defaults `use_money=true`, `cumulative_hypothesis_=true`, provisional display key, H1-H10/U01-U20 hypotheses; recovered `scoring_recovered.{h,cpp}` exists on `agent-36/help-p16` @ `c09d52a` (408/408) but not merged | agent-36 + agent-60 |
| `GAP-RESULT-UI` | result_ui | `scoring_ui` still clears `+28`, leaves row Collapsed, resolves text via `fallback_en`, treats choice UseMoney/cost as unresolved | agent-48 + agent-4 + agent-36 |

## Drift workflow after merges

The committed inventory pins baseline `0b1f537`. After any recovery branch is
merged into `agent-60/p16`:

1. Run `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` to list
   changed target files, anchors removed/resolved, moved anchors, newly added
   findings and any new unclassified generic markers.
2. Regenerate with `--write-inventory` only when the maintainer intends to
   refresh the baseline pin; update the summary counts/doc accordingly.
3. `--check` is expected to fail on drift (non-zero exit) and pass byte-exactly
   at the pinned baseline.

## Verification

Commands run at baseline `0b1f537`:

- `python tools\gameplay\p16_agent57_cleanroom_audit.py --write-inventory` ->
  `wrote analysis/gameplay/p16_agent57_cleanroom_inventory.json (findings=231, sha256=73d15648c655d67acf71ecc3aea9526324c65b5f35e553241a13aede8f003b0a)`.
- Agent-45 refresh (`--root <baseline 0b1f537 target snapshot + current dossiers>
  --write-inventory`) after resolving p07 U18 `B_SIGNED_ASNUMBER` ->
  `wrote analysis/gameplay/p16_agent57_cleanroom_inventory.json (findings=231, sha256=6ebb4b2aedbe7961433683ec0c2a4c6321aae53df595c359be97b4c253cff354)`;
  `SCOR-UNRES-U18` is now `resolved` / high / `replace_with_recovered` and
  `SCOR-EV-NUMBER` is `resolved`.
- Owner refresh after agent-52 p06 U17 closure and agent-10 p07 H5/U05
  resolution (`--root <baseline 0b1f537 target snapshot + current dossiers>
  --write-inventory`) ->
  `wrote analysis/gameplay/p16_agent57_cleanroom_inventory.json (findings=231, sha256=4f8574f7cac31d3a2c255ac5be63b37cae5e922e8fb5516c7cae0444f8e05889)`;
  `SRCH-UNRES-U17` / `SRCH-U17-REMAIN` / `SRCH-REMAIN-01` are now `recovered`,
  and `SCOR-HYPO-H5` / `SCOR-UNRES-U05` / `SCOR-EV-LP` / `SCOR-H-LPRESOLVED`
  are `resolved`; summary counts updated above.
- p95/p87 merge refresh (`--root <baseline 0b1f537 target snapshot + current
  dossiers> --write-inventory`) ->
  refreshes the p08 `fam_runtime_recovered.json` pin to `cd39ced1...`
  (137,106 B) and keeps all 231 baseline anchors resolved.
- Agent-52 refresh after p06 U07/C01 closure (surgical update of the pinned
  baseline inventory merged with the p95/p87 refresh by fix06 agent-49):
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json` sha256
  `6a6470f966b86a2089ba6dbedd8bacc25a3bf70512fb9af363b25dd4b514a871`
  (271,119 B). `SRCH-UNRES-U07` is now `recovered_with_caveats` /
  `update_stale_fact`; `by_action` `keep_explicit_blocker` 48 -> 47 and
  `update_stale_fact` 76 -> 77; `by_recovered_status` `blocker` 13 -> 12 and
  `recovered_with_caveats` 21 -> 22. `SRCH-HDR-RECON`, `SRCH-EV-STOOL`
  next-probe, `GAP-SEARCH-RULES` and the pinned `search_rules_recovered.json`
  source hash/bytes were updated to the new dossier; the dynamic resolution
  prefix bug (`p0:` instead of `p06`/`p07`) was fixed in the tool.
- fix06-agent-52 refresh (U11 oracle/vector alignment): only the pinned
  `search_rules_recovered.json` source hash/bytes in
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json` were updated to
  `5c2b4562...` (82,924 B after the U11 AND-loop rule text), yielding
  inventory sha256
  `56c88bf5a551191705706587cdda0c67613708b1db89b246e5689add312a29d0`
  (271,119 B; findings/anchors unchanged).
- fix06-agent-29 refresh (U11 probe evidence metadata): after adding the
  `0x144d91a70` anchors to `tools/rev/p06_search_rules_probe.py`
  (138/138 checks; probe JSON 40,359 B, sha256
  `c05dd225a7080e89512bb66ba6141f9edcf41a641072f10fbe3cf81ade303dd1`),
  `analysis/gameplay/search_rules_recovered.json` was updated to
  `12e82bc5...` (82,924 B; only `ps4_status.host_verification` and
  `owner_artifacts.raw_pe_probe_json` changed) and its pinned source hash was
  updated in the inventory, yielding inventory sha256
  `988a8b4d546790d1bb2c782a16181812424688f0095aa948b59c2dca35a53bbf`
  (271,119 B; findings/anchors unchanged).
- `--check` at the baseline target snapshot with current dossiers ->
  `OK: analysis/gameplay/p16_agent57_cleanroom_inventory.json matches current scan (findings=231, unclassified=0)`.
  In the merged tree, `--diff` reports drifted target files from other helper
  merges and `--check` reports drift by design (the unit test skips the
  byte-exact current-scan check when target hashes differ from baseline).
- `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit -v` ->
  all tests pass (17 tests; inventory schema/counts, full p06/p07/p08 coverage,
  generic sweep 0 unclassified, synthetic fixture detection and
  `--check`/`--diff`/`--write-inventory` drift tests).
- Determinism: two consecutive `--write-inventory` runs produce identical bytes;
  canonical JSON is ASCII, LF line endings, trailing newline.

## Handoff / Next steps

1. Owner agent-60: use the inventory's `findings` array (filter `severity=high`
   or `action=replace_with_recovered`) as the task checklist when merging
   agent-36 `scoring_recovered`, agent-1 search recovery and agent-15 Fam
   runtime; rerun `--diff` after each merge to confirm findings disappear and no
   new generic markers appear.
2. Agent-36/agent-48: wiring `scoring_recovered` requires updating
   `scoring.h` defaults (`use_money=false`, `retry_text_resolved=true`),
   `scoring_ui` `+28` handling and `main_game_session.cpp` synthetic
   `victory_coin_reward=100` scenario hook; remove `fallback_en` as a text
   source.
3. Agent-1: replace SplitMix64 with p06 U02 LCG, port U09 counter, U10
   skip/advance gates, U13 speeds, U14 unreachable branch handling, U16 literal
   `"1"` label, U06 serialized bool, U17 Op=Equal Value=1, U20 key transitions
   and agent-58 save fields; port U07 IMC_Search modifier semantics (agent-52
   probe/oracle vectors) with the runtime sensitivity-TArray population caveat
   explicit and update `unresolved_mechanics()`/evidence rows.
4. Agent-15: port the 14 p08 `runtime_model` sections from
   `tools/gameplay/fam_runtime_model.py` into `src/gameplay/fam_*`; retain only
   genuine p08 open blockers (blueprint bodies, engine media flipbook, chooser
   execution, audio voice, deck source, callers/save, periodic loop curves,
   fullscreen movie layer, rig/lipsync, blocking timing); reconcile
   `FamManifest::gaps` and header comments; never alias rule 0010 to 0018.
5. Do not re-baseline `--check` during p16 integration; use `--diff` until the
   recovered logic is merged, then regenerate the inventory in a follow-up
   task if a new baseline pin is desired.

# p16 agent-57 helper report — clean-room / placeholder / guess audit

## Summary

Delivered slice 8 for p16: a deterministic, stdlib-only clean-room marker audit
over the 22 search / scoring / result-UI / main-game-session / Fam / data-model
runtime files, mapped to the recovered p06 (search U01-U21), p07 (scoring
H1-H10, U01-U20) and p08 (Fam runtime, rule 0010, manifest gaps, open blockers)
dossiers.

Branch `agent-57/help-p16` based on `origin/agent-60/p16` @
`0b1f53703fc81e9db1e57f6b3ee78656155089d7`; new files only:
`tools/gameplay/p16_agent57_cleanroom_audit.py`,
`tests/gameplay/test_p16_agent57_cleanroom_audit.py`,
`analysis/gameplay/p16_agent57_cleanroom_inventory.json`,
`docs/gameplay/p16_agent57_cleanroom_audit.md`, and this report. No runtime code
edited; no overlap with agent-1 (search runtime), agent-15 (Fam runtime),
agent-36 (scoring runtime), agent-48 (`src/scoring_ui/*`), agent-4 (result-UI
verification), agent-38 (p14 parity) or agent-5/32/51/59 conformance slices.

Committed inventory sha256:
`a04c9f7f131f2e59741b66d8b413ea358aabc2731679b9904cd0d8c42461d8dd`
(263,514 bytes, canonical ASCII JSON, LF, trailing newline).

## Findings

Baseline `0b1f537` scan: **231 findings** over 22 files (25,818 lines,
1,026,682 bytes) — 180 curated anchors, 41 `unresolved_mechanics` entries
(search U01-U21 = 21, scoring U01-U20 = 20), 10 generated hypotheses H1-H10.
169 findings map to a recovered rule; 0 missing anchors and 0 moved lines at
baseline.

- By module: search 70, scoring 74, result_ui 8, session 49, fam 26,
  data_model 4.
- By action: `update_stale_fact` 79, `replace_with_recovered` 54,
  `keep_explicit_blocker` 49, `verify_against_recovered` 39,
  `remove_clean_room` 10.
- Severity: high 73, medium 126, low 27, info 5.
- Generic sweep (20 patterns incl. clean-room, placeholder, hypothesis, guess,
  unresolved, host-policy, reference-only, synthetic, fallback, assumption,
  reconstruction, stub, hardcoded, not-implemented): 192 marker lines, 167
  claimed by findings, 25 allowlisted by 9 explicit rules, **0 unclassified**.
- Recovered coverage: p06 U01-U21 all referenced (U07 blocker kept explicit;
  U14 recovered_missing_asset_resolved; 9 recovered_with_caveats); p07 H1-H10
  and U01-U20 all referenced (H1-H4/H7/H8 + U01-U04/U06-U09/U15 resolved;
  H5/H6/H9/H10 + U05/U10-U14/U16-U20 partial); p08 keys including rule_0010,
  legacy_placeholders, runtime_model.weight_scaling, cutin_conditions,
  manifest_gap_11 and open blockers chooser_execution, fullscreen_movie_layer,
  engine_media_flipbook, blueprint_rig_lipsync, audio_voice.

Concrete high-value markers (file:line at baseline, see inventory for full list):

- Search: `search_collection.h:294` `data_move_speed_known=false` (U13);
  `:369` search count unresolved (U09); `:484` SplitMix64 RNG boundary (U02);
  `:951` `unresolved_glass_label` and `search_collection.cpp:2021`
  `@text:Base:c4ca4238a0b923820dcc509a6f75849b` (U16 -> literal `"1"`, key is
  MD5("1")); `search_collection.cpp:798` SplitMix64, `:1920-1947` challenge
  advance reference policy (5/10 rounds, 400/800 coins; U10), `:2344` U06
  inferred clear, `:2440` U17 inferred RemainLife==1; `search_runtime.h:13-14,
  60-61,66` host assignment/seed policy; `search_collection_data.inc:4058,4074`
  stale b10 limitations.
- Scoring: `scoring.h:606` `cumulative_hypothesis_=true` (H1 resolved),
  `:665` `use_money=true` and `:666` `retry_text_resolved=false` (H10/U16),
  `scoring.h:406,409,503,520,804` stale hook defaults;
  `scoring.cpp:156-158` provisional display key (U04), `:360-514` stale
  evidence rows (including `UseMoney=true` at :421 vs recovered false),
  `:1371,:1378` choice defaults, `:548-660` U01-U20 table;
  `scoring_data.inc:588-687` H1-H10 blocks, `:1185` level_index_inferred.
- Result UI: `scoring_ui.h:64`/`scoring_ui.cpp:201` `fallback_en`;
  `scoring_ui.h:145` U-choice-cost; `scoring_ui.h:177` and
  `scoring_ui.cpp:459-460` `+28` placeholder handling (H8/U09 resolved).
- Session: `main_game_session.h:1,3,146,464-512,539` clean-room headers,
  Hypothesized enum, policy block, SplitMix64; `main_game_session.cpp:166,168`
  hypothesized stringifier, `:178-214` hypothesized transitions,
  `:462-505` default_session_policies, `:1083,1118,1243,1265-1271,1299,1633,
  1944-1946,2024`, and `:2244-2256` synthetic scenario policies including a
  stale `victory_coin_reward=100` (U08 resolved).
- Fam/data model: clean-room headers (`fam_runtime.h:2`,
  `fam_runtime_host.h:1`, `fam_asset_catalog.h:1`, `fam_render_bridge.h:1`),
  unknowns/cut-in reconstruction (`fam_runtime.h:24,33-47,671`), manifest loop
  unresolved (`fam_manifest.cpp:278-279`), chooser fallback
  (`fam_asset_catalog.h:285`, `fam_asset_catalog.cpp:977`,
  `fam_manifest.cpp:810`), renderer gaps (`fam_render_bridge.h:20`),
  `data/model.h:76` WeightScaling formula unresolved (p08 weight_scaling
  recovered). Fam `.cpp` files have 0 findings; only JSON default helpers and
  fallback telemetry are allowlisted. Key structural gap: p08 `runtime_model`
  rules exist only in `tools/gameplay/fam_runtime_model.py` / dossier, not in
  `src/gameplay/fam_*`.
- Four open migration gaps recorded in the inventory: `GAP-FAM-RPMODEL`,
  `GAP-SEARCH-RULES`, `GAP-SCORING-RULES`, `GAP-RESULT-UI`, each with
  action and owner handoff.

## Changes

All new files (no existing files modified):

- `tools/gameplay/p16_agent57_cleanroom_audit.py` — audit tool with 180-entry
  curated catalog (exact-substring anchors + occurrence), dynamic regex
  detectors for search/scoring U tables and H1-H10 with block claiming, generic
  marker sweep + allowlist, recovered JSON joins, drift modes `--check`,
  `--diff`, `--write-inventory`, `--json`, plus text summary.
  sha256 `072cc8e3acd5be201c2a022ff85d1aecb3a534332bb164412d3885ca053a7b54`.
- `tests/gameplay/test_p16_agent57_cleanroom_audit.py` — 17 stdlib unittest
  cases: catalog validation, schema/summary arithmetic, id/location uniqueness,
  anchor/lines at baseline, full p06 U01-U21 + p07 H1-H10/U01-U20 coverage and
  status joins, generic sweep 0 unclassified, migration gaps, source hashes,
  doc/inventory hash, conditional current-scan byte-equality when target hashes
  still match baseline, and synthetic-fixture tests for dynamic table/hypothesis
  detection, missing anchors, `--check` failure, `--diff` removed-anchor
  reporting and `--write-inventory`.
  sha256 `d0997fa12c35a71f028597357327b5e2ba4a8887780d4fe3da3f86632e52b358`.
- `analysis/gameplay/p16_agent57_cleanroom_inventory.json` — canonical baseline
  inventory (sha256 above).
- `docs/gameplay/p16_agent57_cleanroom_audit.md` — scope, baseline hashes,
  run instructions, method, summary tables, per-module findings, recovered
  coverage, migration gaps, drift workflow, verification and handoff.
  sha256 `9eeedcb862e71b2525b0190404d713c9e97f905a012b6c9b225940ee720c179e`.
- `reports/helpers/p16-agent-57.md` — this report.

## Verification

- `python tools\gameplay\p16_agent57_cleanroom_audit.py --write-inventory` ->
  `wrote analysis/gameplay/p16_agent57_cleanroom_inventory.json (findings=231, sha256=a04c9f7f131f2e59741b66d8b413ea358aabc2731679b9904cd0d8c42461d8dd)`.
- `python tools\gameplay\p16_agent57_cleanroom_audit.py --check` ->
  `OK: analysis/gameplay/p16_agent57_cleanroom_inventory.json matches current scan (findings=231, unclassified=0)`.
- `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` ->
  `findings baseline=231 current=231; anchors removed/resolved=0; moved=0; new=0`,
  `new unclassified generic markers: 0`, `drift items: 0`.
- Determinism: two consecutive `--write-inventory` runs produced identical
  sha256 `A04C9F7F131F2E59741B66D8B413EA358AABC2731679B9904CD0D8C42461D8DD`.
- `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit -v` ->
  `Ran 17 tests in 0.497s` / `OK` (test list includes all inventory, catalog,
  and synthetic drift tests; current-scan equality test ran because the branch
  targets still match baseline hashes).
- `python -m pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py -q` ->
  failed because pytest is not installed on this agent VM (`No module named
  pytest`); used stdlib unittest instead. No network/tool installs were needed.
- Failures found and fixed during development: initial catalog validation
  rejected three p08 keys (`chooser_execution` x2, `weight_scaling` x1) ->
  corrected to `p08:open_blocker:chooser_execution` and
  `p08:runtime_model.weight_scaling` and unmapped the mis-mapped search/scoring
  header entries; 3 missing anchor prefixes (`//   * ...` vs `//   `) fixed;
  duplicate finding at `search_collection.cpp:528` (curated + dynamic U16)
  resolved by removing the duplicate curated entry; 31 initial line hints
  corrected to actual baseline lines (now 0 moved); `CATEGORIES` missing
  `unresolved_table` fixed; unit-test expectation for p07 U01 status corrected
  from `recovered` to `resolved`; `--check` initially failed after writing the
  inventory with PowerShell `Set-Content` (encoding/newline mismatch) -> added
  `--write-inventory` which writes UTF-8 LF canonical JSON and now passes.

## Handoff / Next steps

- Owner agent-60: branch is ready to merge/review. It is based on `0b1f537`;
  fleet chat reports owner branch has since advanced to `12b9764` (agent-36
  scoring + agent-5 conformance merged) and agent-48 (ed9a4ca) / agent-15
  (2a0b3a4) have delivered. All my files are new, so the branch should merge
  cleanly. After merging recovered slices, run
  `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` on the merged
  tree: `--check` is expected to report drift until `--write-inventory` is rerun
  against a new baseline pin; the unit tests remain green because the live-scan
  equality test skips when target hashes no longer match the committed baseline.
- Owners per gap: agent-15 port the 14 p08 `runtime_model` sections from
  `tools/gameplay/fam_runtime_model.py` into `src/gameplay/fam_*` (keep the 10
  p08 open blockers explicit; rule 0010 disabled, never alias 0018); agent-1
  replace SplitMix64/reference policies with p06 U02/U09/U10/U13/U14/U16/U06/
  U17/U20 recovered behavior and agent-58 save fields; agent-48/agent-36 wire
  `scoring_recovered` (`use_money=false`, hide retry, `retry_text_resolved=true`),
  remove `+28` placeholder/`fallback_en` paths per agent-4 contract; owner
  replace `main_game_session.cpp:2251` synthetic 100-coin victory reward with
  recovered H7/U08.
- Cross-checks from peers (not yet on this branch; useful for the merge):
  agent-47 p41 found `SetGlassLabel` Base key `c4ca4238...` is MD5("1") source
  string `"1"` and `CS_EVENT_060_00` absent/`CS_EVENT_060_01` real; agent-8
  confirmed U09 counter formula; agent-58 mapped `BCS_SearchSaveState`/
  `BCS_SaveGame` layouts (0x1478dd960/0x1478e05b0, version 0x13); agent-4
  reported two p07/agent-36 defects (LP descriptor fallback VA should be
  `0x14793CAF0`, Overkill SSE/NaN rounding differences) and confirmed
  `use_money=false`/retry contract.
- After integration, if a refreshed inventory is wanted, rerun
  `--write-inventory`, update the baseline commit/date and doc numbers, and
  commit that as a follow-up; the helper branch pins `0b1f537` intentionally as
  the audited baseline.

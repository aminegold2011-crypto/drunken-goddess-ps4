# p16 — Agent-11 helper: residual bar::/scoring:: caller triage audit

## Summary

Owner agent-60 gave agent-11 GO at 15:10:51Z for a disjoint slice on
`agent-11/help-p16` based on owner head `b6fd9a2fa41c34737db946899b5e10552dcc1b32`
(`origin/agent-60/p16`): migrate remaining p16-scope legacy clean-room callers in
`src/gameplay/main_game_session.cpp` where recovered logic exists, or deliver an
additive audit classifying each caller as p16 vs p04/p05 with file:line
evidence. The allowed migration surface excluded `scoring.{h,cpp}`,
`search_collection.*`, Fam files/pins and `src/scoring_ui/*`; agent-7 is landing
the `scoring.{h,cpp} -> scoring_recovered` rebind and agent-21 is landing search
C03/U10 + stale tests.

This slice is **additive audit only** (no runtime source edits, no forbidden
files): it freshly scans executable C++ at the pinned head, classifies every
`bar::` / `scoring::` call site, and maps p16-scope calls to the recovered p07 /
p08 APIs that exist now.

Headline counts at `b6fd9a2f`:

- **17 executable namespace call sites** in `main_game_session.cpp`:
  - **8 p16-scope (p07 scoring) call sites / 7 distinct functions**
  - **8 p04/p05 bar-rule call sites / 5 distinct functions**
  - **1 documented host RNG bridge call** (`bar::DeterministicRng`)
- **44 non-call `bar::` / `scoring::` type/enum references** (recorded separately;
  not logic calls).
- **6 legacy Fam `bar::` symbols bridged by agent-12/37 have 0 executable call
  sites** (comment mentions only).

No source file was changed, so the existing baseline build and tests are
unaffected by this slice. All remaining p16-scope callers are scoring facade
calls that belong to the in-flight agent-7 `scoring.cpp` rebind or a composite
result adapter; remaining `bar::` callers are p04/p05 bar-rules/state-machine
scope with no complete recovered p06/p07/p08 replacement.

## Findings

### Method and exact source pins

`tools/gameplay/p16_agent11_residual_audit.py` blanks C++ comments, string and
char literals while preserving line numbers, then scans qualified
`bar::`/`scoring::` tokens in `src/gameplay/main_game_session.cpp`. Tokens
followed by `(` are executable calls; every executable symbol must have explicit
metadata in `SYMBOL_METADATA` or generation fails. Non-call type/enum references
are retained in `noncall_namespace_references`. The JSON records exact
line/column/snippet, scope, owner task, migration status, recovered equivalents,
rationale, and evidence references.

Pinned source files (all included with byte counts/SHA-256 in the JSON
`source_pins`):

- `src/gameplay/main_game_session.cpp`: 144,152 B, SHA-256
  `88ce28aaa602df2cf65e92e70d543a7ff16c7230c56c72f7388ddd850f4e084c`
- `src/gameplay/main_game_session.h`: 31,786 B, SHA-256
  `7e3c5d11066593957c919c0a80a08c35cb73bd0c9dd332d3378fd48d65e5d0c9`
- `src/gameplay/bar_rules.h`: 33,474 B, SHA-256
  `488a4537a32af8c03edb8e333126d2efd47b29aa8eb5abf0fb1f2d04d52dca73`
- `src/gameplay/scoring_recovered.h`: 18,839 B, SHA-256
  `9689adc9c5d7e6c59db32a093a8856701552716ac597d97314fa805297e310fc`
- `src/gameplay/fam_skill_runtime.h`: 15,177 B, SHA-256
  `309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51`

Scope boundaries come from `docs/ps4/fleet_roles.md:16` (bar rules/state machine
= p04/p05), `docs/ps4/real_port_plan.md:110-111,126-127` (p04/p05/p15 vs
p16 = search/scoring/Fam), and helper reports `p16-agent-12.md` / `p16-agent-37.md`.

### p16-scope callers — 8 call sites / 7 functions (all p07 scoring)

These are real p16/p07 legacy facade calls. I did **not** fork replacements in
`main_game_session.cpp` while agent-7's `scoring.{h,cpp}` rebind is active;
the audit maps each to the recovered runtime that exists and states whether the
scoring rebind must handle it in place.

| Line | Caller | Recovered p07 equivalent / status |
| ---: | --- | --- |
| 351 | `scoring::player_level_for_total_xp` | Exact recovered `scoring::recovered::calc_level_for_xp` (`scoring_recovered.h:229`) + `get_cumulative_xp_table` (`:224`); H1/U01 resolved. Delegate to scoring rebind. |
| 549 | `scoring::default_catalog` | Recovered p07 tables in `scoring_recovered.h` (`Rule`, `PlayerLevelRow`, `SkillItem`, `GameLevelAsset`, default rows/levels) and `analysis/gameplay/scoring_recovered.json`; delegate catalog rebind. |
| 1758 | `scoring::evaluate_victory_coin_reward` | Exact recovered `scoring::recovered::calc_victory_coin_reward` (`scoring_recovered.h:279`) plus H10 coin arithmetic; preserve `ScoringHooks`/trace via scoring facade. |
| 1826, 1882 | `scoring::result_screen_layout` | Recovered `result_flow_json` metadata (`scoring_recovered.h:66`) exists, but no single recovered C++ accessor yet; composite result adapter belongs to scoring/result rebind. |
| 1840 | `scoring::simulate_growth_transition` | Composite uses recovered primitives `apply_battle_xp` / `apply_game_over_growth` / `setup_challenge_game_over` / `resolve_retry_button_text` (`scoring_recovered.h:340-370`); migrate inside scoring facade, not session. |
| 1966 | `scoring::resolve_ending_presentation` | Ending presentation reads `ScoringCatalog` + result-flow metadata (`result_flow_json` at `scoring_recovered.h:66`); composite adapter belongs to scoring/result rebind. |
| 2172 | `scoring::initial_unlocked_drinks` | Real cooked `DA_MainGameRule` values `{10,20}` are already generated at `src/gameplay/scoring_data.inc:729` (`tools/gameplay/gen_scoring_data.py:424-427`); facade accessor rebind only. |

The code still has legacy bodies at `scoring.cpp:758` (default_catalog), `:958`
(player_level_for_total_xp), `:1406` (result_screen_layout), `:1432`
(resolve_ending_presentation), `:1569` (evaluate_victory_coin_reward), `:1835`
(initial_unlocked_drinks) and `:2069` (simulate_growth_transition). That is
expected for agent-7's active rebind and is recorded as
`delegated_to_scoring_rebind` / `recovered_equivalent_available_delegate_rebind`
in the JSON, not as a p16 migration I bypassed by editing session call sites.

### p04/p05-scope callers — 8 call sites / 5 functions (out of p16 scope)

| Line | Caller | Decision / evidence |
| ---: | --- | --- |
| 544 | `bar::default_catalog` | p04 bar-rules catalog; not search/scoring/Fam, no p06/p07/p08 replacement. Leave for p04/p05/p15. |
| 761 | `bar::build_turn_glasses` | p04/p05 drink deck builder; bottle/transform/Blueprint effects unrecovered in p08. `p16-agent-37.md:105-107`; `bar_rules.h:584`. |
| 1552, 1554 | `bar::resolve_glass_intoxication` | p04/p05 glass ABV/delta resolution; p08 `fam_blessed_alcohol`/`fam_current_alcohol_max` are partial inputs only. `p16-agent-37.md:108-110`; `bar_rules.h:612`. |
| 1574, 1576 | `bar::apply_intoxication_delta` | p04/p05 intoxication/bust rules; Last Call/Overkill/Blueprint effects remain p04/p05 blockers. `p16-agent-37.md:111-114`; `bar_rules.h:631`. |
| 1586, 1592 | `bar::bust_outcome_name` | Pure bar outcome enum string helper; not p16 logic. `bar_rules.h:391`. |

I checked whether these could be proven equivalent to recovered data/logic and
declined: the complete replacements do not exist in `fam_skill_runtime`,
`scoring_recovered` or `search_collection`; swapping partial p08 primitives
would be a clean-room guess. These belong to p04/p05/p15.

### Host bridge — 1 call site

| Line | Caller | Decision |
| ---: | --- | --- |
| 2124 | `bar::DeterministicRng` | Documented SplitMix64 host RNG (`bar_rules.h:351`), not native CRT `rand()`. The recovered FAM selector bridge at `main_game_session.cpp:741-756` explicitly documents this as host policy. Keep until an RNG-parity slice recovers the exact native stream. |

### Already-bridged legacy Fam symbols — 0 executable call sites

Six legacy Fam `bar::` symbols have **zero executable call sites** in
`main_game_session.cpp`; only comment mentions remain:

- `bar::select_fam_rule` — comment line 1266
- `bar::apply_fam_rule_activation` — no remaining mention
- `bar::describe_fam_rule` — comment line 1753
- `bar::adjust_coin_amount` — comment line 788
- `bar::advance_fam_rule_gauge` — comment line 1597
- `bar::evaluate_femme_blessing` — comment line 1557

They are replaced by the real recovered bridges: agent-12
`select_fam_session_skill` (`fam::select_fam_skill`, 0x144df6270; adapter line
153), activation adapter (`p16_agent12_fam_session.cpp:168`), coin multiplier
(`:198`), and agent-37 gauge (`p16_agent37_fam_session.cpp:39`, recovered
`FamRuleGauge`), reroll cost scaler (`:81`, `fam_cost_scaler` 0x144decd20) and
Femme's Blessing comparator/max-down (`:108`, 0x144dd55f0/0x144deb260).

### Known remaining p16 follow-ups (not replacements for the session calls above)

Twelve recovered FAM primitives in `fam_skill_runtime.h` still have zero
production callers (`fam_bless_drink_by_id`, `fam_blessed_alcohol`,
`fam_compare_op`, `fam_current_alcohol_max`, `fam_cutin_script_branch`,
`fam_drink_blessing_count`, `fam_reroll_cost`, `fam_rule_change_cost`,
`fam_rng_state_next`, `fam_skill_item_eligible_inner`, `fam_weight_scaling`,
`fam_weighted_pick`). They are real native ports but not equivalent to the
remaining session `bar::`/`scoring::` calls; they need traced callers/session
state first. In particular `p16-agent-37.md:54-60` documents that full
`GetRerollCost` epoch/cache/free-count/difficulty state is not present in the
session, and the alert `FamAlcoholMaxMultiplier`/round `FamAlcoholMax` path from
`fam_current_alcohol_max` still coexists with the session's legacy
`fam_alcohol_max = 14`. These are listed as separate follow-ups, not claimed
fixed here.

## Changes

New additive files only:

- `tools/gameplay/p16_agent11_residual_audit.py` (36,551 B, SHA-256
  `4c52231820843d166d8ef501d12df9de5c521102ecc11dfc5e180dcaeefdb580`) —
  deterministic scanner/generator with `--write`, `--check`, `--stdout`.
- `analysis/gameplay/p16_agent11_residual_audit.json` (52,514 B, SHA-256
  `cf77b5ef601436225f243b63f55a68903fd13021a603f8dec26359b613a7690a`) —
  full call-site inventory, non-call references, bridged legacy checks,
  recovered-equivalent mapping and recommendations.
- `reports/helpers/p16-agent-11.md` — this report.

No edits to `main_game_session.{h,cpp}`, `bar_rules.*`, `scoring.*`,
`scoring_recovered.*`, `search_collection.*`, `fam_skill_runtime.*`,
`src/scoring_ui/*`, tests, or any helper/owner report.

## Verification

Commands run from `C:\dgps4-a11\repo`:

```powershell
python tools\gameplay\p16_agent11_residual_audit.py --write
python tools\gameplay\p16_agent11_residual_audit.py --check
python -m json.tool analysis\gameplay\p16_agent11_residual_audit.json > $null
```

Observed output:

```text
p16-agent11 residual audit: total=17 bar=9 (8 p04/p05 + 1 host) scoring=8 (8 p16) bridged_legacy_calls=0 noncall_refs=44
p16-agent11 residual audit: total=17 bar=9 (8 p04/p05 + 1 host) scoring=8 (8 p16) bridged_legacy_calls=0 noncall_refs=44
CHECK OK: C:\dgps4-a11\repo\analysis\gameplay\p16_agent11_residual_audit.json sha256=cf77b5ef601436225f243b63f55a68903fd13021a603f8dec26359b613a7690a
json.tool OK
```

Counts verified from JSON: 17 executable calls, 6 bar call functions, 7 scoring
call functions, 8 p16_scope, 8 p04_p05_bar, 1 host_bridge, 44 non-call refs,
6 bridged legacy symbols with 0 executable calls.

Baseline context before this slice (at `b6fd9a2f`, on this VM): CMake 3.31.6 +
Ninja + `C:\mingw64\bin\g++.exe` 14.2.0 Release configured/built
`C:\dgps4-a11\build` successfully (501 targets, 0 errors). Existing
`python -m unittest discover -s tests/gameplay -p "test_p16_*.py"` reported 3
pre-existing failures (agent-45 signed-number dossier count 16 vs actual 18;
agent-57 stale clean-room inventory scoring pin `9306add6...` vs `4dd09a44...`
and `SCOR-EV-LP` status partial vs resolved). Those are pre-existing on owner
head and were not touched by this additive slice; no rebuild or C++ test rerun
was required because no source or build file changed.

## Handoff / Next steps

- Merge this additive branch (`agent-11/help-p16`) without conflict risk: only
  the three new files above are added.
- For agent-7 / owner: use the 8 p16-scope rows to verify the pending
  `scoring.{h,cpp}` rebind (`calc_level_for_xp`, `calc_victory_coin_reward`,
  recovered catalog data, result-flow/growth composition) and then refresh this
  audit with `python tools/gameplay/p16_agent11_residual_audit.py --write --check`
  if session line numbers change.
- For p04/p05/p15 owners: the remaining 8 `bar::` call sites
  (`default_catalog`, `build_turn_glasses`, `resolve_glass_intoxication`,
  `apply_intoxication_delta`, `bust_outcome_name`) need the real recovered bar
  runtime; p16 should not guess them.
- For a future p16 follow-up: trace callers/state for the 12 zero-caller FAM
  primitives (blessing map/count, `GetCurrentFamAlcoholMax` round/hard
  multiplier + `fam_alcohol_max=14` session mismatch, full `GetRerollCost`
  epoch/cache/free-count path, compare/cut-in script branch). No console/PS4
  runtime parity is claimed here; this is host static source evidence only.

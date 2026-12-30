# p87 — Fam/skill level-data parity vectors + runtime adapter verification (helper agent-41)

## Summary

Slice B helper work for p87 (owner agent-50): independent verification of the
Fam/skill level data and runtime adapters, plus a complete inventory of the
legacy clean-room `bar::` Fam functions and their call sites in
`src/gameplay`.

- **Base:** `origin/agent-50/p87 @ c108c543e0efdf735ae3db858076a084a1d36599`
  (pushed owner base; agent-21 Femme erratum included). Owner's promised
  user-visible baseline (per-round level adapter + session wiring) was not yet
  pushed to `origin/agent-50/p87` while this slice was verified; the branch was
  still `c108c543` in `git ls-remote` at `2026-12-30T18:01:34Z`.
- **Owner head re-verification (2026-12-30T18:31Z):** `origin/agent-50/p87 @
  4f5336df57f5e4889df6f811ba21dad248d8487c` (adds a11 level/cost slice, this
  helper slice, owner D1/D2 fixes `04095f6`, and agent-59 D1 alignment
  `4f5336d`) was independently rebuilt and re-verified: 501/501 build steps,
  all 7 host test binaries pass, verifier `check_calls=9 equal_assertions=140
  failed_checks=0 vectors=11744 failed_vectors=0`, and the new independent D1
  no-store assertion passes on 1,736 vectors (`bad=0`). Session wiring
  (per-round `FamAlcoholMax` + per-level reroll base/override) is still not
  present at `4f5336d`; see Findings section 4.
- **New files only:** `tools/gameplay/p87_agent41_verify.py` and this report.
  No `src/`, `tests/`, `CMake`, generator, or existing files were modified.
  (The verifier was later extended with an independent D1 cache no-store
  oracle after the owner D1 fix; owner had re-pinned the dossier SHA inside
  this file in `04095f6`.)
- **Independent result on base c108c543:** 140 static data-equality
  assertions pass (raw cooked levels, dossier defaults, `levels.json`,
  generated deck include, generated catalog include); 11,744 deterministic
  C++ adapter vectors pass against the Python reference model
  `tools/gameplay/fam_runtime_model.py` with **0 mismatches**; all existing
  relevant host test binaries pass (18/18, 28/28, 12/12, 9/9, 8/8, 867/867,
  275/275 + 275/275 negative controls).
- **Remaining legacy Fam paths are explicitly inventoried below**; they are
  still live in `main_game_session.cpp` or in the legacy `BarRuntime` API and
  must not be mistaken for recovered behavior.
- **No placeholders, stubs, or fake passes were found in the generated level
  data or the recovered selector/activation/gauge/Femme adapters.** Known
  unrecovered gaps (Blueprint effect bodies gap 1, glass/intoxication path,
  deck construction, host RNG bridge, reroll epoch/cache wiring) remain
  explicit blockers.

## Findings

### 1. Cooked level / round data parity (confirmed)

Independent parser in `p87_agent41_verify.py` re-derives expected values from
`analysis/gameplay/extracted/data/game_levels.json` and
`analysis/gameplay/fam_runtime_recovered.json` (`data_evidence`) and compares
against every generated/compiled representation:

| Source | Counts / check | Result |
| --- | --- | --- |
| `analysis/gameplay/extracted/data/game_levels.json` | 5 levels, 51 items, 30 combos, 3 random pairs, 111 rounds; SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` | pinned + parsed |
| `analysis/gameplay/fam_runtime_recovered.json` | SHA-256 `86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70` (136,997 B) | pinned; `game_levels`, `fam_skills`, `drinks`, `main_game_rule.hard_modifiers` cross-checked |
| Raw absent fields resolved from dossier | 9 field defaults: `DA_GameLevel_01.LevelIndex/RerollCostBase/FamSkillComboBaseChance/RandomFamSkillPairCostPercent`, `DA_GameLevel_02..04.RandomFamSkillPairCostPercent`, `DA_GameLevel_05.FamSkillComboBaseChance/RandomFamSkillPairCostPercent` | matches include header comment and generator output |
| Effective level identity | `DA_GameLevel_01..05` → level index 1..5, `RerollCostBase` 10/20/30/40/50, combo chance 0.0/0.4/0.4/0.4/0.0, pair cost percent 100 for all | matches raw + dossier; dossier scalar/rounds match raw where present |
| Per-round data | 111 rounds (`FamAlcoholMax`, `InternalLevel`, `FamTableLevel`, `RerollCostBaseOverride`): L1 3 rounds 6/12/18, L2 3 rounds 36/42/48, L3 3 rounds 66/72/78, L4 3 rounds 108/138/168, L5 99 rounds 6..258 with override 60 on the tail; L5 `InternalLevel`/`FamTableLevel` rows present | `src/gameplay/fam_skill_runtime_data.inc` `RecoveredGameLevel.rounds` match raw byte-for-byte (int fields) for all 5 levels / 111 rounds |
| `data/gameplay/levels.json` | SHA-256 `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c` (31,352 B); counts levels=5, rounds=111, famSkillItems=51, famSkillCombos=30; raw-absent fields remain `null`; all rounds/items/combos/weights (float32 bits)/change costs match raw | passed |
| `src/gameplay/p16_agent12_fam_levels_data.inc` | SHA-256 `6a746e9b6167bcc6b74a9033c6ae717613f872900ef80f4ad0b30e3b061d9aee` (6,981 B); header raw/dossier pins and counts `(5,51,30,3)`; all 5 levels' decks, weights (f32 bits), scaling modes, change costs, combo pair ids and random-pair flags match raw | passed |
| `src/gameplay/fam_skill_runtime_data.inc` | SHA-256 `3ed7c1d84f9acd2460ab5f9abd1894427887378de6d0963d35200f1674d338dc` (23,692 B); all 5 `RecoveredGameLevel` records incl. 111 rounds, item ids, combos counts, random-pair counts, combo chance, pair pct match raw | passed |
| Generator determinism | `python tools\gameplay\gen_p16_agent12_fam_levels.py` | `ok ... bytes=6981 sha256=6a746e9b...`; 9 dossier defaults listed; tree unchanged |
| Hard modifiers (`GetActiveDifficultyModifiers` 0x144e0ab30) | ignore ids `[6]`, combo weight multiplier `[(6, 2.0)]`, `FamAlcoholMaxMultiplier` 1.5 | dossier/extracted and C++ adapter agree; final level forces hard modifiers in `select_fam_session_skill` |

Data-adapter limitation still true at base: `CookedFamLevel` in
`p16_agent12_fam_session.h:47-54` carries only level-level scalars/items/combos,
not per-round `FamAlcoholMax`/`RerollCostBaseOverride`; per-round data lives
only in `fam::RecoveredGameLevel` (`fam_skill_runtime_data.inc`). Session-level
defaults and scenario resets still hardcode `fam_alcohol_max = 14` (see
inventory below) and `ctx.reroll_cost` remains the CDO 10.

### 2. Runtime adapter parity (confirmed on base c108c543)

`p87_agent41_verify.py` compiles a standalone C++17 harness in a temporary
directory against the already-built object files (`fam_skill_runtime.cpp`,
`p16_agent12_fam_session.cpp`, `p16_agent37_fam_session.cpp`) and the
repository headers, emits TSV vectors, and compares each against the recovered
Python reference model plus independent oracle code for the session adapters:

- `CookedFamLevel` include dump: 5 levels, 51 items, 30 combos match raw.
- `build_fam_session_deck` (5 levels × hard flag false/true): level_found,
  combo chance double bits, pair percent, difficulty ignore ids/combo
  multipliers, every selector item field (catalog join, disabled/missing
  handling, float32 weight bits) and combo indices match oracle.
- `select_fam_session_skill`: 340 vectors (5 levels × hard 0/1 × {first,last}
  round alcohol max × 4 alcohol values × 4 rand15 pairs, plus forced-combo
  attempt and base-drink-unlock edge vectors) match `fam_runtime_model.select_skill`
  (rule/partner/is_combo/combo_cost/ok/error).
- `apply_fam_session_rule_activation`: 144 vectors (23 rule ids × 6
  intoxication values incl. disabled 5/10/16, unknown 0/20/999/-1, negative
  input, plus rule 6 custom `divide_round` hook) match catalog/rule-6 halving
  oracle.
- Coin multiplier (`p16_agent12` and `p16_agent37`): 23 rules match recovered
  `MultiplyCostCoin` effect magnitude (rule 1→2, rule 2→3, all others→1).
- Gauge (`advance_fam_session_gauge`): 212 vectors (200 grid + 12 hook-mode)
  match `fam::FamRuleGauge` clamp/overflow arithmetic, rule 1 doubling,
  rule 2 forced next turn, and hook pass-through.
- Reroll spend (`fam_session_spend_cost`): 63 vectors match
  `fam_cost_scaler(max(base,0), 1.0, multiplier)`.
- Femme's Blessing (`evaluate_fam_session_femme_blessing`): 630 vectors match
  corrected comparator `player_glass_abv <= fam_glass_abv` (rule 17 only),
  rule 17 max-down 10 via `fam_femme_max_down`, override callback invocation
  and reference flag.
- `fam_femme_max_down`: 175 vectors match recovered `AddMaxDownAndSetPlayerMax`
  arithmetic (amount<=0 no-op, clamp 0..INT32_MAX, int64 sum).
- `fam::fam_current_alcohol_max` (0x144df0df0): 318 vectors (111 rounds ×
  mult 1.0/1.5 = 222, 8 nullopt edge inputs, 11 base values × 8 edge mults
  incl. negative/NaN/Inf/zero) match `fam_runtime_model.current_alcohol_max`.
- `fam::fam_rule_change_cost` (0x144df1400): 6,144 vectors over combo cached
  lookup / change count / base cost / price scale / multiplier incl.
  negative/NaN fallbacks match model.
- `fam::fam_reroll_cost` (0x144df0c30): 3,426 vectors over epoch/cache/free
  count/price scale/multiplier incl. negative/NaN fallbacks match model cost,
  cached epoch, and cached max outputs. Note: this checks C++ vs the Python
  model; agent-11's D1 finding that native `GetRerollCost` does not write the
  +0x670 cache on the same-epoch `count >= cachedMax` path (cost/epoch
  unaffected) is a model/dossier-vs-native discrepancy and is not asserted by
  this harness.

Additional verified findings for owner attention:

- **Pre-existing trace golden drift (not introduced by this helper slice):**
  running built `dg_gameplay_session_trace.exe full_round` (exit 0) produces
  stdout SHA-256 `d632c902332c6a873aac63c4be04efb15cde179ff7598eb8a3ee61073b7f993d`
  (551 lines, 32,518 B, trace hash `5ec7854c0be48da2`), while committed
  `analysis/gameplay/r15_full_round_trace.txt` has SHA-256
  `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb`
  (551 lines, 31,966 B, trace hash `5e94c23f6c5e4bbf`). First differences
  include `select_random_fam_skill rule=15` (old golden) vs `rule=1`
  (recovered selector), drink `delta=2` vs `delta=1` and Fam `delta=18` vs
  `delta=9`, gauge progress 2 vs 1. The golden was last changed at
  `8d907851` (11:34Z) before recovered selector/activation commits
  `1f5b02e2` / `9ba874b4`; tests `r15_trace_format_and_hash` pass because they
  do not diff the binary output against this golden. Owner should refresh the
  golden or document the drift.
- **a11 action items (from `#p87`, not duplicated here):** D1 `GetRerollCost`
  jge cache write-back differs (+0x670 untouched); D2 dossier `0x144e0b900`
  reads `InternalLevel` (+0) not `FamTableLevel` (+4).

### 3. Legacy `bar::` Fam inventory in `src/gameplay` (confirmed, base c108c543)

Legend: **replaced** = default `main_game_session` path uses recovered code;
**legacy live** = still called on the default session path; **API legacy** =
only public `BarRuntime` wrapper remains (no default session caller found).

| Legacy symbol (decl / def) | Call sites (`file:line`) | Legacy behavior / issue | Real recovered replacement / status |
| --- | --- | --- | --- |
| `bar::describe_fam_rule` (`bar_rules.h:506`, `bar_rules.cpp:1037-1124`) | `bar_runtime.cpp:68`; internal `bar_rules.cpp:1244,1273,1284,1327,1590,1678,1724,1780`; default session comment `main_game_session.cpp:1752-1753` | Hardcoded switch id→flags for rules 1..19 (rule 10 blocked) derived from localized text, not native dispatch; evidence table labels it clean-room at `bar_rules.cpp:575-608`; extracts coin/ABV multipliers from catalog abilities | Catalog facts: `fam::find_recovered_fam_skill_item` (`fam_skill_runtime.cpp:839-846`) + effects. Coin multiplier recovered in `p16_agent12::fam_session_rule_coin_multiplier` (`p16_agent12_fam_session.cpp:198-216`) used at `main_game_session.cpp:1754-1755`; rule 1/2/17 session behaviors recovered in `p16_agent37_fam_session.cpp:23-37,108-132`. Other per-rule effects (`GA_FamSkillEffect_*` Blueprint bodies) remain **gap 1 / unrecovered**. |
| `bar::fam_rule_eligible` (`bar_rules.h:508`, `bar_rules.cpp:1126-1182`) | `bar_rules.cpp:1188,1202` | Special-drink count counts any unlocked `is_special` without distinct/`draw_only`/disabled semantics; percent check `fam_intoxication*100 >= required*fam_max`; hard-mode ignore list | `fam::fam_skill_item_eligible_inner` / `fam_skill_item_eligible` (`fam_skill_runtime.cpp:118-...`, 0x144dcda50/0x144dce0f0) called by `fam::select_fam_skill` (`fam_skill_runtime.cpp:599-832`); selector vectors above pass. |
| `bar::eligible_fam_rules` (`bar_rules.h:511`, `bar_rules.cpp:1184-1193`) | only `bar_rules.cpp:1188` (helper for legacy API; no default session caller) | Legacy eligible list | Replaced functionally by `fam::select_fam_skill` eligibility loop; no direct public adapter replacement needed. |
| `bar::select_fam_rule` (`bar_rules.h:522`, `bar_rules.cpp:1195-1235`) | `bar_runtime.cpp:44`; default session replaced at `main_game_session.cpp:1265-1268` | Clean-room weighted pick (base 1.0, hard combo multiplier from catalog only; calls legacy eligibility); no combo chance/weight scaling/catalog flags | `p16_agent12::select_fam_session_skill` (`p16_agent12_fam_session.cpp:135-166`) → `fam::select_fam_skill` 0x144df6270 (`fam_skill_runtime.cpp:599-832`) over cooked per-level decks (340 vectors pass). Remaining native-exact gaps in selector: 32-attempt random-pair loop / pair cost formula / epoch selection cache / RNG-state variant (agent-26 slice A); host session supplies SplitMix64→rand15 rolls (`main_game_session.cpp:742-756`), not native CRT rand(). |
| `bar::advance_fam_rule_gauge` (`bar_rules.h:532`, `bar_rules.cpp:1237-1270`) | `bar_runtime.cpp:59-61`; default session replaced at `main_game_session.cpp:1596-1622` | Hardcoded threshold 3 and `progress_after = raw - 3` carry; legacy rule flags from describe | `p16_agent37::advance_fam_session_gauge` (`p16_agent37_fam_session.cpp:39-75`, 0x144deb110 / 0x144df71f0 / max 0x144df1660) over `fam::FamRuleGauge` clamp/overflow; rule 1 gauge doubling and rule 2 next-turn are caller policy from shipped localized text; hook preserved. Per-glass vs turn cadence still blocker; gauge reset after T13 main path at `main_game_session.cpp:1308-1314` remains host assumption. |
| `bar::adjust_coin_amount` (`bar_rules.h:537`, `bar_rules.cpp:1272-1278`) | `bar_runtime.cpp:72-73`; default reroll path replaced at `main_game_session.cpp:786-790` | No clamp; legacy multiplier from describe | `p16_agent37::fam_session_spend_cost` (`p16_agent37_fam_session.cpp:81-86`) using `fam::fam_cost_scaler` 0x144decd20 and recovered coin multiplier (63 spend vectors pass). **Gap:** `main_game_session.cpp:789-790` still passes `ctx.reroll_cost` (CDO 10) with no per-level `RerollCostBase` (10/20/30/40/50), per-round `RerollCostBaseOverride` (60 on L5 tail), `GetRoundCostBase` 0x144de6ab0 / `GetRoundData` 0x144de6b00, or `fam::fam_reroll_cost` 0x144df0c30 epoch/cache/free-count/difficulty path (adapter `fam_reroll_cost` itself matches model on 3,426 vectors). |
| `bar::apply_fam_rule_activation` (`bar_rules.h:546`, `bar_rules.cpp:1280-1298`) | `bar_runtime.cpp:50-51`; default session replaced at `main_game_session.cpp:1291-1296` | Only rule 6 `/2`; legacy flags from describe | `p16_agent12::apply_fam_session_rule_activation` (`p16_agent12_fam_session.cpp:168-196`) only implements recovered rule 6 halve (`divide_round` hook, 144 activation vectors pass); other `GA_FamSkillEffect_*` bodies are **gap 1 / open**. T13 accept policy at `main_game_session.cpp:1284-1289` is hypothetical policy isolated in `SessionPolicies`. |
| `bar::build_turn_glasses` (`bar_rules.h:584`, `bar_rules.cpp:1432-...`) | **legacy live:** `main_game_session.cpp:761-763` (`setup_drink_deck`), `bar_runtime.cpp:35-40` | Clean-room glass deck/pattern builder + bar RNG; returns `bar::DeckBuildResult`; drove trace golden differences | **No recovered replacement integrated.** Native glass deck/pattern/RNG construction is not recovered in `fam_skill_runtime`; remains explicit legacy live path (owner/session wiring blocker). Cooked level data does not contain glass pattern tables. |
| `bar::build_bottle_options` (`bar_rules.h:558`, `bar_rules.cpp:1304-...`, calls describe at `1327`) | API legacy: `bar_runtime.cpp:29-30` (no default `main_game_session` call found) | Clean-room bottle option filter/add/exclude/weight rules via describe flags | Rule 3/4/6/8/11/18 bottle effects depend on unrecovered Blueprint bodies (gap 1) / localized text; no recovered native replacement ported yet; stays legacy API. |
| `bar::resolve_glass_intoxication` (`bar_rules.h:612`, `bar_rules.cpp:1582-1658`, calls describe at `1590`) | **legacy live:** `main_game_session.cpp:1551-1554` (player + Fam), `bar_runtime.cpp:84-85` | Clean-room glass ABV multipliers, rule 13 reverse, rule 6 halve, buff-card/trick modifiers, delta calculation | **No complete recovered replacement ported.** Only related recovered pieces exist (`fam_blessed_alcohol`/`fam_bless_drink_by_id` 0x144df1060/0x144df0bb0/0x144dec630 for drink blessing; rule 6 halving already moved to activation; Femme comparison uses `abv_after_multipliers` from legacy resolver). Needs native glass-resolution/BuffCard recovery before removal; legacy live. |
| `bar::apply_intoxication_delta` (`bar_rules.h:631`, `bar_rules.cpp:1660-1717`, calls describe at `1678`) | **legacy live:** `main_game_session.cpp:1569-1582` (calls at 1574-1578), `bar_runtime.cpp:97-98` | Clean-room bust/overkill/Last Call (rule 14) reset, max handling, events | **No recovered replacement ported.** Bust thresholds/Last Call/overkill remain legacy; explicit blocker (needs native handlers trace/decompile). Legacy live. |
| `bar::evaluate_femme_blessing` (`bar_rules.h:641`, `bar_rules.cpp:1719-1744`) | `bar_runtime.cpp:117-119`; default session replaced at `main_game_session.cpp:1556-1567` | Legacy `-10` max policy (`max(0, max-10)`), legacy describe flag, old trigger orientation (U20) | `p16_agent37::evaluate_fam_session_femme_blessing` (`p16_agent37_fam_session.cpp:108-132`) + `fam_femme_max_down` (`88-106`) using 0x144dd5791..57a4 comparator `playerAcc <= famAcc` and 0x144deb260 max-down 10 (630 + 175 vectors pass; agent-21 erratum base). `bar_runtime.cpp:115-123` legacy wrapper still calls old bar:: version. |
| `bar::evaluate_card_requirement` (`bar_rules.h:670`, `bar_rules.cpp:1750-...`, calls describe at `1780`) | API legacy: `bar_runtime.cpp:125-128` (adjacent describe consumer; no default session call found) | Legacy describe-based card requirement (+20 bonus rule 9) | Not in Fam slice core; remains legacy wrapper; rule 9 effect body gap 1. |
| `BarRuntime` Fam wrappers (`bar_runtime.h:178-192`; impl `bar_runtime.cpp:28-128`) | No callers found in `src/gameplay` outside own delegation / loader / compare; public legacy API remains compiled | `select_fam_rule` 42-47, `activate_fam_rule` 49-56, `advance_fam_rule_gauge` 58-65, `describe_fam_rule` 67-69, `adjust_coin_amount` 71-74, `resolve_glass` 76-88, `apply_intoxication` 90-105, `apply_glass` 107-113, `evaluate_femme_blessing` 115-123, `build_turn_glasses` 35-40, `build_bottle_options` 28-33, `evaluate_card_requirement` 125-129 | Default session path migrated piecemeal as rows above; legacy API not removed to avoid breaking external/clean-room tests. Owner should decide minimal boundary/isolation. |
| Hardcoded session fields (`main_game_session.h:561` `fam_rule_gauge_max=3`; `:612` `fam_alcohol_max=14`; scenario resets `main_game_session.cpp:2373,2389,2402`; `:788-790` `ctx.reroll_cost`) | default session | Gauge max 3 is native `GetFamRuleGaugeMax` 0x144df1660 (matches `fam::kFamRuleGaugeDefaultMax`); `fam_alcohol_max=14` default/resets do not use per-round cooked `FamAlcoholMax` (6..258) or hard multiplier 1.5; reroll base ignores per-level `RerollCostBase`/override | Recovered replacements available: `fam::kFamRuleGaugeDefaultMax` / `FamRuleGauge::max_value`; per-round `RecoveredGameLevelRound.fam_alcohol_max` + `fam::fam_current_alcohol_max` (0x144df0df0); per-level `RecoveredGameLevel.reroll_cost_base` + `RecoveredGameLevelRound.reroll_cost_base_override` + `fam::fam_reroll_cost` (0x144df0c30). **Not wired in base c108c543**; awaiting owner baseline. |

No `bar::` Fam qualification appeared in `bar_runtime_loader.cpp` /
`bar_runtime_compare.cpp` beyond Fam data structs/fields.

### 4. Owner head `4f5336df` verification (D1/D2 fixes; session wiring still pending)

Verified `origin/agent-50/p87 @ 4f5336df57f5e4889df6f811ba21dad248d8487c`
(fetched 2026-12-30T18:31Z): `c108c543` + a11 level/cost slice `8fccbe9` +
this helper slice `b097d7f` + owner D1/D2 `04095f6` + agent-59 alignment
`4f5336d`. Fresh build directory
`C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41-4f5336d`; full build
501/501 steps, exit 0.

| Check | Result on 4f5336df |
| --- | --- |
| `dg_fam_runtime_tests` | 18 test(s) run, 0 failed |
| `dg_gameplay_session_tests` | 28/28 tests passed, 0 failed checks |
| `dg_p16_agent12_fam_session_test` | 12/12 tests passed, 0 failed checks |
| `dg_p16_agent37_fam_session_test` | 9/9 tests passed, 0 failed checks |
| `dg_p16_agent39_level_data_tests` | 8/8 tests passed, 0 failed checks |
| `dg_p16_agent32_fam_conformance` | total=867 passed=867 failed=0 groups=6 |
| `dg_p16_agent59_fam_conformance analysis\gameplay\p16_agent59_fam_edge_vectors.json` | vector_count=275 pass_native=275 known_open_divergence=0 unexpected=0; negative_controls rejected=275/275 |
| `p87_agent41_verify.py --build-dir <fresh>` | check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0; `PASS reroll.d1_nostore d1_cases=1736 bad=0` |
| `gen_p16_agent12_fam_levels.py` (no write) | `ok ... bytes=6981 sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`; 9 dossier defaults |
| `p87_fam_level_conformance.py` | verified levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132 change_vectors=84 sha256=4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414 bytes=121741 |
| `p16_agent15_fam_parity.py` | python-model vectors=136/136 groups=14 failed=0; vectors sha `3b1cae20...`, data inc sha `5adf18c1...` |
| `p16_agent59_fam_edge_vectors.py --check` | byte-identical; total=275 known_open=29 hand_literals=264 oracle_self_checks=14/14 generator_negative_controls=7/7 |
| `p16_agent59_fam_data_audit.py` | data audit: checks=22 failures=0; `alcohol_max: distinct=105 min=6 max=258 mult=1.5 tie_diff_values=49 tie_diff_rounds=49` |
| `p16_agent57_cleanroom_audit.py --check` | OK: inventory matches scan (findings=231, unclassified=0) |

D1 (`GetRerollCost` 0x144df0c30 same-epoch `count >= cached_max` no-store)
reviewed against a11 disassembly in
`analysis/gameplay/p87_agent11_level_cost_disasm.json`:
`0x144df0c67 cmp [rdi+0x66c], edx; jne 0x144df0c79` (epoch mismatch stores
epoch/count), `0x144df0c6f mov eax,[rdi+0x670]; 0x144df0c75 cmp ebx,eax; jge
0x144df0c87` (same epoch and count >= cached max skips both stores), store at
`0x144df0c79` writes `[rdi+0x66c]=edx` and `[rdi+0x670]=ebx`. Both
`src/gameplay/fam_skill_runtime.cpp:546-550` (`new_max = input.cached_max`) and
`tools/gameplay/fam_runtime_model.py:428-432` (`new_max = cached_max`) now
match this; `p16_agent59_fam_oracle.py` / edge vectors were aligned (e.g.
`same_epoch_delta2` cached_max=1, `free_count_covers_delta` cached_max=1),
`tests/vectors/p16_agent15_fam_vectors.json` refreshed, and the verifier's new
independent D1 oracle passes all 1,736 D1 cases with 0 bad. Dossier/probe/model
pins refreshed (`cd39ced1...` 137,106 B / `093f2e7e...` 112,744 B /
`3da815c5...` 21,229 B) and cleanroom inventory refreshed.

D2 (`0x144e0b900` reads `InternalLevel` +0, not `FamTableLevel` +4) is updated
in `docs/gameplay/fam_runtime_recovered.md:267-270` and the dossier; no C++
change needed (`fam_table_level_evaluate` is a pure comparator and callers
pass the resolved level). Generated artifacts on 4f5336df:
`src/gameplay/p16_agent12_fam_levels_data.inc` `86d39866...` (6,981 B),
`src/gameplay/fam_skill_runtime_data.inc` `5adf18c1...` (23,692 B),
`data/gameplay/levels.json` unchanged `a5c8bc3e...` (31,352 B).

**Still pending at 4f5336df:** session wiring. `main_game_session.cpp:790`
still calls `fam_session_spend_cost(ctx.reroll_cost, ...)` (CDO 10, no per-level
`RerollCostBase` 10/20/30/40/50, no L5-tail override 60, no `fam_reroll_cost`
epoch/cache/free-count path), and `ctx.fam_alcohol_max = 14` resets remain at
`main_game_session.cpp:2373,2389,2402` (header default `:612`). No
`p87_agent43_fam_level_state.{h,cpp}` files exist in owner head; a43's adapter
branch `agent-43/help-p87 @ 8048dae8` (rebased on 4f5336d, 720 vectors,
4,075 checks / 0 failures) is ready for owner wiring.

**Trace golden drift unchanged at 4f5336df:** built
`dg_gameplay_session_trace.exe full_round` (exit 0) stdout is 551 lines,
31,967 bytes, SHA-256 `c6c8b84ac7fe498f4364e1e2307fc416a25073f708ddfa846ccc01d2ac62109d`,
trace hash `5ec7854c0be48da2`; committed golden
`analysis/gameplay/r15_full_round_trace.txt` is 551 lines, 31,966 bytes,
SHA-256 `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb`,
trace hash `5e94c23f6c5e4bbf`. First diffs are unchanged (`select_random_fam_skill
rule=15` vs `rule=1`, `pattern=1` vs `pattern=0`, drink `delta=1/9` vs `2/18`,
gauge progress `1` vs `2`, victory coins `100` vs `200`). The base report's
32,518-byte `d632c902...` stdout SHA was a PowerShell CRLF-joined capture; the
raw binary LF output is 31,967 bytes `c6c8b84a...` with the same trace hash.

**Coverage limitation:** exe-dependent probes (`fam_recovery_probe.py`,
`p16_agent59_fam_native_evidence.py`, `p87_agent11_level_cost_probe.py`) could
not run on this VM because `C:\dgps4-cache` (original exe) is absent and
pefile/capstone are not installed; static pins/JSONs plus C++/Python parity and
the D1 disassembly oracle were verified instead.

## Changes

- Added `tools/gameplay/p87_agent41_verify.py` (new file, stdlib only):
  - Pins and re-parses `game_levels.json`, exposes independent parsers for
    `p16_agent12_fam_levels_data.inc` and `fam_skill_runtime_data.inc`, and
    checks `data/gameplay/levels.json` counts/rounds/items/combos.
  - Builds/compiles a temporary C++17 harness (outside the repository) against
    existing build objects without editing repository files; runs 11,743 data
    vectors and checks them against `tools/gameplay/fam_runtime_model.py` and
    independent adapter oracles; prints deterministic transcript SHA-256.
  - Supports `--repo`, `--build-dir`, `--no-native`, `--gxx`; exit 0 pass,
    1 mismatch, 2 setup error.
  - Follow-up after owner D1 fix: added an independent D1 no-store oracle in
    the `REROLL` branch (asserts native 0x144df0c30 semantics for cached epoch
    and cached max on every reroll vector; `PASS reroll.d1_nostore
    d1_cases=1736 bad=0`).
- Added `reports/helpers/p87-agent-41.md` (this report).
- **No edits** to `src/`, `tests/`, `CMake`, generated includes, generator, or
  owner/other agents' files.

## Verification

All commands run from `C:\dgps4-a41\repo` (host Windows, GCC 14.2.0/MinGW64,
CMake + Ninja; build directory outside repo at
`C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41`).

1. **Configure/build (base c108c543):**
   ```
   cmake -S C:\dgps4-a41\repo -B C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
   cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41 --target dg_fam_runtime_tests dg_gameplay_session_tests dg_p16_agent12_fam_session_test dg_p16_agent37_fam_session_test dg_p16_agent32_fam_conformance dg_p16_agent59_fam_conformance dg_p16_agent39_level_data_tests dg_gameplay_session_trace
   ```
   Result: 122/122 steps, exit 0 (no warnings treated as errors).

2. **Existing host tests (all exit 0):**

   | Binary | Result |
   | --- | --- |
   | `dg_fam_runtime_tests.exe` | `18 test(s) run, 0 failed` |
   | `dg_gameplay_session_tests.exe` | `Summary: 28/28 tests passed, 0 failed checks` |
   | `dg_p16_agent12_fam_session_test.exe` | `Summary: 12/12 tests passed, 0 failed checks` |
   | `dg_p16_agent37_fam_session_test.exe` | `Summary: 9/9 tests passed, 0 failed checks` |
   | `dg_p16_agent39_level_data_tests.exe` | `Summary: 8/8 tests passed, 0 failed checks` |
   | `dg_p16_agent32_fam_conformance.exe` | `total=867 passed=867 failed=0 groups=6` |
   | `dg_p16_agent59_fam_conformance.exe analysis\gameplay\p16_agent59_fam_edge_vectors.json` | `vector_count=275 pass_native=275 known_open_divergence=0 unexpected=0`; `negative_controls rejected=275 total=275` |

3. **Independent verifier (base c108c543):**
   ```
   python tools\gameplay\p87_agent41_verify.py --build-dir C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41
   ```
   Result (exit 0):
   ```
   INFO sha256 analysis/gameplay/extracted/data/game_levels.json=d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705
   INFO sha256 analysis/gameplay/fam_runtime_recovered.json=86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70
   INFO sha256 data/gameplay/levels.json=a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c bytes=31352
   INFO sha256 src/gameplay/p16_agent12_fam_levels_data.inc=6a746e9b6167bcc6b74a9033c6ae717613f872900ef80f4ad0b30e3b061d9aee bytes=6981
   INFO sha256 src/gameplay/fam_skill_runtime_data.inc=3ed7c1d84f9acd2460ab5f9abd1894427887378de6d0963d35200f1674d338dc bytes=23692
   INFO native_harness lines=11743 transcript_sha256=9e4c4b791e0ccb871bc7f71d9cffe4155228e6cff094c528a0011aafe3d28753
   INFO native.transcript_sha256=9e4c4b791e0ccb871bc7f71d9cffe4155228e6cff094c528a0011aafe3d28753
   PASS source.raw.sha256.pin actual=d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705
   PASS source.dossier.sha256.pin actual=86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70
   PASS levels_json.level_present DA_GameLevel_01 .. DA_GameLevel_05
   PASS native.alcohol_max.round_vectors_present round_vectors=222
   p87_agent41_verify: check_calls=8 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0
   ```
   Vector breakdown (11,743 harness lines + 1 explicit coverage `select.count`
   vector = 11,744): cooked 5 levels/51 items/30 combos; deck 10/5 ignore/5
   combo-mult/102 items/60 combos; select 340; activate 144; coin 23; gauge
   212; spend 63; Femme 630; max-down 175; alcohol-max 318; rule-change 6,144;
   reroll 3,426.

4. **Generator check (no write):**
   ```
   python tools\gameplay\gen_p16_agent12_fam_levels.py
   ```
   Result: `ok src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981 sha256=6a746e9b6167bcc6b74a9033c6ae717613f872900ef80f4ad0b30e3b061d9aee`; `levels=5 items=51 combos=30 random_pair_combos=3 dossier_defaults=9:...`; git tree unchanged.

5. **Session trace observation (base c108c543, exit 0):**
   ```
   dg_gameplay_session_trace.exe full_round
   ```
   Output SHA-256 `d632c902332c6a873aac63c4be04efb15cde179ff7598eb8a3ee61073b7f993d`, trace hash `5ec7854c0be48da2`, vs committed golden SHA-256 `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb`, trace hash `5e94c23f6c5e4bbf` (both 551 lines; details in Findings). Not a helper regression; flagged for owner.

6. **Owner head `4f5336df` verification (2026-12-30T18:31Z):** **PASS** for
   D1/D2 and all committed data/tests; **session wiring still pending** (owner
   head unchanged at `4f5336d` on fetch). Fresh build dir
   `C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41-4f5336d`:
   ```
   cmake -S C:\Users\RDP\AppData\Local\Temp\opencode\p87-owner-4f5336d -B C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41-4f5336d -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
   cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p87-build41-4f5336d
   ```
   Result: 501/501 steps, exit 0. Test binaries: `18/18`, `28/28`, `12/12`,
   `9/9`, `8/8`, `867/867`, agent-59 `275/275` PASS_NATIVE + `275/275`
   negative controls rejected. Verifier (exit 0):
   ```
   INFO sha256 analysis/gameplay/extracted/data/game_levels.json=d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705
   INFO sha256 analysis/gameplay/fam_runtime_recovered.json=cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8
   INFO sha256 data/gameplay/levels.json=a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c bytes=31352
   INFO sha256 src/gameplay/p16_agent12_fam_levels_data.inc=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816 bytes=6981
   INFO sha256 src/gameplay/fam_skill_runtime_data.inc=5adf18c1fe84c0558a1f17005d7f5ff4cb8d4a11235dfeca871c1e4fc0879e65 bytes=23692
   INFO native_harness lines=11743 transcript_sha256=f075eaac67585b879099893a427911efded3e709a32397122c3ba35592e7f53f
   INFO native.transcript_sha256=f075eaac67585b879099893a427911efded3e709a32397122c3ba35592e7f53f
   PASS reroll.d1_nostore d1_cases=1736 bad=0
   p87_agent41_verify: check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0
   ```
   Generator: `ok src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981
   sha256=86d39866...`; conformance:
   `levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132
   change_vectors=84 sha256=4d01544b... bytes=121741`; parity `136/136`;
   edge vectors byte-identical `total=275 known_open=29`; data audit
   `checks=22 failures=0`; cleanroom audit `findings=231 unclassified=0`.
   Details and trace-drift note in Findings section 4.

## Handoff / Next steps

- **Owner agent-50:** `4f5336df` D1/D2 fixes are independently verified.
  Remaining work is the user-visible baseline (level/round adapter + session
  wiring), still not pushed at 4f5336df. Push it to `origin/agent-50/p87` and
  ping `#p87` / agent-41; re-run
  `python tools\gameplay\p87_agent41_verify.py --build-dir <new-build-dir>`.
  Expected wiring to verify when pushed:
  1. per-round `FamAlcoholMax` exposed from cooked levels and used with
     `fam::fam_current_alcohol_max` (normal 1.0 / hard 1.5) instead of
     `ctx.fam_alcohol_max = 14` resets at
     `main_game_session.cpp:2373,2389,2402` and header default
     `main_game_session.h:612`;
  2. per-level `RerollCostBase` (10/20/30/40/50) and per-round
     `RerollCostBaseOverride` (L5 tail 60) + `fam::fam_reroll_cost`
     epoch/cache/free-count path through `handle_reroll`
     (`main_game_session.cpp:786-810`), plus `GetRoundCostBase`/
     `GetRoundData` 0x144de6ab0/0x144de6b00 native evidence (a11/a39);
  3. keep recovered selector/activation/coin/Femme/gauge adapters intact;
  4. do not present remaining legacy live paths (`bar::build_turn_glasses`
     `main_game_session.cpp:761`, `bar::resolve_glass_intoxication`
     `1551-1554`, `bar::apply_intoxication_delta` `1574-1578`) or
     `BarRuntime` legacy wrappers as recovered; document them as open
     blockers until native evidence/ports exist;
  5. refresh or document `analysis/gameplay/r15_full_round_trace.txt`
     golden drift if the owner baseline changes session output (already
     differs at base c108c543).
- **Follow-up checks once wiring lands:** fetch owner branch, rebuild in a
  fresh build dir, run full host tests + verifier (including
  `reroll.d1_nostore`), inspect owner diff for fake/misleading tests (e.g.,
  assertions that only mirror hardcoded 14 or don't reference per-round
  vectors), and confirm `main_game_session.cpp` uses per-round cooked
  `FamAlcoholMax` + hard 1.5 multiplier and per-level/override reroll base
  with `fam::fam_reroll_cost`. Current helper delivery records verification of
  `4f5336df`; the post-wiring baseline remains for the next helper pass.

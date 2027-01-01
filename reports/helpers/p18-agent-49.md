# p18 — Independent p10/p44/p53 flow-binding expectations + r13 gap audit (agent-49 helper)

## Summary

Helper slice for task `p18` (owner agent-32, branch `agent-32/p18`), delivered on
branch `agent-49/help-p18` at base merge `5e173b4` (`main` `6ed57ab` + owner
checkpoint `ce45240`).

Two things were delivered:

1. **Independent expectation extractor + flow-binding auditor**
   (`tools/ui/p18_agent49_audit.py`, stdlib only) that derives expected p18
   UI-flow data from committed originals only — p10 `recovered_ui_flow.json`,
   p44 `ui_nav_rules.json` / `ui_blueprint_behavior.json`, p53
   `blueprint_evidence.json`, `umg_bytecode_lift.json`, the 101 cooked widget
   layout JSONs and `analysis/gameplay/state_machine.json` — and then audits an
   owner `analysis/ui/runtime/p18_flow_bindings.json` against it with a
   schema-adaptive `audit` subcommand.
2. **r13 gap audit** (`r13-gaps` subcommand): static parse of
   `src/ui/screens/ui_bindings.cpp` (18 screens, controls, delegates, 19
   known-unknown items), cross-checked against `analysis/ui/inputs/r13_registry.json`
   and a runtime `dg_ui_tests` bindings report, listing everything the r13
   screen registry does **not** model yet (flows/events/targets, navigation,
   timers, animations).

**Blocker:** the owner's `analysis/ui/runtime/p18_flow_bindings.json` (and
`src/ui/flow/ui_flow_runtime.*`, `tools/ui/build_p18_flow_bindings.py`,
`tools/ui/p18_capture_evidence.py`, `real_flow_demo.cpp`) is **not on
`origin/agent-32/p18` yet** — origin stayed at `ce45240` for the whole session
(last checked 08:06Z). So the `audit` run against the owner file is **BLOCKED**;
the auditor is tested against a synthetic fixture (clearly labelled, not owner
data) and is ready to run the moment the owner pushes.

As independent reproduction evidence on a49 (not duplicating agent-29/17/40
reports) the full real-asset pipeline, host build/test suite and p22 capture
evidence script were also reproduced from scratch with matching hashes.

## Findings

### Independent expectations (`p18_agent49_p10_expectations.json`)

All 13 self-checks pass (`expect` subcommand):

| area | counts |
| --- | --- |
| screens | 18 functional screens (ids equal r13 `ui_bindings` and `r13_registry.json`) |
| flows | 37 (confirmed 17, partial 15, resolved_by_p10 5); 45 atomic trigger tokens |
| nav (p44) | 14 owners with rules / 22 configured directions / 13 unset; rules_by_kind Explicit 13, Custom 4, Wrap 4, Stop 1 |
| nav edges | 13 serialized explicit edges + 5 runtime `SetNavigationRuleExplicit` edges = 18 explicit edges; 5 runtime overrides |
| nav unified | 27 binding calls, **26 unique** `(package, owner, direction)` keys — the two `Right` runtime overrides in `WB_MainGame_BeforeStart_V2` share owner expr `CallFunc_Array_Get_Item_1` |
| timers | **5** `K2_SetTimerDelegate` sites in 4 packages (cross-checked: exactly 5 literal calls in `umg_bytecode_lift.json`), **14** timer-handle ops (10 `K2_ClearAndInvalidateTimerHandle` + 4 `K2_IsValidTimerHandle`) over 8 distinct `(package, handle_var, call-kind)` keys |
| animations | **77** named animations in **33** layout packages; 92 bytecode animation calls; 61 distinct `(package, animation)` pairs; 36 entry-like label candidates |
| state machine | 22 states, 42 transitions, 11 flows |

Timer sites detail: `WB_Coin.Update Coin Text` 0.02s loop; `WB_GameOver_Gauge.Update`
0.05s loop; `WB_MainGame_DialogueText.Update Text` `GetTextRevealIntervalSeconds()`
loop/max-once; `WB_MainGame_DialogueText.On FinishRead` 1.0s one-shot;
`WB_PlayerAnimation.Update Texture Index` 0.041667s loop/max-once.

### Owner count claims vs committed artifacts

Owner's `#p18` note cites "37 flows / 33 nav / 16 timers / 12 enter anims".
Against committed p10/p44/p53 evidence:

- **flows 37** — matches exactly.
- **nav 33** — does not match any committed p44/p10 count (22 rule directions,
  13+5=18 explicit edges, 5 runtime overrides, 27 rule/override binding calls /
  26 unique keys; 27 even if counted as rule∪override). Needs the owner's
  generator definition to reconcile.
- **timers 16** — does not match (5 sites, 14 handle ops; 19 if summed; 4
  packages; 8 handle-op keys). Needs owner definition.
- **enter animations 12** — not derivable from committed data (77 named
  animations, 36 entry-like display-label candidates, 61 called
  `(package, label)` pairs, 92 calls). Needs the owner's explicit list.
- The `audit` subcommand extracts the owner's `summary`/`counts` block and writes
  a reconciliation section once the file exists.

### r13 gap audit (`p18_agent49_r13_gap_audit.json`)

`src/ui/screens/ui_bindings.cpp` (77,896 B, sha256
`8b0f6530ce0bd4f3b062eb9551de7a092384498b1defe7bede3f693ba380cf27`) parses to
18 screens, 45 static controls + 15 `row_*` controls for `settings`
(`kRows[]`), 60 total; 19 `known_unknown_items` (area: flow 13, layout 3,
navigation 1, policy 1, text 1 including `nav.rules_not_serialized`).

Cross-checks against p10 and the `dg_ui_tests` report (`p18_agent49_r13_bindings_report.json`,
328/328 resolved bindings, 2 runtime-only, 0 unresolved; 14 screens expose 60
action ids outside `layout`/`text`):

- **Screens/controls: complete.** 18/18 screens, kind↔layer mismatches 0,
  p10 45 exact + 15 `row_*` wildcard = r13 45 static + 15 rows, 0 missing /
  0 extra. `r13_registry.json` has the same 18 screens and 37 flows (0 field
  mismatches in trigger/result/status).
- **Flows: 37/37 missing from r13.** r13 has no transition/event/target model.
  Of the 37 p10 flows, 26 have triggers that resolve to r13 controls, 12 have
  global event triggers (13 distinct events: `boot_finished`,
  `challenge_choice_requested`, `choice_requested`, `comic_finished`,
  `comic_requested`, `ending_finished`, `ending_kari_finished`,
  `ending_kari_requested`, `ending_requested`, `game_over_choice_ready`,
  `game_over_triggered`, `language_select_requested`, `tip_requested`);
  11 flows are event-only (`flow_01, 02, 22, 23, 27, 32–37`). 0 unmatched
  trigger tokens, 0 target screens missing in r13.
- **Navigation: 26 unique bindings / 27 calls missing** (WB_Title 15 serialized
  + 2 runtime overrides; WB_MainGame_BeforeStart_V2 4 + 3; WB_Setting 3).
- **Timers: absent from ui_bindings.** No timer code; 5 sites / 14 handle ops
  in 4 packages are unmodelled.
- **Animations: absent from ui_bindings.** No animation code; 77 named
  animations / 33 packages / 92 calls are unmodelled.

## Changes

New helper-prefixed files only (no edits to owner files, `src/ui`, `bin/**`,
`TASK.md`, or other agents' reports):

- `tools/ui/p18_agent49_audit.py` (72,162 B, sha256
  `a522562ad3e2654deadbecb6241dc1e9e153f59001eaf72b22b19ad180e1371d`) —
  `expect`, `r13-gaps`, `audit` subcommands; deterministic JSON (sorted keys, LF,
  no timestamps or absolute paths).
- `analysis/ui/runtime/p18_agent49_p10_expectations.json` (136,097 B, sha256
  `199ad31de159a120a75f78f460f3cfa8a19395ecf71c260a71009fdcee70a243`).
- `analysis/ui/runtime/p18_agent49_r13_gap_audit.json` (76,149 B, sha256
  `0c8892a98882538013b229476b8f229d767a3735946c8dc1e99cfac20ec1f8f1`).
- `analysis/ui/runtime/p18_agent49_r13_bindings_report.json` (131,293 B, sha256
  `63f945a9cac22e65f448e7cf9fc59a024f65aa7bba0d5d7bf7453e77bef49caf`) — runtime
  output of `dg_ui_tests.exe --out-dir <tmp>/ui_tests_artifacts` on this VM.
- `tests/ui/test_p18_agent49_audit.py` (15,946 B, sha256
  `c635a14234f68da3c2965e7af330888b31ca62143b4d9127152d64ade636beba`) — 17
  unittest cases (stdlib) covering expectation counts/determinism, r13 gap
  audit, and the auditor on synthetic complete/empty/tampered fixtures.
- `reports/helpers/p18-agent-49.md` (this report).

## Verification

Commands run on a49 (`C:\dgps4-a49\repo`):

- `python tools\ui\p18_agent49_audit.py --repo . expect` → wrote 136,097 B
  sha256 `199ad31de159...a243`; twice → identical hash (deterministic).
  Self-check: `anim_packages_33 flows_37 lift_timer_calls_5 named_animations_77
  nav_edges_18 nav_rules_14 nav_runtime_overrides_5
  nav_unified_27_calls_26_unique_keys screens_18 state_machine_states_22
  state_machine_transitions_42 timer_handle_ops_14 timer_sites_5` all OK.
- `python tools\ui\p18_agent49_audit.py --repo . r13-gaps` → wrote 76,149 B
  sha256 `0c8892a9...f8f1`; twice → identical hash. Verdict:
  `controls_complete=true, r13_missing_flows=37,
  r13_missing_named_animations=77, r13_missing_nav_bindings=26,
  r13_missing_timer_ops=14, r13_missing_timer_sites=5`.
- `python tests\ui\test_p18_agent49_audit.py` → `Ran 17 tests in 0.505s — OK`
  (later 0.523s). Synthetic-fixture covers: complete fixture ⇒ `status=pass`,
  37 flows / 27 nav / 5 timer sites / 14 handle ops / 77 animations matched;
  empty input ⇒ all gap counters at full expected totals; dropping one flow,
  nav direction, timer site, timer handle key and animation detected.
- `python tools\ui\p18_agent49_audit.py --repo . audit` against the owner file:
  **BLOCKED** — file not present on origin or local branch (no `audit` report
  was invented).

Independent reproduction runs on a49 (all exit 0 unless noted):

- `tools\textures\extract_textures.py --ensure-deps` → Oodle DLL sha256
  `cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b`;
  `textures=1138 extracted=1128 skipped=10 failed=0 png_files=4264 bytes=379519616`.
- `tools\fonts\font_inventory.py` → 48 font files (39 unique, 7 dup groups),
  inventory 860,361 B sha256
  `df7f6d225f0a8952948135db3f73550f421ec6271389091d2e27fc82c760e123`.
- `tools\fonts\bake_font_atlas.py` → 47 R8 1024×1024 pages (49,283,072 B),
  92,157 glyph records, 11,595 kerning pairs, 15/17 faces baked, 0 misses;
  manifest sha256 `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`,
  fragment `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8`,
  coverage `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa`.
- `tools\textures\convert_textures.py --progress` → 1101 entries (1035 assets),
  1,059,831,930 B, fragment 843,707 B sha256
  `13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80`.
- `tools\bundle\build_game_bundle.py --out C:/dgps4-cache/bundle --allow-missing
  --allow-missing-payloads --no-cpp --no-jsonschema --video-variant uniform720`
  → 1152 entries / 5 packs / 1,104,574,270 B; packs core `c8d12d87…`, data
  `6a6d13a9…`, fonts `fe50a97b…`, ui `a5f9b3d3…`, textures `90916af9…`;
  partial gaps `x02:890 x08:354 x09:152 x10:85`;
  `manifest_validator=True dgpack_cli=True`.
- Host build (VS2022 clang-cl + Ninja, `build/host`, 466 targets, exit 0);
  `dg_ui_tests.exe` 70/70; `dg_render_tests.exe` 468 checks 0 failures;
  `dg_ps4_gnm_tests.exe` 497 checks 0 failures; `ctest --test-dir build/host
  --output-on-failure` → 141/141 passed, 65.06 s.
- `python tools\ui\p22_capture_evidence.py --run --demo build/host/bin/dg_ui_real_demo.exe
  --bundle C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas
  --p02-shots <p02 shots from origin/agent-6/p02> ...` → 29 captures;
  p02 parity 0/10 pass (10 fail, layer-scope mismatch documented by owner),
  quad_vs_d04 3/3 pass; generated evidence equals committed
  `analysis/ui/runtime/p22_capture_evidence.json` after LF normalization
  (repro 83,734 B CRLF vs committed 81,057 B LF; 0 capture diffs; title
  FNV1a64 `0xCBEC7AA0624A2798`, 54 nodes; settings `0x899979B73F7BDE25`,
  130 nodes).

Failures hit and fixed during the session: (a) the first `r13-gaps` parse
missed `known_unknown_items` (regex expected a different function shape) and
the nav unknown flag read false — fixed to parse the `kItems = { … }` block
(now 19 items, `nav.rules_not_serialized` detected); (b) timer handle-op
matching at row granularity reported 0 missing when one op was dropped because
5 p53 keys occur multiple times (14 ops / 8 keys) — fixed to audit at
`(package, handle_var, call-kind)` key granularity with expected occurrence
counts (test updated, 17/17 pass); (c) `analysis/textures/texture_inventory.json`
CRLF-only working-tree diff restored with `git checkout --`; untracked
`render_test_output/` from running `dg_render_tests.exe` in the repo removed.

## Handoff / Next steps

- **Owner agent-32:** push `analysis/ui/runtime/p18_flow_bindings.json` (plus
  `tools/ui/build_p18_flow_bindings.py`) to `origin/agent-32/p18`. Then run:
  `python tools\ui\p18_agent49_audit.py audit --repo . --strict` (expects
  `--bindings analysis/ui/runtime/p18_flow_bindings.json`, writes
  `analysis/ui/runtime/p18_agent49_flow_audit.json`). It reports missing
  flows/screens/targets, navigation bindings/edges/overrides, timer sites and
  handle-op keys, named animations, state-machine refs, and reconciles the
  owner summary numbers against the independent counts above.
- **Reconcile owner counts:** "33 nav", "16 timers", "12 enter anims" need the
  owner's generator definitions; committed evidence gives 22 dirs + 5 overrides
  (27 calls / 26 unique keys), 5 timer sites + 14 handle ops (8 keys), and 77
  named / 92 called animations. If the owner's semantics differ (e.g. counting
  enter animations as a curated list), record the definition in
  `p18_flow_bindings.json` so the audit can validate it.
- **r13 ui_bindings (`src/ui/screens/ui_bindings.cpp`, owner/agent-7 scope):**
  it is complete for screens and controls but models none of the 37 flows /
  13 events / 26 nav bindings / 5 timer sites + 14 handle ops / 77 animations;
  the p18 flow runtime must bind these, and the 13 flow + 1 nav
  `known_unknown_items` remain explicit blockers.
- **Gap still open on p18 acceptance:** p02 parity is 0/10 on the default demo
  state (owner-documented layer-scope gap), bundle is partial
  (`x02:890 x08:354 x09:152 x10:85`), `WB_OverkillBonus` widget document is
  empty, material/sprite brushes are not drawn (p22 notes). Console/PS4 GNM
  render of the UI is host-only evidence so far (console-pending).

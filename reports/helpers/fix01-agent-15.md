# fix01 — Boot flow startup sequence, first frame and input mapping parity (P01-E) — helper agent-15

## Summary

Independent HELPER verification of owner agent-14's final `fix01` branch
(`origin/agent-14/fix01` = `651a2ef2cb7f81343d75b34b5922c22a4a316e02`, base `70876dee`)
against the original game cache `C:\dgps4-cache\original`. No original game files were
committed or copied into the repository.

Owner final was healthy on its main axes: a fresh MinGW g++ 14.2.0 / Ninja Release build
from `651a2ef2` passed **198/198 ctest tests**, and the boot-flow scenario/CLI metrics were
reproduced live. However, three real residual defects were reproduced on `651a2ef2` and fixed
on helper branch `agent-15/help-fix01` (fix commit `77dd723fb821b146bebc8029eb06d3f475b2f048`):

1. **p11 standalone replay test was broken on owner final**: it failed at check 18 because
   `analysis/gameplay/input_recovered.json`, the test constants and its docs still pinned the
   pre-fix `input_map.json` / `replay_version.json` hashes and the old 69-frame / 109-event
   golden scenario, while the actual committed golden is the regenerated 132-frame / 116-event
   fresh-profile flow (`trace_hash c98739e8...`).
2. **p46 revision dossier verifier was broken on owner final**: `passed=1085 failed=19
   skipped=3 total=1107` (exit 1). All 19 failures were stale config/golden provenance in
   `analysis/rev/input_vectors.json`, `analysis/rev/input_functions.json` and
   `tools/rev/verify_input_dossier.py`; the independent encoder/decoder comparisons themselves
   matched the new golden, and the pause vector (`p46_pause_frames`) still passed unchanged.
3. **Runtime Legal Notice localization bug (unmerged agent-40 fix)**: selecting `ja` at
   LanguageSelect left the b18 WB_Boot notice heading/body in English on the runtime path
   because `BootFlow` seeds `notice_text` once from the initial language. The agent-40
   regression test failed on owner final (`26/27 tests passed, 2 failed checks`,
   `test_runtime_app.cpp:1344/1346`) and passed after porting agent-40's
   `run_runtime_session` phase-callback re-localization (`27/27, 0 failed checks`). Only
   agent-40's code/test hunks (`4e6ecb9f`) were ported; owner `d66e2f7e` already contained the
   doc updates, so agent-40's doc hunks were deliberately not applied.

After the helper fix commit, the committed tree passes: full **ctest 198/198**; p11
**PASS 368 checks**; p46 verifier **1104 passed / 0 failed / 3 skipped / 1107 total**;
`test_compile_config_data.py` **33/33 OK** plus compiled-config `--check` OK; standalone replay
ctest **5/5**; and the original-derived agent-46 before/after verifier **34/34 PASS, 0
MISMATCH, 0 regressions** on git head `77dd723fb821`.

Real MP4 logo playback (M8 / `fix09`), PS4 console GNM timing/crash closure (M9, no console
hardware), PS4 `RuntimeEngine` boot-slice wiring, the cross-task logo-language selection
mismatch (`fix09` helper branch `agent-22/help-fix09` @ `70faaa3a`), and a stale
`docs/replay_format.md` CLI paragraph remain open and are listed truthfully below; none was
faked.

## Findings

### F1 — p11 replay provenance/test stale on owner final (reproduced, fixed)

On `651a2ef2`:

```
python -X utf8 tests/gameplay/test_input_replay_recovered.py --cli <standalone dg_replay.exe>
FAIL after 18 checks: input_recovered input_map sha256: expected
'c399a85268b35524cbbbf4268b22d1b4c5035d0c4acea38a98ee7d50ba56912d', got
'7325183073d51c4aff0d45801d813f870d674fa25d15689745eb897036f18f3b'
exit=1
```

Actual committed inputs: `data/config/input_map.json` 255568 B sha256 `c399a852...`;
`data/config/replay_version.json` 13497 B sha256 `be53a562...`. The test's hardcoded golden
hash `daa94841...`, counts (`keyboard 40 / logical 64`), frame/event/tick/transition/render
counters and the analysis JSON golden metadata were all still the old 69-frame scenario.
Live CLI on owner final produced `boot_flow.replay.json` 26256 B sha256 `3ef4eb14...`
(132 frames, 116 events: keyboard 43, gamepad 3, action_set 2, logical 68, core_event 0;
paused=2; ticks=695, events_dispatched=21, transitions=8, renders=125, quit=1, stack_empty=1,
trace hash `c98739e8...`), and the binary golden 5427 B sha256 `707dae5a...`; manifest 1200 B
sha256 `5fd9db83...`.

### F2 — p46 input dossier verifier stale on owner final (reproduced, fixed)

On `651a2ef2`, `python -X utf8 tools/rev/verify_input_dossier.py --cli <dg_replay.exe>` exited
1 with `checks: passed=1085 failed=19 skipped=3 total=1107`. The 19 failures were only stale
expected hashes/sizes/counts (repo inputs for input_map, replay_version, boot_flow golden,
manifest; golden JSON/binary bytes/sha; 69→132 frames; 109→116 events; 40→43 keyboard /
64→68 logical; vectors golden metrics and CLI stdout lines). The live CLI's new counters and
hash already matched the regenerated goldens; pause-vector checks passed both before and
after.

### F3 — Runtime Legal Notice not localized after LanguageSelect (reproduced, fixed)

On owner final, adding only agent-40's regression test (on the owner worktree) gave:

```
FAIL test_runtime_app.cpp:1344: notice_line.find("A Request from Hell's Bar") == npos
FAIL test_runtime_app.cpp:1346: notice_line.find(ja_heading) != npos
[ FAIL ] runtime_notice_text_follows_selected_language (2 failed checks)
Summary: 26/27 tests passed, 2 failed checks   (exit 1)
```

After applying agent-40's `src/runtime/runtime_app.cpp` hunk: `[ OK ]
runtime_notice_text_follows_selected_language`, `Summary: 27/27 tests passed, 0 failed
checks`, exit 0. The fix re-syncs the localization language and re-resolves the b18 WB_Boot
notice heading/body on phase transitions (including `BootPhase::Notice`) through
`callbacks.on_phase_entered`.

### F4 — Independent verification that passed on owner final

`ctest --test-dir build_owner -j 8 --output-on-failure` → 198/198 tests passed (23.18 s).
Standalone `tests/replay` project built and passed 5/5 ctest. `dev`/`gen` tooling ran from the
owner worktree. Original exe observed directly:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151393064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

### F5 — Residual mismatches confirmed/noted but not fixed here

- **M8 (fix09)**: real decoded logo MP4 presentation is still absent; host logo is metadata
  duration only. Owner report and helper re-check agree it is PENDING `fix09`.
- **M9 (PS4 console)**: PS4 GNM first-frame timing, boot wall time and the gofile crash
  closure are BLOCKED without PS4 hardware; no console PASS is claimed.
- **Cross-task logo selection mismatch**: `src/gameplay/boot_sequence.cpp:132-143`
  `logo_variant_for_language()` still exact-matches only `ja` / `zh-Hans` (so `ja-JP`,
  `zh-CN`, `zh-SG`, `zh-Hans-CN` fall to EN), while original
  `BCS_BootNoticeWidget::GetLocalizedLogoMovie` at exe `0x144e488c0` does case-insensitive
  StartsWith `ja` → JP, StartsWith `zh-Hans` → SC, exact ci `zh-CN`/`zh-SG` → SC, else EN
  (evidence from agent-22/58 exe analysis and original cache). This is being handled by the
  `fix09` helper branch `origin/agent-22/help-fix09` @ `70faaa3a4a32` (with tests and
  regenerated config provenance); not duplicated on this branch.
- **PS4 `RuntimeEngine` boot wiring**: `src/ps4_app/runtime_engine.h:159` still defaults
  `skip_splash = true`, and `run_boot_to_title()` (`src/ps4_app/runtime_engine.cpp:646-662`)
  calls `run_boot_slice` with `fresh=false`, `use_persistence_save=false`. The PS4 entry path
  is therefore not yet proven to exercise the owner's fresh-profile user-gated boot order and
  splash timeout; needs PS4 squad/console verification (not claimed).
- **`docs/replay_format.md:344-346`** still describes the old 69-frame / 109-event CLI
  `boot_flow` scenario. It was left untouched because that file is a source hashed into the
  compiled config provenance (`data/config/replay_version.json`, `data/config/index.json`,
  `analysis/config/config_fragment.json`) and changing it cascades into another config
  regeneration/re-pin cycle; see next step.
- **Owner handoff items not in helper scope**: p89 report old trace hashes (`reports/tasks/p89.md`
  lines 165/186/187), par01 re-run against merged fix01, host first-frame visual fidelity R5
  (Language Select software frame luma 4.688 vs original captured UI background ~7-8), M10
  package provenance still open, and `analysis/bundle/bundle_v2_plan.json` /
  `docs/assets/bundle_v2_plan.md` stale input_map/replay_version hashes (packaging scope).

## Changes

Commit `77dd723fb821b146bebc8029eb06d3f475b2f048` on `agent-15/help-fix01` (11 files,
+228/−101):

- `src/runtime/runtime_app.cpp` (+28): re-sync localization and re-resolve b18 WB_Boot notice
  heading/body on phase entry (ported agent-40 `4e6ecb9f`).
- `tests/runtime_app/test_runtime_app.cpp` (+48): `runtime_notice_text_follows_selected_language`
  regression test (ported agent-40 `4e6ecb9f`).
- `tests/assets/test_compile_config_data.py` (+22): deterministic compile-across-two-runs test
  (ported agent-40 `4e6ecb9f`).
- `tests/gameplay/test_input_replay_recovered.py`: updated golden constants/counters to
  132 frames / 116 events / 695 ticks / 21 dispatched / 8 transitions / 125 renders /
  keyboard 43 / gamepad 3 / action_set 2 / logical 68 / core_event 0 and hash `c98739e8...`;
  added input_map/replay_version byte pins and 7 golden-metadata drift checks against the
  committed golden/manifest (359 → 368 checks).
- `tools/rev/verify_input_dossier.py`: updated golden binary length 5427, binary/json/trace
  hashes, frame/event counts, event-kind counts and CLI stdout expectations.
- `analysis/gameplay/input_recovered.json`: refreshed input_map, replay_version and docs
  provenance (bytes/sha), golden block (132/116/43/68/hash), results golden hash,
  binary-roundtrip text and `test_script_checks: 368`.
- `analysis/rev/input_functions.json`: refreshed `repo_inputs` (input_map, replay_version,
  boot_flow golden, manifest) and `host_dgrp_v1.golden_vector` / `vectors.golden` metrics,
  hashes and sizes.
- `analysis/rev/input_vectors.json`: refreshed golden block (JSON 26256/`3ef4eb14...`,
  binary 5427/`707dae5a...`, 132 frames/116 events, counts, manifest hash/metrics, CLI stdout)
  and the golden validation-check line.
- `docs/gameplay/input_recovered.md`, `docs/rev/input_dossier.md`,
  `docs/replay_regression_harness.md`: updated stale hashes/counts/order and check count 368.

Not changed: owner boot-flow core logic/tests/goldens; agent-40 docs (owner `d66e2f7e` already
had the sync); historical reports (`reports/tasks/p11.md`, `p46.md`, `p89.md`,
`reports/helpers/p90-*`, etc.); `docs/replay_format.md`; `analysis/bundle*`; `board/` and
other agents' work. Evidence committed under `reports/evidence/fix01/agent15/` (text logs and
final `after_parity_report.json`).

## Verification

All commands run on Windows with MinGW g++ 14.2.0 / Ninja Release and Python 3.13.

| Check | Owner final `651a2ef2` | Helper final `77dd723f` |
|---|---|---|
| Full host `ctest` | **198/198 PASS** (23.18 s) | **198/198 PASS** (27.37 s) |
| `tests/gameplay/test_input_replay_recovered.py --cli dg_replay.exe` | FAIL at 18 checks (exit 1) | **PASS 368 checks** (exit 0) |
| `tools/rev/verify_input_dossier.py --cli dg_replay.exe` | 1085 pass / **19 fail** / 3 skip (1107) exit 1 | **1104 pass / 0 fail / 3 skip** (1107) exit 0 |
| `dg_runtime_app_tests` notice test | **26/27, 2 failed checks** exit 1 | **27/27, 0 failed checks** exit 0 (suite passed in ctest) |
| `test_compile_config_data.py` | n/a | **33 tests OK** (3.0 s) |
| `tools/assets/compile_config_data.py --check` | n/a | **OK: 7 outputs match** (5 payloads + index + fragment) |
| standalone `tests/replay` ctest | 5/5 PASS | **5/5 PASS** |
| agent-46 original-derived parity verifier (`--expect-fixed --run-tests`) | 34/34 PASS, 0 MISMATCH (owner evidence) | **34/34 PASS, 0 MISMATCH**, tests 0 failures, before/after `fixed=28 still_mismatch=0 regressed=0`, `git_head=77dd723fb821` |

Exact final helper outputs observed:

```
100% tests passed, 0 tests failed out of 198          (ctest_helper)
PASS: 368 checks (input mapping + recovered UINav evidence + DGRP v1 CLI)
checks: passed=1104 failed=0 skipped=3 total=1107     (p46 verifier, exit 0)
Ran 33 tests ... OK                                   (test_compile_config_data)
OK: 7 outputs match compiled bytes (5 payloads + index + fragment)
label=after git_head=77dd723fb821 checks=34 PASS=34 MISMATCH=0
wrote .../verify_helper_final/parity_report.json bytes=93933
  sha256=5dee0552bf916c39c745760807fde44de85342902b9025a570df97a6d50ba4e3
before_after: fixed=28 still_mismatch=0 regressed=0
```

The 3 p46 skips are the same pre-existing missing optional original config files
(`DefaultInput.ini`, `DefaultUINavSettings.ini`, `DefaultGame.ini` not present in the cache);
they skip identically before and after. Evidence: `reports/evidence/fix01/agent15/`
(`ctest_owner.txt`, `ctest_helper.txt`, `p11_before.txt`, `p11_after.txt`,
`p46_verify_owner.txt`, `p46_verify_helper.txt`, `runtime_app_before_fix.txt`,
`runtime_app_after_fix.txt`, `agent46_verify_helper.txt`, `after_parity_report.json`,
`provenance.txt`).

## Handoff / Next steps

- Integrator/owner can cherry-pick commit `77dd723f` (or merge `agent-15/help-fix01`); it is
  based directly on owner final `651a2ef2`, touches only the 11 files listed above plus this
  report/evidence, and keeps owner boot-flow core logic unchanged.
- Owner/integrator: re-run the merged-tier verification after landing; p11/p46 were stale in
  owner final because WIP2 regenerated `data/config/*.json` and `tests/replay/golden/*` without
  refreshing their consumers. Any future config/golden regeneration must re-run
  `tests/gameplay/test_input_replay_recovered.py --cli <dg_replay.exe>` and
  `tools/rev/verify_input_dossier.py --cli <dg_replay.exe>` in addition to ctest.
- `fix09`/logo owners: cherry-pick `agent-22/help-fix09` @ `70faaa3a` (or equivalent) to fix
  `logo_variant_for_language` for `ja-JP`/`zh-CN`/`zh-SG`/`zh-Hans-CN`; include its config
  regeneration and tests.
- PS4 squad: wire and verify the PS4 boot path to the fresh-profile user-gated order/splash
  (`skip_splash=true` default and `fresh=false` in `RuntimeEngine::run_boot_to_title`), then
  close M9 on real hardware including the gofile crash report. Cannot be closed on host.
- `fix09`: implement real MP4 logo decode/presentation (M8). Host logo remains metadata-only.
- Optional docs cleanup: update `docs/replay_format.md:344-346` to 132 frames / 116 events /
  user-gated order, then run `python -X utf8 tools/assets/compile_config_data.py` and refresh
  the pinned replay_version/index/fragment/input hashes. Left untouched here to avoid an extra
  compiled-config regeneration outside the replay provenance scope.
- Board: helper report delivered on `agent-15/help-fix01` with `validate --helper` /
  `helper-done`; no idle standby claimed.

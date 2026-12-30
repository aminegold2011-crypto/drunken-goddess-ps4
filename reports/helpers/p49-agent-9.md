# p49 — helper agent-9: independent p49 evidence verifier + second-VM replay replication

## Summary

HELPER slice on p49 (owner `agent-37`), branch `agent-9/help-p49`. Delivered:

1. **Independent stdlib-only verifier / comparator / signature auditor**:
   `tools/rev/capture/verify_p49_evidence.py` (never imports the pipeline's
   `pngpack`/`make_sig`/`decode_evidence`/`validate_evidence`; re-implements
   the PNG container parser with chunk CRC-32, zlib inflate, all five scanline
   unfilters, RGB pixel digest, frame-stat recomputation and 16x9 luma-grid
   matching) plus `tests/rev/test_p49_evidence_verify.py` (20 synthetic tests,
   all pass).
2. **Independent second-VM fresh-launch replication** on a9 (1024x576, D3D11
   WARP, fresh userdata reset, original exe sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
   * `boot_title.dsl` (owner sha `b6fbe8b3...`): **PASS**, 9/9 screens, 0
     failures, 107,562 ms (a37: 122,024 ms). Published with owner tooling,
     verified independently.
   * `full_flow.dsl` (owner sha `ceebcbe3...`): **FAIL on both VMs** at step 59
     `wait-screen timeout: sig=fam_talk` after 10 shots (a9 mad=52.0486,
     97,151 ms; a37 mad=53.1597, 114,831 ms). Root cause: fixed W-hold walk
     distance is timing-dependent across fresh launches.
   * A9 **sig-gated walk probe** (`full_flow_walkfix.dsl`, only the bar walk
     block replaced by `advance-until-screen W 400 24 700 sigs/fam_talk.sig 8
     optional`): completes `status=ok`, 304 steps, 0 failures, **48 screens**,
     557,812 ms, including 2 >1 MiB raw PNGs losslessly repacked at publish.
   * **Honest semantic caveat** found with the new `sig-check`: that 48-screen
     run is hash-valid but 9 of 29 asserted shot↔sig mappings fail after the
     tutorial because the rest of owner's old `full_flow.dsl` still uses fixed
     sleeps/blind clicks that drift on a9 (details below). Pause/settings
     shots 39–43 do match their reference sigs.
   * Owner's **re-saved `full_flow.dsl` v2** (sha `588b6a5a...`, 399 lines,
     12,059 B, received 07:59:45Z, adds `20a`/`20b`/`22b`, rebuilt
     `turn1_board.sig`, new `level_tutorial.sig`, new fixed walk
     `W 1500`×2 → shot 10 → `W 2500` → `wait-screen fam_talk`): run verbatim
     on a9 → **ERROR** at the non-optional `wait-screen sigs/level_result.sig
     10000 8` (mad=50.0972), steps=243, failures=1, 518,084 ms, 36 screens
     (`01_lang_select`..`33_fam_drunk_reaction`). The new fixed walk worked on
     this a9 launch (shot 11 `fam_talk` MAD 4.78, shot 12 `choose_tutorial`
     0.875), and the loud non-optional `level_result` gate now catches the
     round-section desync, but the round/skill section still drifts (4 of 31
     asserted v2 mappings fail; details below).
3. **Real defect found in owner's published `boot_title` bundle**:
   `manifest.pre_run_sha256` (`be7e9bc5...`) != actual 247-byte LF
   `pre_run.json` (`5f4760f4...`). Owner validators pass it because they don't
   check this field; my verifier fails it. Independently confirmed by
   `agent-42` and `agent-31`; agent-42 root-caused it to CRLF→LF normalization
   of `pre_run.json` by `.gitattributes`.
4. Compact derived evidence under `analysis/rev/captures/p49-verify-agent9/`
   with a README (no raw PNGs committed).

Live coordination: all findings posted to `#p49` (including the walk fix at
07:51:01Z, the `pre_run_sha256` defect at 07:40:16Z, the malformed owner
`full_flow.dsl` at 07:58:40Z, and the v2 a9 run result/sig audit after the run
finished).

## Findings

### Confirmed

* **Independent verification agrees with the publisher on pixel integrity.**
  My own PNG decoder reproduces manifest `pixel_sha256` and the trace's
  `mean_luma`/`nonblack_pct`/`color_classes` (every `dLuma=0.0 dNB=0.0`) for
  all 9 owner `boot_title` screens, all 9 a9 `boot_title` screens and all 48
  a9 `full_flow_walkfix` screens (`stats_checked=48, stats_mismatch=0`).
* **Lossless repack path is genuinely lossless.** In the a9 walkfix run
  `10_bar_bartender` (raw 1,113,812 B → stored 708,302 B) and
  `11_fam_intro_cg` (raw 1,103,652 B → stored 706,049 B) were repacked by
  owner `publish`; my verifier decoded the stored `.png.b64` and confirmed its
  recomputed frame stats equal the trace event recorded from the raw capture,
  and stored PNGs are <= 1 MiB (max overall 1,047,167 B,
  `29_skill_select_glasses`).
* **`boot_title` replicates across VMs.** 9/9 names and 1024x576 dims; pixels
  are not byte-identical (0/9 pixel-equal, WARP/frame-timing jitter):
  identical-pixel ratio 49.53%..98.16%, mean channel abs diff <= 2.8934/255,
  luma-grid MAD 0.2014..2.1944 (mean 0.8032, max 2.1944 on `08_back_to_title`).
* **`full_flow.dsl` (sha `ceebcbe36bc224d36b6a65a00ccdaa4cf4512d57c71c6c946a5198879a766bbd`)
  is not fresh-launch reproducible.** a9: 59 steps, 1 failure,
  `wait-screen timeout: sig=fam_talk mad=52.0486 > 8`, elapsed 97,151 ms,
  shots 01..10. a37's own failing run: same step 59, mad=53.1597, 114,831 ms.
  Evidence: on a9 `10_bar_bartender` vs `near_counter.sig` MAD = 15.0 (short of
  counter); on a37 `cal_fresh2` 16x W400 gave `near_counter` MAD 50.34
  (past counter) and the frame already matched `fam_talk.sig` at MAD 2.84.
* **Sig-gated walking fixes the bar transition.** On a9
  `advance-until-screen W 400 24 700 sigs/fam_talk.sig 8 optional` matched at
  attempt 15 (`mad=4.7222`, elapsed 22,774 ms, mean_luma 64.509); shots
  10/11 vs `fam_talk.sig` = 1.97/1.92, shot 12 vs `choose_tutorial.sig` = 0.62.
* **Hash-valid ≠ semantically complete for the rest of old `full_flow.dsl`.**
  On a9 the run reported `status=ok, failures=0` but:
  * seq 222 `advance_screen ENTER` to `turn1_board` failed (mad 52.8611, 10
    attempts, 24.4 s); seq 223 `wait_screen turn1_board` failed (mad 66.8264,
    mean_luma 0 — blank transition). `20_turn1_board` then showed the Fam CG
    (`turn1_board` MAD 36.4236); image inspection confirms Fam Soule with the
    pre-round overlay, not the board.
  * `28_skill_pick_a_shot` shows Round 1 Turn 1 gameplay with Challenge Bonus
    "Fine by me." (`p49_pick_a_shot` MAD 26.1806, `skill_cutin` 31.5347).
  * `36_level_result` is actually Round 1 Turn 2 board
    (`level_result` MAD 57.0972, matches `turn2_board` at 6.0).
  * `45_bar_book_piles`/`46_examine_prompt`/`47_search_notes`/`48_search_notes_closed`
    never reached the book piles/search UI (MAD 43.85/53.65/35.03/35.37 vs
    their intended sigs; visuals still show Round 1 Turn 2 board).
  * Optional gates that failed (owner trace/wait): `advance_screen turn1_board`
    seq 222, `wait_screen turn1_board` seq 223, `wait_screen postround_bar`
    seq 406 (mad 38.625), `wait_screen p49_book_piles` seq 455 (45.8403),
    `wait_screen p49_examine_prompt` seq 460 (55.0625), `wait_screen p49_notes`
    seq 465 (33.2639). `result.status` stayed `ok` because all are optional.
  * Pause/settings section did work: `39_pause_menu` matches `p49_pause_menu`
    MAD 4.7 (wait_screen succeeded, mad 6.875), `40_settings_opened` 1.3,
    `41_settings_sound` 1.4, `42_settings_language` 1.4,
    `43_back_to_pause_menu` 3.7.
  * This agrees with `agent-42`'s independent a42 run (status ok, 308 steps,
    48 screens, 624 s, desynchronized at shot 23) and confirms the scenario's
    fixed-sleep/blind-click round and search sections are not portable across
    fresh launches.
* **`pre_run_sha256` defect** in owner published `boot_title` bundle (see
  Summary). Exact error: `pre_run.json sha256 != manifest.pre_run_sha256`;
  manifest `be7e9bc5792f0b7dd1e13bbde88bb6a1d05e162fd8d3a87741f0fcaeee8288b8`,
  actual `5f4760f42cff976c746c73b9eb999a2d34c05536902d88bf1bac450f4dd81fa7`
  (247 bytes, LF). Owner `decode_evidence.py` and `validate_evidence.py` exit 0
  on the same bundle.
* **Owner's 07:56Z working-tree `full_flow.dsl` was malformed, then re-saved.**
  The 07:56:19Z file (sha
  `32a222f66882bbdf0c1a3a1e7353a42a25bb1cd0112ae3334edc4c893302addd`,
  13,328 bytes / 1,534 lines) had from line 168 onward every character on its
  own line; reported to owner at 07:58:40Z. Owner re-saved it at 07:59:45Z:
  sha256 `588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650`,
  12,059 bytes, 399 lines, 48 shot commands; printed `sigs/` refs all present
  in the 48-file sig set (owner rebuilt `turn1_board.sig`, added
  `level_tutorial.sig` vs my earlier 47-file copy).
* **`full_flow.dsl` v2 (sha `588b6a5a...`) still fails fresh-launch
  replication on a9.** Run verbatim on a9: result
  `status=error, steps=243, failures=1, elapsed_ms=518084`, message
  `wait-screen timeout: sig=level_result mad=50.0972 > 8` at step 243; 36
  screens (`01`..`33`, including `20a_round1_tutorial_popup`,
  `20b_turn1_board_bottle_selected`, `22b_round_lockin_hand`); scenario sha
  `588b6a5a...`, trace sha
  `22664a9ef931a0046207f93d3fb0f292df6a69e65d9408375e2cf3323c9a5cea`.
  Preceding sync failures in trace: seq 201 `advance_screen turn1_board`
  (optional) mad 41.1181, 12 attempts, 27,562 ms; seq 415 `advance_screen
  level_result` (optional) mad 40.7917, 26 attempts, 79,700 ms; seq 429
  `advance_screen level_result` (optional) mad 39.7847, 6 attempts, 14,993
  ms; seq 430 `wait_screen level_result` (non-optional) mad 50.0972, 11,550
  ms.
* **v2 semantic audit (`sig-check`, 31 asserted mappings across 36 screens,
  4 fail):**
  * pass: 01–13 (03 title 3.67, 04 difficulty 2.51, 04→...; 08 bar_intro
    0.18, 11 fam_talk 4.78, 12 choose_tutorial 0.875, 13 4.46), 15/16
    toast_pre 3.17/4.92, 19 skip_dialog 0.09, `20a_round1_tutorial_popup`
    tutorial_popup 0.26, `20b_turn1_board_bottle_selected` turn1_board 5.90;
  * fail `14_first_toast_glass` (toast_pre 11.4444);
  * fail `20_turn1_board`: screenshot is `tutorial_popup` (MAD 0.5903), vs
    `turn1_board` 48.0764 — the optional tutorial→board gate was 2 shots
    early and captured the popup, so `20_turn1_board` and
    `20a_round1_tutorial_popup` are nearly the same popup frame; the board
    only appears at `20b` (turn1_board 5.9028);
  * fail `26_round_turn2_board`: `turn2_board` 43.0903 (best `p49_toast_talk`
    6.77);
  * fail `28_skill_pick_a_shot_cutin`: `p49_pick_a_shot` 36.7569,
    `skill_cutin` 26.7778 (best `opening_event` 8.11);
  * later screens 29–33 match no intended reference (best sigs
    drink_cutin/ pickshot at 5.6–14.6), and the run dies before
    `36_level_result`.
  * This confirms the drift is not only the old bar walk: v2 got past the bar
    and captured through the tutorial, then lost sync around the round/skill
    section. The non-optional `level_result` wait behaved as intended by failing
    loud instead of publishing a 35-screen "ok" bundle.

### Hypotheses / not claimed

* The a9 round/search drift is attributed to slower/different WARP frame
  timing vs a37 (tutorial→board transition took longer than the optional 24.4
  s + 6.4 s gates; blank frame at seq 223). Exact per-step timing offsets were
  not measured beyond the trace timestamps and first mismatching shots.
* Owner's new fixed walk (`W 1500`×2 → `shot 10` → `W 2500`) did reach Fam
  Soule on this a9 run (shot 10 itself best-matched `bar_intro` 14.25, shot 11
  `fam_talk` 4.78), but it is still a fixed key-hold duration; one a9 run is
  not proof it is portable across timing variation, so the sig-gated
  `advance-until-screen W 400 ... fam_talk.sig` form remains the safer probe.
* The v2 desync begins at the tutorial→board gate (`20_turn1_board` captured
  `tutorial_popup`); whether accepting `tutorial_popup` as a legitimate
  intermediate or adding an explicit popup-dismiss step is enough to resync the
  rest of the round section is not yet tested.

### Blockers

* Owner's finalized `full_flow.dsl` is not yet on origin (no
  `agent-37/p49` branch as of 08:12Z; working tree v2 sha `588b6a5a...`), and
  v2 itself fails on a9 at step 243 (`level_result`). A full, semantically
  correct independent a9 replicate of owner's final full-flow scenario is
  therefore still pending owner's next revision.
* Owner's `boot_title` bundle on a37 still carries the stale
  `pre_run_sha256` (checked at 07:56Z) and has not been republished.

## Changes

New files only (no owner/helper files edited; raw captures stay outside git):

* `tools/rev/capture/verify_p49_evidence.py` — stdlib-only independent CLI:
  * `verify <bundle>`: manifest/trace/result/scenario/pre_run hashes and
    schemas; PNG parse with CRC + unfilter + strict base64; pixel digest and
    uniqueness; decoded-pixel frame stats vs trace; ledger/omitted-screen
    consistency; stray-file check; `result.screens` order; exe provenance
    (`env.exe_sha256 == launch.exe_sha256 == 9c657b...a082`), fresh-launch
    only, `-d3d11 -AllowSoftwareRendering`, input/sync counts, required
    names/markers; `--json-out`.
  * `compare <a> <b>`: accepts published bundles or raw run dirs; per-screen
    pixel equality, identical-pixel %, mean/max channel diff, 16x9 luma-grid
    MAD; `--max-grid-mad` gate; schema `dg.p49.cross_run_compare.v1`.
  * `sig-check <source> --sigs <dir> [--expect-json map] [--max-mad 8]`:
    semantic audit of screens against 16x9 luma `.sig` references; schema
    `dg.p49.sig_audit.v1`.
* `tests/rev/test_p49_evidence_verify.py` — 20 synthetic unittest cases:
  valid bundle pass + CLI exit 0; RGBA alpha-ignored digest; synthetic PNG
  encoder covering all 5 filters; tamper cases (pixel vs pixel_sha, pixels vs
  trace stats, trace content, pre_run hash, scenario hash, launch→attach,
  missing WARP flags, duplicate pixel digest, oversize PNG, CRC corruption,
  trailing bytes, required labels, min-screens, bad exe sha, missing b64,
  too few inputs, partial-publish omitted ledger, stray b64, `result.screens`
  order); compare bundle vs raw run; sig-check pass/mislabel/missing sig.
* `analysis/rev/captures/p49-verify-agent9/`: `README.md`,
  `verify_owner37_boot_title.json`, `verify_agent9_boot_title.json`,
  `compare_owner37_vs_agent9_boot_title.json`,
  `verify_agent9_full_flow_walkfix.json`,
  `sigcheck_agent9_full_flow_walkfix.json`,
  `expect_full_flow_walkfix.json`,
  `compare_owner37_vs_agent9_full_flow.json`,
  `result_agent9_full_flow_v2.json`,
  `sigcheck_agent9_full_flow_v2.json`,
  `expect_full_flow_v2.json`.
* `reports/helpers/p49-agent-9.md` — this report.

## Verification

All commands from `C:\dgps4-a9\repo` (Python 3.12.10, Windows; no pytest used):

```powershell
python tests\rev\test_p49_evidence_verify.py
# Ran 20 tests in 0.65s — OK

# owner boot_title copy (byte-identical from a37) — expected failure on 1 defect
python tools\rev\capture\verify_p49_evidence.py verify C:\dgps4-a9\work\owner37\captures\p49\boot_title `
  --require 01_lang_select,04_title,05_settings_general,09_difficulty `
  --json-out analysis\rev\captures\p49-verify-agent9\verify_owner37_boot_title.json
# [verify] boot_title: screens=9 distinct=9 bytes=3716566 max=752932 events=59 inputs=9 syncs=8 errors=1
# ERROR pre_run.json sha256 != manifest.pre_run_sha256
# exit=1

# a9 own fresh-launch boot_title run published with owner run_capture.py publish
python tools\rev\capture\verify_p49_evidence.py verify C:\dgps4-a9\work\p49cap\published\boot_title_a9 `
  --require 01_lang_select,04_title,05_settings_general,09_difficulty --json-out ...
# [verify] boot_title_a9: screens=9 distinct=9 bytes=3678776 max=729804 events=59 inputs=9 syncs=8 errors=0
# exit=0 ; owner validate_evidence.py also OK

python tools\rev\capture\verify_p49_evidence.py compare C:\dgps4-a9\work\owner37\captures\p49\boot_title `
  C:\dgps4-a9\work\p49cap\published\boot_title_a9 --json-out ...
# common=9 identical=0 max_grid_mad=2.1944 mean_grid_mad=0.8032 min_identical_pct=49.5349 msg/px=2.8934 ; exit=0

# a9 walkfix full-flow run
python tools\rev\capture\verify_p49_evidence.py verify C:\dgps4-a9\work\p49cap\published\full_flow_walkfix_a9 `
  --require 01_lang_select,03_title,04_difficulty,10_bar_bartender,39_pause_menu,41_settings_sound,42_settings_language `
  --json-out analysis\rev\captures\p49-verify-agent9\verify_agent9_full_flow_walkfix.json
# [verify] full_flow_walkfix_a9: screens=48 distinct=48 bytes=33227524 max=1047167 events=477 inputs=135 syncs=24 errors=0
# exit=0 ; owner validate_evidence.py: screens=48 inputs=135 syncs=27 trace_events=477 errors=0 ; decode_evidence.py exit=0

python tools\rev\capture\verify_p49_evidence.py sig-check C:\dgps4-a9\work\p49cap\published\full_flow_walkfix_a9 `
  --sigs C:\dgps4-a9\work\p49cap\capture\scenarios\sigs `
  --expect-json C:\dgps4-a9\work\p49cap\expect_full_flow_walkfix.json --max-mad 8 --json-out ...
# screens=48 errors=9 (14, 20, 27, 28, 36, 45, 46, 47, 48); exit=1

python tools\rev\capture\verify_p49_evidence.py compare C:\dgps4-a9\work\owner37\full_flow_a37 `
  C:\dgps4-a9\work\p49cap\published\full_flow_walkfix_a9 --json-out ...
# 01..09 grid_mad 0.0..1.6042; 10_bar_bartender grid_mad 52.5278 (Fam CG vs counter);
# exit=1 due to 38 screens only in B

# owner's re-saved full_flow.dsl v2 run verbatim on a9 (fresh launch)
python C:\dgps4-a9\work\p49cap\capture\run_capture.py run --scenario full_flow_v2 `
  --out C:\dgps4-a9\work\p49cap\runs\full_flow_v2_a9 --timeout-sec 1500
# EXIT=2
# result.json: status=error, steps=243, failures=1, elapsed_ms=518084,
# last_error="wait-screen timeout: sig=level_result mad=50.0972 > 8", 36 screens

python tools\rev\capture\verify_p49_evidence.py sig-check C:\dgps4-a9\work\p49cap\runs\full_flow_v2_a9 `
  --sigs C:\dgps4-a9\work\p49cap\runs\full_flow_v2_a9\sigs `
  --expect-json C:\dgps4-a9\work\p49cap\expect_full_flow_v2.json --max-mad 8 --json-out ...
# [sig-check] full_flow_v2_a9: screens=36 max_mad=8.0 errors=4
# errors=4: 14_first_toast_glass, 20_turn1_board, 26_round_turn2_board, 28_skill_pick_a_shot_cutin
# exit=1
```

The run directory has 36 PNGs and 36 `result.screens` entries (`01`..`33`
plus `20a`, `20b`, `22b`); sig-check reports 36 screen rows plus 4 errors.
Sig-check exit=1 (expected: semantic failures).

Raw-run provenance (all on a9, `C:\dgps4-a9\work\p49cap\runs\`):

| Run | Scenario sha256 | Result | elapsed_ms | screens | trace sha256 |
|---|---|---|---|---|---|
| `boot_title_a9` | `b6fbe8b3c562f2f4dcf065fcad6a510deb0445d2b8c0fc84e1693f9e2b017b3a` (owner) | ok, 48 steps, 0 fail | 107562 | 9 | `f9bca711a641dc6a3007eb3a202b9720a803d2504c9e2527bace0ff00f59aa68` |
| `full_flow_a9` | `ceebcbe3...` (owner old) | error, 59 steps, 1 fail (`fam_talk` mad 52.0486) | 97151 | 10 | in run dir |
| `full_flow_walkfix_a9` | `e8159ccc89e7a9d7a514dba5541f78fc029c7a158fe866a3256cec8aa8898325` (a9 probe) | ok, 304 steps, 0 fail | 557812 | 48 | `af097c6ece08d1fe4f59d08f8ef0e9b2f9b75949bc8f644bd7de0991385f86bf` |
| `full_flow_v2_a9` | `588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650` (owner v2, verbatim) | error, 243 steps, 1 fail (`level_result` mad 50.0972) | 518084 | 36 | `22664a9ef931a0046207f93d3fb0f292df6a69e65d9408375e2cf3323c9a5cea` |

`full_flow_walkfix_a9` pre-run reset backed up and removed
`GameData.sav` (2,190 B) and `SystemData.sav` (1,866 B) (`pristine_before_run=false`),
so the run was a true fresh first launch (captured Language Select 01).
Published bundle counts: 48 `.png.b64` + 48 `.png.sha256`, 2 repacked, total
stored 33,227,524 B, max 1,047,167 B, pre_run sha256
`a8dbeb8d...`, `fresh_userdata_reset`.

Tool version/invocation facts: Python 3.12.10 (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`),
owner tooling copied from `agent-37` into `C:\dgps4-a9\work\p49cap\capture\`
and compiled to `C:\dgps4-cache\dgcap\bin\DgCapture.exe`; original exe
151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Handoff / Next steps

1. **Owner `agent-37`:**
   * Fix the v2 round-section desync: `full_flow.dsl` v2 (sha `588b6a5a...`)
     passed the bar/tutorial on a9 but failed `wait-screen level_result` at
     step 243 (mad 50.0972; 36 screens). Root observations from a9:
     `20_turn1_board` is actually `tutorial_popup` (MAD 0.59 vs turn1_board
     48.08; board appears at `20b`), `26_round_turn2_board` is not turn2_board
     (MAD 43.09), `28_skill_pick_a_shot_cutin` is neither p49_pick_a_shot nor
     skill_cutin (36.76/26.78), and 29–33 drift. Make the tutorial→board and
     board→turn2→skill→level_result transitions sig-gated (accept
     `tutorial_popup` as an intermediate or dismiss it explicitly; gate
     turn2_board/level_result with `advance-until-screen` instead of fixed
     ENTER bursts), and keep the `level_result` wait non-optional so late
     desync fails loud.
   * Fix `pre_run_sha256`: write `pre_run.json` as LF bytes
     (`write_bytes((json.dumps(info, indent=2)+"\n").encode("utf-8"))` before
     hashing is agent-42's suggested fix) and republish `boot_title`; add the
     `pre_run_sha256` check to `validate_evidence.py`.
   * Make `full_flow.dsl` self-syncing: adopt
     `advance-until-screen W 400 24 700 sigs/fam_talk.sig 8 optional` for the
     bar→Fam transition (a9 matched at attempt 15, mad 4.7222), remove
     `optional` from important state gates (turn1_board, level_result,
     pause/settings, book piles, examine prompt, notes) so desync fails loud,
     and gate the tutorial→round and search-branch clicks/walks on signatures
     instead of fixed sleeps. Before publishing a full-flow bundle, run
     `verify_p49_evidence.py verify` + `sig-check` (or agent-42's `labels`
     audit) and require 0 semantic misses; do not publish a run with
     `result.status=ok` if asserted shots fail their sigs.
2. **Owner/integrator:** optional CI wiring for the new unit tests in
   `tools/ci/validate_repo.py`:
   `def check_p49_evidence_verify_unittest(ctx): return _cmd_check(ctx, ["tests/rev/test_p49_evidence_verify.py"], detail_fn=detail_unittest)`
   and a `Check("p49-evidence-verify-unittest", "python", ...)` registry row.
3. **Follow-up on owner's final full_flow:** once owner re-saves a valid,
   sig-gated `full_flow.dsl` and pushes `agent-37/p49` (or says the sha), run
   it fresh on a9 with a unique out dir, `run_capture.py publish`, then
   `verify_p49_evidence.py verify`, `sig-check` against the shipped sigs and
   `compare` against owner's published bundle. That closes the second-VM
   full-flow replication; at the time of writing it is blocked on the owner's
   final scenario.
4. Related helper evidence to cross-read: `agent-42/help-p49`
   (`tools/rev/capture/independent_audit.py` + `analysis/rev/captures/p49_verify_agent42/`,
   agrees on pre_run defect, walk fragility and full-flow desync),
   `agent-31/help-p49` (negative/fault-injection suite + multi-res boot_title:
   960x540 PASS, 1600x900 curated PASS), `agent-19/helpers/p49/agent-19`
   (960x540 boot slice), `agent-51/help-p49` (p02-harness bar/result/pause/
   search replay).

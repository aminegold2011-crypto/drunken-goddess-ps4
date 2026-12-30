# p49 independent evidence verification + second-VM replication (agent-9 helper)

Owner task p49 (`agent-37`), helper `agent-9`, branch `agent-9/help-p49`.

This directory holds **derived, compact** evidence from an independent
second-VM (a9) replication of the p49 original-runtime capture scenarios and
from `tools/rev/capture/verify_p49_evidence.py`, a stdlib-only verifier /
comparator / signature auditor that does **not** import the capture pipeline's
`pngpack`/`make_sig`/`decode_evidence`/`validate_evidence` helpers.

No raw `.png` or game files are committed here. Full-resolution runs stay
outside git on a9: `C:\dgps4-a9\work\p49cap\runs\{boot_title_a9,full_flow_a9,
full_flow_walkfix_a9,full_flow_v2_a9}`, published text bundles in
`C:\dgps4-a9\work\p49cap\published\`, declared owner bundle copy in
`C:\dgps4-a9\work\owner37\captures\p49\boot_title\` and owner `full_flow` raw
frames in `C:\dgps4-a9\work\owner37\full_flow_a37\`.

## Tool

```powershell
# independent verification of a published bundle (exit 0 = pass)
python tools/rev/capture/verify_p49_evidence.py verify <bundle> `
    --min-screens 6 --require 01_lang_select,04_title,05_settings_general,09_difficulty `
    --expect-exe-sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 `
    --json-out report.json

# cross-run screen comparison (published bundle or raw run dir with screens/*.png)
python tools/rev/capture/verify_p49_evidence.py compare <a> <b> [--json-out compare.json]

# semantic audit: each screen's 16x9 luma grid vs reference .sig files
python tools/rev/capture/verify_p49_evidence.py sig-check <bundle_or_rawrun> `
    --sigs <dir_with_sig_files> --expect-json expect_full_flow_walkfix.json `
    --max-mad 8 --json-out audit.json

# synthetic self-tests (20 tests; all 5 PNG scanline filters; tamper cases)
python tests/rev/test_p49_evidence_verify.py -v
```

What `verify` checks independently:

* manifest schema `dg.original.capture.manifest.v2`; `result.json` equals
  `manifest.result`, `status == "ok"`, `failures == 0`, `attach == false`,
  launch args include `-d3d11 -AllowSoftwareRendering`;
* SHA-256 of `trace.jsonl`, `scenario.dsl`, `pre_run.json` against
  `manifest.trace_sha256`, `manifest.scenario_sha256`,
  `manifest.pre_run_sha256`; `manifest.scenario` text equals `scenario.dsl`;
* trace schema `dg.original.capture.v1`, LF line endings, contiguous `seq`
  from 1, monotonic `t_ms`, first event `env`, exactly one `launch` (never
  `attach`), `window_found`, final `run_end` matching `result.json`,
  `env.exe_sha256 == launch.exe_sha256 == shipping build SHA-256`;
* every stored `<shot>.png.b64`: strict base64, <= 1 MiB, SHA-256 equal to the
  `.sha256` sidecar and manifest, own PNG parser with chunk CRC-32 validation,
  IHDR/IDAT/IEND structure, 8-bit RGB/RGBA non-interlaced, no trailing bytes,
  inflated scanline size exact, all five filter types undone, dimensions equal
  manifest/trace;
* canonical `pixel_sha256 = sha256("<w>x<h>:rgb8\n" + RGB bytes)` recomputed
  from decoded pixels, equals manifest, and unique across screens (alpha
  ignored like the publisher);
* decoded pixels' frame statistics (mean Rec.601 luma, non-black % with
  luma > 12.0, 4-bit colour classes, sampled every 4th pixel like
  `DgCapture.cs`) match the screenshot event in `trace.jsonl`; this proves
  lossless repacks (`lossless_repack=true`, raw PNG > 1 MiB, stored PNG <= 1 MiB)
  kept the exact captured pixels;
* ledger consistency: every trace screenshot is in `manifest.screens` (raw
  sha256/bytes/dims equal) or in `manifest.omitted_screens` when partial;
  `run_screens_total` and `result.screens` order agree; no stray
  `*.png.b64`/`*.png.sha256` files;
* acceptance bar: `>= min_screens` distinct screens, input-event and
  successful sync-event counts (only `ok:true` syncs are counted, stricter
  than owner `validate_evidence.py` which counts failed `wait_screen` events
  too), required names or trace marker labels.

## Cross-check findings (see `reports/helpers/p49-agent-9.md`)

| File | What it is |
|---|---|
| `verify_owner37_boot_title.json` | `verify` on agent-37's published `boot_title` bundle (copied byte-identically from a37): **FAIL, 1 real defect** - `manifest.pre_run_sha256` (`be7e9bc5...`) != actual 247-byte LF `pre_run.json` (`5f4760f4...`). Owner `decode_evidence.py`/`validate_evidence.py` both PASS because neither checks `pre_run_sha256`. All 9 screens, decodes, pixel hashes and frame stats were valid. Root cause diagnosed by agent-42: `run_capture.py` wrote CRLF `pre_run.json`, `.gitattributes` normalizes to LF, manifest hashed the CRLF bytes. |
| `verify_agent9_boot_title.json` | `verify` on agent-9's fresh-launch `boot_title.dsl` run published with owner's `run_capture.py publish`: **PASS**, 9/9 screens, 0 errors, 107.6 s, 3,678,776 stored PNG bytes, max 729,804 B. |
| `compare_owner37_vs_agent9_boot_title.json` | `compare` owner `boot_title` vs a9: 9/9 common names and 1024x576 dims, 0 pixel-identical (WARP/frame-timing jitter), luma-grid MAD 0.2014..2.1944 (mean 0.8032), identical-pixel ratio 49.53%..98.16%, mean channel abs diff <= 2.8934/255. |
| `verify_agent9_full_flow_walkfix.json` | `verify` on a9 fresh-launch run of the **sig-gated walk fix** (replaces owner's fixed `W 1200+1200+700; S 450` block with `advance-until-screen W 400 24 700 sigs/fam_talk.sig 8 optional`): **PASS**, 48/48 screens, 48 distinct pixel digests, 33,227,524 stored bytes, max 1,047,167 B, 477 trace events, 135 inputs, 24 successful syncs (owner counts 27 incl. 3 optional failures), 2 lossless repacks (`10_bar_bartender` 1,113,812 -> 708,302 B; `11_fam_intro_cg` 1,103,652 -> 706,049 B) with decoded frame stats matching trace (`stats_mismatch=0`). Result `status=ok`, `steps=304`, `failures=0`, `elapsed_ms=557812`. |
| `sigcheck_agent9_full_flow_walkfix.json` + `expect_full_flow_walkfix.json` | `sig-check` semantic audit on that run: 29 asserted shot<->sig mappings, **9 fail** at MAD <= 8 (`14_first_toast_glass` 11.51 vs toast_pre, `20_turn1_board` 36.42 vs turn1_board, `27_round_turn2_board` 9.53 vs turn2_board, `28_skill_pick_a_shot` 26.18/31.53, `36_level_result` 57.10 vs level_result, `45_bar_book_piles` 43.85, `46_examine_prompt` 53.65, `47_search_notes` 35.03, `48_search_notes_closed` 35.37). Hash-valid run is **not** semantically complete on a9: fixed-sleep/fixed-walk sections after the tutorial drifted; pause/settings shots 39-43 do match (`p49_pause_menu` 4.7, `settings` 1.3, `p49_settings_sound` 1.4, `p49_settings_language` 1.4, back 3.7). Visual inspection confirms 20 = Fam dialogue CG, 28 = Round 1 Turn 1 board with Challenge Bonus, 36 = Round 1 Turn 2 board, 45 = Turn 2 board. |
| `compare_owner37_vs_agent9_full_flow.json` | `compare` a37's own failed `full_flow` raw run (10 screens, stopped at fam_talk step 59, mad 53.1597) vs a9 walkfix run: screens 01..09 match with luma-grid MAD 0.0..1.6042 (identical pixels 60.65%..99.94%); `10_bar_bartender` differs by design (walkfix gate enters Fam CG before shot 10, MAD 52.53); compare returns exit 1 because 38 later screens exist only in the a9 run. |
| `result_agent9_full_flow_v2.json` | Result of running owner's **re-saved** `full_flow.dsl` (sha256 `588b6a5a...`, 399 lines, 12,059 B) verbatim on a9 fresh launch: `status=error`, `steps=243`, `failures=1`, `elapsed_ms=518084`, 36 screens (`01_lang_select`..`33_fam_drunk_reaction` incl. new `20a`, `20b`, `22b`), stopped at the non-optional `wait-screen sigs/level_result.sig 10000 8` (`mad=50.0972`; preceding `advance-until-screen ENTER ... level_result` failed twice: seq 415 mad 40.7917 26 attempts, seq 429 mad 39.7847 6 attempts). Scenario sha256 `588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650`, trace sha256 `22664a9ef931a0046207f93d3fb0f292df6a69e65d9408375e2cf3323c9a5cea`. |
| `sigcheck_agent9_full_flow_v2.json` + `expect_full_flow_v2.json` | `sig-check` semantic audit of those 35 v2 screens: 4 asserted mappings fail at MAD <= 8 (`14_first_toast_glass` 11.44 vs toast_pre; `20_turn1_board` is `tutorial_popup` 0.59, vs `turn1_board` 48.08; `26_round_turn2_board` 43.09 vs turn2_board, best `p49_toast_talk` 6.77; `28_skill_pick_a_shot_cutin` 36.76/26.78 vs p49_pick_a_shot/skill_cutin, best `opening_event` 8.11). `20a_round1_tutorial_popup` matches `tutorial_popup` 0.26 and `20b_turn1_board_bottle_selected` matches `turn1_board` 5.90. 01-13, 15-16, 19, 20a, 20b pass; 29-33 drift. |

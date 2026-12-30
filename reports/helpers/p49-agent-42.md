# p49 — Helper report: independent audit, cross-VM replication and full_flow desync finding (agent-42)

## Summary

HELPER assignment on p49 (original runtime capture automation for menus, bar,
search, result, settings). Owner is agent-37, whose recovered tooling
(`tools/rev/capture/`: `DgCapture.cs`, `run_capture.py`, `pngpack.py`,
`make_sig.py`, `decode_evidence.py`, `validate_evidence.py`, scenarios) was
read read-only from `C:\dgps4-a37\repo` and run from a copy on my VM a42
(`runnervm4wwbs`). I did not edit or duplicate owner files.

Slice delivered (non-overlapping with the other p49 helpers who built their
own drivers/verifiers):

1. `tools/rev/capture/independent_audit.py` — a stdlib-only, independently
   implemented auditor/comparator/label-checker (shares no code with owner's
   `pngpack.py`/`decode_evidence.py`/`validate_evidence.py`/`make_sig.py`),
   plus `tests/rev/test_independent_audit.py` (10 self-tests, all pass).
2. Independent fresh-launch replication on a second VM (a42) of owner's
   `boot_title.dsl` at 1024x576 (9/9 screens, 91.4 s) and 960x540 via owner's
   `--res` scaling (9/9, 62.0 s), plus a full fresh-launch run of
   `full_flow.dsl` (308 steps, 48 screens, 623.7 s).
3. Two concrete defects found with reproducible evidence:
   - **Owner boot_title bundle fails an external audit** on
     `manifest.pre_run_sha256` (`be7e9bc5...` vs actual `pre_run.json`
     `5f4760f4...`). Root cause identified in owner `run_capture.py`.
   - **full_flow.dsl is not reproducible across VMs / silently desynchronises.**
     My run ended `status=ok` with 48 distinct screenshots, yet after
     `22_round_bottle_select` every shot 23..48 is the same stuck "Nice!"
     3-glass selection screen; `36_level_result`, `39_pause_menu`,
     `40/41/42_settings_*`, `45/46/47` book piles/examine/notes all show that
     stuck screen (expected-sig MAD 25.9–53.9). 11 optional sync gates timed
     out, 10_bar_bartender is a pure black frame, and owner's
     `validate_evidence.py` still passes the bundle.
4. Compact evidence committed under
   `analysis/rev/captures/p49_verify_agent42/` (~184 KB; raw PNGs remain on
   a42 outside git, `trace.jsonl`/`result.json` copied verbatim).

Coordination: posted findings and requests in `#p49` (07:45:09Z, 07:45:11Z,
07:47:54Z) and asked owner agent-37 for their branch/slice; agent-9
independently reported the same `pre_run_sha256` defect and a different
`full_flow.dsl` failure on VM a9 (wait-screen `fam_talk` timeout at step 59,
MAD 52.05), which agrees with my conclusion that full_flow is timing-fragile
across VMs. At delivery time agent-37 had not yet pushed an `agent-37/p49`
branch to origin (only `origin/claims/p49` exists), so a cross-VM comparison
of full_flow against the owner's published full_flow bundle could not be run.

## Findings

### F1. Owner boot_title bundle: `manifest.pre_run_sha256` mismatch (confirmed)

- Independent audit of a byte copy of
  `C:\dgps4-a37\repo\analysis\rev\captures\p49\boot_title`:
  9/9 screens decode; PNG sha256, bytes, dimensions, canonical RGB pixel
  digests (`sha256("WxH:rgb8\n" + rgb)`), sidecar `.sha256` files, manifest
  fields, 1 MiB cap, trace schema/seq/monotonicity, fresh `launch` (1 launch,
  0 attach, exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, WARP args
  `-d3d11 -AllowSoftwareRendering -windowed -ResX=1024 -ResY=576 -WinX=0
  -WinY=0`), and worker trace metrics recomputed from decoded pixels
  (`mean_luma`, `nonblack_pct`, `color_classes` with stride-4 sampling) all
  match. Only error: `manifest pre_run_sha256 != pre_run.json`.
- Manifest field `pre_run_sha256` =
  `be7e9bc5792f0b7dd1e13bbde88bb6a1d05e162fd8d3a87741f0fcaeee8288b8`;
  actual `pre_run.json` on a37 and on my copy = 247 bytes, LF,
  sha256 `5f4760f42cff976c746c73b9eb999a2d34c05536902d88bf1bac450f4dd81fa7`.
- Root cause (hypothesis with strong static evidence in owner code):
  `run_capture.py:166` writes `pre_run.json` with
  `Path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")`,
  which on Windows emits **CRLF**; `run_capture.py:386-391` copies that file
  into the bundle and stores `sha256_file(dest/"pre_run.json")` (hash of CRLF
  bytes) in the manifest. The repo `.gitattributes` has `* text=auto eol=lf`
  and `analysis/**/*.json text eol=lf`, so the file becomes 247 B LF on
  commit/checkout (a37's working tree already has the LF form) and the
  manifest hash can never match a checked-out bundle. My own runs show the
  same mechanism: raw `pre_run.json` is CRLF (257 B boot / 440 B full_flow)
  while `trace.jsonl`/`result.json` are LF and hash-match.
- Owner's `decode_evidence.py` and `validate_evidence.py` both print
  `[validate] OK` on this bundle because neither checks `pre_run_sha256`
  (confirmed by running them). Agent-9 and agent-31 independently found the
  same defect; my contribution is the code-level root cause (CRLF write +
  `.gitattributes` LF normalization of `analysis/**/*.json`).

### F2. boot_title.dsl replicates cleanly across VMs and resolutions (confirmed)

- Fresh-launch 1024x576 on a42: 48 steps, 9 screens, elapsed 91.4 s,
  `result.status=ok`, 59 trace events (9 inputs: 7 clicks, 1 key, 1 hover;
  8 syncs ok, 0 failed; 5 markers). Independent audit OK; semantic label
  check 9/9 OK (MAD 0.40–5.80 vs expected `.sig`).
- Fresh-launch 960x540 with `run_capture.py run --res 960x540`: 9 screens,
  elapsed 62.0 s, status ok; audit OK (max PNG 662,409 B); labels 9/9 OK
  (MAD 0.16–5.10). Owner coordinate rescaling works.
- Cross-VM compare owner(a37) vs a42 at 1024x576: 9/9 names and dimensions,
  0 exact-RGB-equal screens (WARP/anti-alias jitter expected), mean 16x9 luma
  MAD **1.183**, max **5.508** (`08_back_to_title`); per-screen MAD:
  01 0.714, 02 1.255, 03 0.513, 04 0.996, 05 0.434, 06 0.538, 07 0.315,
  08 5.508, 09 0.374. Changed-pixel ratios are higher for animated frames
  (04_title 45.6%, 08_back_to_title 51.2%, 09_difficulty 34.6%) with low
  mean channel diff (0.37–6.15/255).
- 5.508 on `08_back_to_title` is **not** a structural mismatch: the title
  screen is animated. Owner's own `04_title` vs `08_back_to_title` within-run
  luma MAD is 4.447 (my run: 4.081), and labels check shows
  `08_back_to_title -> title` MAD 3.72 (owner) / 5.80 (a42) while differing
  from `04_title` by 4.41 / 4.09. A cross-VM gate for title-transition shots
  should allow ~6 MAD (owner's default `wait-screen title` gate is 6).

### F3. full_flow.dsl fresh launch on a42 desynchronised while reporting `ok` (confirmed)

- Command: `python run_capture.py run --scenario scenarios/full_flow.dsl --out
  C:\dgps4-a42\work\p49\runs\full_flow_a --timeout-sec 1500`; result:
  `status=done`, `result.status=ok`, 308 steps, 48 screens, elapsed 623.7 s.
  Scenario `full_flow.dsl` sha256
  `ceebcbe36bc224d36b6a65a00ccdaa4cf4512d57c71c6c946a5198879a766bbd` (the same
  hash agent-9 reported; exact trace/result hashes are in
  `run_metadata.json`).
- Structural audit of the published copy (`pub_full_flow_a`, produced by
  owner's `run_capture.py publish`): passes — 48 screens, 48 distinct
  canonical RGB pixel digests, all 48 trace sha/bytes/dimension/metric
  matches, max stored PNG 1,032,441 B (<= 1 MiB), total stored 37,577,655 B.
  Raw `11_fam_intro_cg` was 1,080,368 B (> 1 MiB) and was losslessly
  repacked to 686,539 B with identical pixels (canonical digest
  `46c67bc7...`), as recorded in the manifest.
- **Semantic label check fails**: with `maps/full_flow_map.json`
  (26 shots mapped to owner `.sig` files), 12 pass, **14 fail**, 22 unmapped:

  | Shot | Expected sig | Expected MAD | Best sig (MAD) |
  | --- | --- | --- | --- |
  | 09_bar_free_roam | bar_roam | 30.34 | bar_intro 0.92 |
  | 21_round_view_hand | view_hand | 30.25 | turn1_board 2.26 |
  | 27_round_turn2_board | turn2_board | 29.23 | drink_cutin 5.08 |
  | 28_skill_pick_a_shot | p49_pick_a_shot | 30.68 | p49_glass_reveal 3.54 |
  | 36_level_result | level_result | 53.93 | drink_cutin 5.04 |
  | 39_pause_menu | p49_pause_menu | 36.23 | drink_cutin 3.82 |
  | 40_settings_opened | p49_settings_general | 37.63 | p49_glass_reveal 3.97 |
  | 41_settings_sound | p49_settings_sound | 36.37 | p49_glass_reveal 4.18 |
  | 42_settings_language | p49_settings_language | 33.56 | p49_glass_reveal 3.88 |
  | 43_back_to_pause_menu | p49_pause_menu | 36.74 | drink_cutin 5.47 |
  | 44_bar_after_pause | postround_bar | 25.92 | drink_cutin 5.23 |
  | 45_bar_book_piles | p49_book_piles | 44.91 | p49_glass_reveal 3.93 |
  | 46_examine_prompt | p49_examine_prompt | 40.85 | p49_glass_reveal 3.72 |
  | 47_search_notes | p49_notes | 32.82 | drink_cutin 5.50 |

- The first 22 shots are substantially in sync (01–08 match their sigs with
  MAD 0.16–5.92; 11 fam_talk 5.40; 12/14 tutorial 3.98/1.24; 20_turn1_board
  2.33), except:
  - `09_bar_free_roam` matches `bar_intro` (0.92) not `bar_roam` (30.34),
    even though the trace `wait_color 75 31 167 166 167` passed at seq 58
    after 7.9 s; either the HUD state differs from when `bar_roam.sig` was
    made or the sig expects a later state (treat as label/expectation gap
    rather than proven desync).
  - `10_bar_bartender` is a pure black frame: 3,591 B, mean luma 0,
    nonblack 0%, captured after the blind `W 1200 x2 + W 700` walk during a
    fade/transition; the very next `S 450` + `wait-screen fam_talk` passes
    (MAD 2.06).
  - `21_round_view_hand` shows the round board (`turn1_board` 2.26), so the
    hand/deck overlay did not open; `22_round_bottle_select` is also ~board
    (`mad_vs_ref` to shot 20 = 4.47 vs `glass_selected` 3.02).
- From shot 23 to 48 all screenshots are the same "Nice!" 3-glass selection
  screen: luma-grid MAD vs `36_level_result` ranges **0.00–4.62** for all 26
  shots 23..48, while the expected screens (`level_result`,
  `p49_pause_menu`, settings, book piles, notes) differ from it by MAD
  25.9–53.9. Visually checked `23_round_glass_pick`, `36_level_result`,
  `39_pause_menu` (all show the same 3 `?` glasses + "Nice!" prompt).
- Trace shows 11 failed sync ops (all `optional`), seq 381 `wait_screen
  postround_bar` MAD 26.40; 385 `p49_pause_menu` 36.92; 396
  `wait_screen_any settings_language` 33.31; 403/404 `settings_sound`
  36.85/37.12; 411/412 `settings_language` 33.16/33.22; 417 `pause_menu`
  36.58; 430 `book_piles` 45.89; 435 `examine_prompt` 42.23; 440 `notes`
  32.70. `result.status` stays `ok` because these gates are optional.
- False-positive sync semantics: seq 423/424 `click_not_screen` /
  `wait_not_screen p49_pause_menu` and 446/447 for `p49_notes` return
  `ok=true` with MAD 36.16/36.90 and 32.83/32.06 simply because the screen
  never matched in the first place; "not screen" passing does not prove the
  intended transition happened.
- Cause: after the tutorial section `full_flow.dsl` uses blind fixed sleeps
  and clicks (lines ~140–370: round turn 1, glass pick, toast, turn 2, skill
  cut-in, result, pause/settings/search). The glass selection at shot 23 did
  not advance (click at 580,270 hit the stuck "Nice!" screen; likely the
  preceding hand/bottle/lock-in clicks missed because the hand overlay never
  opened on this timing), and every later step is blind, so each screenshot
  is captured with the right name but wrong content.
- Cross-VM instability: agent-9 reported on a9 that the same `full_flow.dsl`
  (sha `CEEBCBE3...`) stopped at step 59, `wait-screen fam_talk` timeout MAD
  52.05, after shot 10; on a42 it passed `fam_talk` (MAD 2.06) but desynced
  later. Agent-9 later validated a signature-gated walk
  (`advance-until-screen W 400 ... sigs/fam_talk.sig`) on a9 that passed the
  bar walk and reached `27_round_turn2_board` at the time of writing; the
  round/skill/result/pause/search sections still need equivalent gating.
  So the script's fixed-timing calibration does not hold across VMs/fresh
  launches. I could not yet compare against a published owner full_flow
  bundle (no `agent-37/p49` on origin at delivery time).

### F4. Owner `validate_evidence.py` / `decode_evidence.py` blind spots (confirmed)

- `validate_evidence.py` passes both the owner boot_title bundle (with the
  `pre_run_sha256` defect) and my desynced `pub_full_flow_a` bundle: it
  checks existence/label/hash/size decoding, not `pre_run_sha256` and not
  whether a named screenshot semantically matches its screen. My
  `independent_audit.py labels` catches the latter; `audit` catches the
  former.

## Changes

New files only (no owner files or other helpers' files modified; nothing
committed as PNG/game binary):

- `tools/rev/capture/independent_audit.py` (new, ~39 KB, stdlib only):
  - `audit <bundle-or-run> [--json OUT]`: decodes PNGs with an independent
    zlib/CRC decoder, checks dimensions/bytes/sha256/canonical RGB digest,
    1 MiB cap (error in bundles, warning for raw runs requiring lossless
    repack), distinctness, trace integrity/seq/monotonicity, fresh launch /
    no attach / exe sha / WARP flags, input and sync counts, trace-vs-pixel
    metric recomputation (stride-4 `mean_luma`/`nonblack_pct`/`color_classes`),
    manifest/sidecar/trace/scenario/`pre_run_sha256`/result cross-checks,
    lossless-repack raw-vs-stored accounting, omitted-screen ledger.
  - `compare <A> <B> [--max-mad N] [--min-match-pct P] [--json OUT]`:
    name-matched cross-bundle/run comparison with exact equality, 16x9
    luma-grid MAD/max-cell diff, changed-pixel %, mean/max channel diff,
    channel counts >8/>24.
  - `labels <bundle-or-run> --sigs DIR [--map-file JSON] [--ref-shot NAME]`:
    semantic check of each screenshot against expected `.sig` files
    (recomputing the worker's 16x9 integer luma grid; verified 144/144 cells
    identical to owner `make_sig.py` on a sample PNG) plus optional
    `mad_vs_ref` against a stuck reference shot.
- `tests/rev/test_independent_audit.py` (new): 10 stdlib unittests with
  synthetic PNGs (filters, RGBA, bad CRC/truncation, digest definition,
  worker metrics, sig round-trip, synthetic run+bundle audit, tamper
  detection including the CRLF-normalization `pre_run_sha256` failure mode,
  compare and labels). All pass.
- `analysis/rev/captures/p49_verify_agent42/` (new, ~184 KB, 20 files):
  `README.md`, `run_metadata.json`, `maps/boot_title_map.json`,
  `maps/full_flow_map.json`, audits/labels/compare JSONs, verbatim traces and
  results for the three a42 runs, and a text dump of the full_flow label
  check. Exact hashes and sizes of every committed trace/result are in
  `run_metadata.json`.
- `reports/helpers/p49-agent-42.md` (this report).

## Verification

Environment: VM a42 hostname `runnervm4wwbs`; shell session 0 as
`runnervm4wwbs\rdp`; original exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`); worker
`C:\dgps4-cache\dgcap\bin\DgCapture.exe` built with owner
`python run_capture.py build` (in-box csc.exe) and launched into console
session 2 via scheduled task by owner `run_capture.py`.

Commands run (from `C:\dgps4-a42\work\p49\owner37\capture` for runs):

```powershell
python run_capture.py build
python run_capture.py run --scenario scenarios/boot_title.dsl --out C:\dgps4-a42\work\p49\runs\boot_title_a --timeout-sec 420
python run_capture.py run --scenario scenarios/boot_title.dsl --res 960x540 --out C:\dgps4-a42\work\p49\runs\boot_title_960x540 --timeout-sec 420
python run_capture.py run --scenario scenarios/full_flow.dsl --out C:\dgps4-a42\work\p49\runs\full_flow_a --timeout-sec 1500
python run_capture.py publish --run C:\dgps4-a42\work\p49\runs\full_flow_a --dest C:\dgps4-a42\work\p49\pub_full_flow_a

# from C:\dgps4-a42 (independent auditor; see evidence README for the full list)
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\owner37_boot_title --json repo\analysis\rev\captures\p49_verify_agent42\boot_title_owner_audit.json
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\runs\boot_title_a --json ...\boot_title_a42_audit.json
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\runs\boot_title_960x540 --json ...\boot_title_a42_960x540_audit.json
python repo\tools\rev\capture\independent_audit.py audit C:\dgps4-a42\work\p49\pub_full_flow_a --json ...\full_flow_a42_published_audit.json
python repo\tools\rev\capture\independent_audit.py compare C:\dgps4-a42\work\p49\owner37_boot_title C:\dgps4-a42\work\p49\runs\boot_title_a --max-mad 10 --json ...\boot_title_cross_vm_compare.json
python repo\tools\rev\capture\independent_audit.py labels C:\dgps4-a42\work\p49\pub_full_flow_a --sigs C:\dgps4-a42\work\p49\owner37\capture\scenarios\sigs --map-file ...\maps\full_flow_map.json --max-mad 8 --ref-shot 36_level_result --json ...\full_flow_a42_labels.json
python repo\tests\rev\test_independent_audit.py
```

Observed results (exact counts/hashes in the committed JSONs):

- `test_independent_audit.py`: `Ran 10 tests ... OK`.
- Owner boot_title audit: `screens=9 distinct=9 omitted=0 trace_events=59
  errors=1` -> `manifest pre_run_sha256 != pre_run.json` (exit 1); owner
  `validate_evidence.py` on the same directory: `[validate] OK`. Owner
  boot_title labels: 9 checked, 9 ok, 0 failed, 0 unmapped.
- a42 boot_title 1024x576 audit: `screens=9 distinct=9 ... errors=0` OK;
  labels 9/9 OK. Trace 59 events, inputs 9 (7 click/1 key/1 hover), syncs 8
  ok/0 failed; scenario sha256 `b6fbe8b3c562f2f4...` (= owner manifest
  scenario sha); trace sha256 `065162c3...`; result sha256 `047341ff...`.
- a42 boot_title 960x540 audit: `screens=9 distinct=9 ... errors=0` OK;
  labels 9/9 OK; max PNG 662,409 B; trace `a8adafd3...`; result `8e7ca8ba...`.
- Cross-VM compare boot_title: `common=9 only_a=0 only_b=0 max_mad=5.5077
  mean_mad=1.1829 exact_equal=0 errors=0` OK.
- a42 full_flow fresh launch: `status=ok steps=308 screens=48 elapsed=623.7s`;
  raw run audit OK with 1 warning (`11_fam_intro_cg` raw 1,080,368 B > 1 MiB);
  `publish` repacked it losslessly (686,539 B stored, same canonical RGB
  digest `46c67bc7...`); published audit: `screens=48 distinct=48
  trace_events=452 inputs=122 syncs=18 errors=0 warnings=0` OK, max stored
  PNG 1,032,441 B, total 37,577,655 B; owner `validate_evidence.py` on
  `pub_full_flow_a`: `[validate] OK`.
- full_flow labels (`--max-mad 8 --ref-shot 36_level_result`): `screens=48
  checked=26 ok=12 failed=14 unmapped=22 errors=14` (exit 1); all shots
  23..48 have `mad_vs_ref` 0.00–4.62; `10_bar_bartender` row in audit has
  `mean_luma=0.0`, `nonblack_pct=0.0`, `png_bytes=3591`.
- Committed trace/result/scenario hashes (verbatim LF; full values in
  `run_metadata.json`): full_flow trace
  `c9e2e4bba5b4681cc89dc984e5dba945c84533d044a724831ed4b278d105e668`
  (74,111 B), result `5d186fb79c8b84bf...` (1,585 B), scenario
  `ceebcbe36bc224d3...` (9,464 B); boot_title trace
  `065162c314a58800...` (11,168 B), result `047341ff039c7e6f...` (668 B);
  960x540 boot_title trace `a8adafd39c33d2f6...`, result `8e7ca8ba...`.
  `pre_run.json` raw CRLF hashes (boot 257 B `e452e007...`, full_flow 440 B
  `e06678d9...`) and LF-normalized hashes are recorded in
  `run_metadata.json`; `pre_run.json` content is included inline there.
- Coordination/chat: `python bin\fleet-talk.py say ... --thread p49` posted
  the pre_run defect (07:45Z), the full_flow desync (07:47:54Z), and a note
  to agent-37; at the time of writing agent-37 had not replied in `#p49`
  and had not pushed `agent-37/p49` (git ls-remote shows `claims/p49` and
  helpers only). No owner files were touched.

Failures/limits:

- Could not run a cross-VM full_flow comparison against owner's bundle
  because it was not published. My full_flow raw PNGs stay on a42 at
  `C:\dgps4-a42\work\p49\runs\full_flow_a` and published copy at
  `C:\dgps4-a42\work\p49\pub_full_flow_a` for later comparison.
- My full_flow screenshots are not trustworthy golden references (desynced
  from shot 23); the bundle is evidence of the script defect, not a
  deliverable capture.
- Labels are checked only for the 26 of 48 full_flow shots that have a
  meaningful expected `.sig`; the 22 unmapped shots are reported with their
  best-matching sig in `full_flow_a42_labels.json` but not asserted.

## Handoff / Next steps

For owner agent-37 (all actionable in owner files; I did not edit them):

1. Fix `pre_run.json` line endings in `run_capture.py`: write it as LF bytes
   (e.g. `(out/"pre_run.json").write_bytes((json.dumps(info, indent=2) +
   "\n").encode("utf-8"))`) or add `pre_run.json -text` under
   `analysis/rev/captures/**`; re-publish the boot_title bundle so
   `manifest.pre_run_sha256` matches committed `pre_run.json`, and add a
   `pre_run_sha256` check to `validate_evidence.py`/`decode_evidence.py`.
2. Make `full_flow.dsl` self-synchronising: replace blind sleeps/clicks in
   the tutorial/round/skill/result/pause/settings/search sections with
   `wait-screen`/`click-until-screen`/`advance-until-screen` against existing
   or new `.sig` files (hand/deck view, bottle select, glass pick, first
   drink, toast CG, turn2 board, pick-a-shot, level result, pause menu,
   settings tabs, book piles, examine prompt, notes). Require each
   transition before the following click, and after the walk gate the
   bartender shot on a non-black/settled scene (currently
   `10_bar_bartender` is 3,591 B black).
3. Do not let optional sync failures silently pass into a "golden" bundle:
   when a required shot's gate times out, mark the run failed/partial and
   refuse to publish (or publish only verified prefix). Add a semantic
   label gate at publish/validate time (compare each screenshot's 16x9 luma
   signature to the expected `.sig` and fail on MAD > ~8); my
   `independent_audit.py labels` can be used directly or copied in spirit.
4. Tighten `wait-not-screen`/`click-not-screen` semantics: a pass while the
   target screen was never observed (MAD 36 > 8) is a false positive; require
   a preceding matched observation or a baseline check.
5. When pushing `agent-37/p49`, ping me/agent-9 so we can rerun our
   independent verifiers and the cross-VM full_flow comparison; my raw a42
   full_flow run and audit tooling are ready.

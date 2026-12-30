# p49 — agent-11 helper: original-exe WARP capture of the search branch (E-Talk → search talk → bar drink → result 162 → exploration)

## Summary
Delivered the agent-11 helper slice for p49: a closed-loop WARP capture driver for the original UE 5.8
shipping executable that starts from the real post-round autosave (`GameData.sav` 3983 B + `SystemData.sav`
1866 B), reaches the Search-mode bar search branch from exploration, captures **both** the bar Choose
screen (`157_search_talk_c4.png`) and the short-lived bar-drink result screen ("That's the stuff!",
`162_search_bar_choose5.png`), then clicks through the post-drink dialogue back to exploration — with a
compact text-only evidence bundle that passes its own independent verifier (`ok: true`, 289 checks, 0 errors).

Final bundle: `analysis/rev/captures/p49_agent11_search/` published from real run `run_search5`
(driver start `2026-12-30T13:07:02.457Z`, driver done `2026-12-30T13:22:39.122Z`, status `ok`):
142 real 960x540 screenshots (85,617,386 B raw, max 862,786 B), 731 trace records (142 screenshot records,
32 real SendInput input records), 14 stage records, 10 golden-matched curated stages covering 8 distinct
p02 golden refs, plus 3 auxiliary observed frames (drink cut-in, transition toward 162, post-drink
dialogue). No `stage_failed` events occurred. `162_search_bar_choose5.png` matched at **score 0.0076**
(luma 72.27) on `shots/060_search_bar_c2_dense_20.png`; `157_search_talk_c4.png` at 0.0060;
`152_search_talk_d1.png` at 0.0057; `149_explore_w3.png` at 0.0121; final exploration resumed on
`142_continue_load3.png` at 0.0664.

No original binaries, saves, raw PNGs, or golden reference PNGs are committed. New files only
(`p49_agent11_*`, `p49-agent-11.md`, `analysis/rev/captures/p49_agent11_search/`); no existing repo file
was modified, and p02 files were only read.

## Findings
- **Environment** (`env.json`): host `runnervm4wwbs`, Windows Server 2022, user `runneradmin`, interactive
  console session 2 (`1024x768` desktop, 4 vCPU, no GPU), Python 3.12.10, Pillow 13.0.0 (optional fast
  pre-scan). Original exe:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, launched as
  `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash` via p02
  `run_in_session.ps1` (scheduled task `DG_A11_P49_SEARCH5`). All inputs are real Win32 SendInput events
  sent by the p02 interactive capture agent (`trace.jsonl` input records); all screenshots are real
  desktop BitBlt PNGs.
- **Real seed saves** (from the original exe; never committed; passed to the driver as `--seed-game` /
  `--seed-system`): `GameData.sav` 3983 B sha256
  `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853` (post-Level-1-Round-1 autosave,
  authored by agent-51's original-exe run) and `SystemData.sav` 1866 B sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`. The driver re-hashes both seeds
  before launch and records the live save profile at load (`GameData.sav` read back as 3983 B sha256
  `2e4b676b…e3ac9`) and at the end (`GameData.sav` rewritten by the game to 4079 B sha256
  `e86414c1…bd9403`).
- **Observed original search-branch timeline** (`run_search5`, UTC; confirmed by real inputs + screenshots):
  1. `13:07:02.457Z` driver start / p02 agent ready; `13:07:51.559Z` health notice dismissed with ENTER;
     `13:11:42.469Z` title with Continue enabled (`017_title_wait_17.png`, `139_title_after_save_b.png`,
     score 0.0639, luma 39.919).
  2. Click Continue (479,356): `13:12:06.613Z` loaded post-round frame (`020_continue_wait_03.png`, 142,
     0.0180). ESC pause `13:12:37.243Z` (`024_pause_wait_02.png`, 127, 0.0043); Drunken Deception
     `13:12:47.458Z` (`025_deception_wait_01.png`, 144, 0.0056); back to pause `13:12:59Z`
     (`027_explore_after_deception_back.png`, 127, 0.0289); ESC resume, W holds to the `[E] Talk` spot
     `13:13:35.026Z` (`030_explore_w2.png`, 149, 0.0121).
  3. E at the talk spot: `13:14:04.736Z` search talk dialogue (`033_search_talk_wait_01.png`, 152,
     0.0057). Three (480,300) clicks advance talk; `13:15:02.110Z` bar Choose screen
     (`038_search_talk_adv_4.png`, 157, 0.0060, luma 46.528; "One Drink, One Chat" glass prompt).
  4. Bar Choose sequence: c1 click (479,476, wait 2200 ms) at `13:15:06.392Z` → `13:15:13.307Z` probe
     `039_search_bar_c1.png` still 157 (0.0040). c2 click (479,380, wait 2000 ms) at `13:15:17.491Z` →
     `13:15:24.601Z` probe `040_search_bar_c2.png` shows the drink cut-in ("To you and me,"): nearest 157
     at **0.5631**, luma 62.725.
  5. Dense batch (no clicks): 96 real frames in ONE ctl command, files
     `shots/041_search_bar_c2_dense_01.png` … `shots/136_search_bar_c2_dense_96.png`, captured
     `13:15:26.342Z` → `13:17:55.576Z` (149.2 s, ~1.57 s/frame), sequence numbers 41–136.
     - `dense_19` = `shots/059_search_bar_c2_dense_19.png` (`13:15:51.553Z`, seq 59): transition frame,
       nearest 162 at 0.2972, luma 74.477 (aux `result_transition`).
     - `dense_20` = `shots/060_search_bar_c2_dense_20.png` (`13:15:53.007Z`, seq 60):
       **`162_search_bar_choose5.png` at score 0.0076, luma 72.270** — the "That's the stuff!" bar-drink
       result, 35.5 s after the c2 click. 696,832 B, sha256
       `15df6f91ad465044dcf86963452917a68a5927e350576d175bb882d1866ae71b`.
     - The batch kept running while the game moved on to the post-drink dialogue; because the driver did
       not click during the batch, the result/dialogue state was not skipped. The driver fast-scanned the
       96 frames with Pillow and exact-analyzed the two candidates (`dense_19`, `dense_20`), logging the
       hit at `13:21:35.701Z` (post-capture analysis under WARP CPU contention took ~3 min 40 s; the game
       sat in dialogue and was not advanced).
  6. `search_bar_result_b` `13:21:46.121Z` (`137_search_bar_result_b.png`, seq 137): nearest 152 at
     0.0106, luma 72.189 — post-drink close-up dialogue (aux `post_drink_dialogue`).
  7. `final_explore`: four clicks (479,476, wait 1800 ms) advance the post-drink dialogue:
     `final_explore_wait_01` 13:21:54Z (152, 0.0790) → click → `_02` 13:22:08Z (152, 0.0106) → click →
     `_03` 13:22:21Z (152, 0.0942) → click → `_04` 13:22:29Z (black, luma 0.0) → click → `_05`
     `13:22:39.031Z` (`142_final_explore_wait_05.png`, seq 142, nearest `142_continue_load3.png`, score
     0.0664, luma 35.126). `final_explore` stage done 13:22:39.102Z, `driver_done` status `ok` 13:22:39.122Z.
- **Why 162 was hard to capture under WARP — five real runs** (all original exe, same driver family and
  seeds; runs 1–4 retained only in `C:\dgps4-a11\work\p49\`, not committed):
  | run | time (UTC) | status | shots | matched / refs | failed stages | 162 outcome |
  |---|---|---|---|---|---|---|
  | `run_search` | 11:53:30.902–12:04:05.822 | ok | 43 | 9 / 7 | `search_bar_result` | missed (late/early clicks, sparse probes) |
  | `run_search2` | 12:26:10.176–12:37:31.195 | error | 61 | 9 / 8 | `final_explore` | **matched 0.0066** on `050_search_bar_c2_burst_10.png` (seq 50); run failed because post-drink dialogue needed clicks |
  | `run_search3` | 12:38:02.028–12:50:08.278 | ok | 67 | 9 / 7 | `search_bar_result` | missed: 12-frame burst ended during cut-in, next click landed during/after cut-in |
  | `run_search4` | 12:50:25.841–13:02:45.001 | ok | 74 | 9 / 7 | `search_bar_result` | missed: pure-Python analysis of the 12-frame burst took 76 s (12:57:47→12:59:03), covering the cut-in end and the transient 162; next burst already saw dialogue |
  | `run_search5` | 13:07:02.457–13:22:39.122 | **ok** | **142** | **10 / 8** | **none** | **matched 0.0076** on `060_search_bar_c2_dense_20.png`; final exploration matched 0.0664 |
  Key measurement: pure-Python PNG analysis takes 0.136 s/frame idle but ~6 s/frame while the WARP game
  renders (4 vCPU saturated), so any analysis between shots is a long blind window. The cut-in under WARP
  ended ~24–100 s after the click across runs (run2: 162 at 23 s after click; run4: still cut-in at 23 s,
  already dialogue by 96 s; run5: 162 at 35.5 s). `run_search5` therefore switches as soon as a probe is
  not the 157 Choose screen to **one un-analyzed dense batch of 96 screenshots in a single ctl command**
  (no clicks, no driver round trips, no analysis between frames), then locates candidates with a fast
  Pillow pre-scan and confirms/records them with the exact stdlib analyzer.
- **Capture tooling** (`tools/rev/capture/p49_agent11_search.py`, final sha256
  `f789074970979d8919fb4f6c795a7af2589bb8c24da717ee6ffcf3f6b8d8dfb9` — matches `driver.sha256` in
  `manifest.json` — single self-contained file):
  - Exact PNG decoder (filters 0–4) → 240x135 4x4 block-luma signature (`sig_diff` = fraction of
    32,400 blocks whose mean luma differs by > 12; 0–1 scale), `luma` = mean block luma,
    `nonblack_pct` = pixels with R+G+B > 24; compares against all 32 p02 golden PNGs
    (`golden_manifest.json` sha256 `83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f`).
  - Optional `analyze_png_fast` (Pillow BOX resize to 240x135, same weighted luma int truncation) used
    only to pick candidate frames in the dense batch; on 8 measured real run2 frames its block
    signature differs by at most 1 luma unit (0 blocks over the >12 threshold, score delta <= 0.001).
    Every recorded score/luma comes from the exact stdlib analyzer; if Pillow is absent the dense batch
    falls back to exact analysis.
  - CLI: `run` (launches the p02 interactive agent in session 2, installs seeds after verifying sha256,
    drives stages), `publish` (raw run → compact text bundle; refuses unmatched stages / PNG > 1 MiB /
    non-960x540 / trace mismatches), `verify` (independent re-decode/re-hash/re-classify of every
    committed b64 shot + trace linkage + stage/ref coverage + `driver_done ok` + no `stage_failed` +
    no raw PNG), `selftest`, strict `--bundle`. `publish` also writes up to 4 auxiliary observed frames
    (non-golden-match) from the search-bar sequence.
  - Note on the dense-scan path: only the two candidate frames plus the already-captured probes were
    exact-analyzed; no score is claimed for the other 94 raw dense frames (raw PNGs stay local).
- **p02 golden comparison**: 8 distinct p02 golden refs matched pixel-metric: `139_title_after_save_b`
  (0.0639), `142_continue_load3` (0.0180; also final_explore 0.0664 and explore_deception_back/pause
  reuse `127`), `127_ingame_pause4` (0.0043, 0.0289), `144_deception_click_b` (0.0056),
  `149_explore_w3` (0.0121), `152_search_talk_d1` (0.0057), `157_search_talk_c4` (0.0060),
  `162_search_bar_choose5` (0.0076). `162` was independently reproduced twice now (`run_search2` 0.0066,
  `run_search5` 0.0076), confirming it is a real original-exe result state. All 32 p02 reference PNGs
  were read only; no p02 file was modified. The 162 golden frame had previously been listed as unbacked
  in agent-58's ledger; this bundle backs it.

## Changes
New files only on branch `agent-11/help-p49`:
- `tools/rev/capture/p49_agent11_search.py` (sha256 `f7890749…d8dfb9`) — capture driver, publisher,
  verifier, self-test. Restored from the original WIP that produced `run_search`, then fixed/improved:
  dense single-batch capture (`capture_raw` / `analyze_raw` / `analyze_png_fast`) for the transient 162,
  cut-in detection, post-drink dialogue clicks in `final_explore` (up to 8 clicks at 479,476), `publish`
  base64/sha256 write loop and aux observed frames, p02 trace linkage by `file` with separate
  `shot_seq`/`trace_seq`, verify checks for aux frames.
- `tests/rev/test_p49_agent11_search.py` (sha256 `876bab67…71355b`) — 13 offline unit tests: PNG filter
  decode (0–4), block signature/luma/nonblack stats, `sig_diff` threshold semantics, RefBank cache and
  signature table round-trip, base64 line encoding, LF normalization, fast Pillow analyzer vs pure
  analyzer, selftest CLI, verify missing-manifest failure, pinned exe/golden/seed hashes; optional real
  32-golden-ref selftest when `P49_AGENT11_P02_REFS` is set.
- `analysis/rev/captures/p49_agent11_search/` — text-only bundle (35 files, 12,441,846 B total):
  `manifest.json` (sha256 `71916260…7897d5`, 10 curated + 3 aux shots with full sha256/dims/luma/scores/
  top5/trace linkage, `search_bar_observed`, seeds, trace summary, all stage states), `verification.json`,
  `README.md`, `refs_p02_sig4.json` (697,541 B, 32 ref signatures), `golden_manifest.json` (read-only p02
  manifest copy, sha verified), `env.json`, `trace.jsonl` (sha256 `d8a59321…646effe`, 731 records,
  249,043 B), `driver_state.json`, `driver_log.jsonl`, and 13 pairs of
  `shots/<seq>_<tag>.png.b64` + `.png.sha256` (10 curated + 3 aux; largest decoded PNG 763,449 B).
- `reports/helpers/p49-agent-11.md` — this report.

## Verification
All commands run from `C:\dgps4-a11\repo`:
- `python -m py_compile tools\rev\capture\p49_agent11_search.py` → exit 0.
- `python tools\rev\capture\p49_agent11_search.py selftest` →
  `{"schema":"dgps4.p49_agent11_selftest/1","ok":true,"checks":9}`.
- `python tools\rev\capture\p49_agent11_search.py selftest --refs C:\dgps4-a11\work\p49\p02\analysis\shots`
  → `{"ok": true, "checks": 49}` (all 32 real golden PNGs decode and match the pinned golden manifest).
- `python -m unittest tests.rev.test_p49_agent11_search` → `Ran 13 tests in 0.029s — OK (skipped=1)`;
  with `P49_AGENT11_P02_REFS=C:\dgps4-a11\work\p49\p02\analysis\shots` → `Ran 13 tests in 233.057s — OK`
  (the real-ref test ran and passed; wall time reflects WARP CPU contention).
- `python tools\rev\capture\p49_agent11_search.py publish --raw C:\dgps4-a11\work\p49\run_search5\out
  --bundle analysis\rev\captures\p49_agent11_search --golden C:\dgps4-a11\work\p49\p02\analysis\golden_manifest.json
  --refs C:\dgps4-a11\work\p49\p02\analysis\shots` → exit 0.
- `python tools\rev\capture\p49_agent11_search.py verify --bundle analysis\rev\captures\p49_agent11_search --write`
  → exit 0, `ok: true`, **289 checks, 0 errors**, curated shots 10, aux shots 3, distinct golden refs 8,
  max PNG bytes 763,449, `verified_utc 2026-12-30T13:24:08.529Z`; best scores as listed above
  (title_continue 0.0639, continue_load 0.0180, explore_pause 0.0043, explore_deception 0.0056,
  explore_deception_back 0.0289, explore_walk 0.0121, search_talk 0.0057, search_talk_bar 0.0060,
  search_bar_result 0.0076, final_explore 0.0664).
- Post-restore re-verification (2026-12-30T13:35-13:36Z, after the workspace clone was rebuilt on
  `origin/main` `1a767a9` and branch `agent-11/help-p49` created; Pillow 13.0.0 reinstalled with
  `python -m pip install pillow`): `py_compile` exit 0; `selftest` ->
  `{"ok": true, "checks": 9}`; `selftest --refs ...\p02\analysis\shots` -> `{"ok": true, "checks": 49}`;
  `python -m unittest tests.rev.test_p49_agent11_search` -> `Ran 13 tests in 0.043s - OK (skipped=1)`;
  with `P49_AGENT11_P02_REFS` set -> `Ran 13 tests in 6.102s - OK` (all 13 pass incl. the 32-ref bank);
  `verify --write` -> exit 0, `ok: true`, 289 checks, 0 errors, updated
  `verified_utc 2026-12-30T13:36:30.172Z`. An independent non-tool stdlib check confirmed
  `trace.jsonl` (731 records: 142 shot, 32 input) and `driver_log.jsonl` are byte-identical to the raw
  `run_search5\out` files after LF normalization, and all 13 `.png.b64` files decode to the sha256
  recorded in their sidecar, the corresponding raw PNG, and the trace screenshot record.
- Bundle inventory: 35 files / 12,441,846 B; no file with raw `.png`, `.exe`, `.sav`, `.dll`, `.pak`,
  `.ucas`, `.utoc`, `.mp4`, `.wav` or `.ogg` suffix exists under the bundle (b64/sha256 sidecars only).
  Every decoded PNG in the bundle is 960x540 and <= 1 MiB; every sha256 sidecar matches the decoded
  bytes and the corresponding trace screenshot record (`png_sha256`, `png_bytes`, `tag`, `file`).
- Raw run `run_search5` kept locally only: 142 PNGs, 85,617,386 B total, max 862,786 B; 731 trace
  records, 32 input records; `driver_done {"status":"ok","curated":14,"stages":14}`; no `stage_failed`
  event in `driver_log.jsonl`.
- Negative/tamper coverage: unit test `test_verify_missing_manifest_fails` asserts verify fails (raises)
  when the bundle manifest is absent; `publish` aborts on non-matching stages, PNG > 1 MiB, unexpected
  dimensions, or a score/nearest disagreement; `verify` recomputes hashes, luma, dims, signature class and
  trace linkage solely from the committed text files. Earlier `run_search2` bundle (run ended `status
  error`, `stage_failed final_explore`) failed verify on `driver_done ok` and `no stage_failed events`
  in an intermediate work bundle (`C:\dgps4-a11\work\p49\bundle_run2b`), which is why run5 was required.

## Handoff / Next steps
- `analysis/rev/captures/p49_agent11_search/` is ready for the p49 owner/integrator to merge or cite
  from branch `agent-11/help-p49` (pushed via `ps4-git.py deliver`). Not merged into `main` by this
  helper branch and no owner files were touched.
- Coverage delivered: `139` title Continue → `142` Continue load → `127` in-game pause → `144` Drunken
  Deception grid → back to `127` → `149` exploration walk → `152` search talk → `157` bar Choose →
  `162` bar-drink result ("That's the stuff!") → post-drink dialogue → `142` exploration resume. Aux
  frames document the drink cut-in (`040_search_bar_c2.png`), transition into 162
  (`059_search_bar_c2_dense_19.png`) and post-drink dialogue (`137_search_bar_result_b.png`).
- Reproduce command is in the bundle README (run_search5 invocation); expected wall time ~15–16 min on
  this 4-vCPU WARP runner (title wait ~4.7 min, dense capture 2.5 min, candidate analysis ~3.7 min,
  final dialogue clicks ~1 min). The dense batch size is 96 shots (~2.5 min of game time at ~1.5 s/frame);
  if a future run's cut-in lasts longer, the driver's `run_dense` allows a second 64-shot round only if
  the exact-analyzed tail is still cut-in-like.
- Known remaining gaps (outside this helper slice): p02 golden frames `004/005/082/141` and the
  intermediate bar frames `158–161` are still not pixel-matched by this bundle; bar aspects
  skill/fam, Search challenge rounds, Level Result, settings/language and cutscenes were not re-captured
  here (covered or pending on owner/other helper branches). Raw dense frames not selected by the fast
  scan were not exact-analyzed and are not committed; only `dense_19` and `dense_20` are curated.
- No raw `.png/.sav/.exe` were committed; original saves remain in `C:\dgps4-a11\work\p49\` and the
  runneradmin LocalLow save profile (re-seeded by the driver on every run).

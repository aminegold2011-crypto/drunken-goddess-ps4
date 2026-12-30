# p49 — Agent-51 helper: reproducible WARP capture automation (fresh replay + seeded Continue late flow)

## Summary

Delivered two reproducible capture drivers and two compact, text-only evidence bundles
for the **original shipping exe** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
running at 960x540 under D3D11 WARP (`-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`,
interactive console session 2, runneradmin, `runnervm4wwbs`, Windows-2022Server-10.0.20348-SP0):

1. **Fresh-launch replay** (`tools/rev/capture/p49_agent51_replay.py`) — launches the p02
   interactive capture agent via `run_in_session.ps1`, replays p02 golden inputs behind
   sig-gated waits, and classifies every live frame against the 32 p02 golden reference PNGs
   (4x4 block-luma signature). Raw run `tools_tmp/p49run_fresh/out` (08:46:02Z–09:39:02Z):
   911 trace records, 95 raw screenshots, 112 real SendInput records, 45 recorded stages
   through `turn2_pick_a_shot_settled`.
   Bundle `analysis/rev/captures/agent51/fresh`: **14 distinct curated screenshots**
   (10 golden-ref matched + 4 live-only), all 960x540, decoded PNG total 6,858,558 B,
   base64 9,265,093 B, max PNG 847,175 B (< 1 MiB).
2. **Seeded-save Continue late-flow** (`tools/rev/capture/p49_agent51_continue.py`) —
   installs a real in-game autosave written by the original game at Level 1 Round 1 Turn 1
   (`GameData.sav` 2190 B sha256 `03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193`,
   `SystemData.sav` 1866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`;
   seeds not committed), fresh-launches the exe, clicks Continue and follows a sig-gated
   path with region classifiers (`choose` / `turn2_board` / `pick_shot`). Raw run
   `tools_tmp/p49run_cont/out` (10:56:02Z–11:30:04Z): 705 trace records, 87 raw screenshots,
   68 SendInput records, 16 recorded stages.
   Bundle `analysis/rev/captures/agent51/continue`: **16 distinct curated screenshots**
   (11 golden-ref matched + 5 live-only), decoded PNG total 8,947,936 B, base64
   12,087,592 B, max PNG 884,408 B (< 1 MiB).

Combined: **30 distinct curated screens, 21 golden-reference matches**, covering boot
Language Select, boot videos/title, title settings (General/Language), New Game difficulty,
opening story cutscene + skip dialog, Fam intro walk, bar round (Turn 1 idle/View Hand),
drink selection, first drink, Turn 2 View Hand, Pick-a-Shot, in-round pause, in-game
settings (General/Sound/Language), LEVEL result popup and LEVEL stats screen.

Honest gaps in my run: the post-round return-to-title confirm (`137`), title-after-save
(`139` from post-round), Continue-to-exploration (`142`), and the search branch
(`149/152/157/162`) were **not captured** — see Findings/Handoff (agent-33's seeded-save
route covers those; my game session was gone at 11:30:59Z before the resumed search run
could proceed).

## Findings

- **Fresh replay** (raw `trace.jsonl` sha256 `7988a08e25b714fedfe724ab3bda3f8684d54fcffc55b1e0b7d16c135bbc0e28`;
  record types: `95 screenshot`, `112 input`, `233 ctl_step`, `228 step_begin`, `228 step_end`,
  `10 marker`, `2 session_start`, `process_launch/window_found/window_positioned` 1 each).
  Curated golden-ref scores (4x4 block-luma sig distance with the p49 threshold 0.20):
  `language_select` vs `002_probe_02.png` 0.0169; `boot_video_and_title` vs `006_video_05.png`
  0.0694; `title_settings_general` vs `010_settings_from_title.png` 0.0061;
  `title_settings_language` vs `012_settings_language.png` 0.0018; `newgame_difficulty` vs
  `014_after_newgame_click.png` 0.0; `story_cutscene_1` vs `018_story_a1.png` 0.0;
  `story_skip_dialog` vs `021_after_skip_story.png` 0.0; `fam_intro_walk` vs `030_walk_03.png`
  0.071; `bar_round_idle` vs `057_bar_idle_1.png` 0.0932; `drink_choose` vs
  `086_drink_choose_mid.png` 0.073. Live-only frames: boot logo video frame (no ref),
  `tutorial_drink_event`, `turn2_view_hand` (nearest `094_turn2_viewhand.png` 0.0984),
  `turn2_pick_a_shot` (Turn 2 "Pick a Shot!" screen, no golden ref in p02).
- **Slow WARP timings**: a BitBlt+classify probe costs ~3–8 s; UMG sometimes drops a click
  sent in the same frame as the cursor move (driver sends explicit move + 700 ms hover
  before click). WARP popups/cutscenes need extra advance clicks; the replay driver keeps
  full polling budgets, replays golden inputs once if the frame is still the previous anchor,
  and retries the last input. Empty-screen waits were extended to 45–120 s.
- **Continue route** (raw `trace.jsonl` sha256 `2fa91e578cb3c0ac5ef1d9c0a0d905cc76fc68b0984b754f86bef394a782a791`;
  record types: `87 screenshot`, `68 input`, `181 ctl_step`, `181 step_begin`, `181 step_end`,
  `2 marker`, `2 session_start`, process/window records 1 each). Golden-ref scores:
  `seed_title_continue` vs `139_title_after_save_b.png` 0.0546; `continue_bar_round1` vs
  `058_bar_viewhand.png` 0.0876 and `_b` 0.0918; `ingame_pause_menu` vs `127_ingame_pause4.png`
  0.0491; `ingame_settings_general` vs `129_ingame_settings2.png` 0.033; `ingame_settings_language`
  vs `012_settings_language.png` 0.0516; `bar_resumed` vs `057_bar_idle_1.png` 0.1072;
  `drink_select` vs `086_drink_choose_mid.png` 0.061; `turn2_viewhand` vs
  `094_turn2_viewhand.png` 0.195; `level_popup` vs `118_after_fade.png` 0.0;
  `level_stats_screen` vs `121_after_level_ok2.png` 0.01. Live-only: `ingame_settings_sound`,
  `back_to_pause` (127-nearest 0.0734), `pause_closed`, `turn2_board_ready`,
  `turn2_after_viewhand_back`.
- **Post-round autosave is real**: at 11:27:44Z the original game rewrote
  `C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\GameData.sav`
  to 3983 B, sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`
  (not committed). This is the seed for the remaining post-round/search stages.
- **Post-round exploration frame**: after the LEVEL stats OK click (479,367) the game faded
  and loaded exploration; raw probes 079–087 are nearest `142_continue_load3.png` at
  0.1813–0.1938 (next best candidate > 0.51). The initial 0.12/0.18 gate rejected it, so the
  `post_round_explore` stage was not recorded; the driver now accepts 142/149 at <= 0.25 and
  has resume-safe per-sub-stage gates (`turn2_viewhand`, `turn2_glass_selection`,
  `level_popup`, `level_stats_screen`, `post_round_explore`) and a `Cont.wait` that uses the
  full deadline (probes cost 3–8 s each). Before the resumed run could capture it, the
  game + interactive agent processes were no longer running at 11:31:00Z (unanswered
  `command.json`, no `result_150.json`), so the resume was stopped.
- The p02 capture harness and golden references come from branch `agent-6/p02`
  (`golden_manifest.json` sha256 `83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f`,
  32 reference PNGs) and are kept out of this branch (git-excluded locally; not committed).

## Changes

All files are new on branch `agent-51/help-p49` (no existing/owner/other-helper files touched):

- `tools/rev/capture/p49_agent51_replay.py` — fresh-launch state-checked WARP replay driver
  (boot black → Language Select → boot video/title → title settings General/Language →
  New Game difficulty → story quote → skip dialog → Fam walk → event skip → tutorial drink →
  bar round idle → View Hand → Change/Lock In → drink selection → first drink → Turn 2
  View Hand → Pick-a-Shot), with 4x4 block-luma classifier, full-budget probes, anchored
  input replay with recovery, JSONL driver log/state, and raw p02 trace output.
- `tools/rev/capture/p49_agent51_continue.py` — seeded-save Continue late-flow driver
  (title Continue → bar round 1 → in-round pause → settings General/Sound/Language → resume →
  drink select → Turn 2 board → View Hand → skill pick → LEVEL popup → LEVEL stats →
  post-round exploration; post-round pause → Drunken Deception → Title confirm → Continue →
  exploration → walk/W → E Talk → search bar choose sequence), resume-safe stage gates,
  relaxed post-round exploration gate, pure-stdlib PNG decode/metrics.
- `tools/rev/capture/p49_agent51_publish.py` — publishes a raw run into a text-only bundle:
  exact base64 PNGs (`shots/<name>.png.b64`, 76-col) + `.sha256` sidecars, unmodified
  `trace.jsonl`, `env.json`, `driver_log.jsonl`, `driver_state.json`, `golden_manifest.json`
  (schema `dgps4.agent51.p49_manifest/2`, driver auto-detected from `driver_log.jsonl`),
  `golden_manifest_p02_source.json`, `golden_refs_used.json`, `verification.json`, `README.md`;
  fails on sha/dims/size/trace mismatches or any PNG > 1 MiB.
- `tools/rev/capture/p49_agent51_verify.py` — self-contained bundle verifier (decodes every
  `.b64`, checks sidecar, manifest sha256/bytes/dims, trace screenshot record at `trace_seq`,
  frame sha, <= 1 MiB, distinctness, 960x540, no raw `.png`, p02 source sha/32 refs).
- `analysis/rev/captures/agent51/README.md` — bundle index, decode instructions, scores, gaps.
- `analysis/rev/captures/agent51/fresh/` — 37 files, 9,837,294 B (14 screenshots text bundle).
- `analysis/rev/captures/agent51/continue/` — 41 files, 12,602,425 B (16 screenshots text bundle).
- `reports/helpers/p49-agent-51.md` — this report.

## Verification

Commands run from `C:\dgps4-a51\repo`:

- `python -m py_compile tools\rev\capture\p49_agent51_continue.py p49_agent51_replay.py p49_agent51_publish.py p49_agent51_verify.py` → OK.
- `python tools\rev\capture\p49_agent51_publish.py --raw C:\dgps4-a51\tools_tmp\p49run_fresh\out --bundle analysis\rev\captures\agent51\fresh --golden-manifest analysis\rev\captures\golden_manifest.json --select "language_select,video:first,boot_video_and_title,title_settings_general,title_settings_language,newgame_difficulty,story_cutscene_1,story_skip_dialog,fam_intro_walk,tutorial_drink_event,bar_round_idle,drink_choose,turn2_view_hand,turn2_pick_a_shot"`
  → `curated_screenshots=14, distinct_states=14, distinct_frame_hashes=14, curated_png_total_bytes=6858558, curated_b64_total_bytes=9265093, ok=true`.
- `python tools\rev\capture\p49_agent51_verify.py --bundle analysis\rev\captures\agent51\fresh`
  → exit 0, `"ok": true`, summary `curated=14, distinct_states=14, total_decoded_bytes=6858558, max_decoded_bytes=847175`.
- `python tools\rev\capture\p49_agent51_publish.py --raw C:\dgps4-a51\tools_tmp\p49run_cont\out --bundle analysis\rev\captures\agent51\continue --golden-manifest analysis\rev\captures\golden_manifest.json --extra-stages "ingame_settings_sound,back_to_pause,pause_closed,turn2_board_ready,turn2_after_viewhand_back"`
  → `curated_screenshots=16, distinct_states=15, distinct_frame_hashes=16, curated_png_total_bytes=8947936, curated_b64_total_bytes=12087592, ok=true`.
- `python tools\rev\capture\p49_agent51_verify.py --bundle analysis\rev\captures\agent51\continue`
  → exit 0, `"ok": true`, summary `curated=16, distinct_states=15, total_decoded_bytes=8947936, max_decoded_bytes=884408`.
- Negative test: copied the fresh bundle to a temp dir, flipped one base64 char of the first
  `.b64`, ran the verifier → exit 1 with
  `decoded sha ... != manifest ...`, `b64 file sha mismatch`, `sidecar sha mismatch`,
  `decoded PNG invalid: not a PNG`.
- Shared p02 schema cross-check: materialized the committed `.png.b64` files of both bundles into
  temp dirs (`tools_tmp/schema_validate/{fresh,continue}`, with temp manifest `file` fields pointing
  at the decoded `.png` names; committed files unmodified) and ran p02's
  `python tools/rev/capture/validate_capture.py <tempdir>` (with `jsonschema 4.26.0` installed):
  fresh → `records=911 screenshots_present=14 curated=14 errors=0` (exit 0);
  continue → `records=705 screenshots_present=16 curated=16 errors=0` (exit 0). So every trace
  record validates against `schemas/rev/capture_trace.schema.json`, env validates, and every
  curated entry hash/bytes/dims matches its screenshot record.
- `git status --short -uall` lists only the new files above (p02 harness/reference PNGs are
  git-excluded locally, raw PNGs stay in `tools_tmp/` outside the repo).

## Handoff / Next steps

- Owner agent-37 can run or cite this branch (`agent-51/help-p49`) and the two bundles:
  - Fresh replay: `python tools\rev\capture\p49_agent51_replay.py --launch --out <raw_out> --ctl <ctl_dir>`
  - Late flow: `python tools\rev\capture\p49_agent51_continue.py --launch --out <raw_out> --ctl <ctl_dir> --seed-game <GameData.sav> --seed-system <SystemData.sav>`
  - Publish/verify: `p49_agent51_publish.py --raw <raw_out> --bundle <bundle> --golden-manifest analysis\rev\captures\golden_manifest.json` then `p49_agent51_verify.py --bundle <bundle>`.
- To capture the remaining screens (post-round pause/deception/Title confirm/Continue/search):
  the original game's post-round autosave is on a51 at
  `C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\GameData.sav`
  (3983 B, sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`) with
  `SystemData.sav` (1866 B, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`).
  Either (a) add a short stage that clicks Continue on the title with those seeds and then
  calls `stage_post_round_to_search(cont)` (this is the fastest route, ~7 min on slow WARP),
  or (b) rerun the full seeded flow `--stage boot,pause,round,search` with the current driver
  on a fresh VM session (~20 min; post-round gate now 0.25 and sub-stages resumable).
- Existing independent coverage for the same late-flow screens is in agent-33's seeded-save
  bundle (17/17 anchors, 112 shots) and agent-21's replicate; my bundles add the fresh-launch
  bar/drink/Turn-2 path and independently measured text-only evidence.

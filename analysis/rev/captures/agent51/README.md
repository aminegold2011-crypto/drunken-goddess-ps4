# Agent-51 / p49 capture bundles (text-only, original exe under D3D11 WARP)

Two independent captures of the original shipping exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
launched with `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`
on the interactive console session (runneradmin, 1024x768 desktop, WARP, no GPU).
Screenshots are 960x540 BitBlt frames from the p02 interactive capture agent.
Raw `.png` files stay outside the repo; each bundle stores only the curated
screenshots as exact base64 text (`shots/<name>.png.b64` + `.png.sha256`),
the unmodified `trace.jsonl`, `driver_log.jsonl`, `driver_state.json`,
`golden_manifest.json`, `golden_refs_used.json`, `verification.json` and `README.md`.

## `fresh/` — fresh-launch state-checked replay

- Driver: `tools/rev/capture/p49_agent51_replay.py` (launches the p02 interactive agent via `run_in_session.ps1`, fresh user data; replays p02 golden inputs between sig-gated anchors and classifies live frames against the 32 p02 golden reference PNGs with the 4x4 block-luma signature).
- Raw run: `tools_tmp/p49run_fresh/out` (2026-12-30 08:46:02Z – 09:39:02Z).
- Trace: 911 records (`95 screenshot`, `112 input`, `233 ctl_step`, `228 step_begin/end`, `10 marker`, `2 session_start`), sha256 `7988a08e25b714fedfe724ab3bda3f8684d54fcffc55b1e0b7d16c135bbc0e28`.
- Recorded driver stages: 45 (through `turn2_pick_a_shot_settled`).
- Curated bundle: 14 distinct screens/states/frame hashes, 10 golden-reference matches (`language_select` 0.0169, `boot_video_and_title` 0.0694, `title_settings_general` 0.0061, `title_settings_language` 0.0018, `newgame_difficulty` 0.0, `story_cutscene_1` 0.0, `story_skip_dialog` 0.0, `fam_intro_walk` 0.071, `bar_round_idle` 0.0932, `drink_choose` 0.073) plus 4 live-only frames (boot logo video frame, `tutorial_drink_event`, `turn2_view_hand` 094-nearest 0.0984, `turn2_pick_a_shot`).
- Decoded PNG total 6,858,558 B; base64 text 9,265,093 B; largest decoded PNG 847,175 B (< 1 MiB).

## `continue/` — seeded-save "Continue" late-flow capture

- Driver: `tools/rev/capture/p49_agent51_continue.py` (fresh-launches the original exe after installing a real in-game autosave written by the original game at Level 1 Round 1 Turn 1, then clicks Continue and follows a sig-gated route with region classifiers for the 3-glass Choose / Turn 2 board / Pick-a-Shot screens).
- Seed saves (not committed, game runtime data): `GameData.sav` 2190 B sha256 `03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193`; `SystemData.sav` 1866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`.
- Raw run: `tools_tmp/p49run_cont/out` (2026-12-30 10:56:02Z – 11:30:04Z; the driver was resumed twice across slow-WARP waits).
- Trace: 705 records (`87 screenshot`, `68 input`, `181 ctl_step`, `181 step_begin/end`, `2 marker`, `2 session_start`), sha256 `2fa91e578cb3c0ac5ef1d9c0a0d905cc76fc68b0984b754f86bef394a782a791`.
- Recorded driver stages: 16, all curated (11 golden-reference matches: `seed_title_continue` 139 = 0.0546, `continue_bar_round1` 058 = 0.0876, `continue_bar_round1_b` 058 = 0.0918, `ingame_pause_menu` 127 = 0.0491, `ingame_settings_general` 129 = 0.033, `ingame_settings_language` 012 = 0.0516, `bar_resumed` 057 = 0.1072, `drink_select` 086 = 0.061, `turn2_viewhand` 094 = 0.195, `level_popup` 118 = 0.0, `level_stats_screen` 121 = 0.01; plus 5 live-only: `ingame_settings_sound`, `back_to_pause`, `pause_closed`, `turn2_board_ready`, `turn2_after_viewhand_back`).
- Decoded PNG total 8,947,936 B; base64 text 12,087,592 B; largest decoded PNG 884,408 B (< 1 MiB).
- The original game wrote its post-round autosave when the round ended: `GameData.sav` became 3983 B, sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853` (mtime 11:27:44Z; not committed).

### Observed but not completed in `continue/`

After `level_stats_screen` OK (click 479,367) the game faded out and loaded the
post-round exploration frame; probes 079–087 in the raw trace are nearest
`142_continue_load3.png` at 0.1813–0.1938 (next candidate > 0.51), which is
slightly above the original 0.12/0.18 gate, so the `post_round_explore` stage
was not recorded before the driver stopped. The driver now accepts
`142/149` within 0.25 for that screen and has resume-safe sub-stage gates for
`turn2_viewhand`, `turn2_glass_selection`, `level_popup`, `level_stats_screen`
and `post_round_explore`. The interactive game and capture agent were no longer
running when the next driver invocation started at 11:31:00Z, so the following
screens were not captured in this run and remain for the follow-up run seeded
with the 3983 B post-round `GameData.sav` (or agent-33's full route):
post-round pause, Drunken Deception, Title Screen confirm, return-to-title,
Continue -> exploration, and the search (E -> Talk -> bar choose) branch
(`127/144/137/139/142/149/152/157/162`).

## Verify

```bash
python tools/rev/capture/p49_agent51_verify.py --bundle analysis/rev/captures/agent51/fresh
python tools/rev/capture/p49_agent51_verify.py --bundle analysis/rev/captures/agent51/continue
```

Both return exit code 0 and `"ok": true` (decodes every `.b64`, checks sidecar,
manifest sha256/bytes/dims, trace screenshot record at `trace_seq`, <= 1 MiB,
distinctness, and the trace sha256).

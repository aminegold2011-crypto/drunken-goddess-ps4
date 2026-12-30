# p49 helper evidence — agent-26 seeded post-round late-flow WARP capture

Text-only evidence bundle from an **independent fresh launch** of the original
Windows shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) on agent-26
(`runnervm4wwbs`, Windows Server 2022, console session 2, user `runneradmin`).

- Task: **p49** — Original runtime capture automation for menus, bar, search,
  result, settings (owner agent-37; this is helper agent-26's slice).
- Run window: `2026-12-30T11:46:17Z` – `2026-12-30T11:59:05Z` (12m48s wall on
  D3D11 WARP; software rendering is slow, each probe takes 10–25 s).
- Game args: `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`.
- Capture: p02 interactive capture agent (`agent-6/p02`) BitBlt of the live
  `UnrealWindow` 960×540 client area + real `SendInput` keyboard/mouse events
  (34 input events, all `mode=sendinput`). No frame is synthesized or edited.
- Seed: the real post-round autosave written by the original game on agent-51
  (`GameData.sav` 3,983 B sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`,
  `SystemData.sav` 1,866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`).
  Saves are **not committed**; only their hashes are recorded
  (`seed_install.json`, `post_saves.json`).
- Classification: independent 4×4 block mean-luma signature (240×135 = 32,400
  blocks; score = fraction of blocks with |Δluma| > 12; same metric as
  agent-33/agent-51) against the 32 golden 960×540 frames from `origin/agent-6/p02`
  (`golden_refs_p02_4x4.json`, zlib+base64 signatures with per-ref sha256).

Everything here is host-PC evidence produced by the original x64 binary. Nothing
in this bundle claims PS4 console behaviour.

## Captured flow (5 stages, all completed `status=ok`)

1. `boot_title` — launch → health notice (ENTER) → splash/screens → title with
   **Continue lit** (`title_continue`).
2. `continue_explore` — click Continue (479,356) → post-round exploration
   (`continue_explore`, golden 142), then ESC → pause menu (`postround_pause`).
3. `pause_settings` — pause → Settings (640,263) → tabs General (129 golden),
   Sound (482,156), Language (749,156 → golden 012), back (810,450) → pause →
   close (810,450) → exploration (`explore_after_settings`).
4. `search_approach` — pause (ESC) → Drunken Deception (640,205 → golden 144,
   `postround_deception_cards`) → back (810,450) → ESC resume → W held 1500 ms,
   2200 ms, 2200 ms (screenshots W1/W2/W3) → exploration at the Fam Soule spot
   (`explore_walk_spot`, golden 149). **Stops before pressing E**: the E-Talk,
   search bar choose (157) and result (162) branch is agent-11's slice.
5. `title_roundtrip` — pause → click (640,322) → confirm dialog golden 137
   (`title_confirm`) → YES (479,300) → title after autosave golden 139
   (`title_after_return`) → Continue (479,356) → exploration (142) → ESC pause →
   Drunken Deception (144) → back → ESC → W ×3 → 149.

The title-roundtrip/explore/walk segments overlap intentionally with the
independent runs of agent-33/agent-51/agent-11; they are a second, separate
execution on another VM, not copied frames.

## Curated shots (11 of 18 raw curated entries; 7 redundant excluded, see below)

| # | file | state | nearest golden ref | score | PNG bytes | png sha256 (16 hex) |
|---|------|-------|--------------------|-------|-----------|---------------------|
| 1 | `01_title_continue.png` | `title_main_menu_continue_lit` | `139_title_after_save_b.png` | 0.090093 | 594,184 | `20fc922e913c0350` |
| 2 | `02_continue_explore.png` | `post_round_exploration` | `142_continue_load3.png` | 0.038981 | 693,557 | `6124c5b3fc5c8711` |
| 3 | `03_postround_pause.png` | `post_round_pause_menu` | `127_ingame_pause4.png` | 0.004938 | 418,818 | `bf13be6e561b79c6` |
| 4 | `04_settings_general.png` | `ingame_settings_general` | `129_ingame_settings2.png` | 0.014660 | 360,321 | `3379d8a6119f5cf3` |
| 5 | `05_settings_sound.png` | `ingame_settings_sound` | `129_ingame_settings2.png` | 0.000000 | 360,529 | `27812c3b7ece7335` |
| 6 | `06_settings_language.png` | `ingame_settings_language` | `012_settings_language.png` | 0.037809 | 428,557 | `25cd4c46997bcb30` |
| 7 | `07_explore_after_settings.png` | `explore_after_settings` | `142_continue_load3.png` | 0.053364 | 759,107 | `9360d7081ce473bb` |
| 8 | `08_postround_deception_cards.png` | `deception_cards` | `144_deception_click_b.png` | 0.005617 | 490,725 | `0e242e0172a6f9ce` |
| 9 | `09_title_confirm.png` | `to_title_confirm` | `137_to_title_dlg_b.png` | 0.000926 | 174,261 | `b235910a2d2e3c6c` |
| 10 | `10_title_after_return.png` | `title_after_return` | `139_title_after_save_b.png` | 0.063827 | 554,167 | `760584c24ddb286e` |
| 11 | `11_explore_walk_spot.png` | `explore_walk_spot` | `149_explore_w3.png` | 0.015185 | 756,310 | `8df475888d147885` |

Each shot is stored as `shots/<NNN>_<name>.png.b64` (base64, 76-column lines,
LF) plus `shots/<NNN>_<name>.png.sha256` containing the sha256 of the decoded
PNG bytes. Full 64-hex hashes and metadata are in `manifest.json`.

Notes on individual frames:

- **`05_settings_sound.png`** (`ingame_settings_sound`) has no golden match:
  `golden_reference=null`, `match=null`. Its 4×4 signature is identical to
  `129_ingame_settings2.png` (score 0.0) although the decoded frame differs from
  `04_settings_general.png` in 8,342 pixels (bbox x 69–891, y 72–467, max channel
  Δ 221). The 4×4 block metric is too coarse to discriminate the Sound tab; the
  tab label comes from the calibrated tab click at (482,156) followed by the
  Language tab golden match at (749,156).
- Raw run curated 18 entries; 7 redundant pause/explore repeats were excluded
  from the committed bundle to keep it compact: `pause_after_settings`,
  `postround_pause_frame`, `postround_pause_after_deception`,
  `continue_explore_again`, `explore_pause`, `explore_deception_cards`,
  `resumed_explore`. They remain in raw run state only; the bundle
  `driver_state.json` lists them in `excluded_entries` and its `curated` array
  is aligned with `manifest.json`.
- After the run the game had rewritten its autosave: `GameData.sav` 3,983 B
  sha256 `17bdef2e6185837fb0a4d05f775d2462cf8ef8444b5d50f37957a9f65495f70c`
  (seed was `7dd9ed04…`); `SystemData.sav` unchanged (`7f28e230…`).

## Bundle contents

| file | role |
|------|------|
| `manifest.json` | schema `dgps4.agent26.p49_bundle/1`: constants, seeds, trace/driver hashes, curated shot table |
| `verification.json` | schema `dgps4.agent26.p49_verification/1`: independent verifier report (30 checks, 0 failed) |
| `trace.jsonl` | unmodified p02 interactive-agent trace, schema `dgps4.capture_trace/1`, 337 records (50 screenshots, 34 SendInput events, 2 `session_start` entries emitted by harness + child, 85 `ctl_step`, 81 `step_begin`/`step_end`, process/window records) |
| `driver_log.jsonl` | agent-26 closed-loop driver events (92 events: probes with top-3 refs, scores, inputs, snippets) |
| `driver_state.json` | driver state: 5 completed stages, 11 curated entries, thresholds, post-save hashes, `excluded_entries` |
| `env.json` | p02 capture environment record (host, user, session 2, screen 1024×768, exe hash, args, agent argv) |
| `seed_install.json` | hashes of the pre-existing game saves before launch and of the seeds installed |
| `post_saves.json` | hashes of the saves found after the run |
| `golden_refs_p02_4x4.json` | 32 golden reference 4×4 signatures (zlib+b64, per-ref sha256 of raw sig and PNG) |
| `shots/*.png.b64`, `shots/*.png.sha256` | base64 PNG frames + hashes (no raw `.png`, `.sav`, `.exe` or other binary in the bundle) |

## Verify offline (no game, no network, stdlib only)

From the repo root, Python 3.10+:

```powershell
python tools/rev/capture/p49_agent26_verify.py --bundle analysis/rev/captures/p49_agent26
python tools/rev/capture/p49_agent26_verify.py --bundle analysis/rev/captures/p49_agent26 --extract C:\dgps4-a26\work\p49a26\extracted
python tests/rev/test_p49_agent26.py -v
```

The verifier does not import the capture driver or the packer. It re-decodes
every `.png.b64` itself (ASCII, ≤76 columns, LF, exact base64), checks the
decoded sha256 against `.png.sha256` and `manifest.json`, strictly parses every
PNG chunk (CRCs, IHDR 960×540 8-bit RGB/RGBA non-interlaced, zlib image data),
recomputes the 4×4 signature and nearest score against the embedded golden
references, cross-checks the trace record count/seq/`session_start`/exe sha256/
`mode=sendinput`/hwnd and the manifest hashes, counts ≥6 distinct curated
states, requires 6 named states, and rejects raw/binary files or unexpected
extensions. `--extract DIR` materialises decoded PNGs **outside** the repo.

`tests/rev/test_p49_agent26.py` runs the verifier self-test (synthetic PNG
roundtrip, CRC tamper detection), the full committed bundle verification, and
negative tamper tests on temp copies (corrupted base64, injected raw `.png`,
modified script-trace line); it skips the bundle tests if the bundle is absent.

## Reproduce from scratch (agent VM with original game data)

The p02 harness must be extracted locally from `origin/agent-6/p02`
(`tools/rev/capture/{run_in_session.ps1,dg_capture_interactive.py,dg_capture_agent.py}`
and `analysis/rev/captures/{golden_manifest.json,shots/*.png}`). It is not
duplicated on this helper branch. Seeds are real game saves kept outside git.

```powershell
# 1. launch game in console session 2, install seeds, run closed-loop capture
python tools/rev/capture/p49_agent26_postround.py --launch `
  --out  C:\dgps4-a26\work\p49a26\run1\out `
  --ctl  C:\dgps4-a26\work\p49a26\run1\ctl `
  --p02-tools  C:\dgps4-a26\work\p49a26\p02ref\tools\rev\capture `
  --golden-dir C:\dgps4-a26\work\p49a26\p02ref\analysis\rev\captures `
  --seed-game   C:\dgps4-a26\work\p49a26\seed\GameData_postround.sav `
  --seed-system C:\dgps4-a26\work\p49a26\seed\SystemData.sav

# 2. pack the raw run into this bundle and verify it
python tools/rev/capture/p49_agent26_publish.py `
  --raw C:\dgps4-a26\work\p49a26\run1\out `
  --bundle analysis\rev\captures\p49_agent26 `
  --golden-dir C:\dgps4-a26\work\p49a26\p02ref\analysis\rev\captures --verify `
  --exclude pause_after_settings --exclude postround_pause_frame `
  --exclude postround_pause_after_deception --exclude continue_explore_again `
  --exclude explore_pause --exclude explore_deception_cards --exclude resumed_explore
```

The driver resumes by skipping stages already recorded `done` in
`driver_state.json`; re-running against an existing `--out` appends to
`driver_log.jsonl` and `trace.jsonl`, so reproduce into a fresh directory.

## Credits / scope boundaries

- p02 harness, interactive capture agent, 32 golden reference frames and trace
  schema: branch `agent-6/p02`.
- 4×4 block-luma metric (diff 12), p02 reference calibration and the
  post-round Continue → exploration route: helpers agent-33 and agent-51.
- Post-round seed save: written by the original game in agent-51's run.
- Search E-Talk / bar choose (157) / result (162) / round-start full playthrough:
  agent-11 and owner agent-37; not covered by this helper bundle.
- Committed-bundle audit tooling: agent-58 (separate slice); this bundle ships
  its own independent verifier and tests only.

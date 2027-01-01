# P05-E original 1280x720 captures (agent-25 helper, par05)

Real original-game screen captures made on a fresh WARP launch of the shipping
executable:

- exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 B)
- args: `-windowed -ResX=1280 -ResY=720 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`
- fresh userdata, WARP, capture_method `screen`, host screen 1920x1080 (so the 1280x720 window is 1:1 on screen)
- captured 2027-01-01T02:43:31Z .. 03:15:57Z (agent-25 RDP), 14 PNG screenshots (5,927,241 B total)

This bundle was published with `tools/rev/capture/p49_evidence.py publish` from
the interactive run directory (`--mode interactive`, driver `p49_capture.py --mode interactive`).
Each shot is stored as `shots/<name>.png.b64` with a `.sha256` sidecar; the PNG
sha256 of every shot matches both its sidecar and the `screenshot` record in
`trace.jsonl`.

## Honest limitations

- The recording RDP hit the provider usage limit while the interactive session
  was still open, so `trace.jsonl` ends at `step_end` for shot `p14_difficulty`
  and has no `session_end` / `ctl_step exit`. Because of that,
  `p49_evidence.py verify` reports:
  `ok=false errors=["interactive trace has neither session_end nor ctl_step exit"]`,
  warning `run_result status=None`. Screenshot hashes/dimensions all verify
  (14/14, 1280x720).
- `p14_difficulty` is a **capture-label mismatch**: the frame is still
  Settings -> Language Settings (the navigation clicks 1080,600 then 640,431
  did not leave the tab). It matches the committed 960x540
  `p49_boot_08_settings_language.png` (downscaled MAE 5.59) and not
  `p49_boot_10_difficulty.png` (MAE 29.5). There is **no fresh 1280x720
  Difficulty original** in this bundle; the only Difficulty original remains
  the committed 960x540 `p49_boot_title/011_10_difficulty.png`.
- `p5_splash` is the legal notice fading to black (mean luma 0.24, Skip button
  faintly visible) and `p8` is a second boot-video frame; neither has an exact
  committed 960x540 counterpart. `p6` (white Alliance Arts splash) and `p7`
  (boot video card) match committed 960p `004_04_splash_alliance.png` /
  `005_04b_boot_video_card.png`, but the port has no scenarios for those states.

See `manifest.json` `labels` for the curated state/note of each shot and
`analysis/ui/runtime/par05_agent25_p05e_scaling.json` for the P05-E analysis.

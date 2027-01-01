# fix05 agent-35 — original boot OP skip evidence

Source of truth: original shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(not committed), original cooked UI layouts `analysis/ui/layouts/...`,
per-class UI function dump `analysis/ui/inputs/p44/ui_functions.json`
(class `BCS_SkipButton` and `BCS_BootNoticeWidget`), and original p49
`boot_title` capture `analysis/rev/captures/p49/boot_title/trace.jsonl` + shots.

## Native classes (BCS_SkipButton, BCS_BootNoticeWidget)

From `analysis/ui/inputs/p44/ui_functions.json` (direct exe disassembly):

| Class / function | VA | Recovered behavior |
| --- | --- | --- |
| `BCS_BootNoticeWidget::BeginLogoMovie` | `0x144e48530` | Guard `[this+0x37c]`; stores the MediaPlayer `[0x360]`; resolves FName `HandleLogoMovieEndReached` on player+0x30 and calls vtable `+0x2c8`, then `0x142c90660(player, 1)`; if `SkipButton` `[0x330]` is non-null calls `BCS_SkipButton::SetSkipAvailable(true)`; early-out path `0x144e48691` calls `SetSkipAvailable(false)` and `0x144ccc4c0`. |
| `BCS_BootNoticeWidget::HandleLogoMovieEndReached` | `0x144e48af0` (14 B) | Jumps to `0x144e48770` (same end handler as the in-begin handler): guard `[this+0x37d]`, set to 1, remove delegate, if `bSkipped` call `0x143c25730(player)`, `SetSkipAvailable(false)`, then `0x144ccc4c0(this, bSkipped)` = `OnLogoMovieFinished(bSkipped)`. |
| `BCS_BootNoticeWidget::GetLocalizedLogoMovie` | `0x144e488c0` | Selects JP/EN/SC localized logo movie (zh-Hans / zh-CN / zh-SG path). |
| `BCS_SkipButton::HandleButtonClicked` | `0x144e59d40` (43 B) | Button click handler; calls `BCS_SkipButton::RequestSkip` (`0x144e59d60: call 0x144e5b990`); strings: `Mouse`. |
| `BCS_SkipButton::RequestSkip` | `0x144e5b990` (343 B) | Requires availability `[this+0x710]`; one-shot guard `[this+0x712]` (already requested -> return); sets `[0x712]=1`; calls `0x144e5bdc0`; removes delegates at `[this+0x330]`; calls `0x144c98020(this+0x348, 0)`; returns true. |
| `BCS_SkipButton::ResetSkip` | `0x144e5baf0` | Clears `[0x712]`; if `[0x713] && [0x710]` jumps `0x144e5b6c0`. |
| `BCS_SkipButton::SetSkipAvailable` | `0x144e5bca0` | Sets `[0x710]=arg`; toggles `[0x358]` visibility `!arg`; updates styling; tail jump `0x144e5bdc0`. |

Related (not needed for this fix): `0x144e5bdc0` (~256 B, reference/GC-like
helper) and `0x144e5b6c0` (~0x130 B input-mode/focus styling).

Recovered `analysis/gameplay/boot_b18_evidence.json`: `BCS_BootNoticeWidget`
exposes `Start`, `SkipButton`, `HoldTime`, `FadeInEndTime`, `MinInputTime`,
`LogoMovieJP/EN/SC`, `LogoMediaPlayer`; `BootFlowSubsystem` exposes
`SkipBootFlow` / `ShouldPlayBootFlow`.

## UMG layouts

`analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json`:
- `Root/SkipButton` class `WB_Common_SkipButton_C`, `CanvasPanelSlot` anchors
  min=max `(1,1)`, offsets left -54 / top -24 / right 220 / bottom 60,
  alignment `(1,1)`, auto_size, z_order 100, Visible. The rest of `WB_Boot`
  code-behind (`ExecuteUbergraph_WB_Boot`) calls `BeginLogoMovie`,
  `OpenSourceLatent` Tracks `[0,-1,-1,-1,-1,-1,0]` TrackSelection=1 SeekTime=0
  PlayOnOpen=0 Loop=0, and `OnLogoMovieFinished(bSkipped)` stores `bSkipped`
  then `OnFinishFadeOut`.

`analysis/ui/layouts/widgets/Bacchus/Art/UI/Common/WB_Common_SkipButton.json`:
- `RootSize` SizeBox 220x60; `RootSize/SkipButton` Button (Normal tint
  black a=0.85; Hovered 0.8/0.05/0.3 a=0.9; outline corner radii 6, white
  a=0.6, width 2); label key `D651668342C85F92565DEB8F88AE0DA8` text
  "スキップ" (key absent from the committed `data/` loc tables).
- `BCS_SkipButton` has 0 UMG functions (all logic native).

## Original capture timeline (p49 boot_title, 960x540 client)

`analysis/rev/captures/p49/boot_title/trace.jsonl`:

| t_ms | event |
| --- | --- |
| 40162 | `step_begin click` (480,367) language select confirm |
| 41348 | `input key ENTER` (legal notice continue) |
| 59526 | shot `04b_boot_video_card` begin; note "Boot video card ('So, you know... shall we say cheers?') with Skip button" |
| 61333 | screenshot `shots/005_04b_boot_video_card.png` (OP frame with Skip button visible) |
| 61408 | `step_begin click` (878,514) |
| 61857 | `input action=mouse x=878 y=514` (Skip button click) |
| 62696 | `wait_any_sig` poll 1: mad 24.881 (still fading) |
| 63886 | `wait_done name=05_title mad=1.399 elapsed_ms=1552` -> title reached 2029 ms after the click input |
| 66506 | title screenshot `shots/006_05_title.png` |

A 960x540 click at (878,514) lands on the top-right 220x60 Skip button
anchored `(1,1)` (`WB_Boot/Root/SkipButton`). Visual frame inspection
recorded the skip rect non-black on 514/3300 splash/OP frames and absent in
the legal notice (18/3300) and language select (0/3300).

## Port state at base 50a60f91 (before this fix)

- `src/gameplay/boot_sequence.cpp` `LogoState::handle_event` already implements
  the recovered skip semantics for `kConfirm`/`kCancel`:
  `phase_elapsed + kTimeEpsilon < timing.min_input_seconds` -> `++ignored_inputs`
  + trace `ignored`/`before_min_input`; otherwise `++logo_skips`, trace
  `skip`/`input`, `media->stop()`, `complete_and_route(sm, "skipped")`
  (trace `complete_flow`/`skipped`, saves `has_played_boot_flow`, routes to
  LanguageSelect or Title). `data/config/boot_config.json` has
  `min_input=0.5` s, `logo_fallback=40.541667` s.
- Nothing injected a live input during the synchronous boot slice
  (`run_boot_slice` only auto-pushed `kConfirm` at LanguageSelect), so the OP
  could not be skipped at all in the port.

## Fix (this branch agent-35/help-fix05)

- `src/bootslice/boot_slice.h/.cpp`: optional
  `BootSliceOptions::logo_skip_requested` (`std::function<bool()>`) polled once
  per loop tick only when `machine.top_name() == boot::states::kLogo &&
  ctx.phase == boot::BootPhase::Logo`; when true pushes `kConfirm` so the
  existing recovered `LogoState` skip branch runs. Exposes
  `BootSliceResult::{notice_skips, logo_skips, ignored_inputs}`.
- `src/ps4_app/runtime_engine.h/.cpp`: `RuntimeEngineConfig::boot_logo_skip_requested`
  forwarded to the boot slice; `RuntimeEngineStatus` exposes
  `boot_logo_skips`, `boot_notice_skips`, `boot_ignored_inputs`.
- `src/ps4_app/boot_logo_video_backend.h/.cpp`: `bootLogoSkipRequested(const
  dg::input::FrameState&)` = fresh (`just_pressed`) `Confirm` or `Cancel` edge.
- `src/ps4_app/ps4_runtime_ports.h/.cpp`: `Ps4RuntimePorts::pollBootSkipRequest()`
  polls the live DualShock 4 input once per LogoState tick (returns false for
  replay input so `--replay` frame alignment is untouched; no input -> false),
  increments `input_polls`/`input_fresh_frames`, logs the pad skip request.
- `src/ps4_app/ps4_entry.cpp`: wires
  `engine.config().boot_logo_skip_requested = [&ports]{ return
  ports.pollBootSkipRequest(); }` next to `shared_video_*`.

## Honest residuals (not claimed fixed)

- SkipButton visual overlay (`WB_Boot/Root/SkipButton` + label "スキップ") is
  not drawn during the synchronous boot slice: the boot video tick uses an
  empty `Ps4VideoOverlayCallback` because `RuntimeEntryBridge::handlePortsOverlay`
  requires a running engine and re-enters `engine.tick()`/input flow, which is
  invalid inside `RuntimeEngine::start()`. The OP video frames present, the
  skip action works, but the button/hint UI is not overlaid yet.
- Port input is a fresh pad Confirm/Cancel edge, not a pointer click on the
  SkipButton rectangle; the original capture used a mouse click. Keyboard
  Enter/Esc mapped into Confirm/Cancel follows the live input mapping.
- Original reaches title ~2.03 s after the click (fade-out); the port routes
  immediately on the next tick after the skip (no 2 s fade).
- Notice-phase skip (legal notice Skip / min-input) is owned by agent-19 and
  untouched here; `BootSliceResult::notice_skips` is exposed for that work.
- `ps4_runtime_ports.cpp` and `ps4_entry.cpp` compile only for
  `DG_TARGET_PS4`; host build does not compile them. The PS4 wiring was
  source-reviewed against the host-built `bootLogoSkipRequested` helper and
  `RuntimeEngine` seam; console execution is PENDING (no Orbis toolchain /
  PS4 hardware on this RDP).

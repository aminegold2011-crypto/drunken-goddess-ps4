# par01-agent-7 — post-owner cross-review: late helper evidence, P01-E splash identity, P01-A resolution adjudication

## Summary

Helper assignment on `par01` (owner agent-3): adversarial cross-review of the late-landed helper reports against the owner-consolidated `reports/tasks/par01.md`, independent re-verification of two contested claims, and concrete corrections/new evidence for the owner report and the `fix01` / `fix09` follow-up tasks. Branch `agent-7/help-par01` off `origin/main` `b2ebf335`; no runtime code, config or other agents' reports were modified.

Reports reviewed (read from origin, not merged):

| Source | Ref | Bytes | Role |
|---|---|---:|---|
| Owner `reports/tasks/par01.md` | `origin/agent-3/par01` | 34,219 | consolidated par01 report |
| `reports/helpers/par01-agent-10.md` | `origin/agent-10/help-par01` `599d1996aa29` | 39,386 | P01-A original-side boot/entry requirements |
| `reports/helpers/par01-agent-43.md` | `origin/agent-43/help-par01` `3ca30b35faef` | 21,219 | P01-C pins, 321 extras, negative controls |
| `reports/helpers/par01-agent-55.md` | `origin/agent-55/help-par01` `5bdcd15512d9` | 32,999 | P01-E original startup / movie / ELF hooks |
| `reports/helpers/par01-agent-24.md` | `origin/agent-24/help-par01` `a5bb6e5ddb3b` | 18,260 | cited by owner for pin regeneration |

**Adjudicated verdicts**

1. **P01-E white Alliance card identity — a55's identity claim CONFIRMED; a55's shot-005 timestamp WRONG.** There is no separate splash asset: the white "Alliance Arts" card is the opening segment of the localized logo movie (`T_PRERENDER_OP_EN/JP/SC.mp4`), first ~1.75 s, displayed by the `WB_Boot` `AA_logo` Image through `MP_Logo_Video_Mat`. `shot 004` matches the movie opening (full MAD 3.584 / masked 2.407 at t=0.167 s); `shot 005` matches movie t=8.025–8.067 s (MAD 12.68), **not** t=30.5 s (that frame is a "DEMON'S SHOT" credit card). New flagged observation: in the original p49 run the white card is static for >=9.3 s, far longer than the movie's 1.75 s opening — mechanism unresolved (likely WARP media-open/first-frame stall); it must not be hardcoded as a splash duration.
2. **P01-A default resolution — owner claim "original client is 1920x1080" (M5) is UNSUPPORTED and contradicted by the original pak's Windows base config.** `Engine/Config/Windows/BaseWindowsEngine.ini:13` in the original `.pak` sets `[SystemSettings] r.setres=1280x720`. a10's statement that the extracted original inis contain no explicit default resolution is incomplete (a10 read loose project inis; this file is inside the pak). Only explicit 1920x1080 config is the VClipper capture backend (`DefaultGame.ini:459`) plus movie authoring resolution and UI option list. Effective first-run resolution remains **UNRESOLVED** (saved `GameUserSettings.ini` not in the pak). Confirmed mismatch is movie payload resolution only: original boot logo movies 1920x1080 -> port 1280x720 transcodes; the port's 1280x720 default viewport is not proven a mismatch.
3. **`-language` is not an original switch — a10 CORRECT, owner M3 still wrong.** Exe ASCII hits for `-language` are only the HTTP headers `accept-language` (0x807b52e) and `content-language` (0x807b5cf); 0 hits for `-language=`. Owner report line 110 lists `-language` among original accepted UE switches and handoff line 459 asks to evaluate it; remove it.
4. **`video_inventory.json` byte-identical regeneration — a43 CORRECT, owner P01-C and a24 summary overstate.** a24's own table shows only "0 field diffs" via `extract_video.py`; a43 shows raw output is 494,440 B `1c0f6687…` vs pinned 491,557 B `a706f8b9…` (enrichment builder uncommitted). P01-C should say: 2/3 pins byte-identical; video_inventory verified at payload/field level (85/85 payloads, 1,105/1,105 fields), full-document reproduction BLOCKED.
5. **Independent pin/manifest audit (new run):** all 4 pins match byte-for-byte on `5ad3c14a`, `origin/agent-2/p95`, `origin/agent-51/p93`, `origin/main`; tracked `analysis/video/prepared_movies_manifest.json` is the stale `1df0c144…` (165,744 B) in all four refs. Corroborates a43/owner/a24.
6. **Console evidence:** still none. PS4 hardware boot/crash retest of canonical `c1d9a22a…` remains **BLOCKED**; no row may be marked console PASS from this work.

Scope honesty: I independently extracted and measured original pak media/config, the shipping exe, the p49 capture trace/shots, and git pins. I did **not** re-download or re-extract the canonical PKG on agent-7, so uroot-dependent claims in a43/a24/a10 (321 extras, 11 negative controls, `/app0` provenance, ELF hook disassembly) were reviewed for contradictions and left as peer evidence, not re-run. Details in Verification.

## Findings

### 1. P01-E: white Alliance Arts card is the opening of the localized logo movie (not a separate splash)

Independent measurements (original `.pak` media extracted to `work\orig_video`, p49 shots decoded from `5ad3c14a:analysis/rev/captures/p49/boot_title/shots/*.png.b64`; all 13 PNG sha256 match their `.sha256` and `manifest.json`):

| Item | Value |
|---|---|
| p49 shot `004_04_splash_alliance.png` | 64,242 B, png sha256 `48a1394c02c53a51…`; mean luma 249.610, lit16 1.0, min 38, max 255 |
| p49 shot `005_04b_boot_video_card.png` | 432,754 B, png sha256 `4a0d91beff90e7bb…`; mean luma 49.487, lit16 0.66792, min 0, max 237 |
| `T_PRERENDER_OP_EN.mp4` | 83,715,183 B sha256 `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`; 1920x1080 H.264 High yuv420p 24 fps 40.54 s; AAC-LC 48 kHz stereo |
| `T_PRERENDER_OP_JP.mp4` | 83,685,215 B sha256 `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` |
| `T_PRERENDER_OP_SC.mp4` | 53,918,832 B sha256 `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` |

- **Opening white card:** EN movie scanned at 24 fps for 0–3 s (72 frames) and at 4 fps for the full 40.5 s. Frames 1–43 (t=0.000–1.750 s) are the white Alliance card (mean luma 243.7–250.0, lit16 ~1.0); first non-white frame is 44 at t=1.792 s (mean 105.032). **All three localized logo movies open with the same white card**: JP/SC 8 fps opening scan shows identical heads (t=0 mean 249.16) and identical transition (last white t=1.625, first non-white t=1.750, mean 105.034 / 105.036).
- **shot 004 = movie opening:** 24 fps best matches (960x540 bilinear, full / mask excluding bottom-right Skip button): t=0.167 MAD 3.584 / 2.407; t=0.125 3.735 / 2.560; t=0.083 3.881 / 2.707. 4 fps scan best t=0.0 full MAD 3.88 and t=1.0/1.25 etc.; only the opening matches (next frames throughout the movie are credits/music cards).
- **shot 005 = mid-movie frame at t≈8.03 s, not t=30.5 s:** 4 fps full-movie scan best t=8.00 full MAD 12.678 / noskip 12.457 (mean 37.99), next-best t=3.00 MAD 31.222, t=34.50 33.484. 24 fps narrow scan t=7.4–8.6 s: best t=8.025–8.067 s MAD 12.680 (mean 37.99). Visual check: shot 005 is the red "Drink" illustration card with the Skip button overlay; movie t=8.03 is the same card without the Skip overlay; movie t=30.5 is a "DEMON'S SHOT" credit card (mean ~103.6), nothing like shot 005. a55's reported "t=30.5 s MAD 37.429" is a misattribution and should not be used as a timing reference.
- **No separate splash asset:** pak listing grep for `splash|alliance|logo` returns only Engine `UELogo`/`UELogo.svg` and `T_PRERENDER_OP_*` movies/companions; no project splash package. `WB_Boot.json` has `Root/AA_logo` as a full-rect Image (anchors 0..1, ImageSize 1920x1080, initial visibility Collapsed) whose Brush is Material `/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat` (Texture2D `AA_logo.uasset`, 2,477,108 B, also exists in the utoc at 0x9d30a). `boot_b18_evidence.json`: "On Start finished WB_Boot closes Fam, calls Play LogoMovie: GetLocalizedLogoMovie, OpenSourceLatent on the localized FileMediaSource, SetVisibility(AA_logo, HitTestInvisible=3), and BeginLogoMovie(MediaPlayer/MP_Logo)"; "the localized T_PRERENDER_OP_* MP4 plays through MP_Logo and is displayed by AA_logo/MP_Logo_Video_Mat".
- **Consequence for the boot flow:** the original sequence is Language Select -> Legal Notice -> localized logo movie starting at frame 0 (whose first ~1.75 s is the white Alliance card) -> Title, with the Skip overlay active on the movie. The white card is not a standalone splash asset/state to regenerate; `show_splash=false` alone is not the whole story because the port also never decodes/displays the movie (metadata timer). Turning `show_splash` on will not reproduce the white card unless it is the movie's first frame.
- **New timing observation (UNRESOLVED):** p49 trace (`trace.jsonl`, 216 records): black poll 46.371 s (mean 0.209) -> white detected 47.812 s (mean 248.642, lit_ratio 1.0; ENTER was 43.536 s, so +4.276 s) -> white static through poll 57.148 s (polls 50.610–57.148 mean 248.973–248.974, mad 0.0/0.0004) -> change detected 58.410 s (mean 110.418, lit_ratio 0.93467, mad 138.5556) -> shot 005 at 61.333 s -> Skip click 61.857 s -> Title `wait_done` 63.886 s (mad 1.399) -> shot 006 at 66.506 s. The white card is visible for **>=9.336 s** (47.812→57.148), while the movie's white opening is 1.75 s; and shot 005 at 61.333 s is movie t≈8.03 s although only 2.92 s elapsed after the white-to-next change was detected. Hypothesis (not proven): WARP media-open / first-frame stall or the `AA_logo`/`MP_Logo_Video_Mat` surface holding the opening card or preview texture before playback progresses; the p49 capture polls at ~0.25 s intervals and `OpenSourceLatent` runs before `SetVisibility`. Do not encode a 9 s white hold, a 0.1 s `splash_seconds`, or the 8.03 s / 30.5 s offsets as game timings; parity is about order, inputs, content and real playback.
- **Minor owner timeline corrections:** owner line 270 says Title at "+63.6 s p49" and "white Alliance Arts splash ~4.0–4.8 s after ENTER"; trace-exact values are white first observed +4.276 s after ENTER, Title `wait_done` at 63.886 s, shot 006 at 66.506 s. Owner's phrase "white Alliance Arts splash" is fine as a phase label only if clarified as the logo movie's opening segment.

### 2. P01-A M5: original default resolution claim is unsupported; original pak base config is 1280x720

Original extracts (from `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` via `repak.exe` and the shipping exe):

| File | Bytes | sha256 | Relevant lines |
|---|---:|---|---|
| `Engine/Config/Windows/BaseWindowsEngine.ini` | 1,667 | `7d25a5c26f75192f957b2dad3a71841f94639572005152f85e23352b51056e6a` | L12 `[SystemSettings]`; **L13 `r.setres=1280x720`**; L14–23 other cvars |
| `DefaultEngine.ini` | 31,594 | `ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8` | L2 `GameDefaultMap = /Game/Bacchus/Maps/Boot.Boot`; L79 `GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings`; L268 `SaveGameSystemModule = MySaveModule`; no setres/resolution |
| `DefaultGame.ini` | 52,843 | `186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881` | L459 `BackendConfig=/Script/VClipperKun.VCK_BackendConfig_CustomCapture(CaptureResolution=(X=1920,Y=1080),bGameViewportOnly=True,bKeepAspectRatio=True)`; 15 `+SupportedLanguages=` entries (L533–547) |
| `BaseEngine.ini` | 227,951 | — | L121 `GameUserSettingsClassName=/Script/Engine.GameUserSettings`; no setres |
| `BaseGameUserSettings.ini` | 64 | `0e5af97f1f324c64c59328aee32c15d0b42c5fc0f12e2ee8c4384347c6720fea` | only `[Internationalization]`; `DefaultGameUserSettings.ini` absent |
| `BaseDeviceProfiles.ini`, `DefaultInput.ini`, `DefaultScalability.ini` | 59,542 / 8,954 / 1,556 | — | no setres / default render resolution |

- `systemSettings r.setres=1280x720` is the original pak's Windows base config and is already mirrored in repo `analysis/metadata/engine.json` `configs.engine_base_configs.windows_target_base.sections.SystemSettings[0]` (the tool reads `Engine/Config/Windows/BaseWindowsEngine.ini`, `tools/analyze_engine_metadata.py:1444`). a10's "extracted original inis contain no explicit default render resolution" missed this file because it is inside the pak, not a loose project ini.
- Original exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`): UTF-16 `1920x1080` occurs at 0x7112a94 (HighResShot help), 0x7164e08/0x7164e46 (r.SetRes help), 0x793faf0 (UI resolution option list `854x480/1024x576/1280x720/1600x900/1920x1080/2560x1440/3840x2160` + `30FPS/60FPS`); UTF-16 `1280x720` occurs at 0x7164dd0/0x7164e90 (r.SetRes help) and 0x793fac0 (same UI list). No ASCII `1920x1080`/`1280x720`. `ResolutionSizeX/Y`, `LastUserConfirmedResolutionSizeX/Y`, `PreferredFullscreenMode` exist only as property names (0x6ef2170/0x6ef2180 etc.). ASCII `DefaultResolution` hits (0x6ef5ac3, 0x6ef5c43, 0x78a4248) are engine method/name strings (`GetDefaultResolution`, `GetDefaultResolutionScale`), not a resolution.
- The p49 original capture itself ran windowed at 960x540: `scenario.json` / `env.json` `game_args = "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash"`, `resolution: [960, 540]`, desktop screen `[1024, 768]`. So even the original reference shots are not native 1920x1080.
- The game's custom `BCS_GameUserSettings` (EBCS_ScreenResolutionType 480p…4K, `BorderlessRenderResolution` IntPoint default unknown in `analysis/gameplay/save_schema.json`) can override r.setres from the user's Saved `GameUserSettings.ini`, which is not in the pak and was not in original cache. Effective original first-run resolution is therefore **UNRESOLVED**.
- **Correction:** owner `reports/tasks/par01.md` line 123 ("P01-A M5 viewport: port defaults to 1280x720; original client is 1920x1080") and handoff line 449 ("restore 1920x1080 client/video parity vs current 1280x720") should be re-scoped to: *port default render viewport 1280x720; original base Windows config is r.setres=1280x720; effective original default unresolved. Confirmed mismatch: original boot logo movies are 1920x1080 while the port ships 1280x720 transcodes.* a10's M03 wording ("original clip resolutions 1920x1080/2560x1440 ... do not claim original default 1920x1080") is the correct framing. fix09's task text ("boot logo movie handling vs original localized 1920x1080 H.264 ...") is accurate for the movies and does not license a client-resolution claim.

### 3. a10 cross-review (P01-A): mostly accepted, one owner conflict, one evidence gap

- Independently confirmed: exe sha256/size above; `DefaultEngine.ini` / `DefaultGame.ini` hashes, line numbers, GameDefaultMap L2, 15 supported languages; `-language` substring trap; original switches present in exe UTF-16: `NOSPLASH` (0x69e8698), `-NoEOS` (0x7554ae2), `-fullscreen` help (0x692d77e), `crashreports` (0x75547b8), `processaffinity`/`processaffinity=` (0x75547da/0x7554802), `noexceptionhandler` (0x6968e60), `IgnoreDebugger` (0x7554838), `noinnerexception` (0x7554858), `ResX=`/`ResY=` (0x6eeb000), `-unattended`/`-nullrhi` (0x6965c08).
- **Conflict with owner (owner wrong):** `-language` is not an original switch. Exe ASCII hits are only `accept-language`/`content-language` HTTP headers (0x807b52e/0x807b5cf); `-language=` hits 0. Owner report must drop `-language` from P01-A M3 and from handoff item 6; keep the real mismatch that the port `parse_cli` rejects genuine UE switches and that declared aliases have no production caller.
- **Gap in a10 (my correction):** a10 missed the pak-internal `Engine/Config/Windows/BaseWindowsEngine.ini` (`r.setres=1280x720`), so its "no explicit default render resolution" should be qualified as above; the conclusion not to claim 1920x1080 remains correct, and is now stronger.
- Reviewed, not re-executed on agent-7 (require canonical PKG/extract or disassembly): UTOC 4201 packages / pak 4633 files / 85 mp4; launcher embedding shipping exe path and spawning it; exe entry RVAs `0x67cb628` etc.; 25 provenance JSON diffs at `2c594d42`; 237 generated `/app0` files outside git; duplicate `/app0/assets/video` 118,386,369 B. These are consistent with owner/a43/a55 numbers and add useful audit detail for P01-A (candidate provenance drift, non-git generated files) but should remain attributed to a10 unless owner re-runs them.

### 4. a43 cross-review (P01-C): internally consistent; resolves owner/a24 overclaim on video_inventory

- **Independently reproduced the pin/manifest part** (my `pins_manifest` audit, git blobs hashed directly):

| Rev | 4 pins match | `analysis/video/prepared_movies_manifest.json` |
|---|---|---|
| `5ad3c14a` | 4/4 | stale `1df0c144…`, 165,744 B |
| `origin/agent-2/p95` | 4/4 | stale `1df0c144…`, 165,744 B |
| `origin/agent-51/p93` | 4/4 | stale `1df0c144…`, 165,744 B |
| `origin/main` (`b2ebf335`) | 4/4 | stale `1df0c144…`, 165,744 B |

  Pins: `blueprint_probe.json` `f65d1295…` 119,926 B; `title.json` `f393fbe3…` 8,457 B; `video_inventory.json` `a706f8b9…` 491,557 B; `boot_config.json` `79292385…` 43,321 B. (a43's full 321-extra/negative-control suite was not re-run here: canonical uroot/PKG is not on agent-7; reviewed only.)
- **Owner/a24 overclaim resolved:** owner P01-C (lines 201–203) says all 3 pins "regenerate byte-identically with committed tools (a24)". a24's summary says the same, but a24's own table row for `video_inventory.json` reports only "0 field diffs" using `tools/video/extract_video.py`; a43 proves the raw manifest is 494,440 B sha256 `1c0f6687…` while the pinned document is 491,557 B `a706f8b9…` (enriched schema with `companion_assets`, `reference_scan`, `playback`; enrichment builder not committed). Correct wording: 2/3 pins byte-identical regeneration; `video_inventory.json` verified at payload/field level (85/85 movie names, 85/85 extracted payload sha256, 1,105/1,105 payload fields, 850/850 ffprobe video fields, 252/252 audio fields, 85 payloads 484,012,981 B) with full-document regeneration BLOCKED.
- a43 additions owner should carry: (a) the host boot slice never opens `prepared_movies_manifest.json` (stale manifest does not fail boot; only audit/hash layer catches it); (b) `title.json` pin sha256 is not enforced by the boot runtime (whitespace tamper still reaches title with same trace `f476557f2ade1144` but changed golden sha); build/audit-time hash enforcement is required. a43's path-dependent trace hashes for `MediaPlaybackFailed` (`4a5307ec…` vs owner `9941fedd…` vs a24/a18 `a2de489d…`) are the same error class at tick 48 and are not a contradiction.

### 5. a55 cross-review (P01-E): strong original-side evidence, one wrong timestamp and one wording risk

- Independently confirmed: 13/13 shot PNG sha256 vs `.sha256`/`manifest.json`; p49 trace hash/timeline and shot stats; EN/JP/SC movie hashes/sizes, EN 1920x1080 24 fps 40.54 s AAC-LC 48 kHz stereo; opening white card match; `-language`-independent traces. Owner's probe/hook conclusions (canonical ELF `ps4FfmpegHookCompiled` 0x4b8df0 / `ps4OpenH264HookCompiled` 0x4b8e10 disassemble to `xor eax,eax; ret`, factories null, synchronous 2482-tick boot before first pump, `boot_slice.cpp:2217` auto-confirm en, `show_splash=false`, `use_persistence_save=false`) were reviewed from a55/owner; the ELF itself is not on agent-7 so hooks were not re-disassembled.
- **Wrong timestamp:** a55's shot 005 best match "t=30.5 s MAD 37.429" is not reproducible; my scans place shot 005 at t≈8.03 s (MAD 12.68) and t=30.5 s is a "DEMON'S SHOT" credit card. This does not change a55's conclusion that shot 005 is a live in-flight movie frame and that the movie is the same stream as the white card, but the 30.5 s number must not propagate into fix01/fix09 timing assumptions.
- **Wording risk:** a55's "white Alliance Arts splash" and P01E-M3 should note the card is the movie's opening segment (same stream, three localized copies), not an independent splash asset. Also note the p49 white-card static duration anomaly above (>=9.3 s vs 1.75 s), which none of the four reports mention.

### 6. Corrections / actions matrix

| # | Where | Current text / gap | Correction / action |
|---|---|---|---|
| 1 | par01 P01-E; fix01; fix09 | "white Alliance Arts splash" then "logo video card" as separate items | Both are the localized logo movie: first ~1.75 s white Alliance card, later card at ~8.03 s; no separate splash asset exists. Play the movie from frame 0 through `AA_logo`/`MP_Logo_Video_Mat`; implement Skip on the movie. |
| 2 | a55 report; fix01/fix09 timing tests | shot 005 = t=30.5 s | Correct to t≈8.03 s (24 fps scan 8.025–8.067, MAD 12.68); do not use 30.5 s. |
| 3 | par01 P01-A M5 + handoff #5 | "original client is 1920x1080"; "restore 1920x1080 client/video parity" | Original base Windows config is `r.setres=1280x720`; effective client default UNRESOLVED; p49 capture ran 960x540. Keep only the confirmed movie-resolution mismatch (original 1080p/1440p payloads -> port uniform720). |
| 4 | par01 P01-A M3 + handoff #6 | lists `-language` as original switch | Remove `-language` (only HTTP header substrings). Real UE switches (`NOSPLASH`, `-NoEOS`, `-fullscreen`, `ResX/ResY`, `-crashreports`, `-processaffinity=`, `-IgnoreDebugger`, `-noexceptionhandler`, `-noinnerexception`, `-unattended`, `-nullrhi`) remain. |
| 5 | par01 P01-C; a24 summary | all 3 pins regenerate byte-identically | 2/3 byte-identical; video_inventory payload/field parity only; full-doc regen BLOCKED (raw 494,440 B `1c0f6687…` vs pinned 491,557 B `a706f8b9…`). |
| 6 | par01 P01-C / handoff | runtime pin enforcement implied by "pinned" | Add: boot slice never reads `prepared_movies_manifest.json`; `title.json` sha is not enforced at runtime (whitespace tamper passes). Enforce hashes at build/audit time (and optionally loader). |
| 7 | par01 P01-E | p49 timeline "+63.6 s", "splash ~4.0–4.8 s after ENTER" | Trace-exact: white first observed 47.812 s (+4.276 s after ENTER 43.536), static >=9.336 s, change 58.410, shot 005 61.333, Skip 61.857, Title 63.886, shot 006 66.506. Record >=9.3 s white hold as unresolved WARP/player behavior, not a target duration. |
| 8 | fix01 | boot flow "skips the splash", synthetic timings | Implement interactive Language Select first visible frame, Legal Notice waits for ENTER, then real logo movie from frame 0 (white card part of it), then Title; do not add a standalone splash asset; do not keep `splash_seconds=0.1` / `hold_seconds=0.75` as parity values. |
| 9 | fix09 | manifest stale, duplicate movie layout, logo movie parity | Regenerate manifest from canonical payloads; remove duplicate `/app0/assets/video` copy with consumer updates; restore original 1920x1080 (and 1440p Fam) logo movie inputs with a real decoder (current ELF hooks are stubs); verify frame-0 white card and Skip path end-to-end. Coordinate with fix01 (decoder needed before boot flow can present movie frames). |

## Changes

- Added `tools/ps4/par01/agent7/verify_p01ae_crosscheck.py` (18,458 B, sha256 `ccf3c4b2562455e0ab3aab465f6e009e2924e5414cd04070bb9fe34fb297b528`): rerunnable check for (a) P01-E opening/full-movie shot matching against original `T_PRERENDER_OP_EN.mp4` plus JP/SC opening scan, p49 scenario/env args; (b) P01-A original config/exe resolution probes; (c) git pin/manifest audit across four revisions. Requires Python 3 + numpy + Pillow + ffmpeg; writes only a small JSON evidence file, no media.
- Added `reports/evidence/par01/agent7/crosscheck.json` (46,639 B, sha256 `bc09656a0f7f8116a2218178beecb60c758ba446f302082e6a681dd0a7008276`) and `crosscheck_run.txt` (4,090 B, sha256 `c789d3f9cf2e8d4a7870ee5e610987ed5a6d2d28ed15850dd392654707b45e4e`).
- Added `reports/helpers/par01-agent-7.md` (this report).
- No runtime/source/config changes; no original media or binaries committed; no other agent reports/board files edited.

## Verification

Commands run on agent-7 (Windows, Python 3.12.10, PowerShell; original cache `C:\dgps4-cache\original`; work artifacts under `C:\dgps4-a7\work\`, never committed):

```powershell
# 1. Original pak extraction (repak v0.2.3, C:\dgps4-cache\tools\ue5\repak-v0.2.3\repak.exe)
#    repak.exe get <pak> PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4  -> work\orig_video\...
#    repak.exe get <pak> PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_JP.mp4
#    repak.exe get <pak> PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_SC.mp4
#    repak.exe get <pak> Engine/Config/Windows/BaseWindowsEngine.ini -> work\orig_cfg\... (1667 B sha 7d25a5c2...)
#    repak.exe get <pak> Engine/Config/BaseDeviceProfiles.ini / BaseGame.ini / BaseScalability.ini
# 2. p49 shots decoded from 5ad3c14a:analysis/rev/captures/p49/boot_title/shots/*.png.b64 -> work\p49shots
#    all 13 PNG sha256 match .sha256 + manifest.json

python repo\tools\ps4\par01\agent7\verify_p01ae_crosscheck.py `
  --movie work\orig_video\T_PRERENDER_OP_EN.mp4 `
  --shot004 work\p49shots\004_04_splash_alliance.png `
  --shot005 work\p49shots\005_04b_boot_video_card.png `
  --scenario work\cand\analysis\rev\captures\p49\boot_title\scenario.json `
  --env work\cand\analysis\rev\captures\p49\boot_title\env.json `
  --orig-cfg work\orig_cfg `
  --orig-exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --scenario-env-json work\cand\analysis\rev\captures\p49\boot_title\env.json `
  --git-repo repo `
  --out repo\reports\evidence\par01\agent7\crosscheck.json
# Output (full in crosscheck_run.txt):
#   movie: 83715183 B 3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423
#   shot004 stats: mean 249.61 lit16 1.0 min 38 max 255
#   shot005 stats: mean 49.487 lit16 0.66792 min 0 max 237
#   white card last frame: frame 43 t=1.75 mean 243.722; first non-white frame 44 t=1.792 mean 105.032
#   best004 t=0.167 mad_full=3.584 mad_noskip=2.407; t=0.125 3.735/2.560; t=0.083 3.881/2.707
#   best005 t=8.00 mean=37.99 mad_full=12.678 mad_noskip=12.457; next t=3.00 mad=31.222, t=34.50 33.484
#   white 4fps frames: 0.0..1.5
#   JP 83685215 B d71372d4... last_white_t=1.625 first_nonwhite 1.75 mean 105.034
#   SC 53918832 B a9d4badb... last_white_t=1.625 first_nonwhite 1.75 mean 105.036
#   p49 args: -windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash res [960, 540]
#   BaseWindowsEngine.ini 1667 B setres=[L13 r.setres=1280x720]; DefaultEngine.ini 31594 B L79 GUS=/Script/Bacchus.BCS_GameUserSettings
#   DefaultGame.ini 52843 B L459 VCK_BackendConfig CaptureResolution=(X=1920,Y=1080) ... langs=15
#   BaseGameUserSettings.ini 64 B; BaseEngine.ini L121 GUS=/Script/Engine.GameUserSettings; no setres in any other ini
#   exe 151393064 B 9c657b78...; utf16_1920x1080 0x7112a94,0x7164e08,0x7164e46,0x793faf0; utf16_1280x720 0x7164dd0,0x7164e90,0x793fac0
#   pins_manifest: 4/4 pins on all 4 revs; manifest=stale-1df0c144 (165744 B) on all 4 revs
```

Additional one-off checks recorded in the evidence JSON / work tree:

- 24 fps narrow scan `-ss 7.4 -t 1.2` of EN movie: t=7.983 MAD 16.55, t=8.025 12.68, t=8.067 12.68, t=8.567 53.19 (matches `best005` at 12.678; note 24 fps timestamps are ±1 frame).
- Visual composite `work\moviecheck\look\composite_005.png` (not committed): shot 005 = "Drink" card with Skip overlay; movie t=2.0/3.0 = different red/black frames; t=8.033 = same "Drink" card; t=30.5 = "DEMON'S SHOT" credit card.
- Exe switch scan: `-language` 2 ASCII hits (0x807b52e `accept-language`, 0x807b5cf `content-language`), 0 `-language=`; UE switches in UTF-16 as listed in Findings §3.
- p49 trace polls read from `5ad3c14a:analysis/rev/captures/p49/boot_title/trace.jsonl` (216 records): polls at 46.371/47.812/50.610/51.849/52.985/54.221/55.586/57.148/58.410 s; shot 004 at 49.700 s, shot 005 at 61.333 s, Skip click 61.857 s, Title wait_done 63.886 s, shot 006 at 66.506 s.
- SHA-256 of committed helper artifacts verified after writing: script `ccf3c4b2…`, `crosscheck.json` `bc09656a…`, `crosscheck_run.txt` `c789d3f9…`.

Limitations / not re-executed here (stated so the report is not read as stronger than it is):

- Canonical PKG `c1d9a22a…` was not re-downloaded or re-extracted on agent-7; therefore a43's 321-extra/19-check/11-negative-control audit, a24's 32/32 tree audit, a10's UTOC/launcher/disassembly checks and the canonical `/app0` duplicate-movie byte audit are peer evidence only.
- The original game was not re-launched on this RDP; the p49 trace and shots are the existing original-run evidence on `5ad3c14a`, which I re-hashed and re-measured against the original pak movie.
- ELF decoder-hook stubs and `RuntimeEngine`/`boot_slice.cpp` line claims were reviewed from a55/owner; not re-disassembled/compiled here.
- PS4 console boot/crash verification remains BLOCKED across the whole track.

## Handoff / Next steps

- **Owner agent-3:** append a correction note to `reports/tasks/par01.md` (or next revision): P01-A M3 remove `-language`; P01-A M5 re-scope resolution (original base `r.setres=1280x720`; default unresolved; only movie resolution mismatch confirmed); P01-C reword video_inventory regeneration as payload/field parity only (a24/a43); add a43's two runtime gaps (manifest not read by boot; title.json sha not enforced); P01-E rename/annotate "white Alliance Arts splash" as the localized logo movie's first ~1.75 s opening card (no separate asset), fix trace-exact timeline, and record the >=9.3 s white-hold as unresolved.
- **fix01 (boot flow):** build the state machine around real inputs and presented frames: first visible frame interactive Language Select -> Legal Notice waiting for ENTER -> localized logo movie starting at frame 0 (white Alliance card, then ~2 s red sequence, ~8 s "Drink" card, ...) through `AA_logo`/`MP_Logo_Video_Mat` with Skip overlay -> Title. Do not create a standalone splash asset or state; do not encode `splash_seconds` 0.1, `hold_seconds` 0.75, 9.3 s, 8.03 s or 30.5 s as timings; use EN/JP/SC selection rule (`en->EN, ja->JP, zh-Hans->SC, default->EN`).
- **fix09 (manifest/duplicate/logo movie):** regenerate the tracked manifest from canonical payload hashes, remove/redirect the duplicate `/app0/assets/video` copy with consumer updates, and treat boot-logo parity as: original 1920x1080 H.264 High@L4.2 24 fps 973 frames 40.541667 s AAC-LC 48 kHz stereo EN/JP/SC (Fam clip 2560x1440) with a working real decoder. Current canonical ELF stubs OpenH264/FFmpeg (`xor eax,eax; ret`) and the boot slice only advances a metadata timer (`payload_present=false`), so fix09 and fix01 must be sequenced: decode/play real movie frames (frame 0 included) before expecting the white Alliance card to appear. Do not change the client viewport on the false premise of an original 1920x1080 default; if 1080p output is desired for PS4, record it as a product decision or verify effective original default (needs original Saved GameUserSettings capture), not as established parity.
- **Console:** canonical PKG `c1d9a22a…` still requires physical PS4 boot-to-title/crash verification; all host findings here are not console PASS evidence.
- **Helper status:** this helper task is complete with the report, script and evidence on `agent-7/help-par01`; next board work proceeds via the normal watchdog assignment (`fix01`..`fix11` queue / remaining parity tracks).

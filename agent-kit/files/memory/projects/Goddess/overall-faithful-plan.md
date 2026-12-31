# Goddess overall port — faithful 100% gap plan + status

Updated: 2026-12-26 01:42 UTC (main agent)

## 1. Live state (01:42 UTC)

- **v1.2 20-unit ledger:** `task4.txt` **80% (16/20 accepted: U1–U13, U15, U18, U19)** — paused while overall G phase runs.
  - Remaining: U14 (game menu/WB_GameMenu, source merged incl. a04 MENU-on-DrawCards fix in `2de4e7f`), U16 (settings, UNPARKED for combined run), U17 (match E2E, BUG-1 fix included), U20 (final audit/delivery).
  - Combined Mac simulator verification run **`51874048469`** started 2026-12-26 00:56:34Z from `main` `a50f189` (old run `51871460591` cancelled 00:53 UTC). Covers U14+U16+U17+F01/F03/F04/F06 + DecideButton enabled/disabled visual fix + candidate IPA rebuild. As of 01:12 UTC: `in_progress`, job step "Run OpenCode agent".
- **Overall full-faithful phase:** new task file **`task.txt` 0% (0/20 verified units), `fuction.txt` 5%**; `overall.txt` **40%** (updated 00:42 UTC; reviewed 01:15 UTC, stay 40% while G work only queued/in progress).
- **F-series post-20 audits:** F09–F14 completed on Windows agents (reports on agent workspaces / `/var/jb/tmp/opencode/fleet/followups/` after sync); NOT counted in /20.
- **Canonical IPA** `/var/jb/tmp/dg/DrunkenGoddess.ipa` still pre-final 2026-12-24 13:45 UTC, 391,465,321 B, sha256 `87d5b5ff…`; rebuild only at G09/U20 delivery.
- **GitHub main** = `8e13bf3` (adds G01–G09 task specs, UE C++ reference, bar JSON, resources manifest, watchdog G catalog). Prior: `a0f90b2` source reference, `3afcfb2` desktop visibility fix, `a50f189` U20 combined instructions, `2de4e7f` a04 MENU fix.
- **Phone canonical Sources** `/var/jb/tmp/goddess/native/Sources` re-synced from repo main `agent-kit/native/Sources` (22 Swift files; includes U14 MENU fix).

## 2. Overall work packages — 13 dedicated Windows RDP agents live (one coding package each, agent-1..13, verified 01:41 UTC; limit 20)

Fleet: 5 Windows RDP agents (`rdp-fleet.sh status`); watchdog `C:\runner-tools\quota-recovery.ps1` version `2026-12-26-overall-fidelity-g`; TaskCatalog includes G01–G08; all 5 workspaces refreshed with canonical `Sources/` (including a04 U14 fix), `tasks/G0*.md`, `reference/reflux-player/` (recovered UE C++), `reference/bar-json/`, `reference/resources-manifest.txt`.

| Unit | Task file → report | Agent | Queue after current | Status 01:12 UTC |
|---|---|---|---|---:|
| G01 Audio engine BGM/SE/voice + volumes + asset manifest/extractor | `G01_audio_fidelity.md` → `G01_AUDIO_FIDELITY.md` | agent-2 (replacement run 51877980929, IP 100.124.243.105) | — (queue cleared) | live/doing |
| G02 Search 3D scene/player/camera/interact API | `G02_search_scene.md` → `G02_SEARCH_SCENE.md` | agent-5 (replacement run 51878696614, IP 100.96.10.93) | — | live: loaded existing G02 01:41:23 UTC |
| G03 Search rules/UI + match-loop integration | `G03_search_rules_ui.md` → `G03_SEARCH_RULES_UI.md` | agent-13 (run 51878315977, IP 100.127.118.62) | — | live: initial G03 assigned 01:37:44 UTC |
| G04 Event-script runtime (DGScript/DGLua port) + events | `G04_event_script_runtime.md` → `G04_EVENT_SCRIPT_RUNTIME.md` | agent-1 (run 51876408928, IP 100.89.226.116) | — | live/doing |
| G05 Endings, credits, staff roll + unlock persistence | `G05_endings_credits.md` → `G05_ENDINGS_CREDITS.md` | agent-11 (run 51878307820, IP 100.64.193.103) | — | live: initial G05 assigned 01:37:35 UTC |
| G06 Meta/progression screens + faithful save/continue | `G06_meta_screens_save.md` → `G06_META_SCREENS_SAVE.md` | agent-4 (replacement run 51877868014, IP 100.89.243.124) | — | live: loaded existing G06 01:33:28 UTC |
| G07 Match/asset fidelity residue (RunSkill, DG_Pick, T2DArray_Choise, BurnFireField, ChromaKey, board VFX, rule_change==false) | `G07_match_asset_fidelity.md` → `G07_MATCH_ASSET_FIDELITY.md` | agent-3 | — | assigned/doing |
| G08 3D intro/bar visual fidelity residue + guide/subtitle/postFX | `G08_intro_3d_fidelity.md` → `G08_INTRO_3D_FIDELITY.md` | agent-12 (run 51878593646, IP 100.95.40.21) | — | live: initial G08 assigned 01:39:52 UTC |
| G09 Mac verification + canonical delivery | `G09_verification_delivery.md` → `G09_VERIFICATION_DELIVERY.md` | main + Mac `agent` runs | after G source merges | pending |
| G10 Text/localization fidelity + typography | `G10_text_localization_fidelity.md` → `G10_TEXT_LOCALIZATION_FIDELITY.md` | agent-6 | — | RDP run 51876728996 live 01:26 UTC IP `100.105.128.101`, G10 assigned, g20 watchdog, shortcuts verified |
| G11 Title/menu/comics-CG gallery + transitions | `G11_menu_comics_gallery.md` → `G11_MENU_COMICS_GALLERY.md` | agent-7 | — | RDP run 51876736655 live 01:26 UTC IP `100.127.199.92`, G11 assigned, g20 watchdog, shortcuts verified |
| G12 Progression mechanics (difficulty/challenge/rewards/growth) | `G12_progression_mechanics.md` → `G12_PROGRESSION_MECHANICS.md` | agent-8 | — | RDP run 51876744318 live 01:26 UTC IP `100.97.118.5`, G12 assigned, g20 watchdog, shortcuts verified |
| G13 Match HUD 2D layout/animations | `G13_match_hud_fidelity.md` → `G13_MATCH_HUD_FIDELITY.md` | agent-9 | — | RDP run 51876751838 live 01:26 UTC IP `100.72.243.12`, G13 assigned, g20 watchdog, shortcuts verified |
| G14 Platform/input/lifecycle + device readiness | `G14_platform_input_lifecycle.md` → `G14_PLATFORM_INPUT_LIFECYCLE.md` | agent-10 | — | RDP run 51876759467 live 01:26 UTC IP `100.89.155.62`, G14 assigned, g20 watchdog, shortcuts verified |

Total workstreams: **14** (G01–G08 + G10–G14 coding/fidelity = 13 packages, **one dedicated Windows RDP agent each** across **13 RDP agents** after user asked to scale beyond 10; + G09 Mac verification/delivery on macOS CI + main). Fleet limit raised from 5 to **20 agents** (`70fe729`; `e7d924a` adds initial task map 11=G05, 12=G08, 13=G03, watchdog g22). 100% also depends on G09 Mac verification/fix waves and PENDING ASSET recovery (original audio/video/missing WB/T2DArray assets not in Windows workspace) — cannot be claimed from coding packages alone. Every G report is excluded from task4 X/20.

## 3. OpenCode desktop visibility — fixed

- Root cause: live TUI ran only on console session 2 (`runneradmin`); RDP user profile is host-suffixed `C:\Users\RDP.runnervm4wwbs`, so Startup shortcut under `C:\Users\RDP` never ran and no desktop shortcut/task existed for the interactive RDP session.
- Fix (repo commit `3afcfb2` in `scripts/windows-rdp/setup-agent-automation.ps1`, deployed to all 5 live agents):
  - Desktop shortcuts `OpenCode Live Agent <n>.lnk` + `OpenCodeAgentTerminal.lnk` in `C:\Users\Public\Desktop` and every user profile Desktop (incl. `RDP.runnervm4wwbs`, `runneradmin`). No Startup-folder shortcut (removed in `4a01ab9` to avoid double launch with the logon task).
  - Scheduled task `OpenCodeRdpTerminal`: AtLogOn user `RDP`, Interactive, Highest, runs `open-agent-terminal.ps1 -AgentNumber <n> -WorkDir C:\agent-kit`; auto-starts now if session active.
- Verified: agent-1 (RDP session 1 Active) terminal.log `attaching TUI agent=1 user=RDP` at 01:07:02, opencode+powershell running in session 1; agent-2 RDP session 1 (Disconnected) already running attached TUI since 00:57:04. Agents 3/4/5 have Public+profile shortcuts and AtLogOn task Ready; TUI attaches when RDP user logs in.

## 4. Planned verified units for `task.txt` (overall G phase) — 20 × 5% = 100%

A `step` is called only after Mac build/simulator/device evidence passes for the unit.

1. G01 source in main + `swiftc -parse`/sim build rc=0 (static-reviewed Windows deliverable merged)
2. G01 audio functional verified: BGM/SE/voice playback logs, missing-asset silent log, Settings volumes live/zero/mute
3. G02 search scene source compiled + walk/camera/FOV/Speed/LookSens/specialEffect + interact points/prop states verified in simulator
4. G03 search rules/UI source compiled + rules matrix vs Scripts/data + loop E2E verified (search → result/dialogue → next match; pause resumes same state)
5. G04 script runtime parser/opcode source compiled + unit evidence
6. G04 event flows verified: opening regression + post-match EVENT_030–230 + Challenge + choices + end hook
7. G05 endings triggers/selection compiled + WB_Ending/WB_Ending_Kari scenes verified + real Title Credits entry
8. G05 credits/staff roll verified + unlock/gallery persistence across relaunch
9. G06 meta screens source compiled (TrickList, TipsList, SoulResult, ItemGet, RewardAccept, SharedDialogue/BlackBelt/Approach/FamTrickHelp/CardBurnFX as evidenced) + visual verification
10. G06 faithful save/continue serialization + relaunch resume at original resume point verified
11. G07 match/asset gaps resolved + compiled + simulator shots/E2E (RunSkill movie, DG_Pick, T2DArray_Choise, BurnFireField, ChromaKey, rule_change==false, board VFX/liquid/glow)
12. G08 intro/bar lighting/material/shader + guide/subtitle + postFX/DOF + specialEffect gating verified with before/after shots
13. G10 text/localization lookup + typography source compiled + visible strings/screens verified vs text tables
14. G11 title/menu/difficulty/comics/CG screen + transition source compiled + visual/navigation verified
15. G12 progression mechanics (difficulty/alcohol band/challenge/rewards/cross-match growth) compiled + rules/E2E matrix verified
16. G13 match HUD 2D layout/widget states/animations compiled + screenshots verified against WB data
17. G14 platform input/lifecycle/Info.plist compiled + simulator checks (background/foreground, multi-touch, scaling) + device-readiness disclosed
18. Regression combined run: U14 menu + U16 settings + U17 match E2E + F01/F03/F04/F06 preserved; full-loop E2E opening → search → match → event/challenge → ending → credits
19. Canonical IPA device build/package/fetch `/var/jb/tmp/dg/DrunkenGoddess.ipa`, `validate_ipa.sh` PASS, version/arch/size/sha256 recorded
20. Evidence ledger/status/overall audit updated, no placeholders/simplified stand-ins left; `set-progress.sh done` readiness

## 5. Next moves

1. Monitor Mac combined run `51874048469` (U14/U16/U17/U20/F01/F03/F04/F06 + candidate IPA); pull reports/shots; when passed, backfill task4 units with separate `use 4` + `step` calls.
2. Sync agent workspaces periodically (`rdp-fleet.sh sync <n>` / reports), review G01–G08 reports as they finish, apply accepted source edits to phone source + repo main, then dispatch Mac verification waves (compile + simulator/screenshots/per-package checks + regression).
3. Keep `stats.txt` refreshed, task/overall ledgers honest; overall % only moves at real verified milestones.

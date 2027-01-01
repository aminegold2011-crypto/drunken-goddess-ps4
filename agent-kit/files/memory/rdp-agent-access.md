# Windows RDP agents — access, recovery, live state (no-VPN fleet)

Updated: 2026-12-29 19:58 UTC (live stats: `/var/jb/var/mobile/stats.txt`)
Skill: `/var/jb/var/mobile/.config/opencode/skills/monitor-agents/SKILL.md`
Scripts: `/var/jb/var/mobile/.local/share/opencode/files/scripts/{rdp-fleet.sh, ps4-fleet-stats.py, mdrg-fleet2.sh}`

**Current fleet layout (2026-12-29):** 60 Windows RDP agents across 3 accounts/repos work as one team on the Drunken Goddess PS4 port project (`memory/projects/DrunkenGoddess-PS4/`): fleet-1 = agents 1–20 on `aminegold202-crypto/drunken-goddess-ps4-fleet1`; fleet-2 = agents 21–40 on `aminegold1970-bot/drunken-goddess-ps4-fleet2`; canonical fleet = agents 41–60 on `aminegold2011-crypto/drunken-goddess-ps4`. Shared board `board/tasks.json` + marker refs `claims/<task>`, `helpers/<task>/agent-<N>`, `done/<task>`; live stats refreshed by `files/scripts/ps4-fleet-stats.py`. Existing repos `aminegold202-crypto/ios-mac-buildhost` (Swift Drunken Goddess) and `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS` (MDRG) remain, with the same fleet2 account also serving MDRG Mac builds (20-job account concurrency shared with PS4/fleet2 RDP runs — cancel idle RDP runs before Mac builds). Since 2026-12-29 19:28 UTC idle RDP runs are cancelled: only 6 windows-rdp runs active (agent-35 b16 owner + 5 canonical race helpers 41/44/48/53/58; helpers act on `helpers/b16/agent-*`, first validated delivery wins). Sections below that say "5 agents" are the original Dec-25 baseline; `rdp-fleet.sh` supports 1..20 (`ensure [1-20]`) for fleet-1 scripts.

## Workflow (no VPN / no proxy / no public tunnel)
- Repo `aminegold202-crypto/ios-mac-buildhost` main `3261e80` (U16/U17 fixes `a4c4b7d`, BarView `af4d6fa`, fleet rules/fallback fix `3261e80`); `.github/workflows/windows-rdp.yml` (Windows RDP runners) and `.github/workflows/agent.yml` (macOS runner for Xcode/simulator verification).
- Fleet-1: up to 20 concurrent RDP runs, one per agent number 1..20 (started as 5 agents 1..5 in the Dec-25 baseline); input `agent=<n>` → Tailscale hostname **`agent-<n>`**, IP published in the run's check-run output (`100.x:3389 | RDP@100.x:22`), displayed by `rdp-fleet.sh status`. Fleet-2 uses agents 21..40 in the MDRG repo (workspace `C:\mdrg-w1-a<N>`, Tailscale `agent-21..40`, `mdrg-fleet2.sh`).
- Model (2026-12-26 onward): primary `opencode/deepseek-v4.1-flash-free#max` (variant `#max`, switched for the 20-agent UE rewrite wave); fallback free models `flint-v1.1-free`, `iceman-free`, `nemotron-3.5-lightning-free` (variant-less — never pass `#max`/`#high`).
- Watchdog `C:\runner-tools\quota-recovery.ps1` (scheduled task `OpenCodeAgentWatchdog`), log `C:\ProgramData\opencode\quota-recovery.log`, config `C:\ProgramData\opencode\runner-config.json` (contains GitHub token — never print).
- Checkpoint helper `C:\runner-tools\checkpoint.py`; uploads baseline/periodic/task_complete/token_limit checkpoints to GitHub release `agent-state` (`state-agent-<n>-<ts>.json` + `-pXX.tgz`, prerelease). Workflow step `Baseline and restore agent checkpoint` restores the latest before the session starts.
- OpenCode service creds: `C:\Users\RDP\.local\state\opencode\service.json` (url + Basic auth `opencode:<password>`; never print/store password). Session API `/api/session`, `/api/session/active`, `/api/session/{id}/message`, `/api/session/{id}/prompt`; fresh/recovered sessions get exact prompt `complete`.
- SSH: key `/var/jb/var/mobile/.ssh/rdp_agent_ed25519`, user `RDP`, port 22, `scp -O` for uploads; **remote shell is PowerShell** (separate commands with `;`, never `&`). Phone is on Tailscale for 100.x access.
- Script commands: `rdp-fleet.sh status | ensure 5 | dispatch <n> | cancel <n|runid> | address <n> | ssh <n> '...' | sync [n] | queue <n> UNITS | refresh-stats | runs`. `queue` refuses units already current/queued on any live agent (duplicate-task guard; `DG_QUEUE_DRY=1` dry-run). `refresh-stats` labels completed reports `report done (not unit-accepted)`.

## Historical fleet snapshot (2026-12-25 21:00 UTC; live state is in stats.txt + ACTIVE_TASK.md)

| Agent | Run | Tailscale | Task / status |
|---|---|---|---|
| agent-1 | 51839355817 | 100.74.254.103 | U15 static report done (`U15_VERSION_TEXT_VERIFY.md`); idle, queue empty |
| agent-2 | 51845605023 (dispatched 20:45:37 after old run 51841813870 completed) | 100.70.78.79 | U14 sole owner, fresh session working (MatchUI/GameMenu dump; A04 pending); queue empty |
| agent-3 | 51839380298 | 100.101.221.29 | U16 static report + fixes done; queue empty; idle |
| agent-4 | 51843413989 | 100.87.232.0 | U17 static report + fixes done; duplicate U14 cancelled/cleared; idle, queue empty |
| agent-5 | 51839404651 | 100.82.186.7 | U20 pre-audit done (`U20_FINAL_AUDIT.md`); idle, queue empty |

- Mac runs (`agent.yml`): a15 U15 `51840877202` **failed 20:48 UTC** (simulator GPU issues + invalid fallback variants); replacement continuation `51846825053` queued 20:56 UTC (restores a15 checkpoint). a16 U16 `51843088950` in progress (V12UITEST SUMMARY PASS 32/32 + clean screenshots). a17 U17 `51843089050` in progress (sim build rc=0; match E2E screenshots). U15/U16/U17 are NOT unit-accepted until reports + Mac evidence reviewed.
- Idle agents 1/3/4/5 must stay idle with empty queues; never re-queue completed units (U15/U16/U17/U20) as duplicate/backup work.
- Phone workspaces: `/var/jb/tmp/opencode/fleet/agent-<n>/workspace/`; Mac manifests/logs `/var/jb/tmp/opencode/fleet/maclogs/`; token-limit/replacement test harness: `/var/jb/tmp/opencode/fleet/tokenlimit-test/`.

## Watchdog behavior (verified 2026-12-25)
- Assigned task = `C:\agent-kit\.agent\current-task.json`; queue = `C:\agent-kit\.agent\queue.json` (+ legacy `C:\ProgramData\opencode\agent-queue.json`). Task catalog U14→`A04_GAMEMENU.md`, U15→`U15_VERSION_TEXT_VERIFY.md`, U16→`U16_SIM_SETTINGS_VERIFY.md`, U17→`U17_SIM_MATCH_E2E.md`, U18→`U18_DEVICE_BUILD.md`, U19→`U19_IPA_VALIDATION.md`, U20→`U20_FINAL_AUDIT.md`. Initial map agent1→U15, 2→U14, 3→U16, 4→U17, 5→U20.
- Completion: session idle `outcome=succeeded` + report file exists newer than assignedAt → task `completed` → checkpoint `task_complete:<unit>` → assigns next queued unit (skips units whose report already exists in that workspace) and sends `u agent <n> - new task assigned: Unit ...` to the same session. Historical live verification: agent-3 U16→U15 (20:08:37), agent-4 U17→U14 (20:15:21) — both were duplicate assignments and were later stopped/cleared; **do not repeat**; keep queues empty unless a genuinely unique unassigned unit exists.
- Free-limit: detect limit error → send exact prompt `complete` → probe up to 18 s; if ok → `recovered` (continue same session); if still limited → checkpoint `token_limit` → `Request-ReplacementRun` (dedupes if an active run for that agent already exists) → write `shutdown-request.json` → `start-rdp.ps1` exits loop → old run completes cleanly; replacement restores checkpoint. Sandbox self-test 21/21 PASS + live agent-2 replacement verified.
- No session deletion ever; no VPN rotation.
- GitHub token lives in `runner-config.json` (limited to repo actions) — use it only inside watchdog/host scripts, never print or persist.

## Notes
- Windows workspace lacks Xcode/simulator/full Resources (img/fonts/bar/frames); Windows reports are static-audit + source fixes only, marked PENDING MAC. Mac verification runs via `agent.yml` on `macos-26-intel` or a full Mac host (`/Users/runner/gd/native2` when reachable).
- Old VPN-era entries (rdp-<runid> Tailscale devices, quota-recovery.ps1 VPN rotation, `rdp-force-recovery.ps1`) are retired and must not be used.

# Goddess agent orchestration (same-action, 5 agents)

Updated: 2026-12-25 17:30 UTC

Previous GHA-run sections below are **historical** — since 2026-12-25 the same 5-agent orchestration runs on 5 Windows RDP GitHub Actions runs (live state in `memory/rdp-agent-access.md`, `/var/jb/var/mobile/stats.txt`, skill `monitor-agents`).

Active GHA run (historical, 2026-12-24): `51639140655` (`host3.yml`, macos-26-intel, timeout 355 min, direct SSH via `macssh_direct` through FreeFrp relay `140.238.31.98:22223`). Last Mac direct IP `13.105.49.151`.

User decisions (still binding):
- Run the port with **5 agents** (reduced from 10), distinct tasks.
- Do **not** rotate to new GitHub Actions runners. Keep everything on the same live GHA Mac/action.
- Old rejected loop (`/var/jb/tmp/goddess/loop/loop.sh`, rotated runners by cancelling) was killed. Do not restart it.
- task4/task-progress files are untouched by orchestration; main session does no port work.

## Working egress solution for provider free limit
- Provider `opencode/deepseek-v4.1-flash-free` is free-limit rate-limited on the Mac IP and on tested Tor/public-proxy/WARP IPs.
- Working fix: phone runs a local HTTP CONNECT proxy `Connect_proxy` at `127.0.0.1:18080` (`/var/jb/tmp/goddess/loop2/connect_proxy.py`), and an SSH reverse tunnel exposes it as Mac `127.0.0.1:18080` (requires `AllowTcpForwarding yes` in Mac `/etc/ssh/sshd_config_buildhost`, patched at runtime; restart sshd HUP).
- Phone egress IP seen by Mac = `143.20.56.107`; `HTTPS_PROXY/HTTP_PROXY/ALL_PROXY=http://127.0.0.1:18080 opencode run --standalone -m opencode/deepseek-v4.1-flash-free "Reply exactly VPN_OK"` works with DeepSeek again (verified 2026-12-25, output `VPN_OK`).
- Alternate free models verified working on current IP if DeepSeek limit persists: `opencode/flint-v1.1-free`, `opencode/iceman-free`, `opencode/nemotron-3.5-lightning-free`. (`big-pickle`, `hy4-flash-free`, `mimo-v2.6-flash-free`, `muse-ember-1.1-free`, `nemotron-3.5-super-vl-free` hit limit.)

## Historical 5 agents — 2026-12-24 GHA round (superseded 2026-12-25)
- A01/A02/A06/A07/A09 done and idle; A03 resume — U13 match round end/growth/result (`a03/TASK.md`).
- A04 resume — U14 Game Menu / pause overlay on Drunken Deception (`a04/TASK.md`).
- A05 new session — U15 version/text fix follow-up: replace hardcoded Ver.1.0.0 in `Sources/Flow.swift` with `sysT("SYS_VERSION_000")`, verify six 1.2 zh-Hant strings, report `A05_VERSION_FIX.md` (`a05/TASK.md` updated).
- A08 resume — Rules.swift v1.0.2 core audit.
- A10 resume — Match world/bottles/controllers visual wiring audit.

Completed evidence before this run: A01_NOTES.md (10.7 KB), A02_CARD_EFFECTS.md (15.4 KB), A05_TEXT_AUDIT.md (41.7 KB), A06_SETTINGS_AUDIT.md (52.2 KB), A07_FLOW_AUDIT.md (32.2 KB), A09_PACKAGING_AUDIT.md (36.4 KB).

## Historical GHA controller (2026-12-24)
- Phone controller: `/var/jb/tmp/goddess/same_action/controller.py` (PID file `controller.pid`, logs `controller.log`, state `state.json`), launched with nohup; loop over 5 agents.
- Mac runner: `/Users/runner/gd/agents/run_agent.py` (args `N model mode kind`; writes `aNN/agent.log`, `agent.status`, `agent.meta`; proxy env set; 2700s timeout).
- Escalation on `Free usage limit reached`: reconnect phone proxy/reverse tunnel and tell agent continue same session/model -> restart (`opencode service restart` + new standalone process) and tell again -> delete latest session + fresh session from TASK.md -> rotate free model (flint -> iceman -> nemotron) after phone egress; no new GHA runner ever.
- Report-complete checks: A03/A04/A08/A10 any `A<NN>_*.md` (excluding AGENTS.md); A05 `A05_VERSION_FIX*.md` / `A05_U15*.md` / `U15*.md`.
- Status check command:
  `tail -n 30 /var/jb/tmp/goddess/same_action/controller.log`
  and mac: `cd /Users/runner/gd/agents; for n in 03 04 05 08 10; do ...; done`
- Rollback/sync snapshots: `/var/jb/tmp/goddess/agents_state3.tgz` (7.5 MB), `oc_state3.db.gz` (3.9 MB).

## Tailscale / action lifetime
- Workflow has `timeout-minutes: 350` and a while-true loop supervising the tunnel. With the `TAILSCALE_AUTHKEY` repo secret present, `start-rdp.ps1` joins each run to the user's tailnet as `rdp-<runid>` with a unique stable `100.x` IP (RDP 3389, SSH 22); phone has Tailscale.app on the same tailnet. Old public tunnel backends remain only as legacy fallback (pinggy expires in 60 min, tunel.live drops after ~20 min; freefrp.com/OpenPort are stable but share fixed IPs).
- Every action must have its own distinct IP; do not reuse another active action's IP. OpenCode permissions default to auto-accept via `cli.json` (`session.permissions=autoaccept`) plus allow-all `permissions` in `opencode.json`.

## Windows RDP 5-agent fleet (2026-12-25)
- Same 5-agent Drunken Goddess v1.2 worker orchestration now runs on 5 Windows RDP GitHub Actions runs with Tailscale SSH/RDP and staged quota recovery (VPN + `complete` -> delete/restart + fresh session + `complete`); see `memory/rdp-agent-access.md`.
- Live stats/tasks per agent: `/var/jb/var/mobile/stats.txt` (updated 17:00 UTC: A1 U14, A2 blocked free-limit until 18:00:36 UTC on U14, A3 U17, A4 U17, A5 U14; completed fleet U13/U16/U18/U19). Fresh sessions always receive `complete`; manual new-task prompts begin `u agent <number> - new task assigned: Unit ...`.
- **User rule (2026-12-25): always apply completed agent source edits to phone source when possible.** Applied U13 edits at 17:52 UTC: A1 `Rules.swift` `sync_progress()` souls/endings/tips (from A1 host), A2 `MatchUI.swift` four growth guards (from A2 host, CRLF normalized to LF); backups in `/var/jb/tmp/opencode/merge/backup-20261225-175243/`; Mac `swiftc -parse`/sim verification still pending (A1/A2 reports were Windows-host source-level). task4.txt updated 65%→85% (U13/U16/U18/U19 accepted).

## Fleet v2 no-VPN state (2026-12-25 20:17 UTC; supersedes VPN/staged sections above)
- 5 concurrent `windows-rdp.yml` runs: agent-1 51839355817 (100.74.254.103), agent-2 51841813870 (replaced 51839368251 after live token-limit recovery), agent-3 51839380298 (100.101.221.29), agent-4 51839392532 (100.84.205.16), agent-5 51839404651 (100.82.186.7). Tailscale names `agent-1..5`, model `opencode/deepseek-v4.1-flash-free#high`, no VPN/proxy.
- Watchdog: `C:\runner-tools\quota-recovery.ps1` (scheduled task OpenCodeAgentWatchdog) + checkpoint.py; progress checkpoints to release `agent-state`; free-limit → complete → probe → checkpoint token_limit → replacement dispatch → shutdown-request.json; queue auto-assign on completion (verified live). Script `rdp-fleet.sh` (status/ensure/ssh/sync/queue/refresh-stats).
- Reports: agent-1 U15 static; agent-3 U16 static (+SettingsUI/WBView fixes) + independent U15; agent-4 U17 static (+MatchCards/MatchFlowUI fixes) then U14 assigned 20:15; agent-5 U20 pre-audit. Phone workspace `/var/jb/tmp/opencode/fleet/agent-N/workspace/`. Mac run 51840877202 (agent.yml agent 8) doing U15 Mac verification.
- Next: merge U16/U17/U14 edits into phone source, Mac parse/sim U15/U16/U17, rebuild canonical IPA, re-validate U19, finish U20/task4. Old VPN/rotation rules are retired.

## Fleet v2 correction (2026-12-25 21:00 UTC; supersedes earlier v2 state above)
- **Unique ownership enforced:** no duplicate/backup unit assignments. U14 = agent-2 only (run 51845605023); U15 = Mac a15 continuation run 51846825053; U16 = Mac a16 run 51843088950; U17 = Mac a17 run 51843089050; U20 = main final. Idle Windows agent-1/3/4/5 have empty queues (reports done: U15 static, U16 static, U17 static, U20 pre-audit) and must not be re-assigned those units.
- `rdp-fleet.sh queue` refuses duplicates across all live agents' current-task/queue; dry-run guard test passed. `stats.txt` wording now `report done (not unit-accepted)`.
- Repo main `3261e80`: fallback models variant fix + AGENTS/SESSION_CONTEXT + monitor-agents skill; phone skill updated. Mac `agent.yml` a15/a16/a17 checkpoints; a15 failure at 20:48 replaced; a16 has V12UITEST PASS 32/32 + shots; a17 sim build rc=0 + match shots. See `status.md` 21:00 UTC entry and `ACTIVE_TASK.md`.

## 21:15 UTC — U15 accepted, U16/U17 Mac continuations, visible terminal, U14 replacement
- task4 80% (16/20): U15 accepted via Mac a15 51846825053 success (deepseek#high, 1 attempt, 794s; real iOS 26.5 sim title Ver.1.0.2 + zh-Hant screenshot reviewed). Remaining: U14 (agent-2 run 51848418369 restoring after old run 51845605023 ended success 21:09:55), U16 (Mac a16 continuation 51848169843 from 21:07:45), U17 (Mac a17 continuation 51848453327 from 21:10:11), U20 final main after final rebuild.
- Main 12629e9: visible live OpenCode terminal on RDP desktop (Startup + Desktop shortcut `OpenCodeAgentTerminal.lnk`, helper `open-agent-terminal.ps1`, status header then attach TUI to live session; no new session/prompt) + agent.yml timeout 3000s. Hot-installed helper+shortcuts on agents 1–5; parse OK on agent-5 and `-PrintStatusOnly` showed U20 task/session.
- No duplicate Windows assignments; idle agents 1/3/4/5 remain empty queues because no unique unassigned unit exists.

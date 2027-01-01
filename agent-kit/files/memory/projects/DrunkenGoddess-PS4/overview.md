# Drunken Goddess PS4 port (team-60 fleet)

Updated: 2026-12-29 19:58 UTC

## Identity / repos / accounts
- **Canonical repo:** `aminegold2011-crypto/drunken-goddess-ps4` — main is the merge/CI target; local clone `/var/jb/var/mobile/deepseek/ps4-drunken-goddess/project`, branch `integ/wave2`.
- **Fleet-1 repo:** `aminegold202-crypto/drunken-goddess-ps4-fleet1` — agents 1–20 (workflow `windows-rdp.yml`).
- **Fleet-2 repo:** `aminegold1970-bot/drunken-goddess-ps4-fleet2` — agents 21–40 (workflow `windows-rdp.yml`).
- **Canonical fleet:** agents 41–60 run `windows-rdp.yml` in the canonical repo.
- **Shared board:** `board/tasks.json` (140 tasks total), atomic marker refs `claims/<task>`, `helpers/<task>/agent-<N>`, `done/<task>`, commits `FLEET <json>`; helper CLI `agent-kit/bin/fleet-board.py`.
- **Live stats:** `/var/jb/var/mobile/stats.txt` refreshed by `files/scripts/ps4-fleet-stats.py`; monitoring script `files/scripts/ps4-fleet-monitor.py`.

## Team-60 design (user requirement, captured 2026-12-29)
- User wants **all 60 Windows RDP agents** (3 GitHub accounts × 20 concurrent runners) as one cooperating team: every agent can connect to every other (same Tailscale tailnet, hostnames `agent-1..agent-60`, hosts file synced every 2 min); agents pick tasks from the shared task pool; when one finishes it helps unfinished tasks before going idle/shutdown.
- **Never put the SSH private key in the repo** (repos are public). `FLEET_SSH_KEY` + `FLEET_SSH_PUB` live in GitHub Actions secrets and are installed at runtime to `C:\ProgramData\opencode\fleet\id_ed25519` + RDP user `.ssh`, outside the checkpointed workspace.
- Each GitHub account has a ~20 concurrent-job cap shared across its workflows. **Idle RDP runs consume that cap:** 20 fleet2 RDP runs blocked the MDRG device build on `aminegold1970-bot` until idle runs were cancelled (2026-12-29 ~19:31 UTC).
- **Racing the last tasks (user directive 2026-12-29):** when few tasks remain, give them to idle/off-RDP agents to race the owner (`helpers/<task>/agent-<N>` refs; first validated delivery wins) and turn off idle RDP runs. b16 race example: owner agent-35 (fleet2) + canonical helpers 41/44/48/53/58.

## Build / CI / merge facts
- Workflows in canonical repo: `build-host.yml` (Linux GCC + Windows MSVC C++17/C++20), `validate-repo.yml` (`tools/ci/validate_repo.py`, python suite + full C++ tests), `build-ps4.yml` (OpenOrbis v0.5.4 cross-compile matrix, GNM PKG, full fake-PKG; **workflow_dispatch + pull_request only, not push-triggered**), `ps4-openorbis-ci.yml`.
- Local merge flow: merge done task branches into local `integ/wave2` (resolve CMake/README conflicts keep-both), run quick gate `tools/ci/validate_repo.py --quick` with real-path TMPDIR and Python 3.9 (log `/var/jb/tmp/opencode/dg-quick-merge<N>.log`), then push `origin HEAD:main`. Quick gate skips C++/CMake configure — CI host-ci/validate is the real compile check.
- Typical quick gate result: 20 passed / 0 failed / 15 skipped, ~320–550 s.
- PS4 outputs: OpenOrbis ELF + GNM/GNMX renderer + **fake/unsigned PKG** (s14 full app+bundle fake-PKG pipeline; i02/s08 minimal/firstlight fake PKG in CI). No Sony SDK keys → **hardware install/run PENDING** (no console).
- CI gotchas fixed 2026-12-29: root CMake required-target ordering (`dg_fam_integration` after `src/runtime`), `dg_runtime` lib renamed `dg_video_runtime` (all consumers updated), `namespace internal` alias under MSVC (C2386), `loc_ui_integration_report.json` byte mismatch after notice text change, Python 3.9 `Path.write_text(newline=)`, CRLF repo hygiene.

## Key scripts / commands
- `files/scripts/ps4-fleet-stats.py` → refresh `/var/jb/var/mobile/stats.txt` (lists active racing helpers too).
- `files/scripts/ps4-fleet-monitor.py` — fleet delta watcher.
- `files/scripts/set-progress.sh` — task tracking (`task.txt` PS4 port 90% at 139/140).
- Push pattern with token from `/var/jb/var/mobile/deepseek/aminegold2011-crypto.token` via `git -c credential.helper= push` (never print token).

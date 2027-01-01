# Shared skills, notes, memory, and progress (PS4 RDP fleet)

These resources are provisioned fresh on every RDP and are part of the agent workspace.

- **Skills (auto-loaded by OpenCode):** `%USERPROFILE%\.config\opencode\skills\<name>\SKILL.md`
  - `ps4-fleet` - shared task board, fleet chat, branch/report lifecycle
  - `faithful-reconstruction` - evidence-backed reconstruction rules and evidence ledger
  - `ios-port-playbook`, `monitor-agents`, `session-continuity`, `task-progress`, `user-instructions-first`
  Read the relevant skill before acting. They are copied from the coordinator's own skills on every RDP.
- **Share folder / notes and memory baseline:** the coordinator's current
  `.local/share/opencode/files/` is synced into the repo at `agent-kit/files/`,
  checked out with the repo clone at `repo\agent-kit\files\`, and copied fresh
  into each RDP at `%USERPROFILE%\.local\share\opencode\files\` (a real local
  copy, not a live junction to the phone). It is reference data and is NOT
  restored across replacement RDPs (each RDP re-provisions it from the repo):
  - `memory\` - `ACTIVE_TASK.md`, `user-preferences.md`, `projects\<name>\status.md`, etc.
  - `docs\` - notes and guides
  - `scripts\` - reusable helper scripts
  Keep durable work in `repo\` and `.agent\progress\`; phone paths like
  `/var/jb/var/mobile/.local/...` mentioned in phone-oriented skills do not exist here.
- **External session transcripts (all previous seasons, plural):** before every restart/replacement the watchdog saves the
  current OpenCode session to the canonical repo under `seasons/agent-<N>/history/<season-id>.md` + `.json`
  and updates `history/index.json` + `latest.md` + `.json` (archive branch `agent-<N>/session-log`, secrets redacted).
  Previous seasons are preserved in the repo (normal fast-forward commits, never orphan force-pushes). On a new RDP the
  watchdog fetches latest + all previous seasons to `.agent\session-log\latest.md` + `.json` and `.agent\session-log\history\`;
  read them directly, or run `python bin\session_archive.py list --agent <N>` and
  `python bin\session_archive.py read --agent <N> --season <id|latest>`. It is never imported/injected into OpenCode's session DB.
- **Complete the recompile + model choice & task assignment:** COMPLETE the Drunken Goddess Reflux PS4 recompile/final build
  now — finish every remaining DG board task/helper (single-file PKG, final release gate, PS4 crash fix) and do not stop
  until the final verified package is delivered; Taming stays paused. Pick whatever OpenCode model you want per task
  (`.agent\model.json` for the next watchdog session, or `/models` in the TUI). All 60
  agents work Drunken Goddess Reflux; pick tasks from the board, split long/time-limited
  tasks, and assign concrete subtasks to peer RDP agents.
- **Helpers debug + review + compare against original game:** every DG helper (including p93/p95 helpers) must debug the real recompile, independently cross-review owner/peer changes, and compare behavior/assets/rendering/audio/video/save-load/logic against the original game (`C:\dgps4-cache\original`: exe dumps/pseudocode/xrefs, cooked data, WARP/original traces, goldens/playthrough parity), reproducing claims with real commands and reporting concrete bugs/mismatches/fixes. Do not rubber-stamp packaging/gate checks; flag placeholders or fake passes.
- **Big-team split for p93/p95:** `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` on main assigns every agent a concrete debug/review/compare-against-original-game subtask row across 6 squads (2 owners + 57 working helpers; agent-20 stays minimal/fresh test RDP). Find your agent number row, announce/coordinate in `#p93` or `#p95`, push concrete bugs/mismatch lists/reviewed fixes + exact commands/hashes on your `help-<task>` branch, and take another unfinished row when done.
- **No idle agents — phone REST dispenser (2027-01-01):** the phone runs `ps4-task-dispenser-rest.py` every 60s: any idle non-reserved agent (all except reserved test RDP agent-20) gets an open unclaimed task if one exists, otherwise an auto-helper ref on an active task (fewest helpers first, explicit HELP requests first, Taming tamXX cap 8 per task, DG cap 60). Claims/helper refs created for agent-N are resumed automatically by the RDP watchdog (`next` returns resume-claim / resume-helper) — never sit idle while any assignable board work exists. Taming tasks tam07-tam11 are active again after p95 (paused banner in old briefs is historical).
- **Parity fix-as-found (2027-01-01):** confirmed parity mismatches are fixed immediately in parallel — small fixes on the parity/helper branch, larger fixes via board tasks `fix01`-`fix11` — and the affected original-vs-port comparison is re-run after the fix; never wait for all parity tracks to close.
- **Parity queue + idle RDP off (2027-01-01 user directive):** after finishing any task/helper row, run `fleet-board.py next --agent <N>` and take the next open/helper assignment — including the `par01`-`par14` original-vs-port parity tracks in `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`. Each parity deliverable compares the ORIGINAL game (`C:\dgps4-cache\original`) against the current port/candidate with real commands, hashes, outputs and mismatch lists; no rubber-stamps. If the board has no assignable work left, the watchdog checkpoints and turns the RDP off cleanly instead of idling.
- **Crash error to fix:** the user tested the gofile interim TEST-ONLY package
  `https://gofile.io/d/izfkEH6A` (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
  on PS4 and it keeps giving a crash error. Find the root cause and ensure it is fixed and
  verified in the final version before completion.
- **Progress that survives a new RDP (restore allowlist):** pushed git branches, `repo\`
  changes in the workspace, `work\` artifacts, `.agent\current-task.json`, and progress
  notes under `.agent\progress\` / `.agent\notes\` (plus AGENTS.md/GLOBAL_AGENTS.md and
  agent-kit helpers). Write durable findings in `repo\` and `.agent\progress\`; do not
  keep progress only in the chat session or share folder.
- **Fresh runtime on every new RDP:** OpenCode CLI, OpenCode session DB/auth/cache/config,
  the local share-folder copy under `%USERPROFILE%\.local\share\opencode\files\`
  (re-provisioned from repo `agent-kit/files/`), diagnostics/downloads, watchdog/limit state,
  and old runs are NOT restored. The
  watchdog runs `/restart` first, then fetches the external session archive and
  resumes the restored task in a brand-new OpenCode session.
- **Full RDP control & peers:** you are local admin on your RDP (install any tools, edit repo
  files on your branch, deliver with `ps4-git.py`); talk to peers with `fleet-talk.py` and
  SSH into peer RDPs (`ssh agent-<M>`) to help, debug, or fix/unblock a stuck or limited peer.
- **Provider free limit:** the watchdog automatically checkpoints durable progress and
  dispatches a brand-new RDP for the same agent on every free-limit hit (no waiting/parking);
  the new RDP restores your task and runs `/restart` first.
- **Never** put tokens, passwords, SSH/Tailscale keys, or secret env values in memory files,
  notes, git, or logs. Refer to secret names only.

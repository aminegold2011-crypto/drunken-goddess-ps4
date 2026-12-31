# Shared skills, notes, memory, and progress (PS4 RDP fleet)

These resources are provisioned fresh on every RDP and are part of the agent workspace.

- **Skills (auto-loaded by OpenCode):** `%USERPROFILE%\.config\opencode\skills\<name>\SKILL.md`
  - `ps4-fleet` - shared task board, fleet chat, branch/report lifecycle
  - `faithful-reconstruction` - evidence-backed reconstruction rules and evidence ledger
  - `ios-port-playbook`, `monitor-agents`, `session-continuity`, `task-progress`, `user-instructions-first`
  Read the relevant skill before acting. They are copied from the coordinator's own skills on every RDP.
- **Share folder / notes scratch:** each RDP gets its own fresh local folder at
  `%USERPROFILE%\.local\share\opencode\files\` (empty at RDP start; NEVER copied
  from the phone user's `.local` and NEVER checked out from the repo). It is
  local-only scratch and is NOT restored across replacement RDPs:
  - `%USERPROFILE%\.local\share\opencode\files\memory\` - optional temporary notes
  - `%USERPROFILE%\.local\share\opencode\files\docs\` - optional temporary docs
  - `%USERPROFILE%\.local\share\opencode\files\scripts\` - optional temporary scripts
  Keep durable work in `repo\` and `.agent\progress\`; phone paths like
  `/var/jb/var/mobile/.local/...` mentioned in phone-oriented skills do not exist here.
- **External session transcript (season):** before every restart/replacement the watchdog saves the
  current OpenCode session to the canonical repo under `seasons/agent-<N>/latest.md` + `.json`
  (archive branch `agent-<N>/session-log`, secrets redacted). On a new RDP the
  watchdog fetches it to `.agent\session-log\latest.md`; read that file directly if present
  and relevant. It is never imported/injected into OpenCode's session DB.
- **Model choice & task assignment:** pick whatever OpenCode model you want per task
  (`.agent\model.json` for the next watchdog session, or `/models` in the TUI). All 60
  agents work Drunken Goddess Reflux; pick tasks from the board, split long/time-limited
  tasks, and assign concrete subtasks to peer RDP agents.
- **Crash error to fix:** the user tested the gofile interim TEST-ONLY package
  `https://gofile.io/d/izfkEH6A` (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
  on PS4 and it keeps giving a crash error. Find the root cause and ensure it is fixed and
  verified in the final version before completion.
- **Progress that survives a new RDP (restore allowlist):** pushed git branches, `repo\`
  changes in the workspace, `work\` artifacts, `.agent\current-task.json`, and progress
  notes under `.agent\progress\` / `.agent\notes\` (plus AGENTS.md/GLOBAL_AGENTS.md and
  agent-kit helpers). Write durable findings in `repo\` and `.agent\progress\`; do not
  keep progress only in the chat session or local share folder.
- **Fresh runtime on every new RDP:** OpenCode CLI, OpenCode session DB/auth/cache/config,
  the fresh local share folder under `%USERPROFILE%\.local\share\opencode\files\`,
  diagnostics/downloads, watchdog/limit state, and old runs are NOT restored. The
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

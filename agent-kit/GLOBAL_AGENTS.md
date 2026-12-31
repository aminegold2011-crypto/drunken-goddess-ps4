# Shared skills, notes, memory, and progress (PS4 RDP fleet)

These resources are provisioned fresh on every RDP and are part of the agent workspace.

- **Skills (auto-loaded by OpenCode):** `%USERPROFILE%\.config\opencode\skills\<name>\SKILL.md`
  - `ps4-fleet` - shared task board, fleet chat, branch/report lifecycle
  - `faithful-reconstruction` - evidence-backed reconstruction rules and evidence ledger
  - `ios-port-playbook`, `monitor-agents`, `session-continuity`, `task-progress`, `user-instructions-first`
  Read the relevant skill before acting. They are copied from the coordinator's own skills on every RDP.
- **Share folder / notes-memory baseline:** read externally from the repo at
  `repo\agent-kit\files\` (checked out fresh from `main`; NOT linked/injected into
  OpenCode's profile `%USERPROFILE%\.local\share\opencode\files`):
  - `repo\agent-kit\files\memory\` - `ACTIVE_TASK.md`, `user-preferences.md`, `projects\<name>\status.md`, etc.
  - `repo\agent-kit\files\docs\` - notes and guides
  - `repo\agent-kit\files\scripts\` - reusable helper scripts
  Treat it as a read-only baseline; edits there are NOT restored across replacement RDPs
  unless committed to the repo.
- **External session transcript:** before every restart/replacement the watchdog saves the
  current OpenCode session to repo branch `agent-<N>/session-log`
  (`agent-sessions/agent-<N>/latest.md` + `.json`, secrets redacted). On a new RDP the
  watchdog fetches it to `.agent\session-log\latest.md`; read that file directly if present
  and relevant. It is never imported/injected into OpenCode's session DB.
- **Progress that survives a new RDP (restore allowlist):** pushed git branches, `repo\`
  changes in the workspace, `work\` artifacts, `.agent\current-task.json`, and progress
  notes under `.agent\progress\` / `.agent\notes\` (plus AGENTS.md/GLOBAL_AGENTS.md and
  agent-kit helpers). Write durable findings in `repo\` and `.agent\progress\`; do not
  keep progress only in the chat session or share folder.
- **Fresh runtime on every new RDP:** OpenCode CLI, OpenCode session DB/auth/cache/config,
  the share folder, diagnostics/downloads, watchdog/limit state, and old runs are NOT
  restored. The watchdog runs `/restart` first, then fetches the external session archive
  and resumes the restored task in a brand-new OpenCode session.
- **Full RDP control & peers:** you are local admin on your RDP (install any tools, edit repo
  files on your branch, deliver with `ps4-git.py`); talk to peers with `fleet-talk.py` and
  SSH into peer RDPs (`ssh agent-<M>`) to help, debug, or fix/unblock a stuck or limited peer.
- **Provider free limit:** the watchdog automatically checkpoints durable progress and
  dispatches a brand-new RDP for the same agent on every free-limit hit (no waiting/parking);
  the new RDP restores your task and runs `/restart` first.
- **Never** put tokens, passwords, SSH/Tailscale keys, or secret env values in memory files,
  notes, git, or logs. Refer to secret names only.

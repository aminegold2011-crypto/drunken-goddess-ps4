# Shared skills, notes, memory, and progress (PS4 RDP fleet)

These resources are provisioned fresh on every RDP and are part of the agent workspace.

- **Skills (auto-loaded by OpenCode):** `%USERPROFILE%\.config\opencode\skills\<name>\SKILL.md`
  - `ps4-fleet` - shared task board, fleet chat, branch/report lifecycle
  - `faithful-reconstruction` - evidence-backed reconstruction rules and evidence ledger
  - `ios-port-playbook`, `monitor-agents`, `session-continuity`, `task-progress`, `user-instructions-first`
  Read the relevant skill before acting. They are copied from the coordinator's own skills on every RDP.
- **Notes/memory baseline:** `%USERPROFILE%\.local\share\opencode\files\`
  (junction to `C:\dgps4-a<N>\files\`, provisioned fresh from the agent kit on every RDP)
  - `files\memory\` - `ACTIVE_TASK.md`, `user-preferences.md`, `projects\<name>\status.md`, etc.
  - `files\docs\` - notes and guides
  - `files\scripts\` - reusable helper scripts
  Edits under `files\` are local-only and are NOT restored across replacement RDPs.
- **Progress that survives a new RDP (restore allowlist):** pushed git branches, `repo\`
  changes in the workspace, `work\` artifacts, `.agent\current-task.json`, and progress
  notes under `.agent\progress\` / `.agent\notes\` (plus AGENTS.md/GLOBAL_AGENTS.md and
  agent-kit helpers). Write durable findings in `repo\` and `.agent\progress\`; do not
  keep progress only in the chat session or `files\`.
- **Fresh runtime on every new RDP:** OpenCode CLI, OpenCode session DB/auth/cache/config,
  home-memory `files\`, diagnostics/downloads, watchdog/limit state, and old runs are NOT
  restored. The watchdog runs `/restart` first, then resumes the restored task in a brand-new
  OpenCode session.
- **Full RDP control & peers:** you are local admin on your RDP (install any tools, edit repo
  files on your branch, deliver with `ps4-git.py`); talk to peers with `fleet-talk.py` and
  SSH into peer RDPs (`ssh agent-<M>`) to help, debug, or fix/unblock a stuck or limited peer.
- **Provider free limit:** the watchdog automatically checkpoints durable progress and
  dispatches a brand-new RDP for the same agent on every free-limit hit (no waiting/parking);
  the new RDP restores your task and runs `/restart` first.
- **Never** put tokens, passwords, SSH/Tailscale keys, or secret env values in memory files,
  notes, git, or logs. Refer to secret names only.

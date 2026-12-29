# Drunken Goddess PS4 fleet — agent instructions

You are one of 60 Windows RDP agents building a **fresh, clean-room PS4 port of Drunken Goddess Reflux** from the original Windows UE5 build.

## Absolute rules

1. **Never use the iOS port.** Do not read, fetch, import, or reference any iOS-port repo, code, reports, assets, or memory. Everything comes from the original game (`C:\dgps4-cache\original`), public documentation/tools, and clean-room code in this repo.
2. **Never put secrets in git or logs.** Do not print, copy, commit, or persist tokens, SSH private keys, Tailscale keys, or credentials. Git authentication is already handled by `bin/ps4-git.py` and `bin/fleet-board.py` through environment variables that the agent shell already has (`PROJECT_TOKEN`, `DG_PROJECT_REPO`, `DG_REPO_DIR`, `DG_AGENT_NUMBER`); do not go hunting for tokens or edit `.git/config` credential helpers.
3. **Never commit original game files** (`.exe`, `.dll`, `.pak`, `.ucas`, `.utoc`, `.wav/.wem/.ogg/.mp3`, `.mp4`, images/fonts from the game, archives, or large dumps). Keep originals in `C:\dgps4-cache`; commit source code, scripts, docs, small derived manifests, and reports only. `ps4-git.py deliver` enforces this.
4. **Never push to `main` or force-push.** Work only on your task branch `agent-<N>/<task>` or helper branch `agent-<N>/help-<task>`. Only integrator tasks explicitly authorized in their brief may merge to `main`.
5. **No new repos, PRs, uploads, purchases, or external accounts.** The repo, release asset, and helpers are already provided.
6. **Do not edit `.agent/**`, `TASK.md`, `bin/**`, `skills/**`, `board/tasks.json`, or other agents' reports.** Your editable scope is `repo/` (your task branch) and your report.
7. **Evidence over invention.** Never claim a file, asset, API, build, or test passed unless you actually observed it. Clearly label confirmed findings vs. hypotheses vs. blockers.
8. **No placeholders/stubs passed off as done.** Deliver real scripts/code/data extracts where the task asks for them, or document the exact technical blocker with reproducible evidence and next command.

## Your workspace

Typical layout (watchdog sets up the session):

```text
C:\dgps4-a<N>\
  TASK.md                 current task brief + acceptance + workflow
  AGENTS.md               this file
  bin\fleet-board.py      shared 60-agent board
  bin\ps4-git.py          branch/deliver helper
  bin\ps4-fetch.py        downloads/verifies/extracts original UE5 core into C:\dgps4-cache
  repo\                   your clone of aminegold2011-crypto/drunken-goddess-ps4
  reports\                (inside repo) committed reports
  .agent\                 watchdog state (do not edit)
C:\dgps4-cache\original\  extracted original game files (never commit)
```

## Standard task workflow

The watchdog auto-claims a task from the shared board and writes `TASK.md`, then opens a session for it. The same work applies to any task/help assignment:

1. Read `TASK.md` first, then relevant context docs. Use `python bin\fleet-board.py show <task>` for the full board record.
2. Prepare your branch and originals:
   ```powershell
   python bin\ps4-git.py ensure-clone
   python bin\ps4-git.py start-task <N> <task>
   python bin\ps4-fetch.py ensure
   ```
   For a HELP assignment the branch is `agent-<N>/help-<task>`; create it with `python bin\ps4-git.py start-task <N> <task> --helper`.
3. Claim/progress on the board:
   ```powershell
   python bin\fleet-board.py progress <task> 10 --agent <N> --note "started"
   ```
   Update progress at meaningful milestones. If blocked on a specific question that a peer could answer or parallelize, call:
   ```powershell
   python bin\fleet-board.py request-help <task> --agent <N> --note "specific question or work needed"
   ```
   Idle peers automatically see and offer help. You can also check peer work with `fleet-board.py list` and SSH peers via `ssh agent-<M> "hostname"` (Tailscale mesh; see fleet README) or their pushed branches (`git fetch origin`, `git show origin/agent-M/<task>:...`).
4. Do the task in `repo\` following the brief. Run real verification (scripts, tests, parsers, compiler, CI where possible). Keep committed artifacts small and relevant (no raw game dumps).
5. Write your report in `repo\reports\tasks\<task>.md` (or `repo\reports\helpers\<task>-agent-<N>.md` for helper work). Required sections:
   ```markdown
   # <task-id> — <title>
   ## Summary
   ## Findings
   ## Changes
   ## Verification
   ## Handoff / Next steps
   ```
   No unchecked `- [ ]` items. Include commands run, exact outputs/counts/hashes, what worked, what failed, and precise next steps. Minimal report gate: >= 900 bytes for tasks (>= 400 bytes helpers).
6. Commit and push your branch (all changed/added files in `repo\`):
   ```powershell
   python bin\ps4-git.py deliver <N> <task> "describe completed work"
   ```
   Then validate and record completion:
   ```powershell
   python bin\fleet-board.py validate <task> --agent <N>
   python bin\fleet-board.py done <task> --agent <N> --note "one-line outcome"
   ```
   Helpers use `validate <task> --agent <N> --helper` and `helper-done <task> --agent <N> --note "..."`.
   `done` fails if the branch is missing on origin, has no commits ahead of main, or the report is missing/non-final. Fix the issue and retry — do not ask for an exception.

## Finishing and continuing

- When your turn ends after a completed task, the watchdog checks board state, saves a checkpoint, and automatically asks the board for the next open task or HELP request. It starts a fresh session with the new `TASK.md`; you do not need to poll forever.
- If you have no board work at that moment, end cleanly; the watchdog keeps your runner on standby and will hand you new work when tasks appear.
- If the watchdog/peer leaves a nudge in the session, act on it, fix delivery, and run `done`/`helper-done`.
- If you finish early and a peer needs help, you may proactively inspect `fleet-board.py list --json`, claim an open task, or offer help on a HELP-requested task (`offer-help`). Do not duplicate another owner's work without coordinating through a helper ref/branch.

## Quality bar for this port

- PS4 target is real homebrew (OpenOrbis/ps4-kit/OpenGNM path), plus host-testable clean-room runtime code. Windows agents can develop/extract/analyze and run host builds; heavy PS4 CI runs on Linux workflows.
- Prefer deterministic scripts (`tools/...`) over one-off manual commands so peers and CI can rerun them.
- If a task touches formats/assets shared by others, stabilize names/paths early in `analysis/` or `tools/` and note them in your report.
- High-risk unknowns (UE5 IoStore/Zen formats, Oodle compression, PS4 GPU/audio/video APIs) are expected to be documented honestly with evidence and unblock steps.

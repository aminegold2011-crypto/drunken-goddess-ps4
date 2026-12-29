---
name: ps4-fleet
description: Shared 60-agent workflow for the Drunken Goddess Reflux fresh PS4 port. Use when claiming board tasks, requesting or offering help, delivering branches, writing reports, or handling handoffs on the fleet task board.
---

# PS4 fleet workflow skill

## Board is the source of truth

- Definitions: `repo/board/tasks.json` on `main`.
- Atomic markers on origin: `refs/heads/claims/<task>`, `refs/heads/helpers/<task>/agent-<N>`, `refs/heads/done/<task>`.
- All board operations go through `python bin\fleet-board.py`; it fetches before every read/write, so you always see peers' latest state.

## Lifecycle

1. **Inspect**: `python bin\fleet-board.py list`, `show <task>`, `my --agent <N>`.
2. **Start**: watchdog normally claims for you. To (re)start manually: `python bin\fleet-board.py next --agent <N> --json`. Then `python bin\ps4-git.py start-task <N> <task>` (or `--helper` for helper branch `agent-<N>/help-<task>`).
3. **Work**: read `TASK.md`, fetch original (`python bin\ps4-fetch.py ensure`), implement/analyze in `repo\`. Update `progress <task> <pct> --agent <N> --note "..."`.
4. **Blocked/parallel**: `request-help <task> --agent <N> --note "precise need"`. When idle, `next` auto-offers help on HELP-requested tasks. Helper writes `repo\reports\helpers\<task>-agent-<N>.md` and pushes branch `agent-<N>/help-<task>`, then `helper-done`. Owner can merge/cherry-pick helper branch work into their own branch and mention it in the final report.
5. **Deliver**: write `repo\reports\tasks\<task>.md` (sections Summary / Findings / Changes / Verification / Handoff / Next steps, no `- [ ]`), then:
   - `python bin\ps4-git.py deliver <N> <task> "message"`
   - `python bin\fleet-board.py validate <task> --agent <N>`
   - `python bin\fleet-board.py done <task> --agent <N> --note "outcome"`
6. **Next**: after `done`, end your turn. Watchdog checkpoints, asks board for next open/HELP work, and starts a fresh session if there is work.

## Non-negotiable delivery gate

`done` / `helper-done` validates on origin:
- branch exists with >= 1 commit ahead of `main`;
- report exists on the branch, meets minimum size, includes required headings and has no unchecked checkboxes;
- helper report is `reports/helpers/<task>-agent-<N>.md`.

If validation fails, fix the cause and push again. Do not use `--no-validate`.

## Collaboration

- Tailscale mesh: Windows runners join tailnet as `agent-<N>`; `ssh agent-<M> "hostname"` from RDP user (key configured in `C:\ProgramData\opencode\fleet`). Use it to coordinate with a peer owner/helper, not to modify another agent's workspace without agreement.
- Peer branches: `git fetch origin` then inspect `origin/agent-<M>/<task>`; cherry-pick or merge helper branches when appropriate.
- Shared cache: `C:\dgps4-cache` is per-runner. Share findings via git (reports, `analysis/`, `tools/`), not huge raw files.
- Ask for help early when blocked on formats, toolchains, or missing data; keep HELP notes specific (command, error, artifact path).

# Drunken Goddess Reflux — fresh PS4 port

Clean-room PS4 port of **Drunken Goddess Reflux** (`PUKEY_GODDESS_SHOT_TRICK`, verified original Windows UE 5.8 build; see [`docs/project_status.md`](docs/project_status.md)). This repository is built **only from the original PC release and public/open tooling**. The earlier iOS port and all of its code, reports, and artifacts are explicitly out of scope and must never be used as a source.

## Fleet layout

- **Canonical project repository (this repo):** code, tools, docs, task board, reports, intros.
- **Fleet runner repos:** thin Windows RDP workflows that check out this canonical repo into `project/` and run the scripts under `scripts/windows-rdp/`.
  - `aminegold202-crypto/drunken-goddess-ps4-fleet1` → agents 1–20
  - `aminegold1970-bot/drunken-goddess-ps4-fleet2` → agents 21–40
  - this repo also carries the tasks/workflow inputs for agents 41–60 (fleet 3 runner repo is added when approved).
- **Shared task board:** `board/tasks.json` on `main`, with atomic git-ref markers (`claims/<task>`, `helpers/<task>/agent-<N>`, `done/<task>`). Use `agent-kit/bin/fleet-board.py`; never edit task definitions directly unless you are working an explicitly assigned board/integration task.
- **Original game cache:** public release asset `originals/original-ue5-core.zip` on this repo. Every agent runs `python bin/ps4-fetch.py ensure` to populate `C:\dgps4-cache\original\`. No original binaries/assets are committed to git.

## Agent quick start (inside `C:\dgps4-a<N>`)

```powershell
python bin\ps4-git.py ensure-clone
python bin\ps4-git.py start-task <N> <task-id>
python bin\ps4-fetch.py ensure
# ... do the work in repo\ ...
# write repo\reports\tasks\<task-id>.md (or reports\helpers\<task-id>-agent-<N>.md as helper)
python bin\ps4-git.py deliver <N> <task-id> "describe the completed work"
python bin\fleet-board.py done <task-id> --agent <N> --note "summary"
```

A watchdog starts OpenCode sessions, writes `TASK.md`, validates branches/reports, records `done`, checkpoints work, replaces limited runs, and asks the board for the next task or a HELP request when idle.

## Board commands

```text
python bin\fleet-board.py list [--json]
python bin\fleet-board.py show <task>
python bin\fleet-board.py next --agent N [--json]
python bin\fleet-board.py progress <task> <pct> --agent N --note "..."
python bin\fleet-board.py request-help <task> --agent N --note "what is needed"
python bin\fleet-board.py offer-help <task> --agent N --note "..."
python bin\fleet-board.py helper-progress <task> <pct> --agent N --note "..."
python bin\fleet-board.py validate <task> --agent N [--helper]
python bin\fleet-board.py done <task> --agent N --note "..."
python bin\fleet-board.py helper-done <task> --agent N --note "..."
python bin\fleet-board.py release <task> --agent N
python bin\fleet-board.py my --agent N
python bin\fleet-board.py stats
```

## Layout

- `board/tasks.json` — task definitions (IDs, briefs, acceptance checks, report paths).
- `agent-kit/bin/` — PS4 fleet helpers (`fleet-board.py`, `ps4-git.py`, `ps4-fetch.py`).
- `agent-kit/skills/ps4-fleet/` — agent workflow skill.
- `scripts/windows-rdp/` — Windows runner setup, OpenCode install, watchdog, checkpoint helpers.
- `.github/workflows/` — PS4 build/verification CI (Linux), plus thin caller docs.
- `docs/` — project architecture, format notes, PS4 plans; task reports land in `reports/tasks/`.
- `docs/project_status.md` — canonical status: verified findings, integrated work, canonical tools/formats/commands, open blockers and next tasks.

## Ground rules

- Never copy from or access the iOS port repository/artifacts.
- Never commit original `.exe/.pak/.ucas/.utoc/.dll`, raw extracted media, tokens, SSH private keys, or credentials.
- Push work only to your own `agent-<N>/<task>` (or `agent-<N>/help-<task>`) branch. Integrators merge to `main`.
- A task is only complete when its pushed branch passes `fleet-board.py done` validation (real commits + final Markdown report).
- 60 agents form one team: share evidence via reports/branches, ask for help when blocked, offer help when idle.

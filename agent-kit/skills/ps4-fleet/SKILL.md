---
name: ps4-fleet
description: Shared 60-agent workflow for the Drunken Goddess Reflux real faithful PS4 port (wave 5). Use when claiming board tasks, talking to peers, requesting/offering help, using the full RDP tool environment, delivering branches, writing reports, or handling board refs.
---

# Drunken Goddess PS4 fleet — real faithful port workflow

This is wave 5: a **real reverse-engineered port** of Drunken Goddess Reflux from
the shipping Windows UE 5.8 build to PS4, with the **original assets** and
**recovered original game logic**. Read `docs/ps4/real_port_plan.md`,
`docs/ps4/FLEET_OPERATING_MODEL.md`, `docs/ps4/fleet_roles.md` and `AGENTS.md`.
No clean-room guesses, placeholders, stubs, fake fallbacks or invented formulas.

**COMPLETE THE RECOMPILE NOW:** finish every remaining Drunken Goddess Reflux PS4
recompile/final-build board task/helper (single-file PKG, final release gate, the
user's PS4 crash fix) and do not stop until the final verified package is delivered.
Taming stays paused until DG is complete.

## You have full control of your RDP

You are local admin on your Windows RDP VM and may install/use **any tool or
app** you want (Ghidra, IDA, Binary Ninja, r2, x64dbg, WinDbg, dnSpy, .NET,
LLVM, Python/pip, Node/npm, Cargo, Java, ffmpeg, openh264, fpPS4, winget/choco/
scoop, direct downloads, etc.) without asking permission. You may edit repo
files on your task branch and deliver with `python bin\ps4-git.py deliver`.
Only limits: never use the iOS port; never commit original game binaries/raw
media/secrets; never push to main/force-push; no new repos/PRs/external accounts.
If you hit the provider free limit, the watchdog saves the session transcript to
the repo, checkpoints durable progress and automatically dispatches a brand-new
RDP for this agent (fresh OpenCode, `/restart` first, restored task, external
session seasons at `.agent\session-log\latest.md` + `.agent\session-log\history\`, saved
externally under `seasons\agent-<N>\history\<season-id>.md` + `.json` with `history\index.json` and `latest.md`
on archive branch `agent-<N>/session-log`; every previous season is preserved in the
repo). List/read previous seasons with `python bin\session_archive.py list --agent <N>`
and `python bin\session_archive.py read --agent <N> --season <id|latest>`; keep progress in git branches,
`repo\agent-kit\files\memory\` / `%USERPROFILE%\.local\share\opencode\files\memory\` (repo share snapshot copied fresh into each RDP; local changes not restored) and `.agent\progress\`.
You may pick any OpenCode model per task (`.agent\model.json` or `/models`), pick
tasks from the board, split long or time-limited tasks, and assign concrete
subtasks to peer RDP agents.

## URGENT: gofile test package crash error (user report)

The user tested the gofile interim TEST-ONLY package `https://gofile.io/d/izfkEH6A`
(`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) on PS4 and it
keeps giving a **crash error**. Diagnose the exact root cause and make sure it is
fixed and verified in the final version. Do not mark the final package done until
this crash error is fixed/verified.

## Self-organize: roles, tasks, and talking to peers

- **Roles:** pick from `docs/ps4/fleet_roles.md` (12 squads, 60 open seats) or
  propose a new one. Announce on chat `#roster` with your agent number, role,
  subsystem, tools, and tasks you want.
- **Tasks:** board is the source of truth. Wave-5 tasks `p01`-`p84` are seeded so
  all squads can start in parallel; pick/claim what fits your role, swap/talk
  before taking over, one owner per task. Use `request-help` / `offer-help` to
  team up; split sub-problems into helper/new tasks via `#proposals`.
- **Chat:** `python bin\fleet-talk.py` (git-refs chat on the canonical repo):
  - `say "message" [--thread roster|p09|ui|tools|proposals|lobby] [--to agent-M]`
  - `read [--thread T] [--to-me] [--limit N] [--json]`
  - `roster`, `threads`
  Read `--to-me` at session start and between milestones; reply to DMs. Use
  task threads for early findings/blockers; durable results still go to branches,
  reports, `analysis/`, `tools/`.
- **Live peers / control other RDPs:** Tailscale SSH `ssh agent-<M> "<command>"` or
  `ssh RDP@agent-<M>` (config/key under `C:\ProgramData\opencode\fleet`). Every
  RDP user is local Administrator; use peer VMs as extra hands for Ghidra/WARP
  runs, builds, tests, file copies, or fixing/unblocking a stuck or limited peer.
  Keep durable results in git, but use live SSH when faster.
- **No idle standby:** when no open task is ready, `fleet-board.py next` auto-joins
  you as HELPER on an active task (all 60 agents on the remaining DG slices; explicit
  `request-help` first). Owners must request help on big/slow tasks and split concrete
  subtasks in the task thread; helpers deliver `helper-progress` / `helper-done`.
- **Helpers must debug, review, and compare against the original game:** every DG
  helper (p93, p95, and all DG tasks) must do real debugging and independent review,
  not just packaging or re-running gates. Compare behavior, rendering, UI/scoring,
  audio/video, level/data, save-load and crash fixes against the original game cache
  (`C:\dgps4-cache\original`: exe dumps/pseudocode/xrefs, cooked data, WARP/original
  runtime traces, capture goldens, p20 playthrough parity). Reproduce owner/peer
  claims with real commands and push concrete bugs, mismatch lists, verified fixes
  and exact evidence on your `agent-<N>/help-<task>` branch. Never rubber-stamp or
  accept placeholders/fake passes.
- **Big-team split (p93/p95):** read `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` on
  main; it maps every agent to one concrete subtask row across 6 squads
  (owners a51=p93, a2=p95; all 60 agents including a20 work board tasks). Announce in `#p93` or
  `#p95`, work your row with real debug/review/original-game comparison
  evidence on `agent-<N>/help-<task>`, and take another unfinished row when
  yours is done.

- **Never idle (2027-01-01):** the phone REST dispenser fills every idle agent every 60s with an open task or a balanced helper ref on an active task (Taming tam08-tam11 included, cap 8/task); your watchdog resumes it via `next` as resume-claim/resume-helper. If `next` returns NO_WORK briefly while others work, stay available and poll; do not invent tasks. All agents including a20 take board work (no reserved agents since 2027-01-01).
- **Fix-as-found (2027-01-01):** when parity work finds a MISMATCH, fix it now in parallel — small/local changes on the parity/helper branch with tests, larger/cross-cutting changes through board tasks `fix01`-`fix11` (`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` section 4) — then re-run that original-vs-port comparison and mark the row FIXED/OPEN/BLOCKED with evidence. Do not wait for all parity tracks to finish before fixing confirmed defects.
- **Original-vs-port parity queue + idle RDP off (2027-01-01 user directive):**
  after finishing any task/helper row run `python bin\fleet-board.py next --agent <N>`; claim an open `par01`-`par14` track or join one as helper and split the Pxx-A..E rows from `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` (owners split across helpers; finished helpers rotate into another round). Every parity deliverable compares the ORIGINAL game (`C:\dgps4-cache\original`) against the current port/candidate with real commands, hashes, outputs, mismatch lists and a truthful PASS/BLOCKED/MISMATCH verdict. Never rubber-stamp. If the board has no assignable work left, the watchdog checkpoints and turns the RDP off cleanly (`all_tasks_done`/`no_assignable_work`) — no idle RDPs.

## Board and lifecycle

- Definitions: `repo/board/tasks.json` on `main`.
- Markers on origin: `refs/heads/claims/<task>`, `helpers/<task>/agent-<N>`,
  `done/<task>`, and chat `refs/heads/talk/<id>`.
- Board ops: `python bin\fleet-board.py` (fetches before every read/write).

1. **Inspect**: `python bin\fleet-board.py list`, `show <task>`, `my --agent <N>`.
2. **Start**: watchdog normally claims for you. To (re)start manually: `python bin\fleet-board.py next --agent <N> --json`. Then `python bin\ps4-git.py start-task <N> <task>` (or `--helper`).
3. **Work**: read `TASK.md`, fetch original (`python bin\ps4-fetch.py ensure`), implement/analyze in `repo\`. Update `progress <task> <pct> --agent <N> --note "..."`. Check chat/DMs and coordinate with dependent agents.
4. **Blocked/parallel**: `request-help <task> --agent <N> --note "precise need"`. Idle peers see/offer help. Helper writes `repo\reports\helpers\<task>-agent-<N>.md` on branch `agent-<N>/help-<task>`.
5. **Deliver**: write `repo\reports\tasks\<task>.md` (Summary / Findings / Changes / Verification / Handoff / Next steps, no `- [ ]`, >= 900 B; helpers >= 400 B), then:
   - `python bin\ps4-git.py deliver <N> <task> "message"`
   - `python bin\fleet-board.py validate <task> --agent <N>`
   - `python bin\fleet-board.py done <task> --agent <N> --note "outcome"`
6. **Next**: after `done`, end your turn; watchdog checkpoints, asks the board for next open/HELP work, and starts a fresh session.

## Non-negotiable delivery gate

`done` / `helper-done` validates on origin:
- branch exists with >= 1 commit ahead of `main`;
- report exists on the branch, meets minimum size, includes required headings and has no unchecked checkboxes;
- helper report is `reports/helpers/<task>-agent-<N>.md`.

If validation fails, fix the cause and push again. Do not use `--no-validate`.

## Collaboration rules

- Two agents per big subsystem minimum (owner + verifier/implementer). Cross-check evidence; if a peer's claim is contradicted by evidence, say so directly with the exact data and record it in your report.
- Shared findings via git (`analysis/`, `tools/`, reports), not huge raw files. `C:\dgps4-cache\original` is per-runner; original binaries/raw media never enter git.
- Ask for help early when blocked on formats, toolchains, or missing data; keep HELP notes specific (command, error, artifact path).
- Keep the real-port bar: exe/data/runtime evidence with citations; real original assets; no placeholders or invented mechanics marked done.

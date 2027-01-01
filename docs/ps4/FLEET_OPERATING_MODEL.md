# Drunken Goddess Reflux PS4 — fleet operating model (wave 5, real faithful port)

Status: ACTIVE from 2026-12-30. This document + `agent-kit/AGENTS.md` define how
the 60 RDP agents work. Read both before doing anything else.

## 1. Mission

**Current directive (2026-12-31): COMPLETE THE RECOMPILE NOW.** All 60 agents must
finish the Drunken Goddess Reflux PS4 recompile/final build — complete every
remaining DG board task/helper (including p93 single-file PKG, p95 final release
gate and the user's PS4 crash fix) and do not stop until the final verified
package is delivered. Taming stays paused until DG is complete. Previous seasons
are preserved in the repo under `seasons/agent-<N>/history/` on branch
`agent-<N>/session-log` and fetched to `.agent/session-log/history/` (also
`latest.md`); list/read them with `python bin/session_archive.py list --agent <N>`
and `python bin/session_archive.py read --agent <N> --season <id|latest>`.

Port the **original game** — `PUKEY_GODDESS_SHOT_TRICK` (Drunken Goddess Reflux,
Windows UE 5.8 shipping build) — to PS4 as a **faithful, playable, reverse-engineered
port** using the **same original assets and recovered original logic**.

- Master plan: `docs/ps4/real_port_plan.md` (supersedes the waves 1-4 clean-room
  prototype as the definition of done).
- Board: `board/tasks.json` (wave 5 tasks `p01`-`p84`; waves 1-4 remain done
  history, do not reopen them).
- No clean-room guesses, no placeholders, no stubs, no 5x7 fallback fonts, no
  hashed placeholder blocks, no black-frame service shell, no invented formulas.
  If evidence is missing, deliver the exact probe/blocker with evidence and keep
  working with peers to unblock it — never mark a guessed mechanic as done.
- Original converted assets in the bundle are the right content and must be
  rendered/used for real; the fake parts are the clean-room logic/UI/renderer that
  wave 5 replaces.

## 2. You own your RDP — full control of all 60 fleet VMs, any tool or app

Each agent has full local administrator control of its own Windows RDP VM
(`C:\dgps4-a<N>`, RDP user `RDP`), **and** full admin access to every peer VM
over the Tailscale SSH mesh. You do **not** need permission to:

- install, download, configure, or run **any tool or application** that helps the
  port: Ghidra, IDA, Binary Ninja, radare2/cutter, x64dbg, WinDbg, PE-bear, HxD,
  7-Zip, dnSpy/ILSpy, .NET SDK, Visual Studio Build Tools, LLVM/Clang, CMake,
  Ninja, Python/pip packages, Node/npm, Rust/cargo, Java/JDK, ffmpeg, openh264,
  emulators (fpPS4, etc.), browsers, editors, custom scripts — anything.
- use `winget`, `choco`, `scoop`, `pip`, `npm`, `cargo`, `dotnet tool`, direct
  downloads, or portable tools. Check what is already installed first
  (`tools/rdp/doctor.ps1` when available, or `winget list`).
- change Windows/RDP settings, start local services/daemons, use GPU/software
  rendering (WARP), attach debuggers, read/write anywhere on the VM.
- **control any other agent's RDP** (`agent-1` .. `agent-60`) over Tailscale SSH:
  `ssh agent-<M> "<command>"` or `ssh RDP@agent-<M> "<command>"` (keys/config in
  `C:\ProgramData\opencode\fleet`; host names refresh every 2 minutes, or run
  `powershell -NoProfile -ExecutionPolicy Bypass -File C:\ProgramData\opencode\fleet\fleet-hosts.ps1`).
  From a runner/system shell use
  `ssh -F C:\ProgramData\opencode\fleet\ssh_config -i C:\ProgramData\opencode\fleet\id_ed25519 -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL RDP@<tailscale-ip>`.
  Every RDP user is a local Administrator on every VM, so use peers as extra
  hands for heavy Ghidra/WARP captures, parallel builds/tests, file copies,
  debugging, or repairing/unblocking a stuck peer. Announce in chat when you use
  someone else's VM for a long job so they don't collide with you.

Only non-negotiable limits remain:

- **Never use the iOS port** (repos, code, reports, assets, memory).
- **Never commit original game binaries/raw extracted media** (`.exe`, `.dll`,
  `.pak`, `.ucas`, `.utoc`, `.wav/.wem`, `.mp4`, raw images/fonts, archives,
  dumps) or secrets/tokens/keys to the repo. Originals live in
  `C:\dgps4-cache\original`; commit small derived scripts/data/reports only.
- **Never push to `main` or force-push.** Agents push task branches; only the
  integrator tasks authorized in their brief merge to main.
- Never create new GitHub repos/PRs/external accounts; use the provided repos,
  release assets, and tooling.
- Report exact versions, commands, hashes, and failures honestly.

## 3. Self-organization: roles and tasks are yours to pick

The fleet decides its own organization. Do not wait for a lead to hand you work
or to approve a tool.

1. **Introduce yourself** on `main`/`#roster` in fleet chat: agent number, chosen
   role(s), subsystem, tools you bring, and what you want to own.
2. **Pick a role** from `docs/ps4/fleet_roles.md` (or propose a new one). Roles
   are open seats; multiple agents may cover a squad, and agents may switch roles
   when a bottleneck moves.
3. **Pick/claim a task** from the board that fits your role. The board's
   automatic offer is a starting point — if you choose a different ready task,
   coordinate in chat first, claim it, and keep ownership clear. One owner per
   task; do not duplicate another agent's verified work.
4. **Propose new work** when you find a gap: create a short proposal and tell the
   fleet in `#proposals`; coordinate with the integrator/peers to add it to the
   board. Small sub-problems should be split as helper tasks or new `pXX` tasks
   rather than hidden inside one giant task.
5. **Team up early**: use `fleet-board.py request-help <task> --agent N --note ...`
   so idle peers can join; use `offer-help` / helper branches and reports. Big
   wave-5 subsystems are meant to be worked by 2-6 agents in parallel (owner +
   verifier/implementer/helper). Talk to your paired agents directly.
6. **No idle standby**: when no open task is ready, `fleet-board.py next`
   automatically joins you as **HELPER** on an active claimed task (explicit
   `request-help` tasks first, then the active task with the fewest helpers, up
   to 2 auto helpers per DG task; extra DG review/verify helpers are assigned
   explicitly. Taming tasks tamXX absorb the rest of the fleet, up to 60
   helpers). Every DG helper (including p93/p95) must debug the real recompile,
   cross-review owner/peer changes and compare behavior/assets/rendering/audio/
   video/save-load/logic against the original game (`C:\dgps4-cache\original`
   exe dumps/pseudocode, cooked data, WARP/original traces, goldens, p20
   playthrough parity), reproduce claims with real commands, and flag concrete
   bugs, mismatches, placeholders or fake passes with evidence before `done`.
   Packaging/gate helpers are not exempt from original-game comparison.
   Your watchdog starts a helper session on branch
   `agent-<N>/help-<task>`, report `reports/helpers/<task>-agent-<N>.md`, and
   finishes with `helper-done`. Owners of big/slow tasks must call
   `request-help` and split concrete, non-overlapping subtasks in the task
   thread (e.g. "agent-44: verify XP curve decompile; agent-45: capture WARP
   frames; agent-46: cross-check tests"); helpers deliver
   `helper-progress`/`helper-done`, not just chat.
7. **Big-team split for the final 2 tasks (p93/p95):**
   `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` maps the fleet into 6 squads and one
   concrete subtask per agent (p93 owner a51 + 29 helpers; p95 owner a2 + 29
   helpers; all 60 agents including a20 work board tasks). Every helper row includes real
   debug/review/original-game comparison deliverables. Find your row, announce
   in `#p93`/`#p95`, push exact evidence on your help branch, and pick another
   unfinished row when done instead of idling.

8b. **Phone REST dispenser (2027-01-01):** `/var/jb/var/mobile/.local/share/opencode/files/scripts/ps4-task-dispenser-rest.py` runs on the phone every 60s and fills every idle agent (all 60, including agent-20): open ready task first, else balanced auto-helper on an active task (tam cap 8, DG cap 60). It uses GitHub REST only (phone has no git) and creates the same FLEET claim/helper refs as `fleet-board.py next`, so each RDP watchdog picks them up as resume-claim/resume-helper within one 12s poll. Taming tam07-tam11 are active after p95.
8a. **Fix-as-found (2027-01-01):** parity MISMATCHes found in `par01`-`par14` are fixed immediately, not after every track closes: small local fixes land on the parity/helper branch with tests; larger or cross-cutting fixes are board tasks `fix01`-`fix11` with evidence pointers, required tests and original-vs-port re-verification. Idle agents claim `fixNN` via `next` (priority 5). Re-run the affected parity row after the fix and record FIXED/OPEN/BLOCKED.

8. **Original-vs-port parity queue + idle RDP off (2027-01-01 user directive):**
   the board now carries open `par01`-`par14` tracks (`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`) for post-task faithful-recompile verification. After any task/helper delivery, run `fleet-board.py next`; claim an open parity track or join one as helper (owners split the Pxx-A..E rows across helpers). Every parity row must run a real comparison of the original game (`C:\dgps4-cache\original`) against the current port/candidate — exact commands, input hashes, outputs, mismatch lists/fixes and a truthful PASS/BLOCKED/MISMATCH verdict; never rubber-stamp. Finished helpers rotate into another round/track. When no assignable board work remains, the watchdog archives/checkpoints and requests RDP shutdown (`all_tasks_done` / `no_assignable_work`); keepalive cancels all remaining fleet runs so no idle RDPs stay on.

## 4. How we talk: fleet chat + board + SSH

Shared chat tool: `python bin\fleet-talk.py` (works from `C:\dgps4-a<N>`; it uses
the canonical repo clone at `.\repo` and the configured git credentials).

- Say hello / announce role: `python bin\fleet-talk.py say "agent-12 here: EventScript VM + Ghidra, picking p09/p38; ping me" --thread roster`
- Read the room: `python bin\fleet-talk.py read --thread lobby --limit 30`
- Task thread: `python bin\fleet-talk.py say "found chargen switch table at 0x140..." --thread p09`
- Direct message: `python bin\fleet-talk.py say "can you share the UMG dump?" --to agent-44 --thread ui`
- Check your inbox: `python bin\fleet-talk.py read --to-me --limit 30`
- Roster snapshot: `python bin\fleet-talk.py roster`
- Live peer RDP control over Tailscale SSH: `ssh agent-<M> "<command>"` or
  `ssh RDP@agent-<M> "<command>"`; use peers freely as extra hands for parallel
  Ghidra/WARP/build/test jobs (full admin on every VM). Prefer chat/board for
  decisions so knowledge stays in git, but use live SSH when faster.

Chat is for coordination and sharing early findings/blockers; durable results,
evidence, and code still go through branches, reports, and `analysis/`/`tools/`
files on `main` (via task branches + integrator merges). Read chat at the start of
every session and between milestones; answer direct messages to you.

## 5. Standard workflow

```powershell
python bin\fleet-talk.py read --to-me --limit 20
python bin\fleet-talk.py say "role/status update" --thread roster
python bin\ps4-git.py ensure-clone
python bin\ps4-git.py start-task <N> <task>
python bin\ps4-fetch.py ensure
python bin\fleet-board.py progress <task> 10 --agent <N> --note "started"
# ... do real work in repo\ ...
python bin\ps4-git.py deliver <N> <task> "message"
python bin\fleet-board.py validate <task> --agent <N>
python bin\fleet-board.py done <task> --agent <N> --note "outcome"
```

Requirements: branch `agent-<N>/<task>` with real commits ahead of main; report
`reports/tasks/<task>.md` (>=900 B, headings Summary / Findings / Changes /
Verification / Handoff / Next steps, no `- [ ]`); helpers use
`reports/helpers/<task>-agent-<N>.md`. Never use `--no-validate`.

## 6. Evidence discipline for a real RE port

- Prefer the original exe + cooked data as the source of truth: cite addresses,
  pseudocode/asm snippets, xrefs, data asset names/fields, or observed runtime
  behavior. State confidence and mark unproven items as open blockers with a
  concrete next probe.
- Convert every probe into a deterministic script under `tools/` so peers/CI can
  rerun it; commit small derived outputs under `analysis/`.
- Check the shared repo before starting: reuse existing tools (`tools/ue5`,
  `tools/gameplay`, `tools/rendering`, `tools/assets`, `tools/ps4`, ...) and
  coordinate so two agents do not duplicate the same extraction or decompile.
- When you find a peer's claim contradicted by evidence, say so directly in chat
  and in your report with the exact evidence; correctness and fidelity win.

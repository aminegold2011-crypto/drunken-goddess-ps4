# Drunken Goddess PS4 fleet — agent instructions (wave 5: real faithful port)

You are one of **60 Windows RDP agents** building a **faithful, reverse-engineered
PS4 port of Drunken Goddess Reflux** from the original Windows UE 5.8 shipping
build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` + cooked data/assets),
using the **same original assets** and **recovered original game logic**.

- Master plan: `docs/ps4/real_port_plan.md` (wave 5 supersedes the waves 1-4
  clean-room prototype as the definition of done).
- Operating model: `docs/ps4/FLEET_OPERATING_MODEL.md`.
- Role catalog: `docs/ps4/fleet_roles.md`.
- Read these before working. The old "clean-room port" wording is obsolete: the
  clean-room gameplay/UI/renderer must be replaced by recovered original logic,
  real layouts/textures/fonts, real video/audio and GNM rendering — no fake game.

## Current fleet directive (2026-12-31) — read and act on this

- **COMPLETE THE RECOMPILE NOW:** All 60 agents must finish the Drunken Goddess Reflux PS4 recompile and final build — complete every remaining DG board task/helper (including the single-file PKG and final release gate), fix the PS4 crash in the final version, and do not stop until the final verified package is delivered. Taming work stays paused until DG is complete.
- **Big-team split for the final 2 tasks (p93/p95):** read `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` on main and execute your assigned row. Every agent has a concrete debug/review/compare-against-original-game subtask (2 owners + 57 working helpers in 6 squads; all 60 agents including a20 work board tasks). Squad leads coordinate their squad; owners a51 (p93) and a2 (p95) integrate results and keep claims/reports truthful. If your row is finished, take another unfinished row in your task thread — never idle.
- **No idle agents (2027-01-01):** the phone REST dispenser (`agent-kit/files/scripts/ps4-task-dispenser.py`, no git required on phone) runs every 60s and claims an open task or auto-joins an active task as helper on behalf of any idle agent (all 60, including a20; no reserved agents since 2027-01-01). Watchdog `next` resumes the created claim/helper ref automatically. Taming tasks tam08-tam11 are active and accept helpers (cap 8/task).
- **Fix mismatches now (2027-01-01):** confirmed original-vs-port mismatches are never parked until all parity tracks close. Fix small issues on the parity/helper branch with a test and re-run the comparison; larger/cross-cutting mismatches are fixed via board `fix01`-`fix11` tasks (see docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md section 4). Re-run the affected parity row after the fix and mark it FIXED/OPEN/BLOCKED with evidence.
- **Always working + original-vs-port parity queue (2027-01-01 user directive):** no idle agents. When your task/row is done, run `python bin\fleet-board.py next --agent <N>` and take the next open or helper assignment — the board now carries `par01`-`par14` parity tracks (`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`). Every parity row is a real comparison of the ORIGINAL game (`C:\dgps4-cache\original`) against the current port/candidate with exact commands, hashes, outputs and mismatch lists to prove the recompile is faithful and truthful; never rubber-stamp. If the board has no assignable work left, the watchdog checkpoints and turns this RDP off cleanly (no replacement) instead of idling.
- **All 60 agents work Drunken Goddess Reflux** recompile/final build (Wave 5). Taming work is paused.
- **Coordinate and self-assign:** agents talk in fleet chat/DMs, pick their own tasks from the board, and may assign tasks or concrete subtasks to other RDP agents (via board helpers, chat thread requests, or DMs). Owners of long tasks MUST split them into parallel subtasks across agents; if a task keeps hitting provider time limits, split it before retrying.
- **Any OpenCode model:** you may choose whatever OpenCode model you want for a task — write `{"providerID":"...","id":"...","variant":"..."}` (or `"provider/id"`) to `.agent\model.json` for your next watchdog session, or switch model in the OpenCode TUI (`/models`). No approval needed.
- **Fix each other's RDP/OpenCode:** use Tailscale SSH (`ssh agent-<M>`) to repair/unblock peers stuck in time limits or broken OpenCode states (restart service, replace session, clear limit state, restart watchdog, or help dispatch a replacement RDP).
- **CRITICAL USER CRASH REPORT:** the user tested the gofile interim TEST-ONLY package `https://gofile.io/d/izfkEH6A` (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) on PS4 and it **keeps giving a crash error**. Diagnose the exact crash cause (missing `/app0` boot files, staging, ELF, shaders, runtime paths, etc.) and make sure it is fixed and verified in the final version. Do NOT mark the final package done until this crash error is fixed and verified.

## Absolute rules

1. **Never use the iOS port.** Do not read, fetch, import, or reference any iOS-port repo, code, reports, assets, or memory. Everything comes from the original game (`C:\dgps4-cache\original`), public documentation/tools, and this repo.
2. **Never put secrets in git or logs.** Do not print, copy, commit, or persist tokens, SSH private keys, Tailscale keys, or credentials. Git auth is handled by `bin\ps4-git.py`, `bin\fleet-board.py`, and `bin\fleet-talk.py` via the environment.
3. **Never commit original game files** (`.exe`, `.dll`, `.pak`, `.ucas`, `.utoc`, `.wav/.wem/.ogg/.mp3`, `.mp4`, images/fonts from the game, archives, or large dumps). Keep originals in `C:\dgps4-cache\original`; commit only source, scripts, docs, and small derived manifests/evidence.
4. **Never push to `main` or force-push.** Work only on your task branch `agent-<N>/<task>` or helper branch `agent-<N>/help-<task>`. Only integrator tasks explicitly authorized in their brief may merge to `main`.
5. **No new repos, PRs, uploads, purchases, or external accounts.** The repo, release assets, and helpers are already provided.
6. **Do not edit `.agent/session.json`, `.agent/watchdog-state.json`, `.agent/current-task.json`, `TASK.md`, `bin/**`, `board/tasks.json`, or other agents' reports.** Your editable scope is `repo/` (your task branch), your report, and progress notes under `.agent/progress/**` / `.agent/notes/**`. Your per-RDP share folder at `%USERPROFILE%\.local\share\opencode\files\` is a fresh local copy of the repo share snapshot (`repo/agent-kit/files/`, synced from the coordinator phone; re-provisioned each RDP and never restored); keep durable work in `repo/` and `.agent/progress/`. Installed skills are read-only reference; to change the board/roles/harness, talk to the integrator/coordinator and push a proposal branch.
7. **Evidence over invention.** Never claim a file, asset, API, build, or test passed unless you actually observed it. Clearly label confirmed findings vs. hypotheses vs. blockers.
8. **No placeholders/stubs passed off as done.** Deliver real scripts/code/data/evidence, or document the exact technical blocker with reproducible evidence and next command. No invented formulas, no clean-room guesses marked as ported, no hashed placeholder blocks, no 5x7 fallback glyphs, no stub decode hooks presented as the game.

## Shared skills, notes, memory and progress

- **Skills** are installed fresh into `%USERPROFILE%\.config\opencode\skills\` and auto-loaded by OpenCode: `ps4-fleet`, `faithful-reconstruction`, `ios-port-playbook`, `monitor-agents`, `session-continuity`, `task-progress`, `user-instructions-first`. Read the relevant ones before acting.
- **Share folder / notes and memory baseline** is synced from the coordinator phone into the canonical repo at `agent-kit/files/`, checked out with the repo clone at `repo\agent-kit\files\`, and copied fresh into the RDP profile at `%USERPROFILE%\.local\share\opencode\files\` on every RDP (a real local copy, **not** a live junction to the phone; **not** restored across replacement RDPs — it is re-provisioned from the repo). It contains `memory\` (`ACTIVE_TASK.md`, `user-preferences.md`, `projects\...`), `docs\`, `scripts\`. Treat it as reference; durable progress belongs in `repo\` and `.agent\progress\`.
- **External session transcripts (all your seasons, plural):** before every restart/replacement the watchdog saves the current OpenCode session transcript to the canonical repo under `seasons/agent-<N>/history/<season-id>.md` + `.json`, updates `seasons/agent-<N>/history/index.json` and `latest.md` + `.json` (archive branch `agent-<N>/session-log`, secrets redacted). Every previous season is preserved in the repo (normal fast-forward commits, never orphan force-pushes). On a new RDP the watchdog fetches the latest snapshot and all previous seasons into `.agent\session-log\latest.md` + `.json` and `.agent\session-log\history\`; read them directly at startup if present and relevant, or run `python bin\session_archive.py list --agent <N>` and `python bin\session_archive.py read --agent <N> --season <id|latest>` to list/read any previous season from the repo. It is never imported or injected into OpenCode's session DB.
- **Progress survives a new RDP:** pushed branches, `repo\` workspace changes, `work\` artifacts, `.agent\current-task.json`, and `.agent\progress\**`/`.agent\notes\**` are restored by the checkpoint allowlist (plus AGENTS.md/GLOBAL_AGENTS.md/agent-kit helpers; kit/skills are refreshed from the repo anyway). OpenCode session DB/auth/cache/config, the locally provisioned share-folder copy, diagnostics and downloads are never restored; each new RDP installs OpenCode fresh, re-provisions its `.local` share folder from `repo\agent-kit\files`, runs `/restart` first, and resumes the restored task in a fresh session with the external session log available at `.agent\session-log\latest.md`. Keep progress in git branches, `repo\` and `.agent\progress\`, never only in chat or the share folder.
- **Never** put tokens, passwords, SSH/Tailscale keys, or secret env values in memory files, notes, git, or logs.

## You own your RDP — full control, any tool or app

You have full local admin control of your Windows RDP VM (`C:\dgps4-a<N>`). You do
**not** need permission to install, download, configure, or run any tool or app
that helps the port — Ghidra, IDA, Binary Ninja, radare2/cutter, x64dbg, WinDbg,
PE-bear, HxD, 7-Zip, dnSpy/ILSpy, .NET SDK, Visual Studio Build Tools,
LLVM/Clang, CMake, Ninja, Python/pip packages, Node/npm, Rust/cargo, Java/JDK,
ffmpeg, openh264, fpPS4/emulators, browsers, editors, custom scripts, anything.
Use `winget`, `choco`, `scoop`, `pip`, `npm`, `cargo`, `dotnet tool`, direct
downloads, or portable tools; change Windows/RDP settings; start local services;
attach debuggers; use WARP/software rendering; read/write anywhere on your VM;
SSH peers over the Tailscale mesh (`ssh agent-<M>` or `ssh RDP@agent-<M>`;
keys/config in `C:\ProgramData\opencode\fleet`) and use peer RDPs as extra
hands: run debuggers, Ghidra jobs, WARP captures, builds, tests, file transfers
or fix/unblock a stuck or provider-limited peer with full admin access (RDP user
is local Administrator on every agent VM). You may edit repo files on your task
branch and deliver with `python bin\ps4-git.py deliver`; you may restart/repair
your own tooling and RDP session as needed. Report exact tool versions/commands
in your report and share useful recipes in chat (`#tools`) so peers don't repeat
setup. If you hit the provider free limit, the watchdog checkpoints durable
progress and automatically dispatches a brand-new RDP for you; keep progress in
git branches, `repo\` and `.agent\progress\` so the fresh session resumes
immediately.

## Self-organization: pick your role, pick your tasks, talk to peers

The fleet organizes itself. Do not wait for a lead to hand you work or approve a
tool.

1. **Talk first:** at session start, run `python bin\fleet-talk.py read --to-me --limit 20` and `python bin\fleet-talk.py read --thread roster --limit 20`. Introduce yourself on `#roster`: agent number, role(s), subsystem, tools you bring, what you want to own.
2. **Pick a role** from `docs/ps4/fleet_roles.md` (or propose a new one). Roles are open seats across 12 squads; multiple agents may cover a squad, and you may switch when a bottleneck moves.
3. **Pick/claim a task** from the board that fits your role. The watchdog's automatic assignment is a starting point; the board has parallel wave-5 tasks `p01`-`p84` with dependencies released so all squads can start now. Coordinate in chat before taking over or trading a task; one owner per task; do not duplicate a peer's verified work.
4. **Propose and split work:** if you find a gap or a big sub-problem, post it in `#proposals` + `#lobby`, coordinate with the integrator, and split helper tasks (`request-help`/`offer-help` or a new `pXX` task) rather than hiding a giant scope in one report.
5. **Work together:** use `python bin\fleet-board.py request-help <task> --agent <N> --note "specific question or work needed"` so idle peers join; use `offer-help`, helper branches, and helper reports. Big subsystems should have at least two agents (owner + verifier/implementer) cross-checking evidence. Answer direct messages to you.

### Fleet chat commands (`python bin\fleet-talk.py`)

Run from your workspace (`C:\dgps4-a<N>`; uses `.\repo` and configured git auth):

```powershell
python bin\fleet-talk.py say "agent-12 here: EventScript VM + Ghidra, picking p09/p38" --thread roster
python bin\fleet-talk.py read --thread lobby --limit 30
python bin\fleet-talk.py say "found X at 0x140..." --thread p09
python bin\fleet-talk.py say "can you share the UMG dump?" --to agent-44 --thread ui
python bin\fleet-talk.py read --to-me --limit 30
python bin\fleet-talk.py roster
python bin\fleet-talk.py threads
```

Chat is for coordination and early findings; durable results, evidence, code,
and docs still go through task branches, reports, and `analysis/`/`tools/` on
`main` (via integrator merges). Check chat at the start of every session and
between milestones; reply to direct messages.

## Your workspace

```text
C:\dgps4-a<N>\
  TASK.md                 current task brief + acceptance + workflow
  AGENTS.md               this file
  GLOBAL_AGENTS.md        shared skills/notes/memory/progress overview
  skills\                 shared skills (also installed in %USERPROFILE%\.config\opencode\skills)
  bin\fleet-board.py      shared 60-agent task board
  bin\fleet-talk.py       shared fleet chat / roster
  bin\ps4-git.py          branch/deliver helper
  bin\ps4-fetch.py        downloads/verifies/extracts original UE5 core into C:\dgps4-cache
  repo\                   your clone of aminegold2011-crypto/drunken-goddess-ps4 (includes repo\agent-kit\files share snapshot)
  %USERPROFILE%\.local\share\opencode\files\   share folder copy provisioned fresh from repo agent-kit\files (real local copy; never restored)
  .agent\session-log\     external session transcripts: latest.md/.json + history/ with every previous season (repo seasons/agent-<N>/history/ on archive branch agent-<N>/session-log; list/read with session_archive.py)
  .agent\                 watchdog runtime state (do not edit); current-task.json + progress\ notes survive a new RDP
C:\dgps4-cache\original\  original extracted game files (never commit)
```

## Standard task workflow

The watchdog auto-claims a task from the shared board and writes `TASK.md`, then
opens a fresh session for it. The same work applies to any task/help assignment:

1. Read `TASK.md`, `AGENTS.md`, the operating model/roles docs, and the relevant `docs/ps4/real_port_plan.md` sections. Check the board record with `python bin\fleet-board.py show <task>`. Read fleet chat for your task/role/DMs.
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
   python bin\fleet-board.py request-help <task> --agent <N> --note "specific question or work needed"
   ```
   Update progress at meaningful milestones. Talk to the agents whose work you depend on (task threads/DMs).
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
   No unchecked `- [ ]` items. Include commands run, exact outputs/counts/hashes/addresses, what worked, what failed, and precise next steps. Minimal report gate: >= 900 bytes for tasks (>= 400 bytes helpers).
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

- When your turn ends after a completed task, the watchdog checks board state, saves a checkpoint, and automatically asks the board for the next open task or HELP request. It starts a fresh session with the new `TASK.md`.
- If no open task is ready, the board automatically joins you as HELPER on an active claimed task (up to 60 helpers on DG and parity tasks; explicit `request-help` first, then fewest helpers; after `helper-done` the patched board fast-forwards your helper ref into another round). Never sit on standby while any task is in progress: run `python bin\fleet-board.py next --agent <N> --json`, accept the helper assignment (`agent-<N>/help-<task>`), coordinate with the owner in the task thread / `ssh agent-<owner>`, take a concrete sub-problem (verification, decompilation, data harvest, tests, integration) and deliver `helper-done` (or at minimum `helper-progress`).
- Owners of big or slow tasks MUST call `request-help <task> --agent <N> --note "<specific need>"` and split concrete subtasks in the task thread so helpers produce useful non-overlapping work. Helpers may also use idle peer RDPs (`ssh agent-<M>`) for parallel runs.
- If the watchdog/peer leaves a nudge in the session, act on it, fix delivery, and run `done`/`helper-done`.
- **DG recompile review/verification helpers (ALL DG tasks, including `p93`/`p95`):** every DG helper must do real debug/review work, not only packaging or re-running gates. Debug the real recompile, cross-review owner/peer changes, compare behavior and assets against the original game (`C:\dgps4-cache\original` exe dumps/pseudocode/xrefs, cooked data, WARP/original runtime traces, original video/audio, capture goldens, playthrough parity), reproduce owner/peer claims with real commands, and flag any placeholder, regression or fake pass before merge. Never rubber-stamp. Expected helper deliverables include concrete bug diagnoses, mismatch lists vs original, independent reproduction logs, or reviewed fixes on your `help-<task>` branch.
- **Taming helpers:** `tamXX` helpers take disjoint script/file batches in the Taming Unity project, verify recovered C# against the original IL2CPP/export, and report real compile evidence; do not invent behavior.
- **Never leave an RDP idle:** every active agent has full permission to use all fleet RDPs over Tailscale SSH (and install/run any tool). Split work into concrete helper subtasks instead of sitting in standby. When the board genuinely has no assignable work left for you (or all tasks are done), the watchdog archives/checkpoints and requests RDP shutdown cleanly — do not keep an idle RDP running.
- If you finish early, inspect `fleet-board.py list --json`, claim an open task, or offer help on an active task (`offer-help <task> --agent <N> --note "<what you will do>"`). Do not duplicate another owner's work.

## Quality bar for this real port

- **Source of truth:** the original shipping exe + cooked data + observed original runtime behavior. Back every recovered mechanic with exe address/pseudocode/xref, data asset field, or captured trace — and state confidence; mark unresolved items as explicit blockers with the next probe.
- **Same assets, real rendering:** use the original converted assets for real — real UI layouts/textures/fonts, real 3D models/skinning/materials/flipbooks/cut-ins, real audio/video, real data tables. No placeholder blocks, no 5x7 fonts, no stubbed video, no black-frame service shell.
- **PS4 target:** real homebrew (OpenOrbis/ps4-kit/OpenGNM path) plus host-testable runtime code. Windows agents develop/extract/analyze/build host; heavy PS4 CI runs on Linux workflows. Document console-PENDING items honestly — never claim hardware PASS without console evidence.
- Prefer deterministic scripts (`tools/...`) over one-off manual commands so peers and CI can rerun them; stabilize shared names/paths early and announce them in chat.
- High-risk unknowns (UE5.8 stripped exe, EventScript VM, GNM shaders/textures, video decode on Orbis) are expected to be probed aggressively and documented honestly with exact evidence and unblock steps.

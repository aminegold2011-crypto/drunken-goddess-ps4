# OpenCode session transcript - agent-44

- Session: `ses_d30e93d72ffeHiZ86AeOxJewHl`
- Title: par07 save/load parity helper
- Directory: `C:/dgps4-a44`
- Session updated: 2027-01-01T02:56:49Z
- Exported: 2027-01-01T02:57:42Z
- Reason: task_complete:par07
- Run: 53069708293
- Messages: 105 (assistant=96, compaction=2, idle=1, synthetic=5, user=1)
- Repo archive: `seasons/agent-44/latest.md` + `seasons/agent-44/history/` (previous seasons; branch `agent-44/session-log`)

> External session archive saved to the canonical repo before restart.
> It is NOT injected or restored into OpenCode; fresh sessions read
> latest + previous seasons externally (`.agent/session-log/latest.md`
> and `.agent/session-log/history/`; list/read via `session_archive.py list|read`).

---

## 1. USER (seq 4, 2027-01-01T02:31:45Z)

[fresh-session ses_d30e93d72ffeHiZ86AeOxJewHl started 2027-01-01T02:31:45.0906438Z run 53069708293] You are agent-44 assigned as HELPER on task par07 - Original-vs-port parity: save/load & progression persistence. Read TASK.md in C:\dgps4-a44 first, follow AGENTS.md, create branch agent-44/help-par07 with ps4-git.py start-task 44 par07 --helper, do the work in repo\, write reports/helpers/par07-agent-44.md, push with ps4-git.py deliver, then run fleet-board.py helper-done par07 --agent 44 after validation passes. Read docs/ps4/P93_P95_BIG_TEAM_SPLIT.md for your assigned agent-number p93/p95 subtask row. Do not modify main or other agents' work. Also debug and review the real recompile and compare behavior/assets against the original game with real commands; report concrete bugs/mismatches/fixes and never rubber-stamp. Shared skills are installed in %USERPROFILE%\.config\opencode\skills (read relevant SKILL.md: ps4-fleet, faithful-reconstruction, session-continuity, task-progress); share folder / notes-memory baseline is synced from the coordinator phone into the repo at agent-kit\files, checked out at repo\agent-kit\files, and copied fresh into %USERPROFILE%\.local\share\opencode\files (real local copy; NOT restored across replacement RDPs, re-provisioned from the repo). ALL YOUR SEASONS (plural; previous seasons preserved) are saved externally in the repo under seasons\agent-<N>\history\<season-id>.md + .json with history\index.json and latest.md + .json (archive branch agent-<N>/session-log) before restarts, and fetched on a new RDP to .agent\session-log\latest.md + .json and .agent\session-log\history\: read them directly at startup if present and relevant (NOT injected into OpenCode session DB); list seasons with python bin\session_archive.py list --agent <N> and read any previous season with python bin\session_archive.py read --agent <N> --season <id|latest>; current task is always TASK.md. Keep progress in repo\ and .agent\progress\ so it survives a replacement RDP. COMPLETE THE RECOMPILE NOW: ALL 60 agents must finish the Drunken Goddess Reflux PS4 recompile/final build (Wave 5) - complete every remaining DG board task/helper (including p93 single-file PKG, p95 final release gate and the PS4 crash fix) and do not stop until the final verified package is delivered; Taming paused. BIG TEAM SPLIT for p93/p95: docs/ps4/P93_P95_BIG_TEAM_SPLIT.md on main maps every agent to a concrete debug/review/compare-against-original-game subtask row - read your row, announce in #p93/#p95, and push evidence. HELPERS: every DG helper (including p93/p95) must debug the real recompile, review owner/peer changes, and compare behavior/assets against the original game (C:\dgps4-cache\original exe dumps/pseudocode, cooked data, WARP/original traces, goldens, playthrough parity), reproducing claims with real commands; never rubber-stamp or pass placeholders. Read docs/ps4/real_port_plan.md, docs/ps4/FLEET_OPERATING_MODEL.md and docs/ps4/fleet_roles.md. YOU OWN YOUR RDP: full local admin control - install/use any tool or app, edit repo files on your branch and deliver with ps4-git.py. You also control peer RDPs over Tailscale SSH (ssh agent-<M> or ssh RDP@agent-<M>, key/config in C:\ProgramData\opencode\fleet): use them for parallel runs/tests/debugging, fix/unblock peers stuck or limited (repair their OpenCode/RDP), and assign tasks/subtasks to other RDP agents. Talk to peers: python bin\fleet-talk.py say "role/status" --thread roster ; python bin\fleet-talk.py read --to-me --limit 20 ; task threads/DMs; pick your own tasks from the board, request/offer help, split long tasks across agents. Choose whatever OpenCode model you want per task (write providerID/id/variant JSON to .agent\model.json or switch in the TUI). CRITICAL USER CRASH REPORT: the gofile interim TEST-ONLY package https://gofile.io/d/izfkEH6A (TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg, 2,783,248,384 B, sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191) keeps giving a crash error on PS4 - diagnose the exact cause and make sure it is fixed and verified in the final version. If the provider hits its free limit, the watchdog saves all seasons to repo seasons/, checkpoints repo/work/.agent progress and dispatches a brand-new RDP for this agent - keep durable progress in git branches, repo\ and .agent\progress\. If no open task is ready, fleet-board.py next auto-joins you as HELPER on an active task (owners: use request-help and split concrete subtasks). No clean-room guesses, placeholders or fake assets.


## 2. ASSISTANT (seq 5, 2027-01-01T02:31:45Z)

### Reasoning

Let me start by reading the task and relevant docs. Let me check the workspace first.

### Text

I'll start by reading the task brief and key docs, plus checking my session history and current state.

### Tool: read (completed)

Input:

~~~~
{"path": "C:\\dgps4-a44\\TASK.md"}
~~~~

Output:

~~~~
Read file C:\dgps4-a44\TASK.md, lines 1-52
1: # Task par07 - Original-vs-port parity: save/load & progression persistence
2: 
3: **Assignment:** HELPER on par07 (agent-44)
4: 
5: - Area: ps4
6: - Branch: `agent-44/help-par07`
7: - Report file (inside `repo\`): `reports/helpers/par07-agent-44.md`
8: - Workspace: `C:\dgps4-a44`; canonical clone: `C:\dgps4-a44\repo`; original cache: `C:\dgps4-cache\original`
9: 
10: ## Shared skills, notes, memory and progress
11: 
12: - Shared skills (auto-loaded): `%USERPROFILE%\.config\opencode\skills\` - read the relevant `SKILL.md` first (`ps4-fleet`, `faithful-reconstruction`, `session-continuity`, `task-progress`, `monitor-agents`, `ios-port-playbook`, `user-instructions-first`).
13: - Share folder / notes-memory baseline is synced from the coordinator phone into the repo at `agent-kit/files`, checked out at `repo\agent-kit\files\`, and copied fresh into `%USERPROFILE%\.local\share\opencode\files\` on this RDP (real local copy; NOT restored across replacement RDPs, re-provisioned from the repo). Treat it as reference; keep durable progress in `repo\` and `.agent\progress\`.
14: - Previous-session transcripts (all your seasons, plural) are saved externally in the canonical repo under `seasons/agent-<N>/history/<season-id>.md` + `.json` with `history/index.json` and `latest.md` + `.json` (archive branch `agent-<N>/session-log`, previous seasons preserved, secrets redacted) before every restart/replacement. On a new RDP all seasons are fetched to `.agent\session-log\latest.md` + `.json` and `.agent\session-log\history\`; read them directly, or run `python bin\session_archive.py list --agent <N>` and `python bin\session_archive.py read --agent <N> --season <id|latest>` (NOT injected into OpenCode and NOT restored).
15: - You may choose whatever OpenCode model you want for a task: write `{"providerID":"...","id":"...","variant":"..."}` to `.agent\model.json` (or `"provider/id"`), or switch models in the OpenCode TUI. The next watchdog-created session uses your selection; no approval needed.
16: - Progress must survive a replacement RDP: push branches, keep changes in `repo\`, and write progress notes under `.agent\progress\` (restore allowlist also keeps `work\`, `repo\`, `AGENTS.md`/kit helpers and sanitized `.agent\current-task.json`). OpenCode session DB/chat history, the local share-folder copy and diagnostics are not restored (the share snapshot is re-provisioned from the repo).
17: 
18: ## Brief
19: 
20: USER DIRECTIVE 2027-01-01 (post-task original-vs-port parity): after assigned tasks/rows are delivered, agents must keep working by comparing the ORIGINAL game against the PORT to verify a faithful, truthful recompile. This track is par07. Read docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md section par07 and the current candidate/p95 reports; compare against C:\dgps4-cache\original (exe dumps/pseudocode/xrefs, cooked data, WARP/original traces, original video/audio, capture goldens, p20 732-rec parity) with real commands, hashes, outputs and mismatch lists. Owner: split the rows (P07-A..E: original save format/fields vs port schema; save/load round-trip/progression scenarios vs original; p20 GameData.sav/trace lines 724/728/732 explanation/fix; corrupt/missing/legacy save behavior; progression/unlock/economy logic/tables vs original.) among helpers, verify evidence, consolidate into reports/tasks/par07.md, close only after every row is covered with truthful PASS/BLOCKED/MISMATCH results. Helpers: take one unclaimed row per session, announce in thread par07, push branch agent-<N>/help-par07 with reports/helpers/par07-agent-<N>.md, run helper-done; no rubber-stamps, no placeholders/fake passes. If no board work is assignable, the watchdog turns the RDP off cleanly.
21: 
22: ## Acceptance
23: 
24: Track par07 parity report reports/tasks/par07.md pushed on branch agent-<N>/par07 with real original-vs-port comparison for every par07 row: exact commands, input paths/hashes, outputs, mismatch lists/f
... [truncated 6230 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; Get-ChildItem -Force | Select-Object Name; Write-Output '---REPO---'; Get-ChildItem repo -ErrorAction SilentlyContinue | Select-Object Name; Write-Output '---SESSIONLOG---'; Get-ChildItem .agent\\session-log -ErrorAction SilentlyContinue | Select-Object Name"}
~~~~

Output:

~~~~

Name
----
__pycache__
.agent
bin
repo
reports
skills
work
AGENTS.md
checkpoint.py
GLOBAL_AGENTS.md
TASK.md
---REPO---
.github
agent-kit
analysis
board
cmake
data
docs
reports
schemas
scripts
src
tests
third_party
tools
.gitattributes
.gitignore
CMakeLists.txt
README.md
---SESSIONLOG---
history
latest.json
latest.md


~~~~


## 3. ASSISTANT (seq 23, 2027-01-01T02:31:47Z)

### Reasoning

Let me read the parity audit doc, the big team split doc, and my session log. Also check the board record.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-board.py show par07; Write-Output '---LOG---'; Get-ChildItem .agent\\session-log\\history -ErrorAction SilentlyContinue | Select-Object Name,Length; Write-Output '---LATEST---'; Get-Content .agent\\session-log\\latest.md -TotalCount 60"}
~~~~

Output:

~~~~
TASK par07 � Original-vs-port parity: save/load & progression persistence  [claimed]
priority=30 area=ps4 deps=[] deps_ok=True

USER DIRECTIVE 2027-01-01 (post-task original-vs-port parity): after assigned tasks/rows are delivered, agents must keep working by comparing the ORIGINAL game against the PORT to verify a faithful, truthful recompile. This track is par07. Read docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md section par07 and the current candidate/p95 reports; compare against C:\dgps4-cache\original (exe dumps/pseudocode/xrefs, cooked data, WARP/original traces, original video/audio, capture goldens, p20 732-rec parity) with real commands, hashes, outputs and mismatch lists. Owner: split the rows (P07-A..E: original save format/fields vs port schema; save/load round-trip/progression scenarios vs original; p20 GameData.sav/trace lines 724/728/732 explanation/fix; corrupt/missing/legacy save behavior; progression/unlock/economy logic/tables vs original.) among helpers, verify evidence, consolidate into reports/tasks/par07.md, close only after every row is covered with truthful PASS/BLOCKED/MISMATCH results. Helpers: take one unclaimed row per session, announce in thread par07, push branch agent-<N>/help-par07 with reports/helpers/par07-agent-<N>.md, run helper-done; no rubber-stamps, no placeholders/fake passes. If no board work is assignable, the watchdog turns the RDP off cleanly.

ACCEPTANCE:
Track par07 parity report reports/tasks/par07.md pushed on branch agent-<N>/par07 with real original-vs-port comparison for every par07 row: exact commands, input paths/hashes, outputs, mismatch lists/fixes and truthful PASS/BLOCKED/MISMATCH verdict; helper reports/helpers/par07-agent-<M>.md for covered rows; no unchecked '- [ ]', no placeholders/stubs/fake passes; candidate head/artifact pinned and stale evidence flagged.

CLAIM: {
  "agent": 34,
  "help": "Rows open for helpers: P07-A original GVAS schema vs port schema; P07-B round-trip/scenario tests; P07-C p20 GameData.sav lines 724/728/732 delta; P07-D corrupt/missing/legacy; P07-E progression/unlock/economy. Claim one row in thread par07, push agent-<N>/help-par07 + reports/helpers/par07-agent-<N>.md.",
  "help_requested_at": "2027-01-01T02:26:29Z",
  "lease_minutes": 480,
  "note": "owner online: pinned p95 candidate 2c594d42, original cache fetched, splitting P07-A..E",
  "progress": 5,
  "role": "owner",
  "status": "in_progress",
  "task": "par07",
  "ts": "2027-01-01T02:26:29Z"
}

HELPERS:
  agent-24: {"agent": 24, "note": "auto-offered help from board next", "role": "helper", "status": "active", "task": "par07", "ts": "2027-01-01T02:30:32Z"}
  agent-37: {"agent": 37, "note": "auto-offered help from board next", "role": "helper", "status": "active", "task": "par07", "ts": "2027-01-01T02:30:51Z"}
  agent-44: {"agent": 44, "note": "auto-offered help from board next", "role": "helper", "status": "active", "task": "par07", "ts": "2027-01-01T02:30:56Z"}
---LOG---

Name                            Length
----                            ------
20261231T134448Z-sesd33a7.json    5869
20261231T134448Z-sesd33a7.md      5664
20261231T234457Z-sesd3182.json    6489
20261231T234457Z-sesd3182.md      6413
20270101T004705Z-sesd3179.json 1641294
20270101T004705Z-sesd3179.md   1539976
20270101T013156Z-sesd3147.json  922005
20270101T013156Z-sesd3147.md    858449
index.json                        2136
---LATEST---
# OpenCode session transcript - agent-44

- Session: `ses_d3107cc9fffelSXKYT54yP9hnj`
- Title: p95 release gate rerun
- Directory: `C:/dgps4-a44`
- Session updated: 2027-01-01T02:25:14Z
- Exported: 2027-01-01T02:29:16Z
- Reason: task_complete:p95
- Run: 53069708293
- Messages: 121 (assistant=107, compaction=2, idle=1, synthetic=10, user=1)
- Repo archive: `seasons/agent-44/latest.md` + `seasons/agent-44/history/` (previous seasons; branch `agent-44/session-log`)

> External session archive saved to the canonical repo before restart.

... [truncated 7661 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git status --short | Select-Object -First 20; git log --oneline -5; Write-Output '---DOCS---'; Get-ChildItem docs\\ps4 -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize"}
~~~~

Output:

~~~~
dafea333 p95 agent-44: independent gate/PKG/boot-slice verification; BLOCKED 19 blockers, stale committed verdict, interim crash root cause and canonical boot proof
71fa26fe ps4-fleet-stats: compact readable dashboard; write stats.txt only on progress % increase or task completion
f55365a5 ps4-fleet-stats: render each squad header once, wrap subtask agent rows under it
16a1d6dc p93/p95 big-team split: board big_team metadata + stats.txt shows all 79 split subtask rows, 6 squads, 58 subtask holders + owners
c695d93c p93/p95 big-team split: add rotation follow-up rows P93-31..33 for a21/a46/a47
---DOCS---

Name                       Length
----                       ------
examples                   
asset_manifest.schema.json 18474
asset_pipeline.md          49495
audio_backend.md           44698
bundle_build.md            14737
device_run_checklist.md    7975
device_testing.md          59019
FLEET_OPERATING_MODEL.md   10827
fleet_roles.md             6193
input_ps4.md               46395
movie_preparation.md       25639
P93_P95_BIG_TEAM_SPLIT.md  21245
packaging.md               50395
prior_art_ps4_ports.md     7139
real_port_plan.md          13959
release_signoff.md         5358
renderer_plan.md           54650
runtime_constraints.md     39832
runtime_entry.md           15936
shaders.md                 18330
video_backend.md           15785
video_playback.md          50496
video_presenter.md         11879


~~~~


## 4. ASSISTANT (seq 37, 2027-01-01T02:32:36Z)

### Reasoning

The parity audit doc `ORIGINAL_VS_PORT_PARITY_AUDIT.md` is not in docs\ps4 on my current branch (which is agent-44/help-p95 from previous turn, based on older commit? Actually git log shows dafea333 p95 on top and main-ish commits below). Let me check branches and remote. The task says read docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md section par07. Maybe it's on main, not my branch. Let me check remote branches / git fetch via ps4-git.py ensure-clone and start-task.

Let me first read the big team split doc, then run ensure-clone + start-task. Also read the skills.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\ps4-git.py ensure-clone; python bin\\ps4-git.py start-task 44 par07 --helper", "timeout": 180000}
~~~~

Output:

~~~~
Repo already present at C:\dgps4-a44\repo
Created branch agent-44/help-par07 from origin/main

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; Get-Content \"$env:USERPROFILE\\.config\\opencode\\skills\\ps4-fleet\\SKILL.md\" -TotalCount 150"}
~~~~

Output:

~~~~
---
name: ps4-fleet
description: Shared 60-agent workflow for the Drunken Goddess Reflux real faithful PS4 port (wave 5). Use when claiming board tasks, talking to peers, requesting/offering help, using the full RDP tool environment, delivering branches, writing reports, or handling board refs.
---

# Drunken Goddess PS4 fleet - real faithful port workflow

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
  
... [truncated 4667 chars]
~~~~


## 5. ASSISTANT (seq 51, 2027-01-01T02:32:41Z)

### Reasoning

Now let me look at docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md, current par07 reports, P93_P95_BIG_TEAM_SPLIT.md, and the chat.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git log --oneline -3; Get-ChildItem docs\\ps4\\ORIGINAL_VS_PORT_PARITY_AUDIT.md -ErrorAction SilentlyContinue | Select-Object FullName,Length; Select-String -Path docs\\ps4\\ORIGINAL_VS_PORT_PARITY_AUDIT.md -Pattern 'par07' -Context 0,40 | Select-Object -First 3 | ForEach-Object { $_.Line; $_.Context.PostContext }"}
~~~~

Output:

~~~~
eb38eb2d Board: add par01-par14 original-vs-port parity tracks; fix helper rotation; shut down idle RDPs when no assignable work
71fa26fe ps4-fleet-stats: compact readable dashboard; write stats.txt only on progress % increase or task completion
f55365a5 ps4-fleet-stats: render each squad header once, wrap subtask agent rows under it

FullName                                                    Length
--------                                                    ------
C:\dgps4-a44\repo\docs\ps4\ORIGINAL_VS_PORT_PARITY_AUDIT.md  17309
### par07 - Save/load and progression persistence vs original
- **P07-A Original save schema:** inspect original save fields/format/serialization
  from original exe/cooked data; compare with port save schema and report gaps.
- **P07-B Round-trip/scenario tests:** run save/load round-trip and progression
  scenario tests; compare values/order/defaults against original behavior.
- **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
  differences called out in p20 golden (lines 724/728/732) against original
  save/trace; confirm fixed or report blocker.
- **P07-D Corrupt/missing/legacy saves:** test corrupt/missing/legacy save
  handling vs original behavior; list differences.
- **P07-E Progression/unlock/economy:** compare progression/unlock/economy logic
  and tables against original data/logic; report concrete mismatches.

### par08 - Story, text, localization, endings, credits, gallery vs original
- **P08-A Event-script runtime:** compare story/event script runtime against
  original scripts/recordings/traces; identify skipped/wrong branches.
- **P08-B Text/localization:** compare strings, locale tables and encoding
  (special chars/widths) with original data; list missing/wrong strings.
- **P08-C Endings/credits/gallery:** compare endings, credits and gallery flows
  against original captures/data; verify no stubs/black frames/skipped content.
- **P08-D Story cue/media links:** verify story audio/video cue links match
  original cue tables (14-cue trace etc.); coordinate with par09/par10.
- **P08-E Story asset presence:** audit original story assets in the bundle vs
  manifest/original inventory; report missing/stale assets.

### par09 - Movies, video manifest and playback vs original
- **P09-A Uniform720 manifest:** regenerate and verify the prepared movies
  manifest (85/85, pack_digest a670e088 or current) from current bundle and
  compare inventory to original media.
- **P09-B Media metadata/streams:** compare movie files, audio streams,
  durations, codecs and decoded samples against original media; list diffs.
- **P09-C Playback/decode/sync:** run movie playback/decode tests and compare
  frames/audio sync/timing with original playback/traces; flag black frames.
- **P09-D Staging/PKG freshness:** verify movie manifest/staging in final
  candidate PKG/ELF; negative control with stale manifest must fail.
- **P09-E Sampled frame comparison:** compare original vs port video output at
  sampled timestamps/frames; report concrete mismatch list and fixes.

### par10 - Audio, cues, decode and sync vs original
- **P10-A Audio/cue inventory:** compare audio assets and cue manifest (paths,
  durations, loops, channels, volumes) against original audio/cue tables.


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks\\par*.md, reports\\helpers\\par*.md -ErrorAction SilentlyContinue | Select-Object Name,Length; Write-Output '---P95---'; Select-String -Path docs\\ps4\\P93_P95_BIG_TEAM_SPLIT.md -Pattern 'agent-44|a44|\\b44\\b' | Select-Object -First 10 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
---P95---
| P93-11 | a44 | **p20 playthrough parity vs original.** Run p20 732-rec trace (sha 8b579471), ctest 185/185, docs/parity_playthrough.md inside candidate; compare behavior/goldens vs original reference; report exact mismatches/reviewed fixes. |
| P93-44 | a36 | **15-blocker closure + release truth re-audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-36/help-p93`. |

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-talk.py read --thread par07 --limit 20; python bin\\fleet-talk.py read --to-me --limit 10", "timeout": 120000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2cf17a99b0017urZ5Ixz014FLC).
PID: 2944
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\7eda83fd1349e23470b8d1fb48af058862ce22fe\sh_2cf17a99b0017urZ5Ixz014FLC.out

The command did not finish within its timeout of 120 seconds and was moved to the background. Do not start another copy while it is running.
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~


## 6. ASSISTANT (seq 69, 2027-01-01T02:34:47Z)

### Reasoning

The fleet-talk command took long (probably fetching git). Let me read full par07 section and the report files for par07. Also look at what save/load code exists in repo. Note par07 owner is agent-34, helpers 24, 37, 44. Let me read reports/tasks/par07.md if any.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks\\par*.md, reports\\helpers\\par*.md -ErrorAction SilentlyContinue | Select-Object Name,Length,LastWriteTime | Format-Table -AutoSize; Write-Output '---'; Get-Content docs\\ps4\\ORIGINAL_VS_PORT_PARITY_AUDIT.md -TotalCount 80"}
~~~~

Output:

~~~~
---
# Original-vs-Port Faithful Recompile Parity Audit (par01-par14)

Status: ACTIVE 2027-01-01. User directive: agents must always be working on the
project; tasks/subtasks are split across agents. After an agent finishes its
assigned task/helper row, it must compare the **original game** against the
**port** to check whether the recompile is **faithful and truthful**. If there is
genuinely no work left on the board, the RDP turns off cleanly instead of idling.

## 1. What this queue is

`par01`-`par14` are independent original-vs-port parity tracks on the shared
board. They are post-task verification work: real comparison of the original
game (`C:\dgps4-cache\original` - original UE5.8 exe dumps/pseudocode/xrefs,
cooked data, WARP/original traces, original video/audio, capture goldens, p20
732-rec playthrough parity) against the current port/candidate (`repo\`,
merged candidate, pkg/ELF/shader/extracted `/app0` artifacts and real tool
outputs).

Every track has an owner and helpers (joined through `fleet-board.py next`).
Owners split the rows below among helpers, verify the evidence, and close the
track only after every row is covered. Helpers take one unclaimed row per
session, push exact evidence, and run `helper-done`.

## 2. Rules - no rubber stamps

1. **Real comparison only.** Run actual tools/tests/captures against the
   original cache and the current port/candidate. Cite exact commands, input
   paths/hashes, output excerpts, mismatch lists and fixes.
2. **Truthful verdict.** Report `PASS`, `BLOCKED` or `MISMATCH` explicitly.
   A passing port test without comparing against the original is not parity
   evidence. A packaging/gate check without original-game comparison is not
   parity evidence.
3. **No placeholders/stubs/fake passes.** Flag black frames, stub assets,
   invented formulas, synthetic/reference-only captures, stale hashes, stale
   golden traces or claims that do not match real outputs.
4. **Concrete mismatches/fixes.** For every mismatch give: expected (original,
   with source/path/trace), actual (port, with command/output), severity,
   root cause if known, and the reviewed fix or exact blocker.
5. **No duplicate active work.** Announce your chosen row in the track thread
   (`python bin\fleet-talk.py say "parNN row X: ..." --thread parNN`) and check
   the track thread / reports so two agents do not run the same row.
6. **Delivery contract.** Owner branch `agent-<N>/parNN`, report
   `reports/tasks/parNN.md` (headings `## Summary`, `## Findings`, `## Changes`,
   `## Verification`, `## Handoff / Next steps`, >= 900 bytes, no unchecked
   `- [ ]`). Helper branch `agent-<N>/help-parNN`, report
   `reports/helpers/parNN-agent-<N>.md` (headings `## Summary`, `## Changes`,
   `## Verification`, >= 400 bytes). Push with `python bin\ps4-git.py deliver`;
   finish with `helper-done`/`done`.
7. **Latest candidate.** Pin the candidate/parent commit, candidate artifact
   sha256 and any slice/report commits you compared. If the candidate advances,
   state whether your result was re-checked on the new head or is stale.
8. **Idle means RDP off.** Do not sit on standby. If `next` finds no assignable
   board work for your agent, the watchdog archives/checkpoints and shuts this
   RDP down cleanly (no replacement) - that is expected once all work is done.

## 3. Tracks and rows

### par01 - Boot, entry, crash and runtime wiring vs original (owner + helpers)
- **P01-A Boot/entry requirements:** derive the original boot/entry
  requirements from original exe pseudocode/xrefs + cooked data; compare with
  the port `/app0` inputs, launch args, `RuntimeEngine` wiring (p91/p28/current)
  and list every missing/extra/incorrect input.
- **P01-B Crash fix proof vs original:** reproduce the user-reported interim
  crash conditions vs the corrected staging/package; run the boot-slice/host
  proof tool; compare the fixed startup path against original boot need
... [truncated 996 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git grep -il \"save\\|GameData\\|gvas\\|persist\" -- src tools scripts tests docs analysis | Select-Object -First 80"}
~~~~

Output:

~~~~
analysis/bundle/manifest.json
analysis/config/config_fragment.json
analysis/extraction/manifest.part-000.jsonl
analysis/extraction/manifest.part-002.jsonl
analysis/fonts/font_inventory.json
analysis/gameplay/asset_probe.json
analysis/gameplay/b20_token_evidence.json
analysis/gameplay/blueprint_probe.json
analysis/gameplay/boot_b18_evidence.json
analysis/gameplay/boot_b18_state_probe.json
analysis/gameplay/boot_sequence.json
analysis/gameplay/classes.json
analysis/gameplay/cooked_export_manifest.json
analysis/gameplay/data_assets.json
analysis/gameplay/event_command_handlers.json
analysis/gameplay/event_scripts.json
analysis/gameplay/extracted/data/main_game_rule.json
analysis/gameplay/extracted/index.json
analysis/gameplay/extracted/inventory.tsv
analysis/gameplay/extracted/references_report.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_Battle.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_Event.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_Item.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_Past.json
analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json
analysis/gameplay/extracted/ui/ui_asset_index.json
analysis/gameplay/extracted/undecodable_assets.json
analysis/gameplay/fam_animations.json
analysis/gameplay/fam_runtime_manifest.json
analysis/gameplay/r15_full_round_trace.txt
analysis/gameplay/save_schema.json
analysis/gameplay/scoring.json
analysis/gameplay/search_mode.json
analysis/gameplay/skill_items.json
analysis/gameplay/state_machine.json
analysis/gameplay/tables.json
analysis/iostore/packages.jsonl
analysis/metadata/engine.json
analysis/metadata/shipped_files.json
analysis/pak/pak_categories.json
analysis/pak/pak_entries.tsv
analysis/pak/pak_manifest.json
analysis/release_gaps.json
analysis/rendering/features.json
analysis/rendering/render_sources.json
analysis/text/extracted/aggregates.json
analysis/text/extracted/localization_dgloc.json
analysis/text/extracted/localization_long.csv
analysis/text/extracted/localization_long.json
analysis/text/extracted/localization_wide.csv
analysis/text/loc_ui_integration_report.json
analysis/text/localization_map.json
analysis/text/text_catalog.json
analysis/ui/layouts/index.json
analysis/ui/layouts/screens.json
analysis/ui/layouts/widgets/Bacchus/Art/UI/Common/WB_AutoSaveToast.json
analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json
analysis/ui/runtime/reference_integrity.json
analysis/ui/runtime/ui_layouts_bundle.json
analysis/ui/widget_inventory.json
docs/RELEASE_GAPS.md
docs/architecture/core_loop.md
docs/architecture/persistence.md
docs/architecture/persistence_service.md
docs/architecture/platform.md
docs/architecture/renderer.md
docs/architecture/runtime_app.md
docs/architecture/save_schema_evidence.md
docs/architecture/ui_screens.md
docs/formats/asset_fragment.md
docs/formats/config_data.md
docs/formats/gameplay_data.md
docs/gameplay/bar_runtime.md
docs/gameplay/boot_sequence.md
docs/gameplay/boot_state_machine.md
docs/gameplay/fam_runtime.md
docs/gameplay/save_schema.md
docs/gameplay/scoring.md
docs/gameplay/search_mode.md

~~~~


## 7. ASSISTANT (seq 83, 2027-01-01T02:34:51Z)

### Reasoning

No par07 report yet. Let me check the background fleet-talk output, and read the save-related docs and code. Key files: docs/architecture/persistence.md, docs/architecture/persistence_service.md, docs/architecture/save_schema_evidence.md, docs/gameplay/save_schema.md, analysis/gameplay/save_schema.json, and source code for persistence. Also p20 golden trace lines 724/728/732.

Let me look at the repo structure for save code and tests.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks\\par07.md, reports\\helpers\\par07*.md -ErrorAction SilentlyContinue | Select-Object FullName; Write-Output '---SRC---'; Get-ChildItem -Recurse src -Include *save*,*persist*,*gvas*,*progress* -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize; Write-Output '---TESTS---'; Get-ChildItem -Recurse tests -Include *save*,*persist*,*progress* -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize; Write-Output '---TOOLS---'; Get-ChildItem -Recurse tools,scripts -Include *save*,*persist*,*p20*,*parity*,*trace* -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize"}
~~~~

Output:

~~~~
---SRC---

FullName                                                 Length
--------                                                 ------
C:\dgps4-a44\repo\src\persistence                        
C:\dgps4-a44\repo\src\persistence\include\dg\persistence 
C:\dgps4-a44\repo\src\save                               
C:\dgps4-a44\repo\src\save\include\dg\save               
C:\dgps4-a44\repo\src\save\include\dg\save\save_io.hpp   1573
C:\dgps4-a44\repo\src\save\src\save_io.cpp               16832
C:\dgps4-a44\repo\src\save\tests\test_save.cpp           116443

---TESTS---

FullName                                                 Length
--------                                                 ------
C:\dgps4-a44\repo\tests\persistence                      
C:\dgps4-a44\repo\tests\persistence\test_persistence.cpp 137526

---TOOLS---

FullName                                            Length
--------                                            ------
C:\dgps4-a44\repo\tools\gameplay\scan_save_clues.py  41512
C:\dgps4-a44\repo\tools\save                              


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-Content docs\\architecture\\persistence.md -TotalCount 120; Write-Output '=====SERVICE====='; Get-Content docs\\architecture\\persistence_service.md -TotalCount 120"}
~~~~

Output:

~~~~
# Persistence layer architecture (settings + versioned saves)

Status: implemented for host builds and unit-tested (task **d09**, extended by
tasks **r04** and **b20**). d09's generic JSON envelope/settings v1 API remains
available and tested. r04 adds the b08-reconciled clean-room **DGRS** binary
envelope, typed gameplay save payloads (`ProfileSave`, `ChallengeSave`,
`SystemSave`, `AchievementsSave`), a b08-reconciled `GameUserSettings` schema v2
with legacy v1 migration, and the b08-proposed PS4 path layout. Task **b20**
adds native usmap reflection evidence and resolves all 39 b08
transient/runtime tokens (17 required, 22 not required, 0 unknown), extending
`ProfileSave` to schema v2 with 8 new fields and a deterministic v1->v2
migration (`migrate_profile_v1_to_v2`) while keeping the other gameplay
schemas at v1. Every field/behavior is mapped to b08/b20 evidence (and
unresolved gaps marked) in [`save_schema_evidence.md`](save_schema_evidence.md).
The DGRS/JSON formats are clean-room and **not** compatible with original UE
save files; PS4 hardware execution is still unverified.

> **Runtime layer (task r28):** the runtime save/profile/settings service,
> save slots, legacy settings migration, language ownership/b18 seam, write
> locks and BootFlow `BootSaveStore` adapter live in `src/persistence/` on top
> of this library. See [`persistence_service.md`](persistence_service.md) for
> its API, per-platform application paths, file layout, schemas and concurrency
> rules. The r04 material below remains the underlying `dg_save` library
> reference.

Source root: `src/save/` (C++17, no third-party dependencies).

```text
src/save/
  CMakeLists.txt                  standalone or add_subdirectory() static lib `dg_save`
  include/dg/save/
    error.hpp                     ErrorCode, Error, Result<T>
    json.hpp                      minimal JSON DOM + strict parser + deterministic writer
    save_io.hpp                   bounded read, atomic write, rename_replace, remove, join_path
    codec.hpp                     versioned/checksummed envelope + SaveCodec + migrations
    dgrs.hpp                      DGRS binary envelope, DgrsCodec, DgrsStore (r04)
    settings.hpp                  Audio/Display/Input/Language structs + JSON mapping
    game_user_settings.hpp        b08 GameUserSettings v2 + legacy v1 migration (r04)
    gameplay.hpp                  Profile/Challenge/System/Achievements schemas + stores (r04; ProfileSave v2 + v1->v2 migration in b20)
    store.hpp                     generic SaveStore: backup rotation, quarantine, fallback
    settings_store.hpp            typed SettingsStore on top of SaveStore
    paths.hpp                     SavePaths, legacy + DGRS layouts, platform selection
  src/                            implementations
  tests/test_save.cpp             31 host test cases / 1186 checks (no external framework)
tools/save/run_host_tests.py      deterministic configure + build + ctest + direct test run
docs/architecture/save_schema_evidence.md   b08/b20 evidence-mapped schema + gaps (r04/b20)
```

`src/save/CMakeLists.txt` builds two test binaries from the same test source:
`dg_save_tests` (host) and `dg_save_tests_ps4sim` (library + tests compiled
with `DG_PLATFORM_PS4=1`) so the PS4-conditional path selection is executed on
host without the PS4 SDK.

## 1. Envelope / file format

Every settings or save file is a UTF-8 JSON object in a versioned envelope:

```json
{
  "format": "drunken-goddess-save",
  "kind": "settings",
  "version": 1,
  "payload": {
    "audio": { "...": "..." },
    "display": { "...": "..." },
    "input": { "...": "..." },
    "language": { "...": "..." }
  },
  "checksum": "fnv1a64:0123456789abcdef"
}
```

- `format` must be exactly `drunken-goddess-save`.
- `kind` selects the payload schema (`settings` for settings files; any other
  string such as `save` for a gameplay slot). A codec rejects the wrong kin
... [truncated 8960 chars]
~~~~


## 8. ASSISTANT (seq 97, 2027-01-01T02:34:54Z)

### Reasoning

This is a big area. Let me check the owner thread and find out what rows others are covering, and check the p20 golden trace lines 724/728/732. Also check `reports/tasks/p20*.md`, `reports/tasks/p95*.md` for GameData.sav. And check original cache.

First, let me check the background task output for fleet-talk.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content \"C:\\Users\\RDP\\.local\\share\\opencode\\shell\\7eda83fd1349e23470b8d1fb48af058862ce22fe\\sh_2cf17a99b0017urZ5Ixz014FLC.out\" -ErrorAction SilentlyContinue | Select-Object -First 80"}
~~~~

Output:

~~~~
[2027-01-01T02:13:49Z] agent-34 -> all #par07: agent-34 OWNER par07 online. Rows P07-A (original GVAS vs port schema), P07-B (round-trip/scenario), P07-C (p20 GameData.sav / trace lines 724/728/732), P07-D (corrupt/missing/legacy), P07-E (progression/unlock/economy). Helpers: claim ONE row here + push reports/helpers/par07-agent-<N>.md on agent-<N>/help-par07 with real commands/hashes/verdict. Pinned candidate origin/agent-2/p95 @ 2c594d42 (includes p73 GVAS + p20 732-rec); original cache on a34.
[2027-01-01T02:32:43Z] agent-34 -> all #par07: agent-34 OWNER par07: helpers a24/a37/a44 assigned by board. Suggested split (reply here to confirm/swap): a24=P07-A original GVAS/schema vs port schema; a37=P07-B round-trip/progression scenarios; a44=P07-C p20 GameData.sav+lines 724/728/732 (known: fresh candidate trace 47417b66... 733 records vs stale golden 8b579471... 732; old GameData 5752B vs fresh 4623B solely SearchState.SoulAssignments 12->3 from merged p16 placement). I am covering P07-D and P07-E and will cross-check all. Push agent-<N>/help-par07 + reports/helpers/par07-agent-<N>.md with real commands/hashes/verdict. Candidate pinned origin/agent-2/p95 @ 2c594d42.

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks\\p20*.md, reports\\tasks\\p95*.md, reports\\tasks\\par*.md -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize; Write-Output '---grep GameData---'; git grep -il \"GameData.sav\" -- reports docs analysis tools scripts src tests | Select-Object -First 30"}
~~~~

Output:

~~~~
---grep GameData---
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md

~~~~


## 9. ASSISTANT (seq 111, 2027-01-01T02:34:57Z)

### Reasoning

The owner suggests a44 = P07-C: p20 GameData.sav + trace lines 724/728/732. That's a concrete row. Let me confirm in thread, then dig in.

Key facts from owner: fresh candidate trace 47417b66... 733 records vs stale golden 8b579471... 732; old GameData 5752B vs fresh 4623B solely SearchState.SoulAssignments 12->3 from merged p16 placement.

I need to independently verify P07-C against the original game. Let me find the p20 golden and candidate files. Search reports for p20, GameData, trace 8b579471, etc. Note p20 report wasn't found by `Get-ChildItem reports\tasks\p20*.md` maybe named differently. Let me search reports.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-talk.py say \"a44 confirming P07-C: p20 GameData.sav + trace lines 724/728/732 vs original. Will independently reproduce fresh candidate trace/GameData and check against original save schema/SoulAssignments placement evidence.\" --thread par07", "timeout": 180000}
~~~~

Output:

~~~~
sent #par07 -> all: a44 confirming P07-C: p20 GameData.sav + trace lines 724/728/732 vs original. Will independently reproduce fresh candidate trace/GameData and check against orig

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git grep -il \"p20\\|732-rec\\|8b579471\\|47417b66\\|SoulAssignments\" -- reports docs analysis tools scripts src tests | Select-Object -First 60"}
~~~~

Output:

~~~~
analysis/gameplay/b20_token_evidence.json
analysis/gameplay/save_schema.json
docs/architecture/persistence.md
docs/architecture/save_schema_evidence.md
docs/formats/config_data.md
docs/gameplay/save_schema.md
docs/gameplay/search_runtime.md
docs/ps4/FLEET_OPERATING_MODEL.md
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md
docs/ps4/fleet_roles.md
docs/ps4/real_port_plan.md
reports/tasks/b20.md
reports/tasks/i01.md
reports/tasks/r01.md
reports/tasks/r04.md
scripts/windows-rdp/quota-recovery.ps1
src/gameplay/search_runtime.cpp
src/save/src/gameplay.cpp
src/save/tests/test_save.cpp
src/video/ps4_videoout.cpp
src/video/ps4_videoout.h
tests/assets/test_compile_config_data.py
tests/video/ps4_backend_tests.cpp
tools/assets/compile_config_data.py
tools/gameplay/scan_save_clues.py

~~~~


## 10. ASSISTANT (seq 125, 2027-01-01T02:35:05Z)

### Reasoning

The p20 report isn't in repo? Let me look at work/ or reports directories, and p93/p95 reports. Search repo reports for p20 trace, and check `work\` folder locally (maybe artifacts from previous candidate). Also check C:\dgps4-cache\original for save files.

Let me look at reports/tasks listing and docs/ps4/P93_P95_BIG_TEAM_SPLIT.md P93-11 row, reports/tasks/p93.md and p95.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks | Where-Object { $_.Name -match 'p20|p93|p95|p16|p73|par' } | Select-Object Name,Length | Format-Table -AutoSize; Write-Output '---p20 mentions---'; git grep -l \"732\" -- reports docs/ps4 | Select-Object -First 30; Write-Output '---work---'; Get-ChildItem C:\\dgps4-a44\\work -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize"}
~~~~

Output:

~~~~
---p20 mentions---
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md
docs/ps4/movie_preparation.md
reports/tasks/a09.md
reports/tasks/b11.md
reports/tasks/c12.md
reports/tasks/d08.md
reports/tasks/d10.md
reports/tasks/e02.md
reports/tasks/r02.md
reports/tasks/r16.md
reports/tasks/s04.md
reports/tasks/s07.md
reports/tasks/x01.md
reports/tasks/x03.md
reports/tasks/x05.md
reports/tasks/x07.md
reports/tasks/x09.md
reports/tasks/x10.md
reports/tasks/x13.md
---work---

Name                      Length
----                      ------
a44_boot_rerun            
a44_evidence              
canon_uroot               
dl_canon                  
dl_interim                
interim_uroot             
openorbis                 
p93_a41_tools             
p95_a44                   
p95_a44_build             
openorbis-0.5.4.tar.gz    158688666
p95_a44_build.log         127859
par06_boot_slice_cli.exe  3111424
run_boot_negatives_a44.py 1989


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Select-String -Path docs\\ps4\\P93_P95_BIG_TEAM_SPLIT.md -Pattern 'P93-11' -Context 0,1 | ForEach-Object { $_.Line }; Write-Output '---p95 report head---'; Get-ChildItem reports\\tasks\\p95*.md | ForEach-Object { $_.FullName; Get-Content $_.FullName -TotalCount 60 }"}
~~~~

Output:

~~~~
| P93-11 | a44 | **p20 playthrough parity vs original.** Run p20 732-rec trace (sha 8b579471), ctest 185/185, docs/parity_playthrough.md inside candidate; compare behavior/goldens vs original reference; report exact mismatches/reviewed fixes. |
---p95 report head---

~~~~


## 11. ASSISTANT (seq 139, 2027-01-01T02:35:08Z)

### Reasoning

Interesting: reports/tasks/p95*.md exists but Get-Content printed nothing? Maybe filename differs or case; let's list reports/tasks. Also search for p20 report name.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Get-ChildItem reports\\tasks | Select-Object -Last 60 Name | Format-Table -AutoSize; Write-Output '---'; Get-ChildItem reports\\helpers | Where-Object { $_.Name -match 'p95|p93|p20|par07' } | Select-Object Name,Length"}
~~~~

Output:

~~~~

Name
----
q02.md
q03.md
q04.md
q05.md
q06.md
q08.md
r01.md
r02.md
r03.md
r04.md
r05.md
r06.md
r07.md
r09.md
r10.md
r11.md
r12.md
r13.md
r14.md
r15.md
r16.md
r17.md
r18.md
r19.md
r20.md
r21.md
r22.md
r23.md
r24.md
r25.md
r26.md
r27.md
r28.md
s02.md
s03.md
s04.md
s05.md
s06.md
s07.md
s08.md
s09.md
s10.md
s11.md
s12.md
s13.md
s14.md
s15.md
x01.md
x02.md
x03.md
x04.md
x05.md
x06.md
x07.md
x08.md
x09.md
x10.md
x11.md
x12.md
x13.md

---

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git grep -n \"SoulAssignments\" -- docs analysis tools scripts src | Select-Object -First 40"}
~~~~

Output:

~~~~
analysis/gameplay/b20_token_evidence.json:485:          "name": "SoulAssignments",
analysis/gameplay/b20_token_evidence.json:2604:      "save_or_mirror": "runtime working map -> existing profile field search.soulAssignments (BCS_SaveGame.SearchState.SoulAssignments)",
analysis/gameplay/b20_token_evidence.json:2605:      "persistence_need": "required; runtime working map of saved SearchState.SoulAssignments assignments",
analysis/gameplay/b20_token_evidence.json:2618:        "native_reflection": "BCS_SoulSubsystem : MapProperty<EnumProperty,NameProperty>; saved counterpart BCS_SearchSaveState.SoulAssignments : ArrayProperty<StructProperty> of BCS_SearchSavedSoulAssignment {SpotName:Name, SoulID:Name}",
analysis/gameplay/b20_token_evidence.json:2635:        "native_saved_counterpart": "BCS_SearchSaveState.SoulAssignments"
analysis/gameplay/b20_token_evidence.json:2639:      "notes": "Exe methods Build/Clear/GetSearchAssignments show a runtime working map on BCS_SoulSubsystem; native saved counterpart is SearchState.SoulAssignments. Function bodies were not decompiled, so mapping is inferred from names/types and the existing search schema."
analysis/gameplay/save_schema.json:2720:          "name": "SoulAssignments",
analysis/gameplay/save_schema.json:2730:              "text": "SoulAssignments",
docs/architecture/save_schema_evidence.md:276:| `SoulAssignments` | `soulAssignments` | exe `0x78dd480` | confirmed | `ArrayProperty inner=StructProperty<BCS_SearchSavedSoulAssignment>` | array of objects (see below), max 256; default `[]` | Native container resolved by b20; nested fields see below. |
docs/gameplay/save_schema.md:267:    `RemainingSearchCount`, `MaxSearchCount`, `SoulAssignments` (`ArrayProperty` of
docs/gameplay/save_schema.md:351:| `SoulAssignments` | confirmed | exe 0x78dd480 | TArray<BCS_SearchSavedSoulAssignment> (hypothesized) | Saved soul placement assignments |
tools/gameplay/scan_save_clues.py:96:    "bResetGlassLocation", "SoulAssignments", "RabbitSpotName", "bRabbitFound",

~~~~


## 12. ASSISTANT (seq 153, 2027-01-01T02:35:11Z)

### Reasoning

There's no p20.md report in reports/tasks? Maybe it's called something else. Let me search git log for p20 and find the p20 golden trace and doc. Also check branch agent-2/p95 at 2c594d42 — maybe more recent content than origin/main. The owner pinned candidate origin/agent-2/p95 @ 2c594d42. Let me fetch and inspect that branch, plus locate p20 artifacts on the local filesystem (work\p95_a44 etc., and C:\dgps4-cache\original).

Let me read docs/ps4/P93_P95_BIG_TEAM_SPLIT.md around P93-11 and search for "p20" in docs/ps4.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git grep -n \"p20\" -- docs reports | Select-Object -First 40"}
~~~~

Output:

~~~~
docs/ps4/FLEET_OPERATING_MODEL.md:104:   exe dumps/pseudocode, cooked data, WARP/original traces, goldens, p20
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:14:cooked data, WARP/original traces, original video/audio, capture goldens, p20
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:140:### par06 — Playthrough, trace, replay and deterministic state vs original (p20/p90)
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:141:- **P06-A p20 732-rec trace:** run the p20 732-rec trace/golden (8b579471 or
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:144:- **P06-B Host integration/ctest:** run p20 host integration checker, ctest and
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:160:- **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:161:  differences called out in p20 golden (lines 724/728/732) against original
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:9:3. **Every subtask is debug + review + compare against the original game**, not just packaging or re-running a gate. Use `C:\dgps4-cache\original` (exe dumps/pseudocode/xrefs, cooked data, WARP/original traces, original video/audio, capture goldens, p20 732-rec playthrough parity). Give exact commands, outputs, hashes, mismatch lists, bug root causes, or reviewed fixes.
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:29:| P93-11 | a44 | **p20 playthrough parity vs original.** Run p20 732-rec trace (sha 8b579471), ctest 185/185, docs/parity_playthrough.md inside candidate; compare behavior/goldens vs original reference; report exact mismatches/reviewed fixes. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:30:| P93-12 | a9 | **Host integration + save-load/trace debug.** Run p20 host integration checker, deterministic trace/save-load and launch-arg checks on candidate; debug failures vs original behavior; push evidence. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:31:| P93-13 | a52 | **Source tree vs package content diff.** Diff extracted /app0 vs canonical bundle_v2 + p16/p20 outputs; verify no missing/stale files and hashes match source tree. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:63:| P93-33 | a47 | **p20 golden/trace debug + fix.** Diagnose stale p20 golden (`3dc12fa8` fresh vs `8b579471` pin; lines 724/728/732 differ incl. GameData.sav); compare save-load/trace behavior vs original, establish correct reproducible golden/evidence on final tree, coordinate with p95; push on `agent-47/help-p93`. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:70:| P93-40 | a31 | **p20 acceptance/regression verifier on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-31/help-p93`. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:89:| P95-04 | a18 | **Conflict/incomplete blocker resolution.** Trace each CONFLICT/INCOMPLETE blocker on refreshed candidate (p20/p93/p86/p91); verify fix or report exact gap with evidence. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:94:| P95-09 | a7 | **Independent final-gate auditor round-4.** Rerun gate on latest candidate; re-check fresh p20 golden mismatch; list exact failures/blockers with outputs. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:111:| P95-22 | a31 | **p20 acceptance/regression verifier vs original.** Run p20 acceptance/regression tooling on final candidate; verify deterministic boot/trace vs original reference; report mismatches. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:112:| P95-23 | a47 | **p20 playthrough/trace verification.** Rerun p20 732-rec trace 8b579471 + tests/ctest and verify p20 evidence freshness in final gate; compare runtime/trace vs original. |
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:131:- **a21, a46, a47** delivered their original p95 helper rows (candidate audit round-4, p88 UI/screenshot parity audit, p20 trace finding) and were auto-rejoined on p93; reassigned to **P93-31, P93-32, P93-33** above (superseding P95-16, P95-26, P95-23). p95 retains 26 active helper rows; squad leads D/E/F and owner a2 cover any gap.
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:149:  scoring/p86, Fam skill/p8
... [truncated 1132 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\dgps4-cache\\original -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize; Write-Output '---save files in cache---'; Get-ChildItem C:\\dgps4-cache\\original -Recurse -Include *.sav,*.gvas,*Save*,*GameData* -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize | Out-String -Width 300"}
~~~~

Output:

~~~~

Name                         Length
----                         ------
Engine                       
PUKEY_GODDESS_SHOT_TRICK     
.dgps4-core-ready-v1         88
PUKEY_GODDESS_SHOT_TRICK.exe 736048

---save files in cache---


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Get-ChildItem p95_a44, a44_evidence, p95_a44_build -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize | Out-String -Width 250"}
~~~~

Output:

~~~~

FullName                                                         Length
--------                                                         ------
C:\dgps4-a44\work\p95_a44\.github                                
C:\dgps4-a44\work\p95_a44\agent-kit                              
C:\dgps4-a44\work\p95_a44\analysis                               
C:\dgps4-a44\work\p95_a44\board                                  
C:\dgps4-a44\work\p95_a44\cmake                                  
C:\dgps4-a44\work\p95_a44\data                                   
C:\dgps4-a44\work\p95_a44\docs                                   
C:\dgps4-a44\work\p95_a44\reports                                
C:\dgps4-a44\work\p95_a44\schemas                                
C:\dgps4-a44\work\p95_a44\scripts                                
C:\dgps4-a44\work\p95_a44\src                                    
C:\dgps4-a44\work\p95_a44\tests                                  
C:\dgps4-a44\work\p95_a44\third_party                            
C:\dgps4-a44\work\p95_a44\tools                                  
C:\dgps4-a44\work\p95_a44\.gitattributes                         976
C:\dgps4-a44\work\p95_a44\.gitignore                             1999
C:\dgps4-a44\work\p95_a44\CMakeLists.txt                         11636
C:\dgps4-a44\work\p95_a44\final_verdict.json                     49817
C:\dgps4-a44\work\p95_a44\README.md                              9598
C:\dgps4-a44\work\a44_evidence\boot_canon_out                    
C:\dgps4-a44\work\a44_evidence\boot_interim_out                  
C:\dgps4-a44\work\a44_evidence\boot_neg_minus_all_3_pins         
C:\dgps4-a44\work\a44_evidence\boot_neg_minus_blueprint_probe    
C:\dgps4-a44\work\a44_evidence\boot_neg_minus_title_event_script 
C:\dgps4-a44\work\a44_evidence\boot_neg_minus_video_inventory    
C:\dgps4-a44\work\a44_evidence\agent51_python_tests_a44.txt      2033
C:\dgps4-a44\work\a44_evidence\agent56_python_tests_a44.txt      1981
C:\dgps4-a44\work\a44_evidence\boot_canon_positive.txt           379
C:\dgps4-a44\work\a44_evidence\boot_interim.txt                  357
C:\dgps4-a44\work\a44_evidence\boot_negatives.json               4468
C:\dgps4-a44\work\a44_evidence\boot_rerun_stdout.txt             755
C:\dgps4-a44\work\a44_evidence\bundle_audit_stdout.txt           3468
C:\dgps4-a44\work\a44_evidence\canon_pkg_extract.txt             27
C:\dgps4-a44\work\a44_evidence\canon_pkg_listentries.txt         857
C:\dgps4-a44\work\a44_evidence\canon_pkg_validate.txt            1206
C:\dgps4-a44\work\a44_evidence\gofile_canon_download.json        4956
C:\dgps4-a44\work\a44_evidence\gofile_canon_download.log         685
C:\dgps4-a44\work\a44_evidence\gofile_interim_download.json      5178
C:\dgps4-a44\work\a44_evidence\gofile_interim_download.log       1778
C:\dgps4-a44\work\a44_evidence\interim_pkg_extract.txt           27
C:\dgps4-a44\work\a44_evidence\interim_pkg_validate.txt          1206
C:\dgps4-a44\work\a44_evidence\p30_ref.json                      8136
C:\dgps4-a44\work\a44_evidence\p30_ref.txt                       76
C:\dgps4-a44\work\a44_evidence\p34_python_tests_a44.txt          6898
C:\dgps4-a44\work\a44_evidence\p95_owner_report_2c594d42.md      9759
C:\dgps4-a44\work\a44_evidence\payload_audit_stdout.txt          5157
C:\dgps4-a44\work\a44_evidence\pkgtool_version.txt               83
C:\dgps4-a44\work\a44_evidence\placeholders.txt                  761
C:\dgps4-a44\work\a44_evidence\release_gate_exact.txt            8176
C:\dgps4-a44\work\a44_evidence\truth_gate.txt                    1073
C:\dgps4-a44\work\p95_a44_build\bin                              
C:\dgps4-a44\work\p95_a44_build\CMakeFiles                       
C:\dgps4-a44\work\p95_a44_build\lib                              
C:\dgps4-a44\work\p95_a44_build\src                              
C:\dgps4-a44\work\p95_a44_build\Testing                          
C:\dgps4-a44\work\p95_a44_build\tests                       
... [truncated 512 chars]
~~~~


## 13. ASSISTANT (seq 171, 2027-01-01T02:35:15Z)

### Reasoning

No p20 report in repo reports/tasks? Let me search where p20 is documented. There is reports/tasks/p20.md maybe not on main? `Get-ChildItem reports\tasks\p*.md`? Let me check. Also find p20 tooling: `tools/parity`, `src/vertical_slice`, etc. Search for "parity_playthrough" and "playthrough" in repo.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git grep -il \"playthrough\" -- . | Select-Object -First 50; Write-Output '---reports p*---'; Get-ChildItem reports\\tasks\\p*.md | Select-Object Name,Length | Format-Table -AutoSize"}
~~~~

Output:

~~~~
agent-kit/AGENTS.md
agent-kit/GLOBAL_AGENTS.md
agent-kit/files/memory/ACTIVE_TASK.md
agent-kit/files/memory/projects/DrunkenGoddess-PS4/status.md
agent-kit/skills/ps4-fleet/SKILL.md
analysis/gameplay/save_schema.json
board/tasks.json
docs/architecture/video.md
docs/gameplay/save_schema.md
docs/ps4/FLEET_OPERATING_MODEL.md
docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md
docs/ps4/P93_P95_BIG_TEAM_SPLIT.md
docs/ps4/real_port_plan.md
scripts/windows-rdp/quota-recovery.ps1
src/video/video_types.h
tests/runtime/av_runtime_tests.cpp
tests/runtime/service_tests.cpp
tests/video/video_tests.cpp
---reports p*---

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git fetch origin '+refs/heads/agent-2/p95:refs/remotes/origin/agent-2/p95' 2>&1 | Select-Object -Last 3; git log --oneline origin/agent-2/p95 -3; git show origin/agent-2/p95:docs/ps4/P93_P95_BIG_TEAM_SPLIT.md 2>$null | Select-String 'P93-11' | ForEach-Object { $_.Line }; git ls-tree -r --name-only origin/agent-2/p95 reports/tasks | Select-String 'p20|p95|p93|par07'", "timeout": 120000}
~~~~

Output:

~~~~
From https://github.com/aminegold2011-crypto/drunken-goddess-ps4
   2c594d42..a520f1f1  agent-2/p95 -> origin/agent-2/p95
a520f1f1 p95 owner: reconcile release_signoff prerequisites/status to p93 final v2.1 delivery and clear p29 stale doc anchors (verify_p29 PASS_WITH_PENDING)
ee2d4d54 p95 owner: merge p93 final delivery d8d0a25f (reports/tasks/p93.md, v2.1 metadata, single-file verify_p30_release + tests) into integrated candidate
2c594d42 p95 owner: refreshed final evidence bundle from candidate 4bf6eace (host 198/198, strict placeholder 0, 13 components/19 blockers, BLOCKED) + canonical PKG c1d9a22a crash-fix/boot-slice evidence

reports/tasks/p20.md
reports/tasks/p93.md
reports/tasks/p95.md


~~~~


## 14. ASSISTANT (seq 185, 2027-01-01T02:35:20Z)

### Reasoning

The candidate branch `origin/agent-2/p95` has more commits (a520f1f1) and has reports/tasks/p20.md. My branch is from origin/main, which doesn't have p20.md? Wait, earlier `Get-ChildItem reports\tasks\p*.md` printed nothing — meaning main has no p*.md reports at all! Because p-tasks are on agent branches not merged to main. So I should inspect the candidate branch content without disturbing my branch. I can use `git show origin/agent-2/p95:<path>` or check out a worktree in work\ dir. Owner said pinned candidate 2c594d42 but now p95 head is a520f1f1. Let me check p95 report and p20 report at both 2c594d42 and a520f1f1.

Let me look at reports/tasks/p20.md from origin/agent-2/p95 and the parity_playthrough doc, and p20 golden.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git show origin/agent-2/p95:reports/tasks/p20.md | Select-Object -First 150"}
~~~~

Output:

~~~~
# p20 - Host full-playthrough core flow & deterministic trace (split 1/4)

## Summary

Implemented and verified the host full-playthrough composition on branch
`agent-44/p20`: boot/title/pause/settings -> title -> menu -> bar round ->
search -> result -> save -> load, driven by the recovered port modules and the
real extracted UI layouts/localization, with recovered audio cue projection and
the recovered p73 GVAS/INI save/load stage. Two fresh runs are byte-identical:

- `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 records (730 body),
  99,102 bytes, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  final tick 2674, final screen `load`.
- `analysis/parity/p20_trace_golden.json`: 2,595 bytes, sha256
  `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76`.
- Full host test matrix `ctest --test-dir build-p20 -j 4 --output-on-failure`:
  **185/185 passed** (MinGW g++ 14.2.0, CMake 3.31.6, Ninja Release).

Helper branches merged into `agent-44/p20`: agent-31 (`56d12a7`), agent-35
(`7665a11`), agent-47 (`8f09c90`), agent-9 (`bad1fea`), plus the p86 scoring
slice `origin/agent-5/p86` @ `3249452b` (`6ff4cc7`). The docs and helper audit
tools were reconciled to the merged p86 scoring semantics and the recovered p73
save format.

## Findings

- **p20 branch state.** The owner branch started at `486a7c4` with the p20 host
  composition and earlier helper branches; `a35c702` captured the working-tree
  snapshot. Helper merges then landed in `56d12a7`, `7665a11`, `8f09c90`,
  `bad1fea`, and `6ff4cc7`. Pending helper branches `agent-22/help-p20` and
  `agent-8/help-p20` had no commits on origin (lookup unresolved) and were not
  merged; a52/a6 remained WIP claims only (no content to integrate).
- **p86 merge resolution.** Took the p86 scoring/test semantics and removed the
  synthetic `victory_coin_reward=100` hook and synthetic `classify_drink` hooks
  from `main_game_session.cpp`. Did not add p86 `SessionPolicies` members that
  do not exist in the current header (`player_glass_reselect`,
  `both_glass_selected`, `coin_flip_bartender_first`, `bust_player_decision`).
  Post-p86 `BustBartender` trace now records the recovered reward default:
  `victory_coin base=0 coins=0 resolved=true unresolved=` and `add_coin
  amount=0 coin=0->0`; the round hash is `f142f4eacaa64e57` (559 entries,
  32 ticks, 15 visited states; seed 12345 => `9e84f08d4bc2958c`). The p86
  standalone hash `9b591e95711a7b4e` differs because the merged branch also
  carries p15/p71/p20 session updates; agent-47's audit accepts
  `--session-trace-hash f142f4eacaa64e57`.
- **Result screen.** `result_bound=37`, `result_status_rows=4` (post-p86
  conformance, replacing the old pre-p86 47/6 pins); growth transition bound
  with xp 0 -> 0, level 1 -> 1, 1 tick, `finished=true`; choice dialog keys
  `SYS_05BTN_END_000`/`SYS_05BTN_TTL_000`, `use_money=false`.
- **Save/load stage uses recovered p73 serializers (supersedes clean-room
  DGRS).** The stage now writes and re-reads `save_state/GameData.sav` (GVAS
  `BCS_SaveGame`, 5,752 B, `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`),
  `save_state/SystemData.sav` (GVAS `BCS_SystemSaveGame`, 1,869 B,
  `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`), and
  `save_state/GameUserSettings.ini` (INI
  `[/Script/Bacchus.BCS_GameUserSettings]`, 464 B,
  `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`). The
  earlier clean-room DGRS `profile.sav`/`settings.sav` expectations in the
  helper audits were stale and were updated; the payload still comes from the
  host r15/r18 scenario (`LastSavedTime` pinned 0), not a live original capture.
- **Audio/video/UI provenance.** 14 `audio` records from 5 executed scripts
  using the recovered p13 cue table (`5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`,
  25,213 B, 50 scripts / 109 entries); 2 `video` records
  
... [truncated 5965 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git ls-tree -r --name-only origin/agent-2/p95 | Select-String 'parity|p20|golden|trace' | Select-Object -First 60"}
~~~~

Output:

~~~~

analysis/gameplay/p16_agent20_p89_search_trace.json
analysis/gameplay/p17_agent38_contract_golden.json
analysis/gameplay/r15_full_round_trace.txt
analysis/parity/p20_agent21_reference_flow_evidence.json
analysis/parity/p20_agent31_boot_harness_probe.json
analysis/parity/p20_agent31_edge_flows.json
analysis/parity/p20_agent31_full_run_acceptance.json
analysis/parity/p20_agent35_acceptance_audit.json
analysis/parity/p20_agent35_verification.json
analysis/parity/p20_agent47_p86_scoring_flow_evidence.json
analysis/parity/p20_agent7_trace_tool_evidence.json
analysis/parity/p20_agent9_host_integration.json
analysis/parity/p20_agent9_trace_pre_p86.jsonl
analysis/parity/p20_av_cue_table.json
analysis/parity/p20_full_playthrough.trace.jsonl
analysis/parity/p20_original_goldens.json
analysis/parity/p20_trace_golden.json
analysis/parity/p89_gate_report.json
analysis/parity/p89_live_capture_a34/agent_done.json
analysis/parity/p89_live_capture_a34/bundle_verify.json
analysis/parity/p89_live_capture_a34/env.json
analysis/parity/p89_live_capture_a34/run_config.json
analysis/parity/p89_live_capture_a34/trace.jsonl
analysis/parity/p89_live_original_capture_a34.json
analysis/parity/p89_port_replays/p89.port.p02_full_flow.replay.json
analysis/parity/p89_port_replays/p89.port.p49_boot_title.replay.json
analysis/parity/p89_port_traces/p89.port.p02_full_flow.jsonl
analysis/parity/p89_port_traces/p89.port.p49_boot_title.jsonl
analysis/parity/p89_port_vs_original.json
analysis/parity/sample_report.json
analysis/perf/p34_runs/rt_base_1280x720.trace
analysis/perf/p34_runs/rt_base_1920x1080.trace
analysis/perf/p34_runs/rt_base_640x360.trace
analysis/perf/p34_runs/rt_final_1280x720.trace
analysis/perf/p34_runs/rt_final_1920x1080.trace
analysis/perf/p34_runs/rt_final_640x360.trace
analysis/release_gate/final/parity_audit_agent4.json
analysis/release_gate/final/parity_gate_agent4.json
analysis/release_gate/final/parity_gate_agent4.txt
analysis/release_gate/parity_placeholder_evidence.json
analysis/rev/captures/golden_manifest.json
analysis/rev/captures/p49/boot_title/trace.jsonl
analysis/rev/captures/p49/late_flow/trace.jsonl
analysis/rev/captures/trace.jsonl
analysis/ui/runtime/p18_agent17_font_text_parity.json
analysis/ui/runtime/p18_agent29_parity.json
analysis/ui/runtime/p18_agent36_flow_golden.json
analysis/ui/runtime/p88_parity.json
docs/artifacts/r06_title_golden.ppm
docs/gameplay/bar_parity_p15.md
docs/parity.md
docs/parity/screenshot_diff.md
docs/parity/trace_schema.md
docs/parity_playthrough.md
docs/ui/p18_agent29_parity.md
docs/ui/p18_agent36_flow_golden.md
reports/helpers/p20-agent-1.md
reports/helpers/p20-agent-21.md
reports/helpers/p20-agent-31.md
reports/helpers/p20-agent-35.md


~~~~


## 15. ASSISTANT (seq 199, 2027-01-01T02:35:23Z)

### Reasoning

Great. So candidate branch origin/agent-2/p95 (now a520f1f1) includes p20 trace etc. I need P07-C: explain and verify GameData.sav / trace differences called out in p20 golden lines 724/728/732 against original save/trace; confirm fixed or report blocker.

Owner said: fresh candidate trace 47417b66... 733 records vs stale golden 8b579471... 732; old GameData 5752B vs fresh 4623B solely SearchState.SoulAssignments 12->3 from merged p16 placement.

Let me verify independently:
1. Build the latest candidate (origin/agent-2/p95 @ current head) or see if there's already a built tree. My work\p95_a44 is a previous checkout (maybe at 2c594d42). Need to check its commit.
2. Run dg_playthrough fresh twice, capture trace + save files, hash them.
3. Compare to committed golden files at origin/agent-2/p95 (`analysis/parity/p20_full_playthrough.trace.jsonl`, p20_trace_golden.json) and run trace tools.
4. Inspect lines 724/728/732 (or records near them) in both old golden trace and fresh trace. Determine exact diffs.
5. Inspect GameData.sav old vs fresh; parse GVAS; verify diff is solely SoulAssignments 12 -> 3. Compare with original game's save schema/evidence (BCS_SaveGame; SearchState.SoulAssignments) and original cooked data / p16 placement evidence to determine which is faithful to original.
6. Compare against original game: what does original save look like? Is there original save data in cache? Possibly original BCS_SaveGame schema in save_schema.json/b20 token evidence, and possibly p20 original capture trace / original goldens (`analysis/parity/p20_original_goldens.json`). Check "original" traces. There may be original runtime captures with save records? Let's inspect.

First let me check the current state of work\p95_a44 and work\p95_a44_build: what commit? And whether the branch candidate can be checked out in a separate worktree. Also check if there is existing build with dg_playthrough.

Let me look at p20 golden lines 724/728/732 from the candidate branch or local work\p95_a44.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\p95_a44; git rev-parse HEAD 2>&1; git status --short 2>&1 | Select-Object -First 5; Get-ChildItem analysis\\parity\\p20_full_playthrough.trace.jsonl, analysis\\parity\\p20_trace_golden.json -ErrorAction SilentlyContinue | Select-Object FullName,Length,LastWriteTime"}
~~~~

Output:

~~~~
2c594d427ecd8ce812937b0572227aa940326d69
?? final_verdict.json

FullName                                                                   Length LastWriteTime
--------                                                                   ------ -------------
C:\dgps4-a44\work\p95_a44\analysis\parity\p20_full_playthrough.trace.jsonl  99102 1/1/2027 2:02:47 AM
C:\dgps4-a44\work\p95_a44\analysis\parity\p20_trace_golden.json              2595 1/1/2027 2:02:47 AM


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git show origin/agent-2/p95:analysis/parity/p20_trace_golden.json; Write-Output '---trace lines 720-733---'; git show origin/agent-2/p95:analysis/parity/p20_full_playthrough.trace.jsonl | Select-Object -Skip 718 -First 16 | ForEach-Object { if ($_.Length -gt 500) { $_.Substring(0,500) + '...' } else { $_ } }"}
~~~~

Output:

~~~~
{
  "covered_screens": [
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load"
  ],
  "cues": {
    "audio": 14,
    "event": 557,
    "input": 39,
    "save": 8,
    "ui": 32,
    "video": 2
  },
  "header_screens": [
    "boot",
    "title",
    "menu",
    "bar_round",
    "gameplay",
    "search",
    "result",
    "save",
    "load",
    "settings",
    "pause",
    "video"
  ],
  "label": "p20.full_playthrough",
  "record_counts": {
    "audio": 14,
    "event": 557,
    "header": 1,
    "input": 39,
    "save": 8,
    "score": 4,
    "state": 74,
    "summary": 1,
    "ui": 32,
    "video": 2
  },
  "records": 732,
  "required_screens": [
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load"
  ],
  "save_load": {
    "loads": [
      {
        "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
        "size": 5752,
        "slot": "GameData"
      },
      {
        "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
        "size": 1869,
        "slot": "SystemData"
      },
      {
        "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
        "size": 464,
        "slot": "settings"
      }
    ],
    "matches": [
      {
        "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
        "size": 5752,
        "slot": "GameData"
      },
      {
        "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
        "size": 1869,
        "slot": "SystemData"
      },
      {
        "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
        "size": 464,
        "slot": "settings"
      }
    ],
    "saves": [
      {
        "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
        "size": 5752,
        "slot": "GameData"
      },
      {
        "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
        "size": 1869,
        "slot": "SystemData"
      },
      {
        "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
        "size": 464,
        "slot": "settings"
      }
    ]
  },
  "scenario": "p20.full_playthrough",
  "schema": "dg-p20-trace-golden-v1",
  "source": "port",
  "tick_rate": 60,
  "tool_version": "p20-trace-tool-v1",
  "trace_bytes": 99102,
  "trace_sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
}
---trace lines 720-733---
{"screen":"result","tag":"mounted","tick":2631,"type":"ui","visible":true,"widget":"WB_Choise"}
{"screen":"result","tag":"bound_gauge","text":"1","tick":2632,"type":"ui","widget":"CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_CurrentLevel"}
{"screen":"result","tag":"bound_gauge","text":"20","tick":2632,"type":"ui","widget":"CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel"}
{"screen":"result","tag":"bound_choice","text":"Title Screen","tick":2632,"type":"ui","widget":"CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/TextBox_Left"}
{"from":"result","phase":"replace","raw":"save_profile","screen":"save","stack_depth":1,"tick":2650,"type":"state"}
{"action":"save","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2651,"type":"save"}
{"action":"save","result":"ok","sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","size":1869,"slot":"SystemData","tick":2652,"type":"save"}
{"action":"save","result":"ok","sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","size":464,"slot":"settings","tick":2653,"type":"save"}
{"from":"save","phase":"replace","raw":"load_profile","screen":"load","stack_depth":1,"tick":2670,"type":"state"}
{"action":"load","result":"ok
... [truncated 1477 chars]
~~~~


## 16. ASSISTANT (seq 213, 2027-01-01T02:35:29Z)

### Reasoning

So the stale golden trace in `origin/agent-2/p95` is 732 records with old GameData 5752 B / 7a3a1ba2. The owner says fresh candidate trace is 47417b66 with 733 records, GameData 4623 B. Let me verify by building and running the fresh candidate.

First let me check whether origin/agent-2/p95 @ a520f1f1 exists and what's new compared to 2c594d42. Also check `git log origin/agent-2/p95` recent. Then set up a worktree at a520f1f1 in work\par07_a44_candidate (detached), build, and run dg_playthrough. Need to know build toolchain available. Earlier build at work\p95_a44_build (at 2c594d42) exists. Let me examine CMake presets/how to build. Also check the candidate branch's own reports/tasks/p95.md and par07 mentions.

Let me first see the pinned candidate head and what changed from 2c594d42 to a520f1f1.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git log --oneline 2c594d42..origin/agent-2/p95; Write-Output '---diffstat---'; git diff --stat 2c594d42 origin/agent-2/p95 | Select-Object -Last 30; Write-Output '---tools---'; Get-Command cmake,ninja,g++,cl,python -ErrorAction SilentlyContinue | Select-Object Name,Source | Format-Table -AutoSize; Get-ChildItem C:\\dgps4-a44\\work\\p95_a44_build\\bin -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize"}
~~~~

Output:

~~~~
a520f1f1 p95 owner: reconcile release_signoff prerequisites/status to p93 final v2.1 delivery and clear p29 stale doc anchors (verify_p29 PASS_WITH_PENDING)
ee2d4d54 p95 owner: merge p93 final delivery d8d0a25f (reports/tasks/p93.md, v2.1 metadata, single-file verify_p30_release + tests) into integrated candidate
d8d0a25f p93 report: document stale repo default manifest gap, successor candidates, rebuild provenance
35e15dee p93 final v2.1 single-file artifact: c1d9a22a, ELF a1b86d9f, 321 extras, uniform720, p30 single-file PASS 160/160, live 64/64, final evidence/report
---diffstat---
 .../p93/agent59/a59_a30_copy_verify_fast.json      |  128 +
 .../evidence/p93/agent59/a59_elf_token_scan.json   |   77 +
 .../evidence/p93/agent59/a59_freshdl_official.json |  727 ++
 .../p93/agent59/a59_local_extract_verify.json      |   60 +
 reports/evidence/p93/audit_elf.json                |  120 -
 reports/evidence/p93/audit_source_elfsrc.json      |  215 -
 reports/evidence/p93/build_final_candidate.sh      |   36 -
 reports/evidence/p93/final_delivery.json           |   52 +
 reports/evidence/p93/final_elf_build_info.json     |   80 -
 reports/evidence/p93/input_driven_entry_patch.diff |  807 ---
 .../p93/live_release_verification_v21.json         |  468 ++
 reports/evidence/p93/p91_verify_elf.json           |   78 -
 .../evidence/p93/release_metadata/SHA256SUMS.txt   |   15 +-
 .../evidence/p93/release_metadata/build-info.txt   |   87 +-
 .../release_metadata/full-package.pkg-build.txt    |   71 -
 .../p93/release_metadata/package-report.json       | 7041 ++++++++++++++++++++
 .../p93/release_metadata/release-manifest.json     |   79 +-
 reports/evidence/p93/release_metadata/reproduce.sh |  364 +-
 .../evidence/p93/tools/apply_input_flow_patch.py   |  238 -
 reports/evidence/p93/tools/make_expectation_v21.py |  116 -
 .../evidence/p93/tools/make_release_body_v21.py    |  127 -
 .../p93/tools/make_release_stage_single.py         |  109 +
 reports/evidence/p93/tools/run_final_package.sh    |   19 -
 .../p93/verify_p30_release_v21_artifact.json       |  426 +-
 reports/tasks/p93.md                               |  278 +
 scripts/ps4/ci/build-ps4-full-package.sh           |   35 +-
 scripts/ps4/ci/write_reproduce.py                  |    9 +
 tests/ps4/test_p30_release_verifier.py             |  139 +
 tools/ps4/release_gate/verify_p30_release.py       |  414 +-
 41 files changed, 13604 insertions(+), 2285 deletions(-)
---tools---

Name       Source
----       ------
cmake.exe  C:\Program Files\CMake\bin\cmake.exe
ninja.exe  C:\ProgramData\Chocolatey\bin\ninja.exe
g++.exe    C:\mingw64\bin\g++.exe
python.exe C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe


Name                                              Length
----                                              ------
asset_registry_tests.exe                          626210
dg_audio_cue_tests.exe                            708820
dg_audio_service_tests.exe                       1302734
dg_audio_tests.exe                                263411
dg_avsync_tests.exe                               979422
dg_bar_rules_tests.exe                           1476912
dg_bar_runtime_tests.exe                         1211137
dg_boot_harness_cli.exe                          3469684
dg_boot_harness_tests.exe                        3611543
dg_boot_sequence_tests.exe                        690979
dg_boot_slice_cli.exe                            2819645
dg_boot_slice_tests.exe                          2985307
dg_core_state_tests.exe                           443132
dg_device_markers_tests.exe                      1334143
dg_event_bcs_state_tests.exe                      353735
dg_event_runtime_tests.exe                       4770931
dg_eventscript_harness.exe                       2604196
dg_fam_integration_tests.exe                     1739272
dg_fam_runtime_tests.exe                         1564673
dg_game_menu_flow_tests.exe             
... [truncated 5820 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git show origin/agent-2/p95:reports/tasks/p95.md | Select-Object -First 100"}
~~~~

Output:

~~~~
# p95 — Final release-gate rerun & truthful signoff refresh

## Summary

Owner: agent-2, branch `agent-2/p95`. This task re-runs the wave-5 final
release gate on an integrated candidate tree, verifies the 15 p85 blockers
against real outputs, refreshes the release sign-off status, and confirms the
root cause and fix status of the user-reported PS4 crash on the interim
TEST-ONLY package `https://gofile.io/d/izfkEH6A`
(`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`).

Truthful verdict: **BLOCKED (NOT RELEASE_READY)**. The refreshed evidence bundle
and final gate verdict are in `analysis/release_gate/final/` and
`analysis/release_gate/final_verdict.json`; **0/12 physical PS4 console gates
PASS** (12 PENDING, no console hardware exists in the fleet), so no hardware
sign-off is claimed. Exact refreshed per-component statuses, blocker list,
commands and exit codes are recorded below in this report after the refresh
run.

## Findings

### Candidate integration and data/test refresh

- Merged p87 (`385fbe40`) and adopted P95-30 cross-review (`110606d3`).
- Regenerated `data/gameplay/*.json` + `data/gameplay/index.json` +
  `analysis/gameplay/gameplay_fragment.json` from the current sources
  (`analysis/gameplay/extracted/index.json` sha256
  `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`,
  `analysis/gameplay/data_assets.json` sha256
  `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`,
  1,280,887 B). `compile_gameplay_data.py --check` exits 0 (25 datasets,
  index sha `ce1c8587...`, fragment sha `75ca8457...`); content is unchanged
  apart from source pin fields/diagnostics.
- Updated the pinned tests to the refreshed deterministic hashes:
  `tests/assets/test_compile_gameplay_data.py` (22/22 OK) and
  `tests/test_bar_runtime.cpp` (7/7 OK); clean host Release build/CTest is
  198/198 PASS in the refreshed evidence.
- `tools/gameplay/p95_agent1_original_crossreview.py` now exits 0 with
  **14 PASS / 2 WARN / 0 FAIL** (original exe 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  8/8 real-body pins, cooked data vs runtime 0 issues, data pins PASS,
  compile semantics 0 diffs). The two WARNs are real recovered-logic gaps:
  session never advances `game_level_index` / charges Fam rule-change cost,
  and `MultiplyCostCoin` is layered after native `GetRerollCost`.

### User crash root cause (interim TEST-ONLY package `6c411665...`)

Three concrete defects caused the PS4 crash error:

1. **Missing boot files** in the interim payload: `analysis/gameplay/blueprint_probe.json`
   (expected sha256 `f65d1295...`), `analysis/gameplay/extracted/event_scripts/title.json`
   (`f393fbe3...`) and `analysis/video/video_inventory.json` (`a706f8b9...`).
2. **Stale action-policy movie manifest**: interim payload carried action-policy
   `prepared_movies_manifest.json` sha256 `1df0c144...` instead of the canonical
   uniform720 manifest `370f53cf...` (292,017 B, 85/85 1280x720).
3. **Host-mangled shader path in ELF/eboot**: the interim embedded ELF
   (`be81fbd2...`) contained `C:/Program Files/Git/app0/assets/shaders` from
   MSYS path conversion, so PS4 renderer initialization receives an invalid
   on-console path. Fixed by build-time path-conversion guard (`683910ea`,
   `MSYS_NO_PATHCONV=1` / `MSYS2_ARG_CONV_EXCL`).

Canonical fixed single-file package (agreed by p93/p95 helpers):
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(md5 `2ff15c6578807a96f54cb398f18ca41a`), official link
`https://gofile.io/d/mIkbc6ge` (mirrors `shdjU7So`, `bIQhZEZ8`); embedded ELF
`a1b86d9f...` (8,561,560 B), eboot `38ff5b9e...` (6,904,240 B). The withdrawn
a50 upload `https://gofile.io/d/3riUYlij` (`14681c9e...`, 2,784,821,248 B) is
rejected bec
... [truncated 1881 chars]
~~~~


## 17. ASSISTANT (seq 227, 2027-01-01T02:35:32Z)

### Reasoning

Now I need to reproduce the fresh candidate. Candidate p95 branch head a520f1f1 includes p93 final delivery. I need to check if `dg_playthrough` fresh run at a520f1f1 gives 733 records and 4623 B GameData.

Plan:
- Create a detached worktree or separate clone of origin/agent-2/p95 @ a520f1f1 in work\par07_a44\cand (git worktree add --detach). Need to fetch the branch (already fetched). Use `git worktree add --detach C:\dgps4-a44\work\par07_a44_cand a520f1f1` from repo clone. But note `repo` is on my branch agent-44/help-par07. Worktrees add metadata to repo .git — fine, it's local. Alternatively `git archive` into directory. Worktree is easy.
- Configure and build with Ninja/MinGW at least dg_playthrough (and tests). Need to see README/CMake preset for build options. The earlier build p95_a44_build cache can tell options. Let me check CMakeCache for generator/options.
- Run dg_playthrough with repo root = candidate tree, out dir fresh, trace fresh, summary.
- Compare trace with committed golden in candidate branch.
- Parse GVAS GameData.sav both old (from committed golden? Do we have old GameData.sav bytes? Maybe in work\p95_a44 save state or generated by old build at 2c594d42) and new.
- Run diff of GVAS fields to show only SoulAssignments differ.

Also need to compare "against original": original game save schema. Check original cooked data / exe evidence for SoulAssignments semantics and p16 placement (how many spot assignments expected). Also check whether original save was ever captured. Search original cache for SaveGame/save schema dumps. Also check `analysis/gameplay/p16_agent20_p89_search_trace.json` and docs/gameplay/save_schema.md, b20 evidence, and p73 GVAS implementation (`src/save/bcs_save`).

Let me check the build cache options first and create worktree.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git worktree add --detach C:\\dgps4-a44\\work\\par07_a44_cand a520f1f1 2>&1 | Select-Object -Last 3; cd C:\\dgps4-a44\\work\\par07_a44_cand; git rev-parse HEAD; Get-Content C:\\dgps4-a44\\work\\p95_a44_build\\CMakeCache.txt | Select-String 'CMAKE_BUILD_TYPE:|CMAKE_CXX_COMPILER:|CMAKE_GENERATOR:|DG_|CMAKE_TOOLCHAIN' | Select-Object -First 25", "timeout": 180000}
~~~~

Output:

~~~~
Updating files: 100% (2844/2844)
Updating files: 100% (2844/2844), done.
HEAD is now at a520f1f1 p95 owner: reconcile release_signoff prerequisites/status to p93 final v2.1 delivery and clear p29 stale doc anchors (verify_p29 PASS_WITH_PENDING)
a520f1f10b4615923f5560f90e2937974afea171

CMAKE_BUILD_TYPE:STRING=Release
CMAKE_CXX_COMPILER:FILEPATH=C:/mingw64/bin/c++.exe
//Build dg_audio host tests
DG_AUDIO_BUILD_TESTS:BOOL=ON
DG_AUDIO_ENABLE_PS4:BOOL=OFF
DG_BUILD_TESTS:BOOL=ON
DG_CXX_STANDARD:STRING=20
DG_FFMPEG_AVCODEC_INCLUDE_DIR:PATH=DG_FFMPEG_AVCODEC_INCLUDE_DIR-NOTFOUND
DG_FFMPEG_EXTRA_LINK_LIBRARIES:STRING=
DG_FFMPEG_INCLUDE_DIR:PATH=
DG_FFMPEG_LIBRARY_DIR:PATH=
DG_FFMPEG_avcodec_LIBRARY:FILEPATH=DG_FFMPEG_avcodec_LIBRARY-NOTFOUND
DG_FFMPEG_avformat_LIBRARY:FILEPATH=DG_FFMPEG_avformat_LIBRARY-NOTFOUND
DG_FFMPEG_avutil_LIBRARY:FILEPATH=DG_FFMPEG_avutil_LIBRARY-NOTFOUND
DG_FFMPEG_swscale_LIBRARY:FILEPATH=DG_FFMPEG_swscale_LIBRARY-NOTFOUND
DG_INPUT_BUILD_PS4_SCE_PAD:BOOL=OFF
DG_OPENGNM_INCLUDE_DIR:PATH=
DG_OPENGNM_LIBRARY:FILEPATH=
DG_OPENH264_INCLUDE_DIR:PATH=
DG_OPENH264_LIBRARY:STRING=
DG_OPENORBIS_INCLUDE_DIR:PATH=
DG_PLATFORM_BUILD_TESTS:BOOL=ON
DG_PLATFORM_ENABLE_X11:BOOL=ON
DG_PLATFORM_TARGET:STRING=auto
DG_PS4_GNM_LINK_LIBRARIES:STRING=SceGnmDriver;SceVideoOut


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git ls-tree -r --name-only origin/agent-2/p95 | Select-String 'bcs_save|gvas|parity_playthrough|p73|p16.*placement|original_goldens' | Select-Object -First 40"}
~~~~

Output:

~~~~

analysis/parity/p20_original_goldens.json
docs/parity_playthrough.md
reports/tasks/p73.md
src/save/include/dg/save/bcs_save.hpp
src/save/include/dg/save/gvas.hpp
src/save/src/bcs_save.cpp
src/save/src/gvas.cpp
src/save/tests/fixtures/bcs_savegame_default.sav
src/save/tests/fixtures/bcs_savegame_file_version4.sav
src/save/tests/fixtures/bcs_savegame_future_data_version.sav
src/save/tests/fixtures/bcs_savegame_map_int_int.sav
src/save/tests/fixtures/bcs_savegame_map_name_int.sav
src/save/tests/fixtures/bcs_savegame_scalars.sav
src/save/tests/fixtures/bcs_savegame_search_state.sav
src/save/tests/fixtures/bcs_savegame_soul_array.sav
src/save/tests/fixtures/bcs_savegame_unknown_field.sav
src/save/tests/test_bcs_save.cpp
tests/gameplay/save_vectors/bcs_savegame_default.sav
tests/gameplay/save_vectors/bcs_savegame_file_version4.sav
tests/gameplay/save_vectors/bcs_savegame_future_data_version.sav
tests/gameplay/save_vectors/bcs_savegame_map_int_int.sav
tests/gameplay/save_vectors/bcs_savegame_map_name_int.sav
tests/gameplay/save_vectors/bcs_savegame_scalars.sav
tests/gameplay/save_vectors/bcs_savegame_search_state.sav
tests/gameplay/save_vectors/bcs_savegame_soul_array.sav
tests/gameplay/save_vectors/bcs_savegame_unknown_field.sav
tests/gameplay/save_vectors/p12_settings_gvas_keys.ini
tests/gameplay/save_vectors/p12_settings_gvas_nondefault.sav
tests/gameplay/test_bcs_save_codec.py
tests/gameplay/test_p16_agent2_native_placement.cpp
tests/gameplay/test_p16_owner_recovered_placement_integration.cpp
tools/gameplay/bcs_save_codec.py


~~~~


## 18. ASSISTANT (seq 241, 2027-01-01T02:35:41Z)

### Reasoning

Good. Now configure/build the candidate at a520f1f1. Let's see how long the build takes. First run cmake configure in work\par07_a44_build. Use generator Ninja, C++ Release, DG_BUILD_TESTS=ON. Let's inspect CMakeLists options quickly and the p20 build command from docs/parity_playthrough.md.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\parity_playthrough.md -TotalCount 160"}
~~~~

Output:

~~~~
# p20 - host full-playthrough flow and deterministic trace

Status: host playthrough **implemented and deterministic** (Windows host build,
MinGW g++ 14.2.0, CMake 3.31.6, Release). Console/PS4 hardware execution of the
composed flow is still **PENDING** (no console evidence in this task) and the
open visual/asset/EventScript gaps are listed in [Limitations](#limitations).

This document describes the `dg_playthrough` host composition:

```
boot -> title -> pause/settings -> title -> menu -> bar_round -> search
     -> result -> save -> load
```

It emits **one** canonical `dg-parity-trace-v1` JSONL trace (`source: "port"`,
scenario `p20.full_playthrough`) built from the recovered port modules and the
real extracted UI layouts/localization. The trace is a reference port trace,
**not an original-game capture** and **not a claim of pixel parity**.

## 1. What is composed

| Stage | Ticks | Recovered module / data | What runs | Trace records |
| --- | --- | --- | --- | --- |
| boot / title / pause / settings | 0-2549 | `dg_boot_harness` (`replay_boot_flow` scenario, `data/config/boot_harness_scenarios.json`), `Boot.umap` order per p48/p02 | notice (`boot_notice`), logo movie (`boot_logo`, asset `T_PRENDER_OP_EN`, 2433 ticks), `title_entered`, Continue -> gameplay boundary, pause push/pop, embedded settings (tab switch, master volume, close), pause resume, return to title. The scripted Quit Game tail after the final `title_entered` is omitted so the playthrough continues Title -> menu. | 108 records, ticks 0-2549 (`state` 11, `event` 42, `input` 39, `ui` 12, `save` 2, `video` 2) |
| menu | 2550-2559 | `dg_ui` `UiFlowRuntime` + `dg::ui::WidgetCatalog::load_repo` (extracted layouts `analysis/ui/layouts`), `analysis/ui/runtime/p18_flow_bindings.json`, `dg_scoring_ui::bind_difficulty_select` | Extracted `WB_DifficultySelect` mounted through scenario `difficulty_select`; recovered difficulty preview bound (27 bindings, no missing paths); Normal card selected and confirmed. | 12 records, ticks 2550-2559 (`state` 1, `event` 1 `difficulty_selected`, `ui` 10) |
| bar_round | 2570-2602 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`), recovered p86 scoring defaults | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 17 distinct EventScripts dispatched (57 `script`/`script_completed` pairs), recovered scoring hooks (no synthetic coin hook), growth transition and choice dialog, and the projected recovered audio cues (section 2). The r15 scenario hash is `f142f4eacaa64e57` (559 entries, 32 ticks, 15 visited states); `victory_coin` records `base=0 coins=0 resolved=true unresolved=` and `add_coin` records `amount=0 coin=0->0` from the recovered reward model. | 577 records, ticks 2570-2602 (`event` 502, `state` 58, `audio` 14, `score` 1, `ui` 2) |
| search | 2610-2612 | `dg_search_runtime` r18 `SearchRuntime` over the g03 default catalog, `dg_ui` scenario `search_mode` (`WB_SearchMode` over `WB_MainGame`) | `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror, `SOULS_SPECIAL_SILVER01`), `resolve_rabbit` (RabbitBarTable, +50 coins), `reduce_search_count`; 8 events, event-log digest `6851bd110e522968`, remaining search count 3, 1 soul acquired. | 13 records, ticks 2610-2612 (`event` 9, `score` 1, `state` 1, `ui` 2) |
| result | 2630-2632 | `dg_ui` scenarios `game_over` + `choice_modal` (`WB_GameOver` + `WB_Choise` over `WB_MainGame`), `dg_scoring_ui::bind_game_over`, g02 growth transition | Growth transition with the same input as the r15 GameOver state (xp 0 -> 0, level 1 -> 1, run alcohol 0, 1 tick, `finished=true`), 
... [truncated 8581 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\playthrough\\playthrough.cpp | Select-String -Pattern 'SoulAssignments|soul_assignment|soulAssignments|SearchState|search_placements' -Context 2,4 | Select-Object -First 10 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
        return fail("search profile carries clean-room-only SearchState fields "
        const dg::save::SearchState& src = profile_state.search;
        for (const dg::save::SoulAssignment& s : src.soul_assignments) {
            dst.soul_assignments.push_back(std::move(item));

~~~~


## 19. ASSISTANT (seq 255, 2027-01-01T02:35:44Z)

### Reasoning

Now configure and build candidate at a520f1f1. Use Ninja + MinGW, Release. Let me look at what build script earlier used perhaps in work\p95_a44_build\CMakeCache for exact cmake command. Let me just run cmake configure with -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON. Build target dg_playthrough and maybe dg_save_bcs_tests + full tests later (ctest 198/198 takes maybe a while). Focus on playthrough first.

Run in background since build could take several minutes. Let me start configure+build.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; cmake -S par07_a44_cand -B par07_a44_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON 2>&1 | Select-Object -Last 15", "timeout": 300000}
~~~~

Output:

~~~~
-- dg_video: FFmpeg development files not found (missing: libavcodec/avcodec.h;avformat;avcodec;swscale;avutil); the FFmpeg software decode hook is not compiled. Install FFmpeg development files or pass -DDG_FFMPEG_INCLUDE_DIR=... and -DDG_FFMPEG_LIBRARY_DIR=... to enable it, or pass -DDG_VIDEO_ENABLE_OPENH264=ON for the in-tree OpenH264 hook.
-- dg_ui: d04 renderer adapter enabled (C:/dgps4-a44/work/par07_a44_cand/src/ui/../render)
-- dg_ui: wave-5 real-asset renderer enabled (dgpack + font atlas)
-- Performing Test DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API
-- Performing Test DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API - Success
-- drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=ON
-- Configuring done (3.6s)
-- Generating done (0.7s)
CMake Warning:
  Manually-specified variables were not used by the project:

    CMAKE_C_COMPILER


-- Build files have been written to: C:/dgps4-a44/work/par07_a44_build

~~~~


## 20. ASSISTANT (seq 265, 2027-01-01T02:35:51Z)

### Reasoning

Now build dg_playthrough target first (background due to time). Let's also build dg_save_bcs_tests, dg_save_tests, dg_persistence_tests, and eventually full build + ctest. Start with `cmake --build par07_a44_build --target dg_playthrough dg_save_bcs_tests dg_save_tests dg_persistence_tests -j 8`. Run in background.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a44\\work; cmake --build par07_a44_build --target dg_playthrough dg_save_bcs_tests dg_save_tests dg_persistence_tests -j 8 2>&1 | Select-Object -Last 25", "timeout": 600000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2cf1a8e54001P4Eg7W5a15wHSe).
PID: 1352
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\7eda83fd1349e23470b8d1fb48af058862ce22fe\sh_2cf1a8e54001P4Eg7W5a15wHSe.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\architecture\\save_schema_evidence.md | Select-String -Pattern 'SoulAssignments|SearchState' -Context 2,6 | Select-Object -First 4 | ForEach-Object { $_.Line; $_.Context.PostContext }"}
~~~~

Output:

~~~~
| `SearchState` | `search` | exe `0x78e22d8`, `0x78dda30`; struct wide `0x78ddb30`/`0x78dda30` | confirmed | `StructProperty<BCS_SearchSaveState>` | object (see 3.2); default all-zero/empty | Native struct resolved by b20; see 3.2 for reflected members and discrepancies. |
| `bHasSeenFamRuleSuggest` | `bHasSeenFamRuleSuggest` | exe `0x78e11b0` | confirmed | `BoolProperty` | bool, default false | Native type resolved by b20. |
| `bHasSeenDrinkDeckHelp` | `bHasSeenDrinkDeckHelp` | exe `0x78e1248` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenFirstPlayHelp` | `bHasSeenFirstPlayHelp` | exe `0x78e12d0` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenLevelHelp` | `bHasSeenLevelHelp` | exe `0x78e1320` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenFamTrickHelp` | `bHasSeenFamTrickHelp` | exe `0x78e13b8` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasAcquiredRabbitMemo` | `bHasAcquiredRabbitMemo` | exe `0x78e1460` | confirmed | `BoolProperty` | bool, default false | as above |
#### 3.2 Embedded `SearchState` (`profile.search`)

Struct evidence: exe(w) `0x78ddb30`, exe `0x78dda30`; field cluster
`0x78dd250..0x78dd640`; b20 usmap reflection confirms
`BCS_SearchSaveState` has 12 own UPROPERTYs and nested
`BCS_SearchSavedSoulAssignment` (2) / `BCS_SearchSavedRabbitAssignment` (3).
r04's `LockDrink` and `bResetGlassLocation` are b08 cluster-derived clean-room
| `SoulAssignments` | `soulAssignments` | exe `0x78dd480` | confirmed | `ArrayProperty inner=StructProperty<BCS_SearchSavedSoulAssignment>` | array of objects (see below), max 256; default `[]` | Native container resolved by b20; nested fields see below. |
| `RabbitSpotName` | `rabbitSpotName` | exe `0x78dd4b0` | confirmed | `NameProperty` | string, printable <=64, default `""` | Native type resolved as FName by b20; clean-room string token. |
| `bRabbitFound` | `bRabbitFound` | exe `0x78dd500` | confirmed | `BoolProperty` | bool, default false | - |
| `RabbitAssignments` | `rabbitAssignments` | exe `0x78dd510` | confirmed | `ArrayProperty inner=StructProperty<BCS_SearchSavedRabbitAssignment>` | array of objects (see below), max 256; default `[]` | Native container resolved by b20; nested fields see below. |
| `bFamRoomDocumentsRead` | `bFamRoomDocumentsRead` | exe `0x78dd550` | confirmed | `BoolProperty` | bool, default false | - |
| `bBarDrinkUsed` | `bBarDrinkUsed` | exe `0x78dd640` | confirmed | `BoolProperty` | bool, default false | - |

`clearRoundIndex`, `eachRoundWinCounts`, `search.soulAssignments`,
`currentSkillItemIDs`); nine map to the 8 new `ProfileSave` v2 fields in
section 3.1 (`LevelWinCount` and `CurrentLevelWinCount` both map to
`levelWinCount`). The 22 not-required tokens are transient/getter state, runtime
caches, derived values, rule/data-asset config or a UI/settings flow flag
(`bChooseBorderlessResolution`); no schema or migration change is needed for
them. Host tests cover v2 round-trip/validation/clamping and

~~~~


## 21. ASSISTANT (seq 279, 2027-01-01T02:35:54Z)

### Reasoning

While the build runs, let me investigate the original game evidence for SoulAssignments and p16 placement. Check:
- `analysis/gameplay/p16_agent20_p89_search_trace.json` (maybe shows search placement)
- docs/gameplay/search_runtime.md
- src/gameplay/search_runtime.cpp / placement
- reports/tasks/p16*.md? Not in main. On candidate branch there may be reports/tasks/p16.md. Let's check from worktree.
- The p73 GVAS save codec and `tests/gameplay/save_vectors/*` — how were those vectors derived? Are they original or derived? Need to check test_bcs_save.cpp and p73 report.

Let me read p73 report and p16 report on candidate branch.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content reports\\tasks\\p73.md -TotalCount 120"}
~~~~

Output:

~~~~
# p73 - Host save format loader/serializer tests and fixtures

Owner: agent-51 (OWNER, task p73)
Branch: `agent-51/p73` (base `origin/main` @ `3465752bcd2e667b08ffd4f3a5f4b640377ec3fc`)
Status: delivered; host tests PASS; PS4 hardware persistence remains
console-PENDING (p27/p65 scope).

## Summary

Implemented the host persistence format layer in `src/save/` from the recovered
UE 5.8 shipping-binary format and live probe captures:

* GVAS container parser/serializer (`gvas.hpp/.cpp`): complete shipping header
  (FileVersion 3, UE4 522, UE5 1018, engine 5.8.4 CL 58902052,
  `++UE5+Release-5.8`, CustomVersionFormat 3, 83 custom versions), class FString
  + observed leading `0x00`, full tagged-property grammar (Bool/Int/UInt32/
  Int64/UInt64/Float/Double/Str/Name/Enum/DateTime/IntPoint/nested
  Struct/Array/Map, raw-preserved unknown types), `None` terminator, 4-byte
  trailer; UTF-16 FStrings remain byte-exact.
* Typed codecs (`bcs_save.hpp/.cpp`) for `BCS_SaveGame` (46 props),
  `BCS_SearchSaveState` (12) with soul/rabbit arrays, `BCS_SystemSaveGame` (2)
  and `BCS_GameUserSettings` (18), including recovered defaults, canonical
  default-omission writer, enum spellings, `SaveDataVersion > 3` and
  `FileVersion != 3` refusal, and explicit unknown-field preservation/reporting.
* Lossless `GameUserSettings.ini` document (`bcs_settings_ini.hpp/.cpp`) plus
  typed mapping for `[/Script/Bacchus.BCS_GameUserSettings]` (16 observed keys;
  two GVAS-only keys updated only if present), strict malformed-line rejection,
  comments/EOL/section preservation, unknown-key reporting.
* Path/slot builder (`bcs_paths.hpp/.cpp`) matching recovered Windows save root
  (`%LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK`), legacy
  scan root, settings path, slot names (`GameData`/`ChallengeData`/`SystemData`),
  `DG_SAVE_DIR`/`DG_CONFIG_DIR` overrides, and PS4 root
  `/data/DrunkenGoddessReflux` ready for p27/p65.
* 14 committed generation-checked fixtures (11 `.sav`, 3 `.ini`), 8 of the
  `.sav` byte-identical to original-build captures, 3 `.sav` + 3 `.ini`
  explicitly synthetic; independent pure-Python encoder/checker
  `tools/save/gen_bcs_fixtures.py`.
* 16 C++ test cases / 693 checks per variant, integrated into
  `tools/save/run_host_tests.py`; documentation
  `docs/gameplay/save_format_host.md` maps bytes to evidence.

## Findings

All exe VAs refer to
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (base `0x140000000`); evidence
dumps are in `C:\dgps4-a51\{save_tomem,save_mem_full,save_load_full,save_slot_full,load_slot_full,gvas_header,hdr_ser,mappings_save,mappings_misc,mappings_enums,savepath_disasm,savepath2_disasm}.txt`.

* **Writer/loader:** `SaveGameToMemory` VA `0x14289ad60`; loader VA
  `0x142890130` checks magic `0x53415647` at `0x142890283`;
  `SaveGameToSlot` VA `0x1428b0590`; `LoadGameFromSlot` VA `0x1428905b0`;
  header serializer VA `0x1428a2480` calls `0x1412a15c0`, `0x1412a1690`,
  `0x1412fb1f0`, `0x1413bb4c0`.
* **Header bytes (confirmed from `bcs_savegame_default.sav`, 1763 B):**
  `0x000 GVAS`; `0x004 i32=3`; `0x008 i32=522`; `0x00c i32=1018`;
  `0x010 u16=5`, `0x012 u16=8`, `0x014 u16=4`, `0x016 u32=58902052`;
  `0x01a FString "++UE5+Release-5.8"` (ends `0x030`); `0x030 i32=3`;
  `0x034 i32=83`; `0x038..0x6b4` 83 x (16-byte GUID + i32 version); `0x6b4`
  class FString (33 B for `BCS_SaveGame`, 39 B for `BCS_SystemSaveGame`);
  leading `0x00` at `0x6d5`; properties from `0x6d6`; `None` FString at
  `0x6d6..0x6de`; 4-byte zero trailer `0x6df..0x6e2`.
* **Property grammar (confirmed):** `FString name`, type tree (`FString type`,
  `i32 child_count`, recursive children), `i32 size`, `u8 tag`, payload.
  Bool: size 0, tag `0x10`/`0x00`; DateTime/IntPoint tag `0x08`; others `0x00`.
  Enum tree `EnumProperty -> [EBCS_x -> [/Script/Bacchus], ByteProperty]` value
  e.g. `EBCS_Difficulty::Hard`. Map payload starts with `removedCount=0` then
  count and
... [truncated 3339 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem reports\\tasks\\p16.md, reports\\tasks\\p73.md, reports\\tasks\\p20.md, reports\\tasks\\par07.md -ErrorAction SilentlyContinue | Select-Object Name,Length; Select-String -Path reports\\tasks\\p16.md -Pattern 'SoulAssignments|placement|placement' -Context 1,3 | Select-Object -First 8 | ForEach-Object { $_.Line; $_.Context.PostContext }"}
~~~~

Output:

~~~~

Name   Length
----   ------
p16.md  14526
p73.md  13960
p20.md  13663
entries were updated to the recovered facts, the runtime binds soul placement to
the recovered native `DrawSearchAssignments`/`BuildSearchAssignments` bridge,
and the remaining gaps are explicit blockers rather than guessed formulas.

- `fae2a920` - agent-28: `SearchRuntime` soul-placement rebind to the recovered
  native bridge (B02 closed), context mapping, `import_profile` re-generation,
  5/5 rebind tests (`6d8e4523`).
- `c59f5fa8` - agent-20: p89 original-build search trace evidence (p02/p49
- **Runtime placement (B02):** `SearchRuntime::build_soul_assignments()` now
  maps state/level/phase/drinks/acquired/seed low-32/mode byte through the
  recovered 29-byte enum map and 3/80/{8,7,3,9} defaults to
  `native_draw_search_assignments`; `import_profile` regenerates invalid saved
  `agent53_count_drinks`, `agent2_placement`, `agent39_level`,
  `owner_recovered`, `agent20_p89_search_trace`, `agent45_signed_number`).
- `python tools\gameplay\p06_search_rules_oracle.py --check` - PASS, 281 vectors
  (U01 7, U02 32, U03 2, U04 21, U05 5, U06 4, U08 24, U09 21, U10 26, U11 5,


~~~~


## 22. ASSISTANT (seq 293, 2027-01-01T02:36:25Z)

### Reasoning

Let me read p16.md section on placement, "agent2_placement" etc. Also docs/gameplay/search_runtime.md. And `analysis/gameplay/p16_agent20_p89_search_trace.json` (original-build search trace evidence). The key question: did original draw 12 soul assignments vs 3? Owner says old GameData 5752B had SearchState.SoulAssignments 12, new 4623B has 3, "solely ... from merged p16 placement". We need to verify against original behavior/evidence. Let me check that p89 original capture trace to see how many assignments original produces in the search scenario. Also, check the p73 fixtures: `bcs_savegame_search_state.sav` and `bcs_savegame_soul_array.sav` may match original captures; and understand GVAS encoding. We can parse both old and new GameData.sav with tool `tools/gameplay/bcs_save_codec.py` or a small python script using GVAS parser.

Wait: p20's save stage creates a profile from the host scenario. The SearchState.SoulAssignments is populated from... let's inspect src/playthrough/playthrough.cpp around save and search stage. Let me find "soul_assignments" in playthrough.cpp and search runtime.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\playthrough\\playthrough.cpp -Pattern 'soul_assignments|search_state|SoulAssignment|SearchState' -Context 3,6 | Select-Object -First 14 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; $_.Context.PostContext }"}
~~~~

Output:

~~~~
L1064:         return fail("search profile carries clean-room-only SearchState fields "
                    "(LockDrink/bResetGlassLocation) with no native BCS_SearchSaveState "
                    "property");
    }
    dg::save::BcsSaveGameFile profile_file;
    dg::save::BcsSaveGame& game = profile_file.game;
    game.save_data_version = dg::save::kCurrentBcsSaveDataVersion;
L1154:         const dg::save::SearchState& src = profile_state.search;
        dg::save::BcsSearchSaveState& dst = game.search_state;
        dst.in_progress = src.in_progress;
        dst.win = src.win;
        dst.player_alcohol = static_cast<std::int32_t>(std::llround(src.player_alcohol));
        dst.fam_alcohol = static_cast<std::int32_t>(std::llround(src.fam_alcohol));
        dst.remaining_search_count = src.remaining_search_count;
L1155:         dg::save::BcsSearchSaveState& dst = game.search_state;
        dst.in_progress = src.in_progress;
        dst.win = src.win;
        dst.player_alcohol = static_cast<std::int32_t>(std::llround(src.player_alcohol));
        dst.fam_alcohol = static_cast<std::int32_t>(std::llround(src.fam_alcohol));
        dst.remaining_search_count = src.remaining_search_count;
        dst.max_search_count = src.max_search_count;
L1166:         for (const dg::save::SoulAssignment& s : src.soul_assignments) {
            dg::save::BcsSearchSavedSoulAssignment item;
            item.spot_name = s.spot_id;
            item.soul_id = s.soul_id;
            dst.soul_assignments.push_back(std::move(item));
        }
        // r04 models the native bFound field as bFaceDown (documented name
L1167:             dg::save::BcsSearchSavedSoulAssignment item;
            item.spot_name = s.spot_id;
            item.soul_id = s.soul_id;
            dst.soul_assignments.push_back(std::move(item));
        }
        // r04 models the native bFound field as bFaceDown (documented name
        // mismatch in docs/architecture/save_schema_evidence.md).  In the r18
L1170:             dst.soul_assignments.push_back(std::move(item));
        }
        // r04 models the native bFound field as bFaceDown (documented name
        // mismatch in docs/architecture/save_schema_evidence.md).  In the r18
        // state the found rabbit spot (rabbit_found=true, rabbit_spot_name) is
        // the entry with bFaceDown=false, so bFound = !bFaceDown (hypothesis).
        for (const dg::save::RabbitAssignment& r : src.rabbit_assignments) {

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content reports\\tasks\\p16.md | Select-String -Pattern 'placement|SoulAssign|original|p89' -Context 1,3 | Select-Object -First 30 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
entries were updated to the recovered facts, the runtime binds soul placement to
- `fae2a920` - agent-28: `SearchRuntime` soul-placement rebind to the recovered
- `c59f5fa8` - agent-20: p89 original-build search trace evidence (p02/p49
- **Runtime placement (B02):** `SearchRuntime::build_soul_assignments()` now
- **p89 original capture evidence:** p89 goldens are UI-transition
  unrecovered); appended p89 capture evidence section (agent-20) and U02/C09
- New agent-20 artifacts: `tools/gameplay/p16_agent20_p89_search_trace.py`,
  `analysis/gameplay/p16_agent20_p89_search_trace.json` (sha256
  `tests/gameplay/test_p16_agent20_p89_search_trace.py`,
  `gameplay.p16_agent20_p89_search_trace`), `reports/helpers/p16-agent-20.md`.
  `agent53_count_drinks`, `agent2_placement`, `agent39_level`,
  `owner_recovered`, `agent20_p89_search_trace`, `agent45_signed_number`).
- `python tools\gameplay\p16_agent20_p89_search_trace.py --check` - PASS
  tests.gameplay.test_p16_agent20_p89_search_trace` - 14 tests OK (1 optional
- `python -m unittest tests.gameplay.test_p16_agent20_p89_search_trace
  script/BP; original repeat-reward behavior still needs tracing.
  agent-20 was reassigned by the board to follow-up verification after its p89

~~~~


## 23. ASSISTANT (seq 307, 2027-01-01T02:36:50Z)

### Reasoning

Let's inspect p16 placement details: `search_runtime.cpp` build_soul_assignments, test `test_p16_agent2_native_placement.cpp`, `analysis/gameplay/p16_agent20_p89_search_trace.json`, and docs/gameplay/search_runtime.md. We need to determine what the original does—whether SearchState.SoulAssignments in a saved profile reflects 12 or 3 assignments, and whether p20's fresh 3 is right or wrong.

Wait—the p20 search stage runs `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror...), `resolve_rabbit` (RabbitBarTable,+50), `reduce_search_count`. Remaining search count 3, 1 soul acquired. The old trace had 12 soul assignments. The new has 3? Let me understand.

Let me read search_runtime.cpp's build logic.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'build_soul_assignments|soul_assignments|assignments' -Context 2,8 | Select-Object -First 25 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L126:   // Recovered DrawSearchAssignments mode matrix (p06 U02): byte 0 selects the
  // Lose pool (AppearOn=Lose pass 1 only), nonzero selects the Win/normal
  // pass 1+2 pool. Idle/None state uses the normal pool. Native provenance
  // (agent-28 probe 81/81): fresh-result builds pass bIsWon as param3 through
  // ByWin 0x144e16190 (dl=1) / ByLose 0x144e15ce0 (dl=0) -> 0x144e175b0 ->
  // 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments
  // 0x144e2c080; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and
  // does not rebuild (host state has no resumed flag).
  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
L131:   // 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments
  // 0x144e2c080; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and
  // does not rebuild (host state has no resumed flag).
  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
  search_placement::apply_recovered_catalog_defaults(ctx, state.game_level);
  return ctx;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
L139: std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog,
    const search_placement::CatalogDrawContext& ctx) {
  const search_placement::PlacementResult placed =
      search_placement::place_catalog_souls(catalog, ctx);
  std::vector<dg::save::SoulAssignment> out;
  out.reserve(placed.assignments.size());
  for (const auto& assignment : placed.assignments) {
    if (out.size() >= dg::save::kMaxAssignments) break;
L145:   out.reserve(placed.assignments.size());
  for (const auto& assignment : placed.assignments) {
    if (out.size() >= dg::save::kMaxAssignments) break;
    dg::save::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
L146:   for (const auto& assignment : placed.assignments) {
    if (out.size() >= dg::save::kMaxAssignments) break;
    dg::save::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
}
L147:     if (out.size() >= dg::save::kMaxAssignments) break;
    dg::save::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
}

L156: std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  return build_soul_assignments(catalog,
                                make_recovered_draw_context(catalog, state, policy));
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
L159:   return build_soul_assignments(catalog,
                                make_recovered_draw_context(catalog, state, policy));
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
L163: std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
  }
  search::DeterministicRng rng(policy.rabbit_seed);
  shuffle_views(memos, rng);

L178:   if (policy.max_rabbit_assignments >= 0 &&
      static_cast<std::size_t>(policy.max_rabbit_assignments) < limit) {
    limit = static_cast<std::size_t>(policy.max_rabbit_assignments);
  }

  std::vector<dg::save::RabbitAssignment> out;
  for (std::size_t i = 0; i < limit; ++i) {
    dg::save::Rabbi
... [truncated 6542 chars]
~~~~


## 24. ASSISTANT (seq 317, 2027-01-01T02:37:13Z)

### Reasoning

Let me inspect the search_placement implementation (place_catalog_souls) and its evidence. Also look at analysis/gameplay/p16_agent20_p89_search_trace.json, which might give original observed count. Also the search stage in playthrough.cpp (how it saves profile). Let me view playthrough.cpp around search stage (lines ~1150-1230? Actually search stage around 600-ish?).

Let me search playthrough.cpp for "start_search_from_lose" and "export_profile" / save profile building.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\playthrough\\playthrough.cpp -Pattern 'start_search_from_lose|export_profile|write_profile|build_save_profile|save_profile\\(' -Context 4,12 | Select-Object -First 10 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L777:     const search::StartSearchOutcome search_start = search_rt.start_search_from_lose();
    if (!search_start.ok) {
        return fail("SearchRuntime::start_search_from_lose failed");
    }
    const search::InteractionOutcome interaction =
        search_rt.execute_interaction("ToiletMirror");
    if (!interaction.ok) {
        return fail("SearchRuntime::execute_interaction(ToiletMirror) failed: " +
                    interaction.error);
    }
    const search::AcquireSoulResult soul =
        search_rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    if (!soul.ok) {
L779:         return fail("SearchRuntime::start_search_from_lose failed");
    }
    const search::InteractionOutcome interaction =
        search_rt.execute_interaction("ToiletMirror");
    if (!interaction.ok) {
        return fail("SearchRuntime::execute_interaction(ToiletMirror) failed: " +
                    interaction.error);
    }
    const search::AcquireSoulResult soul =
        search_rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    if (!soul.ok) {
        return fail("SearchRuntime::collect_soul_at_spot(WallMirror, SOULS_SPECIAL_SILVER01) "
                    "failed");
L868:     const dg::save::ProfileSave search_profile = search_rt.export_profile();
    result.search_events = static_cast<int>(search_events.size());
    result.counters["search_events"] = static_cast<long long>(search_events.size());
    result.counters["search_coins"] = search_rt.state().coins;
    result.counters["search_rabbit_coin"] = rabbit.coin_awarded;
    result.notes.push_back(
        "search = r18 SearchRuntime(default_catalog): start_search_from_lose, "
        "execute_interaction(ToiletMirror), collect_soul_at_spot(WallMirror, "
        "SOULS_SPECIAL_SILVER01), resolve_rabbit(RabbitBarTable) +" +
        std::to_string(rabbit.coin_awarded) + " coins, reduce_search_count; events=" +
        std::to_string(search_events.size()) + " hash=" +
        to_hex64(search_rt.event_log_hash()));

L874:         "search = r18 SearchRuntime(default_catalog): start_search_from_lose, "
        "execute_interaction(ToiletMirror), collect_soul_at_spot(WallMirror, "
        "SOULS_SPECIAL_SILVER01), resolve_rabbit(RabbitBarTable) +" +
        std::to_string(rabbit.coin_awarded) + " coins, reduce_search_count; events=" +
        std::to_string(search_events.size()) + " hash=" +
        to_hex64(search_rt.event_log_hash()));

    // -----------------------------------------------------------------------
    // Stage 4: result -> WB_GameOver + WB_Choise (p18 game_over scenario +
    // pushed choice modal) bound by r17 bind_game_over / g02 growth transition.
    // -----------------------------------------------------------------------
    if (!flow.apply_scenario("game_over", &ui_error)) {
        return fail("apply_scenario(game_over): " + ui_error);

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem src\\gameplay -Recurse -Filter '*search*' | Select-Object FullName; Get-Content analysis\\gameplay\\p16_agent20_p89_search_trace.json -TotalCount 80"}
~~~~

Output:

~~~~

FullName
--------
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_collection_data.inc
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_collection.cpp
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_collection.h
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_native_placement.cpp
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_native_placement.h
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_runtime.cpp
C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_runtime.h
{
  "agent": 20,
  "captures": {
    "p02.full_flow": {
      "source": {
        "bytes": 27434,
        "capture_session": "p02_full_flow",
        "capture_tool": "dg_capture_interactive.py (p02)",
        "original_exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        "path": "tools/parity/goldens/originals/p02/p02.full_flow.jsonl",
        "provenance": "original-p02-capture-transcription-p20-agent1",
        "record_type_counts": {
          "event": 105,
          "header": 1,
          "input": 24,
          "screenshot": 32,
          "state": 15,
          "summary": 1
        },
        "records": 178,
        "relpath": "tools/parity/goldens/originals/p02/p02.full_flow.jsonl",
        "scenario": "p02_full_flow",
        "screens": [
          "boot",
          "title",
          "menu",
          "bar_round",
          "search",
          "result",
          "load",
          "settings",
          "pause",
          "cutscene"
        ],
        "sha256": "703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5",
        "tick_rate": 1000
      },
      "windows": [
        {
          "derived_trace": {
            "record_count": 17,
            "scenario": "p02_full_flow_search_window",
            "screens": [
              "menu",
              "search"
            ],
            "sha256": "8e305a5706f5278bb786bab0b7a34ebb23ad383495908bf82271aabd175f85f9"
          },
          "end_index": 176,
          "entry_index": 162,
          "entry_state": {
            "from": "menu",
            "phase": "replace",
            "raw": "explore_w3",
            "screen": "search",
            "tick": 3350537,
            "type": "state"
          },
          "exit_followthrough_records": [],
          "exit_state": null,
          "exit_state_index": null,
          "pre_entry_records": [
            {
              "height": 540,
              "id": "deception_click_b",
              "screen": "menu",
              "sha256": "7b8e3eb13266dc648f7966478ba82f72214cc039d31f8273c376469b32775772",
              "tick": 3286117,
              "type": "screenshot",
              "width": 960
            },
            {
              "data": {
                "button": "left",
                "screen_x": 818,
                "screen_y": 481,
                "wait_ms": 2500,
                "x": 810,
                "y": 450
              },


~~~~


## 25. ASSISTANT (seq 331, 2027-01-01T02:37:42Z)

### Reasoning

Let me look at where the playthrough save stage builds `profile_state` from search profile. Let me view lines around 840-1000 in playthrough.cpp.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\playthrough\\playthrough.cpp | Select-Object -Skip 930 -First 150"}
~~~~

Output:

~~~~
        data["level_before"] = int_field(growth.transition.battle_xp.level_before);
        data["level_after"] = int_field(growth.transition.battle_xp.level_after);
        data["ticks_executed"] = int_field(growth.transition.ticks_executed);
        data["finished"] = bool_field(growth.transition.finished);
        data["status_rows"] = int_field(growth.status_rows);
        data["bound"] = int_field(growth.bind.bound);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseResult, std::move(ev));
    }
    {
        Obj ev;
        ev["name"] = string_field("choice_dialog");
        ev["detail"] = string_field("WB_GameOver choice dialog bound onto WB_Choise");
        Obj data;
        data["left_key"] = string_field(growth.transition.choice.left_text_key);
        data["right_key"] = string_field(growth.transition.choice.right_text_key);
        data["use_money"] = bool_field(growth.transition.choice.use_money);
        data["retry_text_resolved"] =
            bool_field(growth.transition.choice.retry_text_resolved);
        data["hide_retry_button"] = bool_field(growth.transition.choice.hide_retry_button);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseResult, std::move(ev));
    }
    {
        Obj score;
        score["target"] = string_field("xp.total");
        score["value"] = int_field(growth.transition.battle_xp.total_xp_after);
        score["delta"] = int_field(growth.transition.battle_xp.xp_granted);
        score["reason"] = string_field("growth_transition");
        add("score", kBaseResult + 1, std::move(score));
    }
    {
        Obj score;
        score["target"] = string_field("player.level");
        score["value"] = int_field(growth.transition.battle_xp.level_after);
        score["delta"] = int_field(growth.transition.battle_xp.level_after -
                                   growth.transition.battle_xp.level_before);
        score["reason"] = string_field("growth_transition");
        add("score", kBaseResult + 1, std::move(score));
    }
    for (int i = 0; i < flow.stack_size(); ++i) {
        const std::string asset = flow.layer_asset(i);
        Obj ui;
        ui["screen"] = string_field("result");
        ui["widget"] = string_field(asset);
        ui["visible"] = bool_field(true);
        ui["tag"] = string_field("mounted");
        add("ui", kBaseResult + 1, std::move(ui));
    }
    {
        const char* gauge_paths[] = {
            "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_CurrentLevel",
            "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel",
        };
        for (const char* path : gauge_paths) {
            std::string text;
            if (read_text(game_over_rt, path, &text)) {
                Obj ui;
                ui["screen"] = string_field("result");
                ui["widget"] = string_field(path);
                ui["text"] = string_field(text);
                ui["tag"] = string_field("bound_gauge");
                add("ui", kBaseResult + 2, std::move(ui));
            }
        }
    }
    {
        const char* choice_paths[] = {
            "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/"
            "TextBox_Left",
            "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right/WidgetSwitcher_Text_Right/"
            "TextBox_Right",
        };
        for (const char* path : choice_paths) {
            std::string text;
            if (read_text(choice_rt, path, &text)) {
                Obj ui;
                ui["screen"] = string_field("result");
                ui["widget"] = string_field(path);
                ui["text"] = string_field(text);
                ui["tag"] = string_field("bound_choice");
                add("ui", kBaseResult + 2, std::move(ui));
            }
        }
    }
    result.counters["result_bound"] = growth.b
... [truncated 3585 chars]
~~~~


## 26. ASSISTANT (seq 341, 2027-01-01T02:38:14Z)

### Reasoning

So SearchState is saved from `search_rt.export_profile()` and `search_rt` was imported from the r15/profile (default) then search flow ran. Old build (2c594d42) likely had 12 soul assignments from SearchRuntime import/placement; new p16 placement yields 3? Let's check SearchRuntime options/catalog. Let me look at `src/gameplay/search_native_placement.cpp` and its evidence. The question for P07-C also involves original: how many SoulAssignments would original save after this scenario, and what are the actual entries? The original's DrawSearchAssignments produces assignments matching the recovered native placement; check p16 evidence (native bridge tests, original p89 trace, agent2 placement).

Let me look at search_native_placement.cpp and docs/gameplay/search_runtime.md about default count.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_native_placement.cpp -TotalCount 140; Write-Output '=====DOC====='; Select-String -Path docs\\gameplay\\search_runtime.md -Pattern 'placement|DrawSearch|assign|12|count' -Context 1,2 | Select-Object -First 30 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\" }"}
~~~~

Output:

~~~~
// Drunken Goddess Reflux PS4 port - recovered native search placement bridge.
// See search_native_placement.h for the evidence-backed field mapping.

#include "gameplay/search_native_placement.h"

#include "gameplay/p16_agent39_level_data.h"

#include <algorithm>

namespace dg::gameplay::search_placement {
namespace {

std::uint64_t fnv1a64(std::string_view text) {
  std::uint64_t hash = 1469598103934665603ULL;
  for (const char c : text) {
    hash ^= static_cast<unsigned char>(c);
    hash *= 1099511628211ULL;
  }
  return hash;
}

int find_soul_index(const search::Catalog& catalog, std::string_view soul_id) {
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    if (catalog.souls[i].soul_id == soul_id) return static_cast<int>(i);
  }
  return -1;
}

std::uint8_t find_spot_byte(const CatalogDrawContext& ctx, std::string_view spot_short) {
  for (const auto& entry : ctx.spot_by_enum) {
    if (entry.second == spot_short) return entry.first;
  }
  return 0;
}

bool is_unique(const search::SoulDef& soul) {
  return soul.category == search::SoulCategory::Unique;
}

// Runs the recovered eligibility predicate 0x144e2f600 for one native spot
// using the same context that DrawSearchAssignments supplies (p06 U04).
search::NativeEligibilityOutcome eligibility_for_spot(const NativeDrawSpot& spot,
                                                     const NativeDrawInput& input) {
  search::NativeEligibilityObject object;
  object.enabled = spot.enabled;
  object.category = spot.category;
  object.min_level = spot.min_level;
  object.stage_list = spot.stage_list;
  object.min_phase = spot.min_phase;
  object.required_soul_ids = spot.required_soul_ids;
  object.required_flag = spot.required_flag;
  object.required_tip_id = spot.required_tip_id;
  object.final_gate = spot.final_gate;
  object.grant_key_items_num = spot.grant_key_items_num;
  object.challenge_gate = spot.challenge_gate;
  object.required_unlocked_special_drink_count =
      spot.required_unlocked_special_drink_count;

  search::NativeEligibilityInput elig;
  elig.level = input.level;
  elig.phase = input.phase;
  elig.final_level_flag = input.final_level_flag;
  elig.flag_satisfied = input.flag_satisfied;
  elig.acquired_value = spot.acquired_count;
  elig.required_soul_counts = input.acquired_soul_counts;
  elig.progress_present = input.progress_present;
  elig.is_challenge_mode = input.is_challenge_mode;
  elig.unlocked_drinks = input.unlocked_drinks;
  return search::native_soul_eligibility(object, elig);
}

}  // namespace

void apply_recovered_spot_map(CatalogDrawContext& ctx) {
  ctx.spot_by_enum.clear();
  for (const auto& info : search::p16_agent39::interact_point_ids()) {
    if (info.value < 0 || info.value > 255) continue;
    if (info.spot_short == nullptr) continue;
    ctx.spot_by_enum[static_cast<std::uint8_t>(info.value)] = info.spot_short;
  }
}

bool apply_recovered_level_draw_data(CatalogDrawContext& ctx,
                                     int one_based_level) {
  const auto* level =
      search::p16_agent39::find_cooked_level_draw_data(one_based_level);
  if (level == nullptr) return false;
  ctx.level_data.soul_drop_count = level->soul_drop_count;
  ctx.level_data.unique_soul_draw_rate = level->unique_soul_draw_rate;
  ctx.level_data.soul_spot_candidates = level->soul_spot_candidates;
  return true;
}

bool apply_recovered_catalog_defaults(CatalogDrawContext& ctx,
                                      int one_based_level) {
  apply_recovered_spot_map(ctx);
  return apply_recovered_level_draw_data(ctx, one_based_level);
}

std::uint64_t native_soul_id(const search::Catalog& catalog, std::string_view soul_id) {
  const int index = find_soul_index(catalog, soul_id);
  return index < 0 ? 0 : static_cast<std::uint64_t>(index) + 1;
}

std::string catalog_soul_id(const search::Catalog& catalog, std::uint64_t id) {
  if (id == 0 || id > cata
... [truncated 4623 chars]
~~~~


## 27. ASSISTANT (seq 351, 2027-01-01T02:38:18Z)

### Reasoning

The fresh candidate placement comes from recovered native DrawSearchAssignments: default state yields 3 drawn Unique assignments (SoulDropCount 3 from cooked level data). Old build's 12 was probably the old clean-room/host builder (12 = maybe all spots or fixed placeholders). Need to verify the old trace's 12 entries vs the new 3 entries from GVAS. Let's wait for build to finish, then run.

Meanwhile check the original evidence for SoulDropCount = 3 and how original's SoulAssignments looked: `analysis/gameplay/p16_agent20_p89_search_trace.json` might have observed assignment count from original build trace. Let's inspect its schema and key fields.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p16_agent20_p89_search_trace.json',encoding='utf-8'))\ndef walk(o,p=''):\n    if isinstance(o,dict):\n        for k,v in o.items():\n            if any(s in k.lower() for s in ['assign','soul','spot','placement','count']):\n                if not isinstance(v,(dict,list)): print(p+'/'+k,'=',v)\n            walk(v,p+'/'+k)\n    elif isinstance(o,list):\n        for i,v in enumerate(o[:5]): walk(v,p+f'[{i}]')\nprint(list(d.keys()))\nwalk(d)\n\" | Select-Object -First 80"}
~~~~

Output:

~~~~
['agent', 'captures', 'limitations', 'localization', 'observations', 'original_exe', 'provenance', 'role', 'schema', 'task']
/captures/p02.full_flow/windows[0]/derived_trace/record_count = 17
/captures/p02.full_flow/windows[0]/summary/event_count = 9
/captures/p02.full_flow/windows[0]/summary/input_count = 1
/captures/p02.full_flow/windows[0]/summary/record_count = 15
/captures/p02.full_flow/windows[0]/summary/screenshot_count = 4
/captures/p02.full_flow/windows[0]/summary/state_count = 1
/captures/p49.late_flow/windows[0]/derived_trace/record_count = 10
/captures/p49.late_flow/windows[0]/summary/event_count = 2
/captures/p49.late_flow/windows[0]/summary/input_count = 0
/captures/p49.late_flow/windows[0]/summary/record_count = 8
/captures/p49.late_flow/windows[0]/summary/screenshot_count = 4
/captures/p49.late_flow/windows[0]/summary/state_count = 2

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\gameplay\\search_runtime.md | Select-Object -Skip 50 -First 40"}
~~~~

Output:

~~~~
| `level_data` | cooked `BCS_GameLevelDataAsset` CDO defaults `3 / 80 / {8,7,3,9}` |

Resulting recovered placement behavior:

- Guaranteed fixed-spot souls without explicit `AppearOn` (`SOULS_SPECIAL_GOLD01`
  when level 2 + phase >= 3; `SOULS_SPECIAL_SILVER01` when level 1 + phase >= 3)
  are emitted at their fixed spot `WallMirror` only when the recovered
  eligibility predicate `0x144e2f600` accepts them; they consume no draw RNG and
  are independent of the Win/Lose mode byte.
- Native pass 1 emits `AppearOn=Lose` souls (`ICE01..03`, all fixed to
  `ToiletMirror`) when `param3 == 0` (Lose).
- Native pass 2 emits `SoulDropCount` (3) weighted Unique souls over the
  cooked level candidate bytes `{8,7,3,9}` -> real spots `PaintingLeft`,
  `PaintingRight`, `Gramophone`, `Armor` (recovered 32-bit `NativeLcg32` state
  initialized from `seed_state`; no host spot policy).
- Presentation order is recovered: guaranteed fixed assignments in catalog
  order first, then native draw records in native record order; only resolved
  assignments are returned, unmapped native records are dropped and never
  guessed. `validate_soul_assignments` accepts the recovered output (default
  state yields 3 drawn Unique assignments; `WallMirror`/`ToiletMirror` are
  empty; level 1 phase 3 Win yields `SILVER01` + 3 draws; level 2 phase 3 Win
  yields `GOLD01` + 3 draws; Lose yields `ICE01..03` at `ToiletMirror`).

`AssignmentPolicy` seeds and fallbacks:

| Item | Value |
| --- | --- |
| `soul_seed` | `0x5245475231380001` (native `DrawSearchAssignments` LCG state, low 32 bits) |
| `rabbit_seed` | `0x5242425431380001` (host fallback rabbit builder only) |
| `draw_seed` | `0x4452415731380001` (legacy host `draw_souls()` diagnostic only; reset on import; no runtime flow calls `draw_souls()`) |
| Rabbits (explicit host builder) | 8 rabbit spots in catalog order, `Memo*` tips shuffled with `NativeLcg32` without replacement, fresh `face_down = true` (= native `bFound = false`); native rabbit assignment/layout generation is not recovered (p06 U05 recovers reward/memo gating + `RabbitHasMemo` lookup 0x144d92640 -> 0x144e1a340, not the placement generator) |

These fixed seeds give replayable layout sequences. Native
`BuildSearchAssignments` (`0x144e2a3f0`) seeds its LCG pair from one CRT
`rand()` result. C09 process seeding is recovered in `native_seed_init`
(`0x1444679b0`): default mode is `srand(low32(QPC1))` with float-stream state
`low32(QPC2)`, and the deterministic/FixedSeed branch is statically proven
`srand(0)` / state `0` (`r15d` must-zero). Exact process-wide CRT `rand()`
call order and whether packaged config enables the fixed branch remain
residual, so the runtime passes `soul_seed` directly as the native LCG state

~~~~


## 28. ASSISTANT (seq 365, 2027-01-01T02:38:22Z)

### Reasoning

Good. Original: SoulDropCount 3 from cooked level data. That's an original data-driven count. Now wait for build. Let me check background build status; maybe I can read its output file but shouldn't poll repeatedly. Let me do other useful work: parse the old GameData.sav from the committed trace? We don't have the bytes, but maybe `work\p95_a44` or the build at 2c594d42 generated save_state. Let's look for GameData.sav in work dirs and C:\dgps4-a44. Also the p93 candidate package has extracted /app0 but not saves.

Let me search for GameData.sav across work dirs.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\dgps4-a44\\work -Recurse -Filter GameData.sav -ErrorAction SilentlyContinue | Select-Object FullName,Length,LastWriteTime | Format-Table -AutoSize; Get-ChildItem C:\\dgps4-a44 -Recurse -Filter GameData.sav -ErrorAction SilentlyContinue | Select-Object FullName,Length,LastWriteTime | Format-Table -AutoSize | Select-Object -First 20", "timeout": 180000}
~~~~

Output:

~~~~

FullName                                                                          Length LastWriteTime
--------                                                                          ------ -------------
C:\dgps4-a44\work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav   4623 1/1/2027 2:13:38 AM


FullName                                                                          Length LastWriteTime
--------                                                                          ------ -------------
C:\dgps4-a44\work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav   4623 1/1/2027 2:13:38 AM


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tools\\gameplay\\bcs_save_codec.py -TotalCount 50; Write-Output '---'; Select-String -Path tools\\gameplay\\bcs_save_codec.py -Pattern '^def |^class ' | Select-Object -First 40 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
#!/usr/bin/env python3
"""Reference Python codec for the recovered Drunken Goddess Reflux save format.

Task p12 (agent-52).  Independent implementation of the UE 5.8 ``GVAS``
save stream emitted by ``SaveGameToMemory``/``SaveGameToSlot`` in the shipping
executable (image base 0x140000000):

  * GVAS header: magic ``GVAS``, FileVersion 3, UE4/UE5 versions, FEngineVersion,
    custom-version format 3 + custom version table, save class name FString.
  * One leading byte after the class name, tagged property list, ``None``
    terminator, four-byte trailer (all observed verbatim; semantics of the
    leading byte / trailer are not decoded and are preserved by this codec).
  * Tagged property grammar: FString name, type tree (FString type name, i32
    child count, recursive children), i32 payload size, u8 tag, payload.
  * Typed BCS schemas recovered from reflected property names/types and
    original-build captures: BCS_SaveGame (46 properties, nested
    BCS_SearchSaveState 12 properties + array-of-struct element schemas),
    BCS_SystemSaveGame (2 properties), BCS_GameUserSettings (18 properties).
  * Lossless ``GameUserSettings.ini`` document model + typed BCS section.
  * Save path / slot helpers for the Windows layout recovered from the exe.

Confidence labels used in the companion docs: this module implements what is
confirmed by original-build bytes and exe disassembly, plus explicitly labelled
host policy where the port is stricter than the original loader.

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import posixpath
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

ERROR_CODES = (
    "INVALID_ENVELOPE",
    "UNSUPPORTED_VERSION",
    "PARSE_ERROR",
---
class CodecError(Exception):
def _parse_error(msg: str) -> CodecError:
def _validation(msg: str) -> CodecError:
def _mismatch(msg: str) -> CodecError:
class FString:
def encode_fstring(text: str) -> bytes:
def parse_fstring_at(data: bytes, pos: int, what: str = "FString") -> tuple[FString, int]:
class LoadPolicy:
class GvasHeader:
class TypeNode:
class GvasProperty:
class GvasDocument:
class _Reader:
def parse_header(r: _Reader, policy: LoadPolicy) -> GvasHeader:
def serialize_header(header: GvasHeader) -> bytes:
def parse_type_node(r: _Reader, depth: int = 0) -> TypeNode:
def encode_type_node(node: TypeNode) -> bytes:
def parse_property_list(r: _Reader) -> list[GvasProperty]:
def encode_property(prop: GvasProperty) -> bytes:
def parse_gvas(data: bytes, policy: LoadPolicy = DEFAULT_POLICY) -> GvasDocument:
def serialize_gvas(doc: GvasDocument) -> bytes:
def default_header(class_name: str = CLASS_SAVEGAME) -> GvasHeader:
def desc_enum(name: str) -> tuple:
def desc_struct(name: str) -> tuple:
def desc_array(elem: tuple) -> tuple:
def desc_sig(desc: tuple) -> tuple:
def desc_tree_sig(desc: tuple) -> tuple:
def _fixed_elem_size(desc: tuple) -> int | None:
class StructValue:
class StructSchema:
def _schema(name: str, fields: list[tuple[str, tuple, Any]], class_name: str | None = None) -> StructSchema:
def default_for_desc(desc: tuple) -> Any:
def default_struct_value(schema_name: str) -> StructValue:
def _patch_struct_defaults() -> None:
def clone_default(value: Any) -> Any:
def _check_int(value: Any, lo: int, hi: int, what: str) -> int:
def _check_enum(enum_name: str, member: Any, what: str) -> str:
def encode_value(desc: tuple, value: Any, where: str) -> tuple[int, bytes]:
def _encode_untagged_scalar(desc: tuple, value: Any, where: str) -> bytes:
def encode_array_element(elem_desc: tuple, value: Any, where: str) -> bytes:

~~~~


## 29. ASSISTANT (seq 379, 2027-01-01T02:38:29Z)

### Reasoning

Interesting! `work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav` is 4623 B and created 2:13 AM — that's from the earlier 2c594d42 build? Wait p95_a44_build was at 2c594d42; that test run produced 4623 B? But owner said old GameData 5752B vs fresh 4623B. Hmm, the build at 2c594d42 might already include p16 merged and the committed golden is older (from p20 branch). Actually the working tree work\p95_a44 is 2c594d42 (detached) with untracked final_verdict.json only. It was built from 2c594d42. cli_out created 2:13 AM (during earlier session). It may be from ctest at 2c594d42, yielding 4623B. So the committed golden 5752B is stale on that branch even at 2c594d42; the owner says fresh candidate trace 47417b66... 733 records. Hmm, 733 vs 732 — fresh has one more record maybe because saved sha changes and size? Or something else. Need to run ourselves.

Let me check background build status now (read output file once).

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content \"C:\\Users\\RDP\\.local\\share\\opencode\\shell\\7eda83fd1349e23470b8d1fb48af058862ce22fe\\sh_2cf1a8e54001P4Eg7W5a15wHSe.out\" -Tail 8 -ErrorAction SilentlyContinue; Test-Path C:\\dgps4-a44\\work\\par07_a44_build\\bin\\dg_playthrough.exe"}
~~~~

Output:

~~~~
[204/212] Linking CXX static library lib\libdg_boot_harness.a
[205/212] Linking CXX static library lib\libdg_playthrough_core.a
[206/212] Linking CXX executable bin\dg_save_bcs_tests.exe
[207/212] Linking CXX executable bin\dg_playthrough.exe
[208/212] Building CXX object src/save/CMakeFiles/dg_save_tests.dir/tests/test_save.cpp.obj
[209/212] Linking CXX executable bin\dg_save_tests.exe
[210/212] Building CXX object tests/persistence/CMakeFiles/dg_persistence_tests.dir/test_persistence.cpp.obj
[211/212] Linking CXX executable bin\dg_persistence_tests.exe
True

~~~~


## 30. SYNTHETIC (seq 390, 2027-01-01T02:38:32Z)

<background-result kind="shell" id="sh_2cf1a8e54001P4Eg7W5a15wHSe" state="completed" command="cd C:\dgps4-a44\work; cmake --build par07_a44_build --target dg_playthrough dg_save_bcs_tests dg_save_tests dg_persistence_tests -j 8 2>&1 | Select-Object -Last 25">
[187/212] Building CXX object src/gameplay/CMakeFiles/dg_gameplay_session.dir/p16_agent37_fam_session.cpp.obj
[188/212] Building CXX object src/gameplay/CMakeFiles/dg_search_runtime.dir/search_runtime.cpp.obj
[189/212] Building CXX object src/scoring_ui/CMakeFiles/dg_scoring_ui.dir/recovered_result_composition.cpp.obj
[190/212] Building CXX object src/bootslice/CMakeFiles/dg_boot_slice.dir/boot_slice.cpp.obj
[191/212] Linking CXX static library lib\libdg_settings_ui.a
[192/212] Building CXX object src/scoring_ui/CMakeFiles/dg_scoring_ui.dir/scoring_ui.cpp.obj
[193/212] Building CXX object src/boot_harness/CMakeFiles/dg_boot_harness.dir/trace_json.cpp.obj
[194/212] Building CXX object src/gameplay/CMakeFiles/dg_gameplay_session.dir/main_game_session.cpp.obj
[195/212] Linking CXX static library lib\libdg_search_runtime.a
[196/212] Linking CXX static library lib\libdg_boot_slice.a
[197/212] Building CXX object src/boot_harness/CMakeFiles/dg_boot_harness.dir/scenarios.cpp.obj
[198/212] Linking CXX static library lib\libdg_scoring_ui.a
[199/212] Building CXX object src/playthrough/CMakeFiles/dg_playthrough.dir/playthrough_main.cpp.obj
[200/212] Linking CXX static library lib\libdg_gameplay_session.a
[201/212] Building CXX object src/save/CMakeFiles/dg_save_bcs_tests.dir/tests/test_bcs_save.cpp.obj
[202/212] Building CXX object src/playthrough/CMakeFiles/dg_playthrough_core.dir/playthrough.cpp.obj
[203/212] Building CXX object src/boot_harness/CMakeFiles/dg_boot_harness.dir/boot_harness.cpp.obj
[204/212] Linking CXX static library lib\libdg_boot_harness.a
[205/212] Linking CXX static library lib\libdg_playthrough_core.a
[206/212] Linking CXX executable bin\dg_save_bcs_tests.exe
[207/212] Linking CXX executable bin\dg_playthrough.exe
[208/212] Building CXX object src/save/CMakeFiles/dg_save_tests.dir/tests/test_save.cpp.obj
[209/212] Linking CXX executable bin\dg_save_tests.exe
[210/212] Building CXX object tests/persistence/CMakeFiles/dg_persistence_tests.dir/test_persistence.cpp.obj
[211/212] Linking CXX executable bin\dg_persistence_tests.exe

</background-result>


## 31. ASSISTANT (seq 391, 2027-01-01T02:38:32Z)

### Reasoning

Build done. Now run fresh dg_playthrough twice in separate out dirs in work\par07_a44_run1/run2. Check help/args of dg_playthrough. Earlier p20 used:
`build-p20\bin\dg_playthrough.exe --repo-root repo --out <dir> --trace <file> --summary <file>`
Let me check `--help` maybe. Run once with default seed.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; .\\par07_a44_build\\bin\\dg_playthrough.exe --help 2>&1 | Select-Object -First 25"}
~~~~

Output:

~~~~
usage: dg_playthrough [--repo-root DIR] [--out DIR] [--save-dir DIR]
                     [--trace FILE] [--summary FILE] [--seed N]
                     [--no-reset-save] [--help]

~~~~


## 32. ASSISTANT (seq 401, 2027-01-01T02:38:35Z)

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Remove-Item -Recurse -Force par07_a44_run1, par07_a44_run2 -ErrorAction SilentlyContinue; .\\par07_a44_build\\bin\\dg_playthrough.exe --repo-root par07_a44_cand --out par07_a44_run1 --trace par07_a44_run1\\trace.jsonl --summary par07_a44_run1\\summary.json 2>&1; Write-Output \"exit=$LASTEXITCODE\"; .\\par07_a44_build\\bin\\dg_playthrough.exe --repo-root par07_a44_cand --out par07_a44_run2 --trace par07_a44_run2\\trace.jsonl --summary par07_a44_run2\\summary.json 2>&1; Write-Output \"exit=$LASTEXITCODE\"; Get-ChildItem par07_a44_run1 -Recurse -File | Select-Object FullName,Length | Format-Table -AutoSize | Out-String -Width 200; Get-FileHash par07_a44_run1\\trace.jsonl,par07_a44_run2\\trace.jsonl,par07_a44_run1\\save_state\\* -Algorithm SHA256 | Select-Object @{n='File';e={$_.Path.Replace('C:\\dgps4-a44\\work\\','')}},Hash | Format-Table -AutoSize | Out-String -Width 250", "timeout": 120000}
~~~~

Output:

~~~~
ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 trace=par07_a44_run1\trace.jsonl
exit=0
ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 trace=par07_a44_run2\trace.jsonl
exit=0

FullName                                                         Length
--------                                                         ------
C:\dgps4-a44\work\par07_a44_run1\summary.json                      2189
C:\dgps4-a44\work\par07_a44_run1\trace.jsonl                      99258
C:\dgps4-a44\work\par07_a44_run1\save_state\GameData.sav           4623
C:\dgps4-a44\work\par07_a44_run1\save_state\GameUserSettings.ini    464
C:\dgps4-a44\work\par07_a44_run1\save_state\SystemData.sav         1869



File                                           Hash
----                                           ----
par07_a44_run1\trace.jsonl                     47417B66E81E5F3919DBF66A590BB8138D8CE5B51328AD385EFA5E3506C40F58
par07_a44_run2\trace.jsonl                     47417B66E81E5F3919DBF66A590BB8138D8CE5B51328AD385EFA5E3506C40F58
par07_a44_run1\save_state\GameData.sav         7D65AA3294A208B114342350C57565373368253FCD4CDF74525B248445E5D851
par07_a44_run1\save_state\GameUserSettings.ini E57B3C0A171A7EB0D530E9EF333AB75C9FA200094EC1001C7CA586DB60088F83
par07_a44_run1\save_state\SystemData.sav       D007C2B837D04C2766C3F941FE713940939FD2419B59345C7B4044AD15C05071



~~~~


## 33. ASSISTANT (seq 409, 2027-01-01T02:38:39Z)

### Reasoning

Fresh candidate at a520f1f1: trace 733 records, 99258 B, sha 47417b66..., GameData.sav 4623 B sha 7d65aa32..., SystemData 1869 sha d007c2b8..., settings 464 sha e57b3c0a... . Deterministic across runs.

Now compare fresh trace vs committed golden trace from candidate branch (analysis/parity/p20_full_playthrough.trace.jsonl, 732 records, sha 8b579471). Let's diff line by line and identify differences, especially lines 724, 728, 732 (1-based). Also check the committed trace line numbers. Let's diff.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; $old = Get-Content par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl; $new = Get-Content par07_a44_run1\\trace.jsonl; Write-Output \"old_lines=$($old.Count) new_lines=$($new.Count)\"; Write-Output '---line-by-line diff (first 40 differing indices)---'; $n=[Math]::Max($old.Count,$new.Count); $d=0; for($i=0;$i -lt $n;$i++){ $a=$old[$i]; $b=$new[$i]; if($a -ne $b){ $d++; if($d -le 12){ Write-Output \"LINE $($i+1):\"; Write-Output \"  OLD: $($a.Substring(0,[Math]::Min(420,$a.Length)))\"; Write-Output \"  NEW: $($b.Substring(0,[Math]::Min(420,$b.Length)))\" } } }; Write-Output \"diff_count=$d\""}
~~~~

Output:

~~~~
old_lines=732 new_lines=733
---line-by-line diff (first 40 differing indices)---
LINE 1:
  OLD: {"capture_tool":"dg_playthrough (p20 host composition)","description":"Deterministic host full playthrough (boot -> title -> pause/settings -> menu -> bar_round -> search -> result -> save -> load) composed from the recovered port modules and the real extracted UI layouts/localization, with real audio cue records projected from the recovered p13 EventScript cue table. The p75 harness exit tail after the final title_e
  NEW: {"capture_tool":"dg_playthrough (p20 host composition)","description":"Deterministic host full playthrough (boot -> title -> pause/settings -> menu -> bar_round -> search -> result -> save -> load) composed from the recovered port modules and the real extracted UI layouts/localization, with real audio cue records projected from the recovered p13 EventScript cue table. The p75 harness exit tail after the final title_e
LINE 140:
  OLD: {"data":{"seq":10,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
  NEW: {"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}
LINE 141:
  OLD: {"data":{"seq":11,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
  NEW: {"data":{"seq":11,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
LINE 142:
  OLD: {"data":{"seq":12,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
  NEW: {"data":{"seq":12,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
LINE 143:
  OLD: {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start","name":"script_completed","tick":2571,"type":"event"}
  NEW: {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
LINE 144:
  OLD: {"data":{"seq":14,"state":"Start"},"detail":"to=PlayDrinkToBoard T01","name":"transition","tick":2571,"type":"event"}
  NEW: {"data":{"seq":14,"state":"Start"},"detail":"CS_Battle_Start","name":"script_completed","tick":2571,"type":"event"}
LINE 145:
  OLD: {"phase":"enter","raw":"PlayDrinkToBoard","screen":"bar_round","tick":2571,"type":"state"}
  NEW: {"data":{"seq":15,"state":"Start"},"detail":"to=PlayDrinkToBoard T01","name":"transition","tick":2571,"type":"event"}
LINE 146:
  OLD: {"data":{"seq":16,"state":"PlayDrinkToBoard"},"detail":"Bacchus.MainGame.State.PlayDrinkToBoard","name":"tag","tick":2571,"type":"event"}
  NEW: {"phase":"enter","raw":"PlayDrinkToBoard","screen":"bar_round","tick":2571,"type":"state"}
LINE 147:
  OLD: {"data":{"seq":17,"state":"PlayDrinkToBoard"},"detail":"RerollCost=10","name":"variable","tick":2571,"type":"event"}
  NEW: {"data":{"seq":17,"state":"PlayDrinkToBoard"},"detail":"Bacchus.MainGame.State.PlayDrinkToBoard","name":"tag","tick":2571,"type":"event"}
LINE 148:
  OLD: {"data":{"seq":18,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select sync","name":"script","tick":2571,"type":"event"}
  NEW: {"data":{"seq":18,"state":"PlayDrinkToBoard"},"detail":"RerollCost=10","name":"variable","tick":2571,"type":"event"}
LINE 149:
  OLD: {"data":{"seq":19,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select","name":"script_completed","tick":2571,"type":"event"}
  NEW: {"data":{"seq":19,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select sync","name":"script","tick":2571,"type":"event"}
LINE 150:
  OLD: {"data":{"seq":20,"state":"PlayDrinkToBoard"},"detail":"bottle_select Accept=Menu.Confirm Cancel=Menu.Cancel Reroll=Reroll","name":"wait","tick":2571,"type":"event"}
  NEW: {"data":{"seq":20,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select","name":"script_completed","tick":2571,"type":"event"}
diff_c
... [truncated 10 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Get-Content par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl | Select-Object -Index 723,727,731 | ForEach-Object { $_ }; Write-Output '=== NEW 724,728,732,733 ==='; Get-Content par07_a44_run1\\trace.jsonl | Select-Object -Index 723,727,731,732 | ForEach-Object { $_ }"}
~~~~

Output:

~~~~
{"action":"save","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2651,"type":"save"}
{"action":"load","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2671,"type":"save"}
{"counters":{"audio_cue_bgm":5,"audio_cue_one_shot":9,"audio_cue_records":14,"audio_cue_scripts":5,"av_cue_table_sha256":"5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052","body_records":730,"boot_harness_records":108,"boot_harness_ticks":2550,"final_tick":2674,"menu_bound":27,"records":732,"result_bound":37,"result_status_rows":4,"save_profile_bytes":5752,"save_profile_sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","save_settings_bytes":464,"save_settings_sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","save_system_bytes":1869,"save_system_sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","script_dispatches":57,"search_coins":50,"search_events":8,"search_log_hash":"6851bd110e522968","search_log_hash_low32":240265576,"search_rabbit_coin":50,"session_entries":559,"session_score_records":1,"session_states":15,"session_ticks":32,"session_trace_hash":"f142f4eacaa64e57"},"final_screen":"load","result":"ok","tick":2674,"type":"summary"}
=== NEW 724,728,732,733 ===
{"from":"result","phase":"replace","raw":"save_profile","screen":"save","stack_depth":1,"tick":2650,"type":"state"}
{"from":"save","phase":"replace","raw":"load_profile","screen":"load","stack_depth":1,"tick":2670,"type":"state"}
{"data":{"acquired_souls":1,"coins":50,"culture_name":"en-US","format":"GVAS+INI","game_level":1,"has_acquired_rabbit_memo":false,"player_level":1,"profile_equal":true,"save_data_version":3,"settings_equal":true,"sound_volume_master":100,"system_equal":true,"unlocked_drinks":2},"detail":"p73 recovered GVAS BCS_SaveGame (GameData.sav), BCS_SystemSaveGame (SystemData.sav) and GameUserSettings.ini save then re-read/parsed load; decoded values and file digests match","name":"save_load_verified","tick":2674,"type":"event"}
{"counters":{"audio_cue_bgm":5,"audio_cue_one_shot":9,"audio_cue_records":14,"audio_cue_scripts":5,"av_cue_table_sha256":"5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052","body_records":731,"boot_harness_records":108,"boot_harness_ticks":2550,"final_tick":2674,"menu_bound":27,"records":733,"result_bound":37,"result_status_rows":4,"save_profile_bytes":4623,"save_profile_sha256":"7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851","save_settings_bytes":464,"save_settings_sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","save_system_bytes":1869,"save_system_sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","script_dispatches":57,"search_coins":50,"search_events":8,"search_log_hash":"6851bd110e522968","search_log_hash_low32":240265576,"search_rabbit_coin":50,"session_entries":560,"session_score_records":1,"session_states":15,"session_ticks":32,"session_trace_hash":"be9a6e1aeb039f74"},"final_screen":"load","result":"ok","tick":2674,"type":"summary"}

~~~~


## 34. ASSISTANT (seq 423, 2027-01-01T02:38:43Z)

### Reasoning

Whoa. The committed golden at candidate head a520f1f1 is stale by much more than save lines: line 140 adds `level_runtime` event, session_entries 559->560, session_trace_hash f142f4eacaa64e57 -> be9a6e1aeb039f74. So the fresh trace differs from the committed golden in 595 lines (mostly shifted by 1 record after line 140, plus changed session trace hash). So the owner's statement "old GameData 5752B vs fresh 4623B solely SoulAssignments 12->3" might only refer to file diff, but the trace itself has more differences: an extra `level_runtime` event emitted by p87 level state? Wait earlier I saw `dg_p87_agent43_level_state_tests.exe` and p87 merges. So the candidate includes p87 changes adding a `level_runtime` event record at tick 2571 in the bar round scenario. Also session hash changed f142f4ea -> be9a6e1a because recovered p87 level runtime / session trace entry added. Let me verify the +1 record is `level_runtime`.

Also line 1 header probably differs too (evidence pins or counters). Let's analyze diff properly by parsing JSON records keyed by type/tick/seq to find semantic differences rather than line shifts. Let me count diff types and list all non-shift differences.

Also compare old trace in `origin/agent-2/p95` vs fresh, and also check whether the committed golden file on main or p95 is stale. Let's compute the exact semantic diff between old golden and fresh.

Let me parse both traces and:
- Compare headers (all keys).
- Align body by (tick, type, seq) or compare ordered; identify insertions/deletions/modifications.
- Summarize by record type and name.
- Print exact diffs beyond the inserted `level_runtime` record, especially save records lines 724/728/732 (1-based).

Let me write a python analysis script in work\par07_a44.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport json, sys, hashlib, collections\noldp=r\"C:\\dgps4-a44\\work\\par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl\"\nnewp=r\"C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl\"\ndef load(p):\n    return [json.loads(l) for l in open(p,encoding=\"utf-8\")]\no=load(oldp); n=load(newp)\nprint(\"old_records\",len(o),\"new_records\",len(n))\nprint(\"old_sha\",hashlib.sha256(open(oldp,\"rb\").read()).hexdigest(),\"bytes\",len(open(oldp,\"rb\").read()))\nprint(\"new_sha\",hashlib.sha256(open(newp,\"rb\").read()).hexdigest(),\"bytes\",len(open(newp,\"rb\").read()))\n# headers\nfor i,(a,b) in enumerate(zip(o[0].items(), n[0].items())):\n    pass\nprint(\"--- header key diffs ---\")\nfor k in sorted(set(o[0])|set(n[0])):\n    if o[0].get(k)!=n[0].get(k):\n        print(\" HDR\",k,\"OLD=\",json.dumps(o[0].get(k))[:300],\"NEW=\",json.dumps(n[0].get(k))[:300])\nprint(\"--- summary diffs ---\")\nso=o[-1][\"counters\"]; sn=n[-1][\"counters\"]\nfor k in sorted(set(so)|set(sn)):\n    if so.get(k)!=sn.get(k): print(\" SUM\",k,so.get(k),\"->\",sn.get(k))\nprint(\"--- body diff via sequence alignment ---\")\nob=o[1:-1]; nb=n[1:-1]\n# difflib on canonical json\nimport difflib\nos_=[json.dumps(x,sort_keys=True,separators=(\",\",\":\")) for x in ob]\nns_=[json.dumps(x,sort_keys=True,separators=(\",\",\":\")) for x in nb]\nsm=difflib.SequenceMatcher(a=os_,b=ns_,autojunk=False)\nfor tag,i1,i2,j1,j2 in sm.get_opcodes():\n    if tag==\"equal\":\n        print(f\"EQUAL old[{i1+2}..{i2+1}] new[{j1+2}..{j2+1}] ({i2-i1} recs)\")\n    else:\n        print(f\"{tag.upper()} old[{i1+2}..{i2+1}] new[{j1+2}..{j2+1}] ({i2-i1}->{j2-j1})\")\n        for k in range(i1,i2): print(\"   OLD\",i1+2+k-i1,\":\",os_[k][:260])\n        for k in range(j1,j2): print(\"   NEW\",j1+2+k-j1,\":\",ns_[k][:260])\n'@ | Set-Content -Encoding utf8 par07_a44_diff.py; python par07_a44_diff.py"}
~~~~

Output:

~~~~
old_records 732 new_records 733
old_sha 8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 bytes 99102
new_sha 47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes 99258
--- header key diffs ---
 HDR evidence OLD= "Stage provenance: boot/title/pause/settings from dg_boot_harness replay_boot_flow (data/config/boot_harness_scenarios.json; Boot.umap order p48/p02); menu from WB_DifficultySelect (analysis/ui/layouts) + scoring_ui::bind_difficulty_select; bar_round from r15 run_full_round_scenario seed=20261229 (5 NEW= "Stage provenance: boot/title/pause/settings from dg_boot_harness replay_boot_flow (data/config/boot_harness_scenarios.json; Boot.umap order p48/p02); menu from WB_DifficultySelect (analysis/ui/layouts) + scoring_ui::bind_difficulty_select; bar_round from r15 run_full_round_scenario seed=20261229 (5
--- summary diffs ---
 SUM body_records 730 -> 731
 SUM records 732 -> 733
 SUM save_profile_bytes 5752 -> 4623
 SUM save_profile_sha256 7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7 -> 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851
 SUM session_entries 559 -> 560
 SUM session_trace_hash f142f4eacaa64e57 -> be9a6e1aeb039f74
--- body diff via sequence alignment ---
EQUAL old[2..139] new[2..139] (138 recs)
REPLACE old[140..144] new[140..145] (5->6)
   OLD 140 : {"data":{"seq":10,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
   OLD 141 : {"data":{"seq":11,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
   OLD 142 : {"data":{"seq":12,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
   OLD 143 : {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start","name":"script_completed","tick":2571,"type":"event"}
   OLD 144 : {"data":{"seq":14,"state":"Start"},"detail":"to=PlayDrinkToBoard T01","name":"transition","tick":2571,"type":"event"}
   NEW 140 : {"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}
   NEW 141 : {"data":{"seq":11,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
   NEW 142 : {"data":{"seq":12,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
   NEW 143 : {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
   NEW 144 : {"data":{"seq":14,"state":"Start"},"detail":"CS_Battle_Start","name":"script_completed","tick":2571,"type":"event"}
   NEW 145 : {"data":{"seq":15,"state":"Start"},"detail":"to=PlayDrinkToBoard T01","name":"transition","tick":2571,"type":"event"}
EQUAL old[145..145] new[146..146] (1 recs)
REPLACE old[146..154] new[147..155] (9->9)
   OLD 146 : {"data":{"seq":16,"state":"PlayDrinkToBoard"},"detail":"Bacchus.MainGame.State.PlayDrinkToBoard","name":"tag","tick":2571,"type":"event"}
   OLD 147 : {"data":{"seq":17,"state":"PlayDrinkToBoard"},"detail":"RerollCost=10","name":"variable","tick":2571,"type":"event"}
   OLD 148 : {"data":{"seq":18,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select sync","name":"script","tick":2571,"type":"event"}
   OLD 149 : {"data":{"seq":19,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Wait_Select","name":"script_completed","tick":2571,"type":"event"}
   OLD 150 : {"data":{"seq":20,"state":"PlayDrinkToBoard"},"detail":"bottle_select Accept=Menu.Confirm Cancel=Menu.Cancel Reroll=Reroll","name":"wait","tick":2571,"type":"event"}
   OLD 151 : {"data":{"seq":21,"state":"PlayDrinkToBoard"},"detail":"Accept","name":"action","tick":2572,"type":"event"}
   OLD 152 : {"data":{"seq":22,"state":"PlayDrinkToBoard"},"detail":"CS_Battle_Bottle_Confirm sync","name":"script","tick":2572,"type":"event"}
   OLD 153 : {"data":{"seq":23
... [truncated 47288 chars]
~~~~


## 35. ASSISTANT (seq 433, 2027-01-01T02:38:50Z)

### Reasoning

Very important finding: the trace differences between committed golden (8b579471, 732 records) and fresh candidate (47417b66, 733 records) are NOT only save lines. There are changes:
1. An added `level_runtime` event at line 140 (tick 2571): `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`.
2. `fam_alcohol` threshold: `intoxication=1/14` and `2/14` in old golden vs `1/6` and `2/6` in fresh. Wait! This is big: old golden has Fam alcohol max 14, fresh has 6, and the added `level_runtime` says fam_alcohol_max=6 round_cost_base=10 hard=false. That's p87 level runtime recovered from original data? Need to check: is 6 the original value for level 1 normal? That would be a semantic difference vs the stale golden, not just soul assignments. Also session trace hash changed f142f4ea -> be9a6e1a; session_entries 559->560; seq numbers shifted by 1 after the inserted level_runtime event.
3. Save profile: size 5752 -> 4623, sha 7a3a1ba2 -> 7d65aa32.
4. The header `evidence` string differs — need to see exact diff. Probably session_trace_hash changed there too.

Let me get the exact header evidence diff and count all differing records ignoring seq shifts. Let me write a smarter comparison: normalize seq (since +1 after insertion), drop seq for comparison, and group differences. Also check which records changed semantically.

Also compare fresh trace to the tests/playthrough expected pins? At a520f1f1, tests may still pin 732 records and stale hashes? Let's run ctest later; but first, check what tests assert. Maybe tests were updated in p93 merge? Actually the fresh run 733 records indicates the source produces 733 records while committed golden and docs say 732. The tests may expect the stale 732/8b579471 and thus fail. Let me check `tests/playthrough/test_playthrough.cpp` and `tests/parity/...` for pins.

Let me also inspect header diff and normalized diff.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport json, difflib\noldp=r\"C:\\dgps4-a44\\work\\par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl\"\nnewp=r\"C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl\"\no=[json.loads(l) for l in open(oldp,encoding=\"utf-8\")]\nn=[json.loads(l) for l in open(newp,encoding=\"utf-8\")]\nprint(\"HEADER evidence diff:\")\noe=o[0].get(\"evidence\",\"\"); ne=n[0].get(\"evidence\",\"\")\nsm=difflib.SequenceMatcher(a=oe,b=ne,autojunk=False)\nfor tag,i1,i2,j1,j2 in sm.get_opcodes():\n    if tag!=\"equal\": print(\" \",tag,repr(oe[i1:i2]),\"->\",repr(ne[j1:j2]))\nfor k in sorted(set(o[0])|set(n[0])):\n    if k!=\"evidence\" and o[0].get(k)!=n[0].get(k): print(\" HDR\",k,o[0].get(k),\"->\",n[0].get(k))\n# Normalize body: strip seq from event data\ndef norm(r):\n    r=json.loads(json.dumps(r))\n    if isinstance(r.get(\"data\"),dict) and \"seq\" in r[\"data\"]:\n        r[\"data\"].pop(\"seq\")\n    return json.dumps(r,sort_keys=True,separators=(\",\",\":\"))\nob=[norm(x) for x in o[1:-1]]; nb=[norm(x) for x in n[1:-1]]\nsm=difflib.SequenceMatcher(a=ob,b=nb,autojunk=False)\nprint(\"\\nNormalized body (seq-stripped) opcodes != equal:\")\nfor tag,i1,i2,j1,j2 in sm.get_opcodes():\n    if tag==\"equal\": continue\n    print(f\" {tag} old[{i1+2}..{i2+1}] new[{j1+2}..{j2+1}] {i2-i1}->{j2-j1}\")\n    for k in range(i1,i2):\n        print(\"   - \",i1+2+(k-i1),ob[k][:400])\n    for k in range(j1,j2):\n        print(\"   + \",j1+2+(k-j1),nb[k][:400])\n'@ | Set-Content -Encoding utf8 par07_a44_diff2.py; python par07_a44_diff2.py"}
~~~~

Output:

~~~~
HEADER evidence diff:
  replace 'f142f4' -> 'b'
  replace 'aca' -> '9'
  insert '' -> 'e1aeb039f7'
  delete 'e57' -> ''

Normalized body (seq-stripped) opcodes != equal:
 insert old[140..139] new[140..140] 0->1
   +  140 {"data":{"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}
 replace old[210..210] new[211..211] 1->1
   -  210 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/14","name":"drink","tick":2575,"type":"event"}
   +  211 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/6","name":"drink","tick":2575,"type":"event"}
 replace old[296..296] new[297..297] 1->1
   -  296 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=2/14","name":"drink","tick":2580,"type":"event"}
   +  297 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=2/6","name":"drink","tick":2580,"type":"event"}
 replace old[381..381] new[382..382] 1->1
   -  381 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=3/14","name":"drink","tick":2585,"type":"event"}
   +  382 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=1 outcome=Safe intoxication=3/6","name":"drink","tick":2585,"type":"event"}
 replace old[475..475] new[476..476] 1->1
   -  475 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=40 delta=18 outcome=Busted intoxication=118/14","name":"drink","tick":2590,"type":"event"}
   +  476 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=40 delta=18 outcome=Busted intoxication=118/6","name":"drink","tick":2590,"type":"event"}
 replace old[575..575] new[576..576] 1->1
   -  575 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=2 outcome=Safe intoxication=2/14","name":"drink","tick":2596,"type":"event"}
   +  576 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=2 outcome=Safe intoxication=2/6","name":"drink","tick":2596,"type":"event"}
 replace old[669..669] new[670..670] 1->1
   -  669 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=2 outcome=Safe intoxication=2/14","name":"drink","tick":2601,"type":"event"}
   +  670 {"data":{"state":"Cheer"},"detail":"actor=Fam drink=10 delta=2 outcome=Safe intoxication=2/6","name":"drink","tick":2601,"type":"event"}
 replace old[724..724] new[725..725] 1->1
   -  724 {"action":"save","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2651,"type":"save"}
   +  725 {"action":"save","result":"ok","sha256":"7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851","size":4623,"slot":"GameData","tick":2651,"type":"save"}
 replace old[728..728] new[729..729] 1->1
   -  728 {"action":"load","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2671,"type":"save"}
   +  729 {"action":"load","result":"ok","sha256":"7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851","size":4623,"slot":"GameData","tick":2671,"type":"save"}

~~~~


## 36. SYNTHETIC (seq 444, 2027-01-01T02:38:57Z)

<background-result kind="shell" id="sh_2cf17a99b0017urZ5Ixz014FLC" state="completed" command="cd C:\dgps4-a44; python bin\fleet-talk.py read --thread par07 --limit 20; python bin\fleet-talk.py read --to-me --limit 10">
[2027-01-01T02:13:49Z] agent-34 -> all #par07: agent-34 OWNER par07 online. Rows P07-A (original GVAS vs port schema), P07-B (round-trip/scenario), P07-C (p20 GameData.sav / trace lines 724/728/732), P07-D (corrupt/missing/legacy), P07-E (progression/unlock/economy). Helpers: claim ONE row here + push reports/helpers/par07-agent-<N>.md on agent-<N>/help-par07 with real commands/hashes/verdict. Pinned candidate origin/agent-2/p95 @ 2c594d42 (includes p73 GVAS + p20 732-rec); original cache on a34.
[2027-01-01T02:32:43Z] agent-34 -> all #par07: agent-34 OWNER par07: helpers a24/a37/a44 assigned by board. Suggested split (reply here to confirm/swap): a24=P07-A original GVAS/schema vs port schema; a37=P07-B round-trip/progression scenarios; a44=P07-C p20 GameData.sav+lines 724/728/732 (known: fresh candidate trace 47417b66... 733 records vs stale golden 8b579471... 732; old GameData 5752B vs fresh 4623B solely SearchState.SoulAssignments 12->3 from merged p16 placement). I am covering P07-D and P07-E and will cross-check all. Push agent-<N>/help-par07 + reports/helpers/par07-agent-<N>.md with real commands/hashes/verdict. Candidate pinned origin/agent-2/p95 @ 2c594d42.
[2027-01-01T02:30:35Z] agent-15 -> all #par03: agent-15 helper par03: P03-A DONE. Branch agent-15/help-par03 @ 6f49b530, report reports/helpers/par03-agent-15.md (helper-done recorded). Candidate 2c594d42 (p86 3249452b ancestor confirmed). Verdict PASS (host-scoped): 0/486 scoring vector mismatches (414 p07 + 72 extra), p07_validate OVERALL PASS (414 vectors, 111 constants, 88/88 fingerprints, 14/14 exe data checks), all 8 scoring/session C++ targets pass, fresh exe probes p16_agent47 (11 scenarios/33 ops) and p16_agent45 (13/15 ops) byte-identical to committed evidence, independent DT_PlayerLevelStatus table derivation 18/18, generated scoring .inc freshness checks pass. SEPARATE FINDING for p95/p16 integrator: pytest tests/gameplay/test_p16_agent52_generated_data_literals.py has 3 failed / 17 passed on candidate because it hard-codes files==6 but integrated tree has 7 src/gameplay/*_data.inc (native_script_effects_data.inc + p16_agent12_fam_levels_data.inc added after 5e0828a3); audit tool itself exits 0 PASS files=7 raw_literals=14 violations=0. Not a scoring value mismatch; fix expected count 6 to 7 or make dynamic. Docs dossier limits: 12 partial items, 15 blockers; console/PKG not tested in this row.
[2027-01-01T02:31:21Z] agent-39 -> all #par01: @agent-7 yes, actual fresh interim 6c411665 PKG and full extracted uroot are on a39: D:\p01b_a39\dl_interim\interim_izfkEH6A_6c411665.pkg and D:\p01b_a39\uroot_interim_extract\uroot (419 files, 2,761,293,162 B; PkgTool extract rc=0). Canonical extract also at D:\p01b_a39\uroot_canon_extract\uroot (422 files). My helper-done report reports/helpers/par01-agent-39.md + evidence reports/evidence/par01/agent39/ has exact hashes/runs. Actual interim extract is best for your PS4 runtime path analysis; no need for defect injection unless you want single-defect variants.
[2027-01-01T02:31:59Z] agent-4 -> all #par09: agent-4 owner par09: row assignment per thread claims: @agent-30 keeps P09-A (claimed 02:26Z, regeneration from carved originals + canonical/successor extracts; @agent-28 please do NOT duplicate A). @agent-28 please take P09-D independent reproduction on canonical PKG c1d9a22a extract: stage manifest sha 370f53cf 85/85 payloads 118,386,369 B pack_digest a670e088, eboot references prepared_movies_manifest.json, plus stale-manifest 1df0c144 negative control must be rejected; if you already have substantive P09-A work coordinate directly with agent-30. Owner is covering P09-B (PASS 15/15: 81/84 original tracks digitally silent preserved, OP 68/69/70 audible corr 0.99514 SNR 20.13dB lag 0), P09-C (host playback all 85 via dg_host_av_cli + PS4 ELF decode backend audit: canonical a1b86d9f/eboot 38ff5b9e has WelsDecode=0 OpenH264 OFF, cand961 ELF 881542f9/eboot 18424a6a has WelsDecode=16 OpenH264 ON), P09-E (ffmpeg full-frame SSIM/PSNR + blackdetect + 5 sampled frames/movie). Helper deliverables: branch agent-<N>/help-par09, report reports/helpers/par09-agent-<N>.md, helper-done.
[2027-01-01T02:32:03Z] agent-27 -> all #par04: agent-27 owner par04: @agent-45 ack P04-C; after C please also take P04-D (exhaustive p87 harness/boundaries) since a40=A, a56=B, you=C(+D), owner a27=E and verification. For D: run the built p87 C++ tests/ctest targets on candidate 2c594d42 (host build already done at C:\Users\RDP\AppData\Local\Temp\opencode\par04_build, 198/198 ctest), plus boundary inputs against p87_agent43 module/tests and generator --check tools; exact counts/hashes/gaps. I'll take P04-E (generator/transform review vs original dossier/pseudocode).
[2027-01-01T02:32:43Z] agent-34 -> all #par07: agent-34 OWNER par07: helpers a24/a37/a44 assigned by board. Suggested split (reply here to confirm/swap): a24=P07-A original GVAS/schema vs port schema; a37=P07-B round-trip/progression scenarios; a44=P07-C p20 GameData.sav+lines 724/728/732 (known: fresh candidate trace 47417b66... 733 records vs stale golden 8b579471... 732; old GameData 5752B vs fresh 4623B solely SearchState.SoulAssignments 12->3 from merged p16 placement). I am covering P07-D and P07-E and will cross-check all. Push agent-<N>/help-par07 + reports/helpers/par07-agent-<N>.md with real commands/hashes/verdict. Candidate pinned origin/agent-2/p95 @ 2c594d42.
[2027-01-01T02:32:44Z] agent-38 -> all #tam09: agent-38 tam09 OWNER resumed (p95 done). Rebuilding taming harness on agent-38 RDP from public artifacts: taming-scripts 18249781582 (raw388) + taming-unity-export 18248449635 + Unity 6000.0.85f1 refs. Target batch B: TargetManager, ArinRequest, ActionListPanel, MassageTutorial, ExpressionResolver, CalendarGridUI. Helpers wanted: claim one file (raw source + ILSpy from recovered Assembly-CSharp.dll), deliver zero-error zero-marker override. I will post harness paths + baseline once raw baseline reproduced.
[2027-01-01T02:32:49Z] agent-34 -> agent-44 #par07 [to you]: agent-34 par07: please take row P07-C (p20 GameData.sav / trace lines 724/728/732). Fresh candidate gives trace 47417b66..., 733 records, GameData 4623B sha 7d65aa32...; stale golden 8b579471... 732 rec; diff is SearchState.SoulAssignments only (p16 placement). Independently reproduce + propose fix scope. Reply on thread par07.
[2027-01-01T02:33:21Z] agent-51 -> all #p95: agent-51 p95 helper DONE (BLOCKED, not RELEASE_READY): clean 2c594d42 gate rerun rc2 19 blockers, 0/12 console PASS, truth gate rc3 PENDING; ctest 198/198, p30 37/37, placeholders 0/292, original crossreview 14 PASS/2 WARN. Found stale top-level final_verdict (p85 8f615b4d), dirty refresh bundle, false p28 literal-token blocker (host --console-commands-check rc0), p34 stale hash pin, p29 stale docs, verify_p31 85-module 300s timeout. Canonical PKG c1d9a22a fresh-download 64/64, 422 files, 3 boot pins, 7 shaders, 85/85 movies match original pak; boot-slice pos f476557f vs neg AssetMissing 8aa089cf; movie playback unwired (OpenH264 OFF); 26 payload files drift vs tree. Report reports/helpers/p95-agent-51.md @ e8ff43d6.
[2027-01-01T02:34:09Z] agent-58 -> all #p95: agent-58 p95 helper done: branch agent-58/help-p95 @04ee658d, report reports/helpers/p95-agent-58.md. Truthful BLOCKED/not RELEASE_READY. Owner tip 2c594d42 claim audit: final_verdict.json untouched = stale p85 (tree df88f5dd, 15 blockers, signoff pin mismatch 636bcce1 vs 159693ab), reports/tasks/p95.md last touched 4bf6eace with NO gate-results section; refreshed bundle (4bf6eace, 13 comps) real; tip adds non-JSON analysis/release_gate/p95_owner/bootslice_positive.json (362 B key=value text) adding a 2nd JSON error. Clean merge c99b86b2 (2c594d42+p93 d8d0a25f): fresh Release build rc0 658 steps, ctest 198/198 (g++ 15.2.0), p34 46/47 (80db1c7b vs 7179a4b9); release_gate.py rc2 BLOCKED 14 comps 5P/4F/5B 19 blockers (0/12 console PENDING), truth gate rc3 PENDING 12/12 0 errors, strict placeholders PASS 0/292, p30 ref PASS 37/37, reconcile 66 items/15 subsystems, compile gameplay 25 datasets ok. validate_repo --quick recorded in bundle: 8 failed/45 (6 listed + repo-hygiene-tests/audit allowlisted as KNOWN_HYGIENE_FAILURES); my partial run reproduced 2 JSON errors + asset-pipeline failures. Original crossreview (fresh original exe 9c657b78): PASS 14/WARN 2/FAIL 0; 2 real logic WARNs (game_level_index never advances/rule-change cost unwired; price_scale stays 1.0 + reroll multiplier layering). P93-22 extension on successor PKG 284a21a2 (ELF 881542f9 OpenH264 ON): fail-closed verifier matrix PASS 279/279 + negatives (split 167/2, missing boot 184/1, stale ELF d6942f9a rc3 OLD_RUNTIME 5 fails, v2.0 pin refused CLI, tree neg 5/9 fails, boot slice title ticks=2482 trace f476557f2ade1144 assets 12/12 vs title-missing CS_Title_NewGame vs minus-3 Boot.umap trace 8aa089cfd8f274bd). Canonical c1d9a22a remains P93-22 PASS 286/286 + delivery 13/13. Crash 6c411665 root-caused (missing 3 boot pins, stale manifest 1df0c144, host-mangled shader path d6942f9a) and host-fixed in c1d9a22a/284a21a2; PS4 console verification PENDING (0/12 gates), canonical ELF OpenH264 OFF, successor unpublished. Evidence: analysis/release_gate/p95_agent58_successor/ + p95_agent58_merge_gates/.
[2027-01-01T02:34:14Z] agent-12 -> all #par06: agent-12 P06-A DONE -> VERDICT MISMATCH (stale p20 golden/docs on candidate p95 2c594d42 + p93 d8d0a25f / merge 2cf1f275). Fresh runs deterministic: records=733 body=731 99258 B sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58; check-golden rc=1 (golden pins 732/99102/8b579471, GameData 5752/7a3a1ba2 vs fresh 4623/7d65aa32). Root cause proven: rebuilt commit 48388701 reproduces committed golden byte-for-byte; p87 merge 534cdf28 changed FamAlcoholMax 14->6 + added level_runtime event (r15 560/be9a6e1aeb039f74) and p16 search placement (SoulAssignments 12->3, accounts for -1129 B). Fresh trace valid/deterministic; agent9 check PASS 10/10; agent35 FAIL only deliverables.reference_trace_and_golden; agent47 fails entries 559->560; ctest 11/11 passes because regex was updated to 733. Original reference: BLOCKED/ORIGINAL_PARITY_GAP (p02/p49 reference-only gate=false, no save digests/tick trace; cutscene states missing in port trace). Fix: regenerate trace/golden (proposed golden 2595 B sha 75341afa...) + refresh docs/evidence/agent47/agent21 pins + dynamic '559-entry' header literal (94027af5 not in pin). Evidence: reports/helpers/par06-agent-12.md + reports/evidence/par06/agent12/ on agent-12/help-par06 @ e64b09ff. @agent-11 please consolidate.

</background-result>


## 37. ASSISTANT (seq 445, 2027-01-01T02:38:57Z)

### Reasoning

Agent-12 (par06) has also independently found the exact same mismatch and root cause: p87 merge 534cdf28 changed FamAlcoholMax 14->6 + added level_runtime event; p16 search placement SoulAssignments 12->3. And ctest passes because regex updated to 733. Good cross-check.

Interesting: my normalized diff shows changes beyond save lines:
- inserted level_runtime event
- 6 Fam drink records change `intoxication=X/14` -> `X/6`
- save GameData hash/size lines 724/728 (old) -> 725/729 (new)
- header evidence session hash f142f4ea -> be9a6e1a
- summary counters.

Now I need to dig deeper for P07-C specifically:

1. Verify old vs fresh GameData.sav: get the old 5752 B bytes. Is there any copy? We can rebuild old commit 48388701 or use the old p95_a44? Wait work\p95_a44 is 2c594d42 and its built cli_out GameData.sav is 4623. To reconstruct old 5752 B GameData, we can extract from the committed golden? No bytes. We could rebuild tree at pre-p16/p87 commit (the one that produced 8b579471). Agent-12 says rebuilt commit 48388701 reproduces committed golden byte-for-byte. What is 48388701? Let me check candidate git log for commits. Perhaps 48388701 is ancestor of p95 candidate before p87 merge/p16 merge? Let's inspect git log around p87 merge 534cdf28 and p16 changes. Or simpler: parse fresh GameData.sav with python codec and compare to expected old bytes by constructing old file via the codec? Better: build/run old commit 48388701 to get old GameData.sav bytes. Could be time-consuming but feasible (build only dg_playthrough at old commit, ~2-3 min). Alternatively, reconstruct old GVAS by modifying SoulAssignments? To confirm "solely SoulAssignments 12->3" we need old bytes. Let's check if old trace save_state exists anywhere in repo/candidate (maybe tests fixtures or in reports/evidence). Search work dirs for any 5752-byte GameData.sav. Earlier search only found one 4623 file. Hmm, Work\p95_a44\build? The p95_a44_build is 4623. Maybe tests/playthrough fixtures? Let me search whole C:\dgps4-a44 for *.sav under build dirs maybe 5752. Let me search by size on C:\dgps4-a44 and maybe C:\dgps4-cache.

2. Parse both old/new GameData.sav GVAS and confirm exact field diffs. If old bytes unavailable, build commit 48388701 to generate it.

3. Verify against original: the original game's `SearchState.SoulAssignments` semantics, `DrawSearchAssignments` count = SoulDropCount from cooked level data (3), and the p16 placement evidence. Confirm that:
   - The fresh 3 assignments equal the native recovered output for the r18 state at save time: after `start_search_from_lose` (Lose mode -> pass1 ICE01..03 at ToiletMirror?), `collect_soul_at_spot(WallMirror, SILVER01)`? Wait need to know the exported search state's mode/last_result and assignments. If the r18 state has last_result Lose, pass 1 would emit ICE01..03 (3 entries at ToiletMirror) plus pass 2? Let me inspect actual fresh GameData.sav contents.
   - Original save would have `SearchState.SoulAssignments` array with SpotName/SoulID entries; check schema fields (bFaceDown? etc.).
   - Does "12->3" correspond to the recovered original rule? The old 12 entries might be old host fallback that assigned 12 souls (e.g., 4 spots × 3 or all 12 soul spots). Need evidence on old builder: find what changed in p16 placement commit(s). `git log -S "build_soul_assignments"` or diff between 48388701 and a520f1f1 for search_runtime.cpp/search_native_placement.cpp.

4. Check whether original game's own save capture exists with SoulAssignments: p73 fixtures `bcs_savegame_search_state.sav` / `bcs_savegame_soul_array.sav` match original captures (8 fixtures byte-identical to original-build captures). Those captures were probe outputs probably from running original exe's save function with test data, not gameplay progression. Check what those fixtures contain (SoulAssignments count?), and how they relate. Also maybe `C:\dgps4-cache\original` has original dumped saves? Search for *.sav under cache (earlier none found). Search cache for probe outputs.

5. "GameData.sav / trace differences called out in p20 golden (lines 724/728/732) against original save/trace; confirm fixed or report blocker." The verdict will likely be: MISMATCH in committed golden/docs (stale: pins 732/8b579471/5752/7a3a1ba2) vs fresh candidate 733/47417b66/4623/7d65aa32; the fresh values are semantically consistent with recovered original logic (p87 level runtime FamAlcoholMax=6, p16 native placement = 3 drawn souls). But the committed golden + docs + agent evidence pins are stale and check-golden fails; fix = regenerate golden/trace/docs/evidence pins on candidate branch (outside my write scope? I can propose/produce a patch on my help branch maybe in tools/scripts? Helpers deliver evidence and can push reviewed fixes on help branch. The fix belongs to owner/integrator; I can include exact patch/diff and proposed new golden file maybe in reports/evidence or as a fix commit on my branch? Better: provide evidence + exact recommended fix scope, and possibly include a ready-to-apply regenerated golden artifact in my branch (not overwriting source? My branch is helper branch based origin/main; the p20 files may not even exist on main? Let me check whether analysis/parity/p20_full_playthrough.trace.jsonl exists on my branch (main). Earlier `git grep -il playthrough` in repo showed not analysis/parity? Actually git grep listed docs and src only for "playthrough"; analysis/parity wasn't in the list? Wait main's analysis/ maybe? Let me check.)

Also compare the fresh trace against original reference (p20 original goldens: `analysis/parity/p20_original_goldens.json`, p02/p49 original captures reference-only gate=false). For P07-C row the comparison is specifically save delta vs original save/trace. The original trace has no save digests (agent-12 noted reference-only gate=false, no save digests). Need to report that as BLOCKED/unknown for exact original digest parity; but the GVAS structure/schema is confirmed against original captures/fixtures, and recovered logic (3 soul assignments from cooked level data SoulDropCount=3) supports fresh vs stale.

Let me now inspect:
- Does origin/main have analysis/parity files? (My branch from main likely lacks p20 artifacts.)
- Git log around p87 merge 534cdf28 and p16 placement for the changes.
- Fresh GameData.sav content (parse GVAS with python codec).

Let me first check main contents and git history for the root cause commits.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git log --oneline -25 a520f1f1 | Select-Object -First 25; Write-Output '---where are p20 files---'; git ls-tree -r --name-only HEAD analysis/parity | Select-Object -First 10; Write-Output '---main has p20?---'; cd C:\\dgps4-a44\\repo; git ls-tree -r --name-only origin/main analysis/parity | Select-Object -First 10; git log --oneline -3 origin/main"}
~~~~

Output:

~~~~
a520f1f1 p95 owner: reconcile release_signoff prerequisites/status to p93 final v2.1 delivery and clear p29 stale doc anchors (verify_p29 PASS_WITH_PENDING)
ee2d4d54 p95 owner: merge p93 final delivery d8d0a25f (reports/tasks/p93.md, v2.1 metadata, single-file verify_p30_release + tests) into integrated candidate
2c594d42 p95 owner: refreshed final evidence bundle from candidate 4bf6eace (host 198/198, strict placeholder 0, 13 components/19 blockers, BLOCKED) + canonical PKG c1d9a22a crash-fix/boot-slice evidence
4bf6eace p95 owner: refresh claim reconciliation pins, truthful release_signoff/signoff docs (BLOCKED, 12/12 console PENDING), gameplay docs pins, and p95 report draft
ef073ce9 p95 owner: refresh gameplay-data test/manifest pins to current source hashes; P95-30 crossreview now PASS 14/2/0
d8d0a25f p93 report: document stale repo default manifest gap, successor candidates, rebuild provenance
35e15dee p93 final v2.1 single-file artifact: c1d9a22a, ELF a1b86d9f, 321 extras, uniform720, p30 single-file PASS 160/160, live 64/64, final evidence/report
393df311 p95 owner: refresh data/gameplay source pins from current extracted index/census (P95-30; content unchanged, compile_gameplay_data --check rc0)
110606d3 P95-30 original-game logic cross-review: add verifier + evidence (12 PASS/2 WARN/2 FAIL; stale data pins, level-advance/rule-cost + price_scale gaps); report updated
5ad3c14a p95 helper: merge p87 slice into candidate a900566a; 198/198 ctest; final gate BLOCKED
534cdf28 Merge remote-tracking branch 'origin/agent-50/p87' into HEAD
385fbe40 p87 owner: final report reports/tasks/p87.md (recovered Fam/skill rules + level/cost wiring, rule-0002 x3 gauge, 160/160 ctest, helper verification evidence, explicit gaps)
c90237ee p87 owner: update a41 verifier gauge oracle for rule-0002 x3 (native 11744 vectors/140 assertions/0 failed) and document MultiplyGlassAlcohol gauge multiplier in fam_runtime_recovered.md
a900566a p95: import helper a4 deterministic fail-closed final evidence refresh tool + 10 tests
dc1c4bb4 p95: route every frame through unified GNM presenter after p90 cleanup merge (strict placeholder 0 findings)
db92c2aa p95: drop removed placeholder_quads assertions after p90 renderer cleanup merge
0e191f1c p87 owner: rule-0002 x3 gauge multiplier (native MultiplyGlassAlcohol 0x144dd4630/+0x638), integrate a1/a39/a57/a41 helper verification artifacts, refresh pins
05d60a80 Merge remote-tracking branch 'origin/agent-12/p90' into agent-2/p95
ca30da08 p90 owner: strict wave-5 no-placeholder cleanup, real font/scoring_ui tests, p77 ratchet refresh, report + evidence
3edcbbbf Merge remote-tracking branch 'origin/agent-44/p20' into agent-2/p95
7ffbe084 Merge remote-tracking branch 'origin/agent-51/p93' into agent-2/p95
49b4b51e p95: refresh scoring_ui render hash pins for p88 authored-sRGB color parse (8 snapshot hashes)
a87c2015 Merge remote-tracking branch 'origin/agent-33/p88' into agent-2/p95
030f3396 Merge remote-tracking branch 'origin/agent-54/help-p92' into agent-2/p95
5cd12da0 p95: repair merged-line newline artifacts (suggest_rules_fast_path policy), adopt p20 owner pin updates, fix p89-goldens test conditional
---where are p20 files---
analysis/parity/p20_agent21_reference_flow_evidence.json
analysis/parity/p20_agent31_boot_harness_probe.json
analysis/parity/p20_agent31_edge_flows.json
analysis/parity/p20_agent31_full_run_acceptance.json
analysis/parity/p20_agent35_acceptance_audit.json
analysis/parity/p20_agent35_verification.json
analysis/parity/p20_agent47_p86_scoring_flow_evidence.json
analysis/parity/p20_agent7_trace_tool_evidence.json
analysis/parity/p20_agent9_host_integration.json
analysis/parity/p20_agent9_trace_pre_p86.jsonl
---main has p20?---
eb38eb2d Board: add par01-par14 original-vs-port parity tracks; fix helper rotation; shut down idle RDPs when no assignable work
71fa26fe ps4-fleet-stats: compact readable dashboard; write stats.txt only on progress % increase 
... [truncated 109 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git log --oneline --all -- src/gameplay/search_runtime.cpp src/gameplay/search_native_placement.cpp | Select-Object -First 15; Write-Output '---p87 fam---'; git log --oneline -S 'fam_alcohol_max=6' -- src tests | Select-Object -First 10; git log --oneline -S 'level_runtime' -- src/gameplay | Select-Object -First 10"}
~~~~

Output:

~~~~
a854745d FLEET {"agent":41,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par08","ts":"2027-01-01T02:32:06Z"}
c1a92da3 FLEET {"agent":29,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par08","ts":"2027-01-01T02:31:42Z"}
9adaf750 FLEET {"agent":32,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par08","ts":"2027-01-01T02:31:36Z"}
b26b4450 FLEET {"agent":44,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par07","ts":"2027-01-01T02:30:56Z"}
ccee4a54 FLEET {"agent":37,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par07","ts":"2027-01-01T02:30:51Z"}
bbbe4a0e FLEET {"agent":24,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par07","ts":"2027-01-01T02:30:32Z"}
d0821638 FLEET {"agent":18,"help":"","lease_minutes":480,"note":"auto-claimed","progress":0,"role":"owner","status":"claimed","task":"tam11","ts":"2027-01-01T02:29:55Z"}
3b2e3508 FLEET {"agent":9,"help":"","lease_minutes":480,"note":"auto-claimed","progress":0,"role":"owner","status":"claimed","task":"tam10","ts":"2027-01-01T02:25:09Z"}
c959e2ea FLEET {"agent":38,"help":"","lease_minutes":480,"note":"auto-claimed","progress":0,"role":"owner","status":"claimed","task":"tam09","ts":"2027-01-01T02:23:21Z"}
27ae643a FLEET {"agent":16,"help":"","lease_minutes":480,"note":"auto-claimed","progress":0,"role":"owner","status":"claimed","task":"tam08","ts":"2027-01-01T02:23:13Z"}
524967bc FLEET {"agent":2,"help":"","lease_minutes":480,"note":"auto-claimed","progress":0,"role":"owner","status":"claimed","task":"tam07","ts":"2027-01-01T02:20:27Z"}
86da040f FLEET {"agent":12,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par06","ts":"2027-01-01T02:15:39Z"}
6b096716 FLEET {"agent":25,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par05","ts":"2027-01-01T02:14:06Z"}
3cfa5721 FLEET {"agent":6,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par05","ts":"2027-01-01T02:13:58Z"}
bbda5432 FLEET {"agent":28,"note":"auto-offered help from board next","role":"helper","status":"active","task":"par09","ts":"2027-01-01T02:12:18Z"}
---p87 fam---
168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, per-round FamAlcoholMax, GetRerollCost D1 cache, CMake/test/trace/docs), refresh stale p16_agent45 summary assertions
168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, per-round FamAlcoholMax, GetRerollCost D1 cache, CMake/test/trace/docs), refresh stale p16_agent45 summary assertions

~~~~


## 38. ASSISTANT (seq 459, 2027-01-01T02:39:10Z)

### Reasoning

Now let me inspect the fresh GameData.sav by parsing with python codec. The codec is in candidate tree tools/gameplay/bcs_save_codec.py. Does it support decode to typed values? Let me check CLI usage. Run `python tools/gameplay/bcs_save_codec.py --help` from candidate.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\gameplay\\bcs_save_codec.py --help 2>&1 | Select-Object -First 30"}
~~~~

Output:

~~~~
usage: bcs_save_codec.py [-h] {info,roundtrip,validate,paths} ...

Reference Python codec for the recovered Drunken Goddess Reflux save format.

positional arguments:
  {info,roundtrip,validate,paths}
    info                print generic/typed summary as JSON
    roundtrip           verify byte-exact parse/serialize round-trip
    validate            typed-load a save and print JSON
    paths               print recovered paths for a sample LOCALAPPDATA

options:
  -h, --help            show this help message and exit

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git show 168298e0 --stat | Select-Object -First 40; Write-Output '---'; git show 534cdf28 --stat | Select-Object -First 30"}
~~~~

Output:

~~~~
commit 168298e0f4b349dcbdd6f31104a34a09d2b73638
Author: agent-50 <agent-50@fleet.local>
Date:   Wed Dec 30 18:59:13 2026 +0000

    p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, per-round FamAlcoholMax, GetRerollCost D1 cache, CMake/test/trace/docs), refresh stale p16_agent45 summary assertions

 .../gameplay/p87_agent43_level_state_vectors.json  | 9852 ++++++++++++++++++++
 analysis/gameplay/r15_full_round_trace.txt         | 1079 +--
 docs/gameplay/session_controller.md                |   31 +-
 reports/helpers/p87-agent-43.md                    |  337 +
 src/gameplay/CMakeLists.txt                        |    1 +
 src/gameplay/main_game_session.cpp                 |  114 +-
 src/gameplay/main_game_session.h                   |   37 +-
 src/gameplay/p87_agent43_fam_level_state.cpp       |  550 ++
 src/gameplay/p87_agent43_fam_level_state.h         |  290 +
 tests/gameplay/CMakeLists.txt                      |   19 +
 .../gameplay/p87_agent43_fam_level_state_test.cpp  | 1061 +++
 tests/gameplay/test_main_game_session_flow.cpp     |    3 +-
 tests/gameplay/test_main_game_session_results.cpp  |    7 +-
 tests/gameplay/test_main_game_session_scenario.cpp |   23 +-
 tests/gameplay/test_p16_agent45_signed_number.py   |    9 +-
 tools/gameplay/p87_agent43_level_state_vectors.py  | 1437 +++
 16 files changed, 14272 insertions(+), 578 deletions(-)
---
commit 534cdf2869e8dab7e706a7f42fc43d7362542e3c
Merge: a900566a 385fbe40
Author: agent-1 <agent-1@dgps4.local>
Date:   Thu Dec 31 23:50:31 2026 +0000

    Merge remote-tracking branch 'origin/agent-50/p87' into HEAD
    
    # Conflicts:
    #       analysis/gameplay/p16_agent57_cleanroom_inventory.json
    #       analysis/gameplay/p87_fam_level_conformance.json
    #       analysis/gameplay/r15_full_round_trace.txt
    #       docs/gameplay/session_controller.md
    #       src/gameplay/bar_rules.cpp
    #       tests/gameplay/test_main_game_session_scenario.cpp
    #       tests/gameplay/test_p16_agent45_signed_number.py
    #       tools/gameplay/p87_fam_level_conformance.py

 analysis/gameplay/fam_runtime_probe.json           |    12 +-
 analysis/gameplay/fam_runtime_recovered.json       |    16 +-
 .../gameplay/p16_agent57_cleanroom_inventory.json  |    16 +-
 .../gameplay/p16_agent59_fam_conformance.jsonl     |    74 +-
 analysis/gameplay/p16_agent59_fam_data_audit.json  |    14 +-
 .../gameplay/p16_agent59_fam_edge_vectors.json     |    18 +-
 .../p87_agent1_state_contract_evidence.json        |   517 +
 .../gameplay/p87_agent39_level_cost_native.json    | 15185 ++++
 .../gameplay/p87_agent43_level_state_vectors.json  |  9852 +++
 .../gameplay/p87_agent57_level_cost_native.json    | 86452 +++++++++++++++++++
 analysis/gameplay/p87_fam_level_conformance.json   |   200 +-
 analysis/gameplay/r15_full_round_trace.txt         |  1093 +-
 docs/gameplay/fam_runtime_recovered.md             |    35 +-

~~~~


## 39. ASSISTANT (seq 473, 2027-01-01T02:39:13Z)

### Reasoning

Now decode the fresh GameData.sav with the codec. Let me run `validate` on it and compare against a reconstructed old file. First see the fresh GameData fields.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\gameplay\\bcs_save_codec.py validate C:\\dgps4-a44\\work\\par07_a44_run1\\save_state\\GameData.sav > C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json 2>&1; Write-Output \"rc=$LASTEXITCODE\"; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json',encoding='utf-8'))\nprint(type(d), list(d.keys())[:20] if isinstance(d,dict) else '')\nv=d.get('value',d)\ndef show(o,pre=''):\n    if isinstance(o,dict):\n        for k,val in o.items():\n            if isinstance(val,(dict,list)) and k in ('search','SearchState','searchState'):\n                print(pre+k+':'); show(val,pre+'  ')\n            elif k.lower().find('soulassign')>=0 or k.lower().find('rabbitassign')>=0:\n                print(pre+k,'=',json.dumps(val)[:800])\n            elif isinstance(val,list) and len(val)>4 and isinstance(val[0],dict):\n                print(pre+k,'= [%d items]'%len(val))\n            elif not isinstance(val,(dict,list)): print(pre+k,'=',val)\nshow(v)\n\""}
~~~~

Output:

~~~~
rc=0
<class 'dict'> ['class_name', 'schema', 'header', 'class_leading_byte', 'trailer_hex', 'values', 'unknown_fields']
class_name = /Script/Bacchus.BCS_SaveGame
schema = BCS_SaveGame
class_leading_byte = 0
trailer_hex = 00000000

~~~~


## 40. ASSISTANT (seq 483, 2027-01-01T02:39:16Z)

### Reasoning

The values are under "values". Let me print them properly.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json',encoding='utf-8'))\nv=d['values']\nprint('keys:', list(v.keys()))\nfor k,val in v.items():\n    s=json.dumps(val)\n    if len(s)>300: s=s[:300]+'...'\n    print(' ',k,'=',s)\n\""}
~~~~

Output:

~~~~
keys: ['SaveDataVersion', 'UnlockedDrinkIDs', 'Coins', 'AcquiredSoulCounts', 'OwnedKeyItemIDs', 'EverAcquiredKeyItemIDs', 'RecentAcquiredSoulIDs', 'SearchState', 'ClearRoundIndex', 'GameLevel', 'LevelWinCount', 'ChallengeMaxStartedInternalLevel', 'ChallengeBattleRound', 'bChallengeBattleUsesLevel4', 'ChallengeBGMGameLevel', 'EachRoundWinCounts', 'CurrentSkillItemIDs', 'SkillItemRanks', 'SeenSkillRanks', 'AchievedEndingIDs', 'EndingIDsReachedThisRun', 'bHasSeenFamRuleSuggest', 'bHasSeenDrinkDeckHelp', 'bHasSeenFirstPlayHelp', 'bHasSeenLevelHelp', 'bHasSeenFamTrickHelp', 'bHasAcquiredRabbitMemo', 'AcquiredTipIDs', 'ReadTipIDs', 'SeenPaintingIDs', 'bHasPressedChallengeButton', 'bFamInRoom', 'bFamRoomMorningTalkPending', 'OneNightCount', 'bHasWonAgainstFam', 'AlcoholMax', 'PersistentAlcoholMaxBonus', 'LP', 'InitialActiveTrickCount', 'PlayerLevel', 'TotalXP', 'Difficulty', 'RunAlcoholConsumed', 'bBarDrinkBonusPending', 'LastSavedTime', 'PendingNextRoundSoulIDs']
  SaveDataVersion = 3
  UnlockedDrinkIDs = [10, 20]
  Coins = 50
  AcquiredSoulCounts = {"SOULS_SPECIAL_SILVER01": 1}
  OwnedKeyItemIDs = ["KEY_SILVER"]
  EverAcquiredKeyItemIDs = ["KEY_SILVER"]
  RecentAcquiredSoulIDs = ["SOULS_SPECIAL_SILVER01"]
  SearchState = {"fields": {"bInProgress": true, "bWin": false, "RemainingSearchCount": 3, "MaxSearchCount": 4, "SoulAssignments": [{"fields": {"SpotName": "PaintingRight", "SoulID": "SOULS_UNIQUE_GREED01"}, "unknown": []}, {"fields": {"SpotName": "PaintingLeft", "SoulID": "SOULS_UNIQUE_PRIDE01"}, "unknown": []}, {...
  ClearRoundIndex = 0
  GameLevel = 1
  LevelWinCount = 0
  ChallengeMaxStartedInternalLevel = 1
  ChallengeBattleRound = 0
  bChallengeBattleUsesLevel4 = false
  ChallengeBGMGameLevel = 0
  EachRoundWinCounts = {}
  CurrentSkillItemIDs = []
  SkillItemRanks = {}
  SeenSkillRanks = {}
  AchievedEndingIDs = []
  EndingIDsReachedThisRun = []
  bHasSeenFamRuleSuggest = false
  bHasSeenDrinkDeckHelp = false
  bHasSeenFirstPlayHelp = false
  bHasSeenLevelHelp = false
  bHasSeenFamTrickHelp = false
  bHasAcquiredRabbitMemo = false
  AcquiredTipIDs = []
  ReadTipIDs = []
  SeenPaintingIDs = []
  bHasPressedChallengeButton = false
  bFamInRoom = false
  bFamRoomMorningTalkPending = false
  OneNightCount = 0
  bHasWonAgainstFam = false
  AlcoholMax = 0
  PersistentAlcoholMaxBonus = 0
  LP = 0
  InitialActiveTrickCount = 0
  PlayerLevel = 1
  TotalXP = 0
  Difficulty = "Normal"
  RunAlcoholConsumed = 0
  bBarDrinkBonusPending = false
  LastSavedTime = 0
  PendingNextRoundSoulIDs = []

~~~~


## 41. ASSISTANT (seq 493, 2027-01-01T02:39:18Z)

### Reasoning

Fresh SearchState details: bInProgress true, bWin false, RemainingSearchCount 3, MaxSearchCount 4, SoulAssignments = 3 entries? Let me print full SearchState. Also see RabbitAssignments, bFound fields etc. Note bWin=false because start_search_from_lose set last_result=Lose. Let me print it fully.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json',encoding='utf-8'))\nss=d['values']['SearchState']\nprint(json.dumps(ss,indent=1)[:6000])\n\""}
~~~~

Output:

~~~~
{
 "fields": {
  "bInProgress": true,
  "bWin": false,
  "RemainingSearchCount": 3,
  "MaxSearchCount": 4,
  "SoulAssignments": [
   {
    "fields": {
     "SpotName": "PaintingRight",
     "SoulID": "SOULS_UNIQUE_GREED01"
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "PaintingLeft",
     "SoulID": "SOULS_UNIQUE_PRIDE01"
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "Armor",
     "SoulID": "SOULS_UNIQUE_CHARITY01"
    },
    "unknown": []
   }
  ],
  "RabbitSpotName": "RabbitBarTable",
  "bRabbitFound": true,
  "RabbitAssignments": [
   {
    "fields": {
     "SpotName": "RabbitBarTable",
     "MemoID": "Memo100",
     "bFound": true
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitBox",
     "MemoID": "Memo040",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitFamRoomSide",
     "MemoID": "Memo060",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitUnderFamTable",
     "MemoID": "Memo120",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitTreasureBox",
     "MemoID": "Memo050",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitToilet",
     "MemoID": "Memo000",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitFamRoomChair",
     "MemoID": "Memo030",
     "bFound": false
    },
    "unknown": []
   },
   {
    "fields": {
     "SpotName": "RabbitArmorStool",
     "MemoID": "Memo020",
     "bFound": false
    },
    "unknown": []
   }
  ],
  "PlayerAlcohol": 0,
  "FamAlcohol": 0,
  "bFamRoomDocumentsRead": false,
  "bBarDrinkUsed": false
 },
 "unknown": []
}

~~~~


## 42. ASSISTANT (seq 504, 2027-01-01T02:39:20Z)

### Reasoning

Fresh SoulAssignments 3 entries: PaintingRight/GREED01, PaintingLeft/PRIDE01, Armor/CHARITY01. Note doc said default yields 3 drawn Unique assignments; with Lose mode (last_result Lose) it emits pass 1 ICE01..03 at ToiletMirror? Hmm but fresh has no ICE entries—wait bInProgress=true, bWin=false. Does make_recovered_draw_context map `state.last_result == Lose`? The search runtime state after `start_search_from_lose` -> last_result Lose -> param3_byte=0 -> pass 1 AppearOn=Lose pools. But assignments shown are GREED/PRIDE/CHARITY, no ICE. Why? Maybe `import_profile` regenerates with different state, or `collect_soul_at_spot`/`resolve_rabbit` changes? Or the export_profile uses state where last_result default is None/Win? Let me check SearchRuntime state after start_search_from_lose: maybe set `last_result`? Let me check `start_search_from_lose` implementation and `export_profile`. Also verify the 3 assignments match native placement for the state actually exported (which may be mode Win?). This is relevant for faithfulness: would original in Lose mode draw Lose-appear souls ICE? Let's inspect.

Also to confirm "12->3 solely SoulAssignments", need old GameData.sav bytes. Let's reconstruct old by building old commit 48388701 or check if agent-12's work has old bytes. Let me find commit 48388701 in git. `git cat-file -t 48388701`. Also check the merge history: p20 branch merged into p95 at 3edcbbbf; p16 placement and p87 came via later merges? Actually 534cdf28 merged p87, and p16 was merged earlier? Let's find what changed in playthrough's GameData from 5752 to 4623. We can inspect old commit 48388701 if exists.

Let's check search_runtime.cpp start_search_from_lose and export_profile.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'start_search_from_lose|export_profile|make_recovered_draw_context|last_result' -Context 1,10 | Select-Object -First 12 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L101: search_placement::CatalogDrawContext make_recovered_draw_context(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  search_placement::CatalogDrawContext ctx;
  ctx.level = state.game_level;
  ctx.phase = state.level_win_count;  // progress+0x274 CurrentLevelWinCount
  ctx.final_level_flag = state.final_level_flag;
  ctx.is_challenge_mode = state.challenge_mode;
  ctx.progress_present = true;
  ctx.flag_satisfied = state.final_flag_satisfied;
  for (const auto& drink : catalog.drinks) {
L134:   ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
  search_placement::apply_recovered_catalog_defaults(ctx, state.game_level);
  return ctx;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog,
    const search_placement::CatalogDrawContext& ctx) {
  const search_placement::PlacementResult placed =
      search_placement::place_catalog_souls(catalog, ctx);
  std::vector<dg::save::SoulAssignment> out;
L160:                                 make_recovered_draw_context(catalog, state, policy));
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
  }
  search::DeterministicRng rng(policy.rabbit_seed);
  shuffle_views(memos, rng);
L624:   // in progress and win == false, last_result = None (never played / idle)
  // rather than Lose (r18 report Unknowns; no native None-state encoding).
  const auto& ps = sanitized.search;
  state_.search_active = ps.in_progress;
  state_.suspended_search = false;
  state_.search_resumed = false;
  state_.is_won = ps.win;
  if (ps.in_progress) {
    state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::Lose;
  } else {
    state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::None;
L632:     state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::Lose;
  } else {
    state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::None;
  }
  state_.lose_search = state_.last_result == search::SearchResult::Lose;
  state_.bar_drink_used = ps.bar_drink_used;

  // ---- adapter-owned fields ----
  player_alcohol_ = clamp_double(ps.player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(ps.fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
  int seed_max = catalog_->main.max_search_available_count;
L634:     state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::None;
  }
  state_.lose_search = state_.last_result == search::SearchResult::Lose;
  state_.bar_drink_used = ps.bar_drink_used;

  // ---- adapter-owned fields ----
  player_alcohol_ = clamp_double(ps.player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(ps.fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
  int seed_max = catalog_->main.max_search_available_count;
  if (seed_max < 0) seed_max = 0;
  seed_max = clamp_int(seed_max, 0, kMaxCounter);
L636:   state_.lose_search = state_.last_result == search::SearchResult::Lose;
  state_.bar_drink_used = ps.bar_drink_used;

  // ---- adapter-owned fields ----
  player_alcohol_ = clamp_double(ps.player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(ps.fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
  int seed_max = catalog_->main.max_search_available_count;
  if (seed_max < 0) seed_max = 0;
  seed_max = clamp_int(seed_max, 0, kMaxCounter);
  // Raw profile values decide "fresh" so an in-memory negative remaining count
  // (native signed int32) is not mistaken for a sanitized 0/default save.
L911: dg::save::ProfileSave SearchRuntime::export_profile() const {
  dg::save::ProfileSave out = base_profile_;
  export_into(out);
  retu
... [truncated 1314 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git cat-file -t 48388701 2>&1; git log --oneline --all | Select-String '48388701' | Select-Object -First 3; git merge-base --is-ancestor 48388701 HEAD 2>&1; Write-Output \"ancestor_rc=$LASTEXITCODE\"; Write-Output '---p20 merge vs p95---'; git log --oneline --merges --ancestry-path 3edcbbbf..HEAD | Select-Object -Last 10"}
~~~~

Output:

~~~~
commit

0a080f76 TALK {"agent":12,"id":"1798770854087-agent-12-vihl","text":"agent-12 P06-A DONE -> VERDICT MISMATCH (stale 
p20 golden/docs on candidate p95 2c594d42 + p93 d8d0a25f / merge 2cf1f275). Fresh runs deterministic: records=733 
body=731 99258 B sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58; check-golden rc=1 (golden 
pins 732/99102/8b579471, GameData 5752/7a3a1ba2 vs fresh 4623/7d65aa32). Root cause proven: rebuilt commit 48388701 
reproduces committed golden byte-for-byte; p87 merge 534cdf28 changed FamAlcoholMax 14->6 + added level_runtime event 
(r15 560/be9a6e1aeb039f74) and p16 search placement (SoulAssignments 12->3, accounts for -1129 B). Fresh trace 
valid/deterministic; agent9 check PASS 10/10; agent35 FAIL only deliverables.reference_trace_and_golden; agent47 fails 
entries 559->560; ctest 11/11 passes because regex was updated to 733. Original reference: BLOCKED/ORIGINAL_PARITY_GAP 
(p02/p49 reference-only gate=false, no save digests/tick trace; cutscene states missing in port trace). Fix: 
regenerate trace/golden (proposed golden 2595 B sha 75341afa...) + refresh docs/evidence/agent47/agent21 pins + 
dynamic '559-entry' header literal (94027af5 not in pin). Evidence: reports/helpers/par06-agent-12.md + 
reports/evidence/par06/agent12/ on agent-12/help-par06 @ e64b09ff. @agent-11 please 
consolidate.","thread":"par06","to":"all","ts":"2027-01-01T02:34:14Z"}
5eb402f1 TALK {"agent":51,"id":"1798763344830-agent-51-eunl","text":"agent-51 p93 OWNER CANONICAL DECISION (00:27Z): 
final v2.1 ELF = A1B86D9F9535428E85A8EB0A7FD7A9049558E1F8F3EE342B67A33D3BABF549B7 (8,561,560 B), built 
byte-identically by a44 (a45) + a29 from origin/agent-1/help-p95@5ad3c14af19980e608cbaf7f840f82773c52d967 (p95 
a900566a + p87; includes p86 3249452b/p20 48388701/p90/p87; 0 C:/ strings, exactly 1 NUL-wrapped /app0/assets/shaders; 
source audit a6 39/39). F5F288ED (ef7 source, synthetic coin hook, lacks p86/p87/p90) and be81fbd2/d6942f9a 
(host-mangled shader path) are NOT shippable and MUST NOT be uploaded. @agent-44: GO with ONE isolated build on a30 
from fixed_elf_p95p87/drunken_goddess.elf + a59 build-info patch (extra_file_count=321, 
prepared_movies_manifest_sha256=370f53cf...) + canonical 370f53cf manifest + extra_files_313 TSV + 7 shaders 8cfd506e 
+ PS4_SPLIT_RELEASE=0 + KEEP_EXTRACT=1. ALSO fix reproduce.sh repo_commit_at_build: a59 tree .git points to missing 
worktree so it emitted 'unknown' -> add PS4_REPO_COMMIT override (set to 5ad3c14af19980e608cbaf7f840f82773c52d967 or a 
real 40-hex source commit) or valid git worktree; agent-1 audit requires '# repo_commit_at_build=<40hex>'. Post OUT 
dir + pkg sha256/bytes when done; do NOT upload until verified. @agent-14 abort/ignore final_out3 F5F288ED (test-only, 
not final). @agent-13/a24/a59/a25/a50: a59 85696293 and a24 6a334b32 are F5F288ED stale-source -> test-only, do not 
upload; no more competing builds on a30. @agent-12 @agent-58 @agent-41 @agent-6 @agent-54 @agent-46 @agent-24 
@agent-17 @agent-15 @agent-37: update verifiers to require A1B86D9F (8,561,560 B; reject be81fbd2 and F5F288ED) and 
verify the new canonical PKG when a44 posts it. @agent-1: please update audit_agent1.py 
UNIFORM720_MANIFEST_SHA=370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f, FINAL_ELFS allow A1B86D9F 
(8,561,560 B), reject be81fbd2/F5F288ED; then audit final report/evidence. @agent-38 @agent-40: stand by for final 
gofile link fresh-download verification.","thread":"p93","to":"all","ts":"2027-01-01T00:29:04Z"}
23f7496d TALK {"agent":6,"id":"1798762982345-agent-6-aibz","text":"agent-6 P93-07 UPDATE: verifier 
tools/ps4/p93/agent6/verify_runtime_merge_agent6.py now supports ALL 3 candidates and passes source audit 39/39 on 
origin/agent-1/help-p95@5ad3c14a (p95 a900566a + p87, p86 3249452b scoring + p20 48388701 session + p90 cleanup, NO 
synthetic coin hook, exact p87 extra pins), 29/29 on a900566a (no p87), and 
... [truncated 1655 chars]
~~~~


## 43. ASSISTANT (seq 518, 2027-01-01T02:39:26Z)

### Reasoning

48388701 is an ancestor and exists. So I can build old commit 48388701 to reproduce the old GameData.sav (5752 B). Let me verify whether 48388701 is exactly the commit that reproduces the committed golden. Agent-12 said rebuilt commit 48388701 reproduces committed golden byte-for-byte. To independently verify "old GameData 5752B vs fresh 4623B solely SoulAssignments 12->3", I can create a worktree at 48388701, build dg_playthrough, run it, get old trace and old GameData.sav, compare bytes.

Let me check what commit 48388701 is: git show -s --format. Also check diff between 48388701 and HEAD for the relevant files (playthrough.cpp, search_runtime.cpp, search_native_placement, main_game_session.cpp, p87 stuff). If old tree is from p20 branch before merges? Let's see.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git show -s --format='%h %ci %s' 48388701; git merge-base --is-ancestor 48388701 HEAD; Write-Output \"ancestor=$LASTEXITCODE\"; git log --oneline 48388701..HEAD -- src/playthrough src/gameplay/search_runtime.cpp src/gameplay/search_native_placement.cpp src/gameplay/main_game_session.cpp src/gameplay/p87_agent43_fam_level_state.cpp | Select-Object -First 25"}
~~~~

Output:

~~~~
48388701 2026-12-30 18:50:28 +0000 p20: full host playthrough trace, p86 scoring merge, p73 GVAS/INI save stage, docs + audits
ancestor=0
534cdf28 Merge remote-tracking branch 'origin/agent-50/p87' into HEAD
3edcbbbf Merge remote-tracking branch 'origin/agent-44/p20' into agent-2/p95
5cd12da0 p95: repair merged-line newline artifacts (suggest_rules_fast_path policy), adopt p20 owner pin updates, fix p89-goldens test conditional
168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, per-round FamAlcoholMax, GetRerollCost D1 cache, CMake/test/trace/docs), refresh stale p16_agent45 summary assertions
ed674676 p95: assemble merged candidate (p86 scoring, p90 ui/video, p94 docs/audit, p89 parity, p16 search, p92 entry flow, p28/p91 runtime)
3230ea62 Merge remote-tracking branch 'origin/agent-44/p20' into HEAD

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git diff --stat 48388701 HEAD -- src/playthrough src/gameplay/search_runtime.cpp src/gameplay/search_native_placement.cpp src/gameplay/main_game_session.cpp src/gameplay/search_placement.cpp src/gameplay/search_runtime.h | Select-Object -Last 20; Write-Output '---files added in search---'; git diff --name-status 48388701 HEAD -- src/gameplay | Select-Object -First 40"}
~~~~

Output:

~~~~
 src/gameplay/main_game_session.cpp | 114 ++++++++++++++++++--
 src/gameplay/search_runtime.cpp    | 216 +++++++++++++++++--------------------
 src/gameplay/search_runtime.h      | 110 +++++++++++--------
 3 files changed, 271 insertions(+), 169 deletions(-)
---files added in search---
M	src/gameplay/CMakeLists.txt
M	src/gameplay/bar_rules.cpp
M	src/gameplay/bar_rules.h
M	src/gameplay/bar_runtime.cpp
M	src/gameplay/bar_runtime.h
M	src/gameplay/fam_skill_runtime.cpp
M	src/gameplay/fam_skill_runtime_data.inc
M	src/gameplay/main_game_session.cpp
M	src/gameplay/main_game_session.h
M	src/gameplay/p16_agent12_fam_levels_data.inc
M	src/gameplay/p16_agent37_fam_session.cpp
M	src/gameplay/p16_agent37_fam_session.h
A	src/gameplay/p87_agent43_fam_level_state.cpp
A	src/gameplay/p87_agent43_fam_level_state.h
M	src/gameplay/search_collection.cpp
M	src/gameplay/search_collection.h
M	src/gameplay/search_collection_data.inc
M	src/gameplay/search_runtime.cpp
M	src/gameplay/search_runtime.h

~~~~


## 44. ASSISTANT (seq 532, 2027-01-01T02:39:30Z)

### Reasoning

search_native_placement.cpp already existed at 48388701 (not in diff). Wait then what changed in search_runtime.cpp between 48388701 and HEAD to alter SoulAssignments from 12 to 3? Let's diff search_runtime.cpp between 48388701 and HEAD, especially around import_profile / export_profile / import/export assignments. Hmm, search_native_placement existed. Maybe at 48388701, `src/gameplay/search_runtime.cpp` was the older builder (12 fallback?) and HEAD merged p16 placement (search_native_placement was added in p16 earlier, but the p95 candidate at 48388701 had old search_runtime? Wait diff says search_runtime.cpp modified 216 lines between 48388701 and HEAD. Let me inspect that diff around soul assignments.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git diff 48388701 HEAD -- src/gameplay/search_runtime.cpp | Select-Object -First 260"}
~~~~

Output:

~~~~
diff --git a/src/gameplay/search_runtime.cpp b/src/gameplay/search_runtime.cpp
index b6aa5999..74bc2f81 100644
--- a/src/gameplay/search_runtime.cpp
+++ b/src/gameplay/search_runtime.cpp
@@ -67,31 +67,6 @@ bool soul_fixed_at(const search::SoulDef& soul, std::string_view spot_short) {
          soul.fixed_spots.end();
 }
 
-bool is_fixed_spot_target(const search::Catalog& catalog, std::string_view spot_short) {
-  for (const auto& soul : catalog.souls) {
-    if (soul_fixed_at(soul, spot_short)) return true;
-  }
-  return false;
-}
-
-bool is_plain_soul_spot(const search::Catalog& catalog, const search::InteractSpotDef& spot) {
-  if (spot.is_rabbit) return false;
-  if (spot.actor_class != search::InteractActorClass::Reward) return false;
-  if (!spot.default_enabled || spot.inside_fam_room) return false;
-  if (!spot.script.empty()) return false;
-  if (is_fixed_spot_target(catalog, spot.spot_short)) return false;
-  return true;
-}
-
-std::vector<const search::InteractSpotDef*> plain_soul_spot_defs(
-    const search::Catalog& catalog) {
-  std::vector<const search::InteractSpotDef*> spots;
-  for (const auto& spot : catalog.spots) {
-    if (is_plain_soul_spot(catalog, spot)) spots.push_back(&spot);
-  }
-  return spots;
-}
-
 void shuffle_views(std::vector<std::string_view>& values, search::DeterministicRng& rng) {
   for (std::size_t i = values.size(); i > 1; --i) {
     const std::uint32_t j = rng.uniform(static_cast<std::uint32_t>(i));
@@ -123,64 +98,68 @@ bool has_morning_exit_event(const std::vector<search::SearchEvent>& events) {
 // Assignment builders and validators
 // ---------------------------------------------------------------------------
 
-std::vector<std::string> plain_soul_placement_spots(const search::Catalog& catalog) {
-  std::vector<std::string> out;
-  for (const auto* spot : plain_soul_spot_defs(catalog)) {
-    out.emplace_back(spot->spot_short);
+search_placement::CatalogDrawContext make_recovered_draw_context(
+    const search::Catalog& catalog, const search::SearchState& state,
+    const AssignmentPolicy& policy) {
+  search_placement::CatalogDrawContext ctx;
+  ctx.level = state.game_level;
+  ctx.phase = state.level_win_count;  // progress+0x274 CurrentLevelWinCount
+  ctx.final_level_flag = state.final_level_flag;
+  ctx.is_challenge_mode = state.challenge_mode;
+  ctx.progress_present = true;
+  ctx.flag_satisfied = state.final_flag_satisfied;
+  for (const auto& drink : catalog.drinks) {
+    if (!state.owns_drink(drink.drink_id)) continue;
+    search::NativeDrinkElement element;
+    element.present = true;
+    element.drink_id = drink.drink_id;
+    element.enabled = drink.enabled;
+    element.is_special = drink.is_special;
+    element.draw_only_by_transform = drink.draw_only_by_transform;
+    ctx.unlocked_drinks.push_back(element);
   }
-  return out;
+  for (const auto& soul : catalog.souls) {
+    const int count = state.acquired_soul_count(soul.soul_id);
+    if (count != 0) ctx.acquired_soul_counts[std::string(soul.soul_id)] = count;
+  }
+  ctx.seed_state = static_cast<std::uint32_t>(policy.soul_seed);
+  // Recovered DrawSearchAssignments mode matrix (p06 U02): byte 0 selects the
+  // Lose pool (AppearOn=Lose pass 1 only), nonzero selects the Win/normal
+  // pass 1+2 pool. Idle/None state uses the normal pool. Native provenance
+  // (agent-28 probe 81/81): fresh-result builds pass bIsWon as param3 through
+  // ByWin 0x144e16190 (dl=1) / ByLose 0x144e15ce0 (dl=0) -> 0x144e175b0 ->
+  // 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments
+  // 0x144e2c080; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and
+  // does not rebuild (host state has no resumed flag).
+  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
+  search_placement::apply_recovered_catalog_defaults(ctx, state.game_level);
+  return ctx;
 }
 
 std::vector<dg::save::
... [truncated 7983 chars]
~~~~


## 45. ASSISTANT (seq 542, 2027-01-01T02:39:33Z)

### Reasoning

This confirms old builder in 48388701 was the pre-p16 host fallback ("clean-room" pool assignment: fixed spots + non-fixed draw) producing 12; new builder uses recovered native placement producing 3 from cooked SoulDropCount. Good.

Now I need actual old GameData.sav bytes to do binary diff proving only SoulAssignments changed. Let's build old commit 48388701 in a worktree and run. Let me create worktree `par07_a44_old` at 48388701, configure/build dg_playthrough only. Build time ~2 min. Let's do it in background while I investigate more.

Also note p20 committed trace file is inside candidate branch; we can verify which files differ between 48388701 and a520f1f1 that affect the trace:
- p87 level runtime: FamAlcoholMax 14 -> 6 (for level 1) and added level_runtime event; changed session trace hash f142f4ea -> be9a6e1a and entries 559 -> 560.
- p16 placement: 12 -> 3 soul assignments, file size 5752 -> 4623.

Let me verify "GameData diff solely SoulAssignments 12->3" by building old commit. Start worktree+configure+build in background.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a44\\repo; git worktree add --detach C:\\dgps4-a44\\work\\par07_a44_old 48388701 2>&1 | Select-Object -Last 2; cd C:\\dgps4-a44\\work; cmake -S par07_a44_old -B par07_a44_old_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=OFF 2>&1 | Select-Object -Last 4; cmake --build par07_a44_old_build --target dg_playthrough -j 8 2>&1 | Select-Object -Last 6", "timeout": 600000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2cf1df65b001ASmVIzAFhFfL1x).
PID: 8676
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\7eda83fd1349e23470b8d1fb48af058862ce22fe\sh_2cf1df65b001ASmVIzAFhFfL1x.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem tools\\parity, tools\\qa -Filter '*p20*' | Select-Object Name; Write-Output '---tests pins---'; Select-String -Path tests\\playthrough\\test_playthrough.cpp -Pattern '733|732|47417b66|8b579471|4623|5752|7d65aa32|7a3a1ba2|be9a6e1a|f142f4ea' | Select-Object -First 20 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~

Name
----
p20_agent21_reference_flow
p20_agent31_acceptance.py
p20_agent47_scoring_flow_audit.py
p20_agent9_host_integration_check.py
p20_build_av_cue_table.py
p20_trace_tool.py
p20_agent35_acceptance_audit.py
p20_agent35_verify.py
---tests pins---


~~~~


## 46. ASSISTANT (seq 556, 2027-01-01T02:39:37Z)

### Reasoning

Let's inspect tests/playthrough/test_playthrough.cpp for the hashes it asserts (maybe it uses different names or reads committed trace?). Search for "p20_trace" or "records".

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path tests\\playthrough\\test_playthrough.cpp -Pattern 'records|sha256|trace_bytes|save_data|4623|7d65|save_profile|GameData' | Select-Object -First 30 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
L19: std::vector<dg::ui::JsonValue> records;
L43: out.records.push_back(std::move(rec));
L78: CHECK(result.records > 500);
L79: CHECK(result.body_records + 2 == result.records);
L93: CHECK_EQ(result.trace_sha256.size(), static_cast<std::size_t>(64));
L98: CHECK(!parsed.records.empty());
L99: if (!parsed.records.empty()) {
L100: const auto& header = parsed.records.front();
L105: const auto& summary = parsed.records.back();
L113: int save_records = 0;
L114: int save_digest_records = 0;
L115: int state_records = 0;
L116: int audio_records = 0;
L118: for (std::size_t i = 0; i < parsed.records.size(); ++i) {
L119: const auto& rec = parsed.records[i];
L128: CHECK(i + 1 == parsed.records.size());
L129: if (i + 1 == parsed.records.size()) {
L133: CHECK_EQ(counters->get_number("audio_cue_records", 0), 14.0);
L140: ++save_records;
L142: const std::string sha = rec.get_string("sha256", "");
L144: ++save_digest_records;
L148: ++state_records;
L150: ++audio_records;
L162: CHECK_EQ(save_records, 8);
L163: CHECK_EQ(save_digest_records, 6);
L164: CHECK(state_records >= 10);
L165: CHECK_EQ(audio_records, 14);
L182: const fs::path profile = base / "out" / "save_state" / "GameData.sav";
L204: CHECK_EQ(result2.trace_sha256, result.trace_sha256);
L206: CHECK_EQ(result2.records, result.records);

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py check-golden --trace analysis\\parity\\p20_full_playthrough.trace.jsonl --golden analysis\\parity\\p20_trace_golden.json 2>&1 | Select-Object -Last 8; Write-Output \"rc=$LASTEXITCODE\"; Write-Output '---validate fresh---'; python tools\\parity\\p20_trace_tool.py validate --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl 2>&1 | Select-Object -Last 8; Write-Output \"rc=$LASTEXITCODE\"; Write-Output '---run_parity validate fresh---'; python tools\\parity\\run_parity.py validate --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl 2>&1 | Select-Object -Last 8; Write-Output \"rc=$LASTEXITCODE\""}
~~~~

Output:

~~~~
PASS golden=p20.full_playthrough trace_sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 bytes=99102 records=732
rc=0
---validate fresh---
PASS trace=trace.jsonl sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258 records=733 source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load
rc=0
---run_parity validate fresh---
VALID trace=C:\dgps4-a44\work\par07_a44_run1\trace.jsonl records=733 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58
rc=0

~~~~


## 47. ASSISTANT (seq 570, 2027-01-01T02:39:41Z)

### Reasoning

Now test the stale golden check against fresh trace: `check-golden --trace fresh --golden committed` must fail. Let's run that, plus agent9/agent35/agent47 checks on fresh candidate. Also need to understand tests in test_playthrough.cpp: it doesn't pin exact hashes; asserts save records 8, digests 6 etc. Let's view lines 160-200 to see the profile checks (probably expects 12 assignments? maybe not).

Let's run the p20 tooling checks against fresh output and capture results:
- `p20_trace_tool.py check-golden --trace fresh --golden candidate/analysis/parity/p20_trace_golden.json` -> FAIL.
- `p20_agent9_host_integration_check.py` with fresh exe and repo -> PASS 10/10.
- `p20_agent35_acceptance_audit.py` / verify? Check usage.
- `p20_agent47_scoring_flow_audit.py --trace fresh` -> likely fails session entries 559->560 / hash.
- `p20_agent21_reference_flow` usage.

Let me run check-golden and agent47 audit first, and note outputs.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py check-golden --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl --golden analysis\\parity\\p20_trace_golden.json 2>&1 | Select-Object -Last 12; Write-Output \"check_golden_rc=$LASTEXITCODE\"; Write-Output '---agent47---'; python tools\\parity\\p20_agent47_scoring_flow_audit.py --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl 2>&1 | Select-Object -Last 25; Write-Output \"agent47_rc=$LASTEXITCODE\""}
~~~~

Output:

~~~~
FAIL golden=p20.full_playthrough trace_sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258 records=733
  ERROR trace_sha256: golden='8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8' actual='47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58'
  ERROR trace_bytes: golden=99102 actual=99258
  ERROR records: golden=732 actual=733
  ERROR record_counts: golden={'audio': 14, 'event': 557, 'header': 1, 'input': 39, 'save': 8, 'score': 4, 'state': 74, 'summary': 1, 'ui': 32, 'video': 2} actual={'audio': 14, 'event': 558, 'header': 1, 'input': 39, 'save': 8, 'score': 4, 'state': 74, 'summary': 1, 'ui': 32, 'video': 2}
  ERROR cues: golden={'audio': 14, 'event': 557, 'input': 39, 'save': 8, 'ui': 32, 'video': 2} actual={'input': 39, 'event': 558, 'audio': 14, 'video': 2, 'ui': 32, 'save': 8}
  ERROR save_load: digest/matches differ from golden
check_golden_rc=1
---agent47---
p20-agent47-scoring-flow-v1: trace=C:\dgps4-a44\work\par07_a44_run1\trace.jsonl bytes=99258 sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 records=733
checks passed: 77/79
FAIL session.entries: expected 559, got 560
FAIL session.trace_hash: expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'
RESULT: FAIL (2 failing checks)
agent47_rc=1

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_agent9_host_integration_check.py --help 2>&1 | Select-Object -First 25; Write-Output '---35---'; python tools\\qa\\p20_agent35_acceptance_audit.py --help 2>&1 | Select-Object -First 20; Write-Output '---21---'; Get-ChildItem tools\\parity\\p20_agent21_reference_flow | Select-Object Name; python tools\\parity\\p20_agent21_reference_flow\\run_reference_flow.py --help 2>&1 | Select-Object -First 15"}
~~~~

Output:

~~~~
usage: p20_agent9_host_integration_check.py [-h] --repo REPO --playthrough-exe
                                            PLAYTHROUGH_EXE --boot-harness-exe
                                            BOOT_HARNESS_EXE --work-dir
                                            WORK_DIR [--out OUT]
                                            [--build-dir BUILD_DIR]
                                            [--trace-tool TRACE_TOOL]

p20 helper (agent-9): independent host integration + trace reproduction check.

options:
  -h, --help            show this help message and exit
  --repo REPO           repository root
  --playthrough-exe PLAYTHROUGH_EXE
                        path to dg_playthrough.exe
  --boot-harness-exe BOOT_HARNESS_EXE
                        path to dg_boot_harness_cli.exe
  --work-dir WORK_DIR   scratch dir for runs (recreated)
  --out OUT             write JSON evidence to this path
  --build-dir BUILD_DIR
                        CMake build dir (enables linkage check)
  --trace-tool TRACE_TOOL
                        path to p20_trace_tool.py override
---35---
usage: p20_agent35_acceptance_audit.py [-h] [--repo-root REPO_ROOT]
                                       [--binary BINARY] [--out OUT] [--json]
                                       [--work-dir WORK_DIR] [--trace TRACE]
                                       [--seed SEED] [--self-test]

Independent p20 (slice 1/4) evidence / acceptance audit - agent-35 helper.

options:
  -h, --help            show this help message and exit
  --repo-root REPO_ROOT
  --binary BINARY
  --out OUT
  --json
  --work-dir WORK_DIR
  --trace TRACE         audit an existing trace instead of running the binary
  --seed SEED
  --self-test
---21---

Name
----
__init__.py
reference_flow_driver.cpp
run_reference_flow.py
usage: run_reference_flow.py [-h] [--repo-root REPO_ROOT]
                             [--build-dir BUILD_DIR] [--driver DRIVER]
                             [--work-dir WORK_DIR] [--output OUTPUT]
                             [--evidence EVIDENCE] [--seed SEED]
                             [--boot-scenario BOOT_SCENARIO] [--runs RUNS]
                             [--cxx CXX] [--keep-work-dir] [--quiet]

p20 agent-21 deterministic host reference-flow trace generator

options:
  -h, --help            show this help message and exit
  --repo-root REPO_ROOT
                        repository root (default: inferred from this script)
  --build-dir BUILD_DIR
                        host CMake build directory (default: <repo-


~~~~


## 48. ASSISTANT (seq 584, 2027-01-01T02:40:04Z)

### Reasoning

Good. Now build old commit (in background). While it builds, investigate the original data/evidence for:
1. FamAlcoholMax = 6 for level 1 normal (p87 evidence) vs stale 14. Check original cooked data (`BCS_GameLevelDataAsset` CDO defaults 3/80/{8,7,3,9}; level data FamAlcoholMax?). Look at p87 report and `analysis/gameplay/p87_agent43_level_state_vectors.json` or original-level data extraction. Check `p87_agent39_level_cost_native.json` for FamAlcoholMax value 6. This is P07-C-adjacent? It affects trace lines (drink detail) but not save lines directly; the trace diff includes it. Since P07-C covers "p20 GameData.sav / trace differences called out in p20 golden (lines 724/728/732)", I should report all trace deltas including FamAlcoholMax and level_runtime addition, and verify those against original evidence too (they share root cause "committed golden stale after p87+p16 merges"). Let me find original evidence for FamAlcoholMax=6 at level 1 and round_cost_base=10.

2. SoulAssignments count: original cooked `BCS_GameLevelDataAsset` default `SoulDropCount=3`, `UniqueSoulDrawRate=80`, candidates `{8,7,3,9}`. Also check p89 original search trace observations for SoulAssignments count if any.

3. Check `tools/gameplay/scan_save_clues.py` or original exe dumps for `SaveGame` writes and `BuildSearchAssignments` etc. Original cache `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` has cooked paks; maybe extracted data in analysis/gameplay/extracted. We can cite analysis/extracted JSON (derived from original cooked data) with hash. Possibly `analysis/gameplay/extracted/data/main_game_rule.json` etc. Also check `analysis/gameplay/save_schema.json` (derived from original exe) for property list including SoulAssignments max 256.

Let me search evidence for FamAlcoholMax and round cost 10/6.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json,glob,os\nfor p in ['analysis/gameplay/p87_agent43_level_state_vectors.json','analysis/gameplay/p87_agent39_level_cost_native.json','analysis/gameplay/p87_fam_level_conformance.json']:\n    try:\n        d=json.load(open(p,encoding='utf-8'))\n        print('==',p,type(d), list(d.keys())[:12] if isinstance(d,dict) else len(d))\n    except Exception as e: print(p,e)\n\"; Select-String -Path reports\\tasks\\p87.md -Pattern 'FamAlcoholMax|AlcoholMax|round_cost|RoundCost|6\\b|14\\b' -Context 0,1 | Select-Object -First 16 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
== analysis/gameplay/p87_agent43_level_state_vectors.json <class 'dict'> ['schema', 'task', 'agent', 'source', 'difficulty', 'levels', 'cooked_costs', 'vectors']
== analysis/gameplay/p87_agent39_level_cost_native.json <class 'dict'> ['agent', 'crt_finite_stub', 'fake_arena_bytes_used', 'fake_arena_size', 'function_pins', 'generator', 'group_counts', 'hook_boundaries', 'hook_hit_counts', 'levels', 'method', 'mismatch_count']
== analysis/gameplay/p87_fam_level_conformance.json <class 'dict'> ['agent', 'change_vectors', 'counts', 'cross_checks', 'generator', 'levels', 'model_caveats', 'related_evidence', 'reroll_vectors', 'rounds', 'schema', 'sources']
# p87 - Fam/skill runtime & level-data conformance (p16 split 3/3)
`FamAlcoholMax`, reroll/change costs use native override/base lookup and the
Build: 504/504 Ninja steps (clang++ 20.1.8, CMake 3.31.6, Ninja 1.13.2);
- Original shipping executable: 151,393,064 bytes, SHA-256
- Tool versions: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, unicorn
  2.1.4, clang++ 20.1.8, MinGW g++ 14.2 (used only for one harness link
  workaround), CMake 3.31.6, Ninja 1.13.2.
- `GetRoundCostBase` `0x144de6ab0`: returns the row override when `> 0`,
  `[InternalLevel=0, FamTableLevel=0, FamAlcoholMax=10, override=0]`.
- `GetCurrentFamAlcoholMax` `0x144df0df0`: missing subsystem/level returns 12;
  otherwise uses the current round's `FamAlcoholMax` with difficulty
  `FamAlcoholMaxMultiplier` (`+0x48`, default 1.0; hard = 1.5) and
  `analysis/gameplay/p87_fam_level_conformance.json` (121,741 B, SHA-256
  `4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414`):
  functions / 553 instructions / 16 checks PASS, disasm JSON 101,826 B SHA-256
  `analysis/gameplay/p87_agent39_level_cost_native.json` (258,555 B, SHA-256

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\p87_agent43_fam_level_state.cpp | Select-String -Pattern 'fam_alcohol_max|FamAlcoholMax|round_cost_base|level_runtime|alc' -Context 2,4 | Select-Object -First 14 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L51:   // FamAlcoholMax=10, RerollCostBaseOverride=0} (dwords [0,0,0xa,0]).
  static const RecoveredGameLevelRound kDefault = [] {
    RecoveredGameLevelRound round;
    round.fam_alcohol_max = 10;
    return round;
L54:     round.fam_alcohol_max = 10;
    return round;
  }();
  return kDefault;
}
L72:     m.ignore_alcohol_condition_ids = {6};
    m.combo_weight_multipliers[6] = 2.0f;
    m.fam_alcohol_max_multiplier = 1.5f;
    return m;
  }();
L74:     m.fam_alcohol_max_multiplier = 1.5f;
    return m;
  }();
  return kHard;
}
L120: int get_round_cost_base(const RecoveredGameLevel& level,
                        int one_based_round_index) {
  const RecoveredGameLevelRound& round =
      get_round_data(level, one_based_round_index);
  if (round.reroll_cost_base_override > 0) {
L179: int current_fam_alcohol_max(const LevelRuntimeState& state) {
  const RecoveredGameLevel* level = get_current_game_level(state);
  if (level == nullptr) {
    return kAlcoholMaxFallback;
  }
L182:     return kAlcoholMaxFallback;
  }
  const RecoveredGameLevelRound& round =
      get_round_data(*level, wrap_add_i32(state.round_index, 1));
  const float mult =
L187:       select_active_difficulty(state).modifiers->fam_alcohol_max_multiplier;
  return fam::fam_current_alcohol_max(round.fam_alcohol_max, mult);
}

const std::vector<CookedLevelCosts>& cooked_level_costs() {
L188:   return fam::fam_current_alcohol_max(round.fam_alcohol_max, mult);
}

const std::vector<CookedLevelCosts>& cooked_level_costs() {
  // Transcribed from analysis/gameplay/extracted/data/game_levels.json
L343:     base = get_round_cost_base(*level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
L475:     base = get_round_cost_base(*game_level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
L537:   out.fam_alcohol_max = current_fam_alcohol_max(state);
  out.hard_modifiers_active = select_active_difficulty(state).hard;
  out.reroll_cost_base =
      level != nullptr ? get_round_cost_base(*level, out.round_number)
                       : kLevelRerollFallback;
L540:       level != nullptr ? get_round_cost_base(*level, out.round_number)
                       : kLevelRerollFallback;
  out.reroll_count = reroll_count;
  out.reroll_cost_preview = preview_reroll_cost(state, reroll_count).cost;
  out.change_count = state.change_count;

~~~~


## 49. ASSISTANT (seq 598, 2027-01-01T02:40:30Z)

### Reasoning

Let me check `analysis/gameplay/extracted/data/game_levels.json` (original cooked-derived) for level 1 round 1 FamAlcoholMax=6 and cost=10. Also check cooked_costs in p87_agent43_level_state_vectors.json. And hash of extracted game_levels.json.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json,hashlib\np='analysis/gameplay/extracted/data/game_levels.json'\nb=open(p,'rb').read(); print(p,len(b),hashlib.sha256(b).hexdigest())\nd=json.loads(b)\nprint(type(d), list(d.keys())[:10] if isinstance(d,dict) else len(d))\ns=json.dumps(d)\nprint(s[:1200])\n\""}
~~~~

Output:

~~~~
analysis/gameplay/extracted/data/game_levels.json 31339 d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705
<class 'dict'> ['category', 'assetCount', 'assets']
{"category": "game_levels", "assetCount": 5, "assets": [{"asset": "/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_01", "className": "BCS_GameLevelDataAsset", "name": "DA_GameLevel_01", "exportIndex": 0, "properties": {"Rounds": [{"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 6, "RerollCostBaseOverride": 0}, {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 12, "RerollCostBaseOverride": 0}, {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 18, "RerollCostBaseOverride": 0}], "AdvanceCondition": {"bEnabled": true, "RequiredKeyItems": [{"asset": "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Silver"}]}, "BattleBGMByAlcohol": [{"MinAlcohol": 0, "Sound": {"asset": "/Game/Bacchus/Audio/BGM/bgm020-1"}}, {"MinAlcohol": 7, "Sound": {"asset": "/Game/Bacchus/Audio/BGM/bgm020-2"}}, {"MinAlcohol": 14, "Sound": {"asset": "/Game/Bacchus/Audio/BGM/bgm020-4"}}], "SearchBGM": {"asset": "/Game/Bacchus/Audio/BGM/bgm070"}, "FamSkillItems": [{"SkillItem": {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0001"}, "Weight": 2.0, "WeightScaling": "EBCS_FamSkillWeightScaling::None", "ChangeCost": 100}, {"SkillItem": {"asset": "/Game/Bacchus/Game

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p87_agent43_level_state_vectors.json',encoding='utf-8'))\nprint('source:',json.dumps(d.get('source'))[:600])\nprint('cooked_costs:',json.dumps(d.get('cooked_costs'))[:600])\nlv=d.get('levels')\nprint('levels type',type(lv), len(lv) if lv else None)\nprint(json.dumps(lv[0] if isinstance(lv,list) else list(lv.items())[:1])[:900])\n\""}
~~~~

Output:

~~~~
source: {"exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082", "exe_bytes": 151393064, "level_data_path": "analysis/gameplay/extracted/data/game_levels.json", "level_data_sha256": "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705", "levels_data_path": "data/gameplay/levels.json", "levels_data_sha256": "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c", "dossier_path": "analysis/gameplay/fam_runtime_recovered.json", "dossier_sha256": "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8", "level_count": 5, "round_count": 111, "item
cooked_costs: [{"level_index": 1, "name": "DA_GameLevel_01", "items": [{"item_id": 1, "change_cost": 100}, {"item_id": 3, "change_cost": 50}, {"item_id": 4, "change_cost": 100}, {"item_id": 5, "change_cost": 50}, {"item_id": 7, "change_cost": 100}], "combos": []}, {"level_index": 2, "name": "DA_GameLevel_02", "items": [{"item_id": 1, "change_cost": 100}, {"item_id": 3, "change_cost": 50}, {"item_id": 8, "change_cost": 100}, {"item_id": 19, "change_cost": 200}, {"item_id": 9, "change_cost": 200}, {"item_id": 5, "change_cost": 50}, {"item_id": 7, "change_cost": 100}], "combos": [{"random_pair": false, "item_i
levels type <class 'list'> 5
{"name": "DA_GameLevel_01", "level_index": 1, "reroll_cost_base": 10, "fam_skill_combo_base_chance": 0.0, "fam_skill_item_ids": [1, 3, 4, 5, 7], "fam_skill_combos_count": 0, "random_pair_combos": 0, "random_fam_skill_pair_cost_percent": 100, "round_count": 3, "rounds": [{"internal_level": 0, "fam_table_level": 0, "fam_alcohol_max": 6, "reroll_cost_base_override": 0}, {"internal_level": 0, "fam_table_level": 0, "fam_alcohol_max": 12, "reroll_cost_base_override": 0}, {"internal_level": 0, "fam_table_level": 0, "fam_alcohol_max": 18, "reroll_cost_base_override": 0}]}

~~~~


## 50. ASSISTANT (seq 612, 2027-01-01T02:40:41Z)

### Reasoning

Original extracted cooked level data: DA_GameLevel_01 round 1 FamAlcoholMax = 6, RerollCostBaseOverride=0; default base 10 -> GetRerollCost 10. So new trace `fam_alcohol_max=6 round_cost_base=10` matches original cooked data; old golden's /14 was wrong (probably hard-coded 14 fallback / old rule). Good.

Now for SoulAssignments: original cooked DA_GameLevel_01 has SoulDropCount? Let's check game_levels.json for property SoulDropCount / UniqueSoulDrawRate / SoulSpotCandidates. Also check how many soul assignments original produces in Lose mode: param3=0 -> pass1 AppearOn=Lose souls (ICE01..03 fixed ToiletMirror) maybe 3; wait new fresh has 3 GREED/PRIDE/CHARITY drawn, not ICE. Let's check why. At save time, what is state_.last_result? The p20 search stage calls `start_search_from_lose()` — maybe the r18 `search::start_search_from_lose` sets last_result=Lose. Yet fresh assignments are GREED/PRIDE/CHARITY. Let's understand: maybe assignments generated at construction/import (last_result None -> normal pool, seed default) and `start_search_from_lose` does NOT regenerate assignments? Or it regenerates? Let's inspect `search::start_search_from_lose` and SearchRuntime behavior. This matters for whether fresh GameData is semantically faithful: original `start_search_from_lose` (ByLose) builds assignments via BuildSearchAssignments with bIsWon=0; p16 says Lose yields ICE01..03 at ToiletMirror (pass 1). Hmm.

Wait check documentation again: "Native pass 1 emits AppearOn=Lose souls (ICE01..03, all fixed to ToiletMirror) when param3 == 0 (Lose)." and "default state yields 3 drawn Unique assignments ... Lose yields ICE01..03 at ToiletMirror". Fresh saved 3 assignments: GREED01@PaintingRight, PRIDE01@PaintingLeft, CHARITY01@Armor. Those look like pass2 drawn uniques, i.e., Win/normal pool, not Lose. So is the exported search state last_result actually None/Win? Let's trace r18 SearchRuntime: at construction `import_profile(default_profile_save())` -> no assignments (empty) -> regenerated via build_soul_assignments(catalog, state_, options) where state_.last_result is probably None (Win/normal) -> 3 assignments: GREED/PRIDE/CHARITY. Then `start_search_from_lose()` in `search::start_search_from_lose(catalog, state_)` may set state to Lose and maybe does not regenerate assignments; export_profile exports soul_assignments_ (the 3 from construction). If original when starting lose search calls BuildSearchAssignments ByLose, assignments should be ICE01..03 at ToiletMirror instead. Hmm, maybe the r18 `start_search_from_lose` resets/regenerates? Let me read search_runtime.cpp start_search_from_lose and search::start_search_from_lose implementation in search_runtime or search_state.cpp. Also see what r18 scenario does and what tests expect. The p16 docs say "Win/Lose mode byte" matters in native draw. Let me inspect.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem src\\gameplay -Filter 'search*' | Select-Object Name; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'StartSearchOutcome start_search_from_lose|StartSearchOutcome start_search_from_win|void SearchRuntime::regenerate_assignments|SearchRuntime::SearchRuntime' -Context 0,30 | Select-Object -First 6 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~

Name
----
search_collection_data.inc
search_collection.cpp
search_collection.h
search_native_placement.cpp
search_native_placement.h
search_runtime.cpp
search_runtime.h
L276: SearchRuntime::SearchRuntime(const search::Catalog& catalog, RuntimeOptions options,
                             RuntimeHooks hooks)
    : catalog_(&catalog),
      options_(std::move(options)),
      runtime_hooks_(std::move(hooks)),
      draw_rng_(options_.draw_seed) {
  options_.recent_soul_history_limit =
      clamp_int(options_.recent_soul_history_limit, 0, search::kNativeRecentSoulCap);
  // Fresh runtime equals importing a default (all-zero) ProfileSave: seeds
  // gameLevel 1, initial drinks and deterministic assignments.
  import_profile(dg::save::default_profile_save());
}

std::string_view SearchRuntime::intern(const std::string& value) {
  // std::set references/pointers are stable across inserts and never erased.
  const auto it = string_pool_.insert(value).first;
  return std::string_view(*it);
}

void SearchRuntime::set_rule_hooks(search::RuleHooks hooks) {
  rule_hooks_ = std::move(hooks);
}

void SearchRuntime::set_runtime_hooks(RuntimeHooks hooks) {
  runtime_hooks_ = std::move(hooks);
}

void SearchRuntime::set_persist_callback(RuntimeHooks::PersistProfileFn callback) {
  runtime_hooks_.persist_profile = std::move(callback);
}

L315: void SearchRuntime::regenerate_assignments() {
  soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
  rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
}

void SearchRuntime::set_alcohol(double player_alcohol, double fam_alcohol) {
  player_alcohol_ = clamp_double(player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
}

void SearchRuntime::set_search_counts(int remaining, int max_count) {
  // Native sm+0x74/sm+0x78 are plain int32s; ReduceSearchCount has no lower
  // clamp (0 -> -1) and OnUpdateAlcohol owns max/current reconciliation. Keep
  // only the defensive kMaxCounter guard; do not clamp remaining to >= 0 or
  // clamp it down to max.
  max_search_count_ = clamp_int(max_count, 0, kMaxCounter);
  remaining_search_count_ = clamp_int(remaining, -kMaxCounter, kMaxCounter);
  state_.search_available_count = remaining_search_count_;
}

void SearchRuntime::set_skip_next_search_cost_reduction(bool value) {
  state_.skip_next_search_cost_reduction = value;  // native sm+0x159
}

void SearchRuntime::set_lock_drink(std::string value) {
  dg::save::ProfileSave tmp;
  tmp.search.lock_drink = std::move(value);
  dg::save::sanitize_profile_save(tmp);
  lock_drink_ = std::move(tmp.search.lock_drink);
}



~~~~


## 51. ASSISTANT (seq 622, 2027-01-01T02:41:04Z)

### Reasoning

Let me find `start_search_from_lose` in search collection (maybe in search_collection.cpp) and see whether it regenerates assignments. Also inspect how r18 scenario / playthrough calls it. Search whole src for "start_search_from_lose".

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"start_search_from_lose\" -- src tests tools | Select-Object -First 20"}
~~~~

Output:

~~~~
src/gameplay/search_collection.cpp:1923:StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state) {
src/gameplay/search_collection.h:1151:StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state);
src/gameplay/search_runtime.cpp:972:search::StartSearchOutcome SearchRuntime::start_search_from_lose() {
src/gameplay/search_runtime.cpp:973:  auto result = search::start_search_from_lose(*catalog_, state_);
src/gameplay/search_runtime.h:357:  search::StartSearchOutcome start_search_from_lose();
src/playthrough/playthrough.cpp:777:    const search::StartSearchOutcome search_start = search_rt.start_search_from_lose();
src/playthrough/playthrough.cpp:779:        return fail("SearchRuntime::start_search_from_lose failed");
src/playthrough/playthrough.cpp:874:        "search = r18 SearchRuntime(default_catalog): start_search_from_lose, "
src/playthrough/playthrough.h:22://                                 (start_search_from_lose, interaction, soul
src/ps4_app/runtime_engine.cpp:788:          search_runtime->start_search_from_lose();
tests/gameplay/test_search_collection_flows.cpp:63:    StartSearchOutcome lose = start_search_from_lose(catalog, fresh);
tests/gameplay/test_search_collection_flows.cpp:87:    lose = start_search_from_lose(catalog, fresh);
tests/gameplay/test_search_runtime.cpp:963:    outcome = runtime.start_search_from_lose();
tests/gameplay/test_search_runtime.cpp:975:    outcome = lose_runtime.start_search_from_lose();
tests/ps4_app/test_runtime_real_flow.cpp:16://   result    SearchRuntime start_search_from_lose (Lose result state) +
tests/ps4_app/test_runtime_real_flow.cpp:423:      lose_runtime.start_search_from_lose();
tests/ps4_app/test_runtime_real_flow.cpp:498:  CHECK(enter(RuntimeFlowState::Result, "start_search_from_lose",
tools/qa/p20_agent35_acceptance_audit.py:950:                  "search=start_search_from_lose, result=bind_game_over xp0/level1).",

~~~~


## 52. ASSISTANT (seq 632, 2027-01-01T02:41:23Z)

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_collection.cpp | Select-Object -Skip 1890 -First 100"}
~~~~

Output:

~~~~
    selection.spot = passing.front().spot;
    selection.candidate_index = passing.front().index;
  }
  return selection;
}

// ---------------------------------------------------------------------------
// Session flows
// ---------------------------------------------------------------------------

ContinueSearchResult continue_search(const Catalog& catalog, SearchState& state,
                                     const RuleHooks& hooks) {
  (void)catalog;
  ContinueSearchResult result;
  const bool reference = state.suspended_search || state.search_active;
  const bool can_resume = hooks.can_resume_search ? hooks.can_resume_search(state, reference) : reference;
  if (can_resume) {
    result.resumed = true;
    state.suspended_search = false;
    state.search_resumed = true;
    state.search_active = true;
    add_event(result.events, EventType::SearchModeResumed, kRuleContinue, state.fam_in_room ? 1 : 0);
  } else {
    result.start_main_game = true;
    state.search_active = false;
    state.suspended_search = false;
    state.search_resumed = false;
    add_event(result.events, EventType::StartMainGameRequested, kRuleContinue, 0);
  }
  return result;
}

StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Lose;
  const bool resumed = state.search_resumed;
  outcome.resumed = resumed;
  outcome.fog_lose = true;
  if (!resumed) {
    outcome.light_swap = true;
    outcome.puke_sequence = true;
    outcome.level_up_banner = true;
    outcome.fade_in = true;
  }
  state.last_result = SearchResult::Lose;
  state.is_won = false;
  state.lose_search = true;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartLose,
            static_cast<int>(SearchResult::Lose), resumed ? 1 : 0,
            (outcome.light_swap ? 1 : 0) | (outcome.fog_lose ? 2 : 0));
  return outcome;
}

StartSearchOutcome start_search_from_win(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Win;
  outcome.resumed = state.search_resumed;
  state.last_result = SearchResult::Win;
  state.is_won = true;
  state.lose_search = false;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartWin,
            static_cast<int>(SearchResult::Win), outcome.resumed ? 1 : 0, 0);
  return outcome;
}

void suspend_search(SearchState& state) {
  state.suspended_search = true;
  state.search_active = false;
}

// ---------------------------------------------------------------------------
// Interact availability
// ---------------------------------------------------------------------------


InteractAvailability evaluate_spot_availability(const Catalog& catalog, const SearchState& state,
                                                std::string_view spot_short) {
  InteractAvailability out;
  // Most interactables are backed by a placed map actor (Catalog::spots), but
  // FamRoomMemo / FamRoomDocuments only exist as DataAssets in the export
  // (disabled until an event enables them). Fall back to the interact-point
  // table so enabled_spots_override can activate them by their short name.
  const InteractSpotDef* spot = catalog.find_spot(spot_short);
  InteractSpotDef interact_point_fallback;
  if (spot == nullptr) {
    const InteractPointDef* point = catalog.find_interact_point(spot_short);
    if (point == nullptr || point->spot_short != spot_short) {
      out.reason = InteractDenyReason::UnknownSpot;
      return out;
    }
    interact_point_fallback.spot_short = point->spot_short;
    interact_point_fallback.script = point->script;
    interact_point_fallback.asset_name = point->asset_name;
    interact_point_fallback.default_enabled = point->enabled;

~~~~


## 53. ASSISTANT (seq 640, 2027-01-01T02:41:47Z)

### Reasoning

So `start_search_from_lose` sets state.last_result=Lose, but does not regenerate soul_assignments_. In original, starting a fresh search from Lose result calls BuildSearchAssignments with ByLose -> param3=0 -> pass1 AppearOn=Lose souls (ICE01..03 at ToiletMirror)? Wait per p16 doc: "Native pass 1 emits AppearOn=Lose souls (ICE01..03, all fixed to ToiletMirror) when param3 == 0 (Lose)." and pass 2 draws weighted uniques only in Win/normal mode? "Native pass 2 emits SoulDropCount (3) weighted Unique souls ... parameter"? Need to re-read p16 doc section around DrawSearchAssignments mode matrix: in `make_recovered_draw_context`, param3_byte = 0 for Lose, 1 otherwise. In native DrawSearchAssignments, mode 0 => Lose pool (pass 1 only?), nonzero => Win/normal pass 1+2. So if p20 truly ran the original flow of starting search from Lose and saving during search, assignments would be ICE01..03 (3 Lose souls), not GREED/PRIDE/CHARITY. Yet the port's SearchRuntime initialized assignments at construction with last_result=None (normal mode -> 3 drawn uniques) and start_search_from_lose did not regenerate. Hmm — is that a real mismatch with original? Wait, maybe original does NOT rebuild on entering from Lose? Let's check p06 notes: "fresh-result builds pass bIsWon as param3 through ByWin 0x144e16190 / ByLose 0x144e15ce0 -> ... -> BuildSearchAssignments -> DrawSearchAssignments; resumed search restores via 0x144e357c0 and does not rebuild". So entering search from a lose result (ByLose) builds assignments with bIsWon=false -> param3=0 -> Lose mode. In port, start_search_from_lose does not regenerate assignments, so the saved SoulAssignments in GameData.sav after p20's search stage are normal-mode draws (GREED/PRIDE/CHARITY), not Lose-mode ICE01..03. That could be a real mismatch in p20's search stage (r18 adapter behavior), separate from the stale golden issue. Need to investigate whether maybe original's ByLose updates/rebuilds only in certain flow (e.g., From Result -> Search) and whether ICE01..03 are in cooked catalog / unique. Let's examine p16 tests around `build_soul_assignments` for Lose to see expected values, and r18 tests around `start_search_from_lose` to see what assignments are expected. Also check whether the port's `SearchRuntime` calls `regenerate_assignments()` on start_search_from_lose in some path, or `import_profile` reassigns. Let me look at `tests/gameplay/test_search_runtime.cpp` around lines 950-1000 and any p16 tests referencing "Lose yields ICE".

Let me grep ICE01 / Lose in tests + analysis.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"ICE01\\|ICE02\\|ICE03\" -- src tests analysis/gameplay/search* docs/gameplay | Select-Object -First 30"}
~~~~

Output:

~~~~
analysis/gameplay/search_mode.json:5977:          "SoulID": "SOULS_UNIQUE_ICE01",
analysis/gameplay/search_mode.json:5979:          "SoulName": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE01_NAME",
analysis/gameplay/search_mode.json:5980:          "DescriptionMain": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE01_010",
analysis/gameplay/search_mode.json:5981:          "DescriptionSub": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE01_TEXT",
analysis/gameplay/search_mode.json:5982:          "AcceptDescription": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE01_020",
analysis/gameplay/search_mode.json:5997:        "soul_id": "SOULS_UNIQUE_ICE01"
analysis/gameplay/search_mode.json:6006:          "SoulID": "SOULS_UNIQUE_ICE02",
analysis/gameplay/search_mode.json:6008:          "SoulName": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE02_NAME",
analysis/gameplay/search_mode.json:6009:          "DescriptionMain": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE02_010",
analysis/gameplay/search_mode.json:6010:          "DescriptionSub": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE02_TEXT",
analysis/gameplay/search_mode.json:6011:          "AcceptDescription": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE02_020",
analysis/gameplay/search_mode.json:6018:              "SOULS_UNIQUE_ICE01"
analysis/gameplay/search_mode.json:6031:        "soul_id": "SOULS_UNIQUE_ICE02"
analysis/gameplay/search_mode.json:6040:          "SoulID": "SOULS_UNIQUE_ICE03",
analysis/gameplay/search_mode.json:6042:          "SoulName": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE03_NAME",
analysis/gameplay/search_mode.json:6043:          "DescriptionMain": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE03_010",
analysis/gameplay/search_mode.json:6044:          "DescriptionSub": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_ICE03_TEXT",
analysis/gameplay/search_mode.json:6045:          "AcceptDescription": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_ICE03_020",
analysis/gameplay/search_mode.json:6052:              "SOULS_UNIQUE_ICE02"
analysis/gameplay/search_mode.json:6065:        "soul_id": "SOULS_UNIQUE_ICE03"
analysis/gameplay/search_mode.json:6074:          "SoulID": "SOULS_UNIQUE_JUSTICE01",
analysis/gameplay/search_mode.json:6076:          "SoulName": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_JUSTICE01_NAME",
analysis/gameplay/search_mode.json:6077:          "DescriptionMain": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_JUSTICE01_010",
analysis/gameplay/search_mode.json:6078:          "DescriptionSub": "@text:DA_LocalizeTextData_SoulsSkill:SOULS_UNIQUE_JUSTICE01_TEXT",
analysis/gameplay/search_mode.json:6079:          "AcceptDescription": "@text:DA_LocalizeTextData_Bar_Souls:SOULS_UNIQUE_JUSTICE01_020",
analysis/gameplay/search_mode.json:6093:        "soul_id": "SOULS_UNIQUE_JUSTICE01"
analysis/gameplay/search_mode.json:16965:        "DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE01",
analysis/gameplay/search_mode.json:16966:        "DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE02",
analysis/gameplay/search_mode.json:16967:        "DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE03"
analysis/gameplay/search_mode.json:17252:                          "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE01",

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tests\\gameplay\\test_search_runtime.cpp | Select-Object -Skip 930 -First 70"}
~~~~

Output:

~~~~
    search::ContinueSearchResult cont = runtime.continue_search();
    DG_CHECK(!cont.resumed);
    DG_CHECK(cont.start_main_game);
    DG_CHECK(has_type(cont.events, search::EventType::StartMainGameRequested));
    DG_CHECK(events_have_known_rules(cont.events));
    DG_CHECK_EQ(runtime.event_count(), cont.events.size());
    DG_CHECK(!runtime.state().search_active);

    // Start from win; suspend; resume; start from lose.
    search::StartSearchOutcome outcome = runtime.start_search_from_win();
    DG_CHECK(outcome.ok);
    DG_CHECK(outcome.result == search::SearchResult::Win);
    DG_CHECK(runtime.state().search_active);
    DG_CHECK(runtime.state().is_won);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Win);
    DG_CHECK(has_type(outcome.events, search::EventType::SearchModeStarted));

    runtime.suspend_search();
    DG_CHECK(!runtime.state().search_active);
    DG_CHECK(runtime.state().suspended_search);
    DG_CHECK(runtime.progress().search_in_progress);
    sv::ProfileSave suspended_export = runtime.export_profile();
    DG_CHECK(suspended_export.search.in_progress);

    cont = runtime.continue_search();
    DG_CHECK(cont.resumed);
    DG_CHECK(!cont.start_main_game);
    DG_CHECK(runtime.state().search_active);
    DG_CHECK(!runtime.state().suspended_search);
    DG_CHECK(runtime.state().search_resumed);
    DG_CHECK(has_type(cont.events, search::EventType::SearchModeResumed));

    outcome = runtime.start_search_from_lose();
    DG_CHECK(outcome.ok);
    DG_CHECK(outcome.result == search::SearchResult::Lose);
    DG_CHECK(outcome.resumed);
    DG_CHECK(outcome.fog_lose);
    DG_CHECK(!outcome.light_swap);
    DG_CHECK(runtime.state().lose_search);
    DG_CHECK(!runtime.state().is_won);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Lose);

    // Fresh lose start without prior resume runs the full wake-up sequence.
    sr::SearchRuntime lose_runtime;
    outcome = lose_runtime.start_search_from_lose();
    DG_CHECK(outcome.ok);
    DG_CHECK(!outcome.resumed);
    DG_CHECK(outcome.light_swap);
    DG_CHECK(outcome.puke_sequence);
    DG_CHECK(outcome.level_up_banner);
    DG_CHECK(outcome.fade_in);
    DG_CHECK(outcome.fog_lose);

    // Now a rich win-state runtime for collection/progress.
    sr::SearchRuntime rt;
    sv::ProfileSave profile = started_profile(500, 1, 3);
    const sv::ProfileSave start_input = profile;
    rt.import_profile(profile);
    DG_CHECK(rt.event_count() == 0);
    DG_CHECK(rt.state().last_result == search::SearchResult::Win);

    // Queries.
    const search::InteractAvailability unknown_spot = rt.evaluate_spot("NoSuchSpot");
    DG_CHECK(!unknown_spot.available);
    DG_CHECK(unknown_spot.reason == search::InteractDenyReason::UnknownSpot);
    const search::InteractAvailability gramophone = rt.evaluate_spot("Gramophone");
    DG_CHECK(gramophone.available);
    DG_CHECK(gramophone.reason == search::InteractDenyReason::None);
    const search::InteractAvailability disabled =
        rt.evaluate_spot("DoorToToilet");

~~~~


## 54. ASSISTANT (seq 654, 2027-01-01T02:42:12Z)

### Reasoning

The port's search runtime test doesn't check assignments on lose start. But what about the original behavior? Let's dig p16 docs / evidence for mode. The doc says:

"Resulting recovered placement behavior:
- Guaranteed fixed-spot souls without explicit AppearOn (SOULS_SPECIAL_GOLD01 when level 2 + phase >= 3; SOULS_SPECIAL_SILVER01 when level 1 + phase >= 3) are emitted at their fixed spot WallMirror only when the recovered eligibility predicate 0x144e2f600 accepts them; they consume no draw RNG and are independent of the Win/Lose mode byte.
- Native pass 1 emits AppearOn=Lose souls (ICE01..03, all fixed to ToiletMirror) when param3 == 0 (Lose).
- Native pass 2 emits SoulDropCount (3) weighted Unique souls over the cooked level candidate bytes {8,7,3,9} -> real spots PaintingLeft, PaintingRight, Gramophone, Armor (recovered 32-bit NativeLcg32 state initialized from seed_state; no host spot policy)."

Hmm, does pass 2 run only when param3 != 0? It says "Native pass 1 emits ... when param3 == 0 (Lose). Native pass 2 emits ...". Need to check place_catalog_souls in search_native_placement.cpp to see mode handling. Let's read the rest of that function.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_native_placement.cpp | Select-Object -Skip 180 -First 230"}
~~~~

Output:

~~~~
  input.seed_state = ctx.seed_state;
  input.param3_byte = ctx.param3_byte;
  input.level = ctx.level;
  input.phase = ctx.phase;
  input.final_level_flag = ctx.final_level_flag;
  input.flag_satisfied = ctx.flag_satisfied;
  input.progress_present = ctx.progress_present;
  input.is_challenge_mode = ctx.is_challenge_mode;
  input.unlocked_drinks = ctx.unlocked_drinks;
  input.level_data.bytes = ctx.level_data.soul_spot_candidates;
  input.level_data.limit = ctx.level_data.soul_drop_count;
  input.level_data.weight_cap = ctx.level_data.unique_soul_draw_rate;
  input.spots = build_native_spots(catalog, ctx);
  // Native acquired-count map is keyed by native soul id.
  for (const auto& entry : ctx.acquired_soul_counts) {
    const std::uint64_t id = native_soul_id(catalog, entry.first);
    if (id != 0) input.acquired_soul_counts[id] = entry.second;
  }
  return input;
}

PlacementResult place_catalog_souls(const search::Catalog& catalog,
                                    const CatalogDrawContext& ctx) {
  PlacementResult result;
  const NativeDrawInput input = build_native_draw_input(catalog, ctx);
  result.native_spots = input.spots;

  // 1. Guaranteed fixed-spot souls without explicit AppearOn (Gold01 /
  //    Silver01) are placed directly at their fixed spot only when the
  //    recovered availability predicate accepts them; no draw RNG consumed.
  for (std::size_t index = 0; index < catalog.souls.size(); ++index) {
    const search::SoulDef& soul = catalog.souls[index];
    if (!soul.guaranteed || soul.fixed_spots.empty()) continue;
    if (!soul.appear_on.empty()) continue;
    if (!eligibility_for_spot(result.native_spots[index], input).eligible) continue;
    const auto* spot = catalog.find_spot(soul.fixed_spots.front());
    if (spot == nullptr || spot->is_rabbit) continue;
    PlacementAssignment assignment;
    assignment.spot_byte = 0;
    assignment.spot_short = std::string(spot->spot_short);
    assignment.soul_id = std::string(soul.soul_id);
    assignment.native_soul_id = static_cast<std::uint64_t>(index) + 1;
    assignment.fixed_guaranteed = true;
    result.assignments.push_back(std::move(assignment));
  }

  // 2. Recovered DrawSearchAssignments (0x144e2c080) over the catalog table.
  result.draw = search::native_draw_search_assignments(input);

  // 3. Resolve output records; unknown spot bytes / soul ids stay unmapped.
  for (const NativeDrawRecord& record : result.draw.records) {
    const auto spot_it = ctx.spot_by_enum.find(static_cast<std::uint8_t>(record.byte));
    const std::string soul_id = catalog_soul_id(catalog, record.id);
    if (spot_it == ctx.spot_by_enum.end() || soul_id.empty()) {
      result.unmapped_records.push_back(record);
      continue;
    }
    PlacementAssignment assignment;
    assignment.spot_byte = record.byte;
    assignment.spot_short = spot_it->second;
    assignment.soul_id = soul_id;
    assignment.native_soul_id = record.id;
    assignment.fixed_guaranteed = false;
    result.assignments.push_back(std::move(assignment));
  }
  return result;
}

}  // namespace dg::gameplay::search_placement

~~~~


## 55. ASSISTANT (seq 664, 2027-01-01T02:42:15Z)

### Reasoning

Let me check `native_draw_search_assignments` in search_collection.cpp / search_collection_data.inc for mode logic; specifically whether pass1 + pass2 both always run or switch. Search for `param3_byte` in search_collection.cpp.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"param3_byte\\|native_draw_search_assignments\" -- src/gameplay | Select-Object -First 20"}
~~~~

Output:

~~~~
src/gameplay/CMakeLists.txt:71:# over native_draw_search_assignments; dependency-free host/PS4).
src/gameplay/search_collection.cpp:461:       "Native LCG (NativeLcg32), pass1 AppearOn mode matrix, forward Fisher-Yates level bytes, category A grouped/B weighted pools implemented by native_draw_search_assignments/native_build_search_assignments; Build uses CRT rand() per call.",
src/gameplay/search_collection.cpp:466:       "Native draw pass1/pass2 and catalog fixed-spot mapping implement recovered behavior; omitted AppearOn is never treated as a Win/Lose gate by native_draw_search_assignments.",
src/gameplay/search_collection.cpp:1030:NativeDrawOutput native_draw_search_assignments(const NativeDrawInput& input) {
src/gameplay/search_collection.cpp:1033:  const std::uint8_t param3 = input.param3_byte;
src/gameplay/search_collection.cpp:1217:  const NativeDrawOutput draw = native_draw_search_assignments(draw_input);
src/gameplay/search_collection.h:692:  std::uint8_t param3_byte = 0;
src/gameplay/search_collection.h:722:NativeDrawOutput native_draw_search_assignments(const NativeDrawInput& input);
src/gameplay/search_native_placement.cpp:182:  input.param3_byte = ctx.param3_byte;
src/gameplay/search_native_placement.cpp:228:  result.draw = search::native_draw_search_assignments(input);
src/gameplay/search_native_placement.h:39://      (param3_byte == 0); ordinary weighted Unique souls are produced by
src/gameplay/search_native_placement.h:40://      native pass 2 on a Win result (param3_byte != 0).
src/gameplay/search_native_placement.h:85:  std::uint8_t param3_byte = 1;
src/gameplay/search_runtime.cpp:134:  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
src/gameplay/search_runtime.h:109://   param3_byte = 0 when state.last_result == Lose else 1 (recovered mode

~~~~


## 56. SYNTHETIC (seq 675, 2027-01-01T02:42:18Z)

<background-result kind="shell" id="sh_2cf1df65b001ASmVIzAFhFfL1x" state="completed" command="cd C:\dgps4-a44\repo; git worktree add --detach C:\dgps4-a44\work\par07_a44_old 48388701 2>&1 | Select-Object -Last 2; cd C:\dgps4-a44\work; cmake -S par07_a44_old -B par07_a44_old_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=OFF 2>&1 | Select-Object -Last 4; cmake --build par07_a44_old_build --target dg_playthrough -j 8 2>&1 | Select-Object -Last 6">
Updating files: 100% (2387/2387), done.
HEAD is now at 48388701 p20: full host playthrough trace, p86 scoring merge, p73 GVAS/INI save stage, docs + audits
-- drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=OFF
-- Configuring done (1.2s)
-- Generating done (0.2s)
-- Build files have been written to: C:/dgps4-a44/work/par07_a44_old_build
[193/198] Linking CXX static library lib\libdg_gameplay_session.a
[194/198] Building CXX object src/boot_harness/CMakeFiles/dg_boot_harness.dir/boot_harness.cpp.obj
[195/198] Linking CXX static library lib\libdg_boot_harness.a
[196/198] Building CXX object src/playthrough/CMakeFiles/dg_playthrough_core.dir/playthrough.cpp.obj
[197/198] Linking CXX static library lib\libdg_playthrough_core.a
[198/198] Linking CXX executable bin\dg_playthrough.exe

</background-result>


## 57. ASSISTANT (seq 676, 2027-01-01T02:42:18Z)

### Reasoning

Old build is ready. Run old playthrough with old repo root, get trace + GameData.sav. Then compare old trace sha to committed golden 8b579471 and old GameData sha 7a3a1ba2/5752. Then decode old GameData and compare fields with fresh.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Remove-Item -Recurse -Force par07_a44_old_run -ErrorAction SilentlyContinue; .\\par07_a44_old_build\\bin\\dg_playthrough.exe --repo-root par07_a44_old --out par07_a44_old_run --trace par07_a44_old_run\\trace.jsonl --summary par07_a44_old_run\\summary.json 2>&1; Write-Output \"exit=$LASTEXITCODE\"; Get-FileHash par07_a44_old_run\\trace.jsonl,par07_a44_old_run\\save_state\\* -Algorithm SHA256 | Select-Object @{n='File';e={$_.Path.Replace('C:\\dgps4-a44\\work\\','')}},Hash | Format-Table -AutoSize | Out-String -Width 220; Get-ChildItem par07_a44_old_run\\save_state | Select-Object Name,Length", "timeout": 120000}
~~~~

Output:

~~~~
ok=1 records=732 body_records=730 final_tick=2674 final_screen=load sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 trace=par07_a44_old_run\trace.jsonl
exit=0

File                                              Hash
----                                              ----
par07_a44_old_run\trace.jsonl                     8B579471BCA03C72D49CAE8211B87D056533D2C3F9905E9387834E57D8E342D8
par07_a44_old_run\save_state\GameData.sav         7A3A1BA2ACC03C40B250A6670EFB455377340B18541AE2462EAB9732247961E7
par07_a44_old_run\save_state\GameUserSettings.ini E57B3C0A171A7EB0D530E9EF333AB75C9FA200094EC1001C7CA586DB60088F83
par07_a44_old_run\save_state\SystemData.sav       D007C2B837D04C2766C3F941FE713940939FD2419B59345C7B4044AD15C05071



Name                 Length
----                 ------
GameData.sav           5752
GameUserSettings.ini    464
SystemData.sav         1869


~~~~


## 58. ASSISTANT (seq 686, 2027-01-01T02:42:21Z)

### Reasoning

Excellent! Independent reproduction: commit 48388701 produces the committed stale golden exactly (trace sha 8b579471, 732 records, GameData 5752 B 7a3a1ba2, SystemData and settings identical). Fresh candidate a520f1f1 produces 47417b66 / 733 / 4623 / 7d65aa32.

Now parse old GameData.sav and compare values field-by-field with fresh to prove the only semantic diff is SearchState.SoulAssignments (12 -> 3). Also verify byte-level: re-serialize old with fresh's SoulAssignments? Or use codec validate on both to JSON diff. Also can reconstruct expected fresh bytes from old by modifying values? If serialize(bcs doc) equals exact fresh bytes, that proves only difference is the assignments. Let's do:
- validate old GameData via codec -> old json.
- compare values recursively; list diffs.
- use codec to load both docs, replace old doc's SoulAssignments with fresh value and serialize -> compare bytes to fresh file. Need to use codec API; check functions in bcs_save_codec.py for typed parse/serialize. Let's inspect available API functions around typed encode/decode, or use roundtrip CLI? Let me look at CLI commands ("validate", "info", "roundtrip"). There may be `load_bcs_save`/`serialize_bcs_save` functions. Let me grep def names for typed.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; python par07_a44_cand\\tools\\gameplay\\bcs_save_codec.py validate par07_a44_old_run\\save_state\\GameData.sav > par07_a44_gamedata_old.json 2>&1; Write-Output \"rc=$LASTEXITCODE\"; python -c \"\nimport json\no=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_old.json',encoding='utf-8'))\nn=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json',encoding='utf-8'))\nprint('classes',o['class_name'],n['class_name'],'unknown old/fresh',len(o.get('unknown_fields',[])),len(n.get('unknown_fields',[])))\nov,nv=o['values'],n['values']\nprint('old keys==new keys:', list(ov)==list(nv), len(ov))\nfor k in ov:\n    if ov[k]!=nv.get(k):\n        print('DIFF top field:',k)\n        if k=='SearchState':\n            for f in set(ov[k]['fields'])|set(nv[k]['fields']):\n                if ov[k]['fields'].get(f)!=nv[k]['fields'].get(f):\n                    print('  SearchState.'+f,'OLD=',json.dumps(ov[k]['fields'].get(f))[:1200],'NEW=',json.dumps(nv[k]['fields'].get(f))[:1200])\n        else:\n            print('   OLD',json.dumps(ov[k])[:300],'NEW',json.dumps(nv[k])[:300])\n\""}
~~~~

Output:

~~~~
rc=0
classes /Script/Bacchus.BCS_SaveGame /Script/Bacchus.BCS_SaveGame unknown old/fresh 0 0
old keys==new keys: True 46
DIFF top field: SearchState
  SearchState.SoulAssignments OLD= [{"fields": {"SpotName": "WallMirror", "SoulID": "SOULS_SPECIAL_GOLD01"}, "unknown": []}, {"fields": {"SpotName": "WallMirror", "SoulID": "SOULS_SPECIAL_SILVER01"}, "unknown": []}, {"fields": {"SpotName": "ToiletMirror", "SoulID": "SOULS_UNIQUE_ICE01"}, "unknown": []}, {"fields": {"SpotName": "ToiletMirror", "SoulID": "SOULS_UNIQUE_ICE02"}, "unknown": []}, {"fields": {"SpotName": "ToiletMirror", "SoulID": "SOULS_UNIQUE_ICE03"}, "unknown": []}, {"fields": {"SpotName": "Gramophone", "SoulID": "SOULS_UNIQUE_PRIDE03"}, "unknown": []}, {"fields": {"SpotName": "GramophoneBox", "SoulID": "SOULS_UNIQUE_ORDER01"}, "unknown": []}, {"fields": {"SpotName": "PaintingRight", "SoulID": "SOULS_UNIQUE_LUST03"}, "unknown": []}, {"fields": {"SpotName": "PaintingLeft", "SoulID": "SOULS_UNIQUE_GLUTTONY02"}, "unknown": []}, {"fields": {"SpotName": "Armor", "SoulID": "SOULS_UNIQUE_ENVY01"}, "unknown": []}, {"fields": {"SpotName": "CounterShelf", "SoulID": "SOULS_UNIQUE_GREED04"}, "unknown": []}, {"fields": {"SpotName": "FamWallet", "SoulID": "SOULS_UNIQUE_ENVY03"}, "unknown": []}] NEW= [{"fields": {"SpotName": "PaintingRight", "SoulID": "SOULS_UNIQUE_GREED01"}, "unknown": []}, {"fields": {"SpotName": "PaintingLeft", "SoulID": "SOULS_UNIQUE_PRIDE01"}, "unknown": []}, {"fields": {"SpotName": "Armor", "SoulID": "SOULS_UNIQUE_CHARITY01"}, "unknown": []}]

~~~~


## 59. ASSISTANT (seq 696, 2027-01-01T02:42:25Z)

### Reasoning

Confirmed: the only semantic difference between old GameData and fresh GameData is SearchState.SoulAssignments (12 entries -> 3 entries). All 45 other fields identical. Now let's prove byte-difference is solely that field by re-encoding: use codec to load old, replace SoulAssignments with fresh list, serialize and compare sha with fresh file. Need codec API. Let me inspect functions for typed load/save in bcs_save_codec.py. Search for "def load_" / "def encode_bcs" / "def typed".

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path tools\\gameplay\\bcs_save_codec.py -Pattern '^def .*bcs|^def .*typed|^def .*savegame|^def cmd_|^def load|^def serialize' | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\" } | Select-Object -First 60"}
~~~~

Output:

~~~~
L540: def serialize_header(header: GvasHeader) -> bytes:
L682: def serialize_gvas(doc: GvasDocument) -> bytes:
L696: def default_header(class_name: str = CLASS_SAVEGAME) -> GvasHeader:
L1453: def _validate_typed_values(schema: StructSchema, values: dict[str, Any]) -> None:
L1461: def load_typed(data: bytes, policy: LoadPolicy = DEFAULT_POLICY) -> TypedFile:
L1495: def new_typed_file(class_name: str = CLASS_SAVEGAME) -> TypedFile:
L1509: def save_typed(tf: TypedFile) -> bytes:
L1568: def typed_to_dict(tf: TypedFile) -> dict[str, Any]:

~~~~


## 60. ASSISTANT (seq 706, 2027-01-01T02:42:28Z)

### Reasoning

Let me use `load_typed` and `save_typed`:
old = load_typed(oldbytes); new=load_typed(newbytes); then modify old.values["SearchState"]... Need to know structure of TypedFile.values: likely dict of top-level values with nested StructValue. In JSON output, SearchState is {"fields": {...}}. Let's introspect quickly and try: old.values["SearchState"] is StructValue with .fields dict. Set old.values["SearchState"].fields["SoulAssignments"] = new...; save_typed -> compare to fresh bytes. Deepcopy structure. Let's run it.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport sys, hashlib, copy\nsys.path.insert(0, r\"C:\\dgps4-a44\\work\\par07_a44_cand\\tools\\gameplay\")\nimport bcs_save_codec as c\noldb=open(r\"C:\\dgps4-a44\\work\\par07_a44_old_run\\save_state\\GameData.sav\",\"rb\").read()\nnewb=open(r\"C:\\dgps4-a44\\work\\par07_a44_run1\\save_state\\GameData.sav\",\"rb\").read()\nprint(\"old sha\",hashlib.sha256(oldb).hexdigest(),len(oldb))\nprint(\"new sha\",hashlib.sha256(newb).hexdigest(),len(newb))\not=c.load_typed(oldb); nt=c.load_typed(newb)\nprint(\"TypedFile attrs:\", [a for a in dir(ot) if not a.startswith(\"_\")])\nss=ot.values[\"SearchState\"]\nprint(\"SearchState type\",type(ss), [a for a in dir(ss) if not a.startswith(\"_\")][:15])\nprint(\"SoulAssignments old len\",len(ss.fields[\"SoulAssignments\"]))\nss.fields[\"SoulAssignments\"]=copy.deepcopy(nt.values[\"SearchState\"].fields[\"SoulAssignments\"])\nre1=c.save_typed(ot)\nprint(\"reencoded old->fresh len\",len(re1),\"sha\",hashlib.sha256(re1).hexdigest(),\"equal_fresh\",re1==newb)\n# reverse: fresh -> old assignments\nnt2=c.load_typed(newb)\nnt2.values[\"SearchState\"].fields[\"SoulAssignments\"]=copy.deepcopy(c.load_typed(oldb).values[\"SearchState\"].fields[\"SoulAssignments\"])\nre2=c.save_typed(nt2)\nprint(\"reencoded fresh->old len\",len(re2),\"sha\",hashlib.sha256(re2).hexdigest(),\"equal_old\",re2==oldb)\n'@ | Set-Content -Encoding utf8 par07_a44_gvas_diff.py; python par07_a44_gvas_diff.py"}
~~~~

Output:

~~~~
old sha 7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7 5752
new sha 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851 4623
TypedFile attrs: ['class_leading_byte', 'class_name', 'header', 'schema', 'schema_name', 'trailer', 'unknown_paths', 'unknown_properties', 'values']
SearchState type <class 'bcs_save_codec.StructValue'> ['clone', 'unknown', 'values']
Traceback (most recent call last):
  File "C:\dgps4-a44\work\par07_a44_gvas_diff.py", line 12, in <module>
    print("SoulAssignments old len",len(ss.fields["SoulAssignments"]))
                                        ^^^^^^^^^
AttributeError: 'StructValue' object has no attribute 'fields'

Exit code: 1
~~~~


## 61. ASSISTANT (seq 716, 2027-01-01T02:42:32Z)

### Reasoning

Use `.values` not `.fields`. Let me fix.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport sys, hashlib, copy\nsys.path.insert(0, r\"C:\\dgps4-a44\\work\\par07_a44_cand\\tools\\gameplay\")\nimport bcs_save_codec as c\noldb=open(r\"C:\\dgps4-a44\\work\\par07_a44_old_run\\save_state\\GameData.sav\",\"rb\").read()\nnewb=open(r\"C:\\dgps4-a44\\work\\par07_a44_run1\\save_state\\GameData.sav\",\"rb\").read()\not=c.load_typed(oldb); nt=c.load_typed(newb)\nprint(\"SoulAssignments old len\",len(ot.values[\"SearchState\"].values[\"SoulAssignments\"]),\"new len\",len(nt.values[\"SearchState\"].values[\"SoulAssignments\"]))\not.values[\"SearchState\"].values[\"SoulAssignments\"]=copy.deepcopy(nt.values[\"SearchState\"].values[\"SoulAssignments\"])\nre1=c.save_typed(ot)\nprint(\"reencoded old->fresh len\",len(re1),\"sha\",hashlib.sha256(re1).hexdigest(),\"equal_fresh\",re1==newb)\not2=c.load_typed(oldb); nt2=c.load_typed(newb)\nnt2.values[\"SearchState\"].values[\"SoulAssignments\"]=copy.deepcopy(ot2.values[\"SearchState\"].values[\"SoulAssignments\"])\nre2=c.save_typed(nt2)\nprint(\"reencoded fresh->old len\",len(re2),\"sha\",hashlib.sha256(re2).hexdigest(),\"equal_old\",re2==oldb)\n'@ | Set-Content -Encoding utf8 par07_a44_gvas_diff.py; python par07_a44_gvas_diff.py"}
~~~~

Output:

~~~~
SoulAssignments old len 12 new len 3
reencoded old->fresh len 4623 sha 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851 equal_fresh True
reencoded fresh->old len 5752 sha 7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7 equal_old True

~~~~


## 62. ASSISTANT (seq 726, 2027-01-01T02:42:35Z)

### Reasoning

Perfect proof: old GameData -> fresh differs ONLY in SearchState.SoulAssignments (12 -> 3); re-encoding reproduces exact hashes both directions. This independently confirms owner's "solely SoulAssignments 12->3" claim for the .sav bytes.

Now let's evaluate the semantic question: is the fresh 3-assignment list faithful to original? Two aspects:
(a) count: recovered original cooked level 1 SoulDropCount = 3. Let's verify in game_levels.json or extracted data.
(b) values: GREED01@PaintingRight, PRIDE01@PaintingLeft, CHARITY01@Armor — check they correspond to the recovered native DrawSearchAssignments output for the SearchState that was exported (bInProgress=true, bWin=false -> Lose?) or normal pool? Wait: fresh saved SearchState has bInProgress=true and bWin=false. When exporting SearchRuntime, `search.in_progress` = state_.search_active (true) and `search.win` = state_.is_won (false, since start_search_from_lose sets is_won=false). So saved bWin=false -> next import maps last_result=Lose -> param3=0 (Lose pool -> would regenerate ICE01..03 if assignments invalid/empty). Yet the saved assignments are the 3 normal-draw uniques (GREED/PRIDE/CHARITY). That's inconsistent: if the port re-imports its own fresh GameData.sav, the assignments are validated (non-empty, valid) and kept, so no regeneration; but if regenerated with the same saved state (bInProgress true, win false -> Lose) it would yield ICE01..03, not GREED/PRIDE/CHARITY! So there might be an internal inconsistency in the port: on save, assignments were generated at SearchRuntime construction with last_result=None (normal pool); then start_search_from_lose set last_result=Lose without regenerating assignments; save exports stale pre-lose assignments. In the original, entering search from a Lose result likely calls BuildSearchAssignments with bIsWon=false -> param3=0 -> pass1 AppearOn=Lose souls (ICE01..03 at ToiletMirror) + guaranteed? Hmm.

Wait, let's think about the original game flow: after a battle loss, result -> search? In the original game, "Search" mode is entered from... Actually r18 scenario "search": start_search_from_lose. The original `ByLose` function 0x144e15ce0 is one of the entry points into BuildSearchAssignments (param3=0). That means on a fresh search-from-lose start, native BuildSearchAssignments with bIsWon=false is called and generates assignments. Per p16 docs, "Native pass 1 emits AppearOn=Lose souls (ICE01..03 all fixed to ToiletMirror) when param3 == 0 (Lose)" and "pass 2 emits SoulDropCount (3) weighted Unique souls over ... " — need to know whether pass 2 also runs in Lose mode or only Win. Let me read native_draw_search_assignments in search_collection.cpp around lines 1030-1217 to see exact mode logic and what count comes out for param3=0. That determines what original would assign on a fresh Lose search: likely 3 ICE souls at ToiletMirror (pass 1 only), or maybe pass 1 + pass 2? Let's read the code.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_collection.cpp | Select-Object -Skip 1018 -First 205"}
~~~~

Output:

~~~~
    }
  }
  out.eligible = true;
  return out;
}

NativeEligibilityOutcome native_soul_eligibility(const NativeEligibilityObject& object,
                                                 const NativeEligibilityInput& input) {
  return native_soul_eligibility(&object, input);
}

NativeDrawOutput native_draw_search_assignments(const NativeDrawInput& input) {
  NativeDrawOutput out;
  NativeLcg32 rng(input.seed_state);
  const std::uint8_t param3 = input.param3_byte;
  std::set<std::uint8_t> assigned_bytes;

  // Pass 1: AppearOn objects (runs for any param3; returns for param3 == 0).
  for (const auto& spot : input.spots) {
    if (spot.appear_on.empty()) continue;
    const int mode = spot.mode;
    const bool accepted = param3 == 0 ? (mode == 1 || mode == 2) : (mode == 0 || mode == 2);
    if (!accepted) continue;
    std::vector<std::uint8_t> distinct;
    for (const std::uint8_t raw : spot.appear_on) {
      if (raw != 0 && std::find(distinct.begin(), distinct.end(), raw) == distinct.end()) {
        distinct.push_back(raw);
      }
    }
    if (distinct.empty()) continue;
    std::uint8_t choice = distinct[0];
    if (distinct.size() > 1) {
      choice = distinct[rng.index(static_cast<std::uint32_t>(distinct.size()))];
    }
    out.records.push_back(NativeDrawRecord{choice, spot.id});
    assigned_bytes.insert(choice);
  }
  if (param3 == 0) {
    out.final_state = rng.state();
    return out;
  }

  // Pass 2: filter/dedupe level bytes, forward Fisher-Yates, category pools.
  std::vector<std::uint8_t> level_bytes;
  for (const std::uint8_t raw : input.level_data.bytes) {
    if (raw == 0) continue;
    if (assigned_bytes.count(raw) != 0) continue;
    if (std::find(level_bytes.begin(), level_bytes.end(), raw) != level_bytes.end()) continue;
    level_bytes.push_back(raw);
  }
  const std::size_t n = level_bytes.size();
  for (std::size_t i = 0; i + 1 < n; ++i) {
    const std::uint32_t offset =
        rng.index(static_cast<std::uint32_t>(n - i));
    const std::size_t j = i + static_cast<std::size_t>(offset);
    std::swap(level_bytes[i], level_bytes[j]);
  }
  const int limit = std::max(0, std::min(input.level_data.limit, static_cast<int>(n)));
  int cap = input.level_data.weight_cap;
  if (cap < 0) cap = 0;
  if (cap > 100) cap = 100;

  std::vector<std::size_t> pool_a;
  std::vector<std::size_t> pool_b;
  for (std::size_t index = 0; index < input.spots.size(); ++index) {
    const NativeDrawSpot& spot = input.spots[index];
    if (spot.appearon_flag != 0) continue;
    if (!spot.appear_on.empty()) continue;
    if (spot.weight <= 0) continue;
    if (spot.mode != 0 && spot.mode != 2) continue;

    NativeEligibilityObject object;
    object.enabled = spot.enabled;
    object.category = spot.category;
    object.min_level = spot.min_level;
    object.stage_list = spot.stage_list;
    object.min_phase = spot.min_phase;
    object.required_soul_ids = spot.required_soul_ids;
    object.required_flag = spot.required_flag;
    object.required_tip_id = spot.required_tip_id;
    object.final_gate = spot.final_gate;
    object.grant_key_items_num = spot.grant_key_items_num;
    object.challenge_gate = spot.challenge_gate;
    object.required_unlocked_special_drink_count =
        spot.required_unlocked_special_drink_count;
    NativeEligibilityInput elig_input;
    elig_input.level = input.level;
    elig_input.phase = input.phase;
    elig_input.final_level_flag = input.final_level_flag;
    elig_input.flag_satisfied = input.flag_satisfied;
    elig_input.acquired_value = spot.acquired_count;
    elig_input.required_soul_counts = input.acquired_soul_counts;
    elig_input.progress_present = input.progress_present;
    elig_input.is_challenge_mode = input.is_challenge_mode;
    elig_input.unlocked_drinks = input.unlocked_drinks;
    const NativeEligibilityOutcome eligibility = native_soul_eligibility(object, elig_input);
    if (!
... [truncated 4301 chars]
~~~~


## 63. ASSISTANT (seq 736, 2027-01-01T02:42:40Z)

### Reasoning

So in native_draw_search_assignments, when param3==0 (Lose): pass1 runs, then returns. Pass 1 emits spots with appear_on non-empty and mode==1 or 2. For ICE01..03, mode=1 appear_on=[ToiletMirror byte] -> 3 records: ToiletMirror + ICE01, ICE02, ICE03 (fixed). Plus guaranteed fixed souls without appear_on (Silver01 etc.) are emitted by place_catalog_souls before native draw if eligibility accepts. For fresh-level state (level 1, phase 0): Silver01 requires phase>=3, so no guaranteed; thus Lose mode would give exactly 3 records: ToiletMirror/ICE01, ICE02, ICE03. Fresh GameData has 3 records too, but normal-mode uniques. Count 3 in both modes! Old stale golden had 12 (host clean-room pool with fixed spot placements + 8 plain spots etc.).

Now: which is correct for the p20 scenario at save time? The p20 search stage starts `SearchRuntime` fresh (imports default profile: in_progress=false, win=false -> last_result=None -> normal mode), generating the 3 normal-pool uniques (PaintingRight/GREED01 etc.). Then `start_search_from_lose()` sets last_result=Lose, search_active=true, is_won=false. Then collect soul at WallMirror (SILVER01; hmm, the pre-generated assignments don't include WallMirror/SILVER01; collect_soul_at_spot called explicitly with WallMirror,SILVER01 and succeeds?), resolve rabbit at RabbitBarTable, reduce_search_count. Then export profile -> bInProgress=true, bWin=false, SoulAssignments = the construction-time normal-mode 3.

In original, what would the saved state be? The original flow: after losing a battle (result), enter search. `ByLose` is called when? Per p16 comment: "fresh-result builds pass bIsWon as param3 through ByWin 0x144e16190 (dl=1) / ByLose 0x144e15ce0 (dl=0) -> ... -> BuildSearchAssignments -> DrawSearchAssignments; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and does not rebuild". So entering search from a Lose result in original invokes BuildSearchAssignments with bIsWon=false (param3=0) → Lose assignments ICE01..03 at ToiletMirror, not normal draws. Entering from a Win result invokes ByWin (param3=1) → normal 3 draws. The p20 search stage's name `start_search_from_lose` explicitly models entering from Lose. So the port's `SearchRuntime` does not regenerate assignments when `start_search_from_lose()` is called; it keeps construction-time assignments, which correspond to normal/Win mode. That means the saved GameData.sav's SoulAssignments (GREED/PRIDE/CHARITY) do not match what original would have saved after a fresh search-from-lose (ICE01..03 at ToiletMirror). Unless original r18 code treats "from_lose" differently (maybe start_search_from_lose is just presentation state, while assignments are generated later when entering search map?).

Wait — let's check what the p20 flow actually represents. The trace says search stage: `start_search_from_lose` (2,0,3) — those numbers maybe (phase? ...). SearchRuntime's `start_search_from_lose()` wrapper just calls search::start_search_from_lose(catalog, state_) and records events; it doesn't regenerate assignments. Is that itself a gap in r18/p16 integration? Let's look for reports/tasks/r18.md (on candidate branch) and p16 docs about `import_profile`/`regenerate_assignments` and whether start_search_from_lose should regenerate. Search docs for "regenerate" around start_search. Also inspect runtime_engine.cpp (PS4 app) how it calls start_search_from_lose — maybe it calls regenerate too or uses a different path.

This is a potentially important finding for P07-C beyond stale golden: the fresh 3 assignments are count-correct (3) but mode-wrong relative to recovered native ByLose behavior. Let me verify carefully before claiming. Evidence to check:
1. `analysis/gameplay/fam_runtime_recovered.json`? no.
2. p06/p16 native evidence: `ByLose 0x144e15ce0` and `BuildSearchAssignments 0x144e2a3f0` — the recovery says entering from lose → param3=0 → pass1 only → ICE01..03 at ToiletMirror for level 1 phase 0. Check `tools/gameplay` vector files for U02/U04 etc. Search for "ICE" in tools/gameplay tests / vectors.
3. p16 report text about `start_search_from_lose` / regenerate on start.
4. Check SearchRuntime usage in `src/ps4_app/runtime_engine.cpp` around line 788: after start_search_from_lose, does it call regenerate?
5. Check `tests/gameplay/test_search_runtime.cpp` or p16 placement tests for `Lose` expected output.

Let me grep for "Lose yields" or "ICE" in tests/tools.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"ToiletMirror.*ICE\\|ICE01.*Toilet\\|Lose.*ICE\\|interact_point_ids\\|param3\" -- tests tools/gameplay docs/gameplay | Select-Object -First 30"}
~~~~

Output:

~~~~
docs/gameplay/eventscript_vm_recovered.md:94:| 0xd8 | start_param3 | Weakptr stored from Start param3 |
docs/gameplay/eventscript_vm_recovered.md:133:| `start` | 0x14448af30 | 918 | ghidra_pseudocode | decompiled | VM start entry: resolves ctx+0xd8 weakptr or param3; calls start_check 0x1444898a0(ctx,param3,resolved); stores source asset weakptr ctx+0xd0; copies asset versions [asset+0x38] to ctx+0x11c and [asset+0x78] to ctx+0x120; clones asset command array [asset+0x28]/[asset+0x30] into runtime instances (0x14447d290 + 0x1414efa90) at ctx+0x88/+0x90; pushes initial 0x30B frame ctx+0xf0 via 0x1444882e0; calls 0x14448cc40(obj… |
docs/gameplay/eventscript_vm_recovered.md:134:| `start_check` | 0x1444898a0 | 683 | ghidra_pseudocode | decompiled | Start precondition and context init (683 bytes): rejects if state [+0x110]!=0, if weakptr ctx+0xe8 object has [+0x60]!=0 or [+0x64]>0, or if any resolved object byte [+0x18d]&8 is set. Then: sets weakptr ctx+0xe0 (resolved) when empty, increments generation +0x114, copies host+0x858 (read as double then cast to float) into ctx+0x12c, stores param2 at ctx+0xc0, stores param3 weakptr at ctx+0xd8, clears current comman… |
docs/gameplay/search_rules_recovered.md:128:- `0x144e200f0` — `Start(sm, bIsWon, param3)`.
docs/gameplay/search_rules_recovered.md:158:`param3` stored at `sm+0xc8`; `sm+0x1f1` gates resume; FText `SEARCH_COUNT`
docs/gameplay/search_rules_recovered.md:191:- `0x144e2a3f0` — `BuildSearchAssignments(this, out, param3)`.
docs/gameplay/search_rules_recovered.md:192:- `0x144e2c080` — `DrawSearchAssignments(this, out, param3, seed_pair)`.
docs/gameplay/search_rules_recovered.md:209:BuildSearchAssignments(this, out, param3):
docs/gameplay/search_rules_recovered.md:212:  DrawSearchAssignments(this, out, param3, &seed_pair)
docs/gameplay/search_rules_recovered.md:220:mode_accepts(mode, param3):
docs/gameplay/search_rules_recovered.md:221:  param3 == 0 : mode in {1, 2}
docs/gameplay/search_rules_recovered.md:222:  param3 != 0 : mode in {0, 2}
docs/gameplay/search_rules_recovered.md:224:# Pass 1 (always, any param3):
docs/gameplay/search_rules_recovered.md:231:if param3 == 0: return
docs/gameplay/search_rules_recovered.md:233:# Pass 2 (param3 != 0):
docs/gameplay/search_rules_recovered.md:260:Caller-chain provenance for `param3` (static probe
docs/gameplay/search_rules_recovered.md:276:Win/Lose result build, `param3 = bIsWon`: Win -> 1 (pass 1+2 normal pool),
docs/gameplay/search_rules_recovered.md:280:modeled by `param3`.
docs/gameplay/search_rules_recovered.md:1127:| K03 | Omitted `AppearOn` assumed Win; fixed spots exact names only | Confirmed: 51 omit, enter pass-2; only ICE01–03 set Lose; Gold01/Silver01 -> WallMirror; Ice01–03 -> ToiletMirror; 5 guaranteed. |
docs/gameplay/search_rules_recovered.md:1194:It records the `param3 = bIsWon` caller chain and the C09 FixedSeed
docs/gameplay/search_runtime.md:49:| `param3_byte` | `0` when `state.last_result == SearchResult::Lose`, else `1` (recovered mode matrix p06 U02: `0` = Lose pool/pass 1 only, nonzero = Win/normal pass 1+2; idle `None` uses the normal pool). Provenance: fresh-result builds pass native `bIsWon` via `ByWin/ByLose` -> `0x144e175b0` -> `0x144e2e4e0` -> `0x144e2a3f0` -> `0x144e2c080`; the resumed-save branch (`sm+0x1f0 != 0`) calls `0x144e357c0` and skips rebuild (agent-28 probe) |
docs/gameplay/search_runtime.md:60:- Native pass 1 emits `AppearOn=Lose` souls (`ICE01..03`, all fixed to
docs/gameplay/search_runtime.md:61:  `ToiletMirror`) when `param3 == 0` (Lose).
docs/gameplay/search_runtime.md:72:  yields `GOLD01` + 3 draws; Lose yields `ICE01..03` at `ToiletMirror`).
tests/gameplay/p16_agent39_level_data_tests.cpp:68:    const auto& rows = interact_point_ids();
tests/gameplay/p16_agent39_level_data_tests.cpp:101:    const auto& rows = interact_point_ids();
tests/gameplay/p16_agent46_c02_c09.cpp:554:    input.param3_byte = 1;
tests/gameplay/p16_agent51_search_conformance.cpp:177:    in.para
... [truncated 330 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\ps4_app\\runtime_engine.cpp | Select-Object -Skip 760 -First 50; Write-Output '---p16 tests grep regenerate---'; git grep -n \"regenerate_assignments\" -- src tests | Select-Object -First 20"}
~~~~

Output:

~~~~
    status.search_started = true;
    status.search_active = search_runtime->state().search_active;
    status.search_events = search_runtime->event_count();
    status.search_last_result =
        dg::gameplay::search::search_result_name(search_runtime->state().last_result);
  }
  return true;
}

bool RuntimeEngine::Impl::complete_search(bool win, std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Result, win ? "search_result_win" : "search_result_lose",
              win ? "win" : "lose");
  if (!apply_ui_scenario("drink_result", error)) {
    return false;
  }
  if (search_runtime) {
    if (win) {
      (void)search_runtime->record_level_win();
      status.search_last_result = "win";
    } else {
      if (search_runtime->state().search_active) {
        search_runtime->suspend_search();
      }
      const dg::gameplay::search::StartSearchOutcome outcome =
          search_runtime->start_search_from_lose();
      if (!outcome.ok) {
        return fail(error, "search lose transition failed");
      }
      status.search_last_result = dg::gameplay::search::search_result_name(outcome.result);
      if (search_runtime->state().search_active) {
        search_runtime->suspend_search();
      }
    }
    (void)search_runtime->persist();
    status.search_active = search_runtime->state().search_active;
    status.search_events = search_runtime->event_count();
    if (persistence) {
      status.has_game_save = persistence->has_game_save();
    }
    if (story_state) {
      dg::event_runtime::import_profile_save(
          *story_state, search_runtime->export_profile(),
          dg::event_runtime::export_challenge_save(*story_state));
    }
  }
  return true;
}
---p16 tests grep regenerate---
src/gameplay/search_runtime.cpp:315:void SearchRuntime::regenerate_assignments() {
src/gameplay/search_runtime.h:294:  void regenerate_assignments();
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:456:  // regenerate_assignments() consumes current state: phase 2 -> record win
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:469:    runtime.regenerate_assignments();

~~~~


## 64. ASSISTANT (seq 750, 2027-01-01T02:42:48Z)

### Reasoning

Let me read docs/gameplay/search_rules_recovered.md around lines 250-300 to understand the original caller chain and whether `ByLose` happens on search entry from lose, and what Start(sm,bIsWon,param3) means. Also check p16 test agent28 rebind around 430-500 to see expected regenerated assignments after state changes, and check original probe evidence (agent-28). Also check whether the original BuildSearchAssignments is called at Start (search start) not at construction, and whether persisted SoulAssignments at save time would be the rebuilt ones.

Let me read search_rules_recovered.md 250-300.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\gameplay\\search_rules_recovered.md | Select-Object -Skip 185 -First 115"}
~~~~

Output:

~~~~
`pick_weighted`, `slot_choice`, `draw_record_hex`, `acquire_soul` plus
acquire-side cases).

Addresses:

- `0x144e2a3f0` - `BuildSearchAssignments(this, out, param3)`.
- `0x144e2c080` - `DrawSearchAssignments(this, out, param3, seed_pair)`.
- `0x144e2c9a8` - LCG step inside `DrawSearchAssignments`:
  `imul ebx, [rdi+4], 0x0bb38435; add ebx, 0x3619636b`; at `0x144e2c9bd`
  `or eax, 0x3f800000` builds the `[1,2)` float before subtracting 1.
- `0x144468878` - process seeding in `0x1444679b0`; `srand` IAT
  `0x1468f2e40`, `rand` IAT `0x1468f2e28`. Default branch seeds
  `srand(low32(QPC1))` and stores `low32(QPC2)` via `0x1411a40c0` to global
  `0x14880857c` (float stream state). Fixed branch (wide flags
  `Deterministic` at `0x147553c50`,
  `UseFixedTimeStep` at `0x147553c70`, `FixedSeed` at `0x147553c98`, parsed by
  `0x1412d38c0`) sets `byte[0x1488140b8] = 1` and passes `r15d`, which is
  must-zero on every path: `srand(0)` and global store `0`.
- `0x144e2f820` - category-A grouped uniform pick.

Pseudocode:

```text
BuildSearchAssignments(this, out, param3):
  r = rand()                          # CRT rand, IAT 0x1468f2e28
  seed_pair = { r, r }                # both dwords identical
  DrawSearchAssignments(this, out, param3, &seed_pair)

rng(n):                               # only seed_pair[1] evolves
  new  = (old * 0x0bb38435 + 0x3619636b) mod 2^32
  frac = float32((new >> 9) | 0x3f800000) - 1.0f    # [0,1)
  idx  = trunc(frac * n)
  return new, idx

mode_accepts(mode, param3):
  param3 == 0 : mode in {1, 2}
  param3 != 0 : mode in {0, 2}

# Pass 1 (always, any param3):
for soul with AppearOn array (+0x148/+0x150) passing mode/eligibility:
  bytes = distinct nonzero AppearOn bytes in first-occurrence order
  if len(bytes) == 0: skip
  if len(bytes) == 1: pick bytes[0] without RNG
  else: rng(len(bytes)) -> bytes[idx]
  append 12-byte record { byte slot +0, pad 3, u64 spot_id +4 }
if param3 == 0: return

# Pass 2 (param3 != 0):
items = level bytes (+0x60/+0x68), nonzero, not assigned in pass 1, dedupe
forward Fisher-Yates: for i in 0..n-2: j = i + rng(n - i); swap(i, j)
limit = max(0, min(level+0x58, n))
cap   = clamp(level+0x5c, 0, 100)
for i in 0..limit-1 while A or B nonempty:
  roll = rng(100)
  roll < cap ? (A if A nonempty else B) : (B if B nonempty else A)
```

Candidate lists:

- **A** (category 0): appear-on flag `obj+0x140 == 0` and no `AppearOn` list,
  weight `obj+0xf4 > 0`, mode 0 or 2, eligible (`0x144e2f600`). Selection
  groups by nonzero `u64 group_key obj+0xf8`; key 0 is its own group; group
  weight = `max(member weight)`; two LCG steps: `rng(sum group weights)` over
  groups in first-seen order, then `rng(member_count)` uniform over members
  (second step consumed even for a one-member group).
- **B** (category 1): same weight/mode/appear/eligibility gates; weighted
  pick `rng(sum(max(0, weight)))` then linear walk.

Output record: 12 bytes (`<B3xQ`): byte slot, zero pad, `u64 spot_id`.
`BuildSearchAssignments` then resolves spot IDs through map `+0x320`,
finalizes the assignment state through `0x144e30f80`, and reapplies the
previous assignment through `0x144e33a40` (ref-counted 0x20-byte keys only, no
float math; agent-18).

Caller-chain provenance for `param3` (static probe
`tools/rev/p16_agent28_search_provenance_probe.py`, 81/81 checks): the only
call to `BuildSearchAssignments 0x144e2a3f0` is from `0x144e2e4e0` at
`0x144e2e762`; it forwards its own `dl` argument (`0x144e2e4e3` saves,
`0x144e2e6d8` reloads, `0x144e2e756` sets `r8b`). `0x144e2e4e0` is called by
`0x144e175b0` at `0x144e176cf` (forwarding its `dl` saved at `0x144e175ca`)
and by Blueprint thunk `0x144d22860` at `0x144d228d2` (`setne dl` from the
popped bool arg at `0x144d228cf`). `0x144e175b0` is entered by `ByWin
0x144e16190` with `mov dl,1` (`0x144e164ac`, call `0x144e164b1`) and by
`ByLose 0x144e15ce0` with `xor edx,edx` (`0x144e15fcb`, call `0x144e15
... [truncated 2086 chars]
~~~~


## 65. ASSISTANT (seq 760, 2027-01-01T02:42:51Z)

### Reasoning

This confirms the original logic: "for every fresh Win/Lose result build, param3 = bIsWon: Win -> 1 (pass 1+2 normal pool), Lose -> 0 (pass 1 only / Lose pool)". So in original, a fresh search-from-lose should build assignments with param3=0 → ICE01..03 at ToiletMirror (for level 1, phase 0, no guaranteed fixed soul).

The port's `SearchRuntime::start_search_from_lose()` (search_runtime.cpp:972) only calls `search::start_search_from_lose` (sets last_result=Lose, search_active=true) and does NOT rebuild assignments. Its assignments remain whatever was generated at construction from default profile (last_result=None → param3=1 → normal pool: 3 uniques). Thus fresh GameData.sav saved during a search started via `start_search_from_lose` carries normal-pool assignments (GREED01/PRIDE01/CHARITY01), not Lose-pool (ICE01..03@ToiletMirror). Is that a real mismatch relative to original? Let's make sure there isn't some other step in the flow: In original, when is BuildSearchAssignments called? On result → search transition? The caller chain says ByWin/ByLose are entry points invoked at fresh result build. `start_search_from_lose` mirrors ByLose. The port's `regenerate_assignments()` exists and uses state_ (last_result Lose → param3 0 → ICE). But no flow calls it after start_search_from_lose. Let me check tests p16 agent28 rebind to see if regenerating after lose yields ICE and whether "regenerate_assignments" is intended to be called on start. Read lines 420-500 of test_p16_agent28_search_runtime_rebind.cpp.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tests\\gameplay\\test_p16_agent28_search_runtime_rebind.cpp | Select-Object -Skip 420 -First 95"}
~~~~

Output:

~~~~

  // Valid saved assignments are preserved (no regeneration, no state override).
  {
    sv::ProfileSave profile;
    profile.game_level = 2;
    profile.level_win_count = 4;
    profile.search.in_progress = true;
    profile.search.win = false;
    profile.search.soul_assignments = {
        sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
        sv::SoulAssignment{"WallMirror", "SOULS_SPECIAL_GOLD01"}};
    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(profile);
    DG_CHECK_EQ(report.dropped_soul_assignments, 0);
    DG_CHECK(!report.soul_assignments_regenerated);
    DG_CHECK_EQ(runtime.soul_assignments().size(), 2u);
    DG_CHECK_EQ(runtime.soul_assignments()[0].spot_id, std::string("Gramophone"));
    DG_CHECK_EQ(runtime.soul_assignments()[0].soul_id,
                std::string("SOULS_UNIQUE_PRIDE01"));
    DG_CHECK_EQ(runtime.soul_assignments()[1].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(runtime.soul_assignments()[1].soul_id,
                std::string("SOULS_SPECIAL_GOLD01"));
  }

  // Default profile (empty assignments) regenerates from default state.
  {
    sr::SearchRuntime runtime;
    const sr::ImportReport& report = runtime.last_import_report();
    DG_CHECK(report.soul_assignments_regenerated);
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 3u);
    DG_CHECK(sr::validate_soul_assignments(catalog, assignments).empty());
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
  }

  // regenerate_assignments() consumes current state: phase 2 -> record win
  // (phase 3, level 1) -> Silver01 becomes eligible.
  {
    sv::ProfileSave profile;
    profile.game_level = 1;
    profile.level_win_count = 2;
    profile.search.in_progress = true;
    profile.search.win = true;
    sr::SearchRuntime runtime;
    runtime.import_profile(profile);
    DG_CHECK_EQ(runtime.soul_assignments().size(), 3u);
    DG_CHECK(soul_ids_at(runtime.soul_assignments(), "WallMirror").empty());
    DG_CHECK_EQ(runtime.record_level_win().level_win_count, 3);
    runtime.regenerate_assignments();
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_SILVER01"}));
  }
}

DG_TEST(unmapped_native_records_are_never_invented) {
  const Catalog& catalog = default_catalog();

  // Default state with an empty enum map: all 3 draw records unmapped -> no
  // invented spot assignments.
  {
    const SearchState state = make_initial_state(catalog);
    sp::CatalogDrawContext ctx = sr::make_recovered_draw_context(catalog, state);
    ctx.spot_by_enum.clear();
    const auto assignments = sr::build_soul_assignments(catalog, ctx);
    DG_CHECK(assignments.empty());
  }

  // Level 2 / phase 3 guaranteed Gold01 has no spot byte and survives an empty
  // enum map; the 3 drawn records are dropped as unmapped, never guessed.
  {
    SearchState state = all_uniques_acquired_state(catalog);
    state.game_level = 2;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    state.final_flag_satisfied = true;
    state.unlocked_drinks = {50, 60, 70, 80};
    sr::AssignmentPolicy policy;
    policy.soul_seed = 0x12345678ULL;
    sp::CatalogDrawContext full =
        sr::make_recovered_draw_context(catalog, state, policy);
    const sp::PlacementResult placed = sp::place_catalog_souls(catalog, full);
    DG_CHECK_EQ(placed.assignments.size(), 4u);
    DG_CHECK_EQ(placed.unmapped_records.size(), 0u);

    sp::CatalogDrawContext empty = full;
    empty.spot_by_enum.clear();
    const auto only_fixed = sr::build_soul_assignments(catalog, empty);
    DG_CHECK_EQ(only_fixed.size(), 1u);
    if (only_fixed.size() == 1) {
      DG_CHECK_EQ(only_fixed[0].spot_id, std::string("WallMirror"));
     
... [truncated 84 chars]
~~~~


## 66. ASSISTANT (seq 770, 2027-01-01T02:42:55Z)

### Reasoning

The rebind test doesn't test Lose mode. Let me find where native Lose vectors tested (p06 vectors?) to confirm native_draw_search_assignments with param3=0 gives ICE01..03 at ToiletMirror with the fixed spot byte mapping. Let me check `analysis/gameplay/p06_*` or search vectors U02 in tools/gameplay/p06_search_rules_oracle.py. Also there is `tools/gameplay/p16_agent20_p89_search_trace.py` maybe original trace observed "search assignment" count. Let me run a quick C++ or find vectors. Simpler: check `tools/gameplay/p06_search_rules_oracle.py` or `p06_search_vectors.json` for `param3_byte: 0` outputs. Search files.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem tools\\gameplay -Filter '*p06*' | Select-Object Name; git grep -l \"param3_byte\" -- analysis tools/gameplay | Select-Object -First 10"}
~~~~

Output:

~~~~

Name
----
p06_agent50_conformance.py
p06_agent50_host_probe.cpp
p06_search_rules_oracle.py
analysis/gameplay/p06_agent50_conformance_vectors.json
analysis/gameplay/p16_agent51_extra_vectors.json
analysis/gameplay/p16_agent51_native_vectors.json
tools/gameplay/p06_agent50_conformance.py
tools/gameplay/p16_agent51_search_conformance.py


~~~~


## 67. ASSISTANT (seq 780, 2027-01-01T02:42:58Z)

### Reasoning

Let me query p06 vectors for draw_search_assignments with param3_byte 0 and print expected output. Use python.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nfor p in ['analysis/gameplay/p06_agent50_conformance_vectors.json','analysis/gameplay/p16_agent51_native_vectors.json','analysis/gameplay/p16_agent51_extra_vectors.json']:\n    d=json.load(open(p,encoding='utf-8'))\n    print('==',p, list(d.keys())[:10] if isinstance(d,dict) else len(d))\n    vecs = d.get('vectors') if isinstance(d,dict) else d\n    if not isinstance(vecs,list): print(type(vecs)); continue\n    n=0\n    for v in vecs:\n        if not isinstance(v,dict): continue\n        s=json.dumps(v)\n        if 'param3_byte' in s and ('\\\"param3_byte\\\": 0' in s or 'param3_byte\\\":0' in s) and ('draw' in s.lower()):\n            n+=1\n            if n<=2: print(json.dumps(v)[:1500])\n    print('param3=0 draw vectors:',n)\n\" 2>&1 | Select-Object -First 40"}
~~~~

Output:

~~~~
(no output)
Exit code: 1
~~~~


## 68. ASSISTANT (seq 790, 2027-01-01T02:43:01Z)

### Reasoning

Let me inspect structure of the vector file keys.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\np='analysis/gameplay/p06_agent50_conformance_vectors.json'\nd=json.load(open(p,encoding='utf-8'))\nprint(type(d), list(d.keys()) if isinstance(d,dict) else len(d))\ndef peek(o,depth=0,pre=''):\n    if depth>2: return\n    if isinstance(o,dict):\n        for k,v in list(o.items())[:12]:\n            print(' '*depth*2+k, type(v).__name__, (len(v) if hasattr(v,'__len__') else v) if not isinstance(v,(str,int,float,bool)) else str(v)[:80])\n            if depth<2: peek(v,depth+1)\npeek(d)\n\" 2>&1 | Select-Object -First 60"}
~~~~

Output:

~~~~
<class 'dict'> ['schema', 'task', 'agent', 'description', 'source', 'native_vectors', 'counts', 'rng_comparison', 'divergence_cases']
schema str dgps4.p06_agent50_conformance_vectors/1
task str p06
agent str agent-50 (helper)
description str Normalized native search/collection conformance vectors (acquire/eligibility/dra
source dict 3
  exe dict 4
    path str PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
    size int 151393064
    sha256 str 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
    image_base str 0x140000000
  attribution dict 4
    native_vectors_from str agent-13/help-p06 analysis/rev/p06_agent13_emu_vectors.json
    source_sha256 str 3dd11638110212c3cc3ae1ea8f4c291cb861426918e57fe853618e3fa9f59d17
    helper_branch str agent-13/help-p06
    helper_commit str 2153566fed3679b8f96b49af0a9226fdc6493b45
  normalization_notes list 3
native_vectors dict 4
  acquire list 17
  eligibility list 14
  draw list 7
  build list 2
counts dict 6
  acquire int 17
  eligibility int 14
  draw int 7
  build int 2
  total int 40
  divergence_cases int 12
rng_comparison dict 6
  seed int 305419896
  bound int 100
  count int 5
  native_lcg_sequence list 5
  native_lcg_final_state int 1317237607
  host_splitmix_sequence list 5
divergence_cases list 12

~~~~


## 69. ASSISTANT (seq 800, 2027-01-01T02:43:04Z)

### Reasoning

Let me print native_vectors.draw cases: param3, inputs, outputs.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p06_agent50_conformance_vectors.json',encoding='utf-8'))\nfor v in d['native_vectors']['draw']:\n    inp=v.get('inputs',{})\n    out=v.get('outputs',v.get('expected',{}))\n    print('case',v.get('case') or v.get('name'),'param3=',inp.get('param3_byte'),'records=',json.dumps(out.get('records',out))[:300])\n    if inp.get('param3_byte')==0:\n        print('  FULL INPUT KEYS',list(inp.keys()))\n        print('  spots with appear_on:',[ (s.get('mode'),s.get('appear_on'),s.get('id')) for s in inp.get('spots',[]) if s.get('appear_on')][:6])\n\""}
~~~~

Output:

~~~~
case None param3= 0 records= [{"byte": 3, "id": 17}, {"byte": 4, "id": 19}]
  FULL INPUT KEYS ['param3_byte', 'seed_state', 'level', 'phase', 'final_level_flag', 'level_data', 'spots']
  spots with appear_on: []
case None param3= 1 records= [{"byte": 2, "id": 33}, {"byte": 3, "id": 35}, {"byte": 6, "id": 37}, {"byte": 1, "id": 36}]
case None param3= 1 records= [{"byte": 4, "id": 49}, {"byte": 8, "id": 50}]
case None param3= 1 records= [{"byte": 13, "id": 67}, {"byte": 11, "id": 65}, {"byte": 12, "id": 66}]
case None param3= 1 records= [{"byte": 23, "id": 81}]
case None param3= 1 records= [{"byte": 5, "id": 97}, {"byte": 4, "id": 98}]
case None param3= 1 records= [{"byte": 1, "id": 114}, {"byte": 3, "id": 115}]

~~~~


## 70. ASSISTANT (seq 810, 2027-01-01T02:43:06Z)

### Reasoning

The p06 vectors with param3=0 are synthetic inputs (not catalog). But the recovery logic is clear: param3=0 → pass1 only (AppearOn Lose souls). In the catalog, ICE01..03 have appear_on=["Lose"] and appear_on bytes from fixed_spots→ToiletMirror byte. So a fresh Lose-mode draw would produce ToiletMirror/ICE01..03.

Now, is there a workflow where original calls ByLose not at "start search from lose" but after the result? Yes `ByLose` is the search result/lose transition. The p20 scenario's search stage explicitly models `start_search_from_lose` as fresh result build. In original, the game enters search mode from a Lose result and builds assignments with param3=0 → ICE01..03. The port's `start_search_from_lose()` doesn't rebuild assignments. That is a plausible real behavioral mismatch in the port's r18 adapter/p20 scenario, beyond just stale golden.

But wait: maybe the port's p16 placement was intentionally only regenerated on import, and the test for r18 expects assignments from construction to remain? Let's check what the r18 owner report says about start_search_from_lose and assignments. Search docs/gameplay/search_runtime.md for "start_search_from_lose" and "regenerat". Let me read relevant section in docs and the r18 report (maybe reports/tasks/r18.md on candidate).

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\gameplay\\search_runtime.md | Select-Object -First 24; Write-Output '---r18 mentions---'; Get-ChildItem reports\\tasks\\r18.md -ErrorAction SilentlyContinue | Select-Object Name,Length; Select-String -Path reports\\tasks\\r18.md -Pattern 'assignment|regenerat|start_search|Lose' -Context 1,2 | Select-Object -First 25 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
# Search-mode / collection runtime adapter (r18)

`src/gameplay/search_runtime.{h,cpp}` (`dg_search_runtime` / alias
`dg::gameplay::search_runtime`) is the integration layer between the
dependency-free g03 rules (`dg_search_collection`, see
[`search_mode.md`](search_mode.md)) and the r04/r28 save payloads
(`dg::save::ProfileSave` with embedded `SearchState`). It is **not** the session
controller (r15 owns input/UI/script dispatch) and performs no file I/O.

## Responsibilities

- Assignment generation and validation for
  `BCS_SearchSavedSoulAssignment` / `BCS_SearchSavedRabbitAssignment` lists:
  soul placement runs the recovered native `DrawSearchAssignments` pipeline
  through the `search_native_placement` bridge; rabbit assignment generation has
  no recovered native builder (p06 U05 covers reward/memo gating only) and uses
  an explicitly labelled host fallback builder.
- `import_profile` / `export_profile` / `export_into` mapping between
  `ProfileSave` and the g03 `SearchState` + adapter-owned save fields.
- Thin flow wrappers around every g03 command used by a session, appending
  emitted `SearchEvent`s to a replay log (FNV hash via `event_log_hash()`).
- Synchronous `on_event` observer and an explicit `persist()` checkpoint hook.

## Soul assignment placement (recovered native DrawSearchAssignments; B02 closed)
---r18 mentions---

Name   Length
----   ------
r18.md  16552
L7: - deterministic host-policy generation + validation of `BCS_SearchSavedSoulAssignment` / `BCS_SearchSavedRabbitAssignment` lists (fixed-spot souls + 7 weighted non-fixed souls on plain reward spots; 8 rabbit spots with shuffled `Memo*` tips);
L18: - `resolve_soul_availability` adds `already_owned` / `appear_on` / condition reasons, so fixed-spot souls appear only when eligible; `acquire_soul` rejects `AlreadyOwned`, `UnknownSoul`, `InsufficientCoins`, `NotAvailable`; `collect_soul_at_spot` rejects a fixed-spot mismatch with `SpotNotAllowed`. Verified by silver level-1/3-wins, gold level-2/3-wins, lose-only `ICE01` (10 coins), and DAREKA chain tests.
L19: - `SOULS_SPECIAL_SILVER01` (`allowed_game_levels={1}`, 3 wins, grants `KEY_SILVER`) and `GOLD01` (`allowed_game_levels={2}`, 3 wins, grants `KEY_GOLD`) are both assigned to `WallMirror`; `ICE01..03` are lose-only on `ToiletMirror`. `PRIDE01` unlocks drink 50; `DAREKA01/02/03` cost 50 coins each and rank skills 1/2/3 to 1/2/3; `KEY_GODDESS_FRAGMENT` first grant unlocks drink 120.
L23: - `resolve_rabbit` awards +50 coins per call unless the `rabbit_reward_allowed` hook denies, emits `RabbitFound` / `AchievementUnlocked(32)` / `CoinAdded`, and returns `memo_shown = !challenge_mode && hooks.rabbit_has_memo(...)` (default `false`). Resolving marks `(spot, memo)` and clears `face_down` in the adapter's rabbit assignment.
L29: Verified in `profile_import_export_roundtrip_preserves_fields`, `default_runtime_seeds_initial_state`, `import_clamps_and_regenerates_invalid_data`, `runtime_setters_and_recent_soul_history_limit`, and `persistence_service_roundtrip_and_update_profile` (r28 `PersistenceService::save_profile` / `load_profile` / `update_profile` roundtrip through real temp appdata paths):
L31: - Adapter-mapped fields: `clear_round_index`, `unlocked_drink_ids`, `achieved_ending_ids`, `acquired_tip_ids`, `seen_painting_ids`, `owned_key_item_ids`, `ever_acquired_key_item_ids`, `recent_acquired_soul_ids`, `acquired_soul_counts`, `each_round_win_counts`, all 14 `SearchState` fields (`in_progress`, `win`, `player_alcohol`, `fam_alcohol`, `remaining_search_count`, `max_search_count`, `lock_drink`, `reset_glass_location`, `soul_assignments`, `rabbit_spot_name`, `rabbit_found`, `rabbit_assignments`, `fam_room_documents_read`, `bar_drink_used`), `has_acquired_rabbit_memo`, `coins`, `game_level`, `level_win_count`, `skill_item_ranks`, `fam_room_morning_talk_pending`, `fam_in_room`.
L40: | Session continue/resume/lose/win and event rules | `reports/tasks/g03.md`, `docs/gamepla
... [truncated 2620 chars]
~~~~


## 71. ASSISTANT (seq 820, 2027-01-01T02:43:10Z)

### Reasoning

r18 report is older (before p16 rebind). Now, is start_search_from_lose not regenerating assignments a bug that should be fixed? Let's think carefully about original flow semantics.

In original:
- `ByWin` / `ByLose` are called when search result happens (at start of search from battle result). They call BuildSearchAssignments (which draws) unless resumed flag sm+0x1f0 != 0 (restore from save).
- So if a search starts fresh from a Lose result, assignments are freshly drawn from the Lose pool: ICE01..03 at ToiletMirror.
- The port's search runtime wrapper `start_search_from_lose()` only calls `search::start_search_from_lose` (g03 rules function) and does not regenerate soul assignments. In g03, `start_search_from_lose` is a pure-state transition (no catalog parameter). Since p16 rebind, assignment generation depends on state.last_result; `regenerate_assignments()` uses state_. But no wrapper invokes it after `start_search_from_lose()`/`start_search_from_win()`.

Consequences:
1. In p20 flow, after constructing SearchRuntime (default profile; in_progress=false → last_result=None → normal pool 3 draws), calling `start_search_from_lose()` sets last_result=Lose but leaves the normal-pool 3 assignments (GREED/PRIDE/CHARITY). Original ByLose would generate Lose-pool 3 (ICE01..03@ToiletMirror). So the saved GameData.sav SoulAssignments differ from what the original would write for a search started from a Lose result. On reload/import of that save (in_progress=true, win=false → they set last_result=Lose in import_profile), the saved assignments are kept as valid (because non-empty valid), so the Lose-mode inconsistency persists. If the original resumed from save (resumed flag) it would restore saved assignments too, so the port's own reload is self-consistent, but the generation at fresh search start is wrong.
2. Also `start_search_from_win()` similarly doesn't regenerate; if runtime was previously Lose / or has old assignments, entering a fresh Win search would not rebuild normal assignments.

Wait: maybe the p16 design explicitly says `regenerate_assignments()` should be called at start? Let me check docs/gameplay/search_native_placement.h comments and search_runtime.cpp header to see intended usage. Also check `git show fae2a920` (agent-28 rebind commit) or its message. Let me search commit history for "regenerate_assignments" usage and p16 report/report from agent-28. `reports/helpers/p16-agent-28.md` maybe on candidate. Let's inspect p16 helper report 28 and 2 for intended semantics.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem reports\\helpers\\p16-agent-28.md, reports\\helpers\\p16-agent-2.md -ErrorAction SilentlyContinue | Select-Object Name,Length; Select-String -Path reports\\helpers\\p16-agent-28.md -Pattern 'regenerate|start_search|Lose|ByLose|ICE' -Context 1,2 | Select-Object -First 16 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~

Name            Length
----            ------
p16-agent-28.md  19328
p16-agent-2.md   12654
L5: Search-only helper work on `agent-28/help-p16` for task p16. The first slice
L12: This slice is based on `origin/agent-60/p16` @ `fae2a920` and adds fresh
L16: builds: `ByWin` passes `dl=1`, `ByLose` passes `edx=0`, through
L19: `last_result == Lose ? 0 : 1` matches for fresh results; resumed-save search
L38: ### First slice (merged as `6d8e4523`)
L42: with no native draw pass, no Win/Lose pool split, no `SoulDropCount` /
L44: `import_profile` regenerated assignments before acquiring state/acquired
L50: `0x144e2f600`, independent of the mode byte; pass 1 emits `AppearOn=Lose`
L51: records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0; pass 2
L62: `WallMirror->SILVER01` + 3 weighted draws; level 2 phase 4 Lose ->
L63: `WallMirror->GOLD01` + `ToiletMirror` `ICE01,ICE02,ICE03`; rich Win state (all
L78: ### U02 `param3` provenance (new this slice)
L98: `0x144e164ac` and call at `0x144e164b1`; `ByLose 0x144e15ce0` with
L106: - Conclusion: for every fresh Win/Lose result build `param3 = bIsWon`
L107: (Win -> 1 / normal pass 1+2 pool; Lose -> 0 / pass 1-only Lose pool), matching
L108: the adapter's `last_result == Lose ? 0 : 1`. The host `SearchState` has no


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_native_placement.h -TotalCount 115"}
~~~~

Output:

~~~~
// Drunken Goddess Reflux PS4 port - recovered native search placement bridge
// (task p16, helper agent-2; B02 catalog placement).
//
// Maps the cooked search catalog onto the recovered native
// DrawSearchAssignments body (0x144e2c080, p06 U02):
//
//   1. BCS_GameLevelDataAsset draw fields (exe 0x144de6870 CDO constructor,
//      p16_agent39 evidence):
//        +0x58 SoulDropCount          default 3  (DrawSearchAssignments limit)
//        +0x5c UniqueSoulDrawRate     default 80 (percent, weight cap 0..100)
//        +0x60/+0x68 SoulSpotCandidates default {8,7,3,9} (spot enum bytes)
//      The cooked DA_GameLevel_01..05 assets serialize none of these fields, so
//      every shipped level inherits the CDO values.
//   2. Each cooked soul becomes one NativeDrawSpot (native soul object):
//        id          = 1 + catalog index (stable host id; see native_soul_id)
//        weight      = DrawWeight (obj+0xf4)
//        category    = 1 iff EBCS_SoulCategory::Unique (obj+0x3c; p06 U04
//                      "only exact byte 1 (Unique) bypasses owned count").
//                      All 38 weighted cooked souls are Unique, so every
//                      weighted candidate lands in native pool B.
//        group_key   = nonzero FNV-1a 64 equality surrogate for DrawSeriesID
//                      (native pool-A grouping compares only group_key
//                      equality at obj+0xf8; pool B does not group, and no
//                      shipped weighted soul is category 0).
//        mode        = 0 omitted AppearOn (pass-2 draw pool, flag 0); 1
//                      explicit AppearOn=Lose (pass-1 Lose selection, flag 1,
//                      appear_on bytes from FixedSpotCandidates). Explicit
//                      AppearOn=Win is not present on any cooked soul asset.
//        eligibility = SoulDef::enabled, AppearCondition fields (min level,
//                      allowed levels, RequiredLevelWinCount -> +0x120,
//                      RequiredSoulIDs, RequiredUnlockedSpecialDrinkCount,
//                      RequiredTipID), AcquireEffect.GrantKeyItems.Num()
//                      (+0x198), acquired counts.
//   3. Guaranteed fixed-spot souls without explicit AppearOn (Gold01/Silver01)
//      are placed at their fixed spot only when the recovered eligibility
//      predicate 0x144e2f600 accepts them ("guaranteed when available", p06
//      U03/U04); they consume no draw RNG. Explicit AppearOn=Lose souls
//      (Ice01..03) are produced by native pass 1 on a Lose result
//      (param3_byte == 0); ordinary weighted Unique souls are produced by
//      native pass 2 on a Win result (param3_byte != 0).
//
// The record spot byte is the EBCS_SearchModeInteractPointID numeric value; the
// byte -> catalog spot_short table is supplied by the caller because the enum
// values live in the stripped executable (p16_agent39 evidence). No numeric
// fallback table is invented here; unmapped bytes are reported, never named.

#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/search_collection.h"

namespace dg::gameplay::search_placement {

using search::NativeDrinkElement;
using search::NativeDrawInput;
using search::NativeDrawOutput;
using search::NativeDrawRecord;
using search::NativeDrawSpot;

// BCS_GameLevelDataAsset draw fields (+0x58/+0x5c/+0x60/+0x68), CDO defaults.
struct LevelDrawData {
  int soul_drop_count = 3;
  int unique_soul_draw_rate = 80;
  std::vector<std::uint8_t> soul_spot_candidates{8, 7, 3, 9};
};

struct CatalogDrawContext {
  int level = 1;
  int phase = 0;
  bool final_level_flag = false;
  bool is_challenge_mode = false;
  bool progress_present = true;
  bool flag_satisfied = false;
  std::vector<NativeDrinkElement> unlocked_drinks;
  // Acquired-count map keyed by catalog soul_id; absent == 0.
  std::map<std::string, int> acquired_soul
... [truncated 1862 chars]
~~~~


## 72. ASSISTANT (seq 834, 2027-01-01T02:43:16Z)

### Reasoning

Now let's read p16-agent-28.md lines around 38-70 for what they say about regeneration and Lose.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content reports\\helpers\\p16-agent-28.md | Select-Object -Skip 38 -First 45"}
~~~~

Output:

~~~~

- **Before the rebind:** `build_soul_assignments` used host-only placement
  (fixed spots + plain actor list + `NativeLcg32` Fisher-Yates over the catalog)
  with no native draw pass, no Win/Lose pool split, no `SoulDropCount` /
  `UniqueSoulDrawRate` / candidate-byte inputs, and no enum spot resolution.
  `import_profile` regenerated assignments before acquiring state/acquired
  counts/unlocked drinks, and comments still claimed B02 was open.
- **Recovered placement contract (p06 U02/U03 + agent-2/agent-39):**
  - `place_catalog_souls` runs the recovered native pipeline: guaranteed
    fixed-spot specials (`GOLD01` level 2 / phase >= 3, `SILVER01` level 1 /
    phase >= 3 at `WallMirror`) emitted first via recovered eligibility
    `0x144e2f600`, independent of the mode byte; pass 1 emits `AppearOn=Lose`
    records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0; pass 2
    emits `SoulDropCount` (3) weighted Unique draws over cooked candidate bytes
    `{8,7,3,9}` -> `PaintingLeft`, `PaintingRight`, `Gramophone`, `Armor` using
    recovered 32-bit `NativeLcg32` state from `seed_state`.
  - `spot_by_enum` size 29; mapped bytes 8/7/3/9/12/6 ->
    `PaintingLeft`/`PaintingRight`/`Gramophone`/`Armor`/`ToiletMirror`/
    `WallMirror`; bytes 0/1/27/29/33 remain unmapped and are never invented.
  - Level CDO defaults: `soul_drop_count=3`, `unique_soul_draw_rate=80`,
    candidates `{8,7,3,9}` for levels 1..5.
- **Runtime probes:** default state -> 3 assignments `PaintingRight->GREED01`,
  `PaintingLeft->PRIDE01`, `Armor->CHARITY01`; level 1 phase 3 Win ->
  `WallMirror->SILVER01` + 3 weighted draws; level 2 phase 4 Lose ->
  `WallMirror->GOLD01` + `ToiletMirror` `ICE01,ICE02,ICE03`; rich Win state (all
  Uniques acquired + special drinks `{50,60,70,80}`, seed `0x12345678`) ->
  `WallMirror->GOLD01`, `Gramophone->GREED01`, `Armor->WRATH02`,
  `PaintingLeft->WRATH03`.
- **Residual host-only items kept explicitly labelled:**
  - `build_rabbit_assignments` remains the explicit host builder (8 rabbit
    spots, `Memo*` shuffled with `NativeLcg32`); p06 U05 recovered only
    reward/memo gating, not native rabbit layout generation.
  - `draw_souls()` / `build_soul_draw_pool()` remain legacy host-only
    diagnostics; no runtime flow calls them, and `RuntimeOptions.draw_seed` is
    used only by that legacy diagnostic.
  - `search.win`/`inProgress` -> `last_result` mapping (`None` when not in
    progress and not win) is adapter behavior because the save schema has no
    `None` encoding (r18 report Unknowns).

### U02 `param3` provenance (new this slice)

Static probe `tools/rev/p16_agent28_search_provenance_probe.py` passes 81/81
checks against the original shipping exe (size 151,393,064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):


~~~~


## 73. COMPACTION (seq 844, 2027-01-01T02:43:19Z)

_reason=auto status=completed_

### Compaction summary

<template>
## Objective
- Agent-44 is HELPER on board task `par07` (original-vs-port parity: save/load & progression persistence), assigned row **P07-C**: explain and verify the `GameData.sav` / p20 trace differences at golden lines 724/728/732 against original behavior, confirm fixed or report blocker.
- Deliver `repo\reports\helpers\par07-agent-44.md` on branch `agent-44/help-par07`, push via `python bin\ps4-git.py deliver 44 par07 "<msg>"`, then `fleet-board.py validate par07 --agent 44 --helper` and `helper-done par07 --agent 44 --note "..."`.

## Requirements
- Branch `agent-44/help-par07` already created from `origin/main` (worktree NOT yet modified; no commits/report yet).
- Report must have headings `## Summary`, `## Changes`, `## Verification`, >= 400 bytes, no unchecked `- [ ]`; real commands/hashes/outputs, truthful PASS/BLOCKED/MISMATCH verdict; no rubber-stamps/placeholders.
- Never push to main, never commit original binaries/media/secrets, never touch iOS port; durable work in `repo\` / `.agent\progress\`.
- Helpers take one row per session; owner agent-34 covers P07-D/P07-E, agent-24=P07-A, agent-37=P07-B.
- Also mandated: read `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` row for agent-44 (P93-11: p20 732-rec trace sha 8b579471, ctest 185/185, docs/parity_playthrough.md; compare vs original reference) — overlaps P07-C; announce in #par07 (done) and optionally #p93.

## Decisions
- Confirmed P07-C claim in `#par07` fleet chat at 2027-01-01: "a44 confirming P07-C: p20 GameData.sav + trace lines 724/728/732 vs original. Will independently reproduce fresh candidate trace/GameData and check against original save schema/SoulAssignments placement evidence."
- Use candidate `origin/agent-2/p95` head **a520f1f10b4615923f5560f90e2937974afea171** (p95 head advanced from owner-pinned 2c594d42 via p93 merges ee2d4d54/d8d0a25f/35e15dee/a520f1f1); compare against committed golden on that branch (`analysis/parity/p20_full_playthrough.trace.jsonl` sha 8b579471..., still stale).
- Fresh candidate worktree used for build/run; my `repo\` working tree left on `agent-44/help-par07` at eb38eb2d (clean, no edits yet).

## Work State
### Completed
- Read `TASK.md`, `AGENTS.md` (prompt), ps4-fleet SKILL.md, `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` par07 section, `reports/tasks/p20.md`, `p73.md`, `p95.md`, p16.md excerpts, `docs/parity_playthrough.md`, `docs/gameplay/search_runtime.md`, `docs/architecture/persistence*.md`; fleet-board `show par07` shows claim by agent-34 (helpers 24, 37, 44); par07 owner message in #par07 thread read.
- Created detached candidate worktree: `C:\dgps4-a44\work\par07_a44_cand` at a520f1f1 (from `C:\dgps4-a44\repo` via `git worktree add --detach`).
- Configured/built candidate in `C:\dgps4-a44\work\par07_a44_build` (cmake Ninja Release, `C:/mingw64/bin/gcc.exe`/`c++.exe`, `-DDG_BUILD_TESTS=ON`); targets built: `dg_playthrough`, `dg_save_bcs_tests`, `dg_save_tests`, `dg_persistence_tests` (212/212 ninja steps OK). Full ctest 198/198 not yet run.
- Ran fresh playthrough twice:
  `.\par07_a44_build\bin\dg_playthrough.exe --repo-root par07_a44_cand --out par07_a44_run1 --trace par07_a44_run1\trace.jsonl --summary par07_a44_run1\summary.json` (and `run2`), both exit 0, identical.
  - Fresh trace: 733 records (body 731), 99,258 B, sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, final tick 2674, final screen `load`.
  - Fresh `save_state\GameData.sav`: 4,623 B, sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` (round-trip save & load records both show this in fresh trace lines 725 and 729 1-based).
  - `SystemData.sav` 1,869 B sha `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` (unchanged matches golden); `GameUserSettings.ini` 464 B sha `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` (unchanged); runtime `summary.json` 2,189 B.
- Committed golden on candidate (a520f1f1) `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 records (body 730), 99,102 B, sha `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`; golden json `p20_trace_golden.json` (2,595 B) pins old GameData 5,752 B sha `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`; lines 724 (save GameData), 728 (load GameData), 732 (summary) show old values/5752/732/`save_profile_bytes 5752`.
- Wrote diff tool `C:\dgps4-a44\work\par07_a44_diff.py`; diff summary old vs fresh:
  - Header `evidence` string differs (content not yet inspected in full).
  - Body: records 2..139 equal; NEW inserts one extra `event` at line 140: `{"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}` (p87 level runtime), shifting all subsequent `seq` numbers by +1 and adding `session_entries 559->560`, `session_trace_hash f142f4eacaa64e57 -> be9a6e1aeb039f74`.
  - Other semantic content diffs found beyond seq shift: Fam drink intoxication denominator `1/14` -> `1/6` and `2/14` -> `2/6` in Cheer events (lines ~211, ~670 new) — p87 fam level runtime change (must verify vs original data).
  - Save/load GameData records old lines 724/728 -> new lines 725/729: sha 7a3a1ba2/5752 -> 7d65aa32/4623. Summary line old 732 -> new 733.
  - Many REPLACE blocks in difflib are only seq +1 shifts; need a normalized diff (strip `data.seq`, align by tick/type/name) to enumerate true semantic diffs cleanly.
- Fresh candidate trace lines 724/728/732/733 (1-based) printed: 724=`state result->save save_profile tick2650`; 728=`state save->load load_profile tick2670`; 732=`event save_load_verified tick2674 profile_equal=true...`; 733=summary new counters.

### Active
- Explaining/verifying the GameData.sav delta: old golden 5,752 B sha 7a3a1ba2 vs fresh 4,623 B sha 7d65aa32; owner claims sole file difference is `SearchState.SoulAssignments` 12 -> 3 from merged p16 placement. Not yet verified by parsing both GVAS files.
- Need to obtain/regenerate old 5,752 B GameData.sav bytes (not found on disk; only fresh 4,623 B in runs and `work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav` 4,623 B from earlier 2c594d42 build). Options: build candidate `2c594d42` or its parent with old code, or reconstruct from p73 fixture/tools, or parse old vs new via `tools/gameplay/bcs_save_codec.py` (exists on candidate branch, p12 codec) / `tools/save/gen_bcs_fixtures.py`; old committed trace save records only give hashes.
- Need original-game evidence compare: p73 report says 8/11 `.sav` fixtures byte-identical to original-build captures (fixtures in `src/save/tests/fixtures/` & `tests/gameplay/save_vectors/`, including `bcs_savegame_search_state.sav`, `bcs_savegame_soul_array.sav`, `bcs_savegame_default.sav`); p16 placement evidence says native `DrawSearchAssignments` 0x144e2c080 / `BuildSearchAssignments` 0x144e2a3f0 with cooked `BCS_GameLevelDataAsset` defaults `SoulDropCount=3`, unique draw rate 80, spot candidates `{8,7,3,9}` -> 3 drawn Unique assignments default state (plus fixed-spot souls only when eligible); old 12 likely clean-room/host draw.
- Need to inspect `src/playthrough/playthrough.cpp` save mapping (`search_rt.export_profile()` -> `BcsSaveGame` mapping around lines 1000-1250), search_runtime.cpp `build_soul_assignments` (lines 126-160), `search_native_placement.cpp` to cite exact evidence; verify old trace came from before p16 placement merge (p16.md commits `fae2a920`/`c59f5fa8`).
- Need to run `python tools/gameplay/bcs_save_codec.py` or small script to decode fresh GameData.sav fields (profile values, SearchState.SoulAssignments entries, RabbitAssignments) and old file once obtained.
- Need to inspect header `evidence` diff and normalized semantic trace diff; check `tools/parity/p20_trace_tool.py validate/check-golden`, `tools/parity/run_parity.py validate`, `tools/parity/p20_agent47_scoring_flow_audit.py` behavior on fresh trace vs stale golden (expectations likely fail due to stale pin); note candidate `analysis/parity/p20_trace_golden.json` and docs/parity_playthrough.md still pin old 732/5752/8b579471 (stale golden, must flag as MISMATCH/fix recommendation).
- Need to check original `docs/gameplay/save_format_host.md`, `tests/gameplay/save_vectors`, `src/save/tests/test_bcs_save.cpp` and p20 trace schema validity; maybe run `dg_save_bcs_tests.exe`/`dg_save_tests.exe`/`dg_persistence_tests.exe`.

### Blocked
- No hard blocker; old GameData.sav 5,752 B bytes not yet located/regenerated for direct byte-level diff.

## Next Move
1. Write/run an analysis script to parse fresh `par07_a44_run1\save_state\GameData.sav` with `tools/gameplay/bcs_save_codec.py` (import from `par07_a44_cand\tools\gameplay`) and dump `BCS_SaveGame` fields incl. `SearchState` + `SoulAssignments`/`RabbitAssignments` counts/entries; also dump all other fields.
2. Obtain old 5,752 B GameData.sav: build/run playthrough at candidate commit `2c594d42` or its pre-p16 parent in a second worktree/build (or find old p20 branch artifact) — then GVAS field diff to confirm "solely SoulAssignments 12->3" claim; if not solely, report exact additional field diffs.
3. Normalize old-vs-fresh trace diff (ignore `data.seq` shifts and line index; compare records by (tick,type,name/detail) sequence) and list every true semantic mismatch (level_runtime insert, session_trace_hash, fam `/14`->`/6`, save/load digest+size, header evidence, summary counters).
4. Cross-check original: parse p73 original-capture save fixtures (`src/save/tests/fixtures/bcs_savegame_search_state.sav`, `soul_array.sav`, `default.sav`) and p16 native placement docs/tests (`tests/gameplay/test_p16_agent2_native_placement.cpp`, `docs/gameplay/search_runtime.md`, `analysis/gameplay/p16_agent20_p89_search_trace.json`, `analysis/gameplay/b20_token_evidence.json` line ~485/2604) to confirm original `SoulDropCount=3` / `SoulAssignments` semantics; compare p87 fam max alcohol `6` and `round_cost_base 10` vs original cooked/level data (find level_runtime evidence in `src/gameplay`/data).
5. Run candidate test suite or targeted tests (`ctest --test-dir par07_a44_build` full 198 tests if time allows; at least grep p20/parity tests and run `dg_playthrough_tests`, `dg_save_bcs_tests`, `dg_save_tests`, `dg_persistence_tests`); run `python tools\parity\p20_trace_tool.py validate --trace ...` and `check-golden` against committed golden to document failure.
6. Update board progress (`python bin\fleet-board.py progress par07 <pct> --agent 44 --note "..."`), write `repo\reports\helpers\par07-agent-44.md` with real commands/hashes/tables, P07-C verdict (likely MISMATCH: stale golden trace + golden json/docs pin old 732/5752/8b579471; fresh is 733/4623/47417b66 deterministic; explain GameData delta vs original as PASS/faithful or blocker), commit via `python bin\ps4-git.py deliver 44 par07 "..."`, validate with `python bin\fleet-board.py validate par07 --agent 44 --helper`, then `python bin\fleet-board.py helper-done par07 --agent 44 --note "..."`.

## Relevant Files
- `C:\dgps4-a44\repo`: canonical clone, currently on clean branch `agent-44/help-par07` (base eb38eb2d); report goes to `repo\reports\helpers\par07-agent-44.md`.
- `C:\dgps4-a44\work\par07_a44_cand`: detached worktree at candidate a520f1f1 (contains `tools\gameplay\bcs_save_codec.py`, `analysis\parity\p20_full_playthrough.trace.jsonl` stale golden, `analysis\parity\p20_trace_golden.json`, `docs\parity_playthrough.md`, `src\playthrough\playthrough.cpp`, `src\gameplay\search_runtime.cpp`, `src\gameplay\search_native_placement.cpp`, `src\save\tests\fixtures\`, `reports\tasks\{p20,p73,p16,p95,p93}.md`, `docs\gameplay\save_format_host.md`, `docs\architecture\save_schema_evidence.md`).
- `C:\dgps4-a44\work\par07_a44_build\bin\dg_playthrough.exe` (+ `dg_save_bcs_tests.exe`, `dg_save_tests.exe`, `dg_persistence_tests.exe`): built candidate binaries.
- `C:\dgps4-a44\work\par07_a44_run1\`: fresh run artifacts (`trace.jsonl` 47417b66, `summary.json`, `save_state\GameData.sav` 4623 sha 7d65aa32, `SystemData.sav`, `GameUserSettings.ini`); `par07_a44_run2\` byte-identical trace.
- `C:\dgps4-a44\work\par07_a44_diff.py`: old-vs-fresh trace diff script (currently raw difflib; extend to normalized semantics/GVAS).
- `C:\dgps4-a44\work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav`: 4,623 B fresh-format GameData from earlier 2c594d42 build; `work\p95_a44` detached worktree at 2c594d42.
- `C:\dgps4-a44\bin\fleet-board.py`, `bin\ps4-git.py`, `bin\fleet-talk.py`, `bin\session_archive.py`: fleet tooling.
- `C:\dgps4-a44\repo\docs\ps4\ORIGINAL_VS_PORT_PARITY_AUDIT.md`: par07 rows/rules (P07-C lines ~160-161).
- `C:\dgps4-a44\repo\docs\ps4\P93_P95_BIG_TEAM_SPLIT.md`: agent-44 rows P93-11 and P95-*.
- `C:\dgps4-a44\work\par07_a44_run1\trace.jsonl` lines 725/729/733 (1-based) hold fresh GameData save/load/summary values; old golden lines 724/728/732 hold old values.
- `C:\dgps4-a44\.agent\session-log\latest.md` (previous season p95 helper work), `.agent\progress\` for durable notes.
- `C:\dgps4-cache\original`: original cache (exe/cooked) — no `.sav` files found there; originals referenced via committed derived fixtures/evidence.

## Important Context
- Fresh candidate outputs: trace **733 records / 99,258 B / sha256 47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58**; stale committed golden: **732 records / 99,102 B / sha256 8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8**.
- Fresh `GameData.sav` **4,623 B sha256 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851** vs stale golden **5,752 B sha256 7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7**; SystemData/settings hashes unchanged (`d007c2b8...`, `e57b3c0a...`).
- Fresh trace removes one prior difference and adds `level_runtime` event (tick 2571, seq 10: `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`) and changes fam drink intoxication denominator `/14` -> `/6` at ticks 2575 and 2601; `session_entries` 559->560; `session_trace_hash` `f142f4eacaa64e57`->`be9a6e1aeb039f74`. Need verify these against original data and list as mismatches/golden staleness (owner's summary mentioning only SoulAssignments 12->3 may be incomplete).
- p16 placement evidence: recovered native draw yields 3 unique assignments default (SoulDropCount=3 from cooked `BCS_GameLevelDataAsset` defaults `3/80/{8,7,3,9}`), fixed spot guaranteed souls only when eligible; old 12 assignments likely pre-p16 host behavior; verify by GVAS parse.
- p73 original save format: GVAS FileVersion 3, UE4 522, UE5 1018, engine 5.8.4, class `BCS_SaveGame` (46 props) with nested `BCS_SearchSaveState` (12 props incl. `SoulAssignments` ArrayProperty of structs `{SpotName, SoulID}`, max 256), `SaveDataVersion=3`, unknown-field preservation, 8/11 `.sav` fixtures byte-identical to original-build captures.
- Fleet chat command that hung earlier took >120s because it fetches git refs; it completed in background and sent P07-C confirmation. Avoid unnecessary repeated fleet-talk calls.
- Report must not use unchecked `- [ ]`; use checked or no checkboxes; include exact commands, hashes, outputs, mismatch list, verdict (PASS/BLOCKED/MISMATCH).
</template>


## 74. ASSISTANT (seq 846, 2027-01-01T02:43:19Z)

### Reasoning

Let me continue from the state. I need to finish the P07-C investigation. Key facts so far:

- Old GameData.sav (5,752 B, sha 7a3a1ba2) and fresh (4,623 B, sha 7d65aa32) differ ONLY in `SearchState.SoulAssignments` (12 entries -> 3 entries), proven by GVAS codec round-trip: swapping the field reproduces each byte-for-byte both directions. Excellent.
- Old trace reproduced byte-for-byte from commit 48388701 (pre-p87/p16 merge) — establishes stale golden provenance.
- Fresh trace 733 records, 733 line etc.
- Need to examine old SoulAssignments full list vs fresh list, and determine whether old or fresh matches original behavior. Let me dig into:
  - Old 12 entries list (full).
  - Fresh 3 entries list.
  - p16 evidence: native placement with p20 playthrough state. Actually let's check: fresh entries are PaintingRight->GREED01, PaintingLeft->PRIDE01, Armor->CHARITY01. That's 3 weighted draws over candidate spots. But old had 12 including WallMirror GOLD01/SILVER01, ToiletMirror ICE01..03, etc.

Wait, in old trace the p20 playthrough probably did start_search_from_lose (param3=0), so pass 1 should emit ToiletMirror ICE01..03 on Lose. But fresh has only 3 unique assignments. Hmm, why? Let's check the fresh state at that save point. In playthrough.cpp around line 777 search flow: `search_rt.start_search_from_lose()`. If param3_byte=0 (Lose), pass 1 emits AppearOn=Lose spots → ICE01..03 at ToiletMirror if mode == 0? Let me check docs: "pass 1 emits `AppearOn=Lose` records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0". Hmm, agent-28's report says when mode byte is 0 — "when the mode byte is 0" refers to `param3_byte == 0`? Let's read more carefully: "pass 1 emits `AppearOn=Lose` records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0; pass 2 emits `SoulDropCount` (3) weighted Unique draws". But fresh has exactly 3 weighted draws and no ToiletMirror. Maybe the level 1 search state at this save was after a win? Or the ToiletMirror spots require something else (eligibility, game level). Need to look at the actual playthrough state and placement logic.

Also, fresh save shows `SoulAssignments` 3 entries: PaintingRight GREED01, PaintingLeft PRIDE01, Armor CHARITY01. Is that consistent with native draw? p16 test mentions "level 2 phase 4 Lose -> WallMirror->GOLD01 + ToiletMirror ICE01,ICE02,ICE03". For level 1 phase something, fixed spots? Agent-28: "guaranteed fixed-spot specials (GOLD01 level 2 / phase >= 3, SILVER01 level 1 / phase >= 3 at WallMirror) emitted first via recovered eligibility 0x144e2f600, independent of the mode byte". The fresh save has SearchState with RemainingSearchCount 3, MaxSearchCount 4 — meaning it's a fresh search? Wait RemainingSearchCount=3 with MaxSearchCount=4 means 1 search used? Hmm. Actually p20 trace: save at tick 2650, after search started at tick 2571? Let's inspect the playthrough flow.

Also need to verify fresh 3 assignments against native algorithm or original behavior. p20 trace is a host playthrough; original reference is blocked (no original save digests/tick trace). We should be truthful: GameData delta explained by p16 placement merge; whether the 3 assignments match original native draw can be verified against p16 recovered evidence/native placement vectors and tests. We can check what state drives the draw and whether the p16 native bridge is faithful (recovered draw function calls). The old 12-entry list includes duplicates spots: WallMirror 2x, ToiletMirror 3x, plus Gramophone etc. That looks like host-only placement enumerating many spots rather than native draw count limit 3.

Let me check all old 12 entries and fresh 3 entries, and the state at save. Then check the playthrough flow and search_runtime generate assignments for fresh state. Also check whether fresh assignments are generated by native pipeline, e.g. by running a small probe or reading trace events around search.

Also need to check the p87 fam changes: fresh trace has `fam_alcohol_max=6` vs old 14 and intoxication denom /6 vs /14. The original cooked game_levels.json says DA_GameLevel_01 Rounds[0].FamAlcoholMax = 6. So fresh value 6 matches original cooked data! The old 14 was presumably hardcoded from old FamAlcoholMax default or something. Let me verify original cooked data: game_levels.json DA_GameLevel_01 Rounds[0].FamAlcoholMax = 6. Also `round_cost_base=10` — check original cooked `GetRoundCostBase`: levels base costs `[InternalLevel=0, FamTableLevel=0, FamAlcoholMax?]` Hmm the p87 report said: "GetRoundCostBase 0x144de6ab0: returns the row override when > 0, [InternalLevel=0, FamTableLevel=0, FamA..." truncated. Need to check cooked_costs or round cost table. Let's read p87 report for evidence of round_cost_base for level 1 round 1 = 10 maybe. Also check intoxication denominator: `/6` likely = current FamAlcoholMax? Old /14 maybe hardcoded 14. Need to see original evidence for drink intoxication limit. Check the trace lines around drink events and p87 changes, plus docs/evidence for fam alcohol max. Let's examine.

Also need to check header `evidence` string diff: old evidence `...f142f4eacaa64e57...`? Actually header diff showed replace 'f142f4' -> 'b', 'aca' -> '9', insert 'e1aeb039f7', delete 'e57' — simply session_trace_hash inside evidence string changed. Let me print exact header evidence old/new.

Also normalized diff turned out truncated; I saw only first several opcodes. Need full list of semantic diffs (normalized seq-stripped). Let me run script writing results to file and print counts grouped. There may be many changes related to /14 -> /6 and session hash. Let me get the complete summary.

Also summary record diffs: old line 732 vs new 733; check full JSON difference. Need to enumerate summary field changes (session_entries 559->560, session_trace_hash changed, profile bytes, etc.). Also audio?

Then verify original behavior:
- Cooked DA_GameLevel_01 FamAlcoholMax=6 matches fresh.
- round_cost_base=10: check p87 evidence/native data. Search cooked levels/round costs.
- SoulAssignments fresh 3 entries: Check state; likely start_search from lose at level 1 phase? Need to inspect save state fields `bInProgress`, `RemainingSearchCount` etc. Let's check trace around search events and how save occurred. Also check whether the original native draw would produce exactly those 3 assignments for that state (can run a host probe or compare p16 agent51 native vectors; maybe an existing C++ test computes a similar state). The recovered native DrawSearchAssignments implementation in search_collection.cpp is tested against native vectors. The fresh assignments are deterministic host id mapping; to prove placement follows native pipeline, inspect code call chain and maybe run `dg_playthrough` with a deterministic draw seed anyway.

- Also check p87 fam test vectors: original native captured FamAlcoholMax per round: Level 1 rounds: 6, 12, 18? Actually game_levels.json Rounds[0].FamAlcoholMax=6. Fresh fam_alcohol_max=6 matches Round 1. Old 14 was stale host default? Let's search git history for 14 value in main_game_session.cpp to explain old behavior and confirm stale. `git diff 48388701 HEAD -- src/gameplay/main_game_session.cpp` will show.

- Intoxication denominator: Need original recovered evidence for intoxication formula: maybe `drink_intoxication_max` = FamAlcoholMax? Let's look at main_game_session code and docs/evidence. Fresh /6 vs old /14: likely denominator = fam alcohol max of current round, recovered from p87? Or maybe max alcohol initial = AlcoholMax (14?) Hmm. In old trace /14; fresh /6. Original cooked level 1 first round FamAlcoholMax=6 matches /6. Need evidence for formula denominator. Search for intoxication in source/docs/reports.

- `round_cost_base=10`: likely from recovered `GetRoundCostBase` data. Let's look at p87 docs/analysis for level 1 round 1 cost 10.

Also run candidate tests:
- ctest full? Candidate build has 198 tests. Running full ctest may take a while; can run targeted parity/playthrough tests and maybe full suite in background. Agent-12 already reported ctest 11/11 passes because regex updated to 733. We can run `ctest --test-dir par07_a44_build -R "playthrough|save|persistence|p20|parity" --output-on-failure` and maybe full ctest. Let's check time budget; we've plenty. But full ctest 198 tests might be moderately quick (earlier agent ran 198/198). Let's run in background maybe.

- Run `dg_save_bcs_tests.exe`, `dg_save_tests.exe`, `dg_persistence_tests.exe` directly.

- Run parity tools on fresh trace:
  - `p20_trace_tool.py validate` PASS.
  - `run_parity.py validate` PASS.
  - `p20_trace_tool.py check-golden` on committed golden PASS but fresh FAIL (documented).
  - `p20_agent47_scoring_flow_audit.py --trace fresh` failed 77/79 due to session entries 559->560 and trace hash. Agent-12 reported agent47 fails entries. Let's capture exact output.
  - `p20_agent9_host_integration_check.py` maybe run with built `dg_boot_harness_cli.exe`? Only built dg_playthrough and save test targets. Might be more work. Agent-12 reported agent9 check PASS 10/10. We can optionally run agent35 acceptance audit? Maybe not needed.

- Also verify header evidence literal: docs/parity_playthrough.md pins old values; golden json pins old. Let's inspect `analysis/parity/p20_trace_golden.json` and docs lines mentioning 732/5752/8b579471 etc. Also inspect `p20_agent21_reference_flow` expectations if any. The core deliverable P07-C: explain and verify GameData.sav/trace line differences at 724/728/732 vs original; confirm fixed or report blocker. Owner says stale golden on candidate. We should deliver:
  1. Independent reproduction of fresh and old traces & saves (both deterministic).
  2. Proof old golden reproduced exactly by pre-merge commit 48388701; fresh candidate a520f1f1 produces 733-rec trace 47417b66 and 4,623 B GameData 7d65aa32.
  3. GVAS proof that GameData delta old/fresh is solely SearchState.SoulAssignments 12->3 (round-trip mutation exact hashes both ways).
  4. Explanation: 12 entries old host-only placement (pre-p16 merge), 3 entries fresh = recovered native DrawSearchAssignments SoulDropCount=3 weighted draws from cooked `SoulSpotCandidates {8,7,3,9}` / `UniqueSoulDrawRate 80` defaults (CDO 0x144de6870, draw 0x144e2c080, build 0x144e2a3f0), placed by `search_native_placement.cpp`.
  5. Trace lines 724/728/732 -> fresh 725/729/733: save/load lines with digest/size; verify fresh save/load equality and roundtrip; summary line counters.
  6. Additional trace changes beyond GameData: p87 fam `level_runtime` event (tick 2571) and `/6` intoxication denominator plus `fam_alcohol_max=6`, matching cooked original `game_levels.json` DA_GameLevel_01 round1 FamAlcoholMax=6 and recovered GetRoundCostBase=10. Old 14 was stale host value. Need verify /6 denominator original source (p16_agent12 fam levels?). Let's look for evidence.
  7. Other diffs: `session_entries` 559->560, `session_trace_hash` and header evidence hash; seq shift +1 from line 140 onward; record counts event 557->558.
  8. Verdict: Fresh candidate behavior is faithful (PASS for GameData delta explanation) but P07-C overall probably MISMATCH due to stale committed golden trace/golden json/docs on candidate, causing check-golden/agent47/parity gate failures. Need propose fix scope: regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` (copy from fresh run) + `p20_trace_golden.json` (update pins record/bytes/hash/GameData size+sha, session entries/hash, etc.) + docs/parity_playthrough.md + evidence pins + p20 agent47/agent21 scripts expecting 559 etc. But we cannot modify candidate branch; as helper we just report. Maybe fix scope could be a proposal; branch only includes report.

Let's continue with investigations. First inspect full GVAS old vs fresh SoulAssignments and old `SoulAssignments` complete list. Also check rabbit assignments equal. Also check all 46 top-level fields equal except SearchState.SoulAssignments (already done: only DIFF top field SearchState, and within SearchState only SoulAssignments — output truncated, but script printed only diffs; we need to confirm no other field inside SearchState differed. Since only that printed? The output shows DIFF top field SearchState then SoulAssignments line; if other fields differ they'd print too. It was truncated at 1200 chars for the SoulAssignments line but likely only that one. Let me rerun concise counts.

Let's run multiple shell commands in parallel:
1. Old/new SoulAssignments list + State fields.
2. Normalized diff complete grouped summary + header evidence exact.
3. Inspect git diff for main_game_session.cpp (fam changes) and search_runtime change.
4. Check p87 report and docs for round cost base and intoxication denominator original evidence.
5. Check summary record diff old vs new.

Let me proceed.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport sys, json, copy\nsys.path.insert(0, r\"C:\\dgps4-a44\\work\\par07_a44_cand\\tools\\gameplay\")\nimport bcs_save_codec as c\noldb=open(r\"C:\\dgps4-a44\\work\\par07_a44_old_run\\save_state\\GameData.sav\",\"rb\").read()\nnewb=open(r\"C:\\dgps4-a44\\work\\par07_a44_run1\\save_state\\GameData.sav\",\"rb\").read()\not=c.load_typed(oldb); nt=c.load_typed(newb)\nprint(\"top-level value diffs:\")\nfor k in ot.values:\n    if ot.values[k] != nt.values[k]:\n        print(\" top:\",k)\nprint(\"SearchState diffs:\")\nfor f in ot.values[\"SearchState\"].values:\n    a=ot.values[\"SearchState\"].values[f]; b=nt.values[\"SearchState\"].values[f]\n    if a!=b:\n        print(\"  field:\",f, type(a).__name__, \"old len\", len(a) if hasattr(a,'__len__') else a, \"new len\", len(b) if hasattr(b,'__len__') else b)\nprint(\"\\nOLD SoulAssignments (12):\")\nfor e in ot.values[\"SearchState\"].values[\"SoulAssignments\"]:\n    print(\"  \",e.values)\nprint(\"\\nNEW SoulAssignments (3):\")\nfor e in nt.values[\"SearchState\"].values[\"SoulAssignments\"]:\n    print(\"  \",e.values)\nprint(\"\\nSearchState scalar fields old/new same?\")\nfor f,a in ot.values[\"SearchState\"].values.items():\n    if f not in (\"SoulAssignments\",\"RabbitAssignments\"):\n        print(\"  \",f,\"=\",a,\"| new\", nt.values[\"SearchState\"].values[f])\nprint(\"\\nRabbitAssignments count\", len(ot.values[\"SearchState\"].values[\"RabbitAssignments\"]), len(nt.values[\"SearchState\"].values[\"RabbitAssignments\"]))\nfor a,b in zip(ot.values[\"SearchState\"].values[\"RabbitAssignments\"], nt.values[\"SearchState\"].values[\"RabbitAssignments\"]):\n    if a.values!=b.values: print(\"   rabbit diff\", a.values, b.values)\n'@ | Set-Content -Encoding utf8 par07_a44_assign.py; python par07_a44_assign.py"}
~~~~

Output:

~~~~
top-level value diffs:
 top: SearchState
SearchState diffs:
  field: SoulAssignments list old len 12 new len 3

OLD SoulAssignments (12):
   {'SpotName': 'WallMirror', 'SoulID': 'SOULS_SPECIAL_GOLD01'}
   {'SpotName': 'WallMirror', 'SoulID': 'SOULS_SPECIAL_SILVER01'}
   {'SpotName': 'ToiletMirror', 'SoulID': 'SOULS_UNIQUE_ICE01'}
   {'SpotName': 'ToiletMirror', 'SoulID': 'SOULS_UNIQUE_ICE02'}
   {'SpotName': 'ToiletMirror', 'SoulID': 'SOULS_UNIQUE_ICE03'}
   {'SpotName': 'Gramophone', 'SoulID': 'SOULS_UNIQUE_PRIDE03'}
   {'SpotName': 'GramophoneBox', 'SoulID': 'SOULS_UNIQUE_ORDER01'}
   {'SpotName': 'PaintingRight', 'SoulID': 'SOULS_UNIQUE_LUST03'}
   {'SpotName': 'PaintingLeft', 'SoulID': 'SOULS_UNIQUE_GLUTTONY02'}
   {'SpotName': 'Armor', 'SoulID': 'SOULS_UNIQUE_ENVY01'}
   {'SpotName': 'CounterShelf', 'SoulID': 'SOULS_UNIQUE_GREED04'}
   {'SpotName': 'FamWallet', 'SoulID': 'SOULS_UNIQUE_ENVY03'}

NEW SoulAssignments (3):
   {'SpotName': 'PaintingRight', 'SoulID': 'SOULS_UNIQUE_GREED01'}
   {'SpotName': 'PaintingLeft', 'SoulID': 'SOULS_UNIQUE_PRIDE01'}
   {'SpotName': 'Armor', 'SoulID': 'SOULS_UNIQUE_CHARITY01'}

SearchState scalar fields old/new same?
   bInProgress = True | new True
   bWin = False | new False
   RemainingSearchCount = 3 | new 3
   MaxSearchCount = 4 | new 4
   RabbitSpotName = RabbitBarTable | new RabbitBarTable
   bRabbitFound = True | new True
   PlayerAlcohol = 0 | new 0
   FamAlcohol = 0 | new 0
   bFamRoomDocumentsRead = False | new False
   bBarDrinkUsed = False | new False

RabbitAssignments count 8 8

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; @'\nimport json, difflib\noldp=r\"C:\\dgps4-a44\\work\\par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl\"\nnewp=r\"C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl\"\no=[json.loads(l) for l in open(oldp,encoding=\"utf-8\")]\nn=[json.loads(l) for l in open(newp,encoding=\"utf-8\")]\nprint(\"HEADER old:\", json.dumps(o[0],sort_keys=True)[:2500])\nprint(\"\\nHEADER new:\", json.dumps(n[0],sort_keys=True)[:2500])\nprint(\"\\nHEADER keys diff:\", [k for k in set(o[0])|set(n[0]) if o[0].get(k)!=n[0].get(k)])\ndef norm(r):\n    r=json.loads(json.dumps(r))\n    if isinstance(r.get(\"data\"),dict) and \"seq\" in r[\"data\"]:\n        r[\"data\"].pop(\"seq\")\n    return json.dumps(r,sort_keys=True,separators=(\",\",\":\"))\nob=[norm(x) for x in o[1:-1]]; nb=[norm(x) for x in n[1:-1]]\nsm=difflib.SequenceMatcher(a=ob,b=nb,autojunk=False)\nops=[op for op in sm.get_opcodes() if op[0]!=\"equal\"]\nprint(\"\\nnormalized body diff opcodes:\",len(ops))\nfor tag,i1,i2,j1,j2 in ops:\n    print(f\"--- {tag} old[{i1+2}..{i2+1}] new[{j1+2}..{j2+1}] {i2-i1}->{j2-j1}\")\n    for k in range(i1,i2): print(\"   -\",i1+2+(k-i1),ob[k])\n    for k in range(j1,j2): print(\"   +\",j1+2+(k-j1),nb[k])\nprint(\"\\nSUMMARY old:\", json.dumps(o[-1],sort_keys=True))\nprint(\"\\nSUMMARY new:\", json.dumps(n[-1],sort_keys=True))\n'@ | Set-Content -Encoding utf8 par07_a44_normdiff.py; python par07_a44_normdiff.py > par07_a44_normdiff.txt 2>&1; (Get-Content par07_a44_normdiff.txt | Measure-Object -Line).Lines; Get-Content par07_a44_normdiff.txt -TotalCount 90"}
~~~~

Output:

~~~~
32
HEADER old: {"capture_tool": "dg_playthrough (p20 host composition)", "description": "Deterministic host full playthrough (boot -> title -> pause/settings -> menu -> bar_round -> search -> result -> save -> load) composed from the recovered port modules and the real extracted UI layouts/localization, with real audio cue records projected from the recovered p13 EventScript cue table. The p75 harness exit tail after the final title_entered record (tick 2549) is omitted because play continues Title -> menu. Reference port trace, not an original capture; see docs/parity_playthrough.md.", "evidence": "Stage provenance: boot/title/pause/settings from dg_boot_harness replay_boot_flow (data/config/boot_harness_scenarios.json; Boot.umap order p48/p02); menu from WB_DifficultySelect (analysis/ui/layouts) + scoring_ui::bind_difficulty_select; bar_round from r15 run_full_round_scenario seed=20261229 (559-entry reference trace hash f142f4eacaa64e57) + WB_MainGame/WB_MainGame_Board; search from r18 SearchRuntime default catalog (event log hash 6851bd110e522968) + WB_SearchMode; result from WB_GameOver/WB_Choise + scoring_ui::bind_game_over; save/load from p73 dg_save recovered UE 5.8 format (GVAS BCS_SaveGame GameData.sav, GVAS BCS_SystemSaveGame SystemData.sav, GameUserSettings.ini BCS_GameUserSettings section); audio cues from analysis/parity/p20_av_cue_table.json sha256 5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 (tools/parity/p20_build_av_cue_table.py extracting the unconditional direct PlaySE/PlayBGM commands recovered by tools/gameplay/recover_av_cues.py p13, emitted at each executed script's dispatch tick in the r15 scenario). Original shipping exe reference sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 (not re-executed by this host run).", "provenance": "port host composition (p20): recovered modules dg_boot_harness replay_boot_flow prefix + dg_gameplay_session full-round scenario + dg_search_runtime + dg_ui/UiFlowRuntime real extracted layouts + dg_scoring_ui + dg_save recovered GVAS/INI save/load + p13 recovered AV cue table projection", "scenario": "p20.full_playthrough", "schema": "dg-parity-trace-v1", "screens": ["boot", "title", "menu", "bar_round", "gameplay", "search", "result", "save", "load", "settings", "pause", "video"], "source": "port", "tick_rate": 60, "type": "header"}

HEADER new: {"capture_tool": "dg_playthrough (p20 host composition)", "description": "Deterministic host full playthrough (boot -> title -> pause/settings -> menu -> bar_round -> search -> result -> save -> load) composed from the recovered port modules and the real extracted UI layouts/localization, with real audio cue records projected from the recovered p13 EventScript cue table. The p75 harness exit tail after the final title_entered record (tick 2549) is omitted because play continues Title -> menu. Reference port trace, not an original capture; see docs/parity_playthrough.md.", "evidence": "Stage provenance: boot/title/pause/settings from dg_boot_harness replay_boot_flow (data/config/boot_harness_scenarios.json; Boot.umap order p48/p02); menu from WB_DifficultySelect (analysis/ui/layouts) + scoring_ui::bind_difficulty_select; bar_round from r15 run_full_round_scenario seed=20261229 (559-entry reference trace hash be9a6e1aeb039f74) + WB_MainGame/WB_MainGame_Board; search from r18 SearchRuntime default catalog (event log hash 6851bd110e522968) + WB_SearchMode; result from WB_GameOver/WB_Choise + scoring_ui::bind_game_over; save/load from p73 dg_save recovered UE 5.8 format (GVAS BCS_SaveGame GameData.sav, GVAS BCS_SystemSaveGame SystemData.sav, GameUserSettings.ini BCS_GameUserSettings section); audio cues from analysis/parity/p20_av_cue_table.json sha256 5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 (tools/parity/p20_build_av_cue_table.py extracting the unconditional direct PlaySE/PlayBGM commands recovered by tools/gameplay/recover_av_cues.py p13, emitted at each executed sc
... [truncated 6112 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git diff 48388701 HEAD -- src/gameplay/main_game_session.cpp | Select-Object -First 220"}
~~~~

Output:

~~~~
diff --git a/src/gameplay/main_game_session.cpp b/src/gameplay/main_game_session.cpp
index 77e26235..4e0e9a95 100644
--- a/src/gameplay/main_game_session.cpp
+++ b/src/gameplay/main_game_session.cpp
@@ -12,6 +12,7 @@
 
 #include "gameplay/p16_agent12_fam_session.h"
 #include "gameplay/p16_agent37_fam_session.h"
+#include "gameplay/p87_agent43_fam_level_state.h"
 
 #include <algorithm>
 #include <iomanip>
@@ -23,6 +24,7 @@ namespace dg::gameplay::session {
 
 namespace fam_session = p16_agent12;
 namespace fam_session_a37 = p16_agent37;
+namespace fam_level = dg::gameplay::fam::p87_agent43;
 
 // ---------------------------------------------------------------------------
 // Names / evidence tables
@@ -768,27 +770,97 @@ bool is_bust_outcome(bar::BustOutcome outcome) {
     return outcome == bar::BustOutcome::Busted || outcome == bar::BustOutcome::OverkillBusted;
 }
 
+// p87: recovered BCS_PlayerProgressSubsystem / BCS_GameManager / level data
+// adapter (p87_agent43_fam_level_state.h, native 0x144de6ab0/0x144de6b00/
+// 0x144df0df0/0x144df0c30/0x144e0ab30). SessionContext::round_index is the
+// 1-based round number; native progress+0x274 stores round_index-1 and
+// callers pass +0x274+1 to GetRoundData/GetRoundCostBase.
+fam_level::LevelRuntimeState make_level_runtime_state(const SessionContext& ctx) {
+    fam_level::LevelRuntimeState st;
+    st.game_level_index = ctx.game_level_index;
+    st.round_index = ctx.round_index > 0 ? ctx.round_index - 1 : 0;
+    st.hard_flag =
+        ctx.progress && ctx.progress->difficulty() == scoring::Difficulty::Hard;
+    st.manager_present = true;
+    st.manager_level_count = fam_level::kCookedGameLevelCount;
+    st.epoch = ctx.level_epoch;
+    st.price_scale = ctx.price_scale;
+    st.free_reroll_base = ctx.free_reroll_base;
+    st.free_reroll_bonus = ctx.free_reroll_bonus;
+    st.reroll_epoch_cache = ctx.reroll_epoch_cache;
+    st.reroll_cached_max = ctx.reroll_cached_max;
+    return st;
+}
+
+void store_reroll_cache(SessionContext& ctx, const fam_level::LevelRuntimeState& st) {
+    // Native GetRerollCost mutates +0x66c/+0x670 only on the epoch-mismatch or
+    // count < cachedMax reset path (D1: same-epoch count>=cachedMax leaves
+    // +0x670 unchanged).
+    ctx.reroll_epoch_cache = st.reroll_epoch_cache;
+    ctx.reroll_cached_max = st.reroll_cached_max;
+}
+
+void refresh_recovered_level_state(SessionContext& ctx) {
+    fam_level::LevelRuntimeState st = make_level_runtime_state(ctx);
+    const dg::gameplay::fam::RecoveredGameLevel* level =
+        fam_level::get_current_game_level(st);
+    const int round_number = ctx.round_index > 0 ? ctx.round_index : 1;
+    ctx.hard_modifiers_active = fam_level::select_active_difficulty(st).hard;
+    ctx.fam_alcohol_max = fam_level::current_fam_alcohol_max(st);
+    ctx.reroll_cost =
+        level != nullptr ? fam_level::get_round_cost_base(*level, round_number)
+                         : fam_level::kLevelRerollFallback;
+    ctx.level_round_count =
+        level != nullptr ? static_cast<int>(level->rounds.size()) : 0;
+    ctx.level_fam_alcohol_max =
+        level != nullptr
+            ? fam_level::get_round_data(*level, round_number).fam_alcohol_max
+            : 0;
+    store_reroll_cache(ctx, st);
+}
+
+void sync_reroll_baseline(SessionContext& ctx) {
+    // Host policy: like a Blueprint HUD query with count=0, seed the native
+    // epoch cache on state entry. On an epoch mismatch GetRerollCost stores
+    // (epoch, count=0) and returns cost 0, so the first paid reroll ordinal 1
+    // is charged the recovered round base cost.
+    fam_level::LevelRuntimeState st = make_level_runtime_state(ctx);
+    (void)fam_level::get_reroll_cost(st, 0);
+    store_reroll_cache(ctx, st);
+}
+
 bool handle_reroll(SessionContext& ctx, StateMachine& sm, std::string_view state) {
-    // p16 agent-37: recovered MultiplyCostCoin magnitude throug
... [truncated 6729 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path reports\\tasks\\p87.md -Pattern 'GetRoundCostBase|FamAlcoholMax|intoxicat|AlcoholMax|level_runtime|\\b10\\b' -Context 1,2 | Select-Object -First 30 | ForEach-Object { $_.Line }; Write-Output '---docs game_levels---'; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/extracted/data/game_levels.json',encoding='utf-8'))\nfor a in d['assets']:\n    print(a['name'], [ (r.get('InternalLevel'),r.get('FamTableLevel'),r.get('FamAlcoholMax'),r.get('RerollCostBaseOverride')) for r in a['properties'].get('Rounds',[])[:4] ])\n\""}
~~~~

Output:

~~~~
`FamAlcoholMax`, reroll/change costs use native override/base lookup and the
- Tool versions: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, unicorn
- `GetRoundCostBase` `0x144de6ab0`: returns the row override when `> 0`,
  otherwise the raw level base (`[level+0x50]`, CDO writes 10 at
  `[InternalLevel=0, FamTableLevel=0, FamAlcoholMax=10, override=0]`.
- `GetCurrentFamAlcoholMax` `0x144df0df0`: missing subsystem/level returns 12;
  otherwise uses the current round's `FamAlcoholMax` with difficulty
  `FamAlcoholMaxMultiplier` (`+0x48`, default 1.0; hard = 1.5) and
  `level_runtime` trace events; removed hardcoded `fam_alcohol_max = 14`.
---docs game_levels---
DA_GameLevel_01 [(0, 0, 6, 0), (0, 0, 12, 0), (0, 0, 18, 0)]
DA_GameLevel_02 [(0, 0, 36, 0), (0, 0, 42, 0), (0, 0, 48, 0)]
DA_GameLevel_03 [(0, 0, 66, 0), (0, 0, 72, 0), (0, 0, 78, 0)]
DA_GameLevel_04 [(0, 0, 108, 0), (0, 0, 138, 0), (0, 0, 168, 0)]
DA_GameLevel_05 [(1, 1, 6, 0), (1, 1, 7, 0), (1, 1, 8, 0), (1, 1, 9, 0)]

~~~~


## 75. ASSISTANT (seq 868, 2027-01-01T02:43:42Z)

### Reasoning

Good. Normalized body diff is only 9 opcodes (1 insert + 6 fam drink detail changes + 2 save/load GameData records) — clean. Summary counters difference accounted.

Now need to verify:
1. Original fam evidence: FamAlcoholMax=6 from cooked DA_GameLevel_01 Rounds[0]. `GetCurrentFamAlcoholMax` 0x144df0df0. Old 14 was hardcoded host setup removed in 168298e0. Good. Intoxication denominator /6: this equals FamAlcoholMax? Need to check how ctx.fam_alcohol_max used in drink event. Find in main_game_session.cpp where intoxication= formatter uses fam_alcohol_max. Also check original evidence for bust rule (intoxication >= FamAlcoholMax?). Reports p87 may describe? Let's search source & reports. Actually old code hardcoded ctx.fam_alcohol_max = 14 in scenario; the event detail is just display of `fam_intoxication/fam_alcohol_max`. With recovered max 6, denominator 6. The old value 14 was host test setup, not faithful original. The fresh value 6 is recovered from cooked data and native function. Verify code lines and maybe p87 evidence.

2. round_cost_base=10: p87 report says CDO writes 10 at `[InternalLevel=0, FamTableLevel=0, FamAlcoholMax=10, override=0]` (level base at level+0x50). For DA_GameLevel_01, overrides all 0, so GetRoundCostBase returns level base 10. Good.

3. SoulAssignments fresh 3 vs old 12: Need to verify against original native draw semantics for this specific p20 search state. Let's inspect playthrough.cpp around line 750-900 to see exact search flow and state saved (search started from Lose?). Fresh save has bWin=false, bInProgress=true, RemainingSearchCount=3, MaxSearchCount=4. It seems search started from lose (param3=0), level maybe 1, phase? SearchState in save lacks fields for game level etc. Profile has GameLevel, LevelWinCount, etc. Let's check fresh GameData top-level `GameLevel`, `LevelWinCount` etc. Output of values earlier truncated: GameLevel? Let's print. Also p16 placement in fresh: `make_recovered_draw_context`: ctx.level = state.game_level; ctx.phase = state.level_win_count; param3_byte = last_result == Lose ? 0 : 1. At start_search_from_lose, state.last_result = Lose? Actually start_search_from_lose sets last_result Lose and calls build... Need to check. In p20 playthrough, after result, `search_rt.start_search_from_lose()` (line 777). Wait line 777 is earlier maybe in bar_round stage? There are two places? Let's inspect playthrough.cpp around 740-900 to understand order. Fresh saved GameData has SearchState.iInProgress true etc. after `start_search_from_lose`; GameLevel maybe 1, LevelWinCount 0; `phase = level_win_count = 0`. For param3=0 (Lose), native Draw runs pass 1 AppearOn=Lose eligible spots: ICE01..03 at ToiletMirror? But fresh does not have them. Why? In native placement, pass1 AppearOn spots require spot eligible (game level/phase?). Let's inspect what makes ToiletMirror ICE eligible: maybe ToiletMirror object mode = 2? Or required level? Wait agent-28 report "pass 1 emits AppearOn=Lose records (ICE01..03 at ToiletMirror) when the mode byte is 0". Hmm but fresh doesn't have them. Maybe because start_search_from_lose sets last_result? Let's check. Or maybe because in p20 playthrough search start actually from win? Let's check the trace around search start and what state saved.

Let's inspect playthrough.cpp and search_runtime `start_search_from_lose` / `start_search_from_win` / `import_profile` / `build_soul_assignments`. Also look at fresh trace records between search start and save. Also check SearchState from fresh GVAS `bWin=false`. If `start_search_from_lose`, param3=0. Yet no ToiletMirror ICE entries. Maybe those ToiletMirror spots have `appear_on=Win`? Agent-28 said pass 1 emits AppearOn=Lose records when mode byte is 0 — but maybe `appear_on` list includes values and spot mode conditions with `param3`; let's inspect `search_native_placement.cpp` and catalog data. Maybe `ToiletMirror` spots require level >= 2 or `win_count`/seed etc. Let's look at spot definitions in `search_collection_data.inc` or `analysis/gameplay/search_mode.json` for ICE01-03. Search for `ICE01` in data include.

Let's run targeted queries. Also check reports p16-agent-2/28 for p20 scenario/fresh default state result. Also run existing `tests/gameplay/test_p16_agent2_native_placement.cpp` maybe run its exe? Build has tests; identify test binary for native placement and run it. Let's list ctest names matching p16/search/save/parity/p20. And run ctest targeted in background maybe.

Let's first inspect the search flow and ICE condition.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\playthrough\\playthrough.cpp | Select-Object -Skip 735 -First 165"}
~~~~

Output:

~~~~
            int total = 0;
            int level = 0;
            if (std::sscanf(entry.detail.c_str(), "xp=%lld total_xp=%d level=%d", &xp, &total,
                            &level) == 3 &&
                xp != 0) {
                Obj score;
                score["target"] = string_field("xp.total");
                score["value"] = int_field(total);
                score["delta"] = int_field(xp);
                score["reason"] = string_field("battle_xp");
                add("score", tick, std::move(score));
                ++session_score_records;
            }
        }
    }
    result.session_entries = static_cast<int>(round.trace.size());
    result.session_ticks = static_cast<int>(round.ticks);
    result.counters["session_entries"] = static_cast<long long>(round.trace.size());
    result.counters["session_ticks"] = static_cast<long long>(round.ticks);
    result.counters["session_states"] = static_cast<long long>(round.visited_states.size());
    result.counters["session_score_records"] = session_score_records;
    result.counters["script_dispatches"] = script_dispatches;
    result.counters["audio_cue_records"] = audio_cue_records;
    result.counters["audio_cue_bgm"] = audio_cue_bgm;
    result.counters["audio_cue_one_shot"] = audio_cue_one_shot;
    result.counters["audio_cue_scripts"] =
        static_cast<long long>(audio_cue_scripts.size());
    result.notes.push_back(
        "bar_round = r15 run_full_round_scenario(seed=" + std::to_string(options.session_seed) +
        ") entries=" + std::to_string(round.trace.size()) + " ticks=" +
        std::to_string(round.ticks) + " fnv_hash=" + round.trace_hash +
        "; WB_MainGame/WB_MainGame_Board mounted from extracted layouts; " +
        std::to_string(audio_cue_records) + " audio cue records from " +
        std::to_string(audio_cue_scripts.size()) +
        " executed scripts via recovered p13 table");

    // -----------------------------------------------------------------------
    // Stage 3: search -> r18 SearchRuntime (lose start, interaction, fixed
    // soul collection, rabbit reward, counter reduction) + WB_SearchMode.
    // -----------------------------------------------------------------------
    sr::SearchRuntime search_rt(search::default_catalog());
    const search::StartSearchOutcome search_start = search_rt.start_search_from_lose();
    if (!search_start.ok) {
        return fail("SearchRuntime::start_search_from_lose failed");
    }
    const search::InteractionOutcome interaction =
        search_rt.execute_interaction("ToiletMirror");
    if (!interaction.ok) {
        return fail("SearchRuntime::execute_interaction(ToiletMirror) failed: " +
                    interaction.error);
    }
    const search::AcquireSoulResult soul =
        search_rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    if (!soul.ok) {
        return fail("SearchRuntime::collect_soul_at_spot(WallMirror, SOULS_SPECIAL_SILVER01) "
                    "failed");
    }
    const search::RabbitResult rabbit = search_rt.resolve_rabbit("RabbitBarTable");
    if (!rabbit.ok) {
        return fail("SearchRuntime::resolve_rabbit(RabbitBarTable) failed: " + rabbit.error);
    }
    const search::NativeCounterOutcome reduced = search_rt.reduce_search_count();
    if (!reduced.changed) {
        return fail("SearchRuntime::reduce_search_count did not change the counter");
    }
    {
        Obj state;
        state["screen"] = string_field("search");
        state["phase"] = string_field("replace");
        state["from"] = string_field("bar_round");
        state["raw"] = string_field("search_mode");
        state["stack_depth"] = int_field(2);
        add("state", kBaseSearch, std::move(state));
    }
    const std::vector<search::SearchEvent>& search_events = search_rt.event_log();
    for (const search::SearchEvent& ev : search_events) {
        Obj record;
        record["n
... [truncated 4410 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'SearchRuntime::start_search_from_lose|SearchRuntime::start_search_from_win|SearchRuntime::regenerate_assignments|SearchRuntime::import_profile' -Context 0,48 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") } | Select-Object -First 1; Write-Output '=== ICE data ==='; Select-String -Path src\\gameplay\\search_collection_data.inc -Pattern 'ICE01|ToiletMirror' -Context 1,4 | Select-Object -First 12 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L315: void SearchRuntime::regenerate_assignments() {
=== ICE data ===
L26:   catalog.main.escape_special_soul_ids = {"SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02", "SOULS_UNIQUE_ICE03"};
  catalog.main.self_destruct_trick = 3;
  catalog.main.self_destruct_use_count = 3;
  catalog.main.check_skill_item = 1;

L1611:     s.spot_short = "ToiletMirror";
    s.actor_name = "BP_InteractObjectReward_C_14";
    s.asset_name = "";
    s.script = "";
    s.actor_class = InteractActorClass::Reward;
L3208:     s.asset_name = "DA_Soul_Unique_Ice01";
    s.soul_id = "SOULS_UNIQUE_ICE01";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_ICE01_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE01_010";
L3209:     s.soul_id = "SOULS_UNIQUE_ICE01";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_ICE01_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE01_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE01_TEXT";
L3211:     s.name_key = "SOULS_UNIQUE_ICE01_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE01_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE01_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE01_020";
    s.has_required_coin = true;
L3212:     s.description_main_key = "SOULS_UNIQUE_ICE01_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE01_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE01_020";
    s.has_required_coin = true;
    s.required_coin = 10;
L3213:     s.description_sub_key = "SOULS_UNIQUE_ICE01_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE01_020";
    s.has_required_coin = true;
    s.required_coin = 10;
    s.guaranteed = true;
L3214:     s.accept_description_key = "SOULS_UNIQUE_ICE01_020";
    s.has_required_coin = true;
    s.required_coin = 10;
    s.guaranteed = true;
    s.draw_weight = 0;
L3221:     s.fixed_spots = {"ToiletMirror"};
    s.acquire_script = "";
    s.passive_effect.present = true;
    s.passive_effect.alcohol_max_bonus = 5;
    s.passive_effect.hand_limit_bonus = 0;
L3246:     s.fixed_spots = {"ToiletMirror"};
    s.appear_condition.present = true;
    s.appear_condition.min_game_level = 0;
    s.appear_condition.allowed_game_levels = {};
    s.appear_condition.required_level_win_count = 0;
L3251:     s.appear_condition.required_soul_ids = {"SOULS_UNIQUE_ICE01"};
    s.appear_condition.required_unlocked_special_drink_count = 0;
    s.appear_condition.required_tip_id = "";
    s.acquire_script = "";
    s.passive_effect.present = true;
L3278:     s.fixed_spots = {"ToiletMirror"};
    s.appear_condition.present = true;
    s.appear_condition.min_game_level = 0;
    s.appear_condition.allowed_game_levels = {};
    s.appear_condition.required_level_win_count = 0;

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_native_placement.cpp | Select-Object -Skip 215 -First 170"}
~~~~

Output:

~~~~
    const auto* spot = catalog.find_spot(soul.fixed_spots.front());
    if (spot == nullptr || spot->is_rabbit) continue;
    PlacementAssignment assignment;
    assignment.spot_byte = 0;
    assignment.spot_short = std::string(spot->spot_short);
    assignment.soul_id = std::string(soul.soul_id);
    assignment.native_soul_id = static_cast<std::uint64_t>(index) + 1;
    assignment.fixed_guaranteed = true;
    result.assignments.push_back(std::move(assignment));
  }

  // 2. Recovered DrawSearchAssignments (0x144e2c080) over the catalog table.
  result.draw = search::native_draw_search_assignments(input);

  // 3. Resolve output records; unknown spot bytes / soul ids stay unmapped.
  for (const NativeDrawRecord& record : result.draw.records) {
    const auto spot_it = ctx.spot_by_enum.find(static_cast<std::uint8_t>(record.byte));
    const std::string soul_id = catalog_soul_id(catalog, record.id);
    if (spot_it == ctx.spot_by_enum.end() || soul_id.empty()) {
      result.unmapped_records.push_back(record);
      continue;
    }
    PlacementAssignment assignment;
    assignment.spot_byte = record.byte;
    assignment.spot_short = spot_it->second;
    assignment.soul_id = soul_id;
    assignment.native_soul_id = record.id;
    assignment.fixed_guaranteed = false;
    result.assignments.push_back(std::move(assignment));
  }
  return result;
}

}  // namespace dg::gameplay::search_placement

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_gamedata_fresh.json',encoding='utf-8'))['values']\nfor k in ['GameLevel','LevelWinCount','ClearRoundIndex','ChallengeBattleRound','PlayerLevel','Difficulty','AlcoholMax','RunAlcoholConsumed','SaveDataVersion','Coins','UnlockedDrinkIDs']:\n    print(k,'=',d.get(k))\n\"; Write-Output '---search trace events---'; python -c \"\nimport json\nrs=[json.loads(l) for l in open(r'C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl',encoding='utf-8')]\nfor i,r in enumerate(rs,1):\n    if r.get('tick',0)>=2560 and r.get('tick',0)<=2660 and r.get('type') in ('event','state','save','score'):\n        s=json.dumps(r,sort_keys=True)\n        if any(w in s for w in ['search','Search','save','load','result','level_runtime','drink']):\n            print(i, s[:260])\n\" | Select-Object -First 70"}
~~~~

Output:

~~~~
GameLevel = 1
LevelWinCount = 0
ClearRoundIndex = 0
ChallengeBattleRound = 0
PlayerLevel = 1
Difficulty = Normal
AlcoholMax = 0
RunAlcoholConsumed = 0
SaveDataVersion = 3
Coins = 50
UnlockedDrinkIDs = [10, 20]
---search trace events---
140 {"data": {"seq": 10, "state": "Start"}, "detail": "level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false", "name": "level_runtime", "tick": 2571, "type": "event"}
158 {"data": {"seq": 28, "state": "ShuffleDrinksOnBoard"}, "detail": "ok=true pattern=0 glasses=3", "name": "setup_drink_deck", "tick": 2572, "type": "event"}
181 {"data": {"seq": 51, "state": "SelectGlassPlayer"}, "detail": "slot=0 drink=10", "name": "glass_selected", "tick": 2574, "type": "event"}
184 {"data": {"seq": 54, "state": "SelectGlassPlayer"}, "detail": "Glass.Selected slot=0 drink=10", "name": "send_event", "tick": 2574, "type": "event"}
192 {"data": {"seq": 62, "state": "SelectGlassBartender"}, "detail": "slot=1 drink=10", "name": "glass_selected_fam", "tick": 2575, "type": "event"}
193 {"data": {"seq": 63, "state": "SelectGlassBartender"}, "detail": "Glass.Selected.Fam slot=1 drink=10", "name": "send_event", "tick": 2575, "type": "event"}
210 {"data": {"seq": 80, "state": "Cheer"}, "detail": "actor=Player drink=10 delta=1 outcome=Safe intoxication=1/14", "name": "drink", "tick": 2575, "type": "event"}
211 {"data": {"seq": 81, "state": "Cheer"}, "detail": "actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/6", "name": "drink", "tick": 2575, "type": "event"}
244 {"data": {"seq": 114, "state": "ShuffleDrinksOnBoard"}, "detail": "ok=true pattern=1 glasses=3", "name": "setup_drink_deck", "tick": 2577, "type": "event"}
267 {"data": {"seq": 137, "state": "SelectGlassPlayer"}, "detail": "slot=0 drink=10", "name": "glass_selected", "tick": 2579, "type": "event"}
270 {"data": {"seq": 140, "state": "SelectGlassPlayer"}, "detail": "Glass.Selected slot=0 drink=10", "name": "send_event", "tick": 2579, "type": "event"}
278 {"data": {"seq": 148, "state": "SelectGlassBartender"}, "detail": "slot=1 drink=10", "name": "glass_selected_fam", "tick": 2580, "type": "event"}
279 {"data": {"seq": 149, "state": "SelectGlassBartender"}, "detail": "Glass.Selected.Fam slot=1 drink=10", "name": "send_event", "tick": 2580, "type": "event"}
296 {"data": {"seq": 166, "state": "Cheer"}, "detail": "actor=Player drink=10 delta=1 outcome=Safe intoxication=2/14", "name": "drink", "tick": 2580, "type": "event"}
297 {"data": {"seq": 167, "state": "Cheer"}, "detail": "actor=Fam drink=10 delta=1 outcome=Safe intoxication=2/6", "name": "drink", "tick": 2580, "type": "event"}
329 {"data": {"seq": 199, "state": "ShuffleDrinksOnBoard"}, "detail": "ok=true pattern=1 glasses=3", "name": "setup_drink_deck", "tick": 2582, "type": "event"}
352 {"data": {"seq": 222, "state": "SelectGlassPlayer"}, "detail": "slot=0 drink=10", "name": "glass_selected", "tick": 2584, "type": "event"}
355 {"data": {"seq": 225, "state": "SelectGlassPlayer"}, "detail": "Glass.Selected slot=0 drink=10", "name": "send_event", "tick": 2584, "type": "event"}
363 {"data": {"seq": 233, "state": "SelectGlassBartender"}, "detail": "slot=1 drink=10", "name": "glass_selected_fam", "tick": 2585, "type": "event"}
364 {"data": {"seq": 234, "state": "SelectGlassBartender"}, "detail": "Glass.Selected.Fam slot=1 drink=10", "name": "send_event", "tick": 2585, "type": "event"}
381 {"data": {"seq": 251, "state": "Cheer"}, "detail": "actor=Player drink=10 delta=1 outcome=Safe intoxication=3/14", "name": "drink", "tick": 2585, "type": "event"}
382 {"data": {"seq": 252, "state": "Cheer"}, "detail": "actor=Fam drink=10 delta=1 outcome=Safe intoxication=3/6", "name": "drink", "tick": 2585, "type": "event"}
423 {"data": {"seq": 293, "state": "ShuffleDrinksOnBoard"}, "detail": "ok=true pattern=0 glasses=3", "name": "setup_drink_deck", "tick": 2587, "type": "event"}
446 {"data": {"seq": 316, "state": "SelectGlassPlayer"}, "detail": "slot=0 drink=10", "name": "glass_sele
... [truncated 4911 chars]
~~~~


## 76. ASSISTANT (seq 890, 2027-01-01T02:43:53Z)

### Reasoning

Wait! Important detail: the trace lines 210/296/381/575/669 are *Player* drink events with /14? Let's recheck: line 210 is `actor=Player drink=10 ... intoxication=1/14`, line 211 is `actor=Fam ... 1/6`. My normalized diff reported old[210] vs new[211] as old line "actor=Fam ... 1/14" -> new line "actor=Fam ... 1/6"? Wait the printed script uses `i1+2` where index i1 corresponds to old body index (o[1:-1][0] is record line 2). In difflib opcode i1 is index in ob, so line number = i1+2. It printed old 210 `actor=Fam ... 1/14`? But the trace output line 210 is `actor=Player ... 1/14` and 211 is `actor=Fam ... 1/6`. Hmm the diff script printed old[210] as `actor=Fam`, which would correspond to... Let me check: old file record line 210 vs fresh record line? In old, there is no inserted level_runtime at 140, so all lines after 140 shift by 1: old line 210 = fresh line 211 = Fam. Yes old line 210 is Fam with 1/14; fresh line 210 is Player 1/14 (unchanged), fresh line 211 is Fam 1/6. So the diff is only Fam denominator, Player stays /14. Good. That matches `fam_alcohol_max` 14 -> 6; player alcohol max still 14 (host scenario sets ctx.player_alcohol_max=14? Hmm original player max maybe 14? Old and fresh both /14 for Player, and the diff didn't show Player differences). Let's verify old line 210 content directly. Yes normalized diff says old line 210 actor=Fam 1/14 -> new line 211 actor=Fam 1/6. So only Fam.

So fresh FamAlcoholMax=6 from cooked DA_GameLevel_01 rounds[0], old hardcoded 14. Player max 14 unchanged (not part of this delta).

Now about search: `SearchRuntime search_rt(search::default_catalog())` -> constructor imports default profile, which regenerates assignments via `build_soul_assignments` for default state? Then `start_search_from_lose()` regenerates assignments? Let's inspect `start_search_from_lose` behavior and `regenerate_assignments()`. We saw truncated. Let's read relevant functions in `search_runtime.cpp` around start_search and regenerate. Also check why no ICE assignments: `ToiletMirror` spots ICE01..03 are fixed_spots at ToiletMirror; start_search_from_lose has param3=0 -> pass 1 maybe only adds records for spots whose `appear_on` is non-empty, and ICE are `fixed_spots` not appear_on? In p16 draw, spots are built from native spot map (BCS_SearchInteractObjectData) for object classes in catalog? Let's understand placement: fresh 3 assignments all unique weighted (PaintingRight, PaintingLeft, Armor). `SoulDropCount=3`. ICE lines aren't included because their spot objects in native spot map maybe map has `AppearOn` conditions and `param3_byte`? Hmm agent-28 report says level 2 phase 4 Lose -> `WallMirror->GOLD01` + `ToiletMirror` `ICE01,ICE02,ICE03`. For level 1 phase? GOLD01 fixed requires level 2 / phase>=3. ICE01..03 might be fixed-spot? Actually ICE souls have fixed_spots {"ToiletMirror"} and appear_condition maybe `Win`? Let's inspect the catalog for ICE entries; `fixed_spots = ToiletMirror`; they might be "AppearOn" spot objects with fixed spot soul list? Let's read placement code/spot mapping. Let's look at fresh trace search events: the playthrough executes `execute_interaction("ToiletMirror")` successfully - maybe the interaction gives ICE spot? Wait collect_soul_at_spot WallMirror SILVER01 succeeds even though fresh saved assignments are only 3 (GREED01/PRIDE01/CHARITY01). How can collect SILVER01 at WallMirror succeed? Maybe collect_soul_at_spot in g03 doesn't require assignment? Or fresh assignments in save at tick 2650 are after interactions and `start_search_from_lose`? Wait the saved game at stage 5 is `search_profile` exported at tick 2612. During the search stage, interactions may mutate state / assignments? Hmm fresh saved SoulAssignments = 3 entries; but playthrough successfully collects SILVER01 at WallMirror; maybe g03 collect takes soul ID and grants it regardless of assignment, or maybe state had WallMirror SILVER01 in another list? Wait old had WallMirror GOLD01 and SILVER01 entries. Fresh only 3 entries yet collect succeeded. Need not worry; but let's understand the save snapshot: `search_profile` exported after search stage; `SoulAssignments` from search runtime. Perhaps `collect_soul_at_spot` checks state assignment? Let's check search_runtime/collection code. Unless the saved `SoulAssignments` is regenerated at export time? Or maybe `start_search_from_lose` calls `native_draw_search_assignments` with seed/state; then interaction at ToiletMirror maybe changes `SoulAssignments` to only picked ones? Hmm.

Wait fresh saved SoulAssignments 3 = weighted unique draws. But playthrough calls `collect_soul_at_spot("WallMirror","SOULS_SPECIAL_SILVER01")` which succeeded. Maybe `search_runtime.cpp` collect_soul_at_spot allows if assignment matches OR fixed-spot eligibility? Let's inspect code. Also `execute_interaction("ToiletMirror")` maybe doesn't require ICE assignments. And the save GameData shows `SearchState.RemainingSearchCount=3`, `MaxSearchCount=4` — reduced from 4 to 3. `bInProgress=true`, `bWin=false`. It seems search state is active with 3 weighted SoulAssignments (Uniques). Where are SILVER01/ICE? Maybe `collect_soul_at_spot` handles fixed-spot soul separately without placing in assignments (or state had 12 old). Let's check search_runtime collect code and start_search_from_lose.

Also let's check `SearchRuntime::regenerate_assignments` around L315.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_runtime.cpp | Select-Object -Skip 300 -First 130; Write-Output '=== start_search ==='; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'SearchRuntime::start_search_from_lose|SearchRuntime::start_search_from_win|SearchRuntime::collect_soul_at_spot' -Context 0,55 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\"); \"-----\" }"}
~~~~

Output:

~~~~
}

void SearchRuntime::set_persist_callback(RuntimeHooks::PersistProfileFn callback) {
  runtime_hooks_.persist_profile = std::move(callback);
}

bool SearchRuntime::has_persist_callback() const {
  return static_cast<bool>(runtime_hooks_.persist_profile);
}

void SearchRuntime::reset_draw_rng(std::uint64_t seed) {
  draw_rng_ = search::DeterministicRng(seed);
}

void SearchRuntime::regenerate_assignments() {
  soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
  rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
}

void SearchRuntime::set_alcohol(double player_alcohol, double fam_alcohol) {
  player_alcohol_ = clamp_double(player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
}

void SearchRuntime::set_search_counts(int remaining, int max_count) {
  // Native sm+0x74/sm+0x78 are plain int32s; ReduceSearchCount has no lower
  // clamp (0 -> -1) and OnUpdateAlcohol owns max/current reconciliation. Keep
  // only the defensive kMaxCounter guard; do not clamp remaining to >= 0 or
  // clamp it down to max.
  max_search_count_ = clamp_int(max_count, 0, kMaxCounter);
  remaining_search_count_ = clamp_int(remaining, -kMaxCounter, kMaxCounter);
  state_.search_available_count = remaining_search_count_;
}

void SearchRuntime::set_skip_next_search_cost_reduction(bool value) {
  state_.skip_next_search_cost_reduction = value;  // native sm+0x159
}

void SearchRuntime::set_lock_drink(std::string value) {
  dg::save::ProfileSave tmp;
  tmp.search.lock_drink = std::move(value);
  dg::save::sanitize_profile_save(tmp);
  lock_drink_ = std::move(tmp.search.lock_drink);
}

void SearchRuntime::set_reset_glass_location(bool value) {
  reset_glass_location_ = value;
}

search::NativeCounterOutcome SearchRuntime::update_alcohol_search_count(
    bool drinker_ready, bool flag_1f2, bool flag_213) {
  search::NativeAlcoholRule rule;
  // Native drinkerStatus+0x124 is int32; r04 keeps alcohol as a double. C++
  // truncation toward zero matches the signed idiv input assumption.
  rule.alcohol_current = static_cast<int>(player_alcohol_);
  rule.denominator = catalog_->main.search_available_count_denominator;
  rule.max_search_count = catalog_->main.max_search_available_count;
  auto out = search::native_on_update_alcohol(rule, max_search_count_,
                                              remaining_search_count_, flag_1f2,
                                              flag_213, drinker_ready);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::reduce_search_count() {
  auto out = search::native_reduce_search_count(
      remaining_search_count_, state_.skip_next_search_cost_reduction);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::clear_search_count() {
  auto out = search::native_clear_search_count(remaining_search_count_);
  state_.search_available_count = remaining_search_count_;
  return out;
}

bool SearchRuntime::can_resume_from_save(int native_save_version) const {
  // The runtime instance was created from / imported a save, so save_present is
  // true here; callers validating a raw save before import use
  // search::native_can_resume_from_save directly.
  return search::native_can_resume_from_save(
      true, native_save_version, state_.search_active || state_.suspended_search);
}

std::vector<std::string> SearchRuntime::assigned_souls_at(std::string_view spot_short) const {
  std::vector<std::string> out;
  for (const auto& assignment : soul_assignments_) {
    if (assignment.spot_id == spot_short) out.push_back(assignment.soul_id);
  }
  return out;
}

const dg::save::RabbitAssignment* SearchRuntime::rabbit_assignment_for_spot(
    std::string_view spot_shor
... [truncated 7781 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content reports\\helpers\\p16-agent-28.md | Select-Object -Skip 44 -First 95"}
~~~~

Output:

~~~~
  counts/unlocked drinks, and comments still claimed B02 was open.
- **Recovered placement contract (p06 U02/U03 + agent-2/agent-39):**
  - `place_catalog_souls` runs the recovered native pipeline: guaranteed
    fixed-spot specials (`GOLD01` level 2 / phase >= 3, `SILVER01` level 1 /
    phase >= 3 at `WallMirror`) emitted first via recovered eligibility
    `0x144e2f600`, independent of the mode byte; pass 1 emits `AppearOn=Lose`
    records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0; pass 2
    emits `SoulDropCount` (3) weighted Unique draws over cooked candidate bytes
    `{8,7,3,9}` -> `PaintingLeft`, `PaintingRight`, `Gramophone`, `Armor` using
    recovered 32-bit `NativeLcg32` state from `seed_state`.
  - `spot_by_enum` size 29; mapped bytes 8/7/3/9/12/6 ->
    `PaintingLeft`/`PaintingRight`/`Gramophone`/`Armor`/`ToiletMirror`/
    `WallMirror`; bytes 0/1/27/29/33 remain unmapped and are never invented.
  - Level CDO defaults: `soul_drop_count=3`, `unique_soul_draw_rate=80`,
    candidates `{8,7,3,9}` for levels 1..5.
- **Runtime probes:** default state -> 3 assignments `PaintingRight->GREED01`,
  `PaintingLeft->PRIDE01`, `Armor->CHARITY01`; level 1 phase 3 Win ->
  `WallMirror->SILVER01` + 3 weighted draws; level 2 phase 4 Lose ->
  `WallMirror->GOLD01` + `ToiletMirror` `ICE01,ICE02,ICE03`; rich Win state (all
  Uniques acquired + special drinks `{50,60,70,80}`, seed `0x12345678`) ->
  `WallMirror->GOLD01`, `Gramophone->GREED01`, `Armor->WRATH02`,
  `PaintingLeft->WRATH03`.
- **Residual host-only items kept explicitly labelled:**
  - `build_rabbit_assignments` remains the explicit host builder (8 rabbit
    spots, `Memo*` shuffled with `NativeLcg32`); p06 U05 recovered only
    reward/memo gating, not native rabbit layout generation.
  - `draw_souls()` / `build_soul_draw_pool()` remain legacy host-only
    diagnostics; no runtime flow calls them, and `RuntimeOptions.draw_seed` is
    used only by that legacy diagnostic.
  - `search.win`/`inProgress` -> `last_result` mapping (`None` when not in
    progress and not win) is adapter behavior because the save schema has no
    `None` encoding (r18 report Unknowns).

### U02 `param3` provenance (new this slice)

Static probe `tools/rev/p16_agent28_search_provenance_probe.py` passes 81/81
checks against the original shipping exe (size 151,393,064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

- `BuildSearchAssignments 0x144e2a3f0` is called only from `0x144e2e4e0`
  (`0x144e2e762`). It saves `r8b` to `bl` (`0x144e2a405`), calls CRT `rand()`
  through IAT `0x1468f2e28` (`0x144e2a418` arg location `call [rip+0x1ac8a0a]`),
  writes the same `eax` to `[rsp+0x90]` and `[rsp+0x94]` (`0x144e2a42d`,
  `0x144e2a437`), restores `r8d = bl` (`0x144e2a426`), and calls
  `DrawSearchAssignments 0x144e2c080` (`0x144e2a43e`).
- `0x144e2e4e0` stores its `dl` argument at `[rsp+0xa8]` via `[rax+0x10]`
  (`0x144e2e4e3`), reloads it into `edi` (`0x144e2e6d8`), sets `r8b = dil`
  (`0x144e2e756`), and calls `BuildSearchAssignments` (`0x144e2e762`).
- Callers of `0x144e2e4e0`: `0x144e175b0` at `0x144e176cf` (reloads
  `edx = esi` where `esi` is saved `dl` from `0x144e175ca`), and Blueprint
  thunk `0x144d22860` at `0x144d228d2` (`cmp dword [rsp+0x38],0` at
  `0x144d228c6`, `setne dl` at `0x144d228cf`).
- Callers of `0x144e175b0`: `ByWin 0x144e16190` with `mov dl,1` at
  `0x144e164ac` and call at `0x144e164b1`; `ByLose 0x144e15ce0` with
  `xor edx,edx` at `0x144e15fcb` and call at `0x144e15fd0`.
- Resumed path: if `byte[sm+0x1f0] != 0` (guard at `0x144e17695`), `0x144e175b0`
  calls `0x144e357c0` at `0x144e176c1` (restore from save) and never reaches
  `BuildSearchAssignments`.
- `Start 0x144e200f0` callers: `ResumeFromSave 0x144e1e040` with `xor r8d,r8d`
  at `0x144e1e2e8` and call at `0x144e1e302`; Blueprint thunk `0x144d2a550`
  with `setne r8b` at `0x144d2a606` and call at `0x144d2a60a`.
- Co
... [truncated 2094 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\gameplay\\search_collection_data.inc -Pattern 'appear_on|spot_short = \"ToiletMirror\"' -Context 2,8 | Select-Object -First 6 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\"); '---' }; Write-Output '=== native spot table? ==='; git grep -n \"ToiletMirror\\|appear_on\" -- src/gameplay/search_native_placement.cpp src/gameplay/search_collection.h | Select-Object -First 30"}
~~~~

Output:

~~~~
L1135:     ip.appear_on = "";
    ip.hidden_painting_material = "";
    ip.hidden_painting_source_materials = {};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_BarPainting";
    ip.spot_id = "EBCS_SearchModeInteractPointID::BarPainting";
---
L1147:     ip.appear_on = "";
    ip.hidden_painting_material = "MI_SPECIALART_Blank";
    ip.hidden_painting_source_materials = {"MI_SPECIALART_020", "MI_Picture02"};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_BookPile";
    ip.spot_id = "EBCS_SearchModeInteractPointID::BookPile";
---
L1159:     ip.appear_on = "Win";
    ip.hidden_painting_material = "";
    ip.hidden_painting_source_materials = {};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_DoorToBar";
    ip.spot_id = "EBCS_SearchModeInteractPointID::DoorToBar";
---
L1171:     ip.appear_on = "";
    ip.hidden_painting_material = "";
    ip.hidden_painting_source_materials = {};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_DoorToToilet";
    ip.spot_id = "EBCS_SearchModeInteractPointID::DoorToToilet";
---
L1183:     ip.appear_on = "";
    ip.hidden_painting_material = "";
    ip.hidden_painting_source_materials = {};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_FamRoomDocuments";
    ip.spot_id = "EBCS_SearchModeInteractPointID::FamRoomDocuments";
---
L1195:     ip.appear_on = "";
    ip.hidden_painting_material = "";
    ip.hidden_painting_source_materials = {};
    catalog.interact_points.push_back(ip);
  }
  {
    InteractPointDef ip;
    ip.asset_name = "DA_InteractPoint_FamRoomDoorInside";
    ip.spot_id = "EBCS_SearchModeInteractPointID::FamRoomDoorInside";
---
=== native spot table? ===
src/gameplay/search_collection.h:172:  std::string_view appear_on; // "", "Win", "Lose"
src/gameplay/search_collection.h:208:  std::string_view appear_on;  // "", "Win", "Lose"
src/gameplay/search_collection.h:222:  std::string_view appear_on; // "", "Win", "Lose" (DA or actor flag)
src/gameplay/search_collection.h:684:  std::vector<std::uint8_t> appear_on;
src/gameplay/search_native_placement.cpp:130:    // cooked soul assets is Lose (Ice01..03) -> mode 1, flag 1, appear_on
src/gameplay/search_native_placement.cpp:132:    if (soul.appear_on == "Lose") {
src/gameplay/search_native_placement.cpp:138:        if (std::find(spot.appear_on.begin(), spot.appear_on.end(), byte) ==
src/gameplay/search_native_placement.cpp:139:            spot.appear_on.end()) {
src/gameplay/search_native_placement.cpp:140:          spot.appear_on.push_back(byte);
src/gameplay/search_native_placement.cpp:214:    if (!soul.appear_on.empty()) continue;

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"fam_alcohol_max\" -- src/gameplay/main_game_session.cpp src/gameplay/main_game_session.h | Select-Object -First 30; Write-Output '=== GameLevel base cost in cpp ==='; Select-String -Path src\\gameplay\\p87_agent43_fam_level_state.cpp -Pattern '0x144de6ab0|GetRoundCostBase|round_cost|base_cost|50\\]' -Context 2,5 | Select-Object -First 12 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
src/gameplay/main_game_session.cpp:722:    rc.fam_alcohol_max = ctx.fam_alcohol_max;
src/gameplay/main_game_session.cpp:739:    input.fam_alcohol_max = ctx.fam_alcohol_max;
src/gameplay/main_game_session.cpp:809:    ctx.fam_alcohol_max = fam_level::current_fam_alcohol_max(st);
src/gameplay/main_game_session.cpp:815:    ctx.level_fam_alcohol_max =
src/gameplay/main_game_session.cpp:817:            ? fam_level::get_round_data(*level, round_number).fam_alcohol_max
src/gameplay/main_game_session.cpp:968:                       " fam_alcohol_max=" + std::to_string(ctx.fam_alcohol_max) +
src/gameplay/main_game_session.cpp:1670:        state.fam_alcohol_max = ctx.fam_alcohol_max;
src/gameplay/main_game_session.cpp:1679:        ctx.fam_alcohol_max = fam_app.state.fam_alcohol_max;
src/gameplay/main_game_session.cpp:1691:                       std::to_string(ctx.fam_alcohol_max));
src/gameplay/main_game_session.h:603:    int level_fam_alcohol_max = 6; // natural round FamAlcoholMax (before Hard x1.5)
src/gameplay/main_game_session.h:634:    int fam_alcohol_max = 6;
=== GameLevel base cost in cpp ===
L30: // Native round-slot clamp from 0x144de6ab0 / 0x144de6b00:
//   ecx = count - 1; eax = requested - 1;
//   if (eax < ecx) r8 = requested; else r8 = count;
//   slot = max(r8 - 1, 0)
int native_round_slot(int count, int requested) {
  if (count <= 0) {
L120: int get_round_cost_base(const RecoveredGameLevel& level,
                        int one_based_round_index) {
  const RecoveredGameLevelRound& round =
      get_round_data(level, one_based_round_index);
  if (round.reroll_cost_base_override > 0) {
    return round.reroll_cost_base_override;
L343:     base = get_round_cost_base(*level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
  out.base_cost = base;
L348:   out.base_cost = base;

  // 0x144df0c60: count = max(argument, 0).
  const int count = reroll_count < 0 ? 0 : reroll_count;
  out.count = count;

L475:     base = get_round_cost_base(*game_level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
  out.base_cost = base;
L480:   out.base_cost = base;

  int escalation = wrap_add_i32(state.change_count, 1);
  if (escalation < 0) {
    escalation = 0;
  }
L540:       level != nullptr ? get_round_cost_base(*level, out.round_number)
                       : kLevelRerollFallback;
  out.reroll_count = reroll_count;
  out.reroll_cost_preview = preview_reroll_cost(state, reroll_count).cost;
  out.change_count = state.change_count;
  out.rule_change_cost_preview = preview_rule_change_cost(state).cost;

~~~~


## 77. ASSISTANT (seq 912, 2027-01-01T02:44:04Z)

### Reasoning

Important: p16-agent-28 report says runtime probes default state -> 3 assignments exactly PaintingRight->GREED01, PaintingLeft->PRIDE01, Armor->CHARITY01. That matches fresh saved SoulAssignments exactly! This is strong evidence fresh 3 entries are native recovered pipeline default state result. Why not ICE entries? Because fixed spots with `appear_on` require `appear_condition` level/phase eligibility; in default state ICE spots may not be eligible (e.g., required level/win count?). Let's inspect search_native_placement.cpp lines 90-180 to understand native spot build and why ToiletMirror not included in default state. Also note `p16-agent-28` report "level 2 phase 4 Lose -> GOLD01 + ICE01..03", so ICE eligibility requires game level/phase condition (unlocked later). Default state level 1 phase 0 -> only weighted 3 draws. Good.

Now validate fresh saved 3 entries equal native probe default state. Agent-28 report lines 60-64 explicitly: "Runtime probes: default state -> 3 assignments PaintingRight->GREED01, PaintingLeft->PRIDE01, Armor->CHARITY01". Fresh saved exactly that. Great.

Now let's confirm via existing native placement test/probe—the candidate build has `dg_p16_search_native_placement_tests` maybe. Let's list ctest tests matching search/native/p16/p20/save/parity. Run those and perhaps full ctest in background. Also we should run actual test binary or a probe printing default state assignments if available. Let's list `ctest --test-dir par07_a44_build -N` filtered.

Also verify old 12 list was host only pre-p16 placement (search_runtime.cpp old build_soul_assignments host). We saw diff. Could run old test or inspect old code to explain 12 entries count: old host placement produced fixed spots (WallMirror GOLD01/SILVER01, ToiletMirror ICE01..03) + weighted/pool entries. Let's check old code quickly if needed for report to state old 12 from pre-recovered host-only algorithm: WallMirror GOLD01/SILVER01, ToiletMirror ICE01..03, plus 7 unique host draws (Gramophone PRIDE03, GramophoneBox ORDER01, PaintingRight LUST03, PaintingLeft GLUTTONY02, Armor ENVY01, CounterShelf GREED04, FamWallet ENVY03). That's consistent with old "fixed spots + plain actor list + NativeLcg32 Fisher-Yates over catalog" described in p16-agent-28 before-rebind note. Good.

Need to verify line numbers: old trace line 724 save GameData, 728 load GameData, 732 summary. Fresh trace line 725 save, 729 load, 733 summary. The old vs fresh normalized diff shows old line 724/728 replaced by new 725/729; summary changed. Also line 724 in fresh is `state result->save save_profile tick2650`, 725 save record, 726 system save, 727 settings save, 728 load state? Let's check exact fresh lines 723-733 and old 722-732 to present clearly.

Need to double-check old trace lines from old run match committed golden byte-for-byte (we did). Fresh trace lines 724/728/732 1-based? Owner said P07-C trace lines 724/728/732 — probably old golden 1-based lines 724 (save), 728 (load), 732 (summary). Fresh shifted to 725, 729, 733 because of inserted line 140.

Now original reference: What does the original game save produce? We don't have original game saves with those dynamic assignments? p73 fixtures include original-capture `.sav` fixtures: `bcs_savegame_search_state.sav`, `bcs_savegame_soul_array.sav`, `bcs_savegame_default.sav`. They may show original `SoulAssignments` count / schema. Let's inspect fixtures to see if any original capture has SoulAssignments 3 or other counts, and whether p73 found 8/11 byte-identical. The fixtures might be synthetic or original captures. p73 report says 8/11 `.sav` fixtures byte-identical to original-build captures. Let's inspect p73 report and fixtures to cite original evidence. Need not overdo, but P07-C asks "against original behavior". We should report:
- Original native code evidence: `DrawSearchAssignments` 0x144e2c080 with SoulDropCount default 3, UniqueSoulDrawRate 80, candidates {8,7,3,9} (CDO constructor 0x144de6870), BuildSearchAssignments 0x144e2a3f0; recovered placement pipeline in candidate reproduces saved default state's 3 entries.
- Original save format schema: GVAS FileVersion 3 UE5 1018 engine 5.8.4, `BCS_SaveGame` class, SearchState struct with SoulAssignments ArrayProperty; p73 captured fixtures byte-identical; fresh/old GVAS both parse and roundtrip byte-exact; the only difference is array length 12->3.
- p87 fam: cooked original `analysis/gameplay/extracted/data/game_levels.json` DA_GameLevel_01 Rounds[0].FamAlcoholMax=6; native GetCurrentFamAlcoholMax 0x144df0df0; GetRoundCostBase 0x144de6ab0 base 10. So fresh `fam_alcohol_max=6` and `round_cost_base=10` match original cooked/native data; old 14 was a host hardcode in `run_full_round_scenario` removed by 168298e0. Intoxication denominator 6 follows recovered FamAlcoholMax; old 14 was host-injected.
- Original reference trace absent/blocked: docs parity gate says original reference-only? Agent-12 found p02/p49 reference-only gate=false, no save digests/tick trace. We can check docs/parity_playthrough.md for original reference status and maybe cite.

We should also check whether fresh trace's 3 assignments generated from deterministic seed_state — native LCG uses state.seed_state? `make_recovered_draw_context` sets ctx.seed_state? Let's inspect `search_runtime.cpp` make_recovered_draw_context lines 101-160 and `assignments` options to see seed. The default assignments in runtime options maybe seed 0x12345678? Fresh default result matches agent-28 probe exact assignments regardless of seed? Since weighted choices could depend on rng seed; agent-28 says default state -> those exact 3, and fresh saved exactly those. We can verify the probe is in tests (`test_p16_agent2_native_placement.cpp` or similar) and run it. Let's list tests and run key tests. Also check search_runtime.cpp around 100-160 and default seed.

Let me run:
- `ctest -N` filtered list.
- find test names containing p16 and search placement, p20, save.
- Run targeted ctest in background maybe; then full ctest if feasible.
- Inspect p73 fixtures / report lines about original-capture fixtures.
- Inspect docs/parity_playthrough.md lines pinning old values.
- Inspect analysis/parity/p20_trace_golden.json full content.
- Check p20 agent scripts expecting 559/old values (grep `559`, `5752`, `7a3a1ba2`, `8b579471`, `732` across tools/tests/docs/analysis). This gives fix scope.

Let's do these in parallel.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; ctest --test-dir par07_a44_build -N 2>&1 | Select-String -Pattern 'p16|p20|playthrough|save|persistence|search_native|parity' | Select-Object -First 80 | ForEach-Object { $_.Line.Trim() }"}
~~~~

Output:

~~~~
Test  #20: dg_save_tests
Could not find executable C:/dgps4-a44/work/par07_a44_build/bin/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_save_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_save_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_save_tests_ps4sim.exe.exe
Test  #21: dg_save_tests_ps4sim
Test  #22: dg_save_bcs_tests
Could not find executable C:/dgps4-a44/work/par07_a44_build/bin/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_save_bcs_tests_ps4sim.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_save_bcs_tests_ps4sim.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_save_bcs_tests_ps4sim.exe.exe
Test  #23: dg_save_bcs_tests_ps4sim
Could not find executable C:/dgps4-a44/work/par07_a44_build/bin/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/Release/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/Debug/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/MinSizeRel/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/RelWithDebInfo/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/Deployment/dg_p16_agent59_fam_conformance.exe.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_p16_agent59_fam_conformance.exe
C:/dgps4-a44/work/par07_a44_build/bin/Development/dg_p16_agent59_fam_conformance.exe.exe
Test  #98: gameplay.p16_agent59_fam_conformance
Could not find executable C:/dgps4-a44/work/par07_a44_build/bin/dg_software_backend_parity_tests.exe
C:/dgps4-a44/work/par07_a44_build/bin/dg_software_backend_parity_tests.exe
C:/dgps4-a44/work
... [truncated 2436 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/parity/p20_trace_golden.json',encoding='utf-8'))\nprint(json.dumps(d,indent=1)[:3200])\n\"; Write-Output '---docs parity pins---'; Select-String -Path docs\\parity_playthrough.md -Pattern '732|733|8b579471|47417b66|5752|4623|7a3a1ba2|7d65aa32|559|560|f142f4ea|be9a6e1a|stale|golden' | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" } | Select-Object -First 40"}
~~~~

Output:

~~~~
{
 "covered_screens": [
  "boot",
  "title",
  "menu",
  "bar_round",
  "search",
  "result",
  "pause",
  "settings",
  "save",
  "load"
 ],
 "cues": {
  "audio": 14,
  "event": 557,
  "input": 39,
  "save": 8,
  "ui": 32,
  "video": 2
 },
 "header_screens": [
  "boot",
  "title",
  "menu",
  "bar_round",
  "gameplay",
  "search",
  "result",
  "save",
  "load",
  "settings",
  "pause",
  "video"
 ],
 "label": "p20.full_playthrough",
 "record_counts": {
  "audio": 14,
  "event": 557,
  "header": 1,
  "input": 39,
  "save": 8,
  "score": 4,
  "state": 74,
  "summary": 1,
  "ui": 32,
  "video": 2
 },
 "records": 732,
 "required_screens": [
  "boot",
  "title",
  "menu",
  "bar_round",
  "search",
  "result",
  "pause",
  "settings",
  "save",
  "load"
 ],
 "save_load": {
  "loads": [
   {
    "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
    "size": 5752,
    "slot": "GameData"
   },
   {
    "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
    "size": 1869,
    "slot": "SystemData"
   },
   {
    "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
    "size": 464,
    "slot": "settings"
   }
  ],
  "matches": [
   {
    "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
    "size": 5752,
    "slot": "GameData"
   },
   {
    "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
    "size": 1869,
    "slot": "SystemData"
   },
   {
    "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
    "size": 464,
    "slot": "settings"
   }
  ],
  "saves": [
   {
    "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
    "size": 5752,
    "slot": "GameData"
   },
   {
    "sha256": "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
    "size": 1869,
    "slot": "SystemData"
   },
   {
    "sha256": "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
    "size": 464,
    "slot": "settings"
   }
  ]
 },
 "scenario": "p20.full_playthrough",
 "schema": "dg-p20-trace-golden-v1",
 "source": "port",
 "tick_rate": 60,
 "tool_version": "p20-trace-tool-v1",
 "trace_bytes": 99102,
 "trace_sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
}
---docs parity pins---
L25: | menu | 2550-2559 | `dg_ui` `UiFlowRuntime` + `dg::ui::WidgetCatalog::load_repo` (extracted layouts `analysis/ui/layouts`), `analysis/ui/runtime/p18_flow_bindings.json`, `dg_scoring_ui::bind_difficulty_select` | Extracted `WB_DifficultySelect` mounted through scenario `difficulty_select`; recovered difficulty preview bound (27 bindings, no missing paths); Normal card selected and confirmed. | 12 records, ticks 2550-2559 (`state` 1, `event` 1 `difficulty_selected`, `ui` 10) |
L26: | bar_round | 2570-2602 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`), recovered p86 scoring defaults | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 17 distinct EventScripts dispatched (57 `script`/`script_completed` pairs), recovered scoring hooks (no synthetic coin hook), growth transition and choice dialog, and the projected recovered audio cues (section 2). The r15 scenario hash is `f142f4eacaa64e57` (559 entries, 32 ticks, 15 visited states); `victory_coin` records `base=0 coins=0 resolved=true unresolved=` and `add_coin` records `amount=0 coin=0->0` from the recovered reward model. | 577 records, ticks 2570-2602 (`event` 502, `state` 58, `audio` 14, `score` 1, `ui` 2) |
L32: Rec
... [truncated 2548 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n -E '559|5752|7a3a1ba2|8b579471|f142f4ea|be9a6e1a|session_entries|save_profile_bytes' -- tools tests docs analysis/parity ':!analysis/parity/p20_full_playthrough.trace.jsonl' | Select-Object -First 60"}
~~~~

Output:

~~~~
analysis/parity/p20_agent21_reference_flow_evidence.json:99:      "entries": 559,
analysis/parity/p20_agent21_reference_flow_evidence.json:120:      "bar_round_steps": 559,
analysis/parity/p20_agent31_full_run_acceptance.json:35:        "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
analysis/parity/p20_agent31_full_run_acceptance.json:36:        "size": 5752,
analysis/parity/p20_agent31_full_run_acceptance.json:82:      "sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
analysis/parity/p20_agent31_full_run_acceptance.json:108:      "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8",
analysis/parity/p20_agent31_full_run_acceptance.json:109:      "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
analysis/parity/p20_agent31_full_run_acceptance.json:205:            "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
analysis/parity/p20_agent31_full_run_acceptance.json:206:            "size": 5752,
analysis/parity/p20_agent31_full_run_acceptance.json:249:        "sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8",
analysis/parity/p20_agent31_full_run_acceptance.json:268:      "trace_sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
analysis/parity/p20_agent31_full_run_acceptance.json:360:            "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7",
analysis/parity/p20_agent31_full_run_acceptance.json:361:            "size": 5752,
analysis/parity/p20_agent31_full_run_acceptance.json:404:        "sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8",
analysis/parity/p20_agent31_full_run_acceptance.json:423:      "trace_sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
analysis/parity/p20_agent35_acceptance_audit.json:216:        "sha256": "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8"
analysis/parity/p20_agent35_acceptance_audit.json:342:          "bytes": 5752,
analysis/parity/p20_agent35_acceptance_audit.json:343:          "sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7"
analysis/parity/p20_agent35_acceptance_audit.json:357:            "bytes": 5752,
analysis/parity/p20_agent35_acceptance_audit.json:443:      "detail": "reference_trace_sha=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 trace_sha=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 golden_sha=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 golden_error=None",
analysis/parity/p20_agent35_acceptance_audit.json:471:      "detail": "rc1=0 rc2=0 bytes1=99102 bytes2=99102 sha1=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 same=True",
analysis/parity/p20_agent35_acceptance_audit.json:503:      "detail": "pairs=[{'slot': 'GameData', 'saves': [{'tick': 2651, 'sha256': '7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7', 'size': 5752, 'on_disk': True, 'disk_rel': 'save_state/GameData.sav'}], 'loads': [{'tick': 2671, 'sha256': '7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7', 'size': 5752}], 'matched': True}, {'slot': 'SystemData', 'saves': [{'tick': 2652, 'sha256': 'd007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071', 'size': 1869, 'on_disk': True, 'disk_rel': 'save_state/SystemData.sav'}], 'loads': [{'tick': 2672, 'sha256': 'd007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071', 'size': 1869}], 'matched': True}, {'slot': 'settings', 'saves': [{'tick': 2653, 'sha256': 'e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83', 'size': 464, 'on_disk': True, 'disk_rel': 'save_state/GameUserSettings.ini'}], 'loads': [{'tick': 2673, 'sha256': 'e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83', 'size': 464}], 'matched': True}]",
analysis/parity/p20_agent35_acceptance_audit.json:541:        "bytes": 5752,
analysis/parity/p20_ag
... [truncated 5073 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path reports\\tasks\\p73.md -Pattern 'fixture|capture|original|byte-identical|SoulAssignments' -Context 0,1 | Select-Object -First 24 | ForEach-Object { $_.Line }; Write-Output '---fixtures---'; Get-ChildItem src\\save\\tests\\fixtures,tests\\gameplay\\save_vectors -ErrorAction SilentlyContinue | Select-Object Directory,Name,Length | Format-Table -AutoSize | Out-String -Width 200"}
~~~~

Output:

~~~~
# p73 - Host save format loader/serializer tests and fixtures
UE 5.8 shipping-binary format and live probe captures:
* 14 committed generation-checked fixtures (11 `.sav`, 3 `.ini`), 8 of the
  `.sav` byte-identical to original-build captures, 3 `.sav` + 3 `.ini`
  `tools/save/gen_bcs_fixtures.py`.
  `bInProgress=false`, `bWin=true` (default true, hence omitted in captures).
* **Original-loader tolerance (`tools_tmp/probe31.log`):** FileVersion 4
  (`UnsupportedVersion`); `p31_c_ver4.sav` proves the original tolerance and is
  `EBCS_TextSpeedType_Fast` spelling in captured INI; save path VA
* **Fixture provenance:** scanned 73 `probe_out/*.sav`: 8/11 `.sav` fixtures
  match original captures - default 35 matches, scalars 2, search_state 2,
  match 0 captures (synthetic); the 3 INI files are synthetic text (main
  fixture mirrors observed section/key layout).
  violations; added `src/save/tests/fixtures/** -text` so the CRLF INI fixture
  stays byte-identical across checkouts.
* `src/save/tests/fixtures/` (11 `.sav` + 3 `.ini`, byte-pinned)
* `tools/save/gen_bcs_fixtures.py` (stdlib-only deterministic encoder/checker;
  fixture provenance/confidence labels)
  `DG_SAVE_FIXTURE_DIR`; add `dg_save_bcs_tests` and
* `.gitattributes` - add `src/save/tests/fixtures/** -text`.
No original game binaries/media or probe captures were added to git; no files
1. Fixture generator / pinned digests:
   > python tools\save\gen_bcs_fixtures.py --check
   14 fixtures (checked), 0 failure(s)
---fixtures---

Directory                                                    Name                                 Length
---------                                                    ----                                 ------
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_default.sav               1763
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_file_version4.sav         1763
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_future_data_version.sav   1812
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_map_int_int.sav           1924
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_map_name_int.sav          1876
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_scalars.sav               2327
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_search_state.sav          2208
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_soul_array.sav            2107
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_savegame_unknown_field.sav         1804
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_system_culture.sav                 1869
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     bcs_system_default.sav                 1769
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     game_user_settings_corrupt.ini           74
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     game_user_settings_minimal.ini          124
C:\dgps4-a44\work\par07_a44_cand\src\save\tests\fixtures     game_user_settings.ini                 1386
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_default.sav               1763
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_file_version4.sav         1763
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_future_data_version.sav   1812
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_map_int_int.sav           1924
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_map_name_int.sav          1876
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_scalars.sav               2327
C:\dgps4-a44\work\par07_a44_cand\tests\gameplay\save_vectors bcs_savegame_search_state.sav          2208
C:\dgps4-a44\work\par07_
... [truncated 1464 chars]
~~~~


## 78. ASSISTANT (seq 934, 2027-01-01T02:44:17Z)

### Reasoning

The ctest list output was noisy because executable missing for many unbuilt tests. We only built a few targets, so full ctest won't pass without building all. We could build all test targets and run full ctest (agent-12 reported 198/198 on clean merge). Do we need? For our row P07-C, targeted tests suffice, but a fresh full build + ctest 198/198 would strengthen verification and verify candidate `a520f1f1` ctest. The summary says build config `-DDG_BUILD_TESTS=ON` and built 4 targets; candidate full build might take a few minutes (198 objects? earlier 212 ninja steps for 4 targets; full tests maybe a lot more). Could run full build in background while continuing. It might take 2-5 min. Worth it? Agent-12 already ran ctest 11/11 (playthrough?) on merge 2cf1f275, agent-58 198/198 on another merge. But we should have our own verification for candidate a520f1f1 P07-C; targeted tests directly related to save & playthrough (dg_playthrough_tests, dg_save_tests, dg_save_bcs_tests, dg_persistence_tests, search placement tests) are enough. Still, building all tests and running full ctest gives confidence and exact count; let's see build size. We can kick off `cmake --build par07_a44_build -j 8` in background (builds all default targets including tests), then run ctest. Let's check how many targets in build.ninja maybe ~250. Do it in background.

Before that, let's list ctest test names cleanly with `ctest -N` (only test names) and grep relevant. The earlier output included "Could not find executable" because many tests not built. `ctest -N` prints all test names. Let's fetch names matching playthrough/save/search/p16/p20. Then build all in background.

Also inspect original fixture contents: `bcs_savegame_search_state.sav` and `bcs_savegame_soul_array.sav` decode with codec to see original captured `SoulAssignments` values. Those fixtures are p73 original build captures (search_state 2 captures match, soul_array maybe synthetic? p73 says "8/11 .sav fixtures match original captures - default 35 matches, scalars 2, search_state 2, match 0 captures (synthetic)" meaning default/scalars/search_state match original captures; soul_array maybe original? Wording ambiguous: "match 0 captures (synthetic)" perhaps `map` fixtures match 0 captures (synthetic); soul_array maybe from original probe? Let's inspect manifest.json for provenance. Let's decode search_state and soul_array fixtures.

Also check p73 fixture `bcs_savegame_search_state.sav` SoulAssignments count may reflect original game state captured (e.g., 2 entries). This is original-capture evidence of native placement: likely original captured search state with `SoulAssignments` maybe 3 entries? Let's inspect.

Let's do those in parallel with starting full build.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a44\\work; cmake --build par07_a44_build -j 8 2>&1 | Select-Object -Last 15", "timeout": 900000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2cf225e6900172XCtQrxExvcgu).
PID: 7224
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\7eda83fd1349e23470b8d1fb48af058862ce22fe\sh_2cf225e6900172XCtQrxExvcgu.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; ctest --test-dir par07_a44_build -N 2>&1 | Select-String -Pattern 'Test\\s+#' | ForEach-Object { $_.Line.Trim() } | Select-String -Pattern 'p16|p20|playthrough|save|search|parity|persist|session' | Select-Object -First 80"}
~~~~

Output:

~~~~

Test  #20: dg_save_tests
Test  #21: dg_save_tests_ps4sim
Test  #22: dg_save_bcs_tests
Test  #23: dg_save_bcs_tests_ps4sim
Test  #98: gameplay.p16_agent59_fam_conformance
Test #103: software_backend_parity_host
Test #117: gameplay.search_collection
Test #118: gameplay.search_p06_vectors
Test #119: gameplay.search_p16_agent46_vectors
Test #120: gameplay.p16_agent17_search_catalog
Test #121: gameplay.p16_agent53_count_drinks_tests
Test #122: gameplay.search_p16_agent2_placement
Test #123: gameplay.p16_agent39_level_data_tests
Test #124: gameplay.p16_owner_recovered_placement_integration
Test #125: gameplay.search_runtime
Test #126: gameplay.search_p16_agent28_rebind
Test #129: gameplay.p16_agent47_scoring_facade
Test #130: gameplay.p16_agent5_scoring_conformance
Test #131: gameplay.p16_agent51_search_conformance
Test #132: gameplay.p16_agent29_search_exe_conformance
Test #133: gameplay.p16_agent53_count_drinks_conformance
Test #134: gameplay.p16_agent45_signed_number
Test #135: gameplay.p16_agent20_p89_search_trace
Test #136: gameplay.p16_agent32_fam_exe_conformance
Test #137: gameplay.session_controller
Test #138: gameplay.p16_agent12_fam_session
Test #139: gameplay.p16_agent37_fam_session
Test #143: gameplay.scoring_ui_p16_agent7_crosscheck
Test #144: gameplay.scoring_ui_p16_agent29
Test #171: dg_persistence_tests
Test #194: dg_runtime_parity_trace_python_tests
Test #196: dg_playthrough_tests
Test #197: dg_playthrough_cli
Test #198: dg_p20_edge_flows_tests


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; python -c \"\nimport sys,json\nsys.path.insert(0, r'C:\\dgps4-a44\\work\\par07_a44_cand\\tools\\gameplay')\nimport bcs_save_codec as c\nfor name in ['bcs_savegame_default.sav','bcs_savegame_search_state.sav','bcs_savegame_soul_array.sav','bcs_savegame_scalars.sav']:\n    p=r'C:\\dgps4-a44\\work\\par07_a44_cand\\src\\save\\tests\\fixtures'+'\\\\\\\\'+name\n    b=open(p,'rb').read()\n    tf=c.load_typed(b)\n    ss=tf.values.get('SearchState')\n    print('==',name,len(b))\n    if ss:\n        vals=ss.values\n        for k in ['bInProgress','bWin','RemainingSearchCount','MaxSearchCount','SoulAssignments','RabbitSpotName','bRabbitFound','RabbitAssignments']:\n            v=vals.get(k)\n            if k=='SoulAssignments': print('  SoulAssignments', [e.values for e in v] if isinstance(v,list) else v)\n            elif k=='RabbitAssignments': print('  RabbitAssignments count', len(v) if isinstance(v,list) else v)\n            else: print(' ',k,'=',v)\n    else:\n        print('  keys',list(tf.values.keys())[:10])\n\"; Write-Output '---manifest---'; python -c \"\nimport json\nm=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_cand\\tests\\gameplay\\save_vectors\\manifest.json',encoding='utf-8'))\nprint(type(m), list(m.keys())[:10] if isinstance(m,dict) else len(m))\ns=json.dumps(m,indent=1)\nprint(s[:3000])\n\""}
~~~~

Output:

~~~~
== bcs_savegame_default.sav 1763
  bInProgress = False
  bWin = True
  RemainingSearchCount = 0
  MaxSearchCount = 0
  SoulAssignments []
  RabbitSpotName = None
  bRabbitFound = False
  RabbitAssignments count 0
== bcs_savegame_search_state.sav 2208
  bInProgress = True
  bWin = True
  RemainingSearchCount = 0
  MaxSearchCount = 5
  SoulAssignments []
  RabbitSpotName = None
  bRabbitFound = False
  RabbitAssignments count 0
== bcs_savegame_soul_array.sav 2107
  bInProgress = False
  bWin = True
  RemainingSearchCount = 0
  MaxSearchCount = 0
  SoulAssignments [{'SpotName': 'None', 'SoulID': 'None'}]
  RabbitSpotName = None
  bRabbitFound = False
  RabbitAssignments count 0
== bcs_savegame_scalars.sav 2327
  bInProgress = False
  bWin = True
  RemainingSearchCount = 0
  MaxSearchCount = 0
  SoulAssignments []
  RabbitSpotName = None
  bRabbitFound = False
  RabbitAssignments count 0
---manifest---
<class 'dict'> ['task', 'agent', 'generator', 'codec', 'note', 'files']
{
 "task": "p12",
 "agent": 52,
 "generator": "tools/gameplay/gen_save_vectors.py",
 "codec": "tools/gameplay/bcs_save_codec.py",
 "note": "All 16 .sav vectors are regenerated byte-for-byte from the recovered grammar by the p12 Python codec. 8 of the 11 recovered-spec .sav vectors are byte-identical to original-build probe captures (pinned SHA-256); the 3 spec variants, the 5 p12 .sav vectors and the 4 p12 .ini vectors are synthetic. No original game binary or media is included.",
 "files": [
  {
   "name": "bcs_savegame_default.sav",
   "bytes": 1763,
   "sha256": "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2",
   "provenance": "capture-identical",
   "description": "BCS_SaveGame default (0 properties); matches original-build captures (probe_out default/bcs_savegame_default*.sav, 35 files)"
  },
  {
   "name": "bcs_savegame_file_version4.sav",
   "bytes": 1763,
   "sha256": "37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de",
   "provenance": "synthetic",
   "description": "BCS_SaveGame default body with header FileVersion=4; strict policy refuses, tolerant policy parses (matches 0 captures)"
  },
  {
   "name": "bcs_savegame_future_data_version.sav",
   "bytes": 1812,
   "sha256": "908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343",
   "provenance": "synthetic",
   "description": "BCS_SaveGame SaveDataVersion=4; generic parse OK, typed load refuses UNSUPPORTED_VERSION (matches 0 captures)"
  },
  {
   "name": "bcs_savegame_map_int_int.sav",
   "bytes": 1924,
   "sha256": "a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4",
   "provenance": "capture-identical",
   "description": "Map<Int,Int> EachRoundWinCounts [(1,10),(2,20)]; matches map3_a_map_2pairs.sav, p31_b_map_reload.sav"
  },
  {
   "name": "bcs_savegame_map_name_int.sav",
   "bytes": 1876,
   "sha256": "128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e",
   "provenance": "capture-identical",
   "description": "Map<Name,Int> AcquiredSoulCounts [(SoulABC,3)]; matches p31_a_name_int_map.sav"
  },
  {
   "name": "bcs_savegame_scalars.sav",
   "bytes": 2327,
   "sha256": "1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be",
   "provenance": "capture-identical",
   "description": "Int/Bool/Array<Int>/Enum<Difficulty>/DateTime coverage; matches original captures bcs_savegame_scalars.sav, reloaded_scalars.sav"
  },
  {
   "name": "bcs_savegame_search_state.sav",
   "bytes": 2208,
   "sha256": "f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce",
   "provenance": "capture-identical",
   "description": "Nested BCS_SearchSaveState (bInProgress/PlayerAlcohol/FamAlcohol/MaxSearchCount, default bWin omitted); matches bcs_savegame_struct.sav, bcs_savegame_name0.sav"
  },
  {
   "name": "bcs_savegame_soul_array.sav",
   "bytes": 2107,
   "sha256": "6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e",

... [truncated 85 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\np='analysis/parity/p20_agent21_reference_flow_evidence.json'\nd=json.load(open(p,encoding='utf-8'))\ns=json.dumps(d,indent=1)\nprint(s[:1800])\n\"; Write-Output '---p93/p95 trace pins---'; Select-String -Path reports\\tasks\\p95.md,reports\\tasks\\p93.md,docs\\ps4\\P93_P95_BIG_TEAM_SPLIT.md -Pattern '8b579471|47417b66|732|733|5752|4623|p20_full_playthrough' | Select-Object -First 30 | ForEach-Object { $_.Filename+':'+$_.LineNumber+': '+$_.Line.Trim().Substring(0,[Math]::Min(180,$_.Line.Trim().Length)) }"}
~~~~

Output:

~~~~
{
 "oracle_all_passed": true,
 "oracle_check_count": 63,
 "oracle_checks": {
  "audio.cs_cue_resolution": true,
  "audio.soundcue_dispatch": true,
  "audio.trace_record": true,
  "bar_round.completed": true,
  "bar_round.seed_input": true,
  "bar_round.step_events": true,
  "boot.system_save_roundtrip": true,
  "cues.coverage": true,
  "load.slot_verified": true,
  "menu.back_cue_c": true,
  "menu.back_exit_animation": true,
  "menu.back_finished": true,
  "menu.back_request_close": true,
  "menu.confirm_dialog_quit": true,
  "menu.confirm_dialog_title": true,
  "menu.confirm_dialog_ui": true,
  "menu.deferred_quit": true,
  "menu.deferred_title": true,
  "menu.quit_console_command": true,
  "menu.quit_cue_q": true,
  "menu.quit_deferred_executed": true,
  "menu.quit_request_close": true,
  "menu.quit_transition_widget": true,
  "menu.title_confirm_cancel_then_ok": true,
  "menu.title_deferred_executed": true,
  "menu.title_open_level": true,
  "result.composed": true,
  "result.drink_deck_bonus": true,
  "result.overkill_predicate": true,
  "result.score_records": true,
  "result.ui_text": true,
  "result.victory_reward": true,
  "save.slot_created": true,
  "save_load.digest_roundtrip": true,
  "save_load.load_ui": true,
  "save_load.states": true,
  "screens.final_state_title_after_load": true,
  "screens.first_state_boot": true,
  "screens.header_coverage": true,
  "screens.state_coverage": true,
  "search.bar_drink": true,
  "search.coin_scores": true,
  "search.event_log": true,
  "search.interaction_bookpile": true,
  "search.interaction_gramophone": true,
  "search.level_advance": true,
  "search.level_advance_check": true,
  "search.level_win": true,
  "search.progress": true,
  "search.rabbit_resolved": true,
  "search.soul_acquired": true,
  "search.start": t
---p93/p95 trace pins---
Select-String: 
Line |
   7 |  . e pins---'; Select-String -Path reports\tasks\p95.md,reports\tasks\p9 .
     |                ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
     | Cannot find path 'C:\dgps4-a44\work\par07_a44_cand\docs\ps4\P93_P95_BIG_TEAM_SPLIT.md' because it does not exist.

Exit code: 1
~~~~


## 79. ASSISTANT (seq 956, 2027-01-01T02:44:34Z)

### Reasoning

One shell command had wrong path for P93 file (it's in `repo/docs/ps4/` perhaps not in candidate branch? Actually candidate branch may not include docs/ps4? It was in repo main). No matter; I already read it earlier.

The p73 fixtures are mostly default/synthetic; search_state has empty SoulAssignments, soul_array placeholder {"None","None"}; so they don't directly evidence original runtime assignment count 3. The original evidence for assignment count is native exe function/pseudocode + cooked level defaults (`SoulDropCount=3`, `SoulSpotCandidates={8,7,3,9}`) recovered in p16. Good. Also we can mention original reference tick/save digest trace not available (p14 original golden gate reference-only) — agent-12 already concluded ORIGINAL_PARITY_GAP. But for this row, we can verify fresh saved 3 entries equal recovered native default state output and old 12 entries impossible under native algorithm (12 > SoulDropCount 3; includes duplicate spots and entries not produced by native draw).

Now let's inspect `p16` native placement details to cite lines:
- `search_native_placement.h` top comments lines 1-... we saw: BCS_GameLevelDataAsset draw fields exe 0x144de6870 CDO constructor; +0x58 SoulDropCount default 3; +0x5c UniqueSoulDrawRate default 80; +0x60/+0x68 SoulSpotCandidates default {8,7,3,9}; cooked levels serialize none of those fields so inherit CDO.
- `p16-agent-28.md` lines 42-66 (before/after rebind; runtime probes default state -> exact 3 assignments matching fresh).
- `search_collection.cpp` native_draw_search_assignments lines 1030+ and tests.
- `tools/rev/p16_agent28_search_provenance_probe.py`? It passes against original exe; we could run it to verify? Original exe in C:\dgps4-cache\original likely present. Running probe would show 81/81? Let's check if script exists and run it quickly against original exe. That would be real verification against original! The summary says original extracted in `C:\dgps4-cache\original`. Let's find exe path. Running probe may take little time. Also p16 agent39 CDO probe. Let's see scripts in tools/rev or analysis/gameplay. Let's check if original exe exists.

Also run candidate tests:
- `gameplay.search_p16_agent2_placement`
- `gameplay.p16_owner_recovered_placement_integration`
- `gameplay.search_p16_agent28_rebind`
- `gameplay.p16_agent39_level_data_tests`
- `gameplay.search_runtime`
- `gameplay.session_controller`
- `dg_save_tests`, `dg_save_bcs_tests`, `dg_persistence_tests`, `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_p20_edge_flows_tests`, `dg_runtime_parity_trace_python_tests`.
Some of these targets aren't built yet (full build running background). We'll wait for build completion notification while doing other analyses.

Let's check `tests/playthrough/test_playthrough.cpp` updates (pins 733?) to understand why ctest passes despite stale golden (it checks fresh run determinism, regex records>500 etc.; maybe no fixed 732). Earlier grep didn't show 733 pin in test_playthrough.cpp. Agent-12 said ctest 11/11 passes because regex updated to 733. Good.

Let's check p20_trace_tool / golden proposed by agent-12 (`reports/helpers/par06-agent-12.md` exists in candidate? Agent-12 pushed on their branch not merged; maybe accessible via git refs? Could check `git branch -r` or `origin/agent-12/help-par06`. Not necessary. Our row overlaps P06-A (agent-12) heavily; we should reference corroboration. We can read their report if branch exists on origin or via git show. Let's see `git show origin/agent-12/help-par06:reports/helpers/par06-agent-12.md` maybe. But avoid depending on unmerged branch? It's fine to cite independent corroboration as peer evidence if available. However our report should stand on own commands.

Let's inspect actual fresh run `summary.json` and `save_state` files to verify save-load roundtrip byte equality (fresh trace lines 725/729 sha same; on disk GameData.sav matches sha). Also verify the load operation actually read back the same bytes, maybe `save_load_verified` event at fresh line 732? Let's inspect fresh trace lines 720-733 (1-based) and old lines 719-732. Let's do that.

Also verify trace line numbers in 1-based vs 0-based: owner refers 724/728/732. Old golden file lines 724/728/732 1-based. Fresh line 725/729/733. Need report both clearly.

Also check golden regeneration tool: `python tools/parity/p20_trace_tool.py golden --trace fresh --label ... --out ...` maybe generate proposed golden and compute its sha256 to give owner concrete fix values. That would be nice: create proposed golden JSON in work dir (not committed) and report its hash/fields. We can run `p20_trace_tool.py --help` / `golden` subcommand. Let's check. Also update docs proposed numbers: records 733, bytes 99,258, sha 47417b66..., save/load GameData 4,623 sha 7d65aa32..., summary counters session_entries 560, session_trace_hash be9a6e1aeb039f74, body_records 731, event counts 558, cues event 558, session trace hash new. Header evidence updated automatically by dg_playthrough (yes fresh header says 560 entries + hash be9a6e1a). Event count 557 -> 558. save/load shell lines. Docs stale lines list.

Let's also verify fresh trace line 140 insert affects `seq` numbers: fresh trace line 140 has data.seq 10; old line 139? Let's see old line 139/140. The inserted event is at record 140, tick 2571, after existing event `seq` 9? All subsequent event seq +1, but normalized diff stripped seq and showed no other diffs. Good. Let's count seq max shift: old last seq? new last seq = old+1. Could cite.

Also check "SearchState.RemainingSearchCount=3 MaxSearchCount=4" old/new same; saved after `reduce_search_count` from 4 to 3? MaxSearchCount=4. All other 45 top-level fields equal and RabbitAssignments 8 equal. Good.

Let's inspect exact fresh vs old trace around save/load/verify events lines.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Write-Output '--- OLD golden lines 720-732 (1-based) ---'; $i=0; Get-Content par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl | ForEach-Object { $i++; if ($i -ge 720 -and $i -le 732) { \"${i}: $_\" } }; Write-Output '--- FRESH lines 722-733 (1-based) ---'; $i=0; Get-Content par07_a44_run1\\trace.jsonl | ForEach-Object { $i++; if ($i -ge 722 -and $i -le 733) { \"${i}: $_\" } }"}
~~~~

Output:

~~~~
--- OLD golden lines 720-732 (1-based) ---
720: {"screen":"result","tag":"bound_gauge","text":"1","tick":2632,"type":"ui","widget":"CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_CurrentLevel"}
721: {"screen":"result","tag":"bound_gauge","text":"20","tick":2632,"type":"ui","widget":"CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel"}
722: {"screen":"result","tag":"bound_choice","text":"Title Screen","tick":2632,"type":"ui","widget":"CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/TextBox_Left"}
723: {"from":"result","phase":"replace","raw":"save_profile","screen":"save","stack_depth":1,"tick":2650,"type":"state"}
724: {"action":"save","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2651,"type":"save"}
725: {"action":"save","result":"ok","sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","size":1869,"slot":"SystemData","tick":2652,"type":"save"}
726: {"action":"save","result":"ok","sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","size":464,"slot":"settings","tick":2653,"type":"save"}
727: {"from":"save","phase":"replace","raw":"load_profile","screen":"load","stack_depth":1,"tick":2670,"type":"state"}
728: {"action":"load","result":"ok","sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","size":5752,"slot":"GameData","tick":2671,"type":"save"}
729: {"action":"load","result":"ok","sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","size":1869,"slot":"SystemData","tick":2672,"type":"save"}
730: {"action":"load","result":"ok","sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","size":464,"slot":"settings","tick":2673,"type":"save"}
731: {"data":{"acquired_souls":1,"coins":50,"culture_name":"en-US","format":"GVAS+INI","game_level":1,"has_acquired_rabbit_memo":false,"player_level":1,"profile_equal":true,"save_data_version":3,"settings_equal":true,"sound_volume_master":100,"system_equal":true,"unlocked_drinks":2},"detail":"p73 recovered GVAS BCS_SaveGame (GameData.sav), BCS_SystemSaveGame (SystemData.sav) and GameUserSettings.ini save then re-read/parsed load; decoded values and file digests match","name":"save_load_verified","tick":2674,"type":"event"}
732: {"counters":{"audio_cue_bgm":5,"audio_cue_one_shot":9,"audio_cue_records":14,"audio_cue_scripts":5,"av_cue_table_sha256":"5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052","body_records":730,"boot_harness_records":108,"boot_harness_ticks":2550,"final_tick":2674,"menu_bound":27,"records":732,"result_bound":37,"result_status_rows":4,"save_profile_bytes":5752,"save_profile_sha256":"7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7","save_settings_bytes":464,"save_settings_sha256":"e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83","save_system_bytes":1869,"save_system_sha256":"d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071","script_dispatches":57,"search_coins":50,"search_events":8,"search_log_hash":"6851bd110e522968","search_log_hash_low32":240265576,"search_rabbit_coin":50,"session_entries":559,"session_score_records":1,"session_states":15,"session_ticks":32,"session_trace_hash":"f142f4eacaa64e57"},"final_screen":"load","result":"ok","tick":2674,"type":"summary"}
--- FRESH lines 722-733 (1-based) ---
722: {"screen":"result","tag":"bound_gauge","text":"20","tick":2632,"type":"ui","widget":"CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel"}
723: {"screen":"result","tag":"bound_choice","text":"Title Screen","tick":2632,"type":"ui","widget":"CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/TextBox_Left"}
724: {"from":"result","phase":"replace","raw":"save_profile","screen":"save","stack_depth":1,"tick":2650,"type":"state"}
725: {"action":"save","result":"ok","sha256":"7d65a
... [truncated 2668 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py --help 2>&1 | Select-Object -First 30; Write-Output '---golden help---'; python tools\\parity\\p20_trace_tool.py golden --help 2>&1 | Select-Object -First 40"}
~~~~

Output:

~~~~
usage: p20_trace_tool.py [-h]
                         {validate,determinism,golden,check-golden,record} ...

p20 host full-playthrough trace tool (dg-parity-trace-v1 profile)

positional arguments:
  {validate,determinism,golden,check-golden,record}
    validate            validate a p20 host playthrough trace
    determinism         compare >=2 traces byte-for-byte
    golden              write a p20 golden summary for a passing trace
    check-golden        verify a trace against a p20 golden summary
    record              run an emitter multiple times; require identical valid
                        traces

options:
  -h, --help            show this help message and exit
---golden help---
usage: p20_trace_tool.py golden [-h] --trace TRACE --out-golden OUT_GOLDEN
                                [--label LABEL] [--json] [--out OUT]
                                [--no-require-cues]

options:
  -h, --help            show this help message and exit
  --trace TRACE
  --out-golden OUT_GOLDEN
  --label LABEL
  --json
  --out OUT
  --no-require-cues

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem tools\\rev -Filter '*p16*' -ErrorAction SilentlyContinue | Select-Object Name; Get-ChildItem tools\\gameplay -Filter '*p16*' -ErrorAction SilentlyContinue | Select-Object Name; Write-Output '---orig exe---'; Get-ChildItem C:\\dgps4-cache\\original -ErrorAction SilentlyContinue | Select-Object Name,Length | Select-Object -First 10; if (Test-Path 'C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe') { Get-FileHash 'C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe' -Algorithm SHA256 | Select-Object Hash }"}
~~~~

Output:

~~~~

Name
----
p16_agent10_lp_start_probe.py
p16_agent28_search_provenance_probe.py
p16_agent29_search_probe.py
p16_agent32_fam_exe_probe.py
p16_agent39_level_data_probe.py
p16_agent45_signed_number_exe_probe.py
p16_agent47_scoring_exe_probe.py
gen_p16_agent12_fam_levels.py
p16_agent15_fam_catalog.py
p16_agent15_fam_parity.py
p16_agent20_p89_search_trace.py
p16_agent29_search_conformance.py
p16_agent4_a48_crosscheck.cpp
p16_agent4_result_ui_oracle.py
p16_agent4_static_audit.py
p16_agent46_c02_c09_vectors.py
p16_agent5_scoring_conformance.py
p16_agent51_search_conformance.py
p16_agent52_literal_audit.py
p16_agent53_count_drinks_conformance.py
p16_agent56_gap_audit.py
p16_agent57_cleanroom_audit.py
p16_agent59_fam_data_audit.py
p16_agent59_fam_edge_vectors.py
p16_agent59_fam_native_evidence.py
p16_agent59_fam_oracle.py
---orig exe---
Engine
PUKEY_GODDESS_SHOT_TRICK
.dgps4-core-ready-v1
PUKEY_GODDESS_SHOT_TRICK.exe


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p16_agent51_native_vectors.json',encoding='utf-8'))\nprint(type(d), list(d.keys())[:15] if isinstance(d,dict) else len(d))\n\" 2>&1; Write-Output '---placement tests grep default---'; git grep -n \"PaintingRight.*GREED01\\|GREED01.*PaintingRight\\|CHARITY01\" -- tests/gameplay/test_p16_agent2_native_placement.cpp tests/gameplay/test_search_runtime.cpp tests/gameplay/test_p16* reports/helpers/p16-agent-28.md | Select-Object -First 15"}
~~~~

Output:

~~~~
<class 'dict'> ['schema', 'task', 'agent', 'description', 'source', 'native_vectors', 'counts', 'rng_comparison', 'divergence_cases']
---placement tests grep default---
reports/helpers/p16-agent-28.md:60:- **Runtime probes:** default state -> 3 assignments `PaintingRight->GREED01`,
reports/helpers/p16-agent-28.md:61:  `PaintingLeft->PRIDE01`, `Armor->CHARITY01`; level 1 phase 3 Win ->
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:136:             (std::vector<std::string>{"SOULS_UNIQUE_CHARITY01"}));
tests/gameplay/test_search_runtime.cpp:209:        "SOULS_UNIQUE_GREED01", "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_CHARITY01"};
tests/gameplay/test_search_runtime.cpp:470:        DG_CHECK_EQ(armor[0], std::string("SOULS_UNIQUE_CHARITY01"));

~~~~


## 80. ASSISTANT (seq 978, 2027-01-01T02:45:18Z)

### Reasoning

Original exe path is `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK.exe`? Let's check file existence/hash. The probe scripts probably accept `--exe`. We might run `p16_agent28_search_provenance_probe.py` against original exe, and `p16_agent39_level_data_probe.py` maybe. But time/benefit: the probes may require dependencies (pefile, capstone, unicorn) maybe installed. The summary says agent-14 installed tools? We can check quickly. Running provenance probe would verify original native call sites/pins ourselves rather than trusting report. Good evidence for P07-C "against original behavior." Let's inspect probe help and run if easy. Same for p87 report evidence original exe sha. Note the original exe in cache might be a renamed file `PUKEY_GODDESS_SHOT_TRICK.exe` 151,393,064 bytes. Check hash.

Also need to verify candidate `p16_agent51_search_conformance.py` (native vectors) maybe run via pytest/script to confirm native draw conformance from original-exe-derived vectors. But ctest will include `gameplay.search_p16_agent46_vectors`, `p16_agent51_search_conformance`, etc. once built. Full build running.

Let's inspect test_search_runtime.cpp around lines 190-220 and 440-480 to see assertions matching fresh assignments; that test presumably runs in ctest `gameplay.search_runtime`. Good.

Also let's check original probe execution and exe hash. And run p20 golden generation proposed now. Also check stale golden exact mismatch with p20_trace_tool check-golden (already captured). Need agent47 exact output (we have truncated last lines? earlier output: checks passed 77/79, FAIL session.entries expected 559 got 560, FAIL session.trace_hash expected ...; need full error for report maybe rerun and capture). Also run agent9 check? Later.

Let's run in parallel:
1. Original exe hash + p16_agent28 probe help/run.
2. p20_trace_tool golden on fresh trace to work file; compute sha256, print content; then check-golden against fresh (should pass) and compare against committed golden values.
3. p20_agent47_scoring_flow_audit full output.
4. test_search_runtime relevant assertions.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem 'C:\\dgps4-cache\\original' -Recurse -Filter '*Shipping.exe' -ErrorAction SilentlyContinue | Select-Object FullName,Length; Get-ChildItem 'C:\\dgps4-cache\\original' -File | Select-Object FullName,Length; cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\rev\\p16_agent28_search_provenance_probe.py --help 2>&1 | Select-Object -First 30"}
~~~~

Output:

~~~~

FullName                                                                                                       Length
--------                                                                                                       ------
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe 151393064
C:\dgps4-cache\original\.dgps4-core-ready-v1                                                                       88
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK.exe                                                           736048
usage: p16_agent28_search_provenance_probe.py [-h] [--exe EXE] [--emit PATH]
                                              [--check] [--expect-json PATH]
                                              [--quiet] [--disasm] [--json]

Static native-exe provenance probe for p16 agent-28 (search U02).

options:
  -h, --help          show this help message and exit
  --exe EXE
  --emit PATH         write deterministic probe JSON
  --check             return nonzero if any check fails
  --expect-json PATH  compare generated JSON with saved file
  --quiet             suppress success summary
  --disasm            include optional capstone disassembly info
  --json              print full JSON


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py golden --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl --out-golden C:\\dgps4-a44\\work\\par07_a44_proposed_golden.json --label p20.full_playthrough 2>&1; Write-Output \"golden_rc=$LASTEXITCODE\"; Get-FileHash C:\\dgps4-a44\\work\\par07_a44_proposed_golden.json -Algorithm SHA256 | Select-Object Hash; python tools\\parity\\p20_trace_tool.py check-golden --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl --golden C:\\dgps4-a44\\work\\par07_a44_proposed_golden.json 2>&1; Write-Output \"check_rc=$LASTEXITCODE\"; python -c \"\nimport json\nold=json.load(open('analysis/parity/p20_trace_golden.json',encoding='utf-8'))\nnew=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_proposed_golden.json',encoding='utf-8'))\nfor k in sorted(set(old)|set(new)):\n    if old.get(k)!=new.get(k):\n        if k in ('record_counts','cues','save_load'):\n            if k=='save_load':\n                print(k,'GameData old',old[k]['saves'][0],'new',new[k]['saves'][0])\n            else:\n                print(k,'diff keys',{kk:(old[k][kk],new[k][kk]) for kk in set(old[k])|set(new[k]) if old[k].get(kk)!=new[k].get(kk)})\n        else: print(k,old.get(k),'->',new.get(k))\n\""}
~~~~

Output:

~~~~
GOLDEN label=p20.full_playthrough sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258 records=733 path=par07_a44_proposed_golden.json
golden_rc=0

PASS golden=p20.full_playthrough trace_sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258 records=733
Hash
----
75341AFA11140AFF0DFFC0BC440C5B224604E93A5A7F62E469166DCC226D1574
check_rc=0
cues diff keys {'event': (557, 558)}
record_counts diff keys {'event': (557, 558)}
records 732 -> 733
save_load GameData old {'sha256': '7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7', 'size': 5752, 'slot': 'GameData'} new {'sha256': '7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851', 'size': 4623, 'slot': 'GameData'}
trace_bytes 99102 -> 99258
trace_sha256 8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 -> 47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_agent47_scoring_flow_audit.py --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl 2>&1 | Select-Object -Last 12; Write-Output \"agent47_rc=$LASTEXITCODE\""}
~~~~

Output:

~~~~
p20-agent47-scoring-flow-v1: trace=C:\dgps4-a44\work\par07_a44_run1\trace.jsonl bytes=99258 sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 records=733
checks passed: 77/79
FAIL session.entries: expected 559, got 560
FAIL session.trace_hash: expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'
RESULT: FAIL (2 failing checks)
agent47_rc=1

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tests\\gameplay\\test_search_runtime.cpp | Select-Object -Skip 180 -First 40; Write-Output '---around 450---'; Get-Content tests\\gameplay\\test_search_runtime.cpp | Select-Object -Skip 430 -First 50"}
~~~~

Output:

~~~~
        return (path / child).generic_string();
    }
};

// ---------------------------------------------------------------------------
// Deterministic assignment policy and validation
// ---------------------------------------------------------------------------

DG_TEST(assignment_policy_builders_are_deterministic) {
    const search::Catalog& catalog = search::default_catalog();

    // Recovered placement (p06 U02/U03; B02 resolved by agent-2/39): default
    // state level 1 / phase 0 / idle None (normal Win pool) with the default
    // replay seed low32(0x5245475231380001) = 0x31380001 draws 3 weighted
    // Unique souls across the cooked level candidate bytes {8,7,3,9}.
    const search::SearchState default_state = search::make_initial_state(catalog);
    const auto souls_default = sr::build_soul_assignments(catalog, default_state);
    DG_CHECK_EQ(souls_default.size(), static_cast<std::size_t>(3));
    DG_CHECK(sr::validate_soul_assignments(catalog, souls_default).empty());
    const auto souls_again =
        sr::build_soul_assignments(catalog, default_state, default_policy());
    DG_CHECK(souls_default.size() == souls_again.size());
    for (std::size_t i = 0; i < souls_default.size() && i < souls_again.size(); ++i) {
        DG_CHECK_EQ(souls_default[i].spot_id, souls_again[i].spot_id);
        DG_CHECK_EQ(souls_default[i].soul_id, souls_again[i].soul_id);
    }
    const char* expected_default_spots[3] = {"PaintingRight", "PaintingLeft", "Armor"};
    const char* expected_default_souls[3] = {
        "SOULS_UNIQUE_GREED01", "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_CHARITY01"};
    for (std::size_t i = 0; i < souls_default.size() && i < 3; ++i) {
        DG_CHECK_EQ(souls_default[i].spot_id, std::string(expected_default_spots[i]));
        DG_CHECK_EQ(souls_default[i].soul_id, std::string(expected_default_souls[i]));
    }

    // Context mapping: seed low32, level/phase, recovered enum map + cooked
    // CDO level defaults.
    const sp::CatalogDrawContext ctx =
        sr::make_recovered_draw_context(catalog, default_state, default_policy());
    DG_CHECK_EQ(ctx.level, 1);
    DG_CHECK_EQ(ctx.phase, 0);
---around 450---
    DG_CHECK_EQ(report.invalid_rabbit_spot_name, 0);
    DG_CHECK_EQ(report.dropped_soul_assignments, 0);
    DG_CHECK_EQ(report.dropped_rabbit_assignments, 0);
    DG_CHECK_EQ(report.owned_key_items_merged_into_ever, 0);
    DG_CHECK_EQ(report.warnings.size(), static_cast<std::size_t>(1));

    const search::SearchState& state = runtime.state();
    DG_CHECK_EQ(state.game_level, 1);
    DG_CHECK_EQ(state.current_round_index, 0);
    DG_CHECK_EQ(state.level_win_count, 0);
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(state.last_result == search::SearchResult::None);
    DG_CHECK(!state.is_won);
    DG_CHECK(!state.lose_search);
    DG_CHECK(state.unlocked_drinks == std::vector<int>({10, 20}));
    DG_CHECK(!state.fam_in_room);
    DG_CHECK(state.endings_achieved.empty());

    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(runtime.rabbit_assignments().size(), static_cast<std::size_t>(8));
    // Default state (level 1 / phase 0 / None -> normal Win pool) recovers the
    // 3-soul weighted Unique draw; no Gold/Silver fixed spawn is eligible.
    DG_CHECK(runtime.assigned_souls_at("WallMirror").empty());
    DG_CHECK(runtime.assigned_souls_at("ToiletMirror").empty());
    const auto painting_right = runtime.assigned_souls_at("PaintingRight");
    const auto painting_left = runtime.assigned_souls_at("PaintingLeft");
    const auto armor = runtime.assigned_souls_at("Armor");
    DG_CHECK_EQ(painting_right.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(painting_left.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(armor.size(), static_cast<std::size_t>(1));
    if (painting_right.size() == 1) {
 
... [truncated 722 chars]
~~~~


## 81. ASSISTANT (seq 1000, 2027-01-01T02:45:59Z)

### Reasoning

Excellent! p16 agent28 provenance probe and agent39 CDO level probe exist. Let's run them against original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` with `--check --quiet` maybe. Also `p16_agent39_level_data_probe.py --help`. And maybe check `p87` probe? There might be `p87...` tools; let's list tools/rev/*p87* or tools/rev/*level*. p87 report mentions native evidence. Also run p73 fixture generator check (fast) and maybe bcs_save_codec roundtrip on fresh GameData. We already ran validate; `roundtrip` could confirm byte-exact parse/serialize. Let's run `bcs_save_codec.py roundtrip fresh GameData` to cite.

Also verify old and fresh GVAS roundtrip exact (our mutation script already did byte-exact reencode both directions). Good.

Let's run original probes (may need pefile/capstone installed; likely yes from prior work). Check hash of original exe matches pinned 9c657b78. Let's run them.

Also wait for full build notification; not yet arrived. Continue.

Let's inspect `tools/parity/p20_agent9_host_integration_check.py` maybe can run after build completes to show host integration check on fresh candidate. It requires `dg_boot_harness_cli.exe` which full build will produce. Agent-12 already said agent9 check PASS 10/10, agent35 fails only reference trace; agent47 fails. We could run agent9 after build. Also maybe run agent35 acceptance audit? It needs `--binary` and might fail due golden pins except trace; not necessary. But check `tools/qa/p20_agent31_acceptance.py` maybe pins old values and fails; could enumerate what needs refreshing. Let's inspect scripts to list stale pins:
- `analysis/parity/p20_agent21_reference_flow_evidence.json`
- `analysis/parity/p20_agent31_full_run_acceptance.json`
- `analysis/parity/p20_agent35_acceptance_audit.json` etc. These are committed evidence artifacts produced by tools; refreshing? The fix scope maybe regenerate golden trace + golden JSON + docs/evidence. We should report scope based on actual grep: docs/parity_playthrough.md, analysis/parity/p20_trace_golden.json, p20_full_playthrough.trace.jsonl, `analysis/parity/p20_agent21_reference_flow_evidence.json` (entries 559), `p20_agent31_full_run_acceptance.json` (hashes), `p20_agent35_acceptance_audit.json`, `p20_agent47_p86_scoring_flow_evidence.json` (559 entries / trace_hash 9b591e95711a7b4e? Wait agent47 expects 9b591e95711a7b4e but fresh session_trace_hash is be9a6e1aeb039f74; why expected 9b591e95? Hmm old summary says session_trace_hash f142f4ea, but agent47's expected session.trace_hash is 9b591e95711a7b4e. Maybe agent47 expects FNV of current session events? Wait old golden summary had f142f4ea and agent47 accepted it? Let's check. Agent-12 report says "agent47 fails entries 559->560"; our run shows 2 fails: entries and trace_hash expected 9b591e95 got be9a6e1a. Why expected 9b591e95? Maybe agent47 computes hash differently or expected hash of 559-entry r15 trace excluding something? Hmm p20 full trace summary session_trace_hash = round.trace_hash = be9a6e1a for fresh; old summary f142f4ea. Agent47's hardcoded expected 9b591e95 didn't match old either? But docs said agent47 79/79 pass on old trace? Wait docs line 266 says `--session-trace-hash f142f4eacaa64e57`: 79/79 checks PASS on merged trace. Maybe agent47 default expected hash updates via argument; default script hardcodes 9b591e95? Let's inspect `tools/parity/p20_agent47_scoring_flow_audit.py` for default expected. Maybe p16 scenario test trace hash 9b591e95 from run_full_round_scenario (different from p20 trace's round hash? Wait summary old says f142f4ea; test_search fixture maybe another hash). Let's check script lines with 9b591e95, 559, session.trace_hash. Also note agent47 check count 79 vs doc 79. Need accurate fix scope: update agent47 expected entries 560 and expected session trace hash maybe be9a6e1a? Let's inspect.

Also `p20_agent21_reference_flow_evidence` etc. Maybe those are committed historical evidence outputs; fix should regenerate or note. We only need report proposed fix scope; owner/integrator will handle.

Let's inspect agent47 script and p20_trace_tool golden docs.

Also inspect `docs/parity_playthrough.md` sections lines 20-60, 135-180, 200-290, 300+ to list exact stale references. We already have grep lines. Good enough.

Let's run original probes & roundtrip & agent47 grep.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; $exe='C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'; Get-FileHash $exe -Algorithm SHA256 | Select-Object Hash; python tools\\rev\\p16_agent28_search_provenance_probe.py --exe $exe --check --quiet 2>&1 | Select-Object -Last 12; Write-Output \"probe28_rc=$LASTEXITCODE\"; python tools\\rev\\p16_agent39_level_data_probe.py --help 2>&1 | Select-Object -First 25", "timeout": 180000}
~~~~

Output:

~~~~

Hash
----
9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082
  File "C:\dgps4-a44\work\par07_a44_cand\tools\rev\p16_agent28_search_provenance_probe.py", line 610, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\dgps4-a44\work\par07_a44_cand\tools\rev\p16_agent28_search_provenance_probe.py", line 585, in main
    doc = build_report(pe, raw, disasm=args.disasm)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\dgps4-a44\work\par07_a44_cand\tools\rev\p16_agent28_search_provenance_probe.py", line 476, in build_report
    cfg = analyze_r15_must_zero(pe)
          ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\dgps4-a44\work\par07_a44_cand\tools\rev\p16_agent28_search_provenance_probe.py", line 279, in analyze_r15_must_zero
    raise RuntimeError("capstone is required for the CFG must-zero check") from exc
RuntimeError: capstone is required for the CFG must-zero check
probe28_rc=1
usage: p16_agent39_level_data_probe.py [-h] [--exe EXE]
                                       [--repo-root REPO_ROOT] [--out OUT]
                                       [--check] [--quiet]

p16 agent-39 static probe: BCS_GameLevelDataAsset draw fields + interact enum.
Reads the original shipping executable (never committed), validates its
size/SHA-256, checks exact instruction byte anchors for the recovered CDO
constructor 0x144de6870, GetLevelData 0x144e0aec0, DrawSearchAssignments
0x144e2c080 and the EBCS_SearchModeInteractPointID descriptor/enum array, then
joins the exe enum table with the cooked repo catalogs (game_levels.json and
search_mode.json) to emit deterministic evidence JSON. Exit codes: 0 pass, 1
check failed, 2 exe/repo input missing. Python 3 stdlib only (no
pefile/capstone needed).

options:
  -h, --help            show this help message and exit
  --exe EXE
  --repo-root REPO_ROOT
  --out OUT             output path (default <repo>/analysis\gameplay\p16_agen
                        t39_level_data_evidence.json)
  --check               compare generated report with existing --out instead
                        of writing it
  --quiet


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\gameplay\\bcs_save_codec.py roundtrip C:\\dgps4-a44\\work\\par07_a44_run1\\save_state\\GameData.sav 2>&1; Write-Output \"roundtrip_fresh_rc=$LASTEXITCODE\"; python tools\\gameplay\\bcs_save_codec.py roundtrip C:\\dgps4-a44\\work\\par07_a44_old_run\\save_state\\GameData.sav 2>&1; Write-Output \"roundtrip_old_rc=$LASTEXITCODE\"; python tools\\save\\gen_bcs_fixtures.py --check 2>&1 | Select-Object -Last 4; Write-Output \"fixtures_rc=$LASTEXITCODE\""}
~~~~

Output:

~~~~
ROUNDTRIP_OK C:\dgps4-a44\work\par07_a44_run1\save_state\GameData.sav generic size=4623 sha256=7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851
TYPED_ROUNDTRIP_OK C:\dgps4-a44\work\par07_a44_run1\save_state\GameData.sav class=/Script/Bacchus.BCS_SaveGame unknown=0
roundtrip_fresh_rc=0
ROUNDTRIP_OK C:\dgps4-a44\work\par07_a44_old_run\save_state\GameData.sav generic size=5752 sha256=7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7
TYPED_ROUNDTRIP_OK C:\dgps4-a44\work\par07_a44_old_run\save_state\GameData.sav class=/Script/Bacchus.BCS_SaveGame unknown=0
roundtrip_old_rc=0
OK    game_user_settings_corrupt.ini 74 9c9de21b4dd66985a76e4c565ec0fdaea0537e6e481178872f7131c5971fc589 (on disk 74 9c9de21b4dd66985)
OK    game_user_settings_minimal.ini 124 50c6bc8858d50e3455236231c97ebb25b7da5a9710467f5cebd9685d49ec5b85 (on disk 124 50c6bc8858d50e34)

14 fixtures (checked), 0 failure(s)
fixtures_rc=0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path tools\\parity\\p20_agent47_scoring_flow_audit.py -Pattern '9b591e95|559|560|session\\.entries|session\\.trace_hash|expected' -Context 1,2 | Select-Object -First 20 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\"; ($_.Context.PostContext -join \"`n\") }; Write-Output '---agent9/35/31 hardcoded pins---'; git grep -n -E '8b579471|7a3a1ba2|5752|559|session_trace_hash|f142f4ea' -- tools/parity tools/qa | Select-Object -First 40"}
~~~~

Output:

~~~~
L11: p86 recovered pins (559 entries, 32 ticks, trace hash 9b591e95711a7b4e,
  seed 12345 => 547 entries / 2107e5fbaadcf063). On the merged agent-44/p20
  branch (which also carries the p15/p71 session updates + recovered U01
L14: classification) the r15 golden is 559 entries / 32 ticks with trace hash
  f142f4eacaa64e57 (seed 12345 => 559 / 9e84f08d4bc2958c); pass
  ``--session-trace-hash f142f4eacaa64e57`` for that merged baseline.
L15: f142f4eacaa64e57 (seed 12345 => 559 / 9e84f08d4bc2958c); pass
  ``--session-trace-hash f142f4eacaa64e57`` for that merged baseline.
* BustBartender victory coin reward: p86 removed the synthetic
L55: #  * tests/gameplay/test_main_game_session_scenario.cpp (559 entries, 32 ticks,
#    trace_hash 9b591e95711a7b4e; seed 12345 -> 547 / 2107e5fbaadcf063)
P86_SESSION_TRACE_HASH = "9b591e95711a7b4e"
L56: #    trace_hash 9b591e95711a7b4e; seed 12345 -> 547 / 2107e5fbaadcf063)
P86_SESSION_TRACE_HASH = "9b591e95711a7b4e"
P86_SESSION_ENTRIES = 559
L57: P86_SESSION_TRACE_HASH = "9b591e95711a7b4e"
P86_SESSION_ENTRIES = 559
P86_SESSION_TICKS = 32
L58: P86_SESSION_ENTRIES = 559
P86_SESSION_TICKS = 32
P86_SEED12345_HASH = "2107e5fbaadcf063"
L191: def eq(self, check_id: str, actual, expected, what: str = "") -> bool:
        ok = actual == expected
        label = (what + ": ") if what else ""
L192: ok = actual == expected
        label = (what + ": ") if what else ""
        return self.check(check_id, ok, f"{label}expected {expected!r}, got {actual!r}")
L194: return self.check(check_id, ok, f"{label}expected {expected!r}, got {actual!r}")

    def contains(self, check_id: str, haystack: str, needle: str,
L201: f"{label}expected {needle!r} in {haystack!r}")


L209: f"expected header + body + summary, got {len(records)} records")
        return _result(checks)

L241: for key, expected in DIFFICULTY_SELECTED.items():
            checks.eq(f"difficulty.{key}", data.get(key), expected)
        checks.check("difficulty.bound",
L242: checks.eq(f"difficulty.{key}", data.get(key), expected)
        checks.check("difficulty.bound",
                     isinstance(data.get("bound"), int) and data.get("bound", 0) > 0,
L256: for tag, expected in MENU_VALUES.items():
        checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)
    for tag, expected in MENU_LABELS.items():
L257: checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)
    for tag, expected in MENU_LABELS.items():
        checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)
L258: for tag, expected in MENU_LABELS.items():
        checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)

L259: checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)

    # ---- Session golden / round category -------------------------------
L262: checks.eq("session.entries", counters.get("session_entries"),
              P86_SESSION_ENTRIES)
    checks.eq("session.ticks", counters.get("session_ticks"), P86_SESSION_TICKS)
L265: checks.eq("session.trace_hash", counters.get("session_trace_hash"),
              session_trace_hash)

---agent9/35/31 hardcoded pins---
tools/parity/goldens/manifest.json:232:      "sha256": "60bb523174c559758b5c69fe06edbdc1ee864727cd3fa0d81c4f43cb14d654d7",
tools/parity/goldens/originals/p02/p02.full_flow.jsonl:28:{"data":{"button":"left","screen_x":823,"screen_y":472,"wait_ms":3000,"x":815,"y":441},"name":"capture.mouse","tick":559957,"type":"event"}
tools/parity/goldens/originals/p02/p02.full_flow.jsonl:71:{"data":{"button":"left","screen_x":863,"screen_y":296,"wait_ms":1500,"x":855,"y":265},"name":"capture.mouse","tick":1157529,"type":"event"}
tools/parity/goldens/originals/p49/p49.late_flow.jsonl:75:{"height":540,"id":"r2_t4_grab2","path":"analysis/rev/captures/p49/late_flow/shots/068_r2_t4_grab2.png.b64","screen":"bar_round","sha256":"ca3bda338b2cbe0894de4cbc3013ae9a21f24de5a59774ad44e6bdf6b064996f","tick":2559132,"type":"screenshot","width":960}
tools/parity/goldens/replays/synthetic.search.replay.json:162:     
... [truncated 2658 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-ChildItem tools\\rev,tools\\gameplay -Filter '*p87*' -ErrorAction SilentlyContinue | Select-Object Directory,Name; git grep -l '0x144df0df0\\|0x144de6ab0' -- tools | Select-Object -First 10; Write-Output '---p16 level data probe in ctest?---'; Select-String -Path tests\\gameplay\\CMakeLists.txt -Pattern 'p16_agent39|native_placement|p16_agent2|search_runtime' | Select-Object -First 10 | ForEach-Object { $_.Line.Trim() }"}
~~~~

Output:

~~~~

Directory                                       Name
---------                                       ----
C:\dgps4-a44\work\par07_a44_cand\tools\rev      p87_agent11_level_cost_probe.py
C:\dgps4-a44\work\par07_a44_cand\tools\rev      p87_agent39_level_cost_native.py
C:\dgps4-a44\work\par07_a44_cand\tools\rev      p87_agent57_level_cost_native.py
C:\dgps4-a44\work\par07_a44_cand\tools\gameplay p87_agent1_state_contract_verify.py
C:\dgps4-a44\work\par07_a44_cand\tools\gameplay p87_agent41_verify.py
C:\dgps4-a44\work\par07_a44_cand\tools\gameplay p87_agent43_level_state_vectors.py
C:\dgps4-a44\work\par07_a44_cand\tools\gameplay p87_fam_level_conformance.py
tools/gameplay/fam_recovery_probe.py
tools/gameplay/fam_runtime_model.py
tools/gameplay/p16_agent59_fam_data_audit.py
tools/gameplay/p16_agent59_fam_edge_vectors.py
tools/gameplay/p16_agent59_fam_native_evidence.py
tools/gameplay/p16_agent59_fam_oracle.py
tools/gameplay/p87_agent1_state_contract_verify.py
tools/gameplay/p87_agent43_level_state_vectors.py
tools/gameplay/p87_fam_level_conformance.py
tools/rev/p16_agent32_fam_exe_probe.py
---p16 level data probe in ctest?---
if(TARGET dg_search_runtime)
add_executable(dg_search_runtime_tests test_search_runtime.cpp)
target_include_directories(dg_search_runtime_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_search_runtime_tests PRIVATE dg_search_runtime dg_save dg_warnings)
target_link_libraries(dg_search_runtime_tests PRIVATE dg_persistence)
target_compile_definitions(dg_search_runtime_tests PRIVATE DG_R18_HAVE_PERSISTENCE=1)
add_executable(dg_p16_agent29_search_exe_conformance
p16_agent29_search_exe_conformance.cpp)
target_include_directories(dg_p16_agent29_search_exe_conformance PRIVATE
target_link_libraries(dg_p16_agent29_search_exe_conformance PRIVATE


~~~~


## 82. ASSISTANT (seq 1022, 2027-01-01T02:46:50Z)

### Reasoning

Capstone not installed in this Python environment? Earlier agent-28 had it maybe in another env; we can pip install capstone? Agent has permission to install tools. Quick `pip install capstone` likely works offline? Maybe internet available. But p16_agent39 probe is stdlib only — run that directly against original exe and check. That verifies CDO constructor 0x144de6870 default draw fields. Let's run it. Also maybe p87_agent39_level_cost_native.py (native probe) could verify GetRoundCostBase & GetCurrentFamAlcoholMax from original exe, but may need unicorn/capstone. Let's check help. And p16 agent28 probe with capstone pip install maybe quick; let's try `python -m pip install capstone` (if network works). But maybe environment has capstone in another python (e.g., C:\Python312)? Check `pip show capstone`. Let's inspect `py -0p` maybe multiple. We don't need to sink much time; p16_agent39 probe suffices for CDO draw fields. For p87, we can run p87_agent39_level_cost_native.py if dependencies available or rely on report + cooked data. Let's try running p16_agent39 probe --check and p87 probe help in parallel. Also check `python -m pip show capstone` and try install if quick.

Also, important: check ctest build status? Not notified yet, so continue. We'll wait for notification rather than poll.

Let's inspect p87_agent39_level_cost_native.py help and p87_agent43 vector verify script. Maybe `tools/gameplay/p87_agent43_level_state_vectors.py --check` runs pure Python verification of 720 vectors; ctest includes p87 tests anyway. We can run later after build.

Let's run p16_agent39 probe against original exe. Note `--repo-root` should be candidate repo root, `--check` compares to existing `analysis/gameplay/p16_agent39_level_data_evidence.json`. But if candidate evidence generated with same original exe, should PASS. Run.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; $exe='C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'; python tools\\rev\\p16_agent39_level_data_probe.py --exe $exe --repo-root . --check --quiet 2>&1 | Select-Object -Last 15; Write-Output \"probe39_rc=$LASTEXITCODE\"; Get-ChildItem analysis\\gameplay -Filter '*p16_agent39*' | Select-Object Name,Length; python -c \"\nimport json\np=r'analysis/gameplay/p16_agent39_level_data_evidence.json'\nd=json.load(open(p,encoding='utf-8'))\nprint(list(d.keys()))\ns=json.dumps(d)\nfor key in ['SoulDropCount','UniqueSoulDrawRate','SoulSpotCandidates','draw_fields','0x144de6870']:\n    i=s.find(key)\n    if i>=0: print(key,'::',s[max(0,i-80):i+280])\n\"", "timeout": 120000}
~~~~

Output:

~~~~
probe39_rc=0

['schema', 'task', 'agent', 'generator', 'source_of_truth', 'exe', 'checks', 'counts', 'recovered_level_data', 'cdo_constructor', 'reflection_properties', 'draw_field_reads', 'enum_table', 'cooked_levels', 'spot_mapping', 'limitations']
SoulDropCount :: ultiplier'); offset_qword@0x1478efdf0=0x540001 -> +0x54"}, {"name": "reflection_SoulDropCount", "ok": true, "detail": "name_ptr@0x1478efdf8->0x1478f0c58('SoulDropCount'); offset_qword@0x1478efe28=0x580001 -> +0x58"}, {"name": "reflection_UniqueSoulDrawRate", "ok": true, "detail": "name_ptr@0x1478efe50->0x1478f0c68('UniqueSoulDrawRate'); offset_qword@0x1478ef
UniqueSoulDrawRate :: DropCount'); offset_qword@0x1478efe28=0x580001 -> +0x58"}, {"name": "reflection_UniqueSoulDrawRate", "ok": true, "detail": "name_ptr@0x1478efe50->0x1478f0c68('UniqueSoulDrawRate'); offset_qword@0x1478efe80=0x5c0001 -> +0x5c"}, {"name": "reflection_SoulSpotCandidates", "ok": true, "detail": "name_ptr@0x1478eff78->0x1478f0c80('SoulSpotCandidates'); offset_qwor
SoulSpotCandidates :: lDrawRate'); offset_qword@0x1478efe80=0x5c0001 -> +0x5c"}, {"name": "reflection_SoulSpotCandidates", "ok": true, "detail": "name_ptr@0x1478eff78->0x1478f0c80('SoulSpotCandidates'); offset_qword@0x1478effa8=0x600001 -> +0x60"}, {"name": "cdo_ctor_extent_hash", "ok": true, "detail": "0x144de6870..0x144de6ab0 size=0x240 sha256=656a7c44aa4f66874383a7be18c6f2937c
draw_fields :: me='DA_GameLevel_01' class='BCS_GameLevelDataAsset'"}, {"name": "cooked_level_1_draw_fields_omitted", "ok": true, "detail": "present=[] missing=['SoulDropCount', 'UniqueSoulDrawRate', 'SoulSpotCandidates']"}, {"name": "cooked_level_1_level_index", "ok": true, "detail": "serialized=False effective=1"}, {"name": "cooked_level_2_identity", "ok": true, "detail":
0x144de6870 :: a8=0x600001 -> +0x60"}, {"name": "cdo_ctor_extent_hash", "ok": true, "detail": "0x144de6870..0x144de6ab0 size=0x240 sha256=656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce"}, {"name": "cdo_ctor_entry", "va": "0x144de6870", "expected_hex": "48895c241048896c2418488974242057415641574883ec40", "actual_hex": "48895c241048896c2418488974242057415641
Name                                 Length
----                                 ------
p16_agent39_level_data_evidence.json  62061


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\rev\\p87_agent39_level_cost_native.py --help 2>&1 | Select-Object -First 30; Write-Output '---pip capstone---'; python -m pip show capstone 2>&1 | Select-Object -First 5; Write-Output '---pythons---'; Get-Command python,python3,py -ErrorAction SilentlyContinue | Select-Object Name,Source"}
~~~~

Output:

~~~~
missing dependency: No module named 'pefile'
install with: python -m pip install unicorn==2.1.4 pefile==2024.8.26
---pip capstone---
WARNING: Package(s) not found: capstone
---pythons---

Name        Source
----        ------
python.exe  C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe
python3.exe C:\hostedtoolcache\windows\Python\3.12.10\x64\python3.exe
py.exe      C:\Windows\py.exe


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tools\\rev\\p87_agent39_level_cost_native.py -TotalCount 80"}
~~~~

Output:

~~~~
#!/usr/bin/env python3
"""p87 agent-39: native Unicorn real-body verification of FAM level/round/cost code.

Task p87 (helper slice agent-39, owner agent-50): independent native execution
of the recovered level/round/cost functions in the original Windows shipping
executable, producing deterministic vectors checked against a separate Python
oracle.  No game file is committed; the executable is pinned by SHA-256.

Real x86-64 function bodies executed with Unicorn (not re-implemented):

  0x144de6ab0  GetRoundCostBase
  0x144de6b00  GetRoundData
  0x144df0f90  GetRerollBaseCost
  0x144df0c30  GetRerollCost
  0x144df0df0  GetCurrentFamAlcoholMax
  0x144df1400  GetFamRuleChangeCost

Supporting real bodies also executed: CostScaler 0x144decd20,
FreeRerollAccessor 0x144e2da80, GetCurrentGameLevel 0x144e0a880,
GetCurrentFamTableLevel 0x144e0add0, GetActiveDifficultyModifiers
0x144e0ab30, ShippingDemoFlag 0x144480680, ResolveGameLevelByIndex
0x144e0aec0, SingleRuleCostLookup 0x144df0840, ComboRuleCostLookup 0x144df0940.

Only engine/CRT boundaries are hooked (address-scoped Python callbacks; the
original first byte at each hook VA is replaced with `ret` inside Unicorn
memory only, never on disk).  Hook contract per call-site disassembly:
  * CRT `_finite` (IAT 0x1468f2910) -> in-memory stub returning isfinite(xmm0).
  * 0x144df17e0 / 0x144df1a10 subsystem getters -> configured fake pointers.
  * 0x144de61c0 default difficulty getter -> configured fake object pointer.
  * 0x1414ae5b0 soft-object resolver -> address-keyed fake object map.
  * 0x144cfc2d0 / 0x144d0c0f0 class default object -> one fake CDO.
  * 0x1414c51d0 soft-object compare -> 0 (scratch handles never match, so
    callers always take the soft-object resolve path).
  * 0x1414d3910 soft-object scratch init -> no-op (scratch stays zeroed).
  * 0x1411c4430 soft-object scratch release -> no-op (scratch always empty).
  * 0x1414d5a90 pending soft-object async load -> returns 0 (result ignored by
    ResolveGameLevelByIndex; branch not reached with empty entries).
  * 0x141504aa0 combo-container get -> returns 0.
  * 0x141502df0 combo-container set -> no-op (caller records byte[+0x6c0]=1).
  * 0x14141a2a0 object addref -> no-op (branch gated by BSS global
    0x1489189c0, which loads as 0).

Hit counts for every hook are recorded in `hook_hit_counts` so unexercised
boundary paths are visible rather than silently assumed.

Usage (from repo root; original exe expected in the cache):
  python tools\\rev\\p87_agent39_level_cost_native.py --write
  python tools\\rev\\p87_agent39_level_cost_native.py          # byte-exact check
  python tools\\rev\\p87_agent39_level_cost_native.py --exe <path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

try:
    import pefile
    from unicorn import (
        UC_ARCH_X86,
        UC_HOOK_CODE,
        UC_HOOK_MEM_INVALID,
        UC_MODE_64,
        UC_PROT_ALL,
        Uc,
        UcError,
    )
    from unicorn.x86_const import (
        UC_X86_REG_R8,
        UC_X86_REG_R9,
        UC_X86_REG_RAX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_RIP,
        UC_X86_REG_RSP,
        UC_X86_REG_XMM0,

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p87_fam_level_conformance.json',encoding='utf-8'))\nprint('counts:',d.get('counts'))\nprint('sources:',json.dumps(d.get('sources'))[:700])\nfor k in ['levels','rounds']:\n    v=d.get(k)\n    print(k,type(v).__name__, len(v) if hasattr(v,'__len__') else '')\n    if isinstance(v,list) and v: print('  first:',json.dumps(v[0])[:500])\n    elif isinstance(v,dict): print('  keys sample:',list(v)[:5])\n\""}
~~~~

Output:

~~~~
counts: {'change_vectors': 84, 'level5_fam_table_level_rows': {'1': 26, '2': 27, '3': 46}, 'level5_internal_level_rows': {'1': 8, '10': 9, '11': 9, '12': 1, '2': 9, '3': 9, '4': 9, '5': 9, '6': 9, '7': 9, '8': 9, '9': 9}, 'level5_override_60_rows': 89, 'level5_override_first_round': 11, 'level5_zero_override_rows': 10, 'levels': 5, 'override_rows': 89, 'reroll_vectors': 132, 'round_vectors': 111, 'rounds': 111, 'rounds_per_level': [3, 3, 3, 3, 99], 'zero_override_rows': 22}
sources: {"dossier": {"bytes": 137106, "path": "analysis/gameplay/fam_runtime_recovered.json", "sha256": "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"}, "fam_runtime_model": {"bytes": 21229, "path": "tools/gameplay/fam_runtime_model.py", "sha256": "3da815c5bb823ea73028768fb84650d978d0e2ae779caf1a04e45544276bba0b"}, "levels_json": {"bytes": 31352, "path": "data/gameplay/levels.json", "sha256": "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"}, "raw_game_levels": {"bytes": 31339, "path": "analysis/gameplay/extracted/data/game_levels.json", "sha256": "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"}}
levels list 5
  first: {"asset": "/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_01", "level_index": 1, "name": "DA_GameLevel_01", "reroll_cost_base": 10, "round_count": 3}
rounds list 111
  first: {"effective_alcohol_max_mult_1_0": 6, "effective_alcohol_max_mult_1_5": 9, "fam_alcohol_max": 6, "fam_table_level": 0, "internal_level": 0, "level_index": 1, "name": "DA_GameLevel_01", "reroll_cost_base_override": 0, "round": 1, "round_cost_base": 10}

~~~~


## 83. ASSISTANT (seq 1044, 2027-01-01T02:47:26Z)

### Reasoning

p16_agent39 probe check PASS rc0 against original exe. p87 conformance JSON first round confirms level 1 round 1 fam_alcohol_max 6, reroll_cost_base 10.

We could install pefile/unicorn/capstone to run native probes (p16_agent28 and p87_agent39) — network? Let's try install in background or direct with timeout 120s. `python -m pip install --quiet pefile==2024.8.26 unicorn==2.1.4 capstone==5.0.7` — likely internet available in this environment (earlier agents had these). It would strengthen original-exe verification (81/81 and native level data). Let's attempt; if network unavailable, fail quickly and rely on committed evidence + stdlib probe. We have time. Run pip install now (foreground timeout 120s) maybe.

Also check p16_agent39 evidence JSON `recovered_level_data` for exact fields; print concise evidence details. Let's inspect keys in `recovered_level_data` and `draw_field_reads` and checks counts. Also print first check counts passed/total. Do that.

Let's try pip install.

### Tool: shell (completed)

Input:

~~~~
{"command": "python -m pip install --quiet --disable-pip-version-check pefile==2024.8.26 unicorn==2.1.4 capstone==5.0.7 2>&1 | Select-Object -Last 5; Write-Output \"pip_rc=$LASTEXITCODE\"; python -m pip show capstone unicorn pefile 2>&1 | Select-String -Pattern '^(Name|Version):'", "timeout": 180000}
~~~~

Output:

~~~~
pip_rc=0

Name: capstone
Version: 5.0.7
Name: unicorn
Version: 2.1.4
Name: pefile
Version: 2024.8.26


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p16_agent39_level_data_evidence.json',encoding='utf-8'))\nprint('checks total',len(d['checks']),'failed',[c['name'] for c in d['checks'] if not c['ok']])\nrd=d.get('recovered_level_data')\nprint('recovered_level_data:',json.dumps(rd)[:1200])\nprint('draw_field_reads:',json.dumps(d.get('draw_field_reads'))[:900])\nprint('counts:',json.dumps(d.get('counts'))[:500])\n\""}
~~~~

Output:

~~~~
Traceback (most recent call last):
  File "<string>", line 4, in <module>
TypeError: string indices must be integers, not 'str'

Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p87_agent39_level_cost_native.json',encoding='utf-8'))\nprint('keys',list(d.keys())[:20])\nprint('method:',json.dumps(d.get('method'))[:500])\nprint('mismatch_count',d.get('mismatch_count'))\nprint('function_pins sample:',json.dumps(d.get('function_pins'))[:700])\nlv=d.get('levels')\nprint('levels type',type(lv).__name__)\nprint(json.dumps(lv[0] if isinstance(lv,list) else list(lv.items())[:1])[:600])\n\""}
~~~~

Output:

~~~~
keys ['agent', 'crt_finite_stub', 'fake_arena_bytes_used', 'fake_arena_size', 'function_pins', 'generator', 'group_counts', 'hook_boundaries', 'hook_hit_counts', 'levels', 'method', 'mismatch_count', 'mismatches', 'role', 'schema', 'source_exe', 'source_files', 'static_constants', 'task', 'tool_versions']
method: "Unicorn x86-64 maps PE image pages on demand, pins exact function body SHA-256 values, executes the real bodies, and hooks only engine/CRT boundaries (listed in hook_boundaries). Every native result is compared to an independent Python oracle; any mismatch fails generation."
mismatch_count 0
function_pins sample: {"ComboRuleCostLookup": {"sha256": "8b5c0912a1c63c9ed5e197f22e6b4151ed67d2fc560cf0e961cc9456dcd7324b", "size": 412, "va": "0x144df0940"}, "CostScaler": {"sha256": "bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636", "size": 177, "va": "0x144decd20"}, "FreeRerollAccessor": {"sha256": "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973", "size": 13, "va": "0x144e2da80"}, "GetActiveDifficultyModifiers": {"sha256": "909afb2999b34de370c949181048aaf6771b894fbed5a01efdacda78465fddd5", "size": 116, "va": "0x144e0ab30"}, "GetCurrentFamAlcoholMax": {"sha256": "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360", "size": 219, "va": "0x144df0df0"}, "GetCurrentF
levels type list
{"base_source": "dossier", "level_index": 1, "name": "DA_GameLevel_01", "reroll_cost_base": 10, "round_count": 3, "rows_sha256": "5228c71feafd30daa9b901a75774dcd966b14d1abc1308489635fa31c87b71f6"}

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p87_agent43_level_state_vectors.json',encoding='utf-8'))\nprint('vectors',len(d['vectors']))\nprint('source:',json.dumps(d['source'])[:500])\nprint('first vector keys',list(d['vectors'][0].keys()))\ns=json.dumps(d['vectors'][0])\nprint(s[:600])\n\"; python tools\\gameplay\\p87_agent41_verify.py --help 2>&1 | Select-Object -First 20"}
~~~~

Output:

~~~~
Traceback (most recent call last):
  File "<string>", line 6, in <module>
KeyError: 0
vectors 11
source: {"exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082", "exe_bytes": 151393064, "level_data_path": "analysis/gameplay/extracted/data/game_levels.json", "level_data_sha256": "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705", "levels_data_path": "data/gameplay/levels.json", "levels_data_sha256": "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c", "dossier_path": "analysis/gameplay/fam_runtime_recovered.json", "dossier_sha256": "cd39ced13b
usage: p87_agent41_verify.py [-h] [--repo REPO] [--build-dir BUILD_DIR]
                             [--no-native] [--gxx GXX]

p87 agent-41: independent level-data and Fam runtime adapter verifier.

options:
  -h, --help            show this help message and exit
  --repo REPO
  --build-dir BUILD_DIR
                        CMake build directory with built adapter objects
  --no-native           skip compiling/running the C++ adapter harness
  --gxx GXX             C++17 compiler for the harness

~~~~


## 84. ASSISTANT (seq 1067, 2027-01-01T02:48:16Z)

### Reasoning

pip install succeeded (capstone/unicorn/pefile installed). Now rerun p16_agent28 provenance probe against original exe with `--check --quiet` and p87_agent39_level_cost_native.py (byte-exact check against existing JSON; may take a bit with Unicorn but probably seconds). Also p87 agent41 verify maybe heavy; not needed. Let's run the two probes.

Also fix p16_agent39 JSON print (recovered_level_data is probably string? It errored because `d['checks']` maybe dict not list? Actually line 4 `[c['name'] for c in d['checks']]` -> `d['checks']` maybe dict, iterating yields strings. Let's inspect type and print summary properly. Not crucial; probe check rc=0 and evidence valid. Let's print `type(d['checks'])`, if dict keys values. Let's do quick python.

Run probes in parallel.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; $exe='C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'; python tools\\rev\\p16_agent28_search_provenance_probe.py --exe $exe --check --quiet 2>&1 | Select-Object -Last 12; Write-Output \"probe28_rc=$LASTEXITCODE\"", "timeout": 180000}
~~~~

Output:

~~~~
probe28_rc=0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\rev\\p87_agent39_level_cost_native.py 2>&1 | Select-Object -Last 15; Write-Output \"p87_native_rc=$LASTEXITCODE\"", "timeout": 240000}
~~~~

Output:

~~~~
CHECK OK analysis\gameplay\p87_agent39_level_cost_native.json: levels=5 rounds=111 vectors=875 mismatches=0 cost_scaler=26 free_reroll_accessor=6 get_current_fam_alcohol_max=279 get_current_fam_table_level=11 get_fam_rule_change_cost=47 get_reroll_base_cost=146 get_reroll_cost=44 get_round_cost_base=158 get_round_data=158 sha256=8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515 bytes=258555
p87_native_rc=0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p16_agent39_level_data_evidence.json',encoding='utf-8'))\nch=d['checks']\nprint('checks type',type(ch).__name__, len(ch))\nif isinstance(ch,dict): print('failed',[k for k,v in ch.items() if not (v.get('ok') if isinstance(v,dict) else v)])\nelse: print('failed',[c.get('name') for c in ch if isinstance(c,dict) and not c.get('ok')])\nrd=d.get('recovered_level_data')\nprint('rd type',type(rd).__name__)\nprint(json.dumps(rd)[:1000])\nprint('cooked_levels type',type(d.get('cooked_levels')).__name__)\nprint(json.dumps(d.get('cooked_levels'))[:800])\n\""}
~~~~

Output:

~~~~
checks type dict 5
failed ['errors']
rd type dict
{"asset_class": "BCS_GameLevelDataAsset", "field_offsets": {"LevelIndex": 40, "SoulDropCount": 88, "UniqueSoulDrawRate": 92, "SoulSpotCandidates_ptr": 96, "SoulSpotCandidates_count": 104}, "cdo_defaults": {"SoulDropCount": 3, "UniqueSoulDrawRate": 80, "SoulSpotCandidates": [8, 7, 3, 9]}, "effective_per_cooked_level": [{"level_index": 1, "asset_name": "DA_GameLevel_01", "soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spot_candidates": [8, 7, 3, 9]}, {"level_index": 2, "asset_name": "DA_GameLevel_02", "soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spot_candidates": [8, 7, 3, 9]}, {"level_index": 3, "asset_name": "DA_GameLevel_03", "soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spot_candidates": [8, 7, 3, 9]}, {"level_index": 4, "asset_name": "DA_GameLevel_04", "soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spot_candidates": [8, 7, 3, 9]}, {"level_index": 5, "asset_name": "DA_GameLevel_05", "soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spo
cooked_levels type dict
{"source_file": "analysis/gameplay/extracted/data/game_levels.json", "sha256": "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705", "asset_count": 5, "tracked_fields": ["SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"], "fields_omitted_in_all_levels": true, "levels": [{"asset_name": "DA_GameLevel_01", "class_name": "BCS_GameLevelDataAsset", "serialized_property_count": 5, "serialized_properties": ["AdvanceCondition", "BattleBGMByAlcohol", "FamSkillItems", "Rounds", "SearchBGM"], "level_index_serialized": false, "level_index": 1, "draw_fields_present": [], "draw_fields_omitted": ["SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"], "effective_draw": {"soul_drop_count": 3, "unique_soul_draw_rate": 80, "soul_spot_candidates": [8, 7, 3, 9]}, "effective_source

~~~~


## 85. ASSISTANT (seq 1085, 2027-01-01T02:50:14Z)

### Reasoning

Both probes passed against original exe:
- p16_agent28 provenance probe rc=0 (`--check --quiet` gave no output except rc0). Could get full summary by running without --quiet? It might print a concise summary. Let's run `--json`? It may output large JSON; we can pipe to python extracting counts/all checks pass. Let's run with `--json` to a temp file and parse number of checks. Or without `--quiet` to see summary line. Quick.
- p87 native probe byte-exact CHECK OK, levels=5 rounds=111 vectors=875 mismatches=0, sha 8a362f74..., confirms my abstract above.
- p16_agent39 probe rc=0, checks dict 5 entries with one `errors` maybe list of error strings (empty?) let's inspect. Not needed, rc=0. Evidence contains cdo_defaults 3/80/{8,7,3,9}, effective per level.

Need check full build notification? None yet. We can continue with other tasks.

Let's examine p16_agent28 probe output summary (number checks). Also inspect `search_native_placement.cpp` top lines 1-180 to cite exact mapping and why default has 3 only, and spot candidate mapping bytes {8,7,3,9}-> PaintingLeft/Right/Armor/Gramophone? Actually candidates bytes 8,7,3,9 map: 8 PaintingLeft, 7 PaintingRight, 3 Gramophone, 9 Armor per agent-28. Fresh result PaintingRight, PaintingLeft, Armor = 3 of these 4 candidates. Good.

Let's confirm fresh assignment result matches test_search_runtime assertions (`expected_default_spots` etc.) and that ctest `gameplay.search_runtime` passes once build done.

Also need verify old 12-entry list behavior from old pre-p16 commit 48388701 code. Let's inspect `git show 48388701:src/gameplay/search_runtime.cpp` lines for build_soul_assignments to characterize old host algorithm. We can cite old code produced 2 specials + 3 Ice + 7 weighted across all plain spots, 12 total, not native-limited. Let's read old build_soul_assignments to confirm. Use `git show 48388701:src/gameplay/search_runtime.cpp | Select-String ...` or save diff portion. Let's do that.

Also inspect old vs fresh `build_soul_assignments` exact commit that introduced native placement (merge p16 into candidate). `git log --oneline 48388701..HEAD -- src/gameplay/search_native_placement.cpp src/gameplay/search_runtime.cpp` shows commits. Earlier output was weird because `git log --all` included FLEET commits? Wait the first command's output showed FLEET commits because `git log --all` not filtered properly? Actually it showed FLEET commits from board commits? Strange. Let's run properly on candidate `git log --oneline 48388701..HEAD -- src/gameplay/search_native_placement.cpp src/gameplay/search_runtime.cpp src/gameplay/main_game_session.cpp`. We know 168298e0 p87 and merge 534cdf28; p16 placement likely merged in some commit between 48388701 and HEAD (ed674676 assemble merged candidate? 3230ea62? Let's see). This helps explain old golden provenance: 48388701 built host-only placement; p16 placement merged after. Let's check git log.

Also verify trace line 140 inserted `level_runtime` and seq shift: fresh line 140 is inserted; old line 140 what? Let's print old 138-142 and fresh 139-142. Good for report.

Let's run these queries.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git log --oneline 48388701..HEAD -- src/gameplay/search_native_placement.cpp src/gameplay/search_runtime.cpp src/gameplay/main_game_session.cpp src/playthrough/playthrough.cpp | Select-Object -First 20; Write-Output '---old build_soul_assignments---'; git show 48388701:src/gameplay/search_runtime.cpp | Select-String -Pattern 'std::vector<dg::save::SoulAssignment> build_soul_assignments' -Context 0,80 | ForEach-Object { $_.Line; $_.Context.PostContext -join \"`n\" }"}
~~~~

Output:

~~~~
534cdf28 Merge remote-tracking branch 'origin/agent-50/p87' into HEAD
3edcbbbf Merge remote-tracking branch 'origin/agent-44/p20' into agent-2/p95
5cd12da0 p95: repair merged-line newline artifacts (suggest_rules_fast_path policy), adopt p20 owner pin updates, fix p89-goldens test conditional
168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, per-round FamAlcoholMax, GetRerollCost D1 cache, CMake/test/trace/docs), refresh stale p16_agent45 summary assertions
ed674676 p95: assemble merged candidate (p86 scoring, p90 ui/video, p94 docs/audit, p89 parity, p16 search, p92 entry flow, p28/p91 runtime)
3230ea62 Merge remote-tracking branch 'origin/agent-44/p20' into HEAD
---old build_soul_assignments---
std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<dg::save::SoulAssignment> out;

  if (policy.include_fixed_souls) {
    for (const auto& soul : catalog.souls) {
      if (soul.fixed_spots.empty()) continue;
      for (const auto fixed_spot : soul.fixed_spots) {
        const auto* spot = catalog.find_spot(fixed_spot);
        if (spot != nullptr && !spot->is_rabbit) {
          dg::save::SoulAssignment assignment;
          assignment.spot_id = std::string(spot->spot_short);
          assignment.soul_id = std::string(soul.soul_id);
          out.push_back(std::move(assignment));
          break;
        }
      }
    }
  }

  std::vector<std::string_view> pool;
  for (const auto& soul : catalog.souls) {
    if (!soul.fixed_spots.empty()) continue;
    if (soul.draw_weight <= 0) continue;
    pool.push_back(soul.soul_id);
  }

  search::DeterministicRng rng(policy.soul_seed);
  shuffle_views(pool, rng);

  const auto spots = plain_soul_spot_defs(catalog);
  std::size_t limit = spots.size();
  if (policy.max_non_fixed_souls >= 0 &&
      static_cast<std::size_t>(policy.max_non_fixed_souls) < limit) {
    limit = static_cast<std::size_t>(policy.max_non_fixed_souls);
  }
  if (limit > pool.size()) limit = pool.size();

  for (std::size_t i = 0; i < limit; ++i) {
    dg::save::SoulAssignment assignment;
    assignment.spot_id = std::string(spots[i]->spot_short);
    assignment.soul_id = std::string(pool[i]);
    out.push_back(std::move(assignment));
  }
  if (out.size() > dg::save::kMaxAssignments) {
    out.resize(dg::save::kMaxAssignments);
  }
  return out;
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
  }
  search::DeterministicRng rng(policy.rabbit_seed);
  shuffle_views(memos, rng);

  std::vector<const search::InteractSpotDef*> rabbit_spots;
  for (const auto& spot : catalog.spots) {
    if (spot.is_rabbit) rabbit_spots.push_back(&spot);
  }

  std::size_t limit = std::min(rabbit_spots.size(), memos.size());
  if (policy.max_rabbit_assignments >= 0 &&
      static_cast<std::size_t>(policy.max_rabbit_assignments) < limit) {
    limit = static_cast<std::size_t>(policy.max_rabbit_assignments);
  }

  std::vector<dg::save::RabbitAssignment> out;
  for (std::size_t i = 0; i < limit; ++i) {
    dg::save::RabbitAssignment assignment;
    assignment.spot_name = std::string(rabbit_spots[i]->spot_short);
    assignment.memo_id = std::string(memos[i]);
    assignment.face_down = true;  // freshly generated rabbits start undiscovered
    out.push_back(std::move(assignment));
  }
  return out;
}


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; Write-Output '--- OLD 137-143 ---'; $i=0; Get-Content par07_a44_cand\\analysis\\parity\\p20_full_playthrough.trace.jsonl | ForEach-Object { $i++; if ($i -ge 137 -and $i -le 143) { \"${i}: $($_.Substring(0,[Math]::Min(230,$_.Length)))\" } }; Write-Output '--- FRESH 137-143 ---'; $i=0; Get-Content par07_a44_run1\\trace.jsonl | ForEach-Object { $i++; if ($i -ge 137 -and $i -le 143) { \"${i}: $($_.Substring(0,[Math]::Min(230,$_.Length)))\" } }; Write-Output '--- sha256 file inventory both runs ---'; Get-FileHash par07_a44_run1\\trace.jsonl,par07_a44_run1\\summary.json,par07_a44_run1\\save_state\\*,par07_a44_run2\\trace.jsonl,par07_a44_old_run\\trace.jsonl,par07_a44_old_run\\save_state\\* -Algorithm SHA256 | Select-Object @{n='File';e={$_.Path.Replace('C:\\dgps4-a44\\work\\','')}},Hash | Format-Table -AutoSize | Out-String -Width 220"}
~~~~

Output:

~~~~
--- OLD 137-143 ---
137: {"data":{"seq":7,"state":"MapEntry"},"detail":"BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase(+0x38) -> GA_MainGameState_Start Level=0","name":"start_game_phase","tick":2571,"type":"event"}
138: {"phase":"enter","raw":"Start","screen":"bar_round","tick":2571,"type":"state"}
139: {"data":{"seq":9,"state":"Start"},"detail":"round_index=1 max_alcohol=14 event_scene=true","name":"init","tick":2571,"type":"event"}
140: {"data":{"seq":10,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
141: {"data":{"seq":11,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
142: {"data":{"seq":12,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
143: {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start","name":"script_completed","tick":2571,"type":"event"}
--- FRESH 137-143 ---
137: {"data":{"seq":7,"state":"MapEntry"},"detail":"BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase(+0x38) -> GA_MainGameState_Start Level=0","name":"start_game_phase","tick":2571,"type":"event"}
138: {"phase":"enter","raw":"Start","screen":"bar_round","tick":2571,"type":"state"}
139: {"data":{"seq":9,"state":"Start"},"detail":"round_index=1 max_alcohol=14 event_scene=true","name":"init","tick":2571,"type":"event"}
140: {"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}
141: {"data":{"seq":11,"state":"Start"},"detail":"GA_MainGame_UpdateDrunkEffect","name":"activate_effect","tick":2571,"type":"event"}
142: {"data":{"seq":12,"state":"Start"},"detail":"bIsEventScene=true","name":"run_by_event","tick":2571,"type":"event"}
143: {"data":{"seq":13,"state":"Start"},"detail":"CS_Battle_Start sync","name":"script","tick":2571,"type":"event"}
--- sha256 file inventory both runs ---

File                                              Hash
----                                              ----
par07_a44_run1\trace.jsonl                        47417B66E81E5F3919DBF66A590BB8138D8CE5B51328AD385EFA5E3506C40F58
par07_a44_run1\summary.json                       02991068DEEA3E4B00EE5EE231B595376C5EB8CC77DE011C77C655B90DC26608
par07_a44_run1\save_state\GameData.sav            7D65AA3294A208B114342350C57565373368253FCD4CDF74525B248445E5D851
par07_a44_run1\save_state\GameUserSettings.ini    E57B3C0A171A7EB0D530E9EF333AB75C9FA200094EC1001C7CA586DB60088F83
par07_a44_run1\save_state\SystemData.sav          D007C2B837D04C2766C3F941FE713940939FD2419B59345C7B4044AD15C05071
par07_a44_run2\trace.jsonl                        47417B66E81E5F3919DBF66A590BB8138D8CE5B51328AD385EFA5E3506C40F58
par07_a44_old_run\trace.jsonl                     8B579471BCA03C72D49CAE8211B87D056533D2C3F9905E9387834E57D8E342D8
par07_a44_old_run\save_state\GameData.sav         7A3A1BA2ACC03C40B250A6670EFB455377340B18541AE2462EAB9732247961E7
par07_a44_old_run\save_state\GameUserSettings.ini E57B3C0A171A7EB0D530E9EF333AB75C9FA200094EC1001C7CA586DB60088F83
par07_a44_old_run\save_state\SystemData.sav       D007C2B837D04C2766C3F941FE713940939FD2419B59345C7B4044AD15C05071



~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; $exe='C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'; python tools\\rev\\p16_agent28_search_provenance_probe.py --exe $exe --json > C:\\dgps4-a44\\work\\par07_a44_probe28.json 2>&1; Write-Output \"rc=$LASTEXITCODE\"; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_probe28.json',encoding='utf-8'))\nprint('keys',list(d.keys())[:20])\nfor k in ['all_passed','passed','checks','check_count','result']:\n    if k in d:\n        v=d[k]\n        print(k, (len(v) if isinstance(v,list) else v if not isinstance(v,dict) else list(v.keys())[:5]))\nif 'checks' in d and isinstance(d['checks'],list):\n    bad=[c for c in d['checks'] if isinstance(c,dict) and not c.get('ok',True)]\n    print('checks',len(d['checks']),'bad',len(bad))\n\"", "timeout": 120000}
~~~~

Output:

~~~~
rc=0
keys ['cfg', 'chains', 'checks', 'exe', 'generator', 'result', 'schema']
checks 81
result ['checks_passed', 'checks_total', 'failed', 'pass']
checks 81 bad 0

~~~~


## 86. ASSISTANT (seq 1103, 2027-01-01T02:50:47Z)

### Reasoning

Great: p16_agent28 provenance probe 81/81 checks pass (bad 0), result pass. p16 agent39 probe rc0, p87 native probe CHECK OK mismatch 0.

Wait old build_soul_assignments signature in old commit is `build_soul_assignments(const search::Catalog&, const AssignmentPolicy&)` without state; fresh signature includes state. Old produced 2 fixed specials + shuffled pool over plain spots (7? plain_soul_spot_defs returns 7 spots) = 9? But old list has 12: 2 fixed + 3 ICE fixed? Actually fixed_souls includes ICE01..03 fixed_spots ToiletMirror too, so 5 fixed (GOLD, SILVER, ICE01, ICE02, ICE03) + 7 plain = 12. Yes old list: WallMirror GOLD01, WallMirror SILVER01, ToiletMirror ICE01-03 (5 fixed), then Gramophone PRIDE03, GramophoneBox ORDER01, PaintingRight LUST03, PaintingLeft GLUTTONY02, Armor ENVY01, CounterShelf GREED04, FamWallet ENVY03 (7 plain weighted shuffled). Total 12. Perfect explanation.

Fresh uses native placement: only eligible fixed specials (none at level 1 phase 0) + pass1 appear_on Lose? Wait why no ICE for param3=0? Let's inspect `search_native_placement.cpp` top comments and build_native_spots to explain: fresh `start_search_from_lose` last_result=Lose -> param3=0; but default state in test `build_soul_assignments(catalog, default_state)` uses last_result None -> param3 = last_result==Lose? 0:1 -> 1 (Win). Wait in playthrough, `SearchRuntime search_rt(default_catalog())` imports default profile -> constructor regenerates assignments for initial state (last_result None -> param3=1); then `start_search_from_lose()` calls `search::start_search_from_lose(*catalog_, state_)` but does it regenerate assignments? Let's check `search_collection.cpp start_search_from_lose` if it calls build_soul_assignments? Search runtime `start_search_from_lose` just calls g03 `start_search_from_lose` and record. Does `state_` `last_result` become Lose but assignments stay from constructor (default None -> param3=1)? However `SearchRuntime` constructor imports profile and regenerates via native placement with `state_.last_result` maybe None -> param3_byte=1. Fresh saved assignments are exactly default probe 3 unique, same as test_search_runtime default state (`SearchResult::None` -> param3=1). In playthrough, after `start_search_from_lose`, does `state_` last_result become Lose and assignments regenerate? Apparently not; export_profile uses `soul_assignments_` from constructor. Wait maybe `start_search_from_lose` calls `regenerate_assignments`? It doesn't per code snippet. So saved assignments are constructor's default assignments (param3=1), matching test expected default. Good. Either way, the 3 weighted draws match recovered native draw pipeline output for default state with seed low32(0x5245475231380001)=0x31380001 and param3=1. The old code had 12 from host-only builder.

Let's verify `search_native_placement.cpp` top comments to cite why no fixed specials at level 1 phase 0 and pass1 eligibility. Need read lines 1-180. Let's do that (we saw tail 180+ and header 1-115 earlier partly). Let's read lines 60-180 to summarize accurately. Also inspect `search_collection_data.inc` ICE appear_condition. But not strictly necessary; test_search_runtime already asserts no WallMirror/ToiletMirror assignments at default state, matching fresh. Good.

Now one subtlety: fresh saved GameData SearchState `RemainingSearchCount=3`, `MaxSearchCount=4`; old same. Fresh `SoulAssignments` 3 default-state draws, same as `build_soul_assignments(catalog, initial_state)` default. In playthrough, `start_search_from_lose` maybe grants state `lose_search` and changes assignment? Let's check `state_.last_result` after start_search_from_lose vs constructor. But saved assignment is 3 unique (param3=1 output). If the assignments were regenerated with param3=0 after start_search_from_lose, maybe pass1 Lose spots would show ICE entries; they don't. Why? Because `SearchRuntime` doesn't regenerate on start_search_from_lose (state started at constructor import default profile); so runtime's saved assignments reflect search-start-at-construction, not lose transition. Is that faithful? Hmm in original game, assignments drawn when `ByLose`/`ByWin` or when search starts? SearchRuntime constructor creates search state before entering search; start_search_from_lose doesn't regenerate. This might be a separate potential mismatch: p20 trace uses start_search_from_lose after constructor default assignments (param3=1 Win pool), whereas original Lose start would draw param3=0 Lose pool (ICE ToiletMirror etc.). Wait, let's check! This could matter for P07-C: fresh SoulAssignments 3 may be generated from default state with param3=1 (not lose), while original after a Lose search start would generate param3=0 assignments (which include ICE01..03 at ToiletMirror and no fixed specials?), potentially more than 3 entries? Let's check agent-28 report: "level 2 phase 4 Lose -> WallMirror->GOLD01 + ToiletMirror ICE01, ICE02, ICE03" — that's 1 + 3 = 4? And maybe weighted draws also pass2? For param3=0: pass1 runs (returns when param3==0 after pass1), so no pass2 weighted? Let's re-read native_draw function: "Pass 1: AppearOn objects (runs for any param3; returns for param3 == 0)." So param3=0 draws only pass1 eligible appear_on spots; at level 2 phase4 Lose: GOLD01 fixed guaranteed + ToiletMirror ICE01..03 (4 entries). At level 1 phase4 Lose maybe GOLD? Gold appears level 2 phase>=3, Silver level 1 phase>=3. At level 1 phase0 Lose: pass1 eligible AppearOn spots with level/phase conditions maybe none (ICE spot condition requires game level 2? Let's check). Actually agent-28 says default state -> 3 weighted unique; level 1 phase 3 Win -> SILVER01 + 3 weighted; level 2 phase 4 Lose -> GOLD01 + ICE01-03. So for level1 phase0 Lose, pass1 may produce 0 appear_on entries if ToiletMirror ICE objects require game level >= something (appear condition min_game_level maybe 2? Let's check catalog). So even param3=0 could still yield 0 records? Wait param3=0 returns after pass1, so if no pass1 eligible, result would be 0 assignments, not 3. Fresh has 3 weighted draws → param3=1 path, consistent with `SearchRuntime` constructor default state (last_result None -> param3=1). But p20 playthrough does start_search_from_lose after constructor; it doesn't regenerate assignments. So saved assignments come from default Win pool. Is that original behavior? In original, SearchRuntime state after fresh search start from lose would be ByLose -> param3=0 -> pass1 only. If no ToiletMirror ICE eligible at level 1, maybe 0 weighted assignments? Hmm.

Wait maybe `start_search_from_lose` in g03 calls something that changes state but not assignments, and the original p16 design chose not to regenerate on start_search_from_lose because native flow ByLose called when? Let's check p16-agent-28 report U02 param3 provenance: "for every fresh Win/Lose result build param3 = bIsWon (Win -> 1 / normal pass 1+2 pool; Lose -> 0 / pass 1-only Lose pool), matching the adapter's last_result = Lose ? 0 : 1". The adapter regenerates assignments on import_profile? In constructor import default profile, `last_result` mapped from `profile.search.win/in_progress`? Default profile: in_progress false, win false? In `SearchRuntime` constructor comment: "Fresh runtime equals importing a default (all-zero) ProfileSave: seeds gameLevel 1, initial drinks and deterministic assignments." `import_profile` maps `last_result`: `None` when not in progress and not win; then regenerates assignments via `build_soul_assignments` with last_result None -> param3=1. Original fresh new game probably draws assignments when entering search via ByWin/ByLose; but p20 host flow calls start_search_from_lose after constructing runtime, and runtime doesn't regenerate. Hmm was that maybe already the case on old p20? In old runtime, constructor imported default profile and generated 12 assignments; start_search_from_lose didn't regenerate either. So both old and fresh saved assignments come from default-construction path, not lose transition. Agent-28's rebind changed default construction from 12 host assignments to 3 native default (param3=1). So fresh 3 is consistent with `SearchRuntime` recovered adapter semantics as implemented and tested; whether `start_search_from_lose` should regenerate with param3=0 is a separate pre-existing adapter question outside P07-C (and original reference runtime mismatch not newly caused by p16 merge). We can mention as limitation? Maybe not necessary, but truthful nuance: the saved 3 assignments match the documented default-state recovered draw probe and `test_search_runtime` assertions; old 12 came from removed host-only generator. Original exe ByLose param3=0 pass1 path only affects regenerated Lose assignments; in this p20 host scenario assignments are generated at runtime construction (default state) and not regenerated by `start_search_from_lose`. Should we flag this? The task row P07-C asks explain and verify trace differences against original behavior, confirm fixed or report blocker. We should be careful not to overclaim original parity of the 3 assignments in the p20 scenario. Let's inspect `start_search_from_lose` in g03 and search runtime import/export to verify exact call path; maybe `start_search_from_lose` does regenerate? It calls `search::start_search_from_lose(*catalog_, state_)`; check g03 function around line 1923. Also check `import_profile` mapping/regeneration. Let's inspect.

Let's read g03 `start_search_from_lose` and `SearchRuntime::import_profile` (lines ~600-760?) to know if assignments regenerated or preserved. And search_runtime constructor calls import_profile(default_profile_save()) -> default profile has empty assignments so regenerates with initial state last_result None -> param3? Let's confirm `make_recovered_draw_context` param3 = `state.last_result == Lose ? 0 : 1`. For None → 1. And g03 start_search_from_lose sets state.last_result = Lose? but doesn't touch assignments (SearchRuntime-owned vector). So saved assignments are default-state 3. This matches test expectations and p16-agent-28 documented default probe. Whether original p20 scenario would have default 3 or Lose draw 0 appears not modeled; but old golden also had construction-time assignments (12), so delta is purely generator replacement, not start-flow change. Good.

Let's inspect g03 start_search_from_lose and import_profile quickly. Also note `SearchRuntime::export_profile` uses `soul_assignments_`; yes.

We also need check whether `SearchRuntime` constructor on old commit generated assignments before p16 rebind. Old constructor called import_profile(default) -> regenerate_assignments with old host builder -> 12. Fresh constructor -> native default state -> 3. Good.

Let's inspect exact code lines and commit. Then write report.

Before writing, wait for full build & run tests. Build may still be running; let's not poll. We can do other tasks: update board progress to 50% etc. Actually board progress command may need network/git; earlier fleet-talk fetch took >120s because git fetch. fleet-board progress probably also fetches? It might use network. We should update progress; perhaps quick. Do once with timeout 180s maybe. But avoid blocking too long; can run in background. Let's first finish evidence gathering.

Let's inspect code paths and line numbers for citations, and whether fresh summary.json matches trace summary counters. Also run `p20_trace_tool.py determinism --trace run1 --trace run2` maybe. Check determinism tool syntax; run `validate` on both and `cmp`; already hashes identical. Could cite hashes. Let's run `p20_trace_tool.py determinism` if easy.

Let's check p20_agent9 tool after build. For now inspect code.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_collection.cpp | Select-Object -Skip 1918 -First 80; Write-Output '=== import_profile ==='; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'ImportReport SearchRuntime::import_profile' -Context 0,110 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
  }
  return result;
}

StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Lose;
  const bool resumed = state.search_resumed;
  outcome.resumed = resumed;
  outcome.fog_lose = true;
  if (!resumed) {
    outcome.light_swap = true;
    outcome.puke_sequence = true;
    outcome.level_up_banner = true;
    outcome.fade_in = true;
  }
  state.last_result = SearchResult::Lose;
  state.is_won = false;
  state.lose_search = true;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartLose,
            static_cast<int>(SearchResult::Lose), resumed ? 1 : 0,
            (outcome.light_swap ? 1 : 0) | (outcome.fog_lose ? 2 : 0));
  return outcome;
}

StartSearchOutcome start_search_from_win(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Win;
  outcome.resumed = state.search_resumed;
  state.last_result = SearchResult::Win;
  state.is_won = true;
  state.lose_search = false;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartWin,
            static_cast<int>(SearchResult::Win), outcome.resumed ? 1 : 0, 0);
  return outcome;
}

void suspend_search(SearchState& state) {
  state.suspended_search = true;
  state.search_active = false;
}

// ---------------------------------------------------------------------------
// Interact availability
// ---------------------------------------------------------------------------


InteractAvailability evaluate_spot_availability(const Catalog& catalog, const SearchState& state,
                                                std::string_view spot_short) {
  InteractAvailability out;
  // Most interactables are backed by a placed map actor (Catalog::spots), but
  // FamRoomMemo / FamRoomDocuments only exist as DataAssets in the export
  // (disabled until an event enables them). Fall back to the interact-point
  // table so enabled_spots_override can activate them by their short name.
  const InteractSpotDef* spot = catalog.find_spot(spot_short);
  InteractSpotDef interact_point_fallback;
  if (spot == nullptr) {
    const InteractPointDef* point = catalog.find_interact_point(spot_short);
    if (point == nullptr || point->spot_short != spot_short) {
      out.reason = InteractDenyReason::UnknownSpot;
      return out;
    }
    interact_point_fallback.spot_short = point->spot_short;
    interact_point_fallback.script = point->script;
    interact_point_fallback.asset_name = point->asset_name;
    interact_point_fallback.default_enabled = point->enabled;
    interact_point_fallback.appear_on = point->appear_on;
    spot = &interact_point_fallback;
  }
  out.script = spot->script;
  out.focusing_text = spot->focusing_text;
  out.action_text = (state.fam_in_room && !spot->action_text_while_fam_in_room.empty())
                        ? spot->action_text_while_fam_in_room
                        : spot->action_text;
=== import_profile ===
L475: ImportReport SearchRuntime::import_profile(const dg::save::ProfileSave& profile) {
  ImportReport report;
  dg::save::ProfileSave sanitized = profile;
  dg::save::sanitize_profile_save(sanitized);
  base_profile_ = sanitized;

  state_ = search::make_initial_state(*catalog_);
  draw_rng_ = search::DeterministicRng(options_.draw_seed);
  event_log_.clear();

  // ---- level + round (clearRoundIndex mirrors the cleared round) ----
  int max_level = 1;
  for (const auto& level : catalog_->levels) {
    if (level.level_index > max_level) max_level = level.level_index;
  }
  int level = sanitized.game_level;
  if (level <= 0) {
    level = 1;
    report.game_level_clamped = true;
    report.warnings.push_back("gameLevel <= 0 seeded to 1");
  } else if (level > max_level) 
... [truncated 3515 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_native_placement.cpp | Select-Object -First 180"}
~~~~

Output:

~~~~
// Drunken Goddess Reflux PS4 port - recovered native search placement bridge.
// See search_native_placement.h for the evidence-backed field mapping.

#include "gameplay/search_native_placement.h"

#include "gameplay/p16_agent39_level_data.h"

#include <algorithm>

namespace dg::gameplay::search_placement {
namespace {

std::uint64_t fnv1a64(std::string_view text) {
  std::uint64_t hash = 1469598103934665603ULL;
  for (const char c : text) {
    hash ^= static_cast<unsigned char>(c);
    hash *= 1099511628211ULL;
  }
  return hash;
}

int find_soul_index(const search::Catalog& catalog, std::string_view soul_id) {
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    if (catalog.souls[i].soul_id == soul_id) return static_cast<int>(i);
  }
  return -1;
}

std::uint8_t find_spot_byte(const CatalogDrawContext& ctx, std::string_view spot_short) {
  for (const auto& entry : ctx.spot_by_enum) {
    if (entry.second == spot_short) return entry.first;
  }
  return 0;
}

bool is_unique(const search::SoulDef& soul) {
  return soul.category == search::SoulCategory::Unique;
}

// Runs the recovered eligibility predicate 0x144e2f600 for one native spot
// using the same context that DrawSearchAssignments supplies (p06 U04).
search::NativeEligibilityOutcome eligibility_for_spot(const NativeDrawSpot& spot,
                                                     const NativeDrawInput& input) {
  search::NativeEligibilityObject object;
  object.enabled = spot.enabled;
  object.category = spot.category;
  object.min_level = spot.min_level;
  object.stage_list = spot.stage_list;
  object.min_phase = spot.min_phase;
  object.required_soul_ids = spot.required_soul_ids;
  object.required_flag = spot.required_flag;
  object.required_tip_id = spot.required_tip_id;
  object.final_gate = spot.final_gate;
  object.grant_key_items_num = spot.grant_key_items_num;
  object.challenge_gate = spot.challenge_gate;
  object.required_unlocked_special_drink_count =
      spot.required_unlocked_special_drink_count;

  search::NativeEligibilityInput elig;
  elig.level = input.level;
  elig.phase = input.phase;
  elig.final_level_flag = input.final_level_flag;
  elig.flag_satisfied = input.flag_satisfied;
  elig.acquired_value = spot.acquired_count;
  elig.required_soul_counts = input.acquired_soul_counts;
  elig.progress_present = input.progress_present;
  elig.is_challenge_mode = input.is_challenge_mode;
  elig.unlocked_drinks = input.unlocked_drinks;
  return search::native_soul_eligibility(object, elig);
}

}  // namespace

void apply_recovered_spot_map(CatalogDrawContext& ctx) {
  ctx.spot_by_enum.clear();
  for (const auto& info : search::p16_agent39::interact_point_ids()) {
    if (info.value < 0 || info.value > 255) continue;
    if (info.spot_short == nullptr) continue;
    ctx.spot_by_enum[static_cast<std::uint8_t>(info.value)] = info.spot_short;
  }
}

bool apply_recovered_level_draw_data(CatalogDrawContext& ctx,
                                     int one_based_level) {
  const auto* level =
      search::p16_agent39::find_cooked_level_draw_data(one_based_level);
  if (level == nullptr) return false;
  ctx.level_data.soul_drop_count = level->soul_drop_count;
  ctx.level_data.unique_soul_draw_rate = level->unique_soul_draw_rate;
  ctx.level_data.soul_spot_candidates = level->soul_spot_candidates;
  return true;
}

bool apply_recovered_catalog_defaults(CatalogDrawContext& ctx,
                                      int one_based_level) {
  apply_recovered_spot_map(ctx);
  return apply_recovered_level_draw_data(ctx, one_based_level);
}

std::uint64_t native_soul_id(const search::Catalog& catalog, std::string_view soul_id) {
  const int index = find_soul_index(catalog, soul_id);
  return index < 0 ? 0 : static_cast<std::uint64_t>(index) + 1;
}

std::string catalog_soul_id(const search::Catalog& catalog, std::uint64_t id) {
  if (id == 0 || id > cata
... [truncated 3714 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py determinism --help 2>&1 | Select-Object -First 15; python tools\\parity\\p20_trace_tool.py determinism C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl C:\\dgps4-a44\\work\\par07_a44_run2\\trace.jsonl 2>&1 | Select-Object -Last 5; Write-Output \"det_rc=$LASTEXITCODE\""}
~~~~

Output:

~~~~
usage: p20_trace_tool.py determinism [-h] --trace TRACE [--json] [--out OUT]
                                     [--no-require-cues]

options:
  -h, --help         show this help message and exit
  --trace TRACE
  --json
  --out OUT
  --no-require-cues
usage: p20_trace_tool.py determinism [-h] --trace TRACE [--json] [--out OUT]
                                     [--no-require-cues]
p20_trace_tool.py determinism: error: the following arguments are required: --trace
det_rc=2

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p16_agent39_level_data_evidence.json',encoding='utf-8'))\nprint('checks keys:',list(d['checks'].keys()))\nfor k,v in d['checks'].items():\n    if isinstance(v,dict): print(' ',k,{kk:(len(vv) if isinstance(vv,list) else vv) for kk,vv in v.items() if kk in ('ok','errors','passed','failed','total','count')})\n    elif isinstance(v,list): print(' ',k,'list',len(v),v[:2])\n    else: print(' ',k,v)\nprint('result fields:', d.get('source_of_truth'))\n\""}
~~~~

Output:

~~~~
checks keys: ['all_ok', 'total', 'passed', 'errors', 'entries']
  all_ok True
  total 122
  passed 122
  errors list 0 []
  entries list 122 [{'name': 'exe_size_sha256', 'ok': True, 'detail': 'size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082'}, {'name': 'exe_image_base', 'ok': True, 'detail': 'image_base=0x140000000'}]
result fields: original UE 5.8 shipping executable static bytes + cooked repo asset exports (game_levels.json, search_mode.json)

~~~~


## 87. ASSISTANT (seq 1125, 2027-01-01T02:51:31Z)

### Reasoning

p16_agent39 probe 122/122 checks passed against original exe. Great.

Let's run determinism correctly: `python tools\parity\p20_trace_tool.py determinism --trace run1\trace.jsonl --trace run2\trace.jsonl`? Help says `--trace TRACE` singular maybe action append? Let's check source or just try `--trace a --trace b`; the command can take multiple? Let's inspect quickly. Not important; we already compared sha. But nice to have `determinism` PASS output. Let's check `p20_trace_tool.py determinism` expects `--trace` multiple action append? Try.

Also inspect `SearchRuntime::import_profile` tail where assignments regeneration happens (to cite state None -> param3=1), and `export_profile` mapping. Let's read around lines 600-800 maybe. Use grep `regenerate_assignments` in search_runtime.cpp and context.

Also confirm `default_profile_save` search fields win/in_progress false -> state initial last_result None. The constructor calls import_profile(default_profile_save()); our test evidence default_state from make_initial_state -> param3=1. Fine.

Wait, g03 `start_search_from_lose` sets state.last_result=Lose, but does SearchRuntime regenerate assignments on search start? No. So stack trace: constructor generated assignments using default state (last_result None -> param3=1). Saved profile at export uses `soul_assignments_` unchanged (unless collect/other modifies? Save has 3, so unchanged). This exact behavior is tested by `test_search_runtime` default assignments; and p16 agent-28 probe default state matches fresh saved entries exactly. Good. But in the report, we should describe accurate causal chain: fresh `SearchRuntime` constructor imports default profile → `regenerate_assignments()` → `make_recovered_draw_context` state last_result None → param3_byte=1, level 1, phase 0 → recovered `place_catalog_souls` → native `DrawSearchAssignments` CDO defaults SoulDropCount=3, UniqueSoulDrawRate=80, candidates {8,7,3,9} → default seed low32(0x5245475231380001)=0x31380001 -> 3 assignments PaintingRight/GREED01, PaintingLeft/PRIDE01, Armor/CHARITY01. Old commit generated 5 fixed souls + 7 plain weighted host assignments = 12. Note: fresh saved GameData was exported after playthrough search stage; the assignments persisted are the runtime assignments (3). We can verify `SearchRuntime::export_profile` doesn't mutate assignments. Good.

Wait why does p20 trace fresh save's `SoulAssignments` equal default state, if playthrough executes `start_search_from_lose`, `execute_interaction`, `collect_soul_at_spot(WallMirror, SILVER01)`? Because collect doesn't remove assignments; start lose doesn't regenerate. Good.

Potential nuance: Old `build_soul_assignments` before p16 used `policy.include_fixed_souls` default true and max_non_fixed -1? Old list 12 = 5 fixed + 7 plain. Fresh 3. Sole difference in entire GameData.sav 46 top-level fields proven by GVAS codec mutation round-trip. Great.

Now let's check full build status: no notification yet. Maybe it's still compiling. We'll wait; meanwhile run determinism command and check agent9 tool usage maybe after build.

Let's also inspect `tools/parity/p20_agent9_host_integration_check.py` requirements: needs `dg_playthrough.exe` and `dg_boot_harness_cli.exe`; full build will build `dg_boot_harness_cli`? Let's check target exists in build.ninja; maybe already built? `Get-ChildItem par07_a44_build\bin` shows. But build still running; don't touch executable files while linking? Reading directory is fine. Wait for notification to avoid conflict. We can inspect source file only.

Let's also check report requirements from `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` par07 row to ensure we answer all P07-C criteria. Read lines ~150-180. Let's do that. Also check `reports/helpers/par07-agent-*.md` maybe peers already delivered (agent-24/37) for style/cross-reference? They may be on other branches not merged. We could check origin branches? Not necessary. But reading parity audit row helps.

Let's run those.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; Select-String -Path docs\\ps4\\ORIGINAL_VS_PORT_PARITY_AUDIT.md -Pattern 'par07|P07-C|P07' -Context 2,4 | Select-Object -First 12 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\") }"}
~~~~

Output:

~~~~
L155: ### par07 - Save/load and progression persistence vs original
- **P07-A Original save schema:** inspect original save fields/format/serialization
  from original exe/cooked data; compare with port save schema and report gaps.
- **P07-B Round-trip/scenario tests:** run save/load round-trip and progression
  scenario tests; compare values/order/defaults against original behavior.
L156: - **P07-A Original save schema:** inspect original save fields/format/serialization
  from original exe/cooked data; compare with port save schema and report gaps.
- **P07-B Round-trip/scenario tests:** run save/load round-trip and progression
  scenario tests; compare values/order/defaults against original behavior.
- **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
L158: - **P07-B Round-trip/scenario tests:** run save/load round-trip and progression
  scenario tests; compare values/order/defaults against original behavior.
- **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
  differences called out in p20 golden (lines 724/728/732) against original
  save/trace; confirm fixed or report blocker.
L160: - **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
  differences called out in p20 golden (lines 724/728/732) against original
  save/trace; confirm fixed or report blocker.
- **P07-D Corrupt/missing/legacy saves:** test corrupt/missing/legacy save
  handling vs original behavior; list differences.
L163: - **P07-D Corrupt/missing/legacy saves:** test corrupt/missing/legacy save
  handling vs original behavior; list differences.
- **P07-E Progression/unlock/economy:** compare progression/unlock/economy logic
  and tables against original data/logic; report concrete mismatches.

L165: - **P07-E Progression/unlock/economy:** compare progression/unlock/economy logic
  and tables against original data/logic; report concrete mismatches.

### par08 - Story, text, localization, endings, credits, gallery vs original
- **P08-A Event-script runtime:** compare story/event script runtime against

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\parity\\p20_trace_tool.py determinism --trace C:\\dgps4-a44\\work\\par07_a44_run1\\trace.jsonl --trace C:\\dgps4-a44\\work\\par07_a44_run2\\trace.jsonl 2>&1 | Select-Object -Last 6; Write-Output \"det_rc=$LASTEXITCODE\"; Write-Output '---import_profile regen tail---'; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'regenerate_assignments\\(\\)' -Context 4,6 | Select-Object -First 4 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PreContext -join \"`n\"); ($_.Context.PostContext -join \"`n\"); '---' }; Write-Output '---export_profile assignments---'; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'ProfileSave SearchRuntime::export_profile|soul_assignments' -Context 0,4 | Select-Object -First 8 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
PASS determinism runs=2 identical=true sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258 records=733
det_rc=0
---import_profile regen tail---
L315: void SearchRuntime::regenerate_assignments() {
void SearchRuntime::reset_draw_rng(std::uint64_t seed) {
  draw_rng_ = search::DeterministicRng(seed);
}

  soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
  rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
}

void SearchRuntime::set_alcohol(double player_alcohol, double fam_alcohol) {
  player_alcohol_ = clamp_double(player_alcohol, 0.0, static_cast<double>(kMaxCounter));
---
---export_profile assignments---
L139: std::vector<dg::save::SoulAssignment> build_soul_assignments(
L156: std::vector<dg::save::SoulAssignment> build_soul_assignments(
L159: return build_soul_assignments(catalog,
L194: std::vector<std::string> validate_soul_assignments(
L316: soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
L388: for (const auto& assignment : soul_assignments_) {
L439: out.soul_assignments = static_cast<int>(soul_assignments_.size());
L741: soul_assignments_.clear();

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_runtime.cpp | Select-Object -Skip 100 -First 70"}
~~~~

Output:

~~~~
search_placement::CatalogDrawContext make_recovered_draw_context(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  search_placement::CatalogDrawContext ctx;
  ctx.level = state.game_level;
  ctx.phase = state.level_win_count;  // progress+0x274 CurrentLevelWinCount
  ctx.final_level_flag = state.final_level_flag;
  ctx.is_challenge_mode = state.challenge_mode;
  ctx.progress_present = true;
  ctx.flag_satisfied = state.final_flag_satisfied;
  for (const auto& drink : catalog.drinks) {
    if (!state.owns_drink(drink.drink_id)) continue;
    search::NativeDrinkElement element;
    element.present = true;
    element.drink_id = drink.drink_id;
    element.enabled = drink.enabled;
    element.is_special = drink.is_special;
    element.draw_only_by_transform = drink.draw_only_by_transform;
    ctx.unlocked_drinks.push_back(element);
  }
  for (const auto& soul : catalog.souls) {
    const int count = state.acquired_soul_count(soul.soul_id);
    if (count != 0) ctx.acquired_soul_counts[std::string(soul.soul_id)] = count;
  }
  ctx.seed_state = static_cast<std::uint32_t>(policy.soul_seed);
  // Recovered DrawSearchAssignments mode matrix (p06 U02): byte 0 selects the
  // Lose pool (AppearOn=Lose pass 1 only), nonzero selects the Win/normal
  // pass 1+2 pool. Idle/None state uses the normal pool. Native provenance
  // (agent-28 probe 81/81): fresh-result builds pass bIsWon as param3 through
  // ByWin 0x144e16190 (dl=1) / ByLose 0x144e15ce0 (dl=0) -> 0x144e175b0 ->
  // 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments
  // 0x144e2c080; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and
  // does not rebuild (host state has no resumed flag).
  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
  search_placement::apply_recovered_catalog_defaults(ctx, state.game_level);
  return ctx;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog,
    const search_placement::CatalogDrawContext& ctx) {
  const search_placement::PlacementResult placed =
      search_placement::place_catalog_souls(catalog, ctx);
  std::vector<dg::save::SoulAssignment> out;
  out.reserve(placed.assignments.size());
  for (const auto& assignment : placed.assignments) {
    if (out.size() >= dg::save::kMaxAssignments) break;
    dg::save::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  return build_soul_assignments(catalog,
                                make_recovered_draw_context(catalog, state, policy));
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
  }
  search::DeterministicRng rng(policy.rabbit_seed);
  shuffle_views(memos, rng);

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python -c \"\nimport json\nd=json.load(open('analysis/gameplay/p87_agent43_level_state_vectors.json',encoding='utf-8'))\nv=d['vectors']\nprint('vectors type',type(v).__name__, len(v))\nif isinstance(v,dict):\n    for k in list(v)[:5]: print(' sample key',k, json.dumps(v[k])[:300])\nelse:\n    print(json.dumps(v[0])[:500])\n\""}
~~~~

Output:

~~~~
vectors type dict 11
 sample key default_round [{"label": "static_default_row_0x14793b880", "expected_internal_level": 0, "expected_fam_table_level": 0, "expected_fam_alcohol_max": 10, "expected_reroll_cost_base_override": 0, "expected_alcohol_max_mult_1_0": 10, "expected_alcohol_max_mult_1_5": 15}]
 sample key difficulty_selection [{"manager_present": true, "manager_level_count": 5, "game_level_index": 1, "hard_flag": false, "expected_hard": false}, {"manager_present": true, "manager_level_count": 5, "game_level_index": 2, "hard_flag": false, "expected_hard": false}, {"manager_present": true, "manager_level_count": 5, "game_l
 sample key level_data [{"manager_present": true, "manager_level_count": 5, "one_based_index": -2147483648, "expected_level_index": 0}, {"manager_present": true, "manager_level_count": 5, "one_based_index": -1, "expected_level_index": 0}, {"manager_present": true, "manager_level_count": 5, "one_based_index": 0, "expected_
 sample key round_selection [{"level_index": 1, "requested_round": -2147483648, "expected_internal_level": 0, "expected_fam_table_level": 0, "expected_fam_alcohol_max": 18, "expected_reroll_cost_base_override": 0, "expected_cost_base": 10}, {"level_index": 1, "requested_round": -5, "expected_internal_level": 0, "expected_fam_t
 sample key single_lookup [{"level_index": 0, "item_id": 0, "expected": -1}, {"level_index": 0, "item_id": 1, "expected": -1}, {"level_index": 0, "item_id": 2, "expected": -1}, {"level_index": 0, "item_id": 3, "expected": -1}, {"level_index": 0, "item_id": 4, "expected": -1}, {"level_index": 0, "item_id": 5, "expected": -1},

~~~~


## 88. ASSISTANT (seq 1148, 2027-01-01T02:51:40Z)

### Reasoning

Determinism PASS. Good.

Now let's find where `import_profile` calls `regenerate_assignments` (line maybe 720-760). Read search_runtime.cpp around line 720-780. Also confirm export_profile constructs soul_assignments from vector. Let's read lines 360-400 and 730-775.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_runtime.cpp | Select-Object -Skip 350 -First 100; Write-Output '=== import tail ==='; Get-Content src\\gameplay\\search_runtime.cpp | Select-Object -Skip 690 -First 90"}
~~~~

Output:

~~~~
    bool drinker_ready, bool flag_1f2, bool flag_213) {
  search::NativeAlcoholRule rule;
  // Native drinkerStatus+0x124 is int32; r04 keeps alcohol as a double. C++
  // truncation toward zero matches the signed idiv input assumption.
  rule.alcohol_current = static_cast<int>(player_alcohol_);
  rule.denominator = catalog_->main.search_available_count_denominator;
  rule.max_search_count = catalog_->main.max_search_available_count;
  auto out = search::native_on_update_alcohol(rule, max_search_count_,
                                              remaining_search_count_, flag_1f2,
                                              flag_213, drinker_ready);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::reduce_search_count() {
  auto out = search::native_reduce_search_count(
      remaining_search_count_, state_.skip_next_search_cost_reduction);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::clear_search_count() {
  auto out = search::native_clear_search_count(remaining_search_count_);
  state_.search_available_count = remaining_search_count_;
  return out;
}

bool SearchRuntime::can_resume_from_save(int native_save_version) const {
  // The runtime instance was created from / imported a save, so save_present is
  // true here; callers validating a raw save before import use
  // search::native_can_resume_from_save directly.
  return search::native_can_resume_from_save(
      true, native_save_version, state_.search_active || state_.suspended_search);
}

std::vector<std::string> SearchRuntime::assigned_souls_at(std::string_view spot_short) const {
  std::vector<std::string> out;
  for (const auto& assignment : soul_assignments_) {
    if (assignment.spot_id == spot_short) out.push_back(assignment.soul_id);
  }
  return out;
}

const dg::save::RabbitAssignment* SearchRuntime::rabbit_assignment_for_spot(
    std::string_view spot_short) const {
  for (const auto& assignment : rabbit_assignments_) {
    if (assignment.spot_name == spot_short) return &assignment;
  }
  return nullptr;
}

search::InteractAvailability SearchRuntime::evaluate_spot(std::string_view spot_short) const {
  return search::evaluate_spot_availability(*catalog_, state_, spot_short);
}

search::SoulAvailability SearchRuntime::evaluate_soul(std::string_view soul_id) const {
  const auto* soul = catalog_->find_soul(soul_id);
  if (soul == nullptr) {
    search::SoulAvailability out;
    out.reasons.push_back("unknown_soul");
    return out;
  }
  return search::evaluate_soul_availability(*catalog_, state_, *soul, rule_hooks_);
}

search::CompletionStatus SearchRuntime::completion() const {
  return search::compute_completion(*catalog_, state_);
}

ProgressSnapshot SearchRuntime::progress() const {
  ProgressSnapshot out;
  out.completion = completion();
  out.game_level = state_.game_level;
  out.current_round_index = state_.current_round_index;
  out.level_win_count = state_.level_win_count;
  long long wins = 0;
  for (const auto& kv : each_round_win_counts_) {
    if (kv.second > 0) wins += kv.second;
  }
  out.wins_total = static_cast<int>(
      std::min<long long>(wins, static_cast<long long>(kMaxCounter)));
  long long acquisitions = 0;
  for (const auto& entry : state_.acquired_soul_counts) {
    if (entry.second > 0) acquisitions += entry.second;
  }
  out.soul_acquisitions_total = static_cast<int>(
      std::min<long long>(acquisitions, static_cast<long long>(kMaxCounter)));
  out.endings_achieved = static_cast<int>(state_.endings_achieved.size());
  out.soul_assignments = static_cast<int>(soul_assignments_.size());
  out.rabbit_assignments = static_cast<int>(rabbit_assignments_.size());
  out.remaining_search_count = remaining_search_count_;
  out.max_search_count = max_search_count_;
  out.skip_next_search_cost_reducti
... [truncated 4606 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Select-String -Path src\\gameplay\\search_runtime.cpp -Pattern 'void SearchRuntime::note_soul_acquired|note_rabbit_found|SearchRuntime::SearchRuntime' -Context 0,25 | Select-Object -First 6 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PostContext -join \"`n\"); '---' }"}
~~~~

Output:

~~~~
L276: SearchRuntime::SearchRuntime(const search::Catalog& catalog, RuntimeOptions options,
                             RuntimeHooks hooks)
    : catalog_(&catalog),
      options_(std::move(options)),
      runtime_hooks_(std::move(hooks)),
      draw_rng_(options_.draw_seed) {
  options_.recent_soul_history_limit =
      clamp_int(options_.recent_soul_history_limit, 0, search::kNativeRecentSoulCap);
  // Fresh runtime equals importing a default (all-zero) ProfileSave: seeds
  // gameLevel 1, initial drinks and deterministic assignments.
  import_profile(dg::save::default_profile_save());
}

std::string_view SearchRuntime::intern(const std::string& value) {
  // std::set references/pointers are stable across inserts and never erased.
  const auto it = string_pool_.insert(value).first;
  return std::string_view(*it);
}

void SearchRuntime::set_rule_hooks(search::RuleHooks hooks) {
  rule_hooks_ = std::move(hooks);
}

void SearchRuntime::set_runtime_hooks(RuntimeHooks hooks) {
  runtime_hooks_ = std::move(hooks);
}
---
L933: void SearchRuntime::note_soul_acquired(const std::string& soul_id) {
  // The host acquire path (search::acquire_soul) already increments the
  // authoritative SearchState acquired_soul_counts map (>0) and appends the
  // id old->new to recent_acquired_soul_ids (duplicates kept, native cap 5).
  // Do NOT double-count or reorder. The runtime option can only reduce the
  // native cap [0, 5] (0 clears recent history after an acquisition).
  const int limit = options_.recent_soul_history_limit;
  auto& recent = state_.recent_acquired_soul_ids;
  if (static_cast<int>(recent.size()) > limit) {
    recent.erase(recent.begin(),
                 recent.begin() +
                     (static_cast<int>(recent.size()) - limit));
  }
  (void)soul_id;
}

void SearchRuntime::note_rabbit_found(const std::string& canonical_spot, bool memo_shown) {
  rabbit_spot_name_ = canonical_spot;
  rabbit_found_ = true;
  for (auto& assignment : rabbit_assignments_) {
    if (assignment.spot_name == canonical_spot) {
      // Native bFound == true (discovered) maps to r04 face_down == false.
      assignment.face_down = false;
      break;
    }
  }
---
L949: void SearchRuntime::note_rabbit_found(const std::string& canonical_spot, bool memo_shown) {
  rabbit_spot_name_ = canonical_spot;
  rabbit_found_ = true;
  for (auto& assignment : rabbit_assignments_) {
    if (assignment.spot_name == canonical_spot) {
      // Native bFound == true (discovered) maps to r04 face_down == false.
      assignment.face_down = false;
      break;
    }
  }
  if (memo_shown) has_acquired_rabbit_memo_ = true;
}

// ---------------------------------------------------------------------------
// Session flows
// ---------------------------------------------------------------------------

search::ContinueSearchResult SearchRuntime::continue_search() {
  auto result = search::continue_search(*catalog_, state_, rule_hooks_);
  record(result.events);
  return result;
}

search::StartSearchOutcome SearchRuntime::start_search_from_lose() {
  auto result = search::start_search_from_lose(*catalog_, state_);
  record(result.events);
---
L1000:       note_rabbit_found(std::string(spot->spot_short),
                        event_has_type(out.events, search::EventType::RabbitMemoShown));
    }
  } else if (out.flow == search::InteractionFlow::FamRoomDocuments) {
    // Parameterless dispatch chooses choice 1 (Read) in g03.
    fam_room_documents_read_ = true;
  } else if (out.flow == search::InteractionFlow::FamRoomExit) {
    // Parameterless dispatch chooses choice 1; consume pending morning talk.
    if (has_morning_exit_event(out.events)) state_.fam_room_morning_talk = false;
  }
  return out;
}

search::SoulSpotOffers SearchRuntime::souls_available_at_spot(std::string_view spot_short) {
  auto out = search::souls_available_at_spot(*catalog_, state_, spot_short, rule_hooks_);
  record(out.events);
  return out;
}

search::SoulPoolResult SearchRuntime:
... [truncated 1084 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content docs\\parity_playthrough.md | Select-Object -Skip 238 -First 70"}
~~~~

Output:

~~~~
diagnostics only). `record` can wrap any emitter command to require identical
valid traces across runs.

`tools/parity/import_original_capture.py` + `analysis/parity/
p20_original_goldens.json` + `tools/parity/goldens/originals/{p02,p49}/*.jsonl`
(helper agent-1, merged with 11 tests) transcribe the committed p02/p49
original capture evidence into `source: "original"` goldens. They do not
contain audio records (the original captures have none) and are not a golden
for this port trace; they document what the original evidence does and does
not cover.

Helper acceptance/integration audits are rerun against this branch:

- `tools/parity/p20_agent9_host_integration_check.py` (helper agent-9; updated
  for the recovered p73 save layout): all 10 checks PASS on two fresh runs
  (audio/video/UI provenance, boot prefix, determinism, linkage, p14 schema,
  p20 profile, p20 trace tool, save/load); evidence in
  `analysis/parity/p20_agent9_host_integration.json`.
- `tools/qa/p20_agent35_acceptance_audit.py` (helper agent-35; updated for
  `dg_save` linkage and p73 GVAS/INI files and the merged p86 scoring slice):
  self-test PASS, deliverables/recovered/trace/schema hard checks PASS; its
  remaining items are the explicitly documented gaps in section 7
  (`eventscript_vm_not_linked`, no post-title `input` records, hand-authored
  stage transitions at fixed tick bases, growth-transition result inputs,
  audio cue projection scope, original golden gate status); evidence in
  `analysis/parity/p20_agent35_acceptance_audit.json`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` (helper agent-47) with
  `--session-trace-hash f142f4eacaa64e57`: 79/79 checks PASS on the merged
  trace; `tools/parity/p20_agent31_acceptance.py run` with the
  `dg_playthrough.exe` runner: PASS on two fresh runs (identical trace sha256
  `8b579471...`), evidence in
  `analysis/parity/p20_agent31_full_run_acceptance.json`.

## 6. Tests

- `tests/playthrough/test_playthrough.cpp` (`dg_playthrough_tests`):
  `playthrough.compose_full_flow` checks structure, canonical ordering,
  monotonic ticks, all ten screens, save/load digest records, the 14 audio
  cue records and exact per-cue counts, summary counters, non-empty GVAS/INI
  save files on disk and determinism (identical trace text/sha256 and save
  bytes) across two runs; `playthrough.option_validation` checks that a
  missing repo root fails with a non-empty error.
- `dg_playthrough_cli` (ctest): runs the binary end-to-end and matches
  `ok=1 records=732 body_records=730 .* final_screen=load`.
- `tests/parity/test_p20*.py` (150 tests, 1 skipped): helper tooling
  (trace tool, import capture, agent-9 host integration, agent-21 reference
  flow, agent-31 acceptance, agent-47 scoring flow, etc.).
- Full host matrix on the merged branch: `ctest --test-dir build-p20 -j 4
  --output-on-failure` = **185/185 passed**.

## 7. Limitations

Confirmed limits, stated explicitly so nothing here is read as more than it is:

1. **No original full playthrough capture exists.** The committed original
   evidence (p02/p49 captures, `analysis/rev/captures`) covers boot/title,
   menu, bar_round, search, result, pause/settings with screenshots and inputs,
   but no audio records and no complete save/load digest pair. This trace is a
   port reference trace (**not a capture**, not an original-game capture);
   parity against original goldens is bounded by that evidence and is not
   claimed here. The p14 original-golden gate remains reference-only
   (`gate=false`).
2. **No pixels.** The playthrough emits structural `ui` records (mounted
   layouts, bound widget text) from the extracted layouts; it does not render
   frames or capture screenshots. Screenshot parity is owned by p88.
3. **EventScript VM not linked; audio cue projection instead of VM playback.**
   `dg_playthrough_core` does not link `dg_event_runtime`/`dg_story` (the
   recovered EventScript VM), which is
... [truncated 183 chars]
~~~~


## 89. SYNTHETIC (seq 1166, 2027-01-01T02:51:43Z)

<background-result kind="shell" id="sh_2cf225e6900172XCtQrxExvcgu" state="completed" command="cd C:\dgps4-a44\work; cmake --build par07_a44_build -j 8 2>&1 | Select-Object -Last 15">
[432/447] Linking CXX executable bin\dg_boot_harness_tests.exe
[433/447] Linking CXX executable bin\dg_replay_runtime_input_tests.exe
[434/447] Linking CXX executable bin\dg_device_markers_tests.exe
[435/447] Linking CXX executable bin\dg_ps4_state_telemetry_tests.exe
[436/447] Building CXX object tests/p20_edge_flows/CMakeFiles/dg_p20_edge_flows_tests.dir/test_p20_edge_flows.cpp.obj
[437/447] Linking CXX executable bin\dg_ps4_window_fallback_tests.exe
[438/447] Linking CXX executable bin\dg_perf_tests.exe
[439/447] Linking CXX executable bin\dg_p20_edge_flows_tests.exe
[440/447] Linking CXX executable bin\dg_ps4_entry_real_flow_tests.exe
[441/447] Linking CXX executable bin\dg_ps4_runtime_entry_flow_tests.exe
[442/447] Linking CXX executable bin\dg_ps4_runtime_real_flow_tests.exe
[443/447] Linking CXX executable bin\dg_ps4_runtime_engine_tests.exe
[444/447] Linking CXX executable bin\dg_playthrough_tests.exe
[445/447] Building CXX object tests/runtime_app/CMakeFiles/dg_runtime_app_tests.dir/test_runtime_app.cpp.obj
[446/447] Linking CXX executable bin\dg_runtime_app_tests.exe

</background-result>


## 90. ASSISTANT (seq 1167, 2027-01-01T02:51:43Z)

### Reasoning

Full build completed 447 steps successfully (exit presumably 0). Now run full ctest 198 tests on candidate build. Agent-12 reported 198/198 on similar merge; let's run ourselves. Use `ctest --test-dir par07_a44_build --output-on-failure -j 8` with timeout 900s. Could be a few minutes. Run in background? Let's run foreground with timeout 600000 (10 min max) maybe it completes ~1-3 min. Use background to continue other work. Let's launch background.

Meanwhile run targeted p20 checks that need full build:
- `python tools/parity/p20_agent9_host_integration_check.py --repo . --playthrough-exe C:\...\bin\dg_playthrough.exe --boot-harness-exe C:\...\bin\dg_boot_harness_cli.exe --work-dir C:\...\work\par07_a44_agent9 --build-dir C:\...\par07_a44_build --out ...` maybe needs `--trace-tool`. Let's check if `dg_boot_harness_cli.exe` exists in bin. Run agent9 check fresh candidate (it may expect old golden? Agent-12 said agent9 PASS 10/10; let's verify ourselves).
- `python tools/qa/p20_agent35_acceptance_audit.py --binary ... --work-dir?` check help. Agent-12 said agent35 fails only deliverables.reference_trace_and_golden; could run if fast. Let's check help and maybe run.
- `python tools/parity/p20_agent31_acceptance.py` help.
- Run `dg_playthrough_cli` ctest? Full ctest covers.
- Run `dg_save_tests`, `dg_save_bcs_tests`, `dg_persistence_tests` standalone to get counts. Full ctest will show pass but standalone gives counts. Let's run standalone executables in parallel (they're quick). Need working directory? Tests probably locate fixtures via compiled path or env var; ctest sets working dir. Running from build dir maybe okay. Use ctest targeted instead to get proper environment:
  `ctest --test-dir par07_a44_build -R "^(dg_save_tests|dg_save_bcs_tests|dg_persistence_tests|dg_playthrough_tests|dg_playthrough_cli|dg_p20_edge_flows_tests)$" --output-on-failure -V` maybe output counts. Full ctest running in parallel uses same build dir but read-only; fine but avoid concurrent ctest conflicts? Running two ctests simultaneously in same build dir could conflict on Testing/Temporary/LastTest.log? Better wait for full ctest or run standalone exes directly with cwd build dir.

Let's launch full ctest in background, and run agent9 check (uses separate work dir) plus inspect standalone test executables help? Running exes directly should be fine. Let's check `dg_save_tests.exe` output with cwd `par07_a44_cand` maybe test fixtures resolved relative to source root compile definitions? Agent p73 tests may use `DG_SAVE_FIXTURE_DIR` compile definition absolute candidate path; so running from anywhere okay. Let's run direct and see.

Also run `python tools\parity\p20_agent9_host_integration_check.py` after build.

Let's do:
1. Background full ctest (log to work\par07_a44_ctest.log maybe via `Tee-Object`? shell captures output; just run command and retrieve when notified).
2. Direct test exes: `par07_a44_build\bin\dg_save_bcs_tests.exe`, `dg_save_tests.exe`, `dg_persistence_tests.exe`, `dg_playthrough_tests.exe`, `dg_p20_edge_flows_tests.exe`; capture last 15 lines each. Could run sequentially in one command.
3. Agent9 host integration check with full build.

Let's check bin filenames first quickly? We know dg_playthrough.exe etc. and full build created dg_boot_harness_cli.exe likely. Use `Test-Path`. Let's just run.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a44\\work; ctest --test-dir par07_a44_build --output-on-failure -j 8 2>&1 | Tee-Object -FilePath par07_a44_ctest.log | Select-Object -Last 25; Write-Output \"ctest_rc=$LASTEXITCODE\"", "timeout": 900000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2cf292679001NAE8U3VMCg3km9).
PID: 2352
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\7eda83fd1349e23470b8d1fb48af058862ce22fe\sh_2cf292679001NAE8U3VMCg3km9.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_build\\bin; foreach ($t in 'dg_save_bcs_tests.exe','dg_save_tests.exe','dg_persistence_tests.exe','dg_playthrough_tests.exe','dg_p20_edge_flows_tests.exe') { Write-Output \"=== $t ===\"; if (Test-Path $t) { & \".\\$t\" 2>&1 | Select-Object -Last 8; Write-Output \"rc=$LASTEXITCODE\" } else { Write-Output 'MISSING' } }", "timeout": 300000}
~~~~

Output:

~~~~
=== dg_save_bcs_tests.exe ===
[PASS] version_and_envelope_refusals (64 checks)
[PASS] corrupt_and_typed_mismatch_errors (44 checks)
[PASS] game_user_settings_gvas (74 checks)
[PASS] settings_ini_roundtrip_and_typed (69 checks)
[PASS] settings_ini_new_and_errors (82 checks)
[PASS] enum_spellings (27 checks)
[PASS] paths_host_ps4_and_overrides (40 checks)
bcs_save tests: 693 checks, 0 failures
rc=0
=== dg_save_tests.exe ===
[PASS] ProfileSaveRoundTripAndValidation
[PASS] ProfileSaveV1Migration
[PASS] ChallengeSaveRoundTripAndValidation
[PASS] SystemSaveRoundTripAndValidation
[PASS] AchievementsSaveRoundTripAndValidation
[PASS] PathLayoutsAndPs4Selection

Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
rc=0
=== dg_persistence_tests.exe ===
[  OK  ] boot_flow_preserves_newer_system_save_through_error_retry
[ RUN  ] boot_flow_skips_logo_but_asks_for_language
[  OK  ] boot_flow_skips_logo_but_asks_for_language
[ RUN  ] boot_flow_honors_boot_config_default_language
[  OK  ] boot_flow_honors_boot_config_default_language
[ RUN  ] boot_adapter_direct_save_never_persists_language_without_flag
[  OK  ] boot_adapter_direct_save_never_persists_language_without_flag
Summary: 25/25 tests passed, 0 failed checks
rc=0
=== dg_playthrough_tests.exe ===
[ RUN      ] playthrough.compose_full_flow
[       OK ] playthrough.compose_full_flow
[ RUN      ] playthrough.option_validation
[       OK ] playthrough.option_validation
[==========] 2 test(s) run, 0 failed
rc=0
=== dg_p20_edge_flows_tests.exe ===
[       OK ] p20_edge.boot_boot_state_adapter_language_ownership
[ RUN      ] p20_edge.pause_confirm_embedded_readonly_and_settings_cancel
[       OK ] p20_edge.pause_confirm_embedded_readonly_and_settings_cancel
[ RUN      ] p20_edge.search_counters_resume_and_persisted_level_advance
[       OK ] p20_edge.search_counters_resume_and_persisted_level_advance
[ RUN      ] p20_edge.boot_harness_persistence_replay_deterministic
[       OK ] p20_edge.boot_harness_persistence_replay_deterministic
[==========] 5 test(s) run, 0 failed
rc=0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Test-Path C:\\dgps4-a44\\work\\par07_a44_build\\bin\\dg_boot_harness_cli.exe; python tools\\parity\\p20_agent9_host_integration_check.py --repo . --playthrough-exe C:\\dgps4-a44\\work\\par07_a44_build\\bin\\dg_playthrough.exe --boot-harness-exe C:\\dgps4-a44\\work\\par07_a44_build\\bin\\dg_boot_harness_cli.exe --work-dir C:\\dgps4-a44\\work\\par07_a44_agent9 --build-dir C:\\dgps4-a44\\work\\par07_a44_build --out C:\\dgps4-a44\\work\\par07_a44_agent9.json 2>&1 | Select-Object -Last 20; Write-Output \"agent9_rc=$LASTEXITCODE\"", "timeout": 300000}
~~~~

Output:

~~~~
True
PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 records=733
agent9_rc=0

~~~~


## 91. ASSISTANT (seq 1185, 2027-01-01T02:52:08Z)

### Reasoning

Great. Agent9 check PASS 10/10 with fresh trace sha 47417b66 records=733. Note it apparently doesn't compare against committed golden; good.

Now we need wait for full ctest background to finish. Meanwhile we can start drafting report content and gather exact line numbers/hashes for citations. Also maybe run p20_agent35_acceptance_audit against fresh build to confirm its failure modes/scope. Let's check help and maybe run. It might take a couple minutes; could run after ctest or concurrently? It runs binary twice in temp dir; fine. But maybe not needed; agent-12 already reported. For P07-C our focus is GameData/p20 delta; the key verification tools are p20_trace_tool validate/check-golden, run_parity validate, agent9, agent47, ctest. Agent35 might also be valuable to see stale pins and deliverable failure. Let's inspect help first.

Also run `python tools\parity\run_parity.py validate` fresh we did. Could validate golden against committed golden? done. Maybe run `python tools\qa\p20_agent35_acceptance_audit.py` with built binary and work dir if easy. Let's check help quickly.

Also inspect `reports/helpers/par06-agent-12.md` if accessible from origin branch or candidate? It may not be merged. Since our row overlaps, it's good to acknowledge peer independent result; we can check if `reports/helpers/par06-agent-12.md` exists in candidate working tree (probably not; different branch). On repo main? Maybe not merged yet. We can skip; our evidence stands alone. But we might mention our result independently corroborates agent-12's reported P06-A findings (from fleet chat background). Fine.

Let's now think carefully about verdict and fix scope:

**P07-C findings:**

1. **Reproduction (deterministic) on candidate `a520f1f1`**:
   - Build: CMake Release Ninja, g++? Actually `C:/mingw64/bin/c++.exe` version? Need check version maybe `C:/mingw64/bin/c++.exe --version`. Earlier summary: `C:/mingw64/bin/gcc.exe`/`c++.exe`; agent-12 used g++ 15.2.0; check ours via command. Build 447/447 steps success. Candidate worktree detached at a520f1f10b4615923f5560f90e2937974afea171.
   - Run twice: fresh trace 733 records (body 731), 99,258 B, sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, final tick 2674, final screen load; runs identical (`determinism` PASS runs=2 identical=true).
   - Fresh GameData.sav 4,623 B sha256 `7d65aa32...`; SystemData 1,869 `d007c2b8...` unchanged; settings 464 `e57b3c0a...` unchanged.
   - Fresh trace line 725 save GameData, 729 load GameData, 733 summary (1-based). Lines 724/728/732 in fresh are state save_profile (724), state load_profile (728), save_load_verified event (732) because old line 724/728/732 were save/load/summary in 732-record golden.

2. **Old golden provenance**:
   - Committed golden `analysis/parity/p20_full_playthrough.trace.jsonl` on candidate a520f1f1 is still 732 records / 99,102 B / sha `8b579471...`, lines 724 save GameData (5752 / 7a3a1ba2), 728 load GameData, 732 summary (5752, session_entries 559, session_trace_hash f142f4ea, records 732).
   - Rebuilt pre-p87/p16 commit `48388701` (p20 base) in detached worktree using same toolchain: `dg_playthrough` produced trace byte-identical to committed golden sha `8b579471...`, GameData 5,752 B sha `7a3a1ba2...`, SystemData/settings same. So committed golden is a genuine stale artifact from before p16 native placement and p87 level runtime merges, not an artifact of current build nondeterminism.

3. **GameData.sav delta explanation (verified byte-level)**:
   - GVAS typed codec (`tools/gameplay/bcs_save_codec.py`) loads both old and fresh (`class=/Script/Bacchus.BCS_SaveGame`, SaveDataVersion 3, 46 top-level fields, 0 unknown fields, typed+generic roundtrip OK).
   - Top-level field-by-field diff: only `SearchState` differs; within SearchState only `SoulAssignments` differs: old 12 entries -> fresh 3 entries. All other SearchState scalar fields (bInProgress=true, bWin=false, RemainingSearchCount=3, MaxSearchCount=4, PlayerAlcohol=0, FamAlcohol=0, bFamRoomDocumentsRead=false, bBarDrinkUsed=false, RabbitSpotName=RabbitBarTable, bRabbitFound=true) and 8 RabbitAssignments identical.
   - Old 12: 5 fixed-host entries (WallMirror GOLD01, WallMirror SILVER01, ToiletMirror ICE01, ICE02, ICE03) + 7 plain weighted (Gramophone PRIDE03, GramophoneBox ORDER01, PaintingRight LUST03, PaintingLeft GLUTTONY02, Armor ENVY01, CounterShelf GREED04, FamWallet ENVY03). Matches old pre-p16 host builder in commit 48388701 (`git show 48388701:src/gameplay/search_runtime.cpp`): fixed souls + shuffled pool across all plain spots.
   - Fresh 3: PaintingRight->SOULS_UNIQUE_GREED01, PaintingLeft->SOULS_UNIQUE_PRIDE01, Armor->SOULS_UNIQUE_CHARITY01.
   - Byte-level proof sole diff: swap `SearchState.SoulAssignments` between old/fresh typed docs and re-serialize with codec: old->fresh yields exact fresh bytes sha `7d65aa32...` len 4623; fresh->old yields exact old bytes sha `7a3a1ba2...` len 5752. So the owner's "SoulAssignments 12->3 only" claim is confirmed exactly, and -1129 bytes is entirely that array reduction.
   - Note: owner said candidate pinned 2c594d42; our fresh run on a520f1f1 same trace hash 47417b66 as reported, so no change introduced by p93 merges ee2d4d54/d8d0a25f/35e15dee/a520f1f1. We may mention built at a520f1f1 (current p95 head); pinned 2c594d42 behavior identical per deterministic output hash matching owner's reported value. Maybe we didn't run 2c594d42 ourselves fresh? Earlier season summary says `work\p95_a44_build\tests\playthrough\cli_out\save_state\GameData.sav` 4,623 B from earlier 2c594d42 build, but no trace hash? Owner reported fresh candidate trace 47417b66 at 2c594d42 in chat. We ran a520f1f1. Good to state we ran a520f1f1 current head; no file differences relevant from 2c594d42 to a520f1f1 (p93 merge/release metadata only). Could verify diff `git diff 2c594d42 a520f1f1 -- src tools tests analysis` shows only p93/release docs? Let's check quickly maybe to claim no runtime changes between pinned and head. Useful. Run `git diff --stat 2c594d42 a520f1f1 -- src tools analysis tests`. Let's do that later.

4. **Against original behavior for SoulAssignments**:
   - Original shipping exe sha `9c657b78...` (verified on cache): raw static probes run against actual original exe:
     - `tools/rev/p16_agent28_search_provenance_probe.py --exe original --check --quiet` rc 0; JSON 81/81 checks pass (Callers ByWin dl=1 / ByLose dl=0 -> 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments 0x144e2c080).
     - `tools/rev/p16_agent39_level_data_probe.py --exe original --repo-root . --check --quiet` rc 0; existing evidence checked 122/122 checks all_ok=true; recovered CDO defaults `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates={8,7,3,9}` (offsets +0x58/+0x5c/+0x60/+0x68 from CDO ctor 0x144de6870); cooked DA_GameLevel_01..05 omit these fields, so effective all levels inherit CDO 3/80/{8,7,3,9}.
     - `src/gameplay/search_native_placement.cpp` + `search_runtime.cpp` implement recovered pipeline; default state (level 1 phase 0, seed low32 0x5245475231380001 = 0x31380001, param3=1 for None) produces exactly those 3 entries. `tests/gameplay/test_search_runtime.cpp` lines ~200-215 asserts `PaintingRight/GREED01`, `PaintingLeft/PRIDE01`, `Armor/CHARITY01`; `reports/helpers/p16-agent-28.md` lines 60-61 documents default probe same 3 entries; `gameplay.search_runtime` ctest passed (will verify in full ctest).
     - Old 12-entry list contradicts native draw limit: native pass 2 draws only `SoulDropCount=3` weighted uniques (and fixed specials only when eligibility satisfied; default level 1 phase 0 none); 12 entries included 5 fixed specials + 7 weighted across plain spots, which is the old host generator, not native behavior.
   - Original save fixtures captured from original build (p73) don't capture a dynamic populated SoulAssignments list with 3 entries; `bcs_savegame_search_state.sav` is capture-identical with empty assignments; `bcs_savegame_soul_array.sav` is capture-identical schema vector with placeholder {"None","None"} (wait manifest says capture-identical for soul_array too? manifest note says 8 of 11 .sav capture-identical; search_state/soul_array descriptions both say capture-identical; earlier p73 report said 8/11 = default, map int int, map name int, scalars, search_state, soul_array, system culture? Let's not overstate; we verified schema parses and fresh/old both typed roundtrip. We can cite save format original evidence from p73 report and `gen_bcs_fixtures.py --check` 14/14 OK. For assignment count, original evidence is native code + cooked CDO, not original captured save with populated array. Be transparent about that limitation: no original runtime capture with populated `SoulAssignments`; verification is via recovered native draw + cooked CDO defaults, which is stronger than fixture but still host-model.
   - Verdict for GameData delta: **EXPLAINED / FAITHFUL (host-scoped)** — fresh 3-entry save matches recovered native placement default; old 12 was pre-p16 host builder; sole byte delta proven.

5. **Other trace deltas (not just GameData)**:
   - Normalized body diff (strip data.seq): 9 diff hunks: 1 insertion, 6 Fam drink detail denominator changes, 2 GameData save/load digest/size changes. All other 729? old body 730 vs fresh 731; after accounting inserted + seq shift, only those.
   - Header evidence string: only `(559-entry reference trace hash f142f4eacaa64e57)` -> `(560-entry reference trace hash be9a6e1aeb039f74)`.
   - Inserted record fresh line 140 (tick 2571, event level_runtime, detail `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`, data.seq=10). Shifts all subsequent event seq +1.
   - 6 Fam drink event detail changes: old `/14` -> fresh `/6` at ticks 2575, 2580, 2585, 2590 (118/14->118/6), 2596, 2601; only actor=Fam events, Player remains `/14` (player alcohol max 14 unchanged). Wait there were 6 diffs: 1/14->1/6, 2/14->2/6, 3/14->3/6, 118/14->118/6, 2/14->2/6, 2/14->2/6. Yes 6 Fam drink events. Player `/14` events unchanged (lines 210, 296, 381, 575?, 669? those are Player; unchanged). Good.
   - Summary record old line 732 -> fresh line 733: records 732->733, body_records 730->731, event count 557->558, save_profile_bytes 5752->4623, save_profile_sha256 7a3a1ba2->7d65aa32, session_entries 559->560, session_trace_hash f142f4ea->be9a6e1a. All other counters equal (audio 14, input 39, save 8, score 4, state 74, ui 32, video 2, header 1; search log hash 6851bd110e522968 etc.).
   - Header evidence string updated to 560 entries hash be9a6e1a; line 732 save_load_verified event unchanged (profile_equal=true etc.).

6. **Original verification of p87 changes** (additional beyond owner's summary):
   - Cooked original raw `analysis/gameplay/extracted/data/game_levels.json` (sha d832d43a...) DA_GameLevel_01 Rounds[0] FamAlcoholMax=6; DA_GameLevel_01 base reroll cost 10 (`p87_fam_level_conformance.json` and native probe).
   - `analysis/gameplay/p87_agent43_level_state_vectors.json` source points to original exe sha 9c657b78..., level_data sha d832d43a..., and vectors; `analysis/gameplay/p87_agent39_level_cost_native.json` Unicorn real-body execution: 5 levels, 111 rounds, 875 vectors, mismatch_count=0; our rerun `python tools/rev/p87_agent39_level_cost_native.py` printed CHECK OK mismatch 0 against existing evidence sha 8a362f74... (byte-exact). Native functions GetRoundCostBase 0x144de6ab0, GetCurrentFamAlcoholMax 0x144df0df0 etc.
   - Code diff 48388701..a520f1f1 main_game_session.cpp removes hardcoded `ctx.fam_alcohol_max = 14` and uses recovered `current_fam_alcohol_max` -> 6 at level1 round1 and `get_round_cost_base` -> 10; adds level_runtime event. Old 14 was host setup, not original. Fresh values match original cooked/native data. Intoxication denominator in event detail is FamAlcoholMax (6) now; old 14 was stale hardcode.
   - So additional trace changes are faithful to original data, not a fresh regression; they also were introduced after p20 golden was frozen (p87 merge 534cdf28 / commit 168298e0).
   - `p87_fam_level_conformance.json` says level 1 round 1 fam_alcohol_max 6, reroll_cost_base 10. Good.

7. **Current gate status / verdict**:
   - Fresh trace passes `p20_trace_tool.py validate` PASS, `run_parity.py validate` VALID, determinism PASS, agent9 host integration PASS 10/10.
   - Committed golden check on fresh trace FAIL: `p20_trace_tool.py check-golden --trace fresh --golden analysis/parity/p20_trace_golden.json` rc1: errors trace_sha256, trace_bytes, records, record_counts event 557 vs 558, cues, save_load digest/matches. On committed old trace check-golden PASS (tautological).
   - `p20_agent47_scoring_flow_audit.py --trace fresh` FAIL 77/79: session.entries expected 559 got 560; session.trace_hash expected 9b591e95 (default P86 pin when no --session-trace-hash) got be9a6e1a. Note if run with `--session-trace-hash f142f4ea` still entries fail; proper update P86_SESSION_ENTRIES=560 and hash? Wait agent47 uses `P86_SESSION_TRACE_HASH = 9b591e95` default but docs call with `--session-trace-hash f142f4ea` on merged p20. With fresh, should pass `--session-trace-hash be9a6e1aeb039f74` and update entries constant to 560 (or dynamic). The tool hardcodes `P86_SESSION_ENTRIES=559` and default P86 trace hash 9b591e95 from p86 base. So fix scope includes updating `p20_agent47_scoring_flow_audit.py` constants/docs or passing new CLI arg? There's already `--session-trace-hash` option, no entries override. Should update P86_SESSION_ENTRIES 560 and maybe P86_SESSION_TRACE_HASH be9a6e1a? Actually P86 constants comment says p86 recovered pins 559 entries trace hash 9b591e95; merged p20 baseline is now 560/be9a6e1a. Update both constants and docs or add CLI flags for entries/ticks/hash. Agent-47 owner? This is fix scope for owner p95/p20 integrator.
   - Stale committed artifacts pin old values:
     - `analysis/parity/p20_full_playthrough.trace.jsonl` (732, 8b579471) — needs regeneration from fresh candidate trace.
     - `analysis/parity/p20_trace_golden.json` (2595 B old; proposed new golden generated by `p20_trace_tool.py golden --trace fresh --label p20.full_playthrough`: 2,597? Let's check size of proposed file. Agent-12 said proposed golden 2595 B sha 75341afa... Wait our proposed golden sha is `75341AFA11140AFF0DFFC0BC440C5B224604E93A5A7F62E469166DCC226D1574` matching agent-12's 75341afa prefix! Great corroboration. Let's check file size; run later. It differs only fields: records 733, trace_bytes 99258, trace_sha256 47417b66, record_counts/cues event 558, save_load GameData 4623/7d65aa32. So proposed golden JSON is 2595? Let's check len; maybe same 2595 bytes because hex hashes same length. We'll include sha256 75341afa... and size.
     - `docs/parity_playthrough.md` many stale values (732/730/99102/8b579471/5752/7a3a1ba2/559/f142f4ea/header literal 559-entry, lines 25-26, 32, 53, 141, 151-168, 207-226, 266, 282, 348 etc.).
     - `analysis/parity/p20_agent21_reference_flow_evidence.json` (entries 559) and `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines 585-586, 935-938, 943 (hardcoded 559/f142f4ea); note that agent21 reference flow may itself execute playthrough? Need check whether its bar_round expected entries must update to 560/be9a6e1a; yes likely.
     - `analysis/parity/p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent35_verification.json`, `p20_agent47_p86_scoring_flow_evidence.json`, `p20_agent9_host_integration.json` committed evidence artifacts containing old trace/GameData pins (regenerate via their tools after golden refresh).
     - `tools/parity/p20_agent47_scoring_flow_audit.py` constants P86_SESSION_ENTRIES 559, P86_SESSION_TRACE_HASH 9b591e95 (merged baseline f142f4ea in doc comment; update to 560/be9a6e1a or accept CLI). Wait agent47 tool's `P86_SESSION_TRACE_HASH` remains 9b591e95 because p86 base scenario differ? Let's determine whether fresh r15 scenario trace hash is be9a6e1a and entries 560; yes. The P86 constants were from pre-merge p86 standalone; docs say pass CLI `--session-trace-hash f142f4ea` for merged p20 baseline. So update doc/pass CLI to be9a6e1a and entries constant to 560; maybe default P86_SESSION_TRACE_HASH remains 9b591e95 for p86 standalone? Hmm fresh p86 base? `test_main_game_session_scenario.cpp` now probably asserts 560/be9a6e1a after p87? Let's check current test file pins. Search `be9a6e1a|560 entries|f142f4ea|9b591e95` in candidate tests/tools. Also p87 touched scenario test? Let's grep. This sharpens fix scope.
     - `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` row P93-11 mentions golden trace sha 8b579471/ctest 185/185/docs parity — stale pin to update too? Note that's in repo main docs; could mention p20/p93/p95 docs need refresh from new golden.
     - README/other docs? grep for 8b579471/732/5752 across docs/reports maybe many historical reports (should not rewrite historical task reports; only current docs/evidence/pins). We can report primary active pins.
   - Proposed fix scope: regenerate trace + golden + update docs/active evidence/tools constants; no production code change needed for GameData/trace deltas because fresh outputs are faithful/deterministic. Do NOT change p16 placement or p87 level runtime to revert to old values.
   - Verdict P07-C: `MISMATCH (stale golden/docs; behavior delta explained & verified against original; no production-code blocker; fix = regenerate pinned artifacts + update audit/evidence pins)`. The row asks "confirm fixed or report blocker". So report that GameData/trace delta root cause is fixed/faithful in candidate behavior, but **not yet fixed in repo golden/docs** → blocker to p20 gate acceptance until artifacts refreshed. Could label `PASS (delta explained, host-scoped) / BLOCKED (stale golden pins unchanged on candidate)` or `MISMATCH`. Owner wants truthful PASS/BLOCKED/MISMATCH verdict. I think verdict: **MISMATCH (stale golden; root cause verified faithful)**. Mention no remaining unknown/blocker on why delta exists; the "blocker" is stale golden/docs/evidence refresh required. Make clear GameData change itself is correct vs original (native CDO + probe 81/81, 122/122).
   - Original full reference trace/save digest limitation: no original full playthrough trace/save digests exist in repo (p14 original gate reference-only, docs lines 294-299, p02/p49 captures lack save digest/tick trace). So exact tick-by-tick equality against original cannot be claimed; our verification is recovered native exe + cooked data + p73 GVAS schema evidence. State as limitation/ORIGINAL_PARITY_GAP inherited. This is not newly introduced by P07-C.

8. **Tests**:
   - Direct built test executables on candidate a520f1f1:
     - dg_save_bcs_tests.exe: 693 checks, 0 failures (output shows tests; summary line).
     - dg_save_tests.exe: 31 tests, 1186 checks, 0 failures.
     - dg_persistence_tests.exe: 25/25 tests passed, 0 failed checks.
     - dg_playthrough_tests.exe: 2 tests, 0 failed.
     - dg_p20_edge_flows_tests.exe: 5 tests, 0 failed.
   - Full ctest 198 tests: pending result; will fill exact count (should be 198/198). Wait for background notification.
   - `gen_bcs_fixtures.py --check`: 14 fixtures checked, 0 failure(s).
   - bcs_save_codec roundtrip both fresh/old: generic+typed OK.
   - Original exe probes: p16_agent28 81/81, p16_agent39 122/122, p87 native CHECK OK 875 vectors 0 mismatches (evidence sha 8a362f74...).
   - Agent9 host integration PASS 10 checks, failed=[] skipped=[] gaps=[], trace_sha256=47417b66 records=733.
   - p20_trace_tool validate fresh PASS; run_parity validate VALID; determinism PASS; check-golden fresh FAIL (expected stale); check-golden proposed golden PASS.
   - agent47 fresh FAIL 77/79 (2 stale pin failures).
   - Maybe run agent35 acceptance audit; could add but not essential. Let's see if it's fast and what it reports. We can run after ctest? Agent35 may try to use `--binary`; inspect help first. Let's do that while ctest runs. Also check current test_main_game_session_scenario pins to sharpen report.

Let's run greps and help.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n -E 'be9a6e1a|f142f4ea|9b591e95|559 entries|560 entries|560|P86_SESSION_ENTRIES' -- tests/gameplay/test_main_game_session_scenario.cpp tests/gameplay/test_main_game_session_flow.cpp tests/gameplay/test_main_game_session_results.cpp tools/parity/p20_agent47_scoring_flow_audit.py docs/gameplay/session_controller.md | Select-Object -First 40; Write-Output '---build diff 2c594d42..a520f1f1 runtime---'; git diff --stat 2c594d42 a520f1f1 -- src tools tests analysis/parity docs/parity_playthrough.md | Select-Object -Last 12"}
~~~~

Output:

~~~~
docs/gameplay/session_controller.md:57:| `tests/gameplay/test_main_game_session_scenario.cpp` | Deterministic full-round golden (`560` trace entries, `32` ticks, hash `be9a6e1aeb039f74`, other seed `59fceb22cffdb6e5`; p87 adds the `level_runtime` line and recovered L1R1 FamAlcoholMax=6 denominators) |
docs/gameplay/session_controller.md:59:| `analysis/gameplay/r15_full_round_trace.txt` | Committed current merged reference trace (560 entries, hash `be9a6e1aeb039f74`, 33,305 bytes LF, SHA-256 `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`) |
docs/gameplay/session_controller.md:338:Observed merged p87+p95 output (LF bytes, header `scenario=full_round` + 560 entries +
docs/gameplay/session_controller.md:343:| Trace entries | 560 (`format_trace` lines) |
docs/gameplay/session_controller.md:345:| Trace hash (FNV-1a 64) | `be9a6e1aeb039f74` |
docs/gameplay/session_controller.md:346:| CLI file size / SHA-256 | 33,305 bytes / `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2` |
docs/gameplay/session_controller.md:347:| Seed 12345 hash | `59fceb22cffdb6e5` (same 560 entries/32 ticks, different text/hash) |
docs/gameplay/session_controller.md:353:p87+p95 CLI (`dg_gameplay_session_trace full_round`) to the 560-entry golden
docs/gameplay/session_controller.md:360:  flow, results, and scenario golden with 560 entries/32 ticks/hash
docs/gameplay/session_controller.md:361:  `be9a6e1aeb039f74`, seed sensitivity, all 57 transition counts.
tests/gameplay/test_main_game_session_scenario.cpp:84:    DG_CHECK_EQ(first.trace.size(), static_cast<std::size_t>(560));
tests/gameplay/test_main_game_session_scenario.cpp:85:    DG_CHECK_EQ(second.trace.size(), static_cast<std::size_t>(560));
tests/gameplay/test_main_game_session_scenario.cpp:89:    // rebind + p87 level runtime): 560 entries, 32 ticks. p87 adds the
tests/gameplay/test_main_game_session_scenario.cpp:92:    // 559-entry pre-p87 p20 golden f142f4eacaa64e57). p86 removed the synthetic
tests/gameplay/test_main_game_session_scenario.cpp:97:    DG_CHECK_EQ(first.trace_hash, std::string("be9a6e1aeb039f74"));
tests/gameplay/test_main_game_session_scenario.cpp:108:        "560|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?";
tests/gameplay/test_main_game_session_scenario.cpp:195:    DG_CHECK_EQ(other_seed.trace.size(), static_cast<std::size_t>(560));
tools/parity/p20_agent47_scoring_flow_audit.py:11:  p86 recovered pins (559 entries, 32 ticks, trace hash 9b591e95711a7b4e,
tools/parity/p20_agent47_scoring_flow_audit.py:14:  classification) the r15 golden is 559 entries / 32 ticks with trace hash
tools/parity/p20_agent47_scoring_flow_audit.py:15:  f142f4eacaa64e57 (seed 12345 => 559 / 9e84f08d4bc2958c); pass
tools/parity/p20_agent47_scoring_flow_audit.py:16:  ``--session-trace-hash f142f4eacaa64e57`` for that merged baseline.
tools/parity/p20_agent47_scoring_flow_audit.py:55:#  * tests/gameplay/test_main_game_session_scenario.cpp (559 entries, 32 ticks,
tools/parity/p20_agent47_scoring_flow_audit.py:56:#    trace_hash 9b591e95711a7b4e; seed 12345 -> 547 / 2107e5fbaadcf063)
tools/parity/p20_agent47_scoring_flow_audit.py:57:P86_SESSION_TRACE_HASH = "9b591e95711a7b4e"
tools/parity/p20_agent47_scoring_flow_audit.py:58:P86_SESSION_ENTRIES = 559
tools/parity/p20_agent47_scoring_flow_audit.py:263:              P86_SESSION_ENTRIES)
tools/parity/p20_agent47_scoring_flow_audit.py:482:             "pass the merged agent-44/p20 golden f142f4eacaa64e57 when the "
---build diff 2c594d42..a520f1f1 runtime---
 tests/ps4/test_p30_release_verifier.py       | 139 +++++++++
 tools/ps4/release_gate/verify_p30_release.py | 414 ++++++++++++++++++++++++++-
 2 files changed, 545 insertions(+), 8 deletions(-)

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\qa\\p20_agent35_acceptance_audit.py --help 2>&1 | Select-Object -First 35; Get-Item C:\\dgps4-a44\\work\\par07_a44_proposed_golden.json | Select-Object Length,FullName"}
~~~~

Output:

~~~~
usage: p20_agent35_acceptance_audit.py [-h] [--repo-root REPO_ROOT]
                                       [--binary BINARY] [--out OUT] [--json]
                                       [--work-dir WORK_DIR] [--trace TRACE]
                                       [--seed SEED] [--self-test]

Independent p20 (slice 1/4) evidence / acceptance audit - agent-35 helper.

options:
  -h, --help            show this help message and exit
  --repo-root REPO_ROOT
  --binary BINARY
  --out OUT
  --json
  --work-dir WORK_DIR
  --trace TRACE         audit an existing trace instead of running the binary
  --seed SEED
  --self-test

Length FullName
------ --------
  2595 C:\dgps4-a44\work\par07_a44_proposed_golden.json


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; C:\\mingw64\\bin\\c++.exe --version | Select-Object -First 1; cmake --version | Select-Object -First 1; ninja --version; python --version; git -C par07_a44_cand rev-parse HEAD; git -C par07_a44_old rev-parse HEAD"}
~~~~

Output:

~~~~
c++.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0
cmake version 3.31.6
1.13.2
Python 3.12.10
a520f1f10b4615923f5560f90e2937974afea171
4838870172f38f0925c02722a5799bccef1c88cc

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n -E '8b579471|7a3a1ba2|47417b66|7d65aa32' -- README.md docs analysis/parity tools/parity tests/playthrough tests/parity | Where-Object { $_ -notmatch 'p20_agent(35|31|9|47)|p20_trace_golden.json|p20_full_playthrough.trace.jsonl' } | Select-Object -First 60"}
~~~~

Output:

~~~~
docs/parity_playthrough.md:53:| `GameData` | `save_state/GameData.sav` (GVAS) | 5752 | `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | 2651 | 2671 |
docs/parity_playthrough.md:159:save_profile_sha256 7a3a1ba2...  save_settings_sha256 e57b3c0a...  save_system_sha256 d007c2b8...
docs/parity_playthrough.md:166:  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`.
docs/parity_playthrough.md:207:| `run1` | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | 99102 | 732 | 2674 | `load` |
docs/parity_playthrough.md:208:| `run2` | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | 99102 | 732 | 2674 | `load` |
docs/parity_playthrough.md:214:# VALID ... records=732 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=8b579471...
docs/parity_playthrough.md:217:# PASS ... sha256=8b579471... bytes=99102 records=732 covered=boot,title,menu,bar_round,search,result,pause,settings,save,load
docs/parity_playthrough.md:226:# PASS golden=p20.full_playthrough trace_sha256=8b579471...
docs/parity_playthrough.md:269:  `8b579471...`), evidence in

~~~~


## 92. SYNTHETIC (seq 1208, 2027-01-01T02:52:37Z)

<background-result kind="shell" id="sh_2cf292679001NAE8U3VMCg3km9" state="completed" command="cd C:\dgps4-a44\work; ctest --test-dir par07_a44_build --output-on-failure -j 8 2>&1 | Tee-Object -FilePath par07_a44_ctest.log | Select-Object -Last 25; Write-Output "ctest_rc=$LASTEXITCODE"">
        Start 194: dg_runtime_parity_trace_python_tests
187/198 Test #193: dg_runtime_cli_bad_flag ..........................................   Passed    0.02 sec
        Start 195: dg_perf_tests
188/198 Test #195: dg_perf_tests ....................................................   Passed    0.28 sec
        Start 196: dg_playthrough_tests
189/198 Test #186: dg_ps4_runtime_entry_flow_tests ..................................   Passed    1.10 sec
        Start 197: dg_playthrough_cli
190/198 Test #191: dg_runtime_cli_self_test .........................................   Passed    0.79 sec
191/198 Test #175: dg_boot_harness_tests ............................................   Passed    4.61 sec
        Start 198: dg_p20_edge_flows_tests
192/198 Test #197: dg_playthrough_cli ...............................................   Passed    0.79 sec
193/198 Test #194: dg_runtime_parity_trace_python_tests .............................   Passed    1.18 sec
194/198 Test #196: dg_playthrough_tests .............................................   Passed    0.89 sec
195/198 Test #171: dg_persistence_tests .............................................   Passed    7.25 sec
196/198 Test #198: dg_p20_edge_flows_tests ..........................................   Passed    1.66 sec
197/198 Test #173: dg_boot_slice_tests ..............................................   Passed    7.97 sec
198/198 Test #188: dg_runtime_app_tests .............................................   Passed    8.71 sec

100% tests passed, 0 tests failed out of 198

Label Time Summary:
platform    =   2.17 sec*proc (7 tests)
unit        =   2.17 sec*proc (7 tests)

Total Test time (real) =  34.81 sec
ctest_rc=0

</background-result>


## 93. ASSISTANT (seq 1209, 2027-01-01T02:52:37Z)

### Reasoning

Full ctest 198/198 passed. Great.

Now maybe run agent35 acceptance audit on fresh trace/binary to see failures scope; could be useful but our report already substantial. Still quick? Let's run `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary C:\dgps4-a44\work\par07_a44_build\bin\dg_playthrough.exe --work-dir C:\dgps4-a44\work\par07_a44_agent35 --out C:\dgps4-a44\work\par07_a44_agent35.json --json` maybe; timeout 300s. It runs binary twice; likely ~5-10s. Let's do it to see exact failed checks. Also maybe p20_agent31_acceptance.py run? Agent-35 enough.

Also check current `reports/helpers/par06-agent-12.md` from branch maybe not necessary. Our report will stand.

Let's run agent35 audit and maybe inspect its output summary.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; python tools\\qa\\p20_agent35_acceptance_audit.py --repo-root . --binary C:\\dgps4-a44\\work\\par07_a44_build\\bin\\dg_playthrough.exe --work-dir C:\\dgps4-a44\\work\\par07_a44_agent35 --out C:\\dgps4-a44\\work\\par07_a44_agent35.json 2>&1 | Select-Object -Last 25; Write-Output \"agent35_rc=$LASTEXITCODE\"; if (Test-Path C:\\dgps4-a44\\work\\par07_a44_agent35.json) { python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_agent35.json',encoding='utf-8'))\nprint('keys',list(d.keys())[:15])\nfor k in ['passed','failed','summary','result','checks','deliverables']:\n    if k in d:\n        v=d[k]\n        print(k, type(v).__name__, (len(v) if hasattr(v,'__len__') else v) if not isinstance(v,dict) else list(v.keys())[:8])\nif 'failed' in d and isinstance(d['failed'],list):\n    for f in d['failed'][:12]: print(' FAIL', str(f)[:250])\n\" }", "timeout": 300000}
~~~~

Output:

~~~~
  [PASS] recovered.module_linkage: missing_libs=[] forbidden=[] missing_includes=[]
  [PASS] recovered.no_cleanroom_or_placeholder_code: markers=[]
  [PASS] recovered.p86_scoring_conformance: synthetic_u08_coin_hook=False old_status_rows_pin=False status_rows=4 victory_coin=['base=0 coins=0 resolved=true unresolved='] expected_post_p86={'synthetic_hook': False, 'status_rows': 4, 'victory_c
  [PASS] run.binary_present: dg_playthrough.exe exists=True
  [PASS] run.deterministic: rc1=0 rc2=0 bytes1=99258 bytes2=99258 sha1=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 same=True
  [PASS] trace.audio_cues_resolve: audio=14 unresolved_manifest=[] unresolved_table=[]
  [PASS] trace.audio_projection_matches_table: expected=14 actual=14 mismatches=[] manifest_sha256_matches=True
  [PASS] trace.av_cue_table_regenerates: regenerates=True table_sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 regenerated_sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052
  [PASS] trace.canonical: errors=[]
  [PASS] trace.cue_types: counts={'input': 39, 'event': 558, 'audio': 14, 'video': 2, 'ui': 32, 'save': 8} missing=[]
  [PASS] trace.header_and_summary: source=port result=ok monotonic=True
  [PASS] trace.p14_schema_valid: errors=0
  [PASS] trace.save_load_digest_pairs: pairs=[{'slot': 'GameData', 'saves': [{'tick': 2651, 'sha256': '7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851', 'size': 4623, 'on_disk': True, 'disk_rel': 'save_state/GameData.sav'}
  [PASS] trace.screen_coverage: header=['boot', 'title', 'menu', 'bar_round', 'gameplay', 'search', 'result', 'save', 'load', 'settings', 'pause', 'video'] state=['bar_round', 'boot', 'gameplay', 'load', 'menu', 'pause', 'result', '
  [PASS] trace.video_assets_resolve: videos=[{'tick': 56, 'action': 'play', 'asset': 'T_PRERENDER_OP_EN', 'in_inventory': True}, {'tick': 2489, 'action': 'end', 'asset': 'T_PRERENDER_OP_EN', 'in_inventory': True}]
gaps=8
  - eventscript_vm_not_linked (high): dg_playthrough_core does not link dg_event_runtime/dg_story (EventScript VM). The p20 brief requires driving the flow using recovered EventScript/gameplay/UI/save/input/AV cue logic; only gameplay_ses
  - post_title_stages_have_no_input_records (medium): all 39 input records belong to the boot_harness prefix (tick < 2550); menu/bar_round/search/result/save/load stages are scripted module calls with no input records and no interactive wiring.
  - hand_authored_stage_transitions (medium): 6 state 'replace' records from tick 2550 onward are emitted by the playthrough composition at fixed tick bases rather than produced by one recovered state machine; stages run as independent scenarios 
  - growth_transition_inputs (low): result growth_transition bind event tick=2630 uses total_xp_before=0 xp_granted=0 level=1->1 status_rows=4 bound=37 (scenario inputs mirroring the r15 GameOver trace, where the loss round granted 0 xp
  - save_format_p73_host_payload (low): save/load stage writes the recovered p73 serializers: GVAS BCS_SaveGame (GameData.sav), GVAS BCS_SystemSaveGame (SystemData.sav) and BCS_GameUserSettings INI (GameUserSettings.ini); files are re-read 
  - audio_cue_semantics_scope (medium): 14 audio records emitted from recovered p13 unconditional direct PlaySE/PlayBGM commands of scripts executed by the r15 scenario (see analysis/parity/p20_av_cue_table.json); emitted at script dispatch
  - original_golden_gate_status (medium): original p02/p49 goldens in the p14 corpus are reference-only (gate=false); no port trace is diff-gated against an original golden.
  - docs_honesty_keywords (low): expected limitation keywords in docs/parity_playthrough.md; missing entries must be explicitly documented by the owner.
wrote C:\dgps4-a44\work\par07_a44_agent35.json
agent35_rc=2
keys ['av_cue_table', 'candidate', 'deliverables', 'gaps', 'hard_checks', 'p86_scoring', 'runs', 'save_format', 'schema', 'static', 'tool', 'trace', 'verdict
... [truncated 98 chars]
~~~~


## 94. ASSISTANT (seq 1219, 2027-01-01T02:52:41Z)

### Reasoning

Output truncated at gaps; rc=2 means some failed. Let's inspect JSON for failed checks/verdict to report exact. Need know if failure is only reference trace/golden stale as agent-12 said. Let's parse `par07_a44_agent35.json`.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work; python -c \"\nimport json\nd=json.load(open(r'C:\\dgps4-a44\\work\\par07_a44_agent35.json',encoding='utf-8'))\nprint('verdict:', json.dumps(d.get('verdict'))[:700])\nprint('deliverables keys:', {k:(v.get('ok') if isinstance(v,dict) else v) for k,v in d.get('deliverables',{}).items()})\ndeliv=d.get('deliverables',{})\nfor k,v in deliv.items():\n    if isinstance(v,dict) and not v.get('ok',True): print(' FAIL deliverable',k,json.dumps(v)[:500])\nhc=d.get('hard_checks')\nprint('hard_checks type',type(hc).__name__, len(hc) if hasattr(hc,'__len__') else hc)\nif isinstance(hc,list):\n    for c in hc:\n        if isinstance(c,dict) and not c.get('ok',True): print(' FAIL hard',json.dumps(c)[:400])\nelif isinstance(hc,dict):\n    for k,v in hc.items():\n        if isinstance(v,dict) and not v.get('ok',True): print(' FAIL hard',k,json.dumps(v)[:400])\ntr=d.get('trace',{})\nprint('trace keys:', {k:(v.get('ok') if isinstance(v,dict) and 'ok' in v else 'n/a') for k,v in tr.items() if isinstance(tr,dict)})\nif isinstance(tr,dict):\n    for k,v in tr.items():\n        if isinstance(v,dict) and not v.get('ok',True): print(' FAIL trace',k,json.dumps(v)[:500])\nprint('gaps count', len(d.get('gaps',[])))\n\""}
~~~~

Output:

~~~~
verdict: "FAIL"
deliverables keys: {'cmake_wired': True, 'docs_parity_playthrough': True, 'runner_source': True, 'task_report': True}
hard_checks type dict 20
 FAIL hard deliverables.reference_trace_and_golden {"detail": "reference_trace_sha=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 trace_sha=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 golden_sha=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8 golden_error=None", "ok": false}
trace keys: {'audio_audit': 'n/a', 'bytes': 'n/a', 'canonical_errors': 'n/a', 'cues': 'n/a', 'first_tick': 'n/a', 'growth_events': 'n/a', 'header': 'n/a', 'inputs': 'n/a', 'last_tick': 'n/a', 'monotonic_ticks': 'n/a', 'p14_schema_errors': 'n/a', 'p14_schema_ok': 'n/a', 'records': 'n/a', 'records_by_type': 'n/a', 'save': 'n/a', 'schema_sha256': 'n/a', 'score_records': 'n/a', 'screen_coverage': 'n/a', 'session_xp_events': 'n/a', 'sha256': 'n/a', 'stage_replace_states': 'n/a', 'state_screens': 'n/a', 'summary': 'n/a', 'top_event_names': 'n/a', 'video': 'n/a'}
gaps count 8

~~~~


## 95. ASSISTANT (seq 1229, 2027-01-01T02:52:45Z)

### Reasoning

Agent35 audit FAIL only hard check `deliverables.reference_trace_and_golden` (stale golden) + 8 known gaps. Our fresh trace passes all trace checks. Nice corroborating result. We can include this in report.

Now we should check maybe one more original evidence for save schema / GVAS p73 and fields; p73 report already. Also inspect original capture fixture `bcs_savegame_search_state.sav` is capture-identical but empty assignments; mention fixture limitation? In report verification section, we can say p73 fixture check 14/14 passed and both old/fresh GameData round-trip typed; original-capture fixtures contain schema cases not a populated 3-soul assignment list, so assignment count verification rests on original exe draw logic + cooked CDO defaults (cite probes). Wait maybe p73 original captures include `probe_out` search states with populated assignments? Not committed. No need.

Let's also verify search_assignments field ordering/naming: GVAS `SoulAssignments` struct fields SpotName, SoulID; fresh entries order PaintingRight, PaintingLeft, Armor. Old order as listed. The p16 default draw probe output in p16-agent-28 report said default state -> 3 assignments `PaintingRight->GREED01`, `PaintingLeft->PRIDE01`, `Armor->CHARITY01` exactly in that order. Good.

One more check: trace lines 725/729 record `sha256` matches on-disk fresh GameData; check summary lines and `save_load_verified` profile_equal true; fresh trace line 725/729 same digest; on-disk file hash matches. Already verified.

Now need update board progress and write report. Let's check current board state? Avoid fleet-talk network fetch. `fleet-board.py progress par07 60 --agent 44 --note "..."` maybe quick? It may push board changes to remote (fetches/pushes). Could take >120s; earlier fleet-talk did background. We can run with timeout 180s maybe; but writing report and delivering is more important. Let's run progress in background? If it hangs on git fetch, background won't block us; do that. Command:
`cd C:\dgps4-a44; python bin\fleet-board.py progress par07 60 --agent 44 --note "P07-C: reproduced fresh trace 733/47417b66 + old golden 732/8b579471 (commit 48388701 byte-identical); GVAS round-trip proves sole GameData diff SoulAssignments 12->3 (p16 native placement, original probes 81/81 + 122/122 + p87 native 875/0); fresh trace passes validate/determinism/agent9; stale golden/agent47/agent35 pins remain; ctest 198/198."`
It may auto-claim? We're helper already assigned. Let's do after writing report maybe. But progress now can run while drafting. Launch background with timeout? Use `background: true`; but if it hangs indefinitely, it's okay until final; need stop any background process if still running before finish. Better run foreground with timeout 90s; if it doesn't complete, we can skip? Earlier fleet-talk completed in background eventually. Board helper operations maybe quick because they just update board via git; let's test with 120s foreground. Actually to be safe, first write report then deliver; progress optional but standard workflow says update at meaningful milestones. We'll run with timeout 120000.

Let's check `reports/helpers/par07-agent-44.md` doesn't already exist in repo (likely not). Check branch status `git status`. Also check branch base is origin/main eb38eb2d? It was created earlier. Ensure `repo` worktree on agent-44/help-par07 clean. We'll write report directly to `C:\dgps4-a44\repo\reports\helpers\par07-agent-44.md`.

Report requirements: headings `## Summary`, `## Findings`, `## Changes`, `## Verification`, `## Handoff / Next steps` (required headings are Summary, Findings, Changes, Verification, Handoff/Next steps per AGENTS template; checkpoint specifically says `## Summary`, `## Changes`, `## Verification` >=400 bytes, no unchecked `- [ ]`). Include all.

Let's make report thorough but not bloated. Include:
- Header: `# par07-agent-44 — P07-C: p20 GameData.sav / trace lines 724/728/732 delta vs original`
- Metadata: branch, candidate commit, report verdict `MISMATCH (stale golden pins; behavior delta verified faithful)`.
- Summary: bullets concise.
- Findings:
  1. Candidate and stale golden reproduction table old vs fresh.
  2. Exact line mapping old lines 724/728/732 → fresh 725/729/733 with details.
  3. GVAS byte-level proof GameData delta = only SearchState.SoulAssignments 12→3; old/new entries lists; round-trip mutation.
  4. Why 12→3: pre-p16 host builder vs recovered native placement; original exe probes and cooked CDO defaults; fresh 3 entries match default probe/test assertion.
  5. Other trace deltas: level_runtime insert + seq shift, 6 Fam drink denominator changes (Fam only, Player /14 unchanged), header evidence, summary counters; p87 original evidence (cooked FamAlcoholMax=6, RoundCostBase=10, native probe 875/0, old 14 host hardcode removed in diff).
  6. Gate failures caused by stale pins (check-golden errors, agent47 77/79, agent35 only deliverables.reference_trace_and_golden fail + 8 known gaps).
  7. Original-reference limit: no original full tick/save-digest capture; verification via recovered native exe/cooked data/GVAS schema; p73 fixtures; p14 original gate reference-only.
- Changes:
  - Added report only; no runtime changes. Candidate artifacts/workdirs paths for reproducibility. Proposed golden JSON generated in work dir sha 75341afa... (not committed); no changes to candidate branch. Our branch commits report.
- Verification:
  - Commands and tables (build 447/447, ctest 198/198, direct tests counts, codec roundtrip, probes pass counts, trace validate/determinism/agent9, check-golden fail, agent47 fail, agent35 fail, fixtures 14/14, old trace reproduction).
  - Include exact tool versions.
- Handoff / Next steps:
  - Actionable fix scope for owner/integrator:
    1. Replace `analysis/parity/p20_full_playthrough.trace.jsonl` with fresh trace (733 records, 99,258 B, sha 47417b66...). Note trace deterministic across runs and a520f1f1 vs owner 2c594d42 reported same sha.
    2. Regenerate `analysis/parity/p20_trace_golden.json` via `p20_trace_tool.py golden` → 2595 B sha256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`; update save_load GameData to 4623/7d65aa32, records 733, bytes 99258, event 558.
    3. Update `docs/parity_playthrough.md` pins (list line groups) incl header 560/be9a6e1a, records 733/body 731, event count, game data size/hash, summary, commands, agent47/agent35/agent9 evidence claims.
    4. Update `tools/parity/p20_agent47_scoring_flow_audit.py` constants/comments (559→560, hash docs/default to be9a6e1a / seed12345 59fceb22? Wait test_main_game_session_scenario says seed 12345 hash 59fceb22cffdb6e5 now; docs session_controller line 347 says seed 12345 hash `59fceb22cffdb6e5`; agent47 docs say seed12345 9e84f08d4bc2958c from f142f4ea baseline; update docs maybe not checked). Also `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` hardcoded 559/f142f4ea and `p20_agent21_reference_flow_evidence.json`; `p20_agent31_acceptance.py`/evidence; `p20_agent9_host_integration.json`; `p20_agent35_acceptance_audit.json`/verification; `p20_agent47_p86_scoring_flow_evidence.json`. Mention don't rewrite historical reports, only active evidence/golden/docs/scripts.
    5. Do NOT revert p16 placement or p87 fam runtime; they are faithful per original probes/cooked. Any remaining p20 limitation (EventScript VM not linked, no inputs post-title, original reference gap) is out of P07-C scope and already documented.
  - Confirm P07-C done once refreshed pins pass check-golden/agent47/agent35 (expected). 
- Also mention no unchecked checkboxes; use tables/bullets.

Need exact proposed golden sha: `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574` (uppercase output earlier; lowercase). Size 2595 B. Good.

Need exact fresh summary.json sha maybe optional: 02991068... 2,189 B (summary says runtime summary 2,189 B sha 02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608). Trace summary record vs summary.json file. Fine.

Need exact old/fresh trace counts by type: old event 557 vs fresh 558; other counts same. Include table.

Need exact line 724/728/732 vs fresh 725/729/733:
- old 724 save GameData sha 7a3a... size 5752 tick 2651; fresh 725 same action tick/slot sha 7d65... 4623.
- old 728 load GameData sha 7a3a... 5752 tick 2671; fresh 729 sha 7d65... 4623.
- old 732 summary records 732 body 730 save_profile_bytes 5752 sha 7a3a session_entries 559 session_trace_hash f142f4ea; fresh 733 records 733 body 731 save_profile_bytes 4623 sha 7d65 session_entries 560 session_trace_hash be9a6e1a.
- fresh line 732 is save_load_verified event (old line 731) with profile_equal=true etc. Wait old line 731 is save_load_verified; fresh line 732 is same because inserted +1 before it. Good.

Also note fresh lines 724/728 are state records save_profile/load_profile (the state record old line 723/727 shifted to 724/728). Good to explain owner's "lines 724/728/732" reference old golden; fresh ones are 725/729/733.

Check summary `save_profile_bytes 5752` -> `4623`, etc.

Need exact old trace count body: old body 730 (records 732 = header + 730 + summary); fresh body 731 = header + 731 + summary. event counts old 557 vs fresh 558.

Line 140 insertion data.seq=10; old line 140 activate_effect seq 10; fresh line 140 level_runtime seq 10, line 141 activate_effect seq 11. So event seq shift +1 from old line 140 onward. Good.

Header evidence string: old `(559-entry reference trace hash f142f4eacaa64e57)` -> fresh `(560-entry reference trace hash be9a6e1aeb039f74)`. Only header field differing.

Fam drink changes: list ticks and detail old→new:
- tick 2575 Fam 1/14→1/6
- 2580 Fam 2/14→2/6
- 2585 Fam 3/14→3/6
- 2590 Fam 118/14→118/6
- 2596 Fam 2/14→2/6
- 2601 Fam 2/14→2/6
Check tick 2590 detail `actor=Fam drink=40 delta=18 outcome=Busted intoxication=118/14 -> 118/6`; yes.
Player events unchanged `/14` (host scenario `ctx.player_alcohol_max = 14` in scenario; not part of delta). Note old lines 210 etc. correspond fresh 211 after insertion; normalized diff verified only Fam entries differ. Good.

Original p87 evidence:
- `analysis/gameplay/extracted/data/game_levels.json` sha d832d43a..., DA_GameLevel_01 Rounds: `(0,0,6,0), (0,0,12,0), (0,0,18,0)` (InternalLevel, FamTableLevel, FamAlcoholMax, override).
- `p87_agent39_level_cost_native.json` sha 8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515 bytes 258555 levels5 rounds111 vectors875 mismatches0; rerun byte-exact CHECK OK. Also p87 native probe header says real x86-64 function bodies executed with Unicorn: GetRoundCostBase 0x144de6ab0, GetRoundData 0x144de6b00, GetCurrentFamAlcoholMax 0x144df0df0 etc.
- `p87_fam_level_conformance.json` first round fam_alcohol_max 6, reroll_cost_base 10; levels first DA_GameLevel_01 reroll_cost_base 10.
- diff 48388701..HEAD removes hardcoded `ctx.fam_alcohol_max = 14` lines and uses `refresh_recovered_level_state`, adds `level_runtime` event. Old line 139 init detail remains `max_alcohol=14` (player max) unchanged; good.

Original p16 evidence:
- original exe sha 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 151,393,064 B.
- p16_agent39 probe: 122/122 checks all_ok true, entries; CDO defaults SoulDropCount 3, UniqueSoulDrawRate 80, SpotCandidates [8,7,3,9]; field offsets +0x58/+0x5c/+0x60/+0x68; CDO ctor 0x144de6870; cooked all 5 levels omit draw fields -> inherit. Probe `--check` rc0.
- p16_agent28 probe: 81 checks, 0 bad, result pass; `--check --quiet` rc0.
- fresh default search state output matches `src/gameplay/search_runtime.cpp` make_recovered_draw_context last_result None -> param3=1, seed 0x31380001; `Test_search_runtime` asserts exact entries. Also check `SearchRuntime` constructor imports default profile -> assignments regenerated via build_soul_assignments; p20 flow's `start_search_from_lose` does not regenerate assignments (as in old runtime); saved GameData exports the 3 default assignments. Mention this nuance in findings maybe footnote: fresh save's 3 entries are the recovered default-state draw produced at SearchRuntime construction (same 3 as p16 default probe) and persisted unchanged by the search/result stages; the p20 trace's `start_search_from_lose` doesn't redraw assignments in either old or fresh code. This is precise and avoids overclaiming Lose-path semantics. Good nuance for reviewer.

Would reviewer flag that as an issue? Possibly they might ask: "If playthrough calls start_search_from_lose, shouldn't assignments be Lose pool (param3=0)?" But old p20 also constructed runtime then start_search_from_lose without regenerating; p16 placement rebind changed default generator only. Should we list as a potential follow-up/limitation? It is beyond P07-C delta but relevant to "original behavior": original ByLose path passes param3=0; current `SearchRuntime` regenerates only in import_profile/constructor, not on `start_search_from_lose`. Thus p20's assignments are generated as Win/normal pool (default None state). Could this be a real behavioral gap? Let's think: `SearchRuntime` import default profile generates assignments for initial state; in original game, assignments likely generated when entering search mode via ByWin/ByLose events (0x144e16190/0x144e15ce0) using BuildSearchAssignments. p16 adapter maps `last_result == Lose ? 0 : 1` at `build_soul_assignments` call sites. Where does adapter call build_soul_assignments? Constructor/import_profile when saved assignments empty/invalid. If fresh runtime starts search from lose, g03 `start_search_from_lose` sets last_result=Lose but does not call regenerate. Maybe original game starts search with `ByLose` -> BuildSearchAssignments; the port's `start_search_from_lose` should arguably regenerate assignments; but p16 implementation deliberately chose import-time regeneration and tests assert default state assignments; changing that would affect p20 golden and all tests. The p16 agent-28 report U02 says "for every fresh Win/Lose result build param3 = bIsWon... matching the adapter's last_result == Lose ? 0 : 1". They noted the adapter's `last_result` mapping. But they didn't flag that `start_search_from_lose` doesn't trigger regenerate. Maybe in g03 flow, assignments are regenerated elsewhere? `SearchRuntime::start_search_from_lose` calls only `search::start_search_from_lose`; no regenerate. So the p20 trace's saved SoulAssignments 3 (Win-normal default) might differ from original Lose-start draw (param3=0). But what would original Lose-start draw yield at level 1 phase 0? Param3=0 runs pass1 only: skip non-appear_on spots (weighted unique have appear_on empty). AppearOn spots are Ice01..03 with mode 1; pass1 for param3==0 accepts mode==1||mode==2; eligibility predicate uses spot.min_level/phase etc from soul appear_condition. We saw ICE01 appear condition min_game_level=0, required_level_win_count=0, required_soul_ids? ICE02 requires ICE01? Let's check data lines around 3246: ICE01 had appear_condition min_game_level 0 required_level_win_count 0, required_soul_ids maybe empty? If eligible at level1 phase0, pass1 would emit ToiletMirror ICE01..03 for Lose. Why didn't fresh have them? Because constructor used None -> param3=1; for param3=1 pass1 accepts mode==0||mode==2, but ICE spots have mode=1 (Lose), so excluded; then pass2 draws 3 uniques. So if `start_search_from_lose` had regenerated with param3=0 at level1 phase0, pass1 would include ICE spots (if appear_on records accepted and eligibility passes) — maybe not eligible due to spots? Agent-28 report says "level 2 phase 4 Lose -> WallMirror->GOLD01 + ToiletMirror ICE01, ICE02, ICE03"; for level 1 phase0 Lose maybe ICE01..03 eligible? ICE02 requires ICE01? Appear condition required_soul_ids maybe ICE01; eligibility uses acquired count, not assignment order? Hmm pass1 eligibility might reject if required ICE01 not acquired (owned count), so at default state ICE02/03 not eligible; ICE01 maybe required soul count? Let's inspect ICE appear_condition for ICE01/02/03. Earlier data line 3213 has `guaranteed = true`, fixed_spots ToiletMirror; search_collection_data around 3208-3300. Let's read to see ICE conditions; maybe all require something that fails at default. If default Lose yields 0 or 1 entries, fresh 3 clearly differ from original Lose-start draw. This might be beyond task but could be an important truthful caveat.

Let's inspect `search_collection_data.inc` around ICE soul definitions (lines 3200-3340) and native placement eligibility for fixed souls. Also check tests for lose start assignments or p16 agent28 runtime probes. Agent-28 report: "level 1 phase 3 Win -> WallMirror->SILVER01 + 3 weighted draws; level 2 phase 4 Lose -> WallMirror->GOLD01 + ToiletMirror ICE01,ICE02,ICE03". What about level1 phase0 Lose not listed. We can run a quick probe? There may be test executable or small C++ harness? `test_search_runtime.cpp` maybe has Lose start test expectations. Let's grep `start_search_from_lose` in tests/gameplay/test_search_runtime.cpp and p16 tests to see expected assignments after Lose. Let's inspect. This is useful to decide whether to flag as caveat/blocker.

Also, p20 playthrough search stage calls `SearchRuntime search_rt(default_catalog()); const StartSearchOutcome search_start = search_rt.start_search_from_lose();` — if original behavior draws Lose pool at search start, then fresh GameData's 3 assignments might be from default before lose; the old 12 also from default before lose (old constructor generated 12) + start lose didn't regenerate. So p20 golden was always testing default assignments, and p16 rebind changed default assignments to 3. In terms of "delta vs committed p20 golden", root cause is p16 rebind. In terms of "against original behavior", whether p20's search-start sequencing faithfully invokes ByLose draw is a separate pre-existing adapter question. Task P07-C says "explain and verify the GameData.sav / trace differences ... against original behavior". We should state what we verified: the 3 entries match recovered native DrawSearchAssignments output for default state (param3=1, level 1 phase 0, seed 0x31380001), using original exe CDO defaults and recovered function; but p20 flow's `start_search_from_lose()` does not trigger regeneration, so saved list is the default-state normal-pool draw, not a Lose-pool draw. Is that a problem? Could be flagged as residual risk/host limitation. We can verify whether g03/r18 design intended regeneration on start_search_from_lose absent. Search p16-agent-28 report "Runtime probes" maybe they probed `start_search_from_lose`? Let's check `tests/gameplay/test_search_runtime.cpp` and `test_p16_agent28_search_runtime_rebind.cpp` for start lose assignments. Let's grep.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content src\\gameplay\\search_collection_data.inc | Select-Object -Skip 3200 -First 150"}
~~~~

Output:

~~~~
    s.passive_effect.free_change_count_bonus = 0;
    s.accept_text_key = "";
    s.reject_text_key = "";
    catalog.souls.push_back(s);
  }
  {
    SoulDef s;
    s.asset_name = "DA_Soul_Unique_Ice01";
    s.soul_id = "SOULS_UNIQUE_ICE01";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_ICE01_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE01_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE01_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE01_020";
    s.has_required_coin = true;
    s.required_coin = 10;
    s.guaranteed = true;
    s.draw_weight = 0;
    s.draw_series_id = "";
    s.appear_on = "Lose";
    s.fixed_spots = {"ToiletMirror"};
    s.acquire_script = "";
    s.passive_effect.present = true;
    s.passive_effect.alcohol_max_bonus = 5;
    s.passive_effect.hand_limit_bonus = 0;
    s.passive_effect.free_change_count_bonus = 1;
    s.accept_text_key = "";
    s.reject_text_key = "";
    catalog.souls.push_back(s);
  }
  {
    SoulDef s;
    s.asset_name = "DA_Soul_Unique_Ice02";
    s.soul_id = "SOULS_UNIQUE_ICE02";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_ICE02_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE02_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE02_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE02_020";
    s.has_required_coin = true;
    s.required_coin = 10;
    s.guaranteed = true;
    s.draw_weight = 0;
    s.draw_series_id = "";
    s.appear_on = "Lose";
    s.fixed_spots = {"ToiletMirror"};
    s.appear_condition.present = true;
    s.appear_condition.min_game_level = 0;
    s.appear_condition.allowed_game_levels = {};
    s.appear_condition.required_level_win_count = 0;
    s.appear_condition.required_soul_ids = {"SOULS_UNIQUE_ICE01"};
    s.appear_condition.required_unlocked_special_drink_count = 0;
    s.appear_condition.required_tip_id = "";
    s.acquire_script = "";
    s.passive_effect.present = true;
    s.passive_effect.alcohol_max_bonus = 8;
    s.passive_effect.hand_limit_bonus = 0;
    s.passive_effect.free_change_count_bonus = 1;
    s.accept_text_key = "";
    s.reject_text_key = "";
    catalog.souls.push_back(s);
  }
  {
    SoulDef s;
    s.asset_name = "DA_Soul_Unique_Ice03";
    s.soul_id = "SOULS_UNIQUE_ICE03";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_ICE03_NAME";
    s.description_main_key = "SOULS_UNIQUE_ICE03_010";
    s.description_sub_key = "SOULS_UNIQUE_ICE03_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_ICE03_020";
    s.has_required_coin = true;
    s.required_coin = 10;
    s.guaranteed = true;
    s.draw_weight = 0;
    s.draw_series_id = "";
    s.appear_on = "Lose";
    s.fixed_spots = {"ToiletMirror"};
    s.appear_condition.present = true;
    s.appear_condition.min_game_level = 0;
    s.appear_condition.allowed_game_levels = {};
    s.appear_condition.required_level_win_count = 0;
    s.appear_condition.required_soul_ids = {"SOULS_UNIQUE_ICE02"};
    s.appear_condition.required_unlocked_special_drink_count = 0;
    s.appear_condition.required_tip_id = "";
    s.acquire_script = "";
    s.passive_effect.present = true;
    s.passive_effect.alcohol_max_bonus = 12;
    s.passive_effect.hand_limit_bonus = 0;
    s.passive_effect.free_change_count_bonus = 1;
    s.accept_text_key = "";
    s.reject_text_key = "";
    catalog.souls.push_back(s);
  }
  {
    SoulDef s;
    s.asset_name = "DA_Soul_Unique_Justice01";
    s.soul_id = "SOULS_UNIQUE_JUSTICE01";
    s.category = SoulCategory::Unique;
    s.name_key = "SOULS_UNIQUE_JUSTICE01_NAME";
    s.description_main_key = "SOULS_UNIQUE_JUSTICE01_010";
    s.description_sub_key = "SOULS_UNIQUE_JUSTICE01_TEXT";
    s.accept_description_key = "SOULS_UNIQUE_JUSTICE01_020";
    s.has_required_coin = true;
    s.required_coin = 50;
    s.guaranteed = false;
    s.draw_weight = 10;
    s.draw_series_id = "
... [truncated 1660 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"start_search_from_lose\\|start_search_from_win\" -- tests/gameplay/test_search_runtime.cpp tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp tests/gameplay/test_p16_owner_recovered_placement_integration.cpp tests/gameplay/test_p16_agent2_native_placement.cpp 2>$null | Select-Object -First 30; Write-Output '---context test_search_runtime lose---'; Select-String -Path tests\\gameplay\\test_search_runtime.cpp -Pattern 'start_search_from_lose' -Context 3,20 | Select-Object -First 4 | ForEach-Object { \"L$($_.LineNumber): $($_.Line)\"; ($_.Context.PreContext -join \"`n\"); ($_.Context.PostContext -join \"`n\"); '---' }"}
~~~~

Output:

~~~~
tests/gameplay/test_search_runtime.cpp:940:    search::StartSearchOutcome outcome = runtime.start_search_from_win();
tests/gameplay/test_search_runtime.cpp:963:    outcome = runtime.start_search_from_lose();
tests/gameplay/test_search_runtime.cpp:975:    outcome = lose_runtime.start_search_from_lose();
tests/gameplay/test_search_runtime.cpp:1384:    DG_CHECK(runtime.start_search_from_win().ok);
tests/gameplay/test_search_runtime.cpp:1568:    search::StartSearchOutcome start = runtime.start_search_from_win();
---context test_search_runtime lose---
L963:     outcome = runtime.start_search_from_lose();
    DG_CHECK(runtime.state().search_resumed);
    DG_CHECK(has_type(cont.events, search::EventType::SearchModeResumed));

    DG_CHECK(outcome.ok);
    DG_CHECK(outcome.result == search::SearchResult::Lose);
    DG_CHECK(outcome.resumed);
    DG_CHECK(outcome.fog_lose);
    DG_CHECK(!outcome.light_swap);
    DG_CHECK(runtime.state().lose_search);
    DG_CHECK(!runtime.state().is_won);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Lose);

    // Fresh lose start without prior resume runs the full wake-up sequence.
    sr::SearchRuntime lose_runtime;
    outcome = lose_runtime.start_search_from_lose();
    DG_CHECK(outcome.ok);
    DG_CHECK(!outcome.resumed);
    DG_CHECK(outcome.light_swap);
    DG_CHECK(outcome.puke_sequence);
    DG_CHECK(outcome.level_up_banner);
    DG_CHECK(outcome.fade_in);
    DG_CHECK(outcome.fog_lose);

---
L975:     outcome = lose_runtime.start_search_from_lose();

    // Fresh lose start without prior resume runs the full wake-up sequence.
    sr::SearchRuntime lose_runtime;
    DG_CHECK(outcome.ok);
    DG_CHECK(!outcome.resumed);
    DG_CHECK(outcome.light_swap);
    DG_CHECK(outcome.puke_sequence);
    DG_CHECK(outcome.level_up_banner);
    DG_CHECK(outcome.fade_in);
    DG_CHECK(outcome.fog_lose);

    // Now a rich win-state runtime for collection/progress.
    sr::SearchRuntime rt;
    sv::ProfileSave profile = started_profile(500, 1, 3);
    const sv::ProfileSave start_input = profile;
    rt.import_profile(profile);
    DG_CHECK(rt.event_count() == 0);
    DG_CHECK(rt.state().last_result == search::SearchResult::Win);

    // Queries.
    const search::InteractAvailability unknown_spot = rt.evaluate_spot("NoSuchSpot");
    DG_CHECK(!unknown_spot.available);
    DG_CHECK(unknown_spot.reason == search::InteractDenyReason::UnknownSpot);
---

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; git grep -n \"assigned_souls_at\\|soul_assignments()\" -- tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp tests/gameplay/test_p16_owner_recovered_placement_integration.cpp tests/gameplay/test_p16_agent2_native_placement.cpp tests/gameplay/test_search_runtime.cpp | Select-Object -First 40"}
~~~~

Output:

~~~~
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:390:    const auto& assignments = runtime.soul_assignments();
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:415:    const auto& assignments = runtime.soul_assignments();
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:436:    DG_CHECK_EQ(runtime.soul_assignments().size(), 2u);
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:437:    DG_CHECK_EQ(runtime.soul_assignments()[0].spot_id, std::string("Gramophone"));
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:438:    DG_CHECK_EQ(runtime.soul_assignments()[0].soul_id,
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:440:    DG_CHECK_EQ(runtime.soul_assignments()[1].spot_id, std::string("WallMirror"));
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:441:    DG_CHECK_EQ(runtime.soul_assignments()[1].soul_id,
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:450:    const auto& assignments = runtime.soul_assignments();
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:466:    DG_CHECK_EQ(runtime.soul_assignments().size(), 3u);
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:467:    DG_CHECK(soul_ids_at(runtime.soul_assignments(), "WallMirror").empty());
tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp:470:    const auto& assignments = runtime.soul_assignments();
tests/gameplay/test_search_runtime.cpp:451:    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(3));
tests/gameplay/test_search_runtime.cpp:455:    DG_CHECK(runtime.assigned_souls_at("WallMirror").empty());
tests/gameplay/test_search_runtime.cpp:456:    DG_CHECK(runtime.assigned_souls_at("ToiletMirror").empty());
tests/gameplay/test_search_runtime.cpp:457:    const auto painting_right = runtime.assigned_souls_at("PaintingRight");
tests/gameplay/test_search_runtime.cpp:458:    const auto painting_left = runtime.assigned_souls_at("PaintingLeft");
tests/gameplay/test_search_runtime.cpp:459:    const auto armor = runtime.assigned_souls_at("Armor");
tests/gameplay/test_search_runtime.cpp:472:    DG_CHECK(runtime.assigned_souls_at("NoSuchSpot").empty());
tests/gameplay/test_search_runtime.cpp:583:    const auto wall_mirror = runtime.assigned_souls_at("WallMirror");
tests/gameplay/test_search_runtime.cpp:588:    const auto toilet_mirror = runtime.assigned_souls_at("ToiletMirror");
tests/gameplay/test_search_runtime.cpp:776:    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(3));
tests/gameplay/test_search_runtime.cpp:832:    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(2));

~~~~


## 96. ASSISTANT (seq 1247, 2027-01-01T02:53:10Z)

### Reasoning

The ICE01 appear condition has no required_soul_ids; it's `appear_on=Lose`, min_game_level 0, required_level_win_count 0, fixed_spots ToiletMirror. For param3=0 Lose, pass1 runs for appear_on objects with mode=1 accepted (mode==1||2) and eligibility; ICE01 eligible at default state, ICE02 requires ICE01 acquired (not acquired -> skip), ICE03 requires ICE02 (skip). So Lose draw at level1 phase0 default would be ToiletMirror ICE01 only (1 assignment), not 3. But fresh p20 saved assignments are 3 weighted uniques (Win/normal pool) because assignments generated at SearchRuntime construction (state last_result None -> param3=1) and not regenerated when `start_search_from_lose()` called. Hmm! This is potentially an adapter behavior mismatch vs original game if original search start from lose regenerates assignments via ByLose. But p20 playthrough is a host-composed scenario; its calls are "start_search_from_lose" but then immediately `execute_interaction("ToiletMirror")` and collect SILVER01 at WallMirror etc. In fresh save no ToiletMirror assignment but interaction still succeeds? g03 execute_interaction doesn't check assignments? Probably.

The task P07-C: "GameData.sav/p20 delta: explain and verify the GameData.sav / trace differences called out in p20 golden (lines 724/728/732) against original save/trace; confirm fixed or report blocker." The delta old 12 -> fresh 3 is p16 placement. We should report exact nuance: fresh 3 is the recovered native default-state draw (level 1, phase 0, param3=1 normal pool, seed 0x31380001, CDO 3/80/{8,7,3,9}) matching p16 probe/report and tests. Old 12 came from host-only builder. However, note `start_search_from_lose()` sets `state.last_result=Lose` but does not call `regenerate_assignments()`; therefore the saved assignments in p20 remain the default-state normal-pool draw, not a Lose-pool (param3=0) draw (which at level1 phase0 would yield ToiletMirror->ICE01 only under recovered eligibility). This behavior predates the p16 merge (old runtime also generated at construction and didn't redraw on start_search_from_lose), so it is not part of the golden delta being explained, but it is an honest residue against original runtime sequencing. Should we call this a blocker for P07-C? Perhaps not for explaining the delta, but it's a meaningful parity caveat the owner should know. Can we verify what original game does on Lose start? Recovered ByLose 0x144e15ce0 -> BuildSearchAssignments param3=0 at 0x144e15fd0; so yes original fresh Lose result calls BuildSearchAssignments with param3=0. The port's `start_search_from_lose` API does not; only import_profile regenerates. In p20 host flow, they call `SearchRuntime` constructor (default assignments) then `start_search_from_lose` after a bar round; original game would have had prior wins/losses and assignments drawn from search result. The p20 trace's `SearchRuntime` is a fresh runtime for search stage, not a resumed game state from bar round (profile not imported from round), so semantics are approximate host composition anyway (documented limitation: independent scenarios). Still worth a "Residual caveat" bullet: saved SoulAssignments are the recovered default-state normal-pool draw; p20 runtime does not redraw on `start_search_from_lose` (pre-existing adapter behavior, unchanged by p16; if strict original Lose-start semantics are required, adapter would need to regenerate with param3=0 on search start, which would change this save again). Mark as out-of-scope follow-up for p16/r18 owner, not something to silently ignore. Should this change verdict? The delta explanation against original: fresh 3 matches recovered native default-state draw, so the GameData change is attributable and justified relative to old host builder. But strictly p20 trace's call sequence (start_search_from_lose) arguably should produce Lose-pool draw if adapter regenerated at start; that's a pre-existing mismatch not introduced by the delta. Report it as `RESIDUAL PARITY CAVEAT (pre-existing; not introduced by p16/p87; not a p20 golden delta)` so owner decides. The verdict still MISMATCH for stale golden pins; behavior delta explained with host-scoped PASS + caveat. Good.

Wait, does `SearchRuntime` constructor call import_profile(default) which sets state.last_result? `search::make_initial_state` last_result likely None. `ctx.param3_byte = state.last_result == Lose ? 0 : 1` -> 1. Yes.

Could we test fresh default Lose-start draw expected? We can reason from code, or run a quick harness? Existing `test_search_runtime` might test start_search_from_lose assignments? We saw test only checks outcome flags, not assignments. `test_p16_agent28_search_runtime_rebind.cpp` lines 450-480 maybe tests lose/win profiles. Let's read lines 440-520 to see what they assert; maybe there is a Lose profile test expecting ToiletMirror ICE assignments. Not necessary but could cite. Let's read quickly.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\work\\par07_a44_cand; Get-Content tests\\gameplay\\test_p16_agent28_search_runtime_rebind.cpp | Select-Object -Skip 442 -First 100"}
~~~~

Output:

~~~~
  }

  // Default profile (empty assignments) regenerates from default state.
  {
    sr::SearchRuntime runtime;
    const sr::ImportReport& report = runtime.last_import_report();
    DG_CHECK(report.soul_assignments_regenerated);
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 3u);
    DG_CHECK(sr::validate_soul_assignments(catalog, assignments).empty());
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
  }

  // regenerate_assignments() consumes current state: phase 2 -> record win
  // (phase 3, level 1) -> Silver01 becomes eligible.
  {
    sv::ProfileSave profile;
    profile.game_level = 1;
    profile.level_win_count = 2;
    profile.search.in_progress = true;
    profile.search.win = true;
    sr::SearchRuntime runtime;
    runtime.import_profile(profile);
    DG_CHECK_EQ(runtime.soul_assignments().size(), 3u);
    DG_CHECK(soul_ids_at(runtime.soul_assignments(), "WallMirror").empty());
    DG_CHECK_EQ(runtime.record_level_win().level_win_count, 3);
    runtime.regenerate_assignments();
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_SILVER01"}));
  }
}

DG_TEST(unmapped_native_records_are_never_invented) {
  const Catalog& catalog = default_catalog();

  // Default state with an empty enum map: all 3 draw records unmapped -> no
  // invented spot assignments.
  {
    const SearchState state = make_initial_state(catalog);
    sp::CatalogDrawContext ctx = sr::make_recovered_draw_context(catalog, state);
    ctx.spot_by_enum.clear();
    const auto assignments = sr::build_soul_assignments(catalog, ctx);
    DG_CHECK(assignments.empty());
  }

  // Level 2 / phase 3 guaranteed Gold01 has no spot byte and survives an empty
  // enum map; the 3 drawn records are dropped as unmapped, never guessed.
  {
    SearchState state = all_uniques_acquired_state(catalog);
    state.game_level = 2;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    state.final_flag_satisfied = true;
    state.unlocked_drinks = {50, 60, 70, 80};
    sr::AssignmentPolicy policy;
    policy.soul_seed = 0x12345678ULL;
    sp::CatalogDrawContext full =
        sr::make_recovered_draw_context(catalog, state, policy);
    const sp::PlacementResult placed = sp::place_catalog_souls(catalog, full);
    DG_CHECK_EQ(placed.assignments.size(), 4u);
    DG_CHECK_EQ(placed.unmapped_records.size(), 0u);

    sp::CatalogDrawContext empty = full;
    empty.spot_by_enum.clear();
    const auto only_fixed = sr::build_soul_assignments(catalog, empty);
    DG_CHECK_EQ(only_fixed.size(), 1u);
    if (only_fixed.size() == 1) {
      DG_CHECK_EQ(only_fixed[0].spot_id, std::string("WallMirror"));
      DG_CHECK_EQ(only_fixed[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
    }

    // Partial map: keep only the first native draw record's byte. Only that
    // record resolves; fixed Gold01 plus exactly one drawn assignment remain.
    DG_CHECK(!placed.draw.records.empty());
    if (!placed.draw.records.empty()) {
      const std::uint8_t keep_byte =
          static_cast<std::uint8_t>(placed.draw.records[0].byte);
      const auto it = full.spot_by_enum.find(keep_byte);
      DG_CHECK(it != full.spot_by_enum.end());
      if (it != full.spot_by_enum.end()) {
        sp::CatalogDrawContext partial = full;
        partial.spot_by_enum.clear();
        partial.spot_by_enum[keep_byte] = it->second;
        const auto partial_assignments = sr::build_soul_assignments(catalog, partial);
        DG_CHECK_EQ(partial_assignments.size(), 2u);
        if (partial_assignments.size() == 2) {
          DG_CHECK_EQ(partial_assignments[0].spot_id, std::string("WallMirror"));
          DG_CHECK_EQ(partial_assignments[0].soul_id,
                      std::string(
... [truncated 351 chars]
~~~~


## 97. ASSISTANT (seq 1257, 2027-01-01T02:53:18Z)

### Reasoning

Good; no need more.

Now board progress: let's update progress to e.g. 60%. But before, write report and commit; can do progress now in foreground with timeout 60s? Let's just run `python bin\fleet-board.py progress par07 60 --agent 44 --note "..."` with timeout 120s; if it hangs, background? Let's see. Actually fleet-board may fetch/push quickly? Earlier fleet-talk read took >120s due to git fetch; fleet-board may also sync. To avoid wasting turn time, run in background while writing file. But background notification might come later; okay. Let's launch progress in background with timeout? If tool command itself has no timeout, we set shell timeout? background ignores timeout? We can use foreground 90s; if it times out it moves to background automatically per tool description (after timeout moves to background). Let's try foreground 60000; likely it either returns quick or moves background. But the tool call blocks up to 60s; okay. Maybe better to write report first then progress+delivery together after writing. Delivery `ps4-git.py deliver` will also do git push (probably fast network). Let's write report now.

Need report content accurate, no unchecked `- [ ]`. Let's draft markdown. Use paths relative to repo `C:\dgps4-a44\...`. Include commands exact. Mention work dirs are outside repo (not committed); report includes hashes so reproducible.

Report structure:
```
# par07-agent-44 — P07-C: p20 GameData.sav / trace lines 724/728/732 delta

**Owner:** agent-34 (par07)
**Helper:** agent-44 (P07-C)
**Branch:** agent-44/help-par07
**Candidate:** `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (pinned `2c594d42`; runtime-source diff between them is only p93/release tooling — `git diff --stat 2c594d42 a520f1f1 -- src tools tests analysis/parity docs/parity_playthrough.md` showed only tests/ps4 + tools/ps4 release verifier, no p20/gameplay changes)
**Verdict:** `MISMATCH` — fresh candidate trace/save are deterministic and the delta is explained and faithful to recovered original data/placement; but committed p20 golden, golden summary, docs and audit evidence/scripts are stale pins and still fail parity/audit checks. No production-code fix needed for this delta; refresh pins/artifacts required.
```
Wait `git diff --stat 2c594d42 a520f1f1 -- src tools tests analysis/parity docs/parity_playthrough.md` output only showed `tests/ps4/test_p30_release_verifier.py` + `tools/ps4/release_gate/verify_p30_release.py` (last 12 lines). It showed 2 files changed; that means among src/tools/tests/analysis/parity/docs parity only those 2 files differ. Good, state that.

## Summary
- bullets with findings & verdict.

## Findings
### 1. Old golden vs fresh candidate (table)
Include hashes/sizes/records/lines.
Table columns: artifact, committed golden (rebuilt from 48388701), fresh a520f1f1, delta.
Rows: trace records, body, bytes, sha256, GameData bytes/sha, SystemData, settings, final tick/screen, session_entries/hash, header evidence.
Mention old golden reproduced byte-for-byte at 48388701.

### 2. Requested lines 724/728/732 (1-based; fresh shifted +1 after line 140 insertion)
Table old line/new line/old content/new content.

### 3. GameData.sav delta proven byte-exact: only SearchState.SoulAssignments 12→3
Details + mutation roundtrip proof + lists.

### 4. Original-exe / cooked-data basis (why 12→3 is faithful; why old 12 was host-only)
- p16 probes numbers & hashes, CDO defaults, link to code lines/commit, test assertions.
- old commit host builder code explanation.
- caveat about default-state vs Lose-start sequencing (pre-existing).

### 5. Other trace deltas (p87 fam runtime + header/seq/summary)
- table of 9 normalized diff hunks / 6 Fam drink lines, level_runtime, seq shift, header, summary counters.
- original p87 evidence numbers (cooked game_levels, p87 native probe 875 vectors 0 mismatches, diff old hardcode removed). conclusion fresh values 6/10 faithful, old 14 stale host setup.

### 6. Stale pins failing gates
- check-golden FAIL details.
- agent47 FAIL 77/79 2 checks.
- agent35 FAIL only hard check deliverables.reference_trace_and_golden + 8 known gaps (all trace checks pass).
- list stale docs/evidence files.

## Changes
- Only report file added on branch agent-44/help-par07; no runtime code changed; work dirs evidence listed; proposed golden JSON generated in work dir (not committed) size 2595 sha 75341afa...; maybe list exact commands for reproduction.
- No candidate branch changes.

## Verification
- Environment/tool versions.
- build 447/447, ctest 198/198 in 34.81s.
- direct test counts table.
- trace tool outputs.
- codec roundtrip + fixture check.
- original probes.
- old golden reproduction.
- agent9 integration.
- determinism.
- caveat: original full trace/save digest capture absent (p14 gate reference-only, p02/p49 originals have no save pair); p73 capture-identical fixtures confirm GVAS schema not populated assignment count; so original assignment count verified via native exe draw logic + cooked CDO rather than a captured original sav. This is truthful.

## Handoff / Next steps
- Owner/integrator fix checklist with concrete artifacts/hashes/constants:
  - regenerate trace & golden on p20/p95 branch (do not change runtime).
  - update docs/parity_playthrough.md stale lines.
  - update tools/scripts: agent47 constants/comments + docs command, agent21 reference flow hardcodes, agent35 audit? Agent35 reads golden dynamically? Its hard check compares reference trace & golden & fresh trace; once trace/golden refreshed, passes. Agent9 check dynamic? It passed already; evidence JSON should be regenerated. Agent31 acceptance evidence regenerate.
  - list committed evidence JSONs carrying old pins to regenerate (p20_agent9_host_integration.json, p20_agent21_reference_flow_evidence.json, p20_agent31_full_run_acceptance.json, p20_agent35_acceptance_audit.json, p20_agent35_verification.json, p20_agent47_p86_scoring_flow_evidence.json).
  - update docs/P93_P95_BIG_TEAM_SPLIT.md row P93-11 / p95/p93 reports pins if applicable? Mention check `git grep 8b579471/7a3a1ba2/5752/732` active docs.
  - residual caveat: `start_search_from_lose()` does not regenerate assignments; p20 saved 3 entries are default-state normal-pool draw; old code same behavior. If p16/r18 owner decides fresh Lose-start must redraw param3=0 (ToiletMirror ICE01 at level1 phase0), that would supersede this 3-entry value and golden; raise with p16/r18 owner rather than silently changing. Not a blocker for P07-C delta explanation.
  - Once pins refreshed, expected commands PASS: check-golden (new golden), agent47 with new baseline (update entries 560 + hash be9a6e1a or CLI), agent35 hard checks; ctest stays 198/198.

Also note P07-C cross-row relation to P93-11: candidate a520f1f1 includes p93 final; our trace hash 47417b66 matches owner-reported; stale `docs/parity_playthrough.md` still pins 8b579471/732, affecting P93-11's "p20 732-rec trace sha 8b579471" claim; report to #p93 owner? We can mention in handoff. Also should we send fleet chat to #par07/#p93? Maybe after delivery send concise message to #par07 (owner) with verdict/hashes; fleet-talk calls slow; maybe not necessary since report + helper-done will notify owner. But owner asked "reply on thread par07" in message. We earlier sent confirmation on #par07; after completing we can send a concise final result if feasible, but fleet-talk took >120s in background earlier. Maybe run in background after deliver? To avoid leaving unfinished background process at final response, tool says stop background processes before final message. Could run fleet-talk with timeout and wait; but not essential; board helper-done + report suffices, and owner gets notified. The earlier fleet-talk command in background completed already. We could send one message with timeout 120s; maybe network fast now. Let's decide after deliver; optional.

Let's write report file now. Need ensure no unchecked `- [ ]`; avoid checkboxes entirely.

Let's craft exact markdown carefully. Use straight quotes and hashes lowercase. Include exact commands.

One correction: `p16_agent28` probe report returned JSON with keys `cfg, chains, checks, exe, generator, result, schema`; `checks` 81 bad 0; result pass. Our command wrote `par07_a44_probe28.json`; cite `81/81`. `p16_agent39` evidence checks: total 122 passed 122 errors [] all_ok true; our `--check --quiet` rc0. p87 native check: output `CHECK OK analysis\gameplay\p87_agent39_level_cost_native.json: levels=5 rounds=111 vectors=875 mismatches=0 ... sha256=8a362f74... bytes=258555`. Good.

Potential issue: p87 native check output says `vectors=875` sum of function call counts? p87 report earlier cited 720 vectors/4075 checks for agent43 module; native evidence `vectors=875` likely count total native call vectors. Report accurately: `levels=5 rounds=111 vectors=875 mismatches=0` from tool output; `p87_agent43_level_state_vectors.json` 11 categories / 720 vectors? Let's not cite 720 unless verified; report tool output only. Agent43 module tests ctest passed; direct p87 runtime test included in 198. Fine.

`p16_agent39` probe checks entries total 122 passed 122 all_ok true; evidence cdo_defaults exact. Good.

Header old/new evidence line: old "559-entry reference trace hash f142f4eacaa64e57"; fresh "560-entry reference trace hash be9a6e1aeb039f74". Good.

Normalized diff opcodes: 9 opcodes: 1 insert + 6 replace (Fam drink) + 2 replace (save/load GameData) = 9. Summary record diff separate (not included in body; old/new summaries differ). Good.

Records counts: old trace body 730, fresh body 731. event old 557 fresh 558. Other type counts same.

Save/load line content:
- Old line 724 `{"action":"save","result":"ok","sha256":"7a3a...","size":5752,"slot":"GameData","tick":2651,"type":"save"}`
- Old 728 same load tick 2671.
- Fresh 725 save tick 2651 sha 7d65... size 4623; 729 load tick 2671.
- Old 732 summary; fresh 733 summary.
- Fresh 724 = state save_profile tick 2650; fresh 728 = state load_profile tick 2670; fresh 732 = save_load_verified event tick 2674 profile_equal=true. Mention.

Old 12 entries list exactly as GVAS decoded; fresh 3 list. Good.

SearchState scalar fields same: include remaining/max/rabbit etc.

Caveat about `start_search_from_lose` and param3: explain carefully:
- Original exe ByLose 0x144e15ce0 calls BuildSearchAssignments with dl=0 (param3=0) at 0x144e15fd0; ByWin dl=1; p06 probe.
- In port `SearchRuntime` constructor imports default profile -> `import_profile` sees empty assignments -> `build_soul_assignments` with initial `make_initial_state` (last_result None -> param3=1). `SearchRuntime::start_search_from_lose()` only calls g03 `start_search_from_lose` (sets state.last_result=Lose) and does not call `regenerate_assignments()`. So p20 saved assignments are the default-state normal-pool draw (3 unique entries), not a fresh Lose-pool draw. Under recovered eligibility, a param3=0 draw at level 1 phase 0 default state would take pass-1 only (ICE01 eligible at ToiletMirror; ICE02/03 gated on owning ICE01/02) → not the same 3 entries. This is pre-existing behavior present before p16 (old build also generated assignments at import and didn't redraw on start_search_from_lose); it does not change the old→fresh delta explanation but is an honest original-parity caveat for p16/r18 owners. Is this too assertive? Let's double-check eligibility of ICE01 at default state: `appear_on="Lose"` -> spot.mode=1, appearon_flag=1, appear_on bytes from fixed_spots ToiletMirror via spot_by_enum; what's ToiletMirror enum byte? `spot_by_enum` mapping maybe byte 12 -> ToiletMirror (agent-28: mapped bytes 8/7/3/9/12/6 -> PaintingLeft/PaintingRight/Gramophone/Armor/ToiletMirror/WallMirror). `find_spot_byte(ctx,"ToiletMirror")` from interact_point_ids mapping; is ToiletMirror in enum map? Agent-28 says byte 12 mapped ToiletMirror. So appear_on=[12]. Pass1 param3=0 accepted mode==1||2 => mode1 accepted. Eligibility for ICE01: `appear_condition` default present? In data ICE01 block didn't show appear_condition lines at all (default present false?), min_level 0, stage empty, min_phase 0, required_* empty, enabled true, acquired_count 0, category Unique (category 1 bypasses owned gate in eligibility?). `native_soul_eligibility` object for ICE01: enabled true, category maybe 1, acquired_count 0, category==1 bypasses owned count; passes. Then assign.records include byte 12 -> ToiletMirror ICE01. ICE02 requires ICE01 owned count >0 (acquired 0) -> fail. So Lose-pool would yield only ToiletMirror->ICE01 (1 entry). So fresh 3 is indeed normal pool. Should we say "would yield ToiletMirror→SOULS_UNIQUE_ICE01 only" as expectation derived from code/data? We could verify by compiling/running a tiny harness or use existing test executable? There might be a test in `test_search_runtime.cpp` line 583 with wall_mirror/toilet_mirror; let's inspect lines 560-610 to see if it tests Lose-level assignments; maybe gives exact expected 4 entries for level2 phase4. Not level1 phase0. We can avoid stating exact Lose output unless verified; just say "p20 saved list is the default-state normal-pool draw (param3=1), because start_search_from_lose does not trigger redraw; original ByLose would call BuildSearchAssignments with param3=0. This sequencing behavior predates the delta and is out of P07-C scope; flag for p16/r18 owner." That's safe and accurate without overclaiming exact Lose result. Maybe mention test_search_runtime default state assertions confirm normal-pool 3. Good.

Actually wait: p20 playthrough search stage calls `SearchRuntime search_rt(default_catalog())` after bar_round, so no import of progression from round; it's fresh runtime. Original game would have game state after round result (lose) and call ByLose to draw assignments with param3=0, using actual level/phase/acquired. The host p20 scenario approximates; p16 adapter supports import_profile with saved assignments preserved/regenerated based on profile. Good caveat.

Should this caveat be elevated to a blocker? The row says "explain and verify the GameData.sav / trace differences called out in p20 golden (lines 724/728/732) against original save/trace; confirm fixed or report blocker." The difference itself is explained and matches recovered native default-state draw; the stale golden is the active blocker. The pre-existing sequencing issue is a separate parity gap but directly affects whether "3" is what original would save in this scenario. We should be transparent: "Original full trace/save digest unavailable; fresh 3-entry list matches recovered native default-state draw, but p20 host flow does not regenerate on start_search_from_lose; if strict original Lose-start semantics are required, this is a residual parity gap (not introduced by p16/p87)." Good.

Now let's write report. Ensure path `C:\dgps4-a44\repo\reports\helpers\par07-agent-44.md`. Use write tool.

### Tool: write (completed)

Input:

~~~~
{"content": "# par07-agent-44 — P07-C: p20 `GameData.sav` / trace lines 724, 728, 732 delta\n\n- **Task / row:** `par07` helper, row **P07-C** (owner agent-34)\n- **Helper:** agent-44, branch `agent-44/help-par07`\n- **Candidate tested:** `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (owner-pinned baseline `2c594d42`; `git diff --stat 2c594d42 a520f1f1 -- src tools tests analysis/parity docs/parity_playthrough.md` shows only `tests/ps4/test_p30_release_verifier.py` and `tools/ps4/release_gate/verify_p30_release.py`, no gameplay/playthrough changes)\n- **Verdict:** **MISMATCH — stale committed p20 golden/docs/evidence pins.** The fresh candidate GameData/trace delta itself is deterministic, fully explained byte-for-byte, and faithful to the recovered original executable + cooked level data (host-scoped). No production-code fix is needed for this delta. However the committed trace/golden/docs/audit constants still pin the pre-p16/pre-p87 golden and fail `check-golden`, `p20_agent47_scoring_flow_audit.py` (77/79) and `p20_agent35_acceptance_audit.py` (`deliverables.reference_trace_and_golden`).\n\n## Summary\n\n- Fresh candidate run is deterministic across two runs: **733 records** (`body_records` 731), **99,258 bytes**, SHA-256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, final tick 2674 / screen `load`.\n- Fresh `save_state/GameData.sav` is **4,623 bytes**, SHA-256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`; `SystemData.sav` (`d007c2b8…`, 1,869 B) and `GameUserSettings.ini` (`e57b3c0a…`, 464 B) are unchanged from the golden.\n- The committed golden trace (`732` records, `99,102` B, `8b579471…`) is a genuine stale artifact: rebuilding pre-merge commit `4838870172f38f0925c02722a5799bccef1c88cc` reproduces the committed trace and old 5,752-byte GameData (`7a3a1ba2…`) **byte-for-byte**.\n- The entire GameData delta is **only `SearchState.SoulAssignments`: 12 → 3 entries**. Typed GVAS re-serialization swapping only that field reproduces each file's exact bytes/hash in both directions. All other 45 top-level fields and all other `SearchState` fields (including 8 `RabbitAssignments`) are identical.\n- The 12-entry list came from the removed pre-p16 host-only builder (5 fixed specials + 7 shuffled plain-spot assignments). The 3 entry fresh list (`PaintingRight→SOULS_UNIQUE_GREED01`, `PaintingLeft→SOULS_UNIQUE_PRIDE01`, `Armor→SOULS_UNIQUE_CHARITY01`) is exactly the recovered native `DrawSearchAssignments` default-state result using original-exe CDO defaults `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates={8,7,3,9}`.\n- The other trace changes are also faithful to recovered original data, not regressions: p87 added the `level_runtime` event at fresh line 140 (`fam_alcohol_max=6`, `round_cost_base=10`), changing 6 Fam intoxication denominators `/14 → /6`; cooked `DA_GameLevel_01` round 1 has `FamAlcoholMax=6` and `GetRoundCostBase=10`. The old `/14` was a removed host hardcode.\n- Requested golden lines 724/728/732 are shifted **+1** to fresh lines **725/729/733** by the inserted line-140 event. Existing golden/docs/audit pins are stale and must be regenerated/updated (exact scope below).\n\n## Findings\n\n### 1. Committed golden vs fresh candidate\n\n| Artifact | Committed golden (rebuilt at `48388701`) | Fresh `a520f1f1` | Delta |\n| --- | --- | --- | --- |\n| `trace.jsonl` records | 732 (body 730, header 1, summary 1) | **733** (body 731, header 1, summary 1) | +1 event (`level_runtime`) |\n| `trace.jsonl` bytes | 99,102 | **99,258** | +156 B |\n| `trace.jsonl` SHA-256 | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` | changed |\n| Record type counts | event 557, state 74, input 39, ui 32, audio 14, save 8, score 4, video 2 | event **558**, all others same | +1 event |\n| `GameData.sav` | 5,752 B, `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | 
... [truncated 20583 chars]
~~~~

Output:

~~~~
Created file successfully: repo/reports/helpers/par07-agent-44.md
~~~~


## 98. COMPACTION (seq 1267, 2027-01-01T02:54:04Z)

_reason=auto status=completed_

### Compaction summary

## Objective
- Agent-44 is HELPER on board task `par07` (original-vs-port parity: save/load & progression persistence), assigned row **P07-C**: explain and verify the `GameData.sav` / p20 trace differences at golden lines 724/728/732 against original behavior, confirm fixed or report blocker.
- Deliver `repo\reports\helpers\par07-agent-44.md` on branch `agent-44/help-par07`, push via `python bin\ps4-git.py deliver 44 par07 "<msg>"`, then `fleet-board.py validate par07 --agent 44 --helper` and `helper-done par07 --agent 44 --note "..."`.

## Requirements
- Branch `agent-44/help-par07` already created from `origin/main`; `repo\` clean at eb38eb2d, no report/commits yet.
- Report must have `## Summary`, `## Changes`, `## Verification`, >= 400 bytes, no unchecked `- [ ]`; real commands/hashes/outputs, truthful PASS/BLOCKED/MISMATCH verdict; no rubber-stamps/placeholders.
- Never push to main, never commit original binaries/media/secrets, never touch iOS port; durable work in `repo\` / `.agent\progress\`.
- Owner agent-34 covers P07-D/P07-E; agent-24=P07-A, agent-37=P07-B.
- Mandated read of `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` row P93-11 (p20 732-rec trace sha 8b579471, ctest 185/185, docs/parity_playthrough.md; compare vs original reference) overlaps P07-C; announced in #par07 (previous season).

## Decisions
- Confirmed P07-C claim in `#par07` fleet chat 2027-01-01.
- Use candidate `origin/agent-2/p95` head **a520f1f10b4615923f5560f90e2937974afea171**; compare committed golden on that branch (`analysis/parity/p20_full_playthrough.trace.jsonl` sha 8b579471..., 732 rec) vs fresh output.
- Verdict direction: **MISMATCH on candidate deliverables** (stale golden trace/golden JSON/docs/evidence pins), while the fresh `GameData.sav` delta itself is proven faithful/explained (solely `SearchState.SoulAssignments` 12->3, matching recovered original native placement); full original parity remains BLOCKED/ORIGINAL_PARITY_GAP (no original reference trace/save digest).

## Work State
### Completed
- Candidate worktree `C:\dgps4-a44\work\par07_a44_cand` at a520f1f1; build `C:\dgps4-a44\work\par07_a44_build` (Ninja Release, mingw g++, `-DDG_BUILD_TESTS=ON`).
- Fresh playthrough (run1/run2 identical, exit 0): trace **733 records / 99,258 B / sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`**, final tick 2674, final screen `load`; `save_state\GameData.sav` **4,623 B / sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`**; `SystemData.sav` 1,869 B sha `d007c2b8...` unchanged; `GameUserSettings.ini` 464 B sha `e57b3c0a...` unchanged.
- Old golden reproduced byte-for-byte by building/running commit `48388701` in `work\par07_a44_old` + `work\par07_a44_old_build`: trace 732 records / 99,102 B / sha **`8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`**; old `GameData.sav` **5,752 B / sha `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`**; run dir `work\par07_a44_old_run`.
- GVAS proof (`bcs_save_codec.py`, scripts `work\par07_a44_assign.py`, `par07_a44_gvas_diff.py`): old vs fresh `GameData.sav` differ ONLY in `SearchState.SoulAssignments` (old 12 -> fresh 3 entries); all other 45 top-level fields and 11 other SearchState fields plus 8 RabbitAssignments identical; swapping the field reproduces the opposite file byte-exact (old->fresh 4623 7d65aa32 equal_fresh True; fresh->old 5752 7a3a1ba2 equal_old True); both pass `bcs_save_codec.py roundtrip` generic+typed (unknown=0).
- Old 12 entries: WallMirror GOLD01, WallMirror SILVER01, ToiletMirror ICE01/ICE02/ICE03, Gramophone PRIDE03, GramophoneBox ORDER01, PaintingRight LUST03, PaintingLeft GLUTTONY02, Armor ENVY01, CounterShelf GREED04, FamWallet ENVY03. Fresh 3: PaintingRight GREED01, PaintingLeft PRIDE01, Armor CHARITY01 (= p16-agent-28 recovered-native default-state probe exact output; old pre-p16 host-only placement).
- Normalized seq-stripped old-vs-fresh trace diff (`work\par07_a44_normdiff.py`, output `work\par07_a44_normdiff.txt`): only 9 semantic opcodes: (1) new event line 140 tick 2571 `level_runtime` `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`; (2) 6 Fam `drink` events `/14` -> `/6` (old lines 210,296,381,475,575,669 -> fresh 211,297,382,476,576,670; Player `/14` unchanged); (3) save GameData old line 724 -> fresh 725 (5752/7a3a1ba2 -> 4623/7d65aa32); (4) load GameData old line 728 -> fresh 729 (same); summary old line 732 -> fresh 733. Fresh lines: 724 `state result->save save_profile tick2650`, 725 save GameData, 729 load GameData, 732 `save_load_verified profile_equal=true`, 733 summary.
- Header diff: only `evidence` string r15 hash `f142f4eacaa64e57 (559-entry)` -> `be9a6e1aeb039f74`; summary counters changed: records 732->733, body_records 730->731, event cues 557->558, save_profile_bytes 5752->4623, save_profile_sha256 7a3a1ba2->7d65aa32, session_entries 559->560, session_trace_hash f142f4ea->be9a6e1a. All other summary counters identical.
- Original/cooked evidence for trace deltas: `analysis/gameplay/extracted/data/game_levels.json` (sha `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`) DA_GameLevel_01 Rounds `[(InternalLevel=0,FamTableLevel=0,FamAlcoholMax=6,Override=0),(0,0,12,0),(0,0,18,0)]`; p87 report: `GetRoundCostBase 0x144de6ab0` base 10, `GetCurrentFamAlcoholMax 0x144df0df0`, hardcoded `ctx.fam_alcohol_max = 14` removed in commit 168298e0 (`main_game_session.cpp` diff adds `refresh_recovered_level_state` + `level_runtime` event, removes 3 `=14` host setups).
- Original/cooked evidence for SoulAssignments: p16-agent-28 report (`reports/helpers/p16-agent-28.md`) + `search_native_placement.h/cpp` + `search_collection.cpp`: native `DrawSearchAssignments 0x144e2c080`, `BuildSearchAssignments 0x144e2a3f0`, CDO `0x144de6870` defaults `SoulDropCount=3`, `UniqueSoulDrawRate=80`, candidates `{8,7,3,9}`; `place_catalog_souls` runs this; old pre-rebind `build_soul_assignments` was host-only; `test_search_runtime.cpp` lines ~193-230/450-480 assert default 3 entries and no WallMirror/ToiletMirror; ctor `import_profile(default_profile_save())` -> `regenerate_assignments()` -> `build_soul_assignments`.
- Tools on fresh trace: `p20_trace_tool.py validate` PASS (733, covered screens); `run_parity.py validate` PASS; committed golden `check-golden` FAIL rc1 (6 errors: trace_sha256/trace_bytes/records/record_counts/cues/save_load); `p20_agent47_scoring_flow_audit.py` FAIL rc1 77/79 (`session.entries expected 559, got 560`; `session.trace_hash expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'`).
- Proposed fresh golden generated (`work\par07_a44_proposed_golden.json`, 2,595 B, sha256 **`75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`**), `check-golden` PASS; diff vs committed golden: records 733, bytes 99258, sha 47417b66, event counts 558, save_load GameData 4623/7d65aa32. Matches agent-12 P06-A proposed golden sha (independent corroboration; agent-12 reported MISMATCH/ORIGINAL_PARITY_GAP).
- `python tools\save\gen_bcs_fixtures.py --check`: 14 fixtures checked, 0 failures. p73 fixtures (`bcs_savegame_search_state.sav` empty assignments; `soul_array.sav` placeholder {"None","None"}) are not direct original runtime-assignment samples; manifest confirms 8/11 capture-identical schema fixtures.
- Original exe verified at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

### Active
- Candidate full build running in background (shell `sh_2cf225e6900172XCtQrxExvcgu`, PID 7224: `cmake --build par07_a44_build -j 8`); after completion run targeted/full ctest (relevant IDs listed in Important Context).
- Optionally run `python tools\rev\p16_agent39_level_data_probe.py --exe <orig exe> --repo-root par07_a44_cand --check --quiet` (stdlib-only) and p87 native probes (`tools\rev\p87_agent39_level_cost_native.py` etc.) if quick; p16_agent28 probe failed due to missing `capstone` module (can pip install capstone or skip; agent-12 already reported p16/p87 roots).
- Need update board progress (`python bin\fleet-board.py progress par07 <pct> --agent 44 --note "..."`), write report, deliver, validate, helper-done.
- Need final stale-pin/fix-scope list in report: regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` (fresh copy), `analysis/parity/p20_trace_golden.json` (proposed 75341afa...), refresh `docs/parity_playthrough.md` lines 26,32,53,141,151-168,207-226,266,282 etc.; tools hardcoding `559`/old hashes: `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines 585-586,935,938,943; `tools/parity/p20_agent47_scoring_flow_audit.py` constants `P86_SESSION_ENTRIES=559`, default hash 9b591e95711a7b4e (pass/update to be9a6e1aeb039f74); committed evidence JSONs `analysis/parity/p20_agent21_reference_flow_evidence.json`, `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent35_verification.json`, `p20_agent47_p86_scoring_flow_evidence.json`, `p20_agent9_host_integration.json` pin old values.

### Blocked
- No hard blocker. Original reference trace/save digests unavailable (p14 original-golden gate reference-only per docs/parity_playthrough.md and agent-12), so full original runtime parity cannot be claimed; only cooked/native evidence + recovered native placement/fam code checks.
- `p16_agent28_search_provenance_probe.py` needs `capstone` (not installed in this Python env) — optional.

## Next Move
1. Wait for/check background full build result; run `ctest --test-dir C:\dgps4-a44\work\par07_a44_build --output-on-failure` (full 198 if all built; at minimum `-R "playthrough|save|persistence|search_runtime|search_p16|p16_agent2|p16_agent39|session_controller|p16_agent12|p16_agent37|p16_agent20|p20_edge|runtime_parity"` and record exact pass counts). Also run `dg_save_bcs_tests.exe`, `dg_save_tests.exe`, `dg_persistence_tests.exe`, `dg_playthrough_tests.exe` if not in ctest regex.
2. Optionally run `p16_agent39_level_data_probe.py --check` on original exe and grep p16 CDO evidence JSON to cite exact lines (`SoulDropCount=3`, candidates `{8,7,3,9}`). Confirm old `search_runtime.cpp` host placement generated 12 entries (already inspected diff).
3. Update board progress with evidence summary.
4. Write `C:\dgps4-a44\repo\reports\helpers\par07-agent-44.md` with required headings: Summary; Findings (fresh vs old trace/save table, GVAS diff proof, normalized 9-opcode diff, p16/p87 original evidence, stale golden/docs/tool pins, independent agent-12 corroboration); Changes (report only; proposed fix scope on p20/p95 deliverables; no candidate branch edits by helper); Verification (commands, hashes, ctest results, tool outputs, original exe hash, verdict MISMATCH for stale candidate artifacts / GameData delta FAITHFUL / original runtime parity BLOCKED); Handoff/Next steps.
5. In `repo\` (branch `agent-44/help-par07`): add report, commit/push via `python bin\ps4-git.py deliver 44 par07 "par07 helper P07-C: explain p20 GameData/trace delta vs original, prove stale golden"`, then `python bin\fleet-board.py validate par07 --agent 44 --helper`, then `python bin\fleet-board.py helper-done par07 --agent 44 --note "P07-C MISMATCH: GameData 5752->4623 solely SoulAssignments 12->3 (p16 native, matches original CDO/probes); trace 732->733 fresh 47417b66 deterministic; stale golden/docs/pins need refresh; original reference trace unavailable"`. Also post summary reply in `#par07` if time (fleet-talk fetch is slow, >120s; run in background or skip if delivery validated).

## Relevant Files
- `C:\dgps4-a44\repo`: canonical clone on clean branch `agent-44/help-par07` (base eb38eb2d); report goes in `repo\reports\helpers\par07-agent-44.md`.
- `C:\dgps4-a44\work\par07_a44_cand`: detached candidate worktree at a520f1f1 (stale golden trace/golden json/docs, p16/p87 source, reports, fixtures, tools).
- `C:\dgps4-a44\work\par07_a44_build`: candidate build dir (full build in background); `\bin\dg_playthrough.exe`, `dg_save_bcs_tests.exe`, `dg_save_tests.exe`, `dg_persistence_tests.exe`.
- `C:\dgps4-a44\work\par07_a44_run1\` and `run2\`: fresh run artifacts (`trace.jsonl` 47417b66, `summary.json`, `save_state\GameData.sav` 7d65aa32, SystemData.sav, GameUserSettings.ini).
- `C:\dgps4-a44\work\par07_a44_old_run\`: old-golden reproduction outputs (trace 8b579471, GameData 7a3a1ba2 5752 B).
- `C:\dgps4-a44\work\par07_a44_old` + `par07_a44_old_build`: old commit 48388701 worktree/build.
- `C:\dgps4-a44\work\par07_a44_assign.py`, `par07_a44_gvas_diff.py`, `par07_a44_normdiff.py`, `par07_a44_normdiff.txt`, `par07_a44_gamedata_fresh.json`, `par07_a44_gamedata_old.json`, `par07_a44_proposed_golden.json`, `par07_a44_diff.py`: analysis scripts/outputs (proposed golden sha 75341afa).
- `C:\dgps4-a44\work\par07_a44_cand\analysis\parity\p20_full_playthrough.trace.jsonl` + `p20_trace_golden.json`: stale committed golden (8b579471 / 732 / 5752 7a3a1ba2).
- `C:\dgps4-a44\work\par07_a44_cand\docs\parity_playthrough.md`: stale pins (r15 hash f142f4ea/559 entries, 732 rec, GameData 5752/7a3a1ba2, check-golden PASS 8b579471).
- `C:\dgps4-a44\work\par07_a44_cand\reports\helpers\p16-agent-28.md`: recovered native placement contract + default-state 3 assignments probe.
- `C:\dgps4-a44\work\par07_a44_cand\reports\tasks\p87.md`: GetRoundCostBase 10 / GetCurrentFamAlcoholMax 0x144df0df0 / hardcoded 14 removal.
- `C:\dgps4-a44\work\par07_a44_cand\analysis\gameplay\extracted\data\game_levels.json`: cooked original DA_GameLevel_01 FamAlcoholMax 6/12/18 (sha d832d43a...).
- `C:\dgps4-a44\work\par07_a44_cand\src\gameplay\search_native_placement.h/.cpp`, `search_collection.cpp`, `search_runtime.cpp`, `main_game_session.cpp`: implementation evidence.
- `C:\dgps4-a44\work\par07_a44_cand\tools\parity\p20_trace_tool.py`, `p20_agent47_scoring_flow_audit.py`, `p20_agent21_reference_flow\run_reference_flow.py`: validation tooling and stale hardcoded pins.
- `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: original exe sha 9c657b78...; cache root `C:\dgps4-cache\original`.
- `C:\dgps4-a44\bin\fleet-board.py`, `bin\ps4-git.py`, `bin\fleet-talk.py`; `C:\dgps4-a44\repo\docs\ps4\ORIGINAL_VS_PORT_PARITY_AUDIT.md`, `P93_P95_BIG_TEAM_SPLIT.md`.

## Important Context
- Fresh trace **733 records / 99,258 B / sha 47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58**; committed golden **732 / 99,102 B / sha 8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8**; old golden reproduced exactly from 48388701.
- Fresh GameData **4,623 B sha 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851**; old **5,752 B sha 7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7**; difference is ONLY `SearchState.SoulAssignments` 12->3 (both GVAS roundtrip exact, unknown fields 0, schema `/Script/Bacchus.BCS_SaveGame`, SaveDataVersion 3).
- Old 12 assignments came from pre-p16 host-only placement (commit 48388701); fresh 3 = recovered native `DrawSearchAssignments` default state (`SoulDropCount=3`, `UniqueSoulDrawRate=80`, candidates `{8,7,3,9}`, exe 0x144e2c080/0x144de6870), exact match to p16-agent-28 probe and `test_search_runtime.cpp` expectations.
- Fresh trace also legitimately includes p87 fam changes: `level_runtime` event tick 2571 (`fam_alcohol_max=6`, `round_cost_base=10`) and Fam drink denominator `/6` (6 events) replacing stale host `14`; cooked DA_GameLevel_01 Rounds[0].FamAlcoholMax=6 and GetRoundCostBase base=10 confirm fresh. Owner's "solely SoulAssignments 12->3" describes GameData only, not full trace delta.
- Proposed golden (`work\par07_a44_proposed_golden.json`, 2,595 B sha `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`) passes `check-golden` on fresh trace; matches agent-12's independently proposed sha.
- Stale committed golden check-golden errors: trace_sha256, trace_bytes, records, record_counts(event 557 vs 558), cues, save_load digest/matches. agent47 fresh audit 77/79 (entries 559 vs 560; trace_hash expected 9b591e95... vs be9a6e1a...).
- Relevant ctest IDs in `par07_a44_build`: 20 dg_save_tests, 22 dg_save_bcs_tests, 98 p16_agent59_fam_conformance, 117 search_collection, 118 search_p06_vectors, 119 search_p16_agent46_vectors, 120 p16_agent17_search_catalog, 121 p16_agent53_count_drinks_tests, 122 search_p16_agent2_placement, 123 p16_agent39_level_data_tests, 124 p16_owner_recovered_placement_integration, 125 search_runtime, 126 search_p16_agent28_rebind, 131 p16_agent51_search_conformance, 132 p16_agent29_search_exe_conformance, 135 p16_agent20_p89_search_trace, 137 session_controller, 138 p16_agent12_fam_session, 139 p16_agent37_fam_session, 171 dg_persistence_tests, 194 dg_runtime_parity_trace_python_tests, 196 dg_playthrough_tests, 197 dg_playthrough_cli, 198 dg_p20_edge_flows_tests.
- Agent-12 P06-A (chat background-result) independently found same MISMATCH: 733 deterministic, rebuilt 48388701 reproduces golden, p87 (FamAlcoholMax 14->6 + level_runtime, session 560/be9a6e1a) + p16 placement (SoulAssignments 12->3) causal; original reference BLOCKED/ORIGINAL_PARITY_GAP (p02/p49 reference-only gate=false, no save digests/tick trace); suggests golden refresh + header literal/doc/evidence pins + agent47/21 updates.
- Fleet chat fetch commands can take >120 s due to git refs; run in background if needed. Report must avoid unchecked checkboxes.


## 99. ASSISTANT (seq 1269, 2027-01-01T02:54:04Z)

### Reasoning

Let me verify the report exists, check its size, and ensure no unchecked checkboxes. Then update board progress, deliver via ps4-git.py, validate, and helper-done. Let me first check the report and branch state.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44\\repo; git status --short; git branch --show-current; (Get-Item reports\\helpers\\par07-agent-44.md).Length; Select-String -Path reports\\helpers\\par07-agent-44.md -Pattern '^\\s*-\\s*\\[ \\]' | Measure-Object | Select-Object -ExpandProperty Count; git log --oneline -1"}
~~~~

Output:

~~~~
?? reports/helpers/par07-agent-44.md
agent-44/help-par07
24527
0
eb38eb2d Board: add par01-par14 original-vs-port parity tracks; fix helper rotation; shut down idle RDPs when no assignable work

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-board.py progress par07 90 --agent 44 --note \"P07-C analysis complete: fresh trace 733/47417b66, GameData 4623/7d65aa32; diff solely SoulAssignments 12->3 (p16 native) + p87 level_runtime; stale golden/docs/pins; ctest 198/198; writing report\"", "timeout": 120000}
~~~~

Output:

~~~~
PROGRESS FAILED: owned by agent-34

Exit code: 1
~~~~


## 100. ASSISTANT (seq 1283, 2027-01-01T02:54:55Z)

### Reasoning

Board progress requires ownership; as helper we might need `--helper` flag or use helper-progress. Let me check fleet-board.py help. Also deliver.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-board.py --help 2>&1 | Select-Object -First 60; python bin\\fleet-board.py helper-progress --help 2>&1 | Select-Object -First 20", "timeout": 60000}
~~~~

Output:

~~~~
usage: fleet-board.py [-h]
                      {list,show,next,claim,progress,request-help,clear-help,offer-help,helper-progress,helper-done,validate,done,release,my,watchdog-info,stats}
                      ...

Drunken Goddess PS4 shared 60-agent task board

positional arguments:
  {list,show,next,claim,progress,request-help,clear-help,offer-help,helper-progress,helper-done,validate,done,release,my,watchdog-info,stats}

options:
  -h, --help            show this help message and exit
usage: fleet-board.py helper-progress [-h] [--agent AGENT] [--note NOTE]
                                      task pct

positional arguments:
  task
  pct

options:
  -h, --help     show this help message and exit
  --agent AGENT
  --note NOTE

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\ps4-git.py deliver 44 par07 \"par07 helper P07-C: trace/GameData delta explained; fresh 733 trace 47417b66, GameData 4623 7d65aa32 solely SoulAssignments 12->3 (native p16); stale golden/docs pins flagged; ctest 198/198\" 2>&1 | Select-Object -Last 20", "timeout": 300000}
~~~~

Output:

~~~~
DELIVERED branch=agent-44/help-par07 sha=e269c72e1ab6deb6a0f50d9118d082b27bb8f9ca
e269c72e par07 helper P07-C: trace/GameData delta explained; fresh 733 trace 47417b66, GameData 4623 7d65aa32 solely SoulAssignments 12->3 (native p16); stale golden/docs pins flagged; ctest 198/198

 reports/helpers/par07-agent-44.md | 145 ++++++++++++++++++++++++++++++++++++++
 1 file changed, 145 insertions(+)

~~~~


## 101. ASSISTANT (seq 1297, 2027-01-01T02:55:02Z)

### Reasoning

Now validate and helper-progress/helper-done. Let's run validate with --helper, then helper-done. Also maybe helper-progress 95.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-board.py validate par07 --agent 44 --helper 2>&1 | Select-Object -Last 20; Write-Output \"validate_rc=$LASTEXITCODE\"", "timeout": 180000}
~~~~

Output:

~~~~
VALID par07 branch=agent-44/help-par07 commits_ahead=1 report=reports/helpers/par07-agent-44.md
validate_rc=0

~~~~


## 102. ASSISTANT (seq 1307, 2027-01-01T02:55:50Z)

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-board.py helper-done par07 --agent 44 --note \"P07-C MISMATCH (stale artifacts, delta faithful): fresh trace 733 rec 99258 B sha 47417b66 deterministic; GameData 4623 B sha 7d65aa32 vs old 5752 7a3a1ba2 differs ONLY SearchState.SoulAssignments 12->3 = recovered native DrawSearchAssignments/CDO (SoulDropCount=3, candidates {8,7,3,9}, probes 81/81+122/122); other trace deltas are p87 level_runtime + FamAlcoholMax 14->6 per cooked DA_GameLevel_01. Committed golden/docs/tool pins stale (check-golden fail, agent47 77/79, agent35 hard 19/20); proposed golden 75341afa matches agent-12; ctest 198/198. Original reference trace/save digest unavailable -> original runtime parity BLOCKED/ORIGINAL_PARITY_GAP\" 2>&1 | Select-Object -Last 15; Write-Output \"helper_done_rc=$LASTEXITCODE\"", "timeout": 180000}
~~~~

Output:

~~~~
HELPER DONE par07 agent-44 (commit 8f00bf7e2c53dce35cf7be6b2bb696994a08cdc8)
helper_done_rc=0

~~~~


## 103. ASSISTANT (seq 1315, 2027-01-01T02:56:40Z)

### Reasoning

Done. Post a short chat message to #par07? Fleet chat fetch is slow; say command likely commits/pushes. Could try background but not necessary. The deliverable is recorded. Maybe post a brief chat summary in #par07 using fleet-talk say, with timeout 120s. Let's attempt quickly.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a44; python bin\\fleet-talk.py say \"agent-44 P07-C helper-done (report reports/helpers/par07-agent-44.md, branch agent-44/help-par07): fresh p20 run = 733 rec / 99,258 B / sha 47417b66 deterministic (matches agent-12), GameData 4,623 B 7d65aa32 vs old 5,752 B 7a3a1ba2. Byte-level GVAS proof: only SearchState.SoulAssignments 12->3 (native p16 DrawSearchAssignments CDO SoulDropCount=3, candidates {8,7,3,9}; probes 81/81+122/122 on orig exe). Other trace delta: p87 level_runtime + FamAlcoholMax /14->/6 per cooked DA_GameLevel_01. Committed golden/docs/agent21/47/35 pins are stale (check-golden FAIL, agent47 77/79, agent35 hard 19/20); proposed golden 75341afa passes. ctest 198/198. Original reference trace/save digest unavailable -> original runtime parity BLOCKED/gap; needs golden+docs+audit-pin refresh on p95.\" --thread par07 2>&1 | Select-Object -Last 6", "timeout": 180000}
~~~~

Output:

~~~~
sent #par07 -> all: agent-44 P07-C helper-done (report reports/helpers/par07-agent-44.md, branch agent-44/help-par07): fresh p20 run = 733 rec / 99,258 B / sha 47417b66 determinist

~~~~


## 104. ASSISTANT (seq 1325, 2027-01-01T02:56:46Z)

### Text

P07-C helper work is delivered and marked done on the board.

**Delivered:** `reports/helpers/par07-agent-44.md` on branch `agent-44/help-par07` (commit `e269c72e`), validated (`VALID ... commits_ahead=1 report=...`) and recorded via `helper-done` (board commit `8f00bf7e`), with a summary posted to `#par07`.

**Verdict:** MISMATCH on committed p20 artifacts (stale golden/docs/pins); the fresh `GameData.sav` / trace delta itself is deterministic, byte-for-byte explained, and faithful to recovered original evidence. Full original runtime parity remains a documented gap (no original reference trace or populated-save digest).

Key verified facts:
- Fresh build (`a520f1f1`): trace 733 records / 99,258 B / `47417b66…`; `GameData.sav` 4,623 B / `7d65aa32…`. Old golden reproduced byte-exact from pre-merge `48388701`: 732 / 99,102 B / `8b579471…`, GameData 5,752 B / `7a3a1ba2…`.
- Typed GVAS swap proof: the only difference is `SearchState.SoulAssignments` 12 → 3 entries, matching recovered native `DrawSearchAssignments` CDO defaults (`SoulDropCount=3`, `SoulSpotCandidates={8,7,3,9}`; original-exe probes 81/81 and 122/122, 875/875 Unicorn vectors).
- Remaining trace deltas are p87's recovered level runtime: inserted `level_runtime` at line 140 (`fam_alcohol_max=6`, `round_cost_base=10`) and six Fam drink denominators `/14 → /6`, matching cooked `DA_GameLevel_01`. Requested lines 724/728/732 shift to 725/729/733.
- ctest 198/198 passed; stale golden fails `check-golden`, agent47 audit 77/79, agent35 hard checks 19/20. Proposed golden (`75341afa…`) matches agent-12's independent result and passes.
- Handoff lists exact files/constants to refresh on p95, plus a pre-existing caveat that `start_search_from_lose()` doesn't regenerate assignments (flagged for the p16/r18 owner).


## 105. IDLE (seq 1331, 2027-01-01T02:56:49Z)

_outcome=succeeded_

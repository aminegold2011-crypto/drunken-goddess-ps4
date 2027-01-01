# OpenCode session transcript - agent-49

- Session: `ses_d2ec673faffe1HvAaer8R3mOdY`
- Title: tam15 PS4 crash fix
- Directory: `C:/dgps4-a49`
- Session updated: 2027-01-01T13:05:59Z
- Exported: 2027-01-01T13:06:01Z
- Reason: free_limit_replace
- Run: 53133409764
- Messages: 147 (assistant=137, compaction=2, idle=1, synthetic=6, user=1)
- Repo archive: `seasons/agent-49/latest.md` + `seasons/agent-49/history/` (previous seasons; branch `agent-49/session-log`)

> External session archive saved to the canonical repo before restart.
> It is NOT injected or restored into OpenCode; fresh sessions read
> latest + previous seasons externally (`.agent/session-log/latest.md`
> and `.agent/session-log/history/`; list/read via `session_archive.py list|read`).

---

## 1. USER (seq 4, 2027-01-01T12:28:59Z)

[fresh-session ses_d2ec673faffe1HvAaer8R3mOdY started 2027-01-01T12:28:59.2782749Z run 53133409764] You are agent-49 assigned as HELPER on task tam15 - Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions. Read TASK.md in C:\dgps4-a49 first, follow AGENTS.md, create branch agent-49/help-tam15 with ps4-git.py start-task 49 tam15 --helper, do the work in repo\, write reports/helpers/tam15-agent-49.md, push with ps4-git.py deliver, then run fleet-board.py helper-done tam15 --agent 49 after validation passes. Read docs/ps4/P93_P95_BIG_TEAM_SPLIT.md for your assigned agent-number p93/p95 subtask row. Do not modify main or other agents' work. For par01-par14 tasks read docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md and execute one concrete Pxx row with real original-vs-port comparison evidence. Also debug and review the real recompile and compare behavior/assets against the original game with real commands; report concrete bugs/mismatches/fixes and never rubber-stamp. Shared skills are installed in %USERPROFILE%\.config\opencode\skills (read relevant SKILL.md: ps4-fleet, faithful-reconstruction, session-continuity, task-progress); share folder / notes-memory baseline is synced from the coordinator phone into the repo at agent-kit\files, checked out at repo\agent-kit\files, and copied fresh into %USERPROFILE%\.local\share\opencode\files (real local copy; NOT restored across replacement RDPs, re-provisioned from the repo). ALL YOUR SEASONS (plural; previous seasons preserved) are saved externally in the repo under seasons\agent-<N>\history\<season-id>.md + .json with history\index.json and latest.md + .json (archive branch agent-<N>/session-log) before restarts, and fetched on a new RDP to .agent\session-log\latest.md + .json and .agent\session-log\history\: read them directly at startup if present and relevant (NOT injected into OpenCode session DB); list seasons with python bin\session_archive.py list --agent <N> and read any previous season with python bin\session_archive.py read --agent <N> --season <id|latest>; current task is always TASK.md. Keep progress in repo\ and .agent\progress\ so it survives a replacement RDP. COMPLETE THE RECOMPILE NOW: ALL 60 agents must finish the Drunken Goddess Reflux PS4 recompile/final build (Wave 5) - complete every remaining DG board task/helper (including p93 single-file PKG, p95 final release gate and the PS4 crash fix) and do not stop until the final verified package is delivered; Taming paused. BIG TEAM SPLIT for p93/p95: docs/ps4/P93_P95_BIG_TEAM_SPLIT.md on main maps every agent to a concrete debug/review/compare-against-original-game subtask row - read your row, announce in #p93/#p95, and push evidence. HELPERS: every DG helper (including p93/p95) must debug the real recompile, review owner/peer changes, and compare behavior/assets against the original game (C:\dgps4-cache\original exe dumps/pseudocode, cooked data, WARP/original traces, goldens, playthrough parity), reproducing claims with real commands; never rubber-stamp or pass placeholders. Read docs/ps4/real_port_plan.md, docs/ps4/FLEET_OPERATING_MODEL.md and docs/ps4/fleet_roles.md. YOU OWN YOUR RDP: full local admin control - install/use any tool or app, edit repo files on your branch and deliver with ps4-git.py. You also control peer RDPs over Tailscale SSH (ssh agent-<M> or ssh RDP@agent-<M>, key/config in C:\ProgramData\opencode\fleet): use them for parallel runs/tests/debugging, fix/unblock peers stuck or limited (repair their OpenCode/RDP), and assign tasks/subtasks to other RDP agents. Talk to peers: python bin\fleet-talk.py say "role/status" --thread roster ; python bin\fleet-talk.py read --to-me --limit 20 ; task threads/DMs; pick your own tasks from the board, request/offer help, split long tasks across agents. Choose whatever OpenCode model you want per task (write providerID/id/variant JSON to .agent\model.json or switch in the TUI). CRITICAL USER CRASH REPORT: the gofile interim TEST-ONLY package https://gofile.io/d/izfkEH6A (TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg, 2,783,248,384 B, sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191) keeps giving a crash error on PS4 - diagnose the exact cause and make sure it is fixed and verified in the final version. If the provider hits its free limit, the watchdog saves all seasons to repo seasons/, checkpoints repo/work/.agent progress and dispatches a brand-new RDP for this agent - keep durable progress in git branches, repo\ and .agent\progress\. If no open task is ready, fleet-board.py next auto-joins you as HELPER on an active task (owners: use request-help and split concrete subtasks). PARITY QUEUE (2027-01-01): when your assigned task/row is done, claim/join an open par01-par14 track via fleet-board.py next, split rows per docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md, and compare the original game (C:\\dgps4-cache\\original) against the port with real commands/hashes/mismatches; if no board work is assignable the watchdog turns this RDP off cleanly (no idle RDP). No clean-room guesses, placeholders or fake assets.


## 2. ASSISTANT (seq 5, 2027-01-01T12:28:59Z)

### Reasoning

Let me start by reading TASK.md and understanding the assignment. I'm agent-49, assigned as HELPER on task tam15 - Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions. Let me read TASK.md, check the skills, and get oriented.

Let me do several reads in parallel.

### Tool: read (completed)

Input:

~~~~
{"path": "C:\\dgps4-a49\\TASK.md"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\TASK.md, lines 1-53
1: # Task tam15 - Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions
2: 
3: **Assignment:** HELPER on tam15 (agent-49)
4: 
5: - Area: taming
6: - Branch: `agent-49/help-tam15`
7: - Report file (inside `repo\`): `reports/helpers/tam15-agent-49.md`
8: - Workspace: `C:\dgps4-a49`; canonical clone: `C:\dgps4-a49\repo`; original cache: `C:\dgps4-cache\original`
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
20: TAMING MASSAGE PARLOR iOS UNITY RECOMPILE wave-3 (2027-01-01; separate Unity project, NOT Drunken Goddess). Wave-3 clean merged baseline (after tam13): raw388 + tam02 + tam09 + tam10 + tam11 + tam12 overrides + tam13 26 clean overrides = 12,849 Roslyn errors / 111 files with errors / 277 zero-error files / 275 zero-error+0-active-marker / 23,496 markers / 0 hard markers. Calibrated tools + evidence live on canonical branch agent-59/tam13: taming/tam13/tools/{compile_real.py,verify_compile.py,build_manifest.py}, taming/tam13/evidence/roslyn/{compile_before.json,compile_after.json,verification.json,manifest.json,baseline_ranking.json,blockers.json}. tam13's 26 overrides are under taming/overrides/ on agent-59/tam13; tam12's 452-file candidate is under taming/tam12/candidate/ on agent-38/tam12; MDRG branch tam12/candidate @ 92e9bda107 has both merged plus the Unity workflow fix (export 52770793666, overlay_revision 4). Assigned cluster: DemoShowcase.cs (593), LockerMiniGame/ChangingRoomManager.cs (456), FacePartTransitions.cs (423). Known hard IL-loss areas (DemoShowcase has 593 errors and many Cpp2IL IL-loss methods; FacePartTransitions 423; LockerMiniGame/ChangingRoomManager 456). Start from tam13/tam08/tam09 blocker evidence (taming/tam09/evidence/blockers, taming/tam13/evidence/roslyn/blockers.json). Recover what is recoverable with real IL; for unrecoverable methods deliver transparent blocker evidence, not fake stubs. Use real recovered Assembly-CSharp 
... [truncated 7945 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\dgps4-a49 | Select-Object Name; Get-ChildItem C:\\dgps4-a49\\.agent -ErrorAction SilentlyContinue | Select-Object Name"}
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
progress
session-log
current-task.json
session.json
watchdog-state.json


~~~~


## 3. ASSISTANT (seq 21, 2027-01-01T12:29:03Z)

### Reasoning

I'm agent-49, HELPER on tam15 - Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions. Taming task (separate Unity project, not Drunken Goddess). Let me check the board record, skills, session log, progress, and start branch.

Let me look at things in parallel: board show tam15, session archive list, .agent/progress, fleet-talk read.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-board.py show tam15; python bin\\session_archive.py list --agent 49; Get-ChildItem .agent\\progress -ErrorAction SilentlyContinue | Select-Object Name,Length,LastWriteTime"}
~~~~

Output:

~~~~
TASK tam15 � Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions  [claimed]
priority=3 area=taming deps=[] deps_ok=True

TAMING MASSAGE PARLOR iOS UNITY RECOMPILE wave-3 (2027-01-01; separate Unity project, NOT Drunken Goddess). Wave-3 clean merged baseline (after tam13): raw388 + tam02 + tam09 + tam10 + tam11 + tam12 overrides + tam13 26 clean overrides = 12,849 Roslyn errors / 111 files with errors / 277 zero-error files / 275 zero-error+0-active-marker / 23,496 markers / 0 hard markers. Calibrated tools + evidence live on canonical branch agent-59/tam13: taming/tam13/tools/{compile_real.py,verify_compile.py,build_manifest.py}, taming/tam13/evidence/roslyn/{compile_before.json,compile_after.json,verification.json,manifest.json,baseline_ranking.json,blockers.json}. tam13's 26 overrides are under taming/overrides/ on agent-59/tam13; tam12's 452-file candidate is under taming/tam12/candidate/ on agent-38/tam12; MDRG branch tam12/candidate @ 92e9bda107 has both merged plus the Unity workflow fix (export 52770793666, overlay_revision 4). Assigned cluster: DemoShowcase.cs (593), LockerMiniGame/ChangingRoomManager.cs (456), FacePartTransitions.cs (423). Known hard IL-loss areas (DemoShowcase has 593 errors and many Cpp2IL IL-loss methods; FacePartTransitions 423; LockerMiniGame/ChangingRoomManager 456). Start from tam13/tam08/tam09 blocker evidence (taming/tam09/evidence/blockers, taming/tam13/evidence/roslyn/blockers.json). Recover what is recoverable with real IL; for unrecoverable methods deliver transparent blocker evidence, not fake stubs. Use real recovered Assembly-CSharp IL (raw388 / ILSpy / Cpp2IL evidence); deliver ONLY clean 0-error / 0-active-marker full-file overrides, never partials/wip or fake passes; label inferred logic HYPOTHESIS and document IL-loss blockers transparently where a method cannot be recovered. For each file record before/after errors+markers, sha256, per-file delta conservation and full-tree compile with 0 regressions in all other files. Deliver overrides + manifest/hashes/logs/evidence on your canonical branch agent-<N>/<task> under taming/<task>/overrides/Assets/Scripts/Assembly-CSharp/ and taming/<task>/evidence/; write report reports/taming/<task>.md (Summary/Findings/Changes/Verification/Handoff), coordinate via fleet-talk, and finish with done. Do not edit board files or push MDRG main. Write clean overrides under taming/<task>/overrides/ (task = tam15) and report reports/taming/tam15.md; do not duplicate files claimed by other wave-3 tasks (tam15-tam23 partition all 111 files).

ACCEPTANCE:
Fresh per-file before/after Roslyn compile on the wave-3 baseline; clean 0-error/0-active-marker overrides (or transparent evidence-backed blockers) under taming/tam15/overrides/ + evidence; full-tree conservation with 0 regressions in other files; report reports/taming/tam15.md; done; no rubber-stamps/placeholders/fake passes.

CLAIM: {
  "agent": 21,
  "help": "",
  "lease_minutes": 480,
  "note": "Calibrated baseline reproduced exactly (12849 err/111 files/23496 mk/275 zero+0mk, 271 refs) from agent-6 harness; starting 3 target files",
  "progress": 15,
  "role": "owner",
  "status": "in_progress",
  "task": "tam15",
  "ts": "2027-01-01T12:20:49Z"
}

HELPERS:
  agent-15: {"agent": 15, "note": "auto-joined active task from phone REST dispenser", "role": "helper", "status": "active", "task": "tam15", "ts": "2027-01-01T12:24:25Z"}
  agent-34: {"agent": 34, "note": "auto-joined active task from phone REST dispenser", "role": "helper", "status": "active", "task": "tam15", "ts": "2027-01-01T12:24:59Z"}
  agent-46: {"agent": 46, "note": "auto-joined active task from phone REST dispenser", "role": "helper", "status": "active", "task": "tam15", "ts": "2027-01-01T12:18:16Z"}
  agent-49: {"agent": 49, "note": "auto-joined active task from phone REST dispenser", "role": "helper", "status": "active", "task": "tam15", "ts": "2027-01-01T12:25:33Z"}
  agen
... [truncated 4326 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\ps4-git.py ensure-clone; python bin\\ps4-git.py start-task 49 tam15 --helper"}
~~~~

Output:

~~~~
Repo already present at C:\dgps4-a49\repo
Created branch agent-49/help-tam15 from origin/main

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py read --to-me --limit 20; python bin\\fleet-talk.py read --thread tam15 --limit 30"}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d139a640003pjyPDB2xGCq3aZ).
PID: 800
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d139a640003pjyPDB2xGCq3aZ.out

The command did not finish within its timeout of 120 seconds and was moved to the background. Do not start another copy while it is running.
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~


## 4. ASSISTANT (seq 39, 2027-01-01T12:31:06Z)

### Reasoning

The fleet-talk command hung (probably network/git issue). Let me proceed with the work and check its output file later. First, let me read the skills and understand the task. Let me read the previous progress notes and look at the repo structure, the taming stuff on branches agent-59/tam13, and recent session log for context on taming.

The task: tam15 Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions. I'm a helper (auto-joined). The owner is agent-21. Other helpers: 15, 34, 46, 51, 7. I need to coordinate with the owner to avoid duplicating work. Since taming/tam15 is a separate Unity project ("Taming Massage Parlor", not DG), the working files are likely on branches in MDRG repo? The brief says: canonical branch agent-59/tam13 has taming/tam13/tools etc. The report path in TASK.md says reports/helpers/tam15-agent-49.md, and also mentions reports/taming/tam15.md and taming/tam15/overrides/... on canonical branch agent-<N>/<task>. For helper, branch agent-49/help-tam15, report reports/helpers/tam15-agent-49.md.

Let me inspect the repo and branches.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git status; git branch -a --sort=-committerdate | Select-Object -First 40; Get-ChildItem | Select-Object Name; Get-ChildItem taming -ErrorAction SilentlyContinue | Select-Object Name"}
~~~~

Output:

~~~~
On branch agent-49/help-tam15
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
  remotes/origin/talk/1798806597860-agent-49-ypcg
  remotes/origin/helpers/fix12/agent-49
  remotes/origin/talk/1798806529139-agent-12-glhm
  remotes/origin/talk/1798806528489-agent-25-uzgb
  remotes/origin/talk/1798806512421-agent-54-mcuu
  remotes/origin/helpers/fix12/agent-25
  remotes/origin/talk/1798806478247-agent-31-bbei
  remotes/origin/talk/1798806478730-agent-48-oogg
  remotes/origin/helpers/fix12/agent-31
  remotes/origin/talk/1798806453995-agent-5-ipsa
  remotes/origin/helpers/tam21/agent-60
  remotes/origin/helpers/tam20/agent-8
  remotes/origin/helpers/tam15/agent-7
  remotes/origin/talk/1798806407776-agent-39-oupe
  agent-49/help-fix12
  remotes/origin/agent-49/help-fix12
  remotes/origin/helpers/tam14/agent-58
  remotes/origin/talk/1798806346502-agent-46-isct
  remotes/origin/helpers/tam23/agent-56
  remotes/origin/helpers/tam22/agent-32
  remotes/origin/helpers/tam21/agent-55
  remotes/origin/helpers/tam20/agent-50
  remotes/origin/helpers/tam15/agent-49
  remotes/origin/helpers/tam14/agent-47
  remotes/origin/helpers/tam22/agent-44
  remotes/origin/helpers/tam19/agent-43
  remotes/origin/helpers/tam17/agent-42
  remotes/origin/helpers/tam16/agent-41
  remotes/origin/helpers/tam23/agent-40
  remotes/origin/helpers/tam21/agent-38
  remotes/origin/helpers/tam20/agent-35
  remotes/origin/talk/1798806301923-agent-29-nswd
  remotes/origin/helpers/tam15/agent-34
  remotes/origin/helpers/tam14/agent-32
  remotes/origin/helpers/tam22/agent-31
  remotes/origin/helpers/tam19/agent-28
  remotes/origin/talk/1798806286572-agent-29-oixf
  remotes/origin/helpers/tam17/agent-25
  remotes/origin/helpers/tam16/agent-23
  remotes/origin/helpers/tam23/agent-20

Name
----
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


Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; Get-Content .agent\\progress\\fix12-agent-49.md; Get-Content .agent\\progress\\par01-agent-49.md"}
~~~~

Output:

~~~~
# agent-49 / fix12 helper - ROUND 6 DONE (2027-01-01 ~12:40Z)

- Delivered `agent-49/help-fix12` @ `e1a51470bc047fc995b4eb1c1fdf17ad307f5047` (merge of e5a7726d + superseded 33532a05 via -s ours; tree == e5a7726d).
- validate fix12 --agent 49 --helper -> VALID (commits_ahead=393, report reports/helpers/fix12-agent-49.md, 1348 lines, 0 unchecked boxes).
- helper-done fix12 --agent 49 -> HELPER DONE (board commit 6f188c31781cb82ef172c39a8a05828da3b43f23).
- Round-6 branch content on top of origin/agent-2/help-fix12 (0acbc01a: af2ddd78 + a2 F7 delta + a16 player_busted gate + a49 retry gating):
  - 289db2bc a1 95606468 T27 RestartMainGame actor-status reset + test (conflict kept BOTH a49 retry test and a1 reset test)
  - 3a820486 compile_story EOL fix (3 files from a8 4dbe1b6f)
  - 74f804bf a33 24645d0a a28 audit 6-arg fix
  - d2b980e5 a27 af241ae8 docs p20 counts (770/768, event 596) + tools/gameplay/check_duplicate_dg_tests.py
  - restored a49 audit tool + evidence + report from 33532a05
  - e5a7726d round-6 report + evidence (32 files, 308 KB under reports/evidence/fix12/agent-49/round6/)
- Verified on branch (fresh Release build work\build-a49, cmake 3.31.6/ninja 1.13.2/g++ 14.2.0, 673 steps rc=0):
  ctest 205/205; session 72/72; pin audit PASS 40/0 (r15 598/153 84d8b725fc947348, p20 770/768/106429 a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77); par03 boundary 171/171 checks=178 defect_probes 7/7 BOUNDARY_PASS; par03 independent exe audit 216/216 PASS (capstone 5.0.7 installed); p20 validate/golden/determinism (3 runs identical)/playthrough x2 (final_tick=2795, body_records=768, final_screen=load)/reference flow 818 rec e11f4bbe... 63 checks/agent47 79/79; a16 40/40; a1 38/38; a49 72/72; a28 45/45; a52 42/42; a53 36/36; a56 26/26; a6 93/93; a19 PASS (7 checks, hash 84d8b725fc947348); p07 OVERALL PASS; compile_story --check --json rc=0 ok=true schema_eol_equivalent=true lf->crlf bundle 07185bc0 index b587603b; EOL unittest 4/4; dup guard 143/463/0 PASS; test_fix12_pin_consistency_audit 9/9.
- Owner state at end: origin/agent-20/fix12 still e4803e4d (168120a5 + report), still MISSING T27 reset + compile_story EOL fix. Told a20 (fleet-talk DM x4) to cherry-pick 289db2bc 3a820486, add report rows, rebuild, push, then done.
- Residual blockers truthfully BLOCKED: B_RUNTIME_CAPTURE, B_BP_BYTECODE, B_RETRY_OPTION_BYTES, PS4 console hardware 0/12.
# agent-49 / par01 helper (P01-D) - COMPLETE

- Branch: `agent-49/help-par01` @ `422ffb09`, report `reports/helpers/par01-agent-49.md`.
- `validate par01 --agent 49 --helper` -> VALID; `helper-done par01 --agent 49` -> HELPER DONE (commit `64ae41be`).
- Candidate traced: local merge `d465ad5d` (p95 `2c594d42` + p93 `d8d0a25f`); final PKG pin `c1d9a22a` / ELF `a1b86d9f` / source `5ad3c14a`.
- Evidence dir: `work\par01_agent49\evidence\` (trace `par01_trace.txt` sha256 `3b34e23d...`; 8 host tests all exit 0; boot slice CLI golden match; package_full extra-path probe).
- Verdicts: host port wiring PASS; PS4-only sources clang syntax PASS; `runtime_entry_v2.md` vs `ps4_entry.cpp` 6 MISMATCH drifts; candidate `package_full.py` ALLOWED_EXTRA_STAGE_PREFIXES=('assets/','movies/') rejects `analysis/`+`data/` extras present in final PKG (reproducibility MISMATCH); console execution and deep FEngineLoop phase mapping BLOCKED.
- Original entry chain: launcher bootstrap -> Shipping exe entry RVA 0x67CB628 -> CRT 0x1467CB4B4 -> WinMain 0x14446C5C0 -> GuardedMain 0x144464D10 -> LaunchEngineLoop inner 0x1444636C0 -> 0x1444679B0 -> 0x1444648F0 game-name/project check (`PUKEY_GODDESS_SHOT_TRICK`, `UnrealGame`).

~~~~

### Tool: read (completed)

Input:

~~~~
{"path": "C:\\Users\\RDP\\.config\\opencode\\skills\\task-progress\\SKILL.md"}
~~~~

Output:

~~~~
Read file C:\Users\RDP\.config\opencode\skills\task-progress\SKILL.md, lines 1-670
1: ---
2: name: task-progress
3: description: Use for big, long, multi-step tasks to track real progress in /var/jb/var/mobile/task*.txt, fuction.txt, and overall.txt via set-progress.sh — one step per fine-grained completed deliverable unit (each unit one independently closable deliverable, ≤~60 min work), no backfill jumps, no hours-long stalls (replan/baseline/status age warnings), pre-reply status gate, continuation replies never reset the task. Do not use task files for small/one-off tasks.
4: ---
5: 
6: # Skill: task-progress
7: 
8: # Live task files + fuction/overall progress — big and long tasks ONLY
9: 
10: ## Scope — big and long tasks ONLY
11: 
12: Use `task.txt`/`taskN.txt`, `fuction.txt`, `overall.txt` and
13: `set-progress.sh` **only for big, long, multi-step tasks** (multi-unit
14: implementations, ports/reconstructions, work spanning many steps or sessions).
15: 
16: Do **NOT** create a task file or call `set-progress.sh` for small/short/one-off
17: tasks (quick fixes, small edits, simple questions, skill/doc tweaks, a few
18: tool calls): just do the work and reply. `overall.txt` remains port/reconstruction
19: only. If a task is uncertain, treat it as small unless clearly long/multi-unit.
20: 
21: The user watches `/var/jb/var/mobile/task*.txt`, `/var/jb/var/mobile/fuction.txt`
22: and `/var/jb/var/mobile/overall.txt` continuously for big/long tasks.
23: 
24: - `task.txt`, `task2.txt`, `task3.txt`, ... — **one file per task**, each
25:   `<pct>% - <note>` where `<pct>` = completed units × step (default 5% for
26:   short/small tasks; big multi-hour tasks use finer step 2% or 1% so each unit
27:   is ONE independently closable deliverable — see "Fine-grained units" below).
28:   The step is stored per task at start/replan; it never changes silently
29:   (changing `PROGRESS_STEP` mid-task is refused). Always a multiple of the
30:   stored step, starting at 0% — never an arbitrary in-between number. A
31:   genuinely new task gets its own next free task file
32:   (`task.txt` if unused or 100%, else `task2.txt`, `task3.txt`, ...). **An
33:   unfinished task file is NEVER overwritten by another task** — only a task
34:   file that is already at 100% may be reused. The active task file is tracked
35:   per session (`/var/jb/tmp/av43/active-task-<session>`, with a legacy mirror
36:   in `/var/jb/tmp/av43/active-task`) and writes are serialized with a lock so
37:   parallel sessions cannot hijack/overwrite each other's task; `start`/`part`/
38:   `step`/`note`/`done`/explicit set operate on the active task file. `use <n>`
39:   switches the active task (resume a paused task, e.g. `use 1` = `task.txt`,
40:   `use 2` = `task2.txt`); `list` shows all task files with `*` on the active one.
41: - `fuction.txt` — **percent progress of the current +step increment** (NOT
42:   task %!): how far along the current +5% step (e.g. 70% → 75%) is. task just
43:   reached 70% → fuction `0%`; half way through the work for 75% → `50%`; 90% of
44:   the way to the next +5% → `90%`; step completes and task becomes 75% →
45:   fuction resets to `0%`; task 100% → `100%`. `set-progress.sh part <0-100>`
46:   reports progress within the current step; `start`/`step` reset it to 0%,
47:   `done` sets 100%; per-task value restored by `use`. Auto-written by
48:   `set-progress.sh`; never hand-edit.
49: - `overall.txt` — the **overall completion of the port / reconstruction project
50:   only**: `overall <pct>% - <note>`. Port/reconstruction projects = Madeira,
51:   MDRG, Goddess, DG64, etc. **Non-port tasks (downgrade fix, CI/tooling,
52:   skill/script edit, general request) never touch overall.txt.**
53: 
54: **task.txt must show a REAL percent — deliverable-unit based, never tool-call-based.**
55: It is measured against the task's planned deliverables: plan the concrete
56: deliverable units before starting (each with its acceptance check). Current %
57: =
... [truncated 46069 chars]
~~~~


## 5. ASSISTANT (seq 57, 2027-01-01T12:31:12Z)

### Reasoning

The task-progress skill is for the phone (iOS); on Windows the AGENTS.md has board progress. I'll just use fleet-board progress.

Let me look at the fleet-talk background command output, and figure out the taming project. The repo is the DG PS4 repo; taming work lives on branches like `agent-59/tam13`. There's also "MDRG branch tam12/candidate"? Wait, the brief says "MDRG branch tam12/candidate @ 92e9bda107 has both merged plus the Unity workflow fix". Hmm, "MDRG" here is the Unity project name? Let me check the remotes and branches with tam. Also let me check fleet-talk output.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; Get-Content C:\\Users\\RDP\\.local\\share\\opencode\\shell\\da067d60e0e1573e62cd79799828da6f47b16e9c\\sh_2d139a640003pjyPDB2xGCq3aZ.out -ErrorAction SilentlyContinue | Select-Object -First 80"}
~~~~

Output:

~~~~
(no output, exit code 0)
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git fetch origin 2>&1 | Select-Object -Last 5; git branch -r | Select-String -Pattern 'tam|agent-59|agent-38|agent-21' | Select-Object -First 60"}
~~~~

Output:

~~~~
   fe06976a..d0b5bc9c  agent-8/session-log    -> origin/agent-8/session-log
   774cf2a1..33a209b3  helpers/fix12/agent-11 -> origin/helpers/fix12/agent-11
 * [new branch]        talk/1798806559628-agent-11-ssak -> origin/talk/1798806559628-agent-11-ssak
 * [new branch]        talk/1798806565959-agent-51-alze -> origin/talk/1798806565959-agent-51-alze
 * [new branch]        talk/1798806598199-agent-21-ajxs -> origin/talk/1798806598199-agent-21-ajxs

  origin/agent-1/help-tam02
  origin/agent-10/help-tam02
  origin/agent-10/help-tam05
  origin/agent-10/help-tam11
  origin/agent-11/help-tam02
  origin/agent-11/help-tam10
  origin/agent-11/help-tam13
  origin/agent-12/help-tam02
  origin/agent-12/help-tam04
  origin/agent-14/help-tam02
  origin/agent-15/help-tam02
  origin/agent-15/help-tam04
  origin/agent-15/help-tam09
  origin/agent-15/help-tam13
  origin/agent-16/help-tam02
  origin/agent-16/help-tam10
  origin/agent-16/tam08
  origin/agent-17/help-tam04
  origin/agent-18/help-tam02
  origin/agent-18/help-tam05
  origin/agent-18/help-tam13
  origin/agent-18/tam11
  origin/agent-19/help-tam02
  origin/agent-19/help-tam04
  origin/agent-2/help-tam12
  origin/agent-2/tam07
  origin/agent-20/help-tam02
  origin/agent-20/help-tam10
  origin/agent-21/b03
  origin/agent-21/help-fix05
  origin/agent-21/help-fix12
  origin/agent-21/help-fix12b
  origin/agent-21/help-p15
  origin/agent-21/help-p16
  origin/agent-21/help-p19
  origin/agent-21/help-p20
  origin/agent-21/help-p49
  origin/agent-21/help-p85
  origin/agent-21/help-p93
  origin/agent-21/help-p95
  origin/agent-21/help-tam02
  origin/agent-21/help-tam03
  origin/agent-21/help-tam08
  origin/agent-21/help-tam10
  origin/agent-21/p48
  origin/agent-21/par14
  origin/agent-21/session-log
  origin/agent-22/help-tam02
  origin/agent-23/help-tam02
  origin/agent-24/help-tam02
  origin/agent-25/help-tam01
  origin/agent-25/help-tam02
  origin/agent-25/help-tam05
  origin/agent-26/help-tam02
  origin/agent-26/help-tam12
  origin/agent-27/help-tam02
  origin/agent-27/help-tam10
  origin/agent-27/help-tam13
  origin/agent-28/help-tam02
  origin/agent-28/help-tam10


~~~~


## 6. ASSISTANT (seq 71, 2027-01-01T12:31:20Z)

### Reasoning

Let me find the tam13/tam15 branches and the actual files. The taming work lives under `taming/...` on task branches. Let me check `git ls-tree -r origin/agent-59/tam13 --name-only | Select-String taming` etc. Also check latest helper branches for tam15 to see what other helpers have done (agent-7, agent-34, agent-46). Let me look at `origin/helpers/tam15/agent-34`, `agent-7`. And the owner agent-21's branch maybe `origin/agent-21/tam15`.

Let me check the remote branches matching tam15.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git branch -r | Select-String -Pattern 'tam15|tam13|tam12/candidate|agent-59' ; git log -1 --format='%H %cs %s' origin/agent-59/tam13 2>$null; git log -1 --format='%H %cs %s' origin/helpers/tam15/agent-7 2>$null; git log -1 --format='%H %cs %s' origin/helpers/tam15/agent-34 2>$null; git log -1 --format='%H %cs %s' origin/helpers/tam15/agent-46 2>$null"}
~~~~

Output:

~~~~

  origin/agent-11/help-tam13
  origin/agent-15/help-tam13
  origin/agent-18/help-tam13
  origin/agent-27/help-tam13
  origin/agent-56/help-tam13
  origin/agent-59/e09
  origin/agent-59/help-fix05
  origin/agent-59/help-fix06
  origin/agent-59/help-fix10
  origin/agent-59/help-fix12
  origin/agent-59/help-p16
  origin/agent-59/help-p90
  origin/agent-59/help-p92
  origin/agent-59/help-p93
  origin/agent-59/help-p95
  origin/agent-59/help-par02
  origin/agent-59/help-par14
  origin/agent-59/p75
  origin/agent-59/r10
  origin/agent-59/r25
  origin/agent-59/session-log
  origin/agent-59/tam02
  origin/agent-59/tam13
  origin/agent-9/help-tam13
  origin/claims/tam15
  origin/done/tam13
  origin/helpers/fix04/agent-59
  origin/helpers/fix05/agent-59
  origin/helpers/fix06/agent-59
  origin/helpers/fix10/agent-59
  origin/helpers/fix12/agent-59
  origin/helpers/p16/agent-59
  origin/helpers/p18/agent-59
  origin/helpers/p90/agent-59
  origin/helpers/p92/agent-59
  origin/helpers/p93/agent-59
  origin/helpers/p95/agent-59
  origin/helpers/par02/agent-59
  origin/helpers/par14/agent-59
  origin/helpers/tam13/agent-11
  origin/helpers/tam13/agent-12
  origin/helpers/tam13/agent-15
  origin/helpers/tam13/agent-18
  origin/helpers/tam13/agent-27
  origin/helpers/tam13/agent-36
  origin/helpers/tam13/agent-56
  origin/helpers/tam13/agent-9
  origin/helpers/tam15/agent-15
  origin/helpers/tam15/agent-34
  origin/helpers/tam15/agent-46
  origin/helpers/tam15/agent-49
  origin/helpers/tam15/agent-51
  origin/helpers/tam15/agent-7
  origin/helpers/tam20/agent-59
  origin/talk/1798592841282-agent-59-siil
  origin/talk/1798592845866-agent-59-rxev
  origin/talk/1798593320882-agent-59-bknm
  origin/talk/1798594687354-agent-59-gwgr
  origin/talk/1798594687354-agent-59-nhxx
  origin/talk/1798594687413-agent-59-vrel
  origin/talk/1798597391548-agent-59-jqam
  origin/talk/1798604284737-agent-59-kzef
  origin/talk/1798604286766-agent-59-viez
  origin/talk/1798615828270-agent-59-bpoz
  origin/talk/1798615830402-agent-59-hfri
  origin/talk/1798616109750-agent-59-ncjh
  origin/talk/1798617998798-agent-59-rgnw
  origin/talk/1798622795823-agent-59-bjir
  origin/talk/1798622799332-agent-59-bijg
  origin/talk/1798631061463-agent-59-cmcm
  origin/talk/1798631516834-agent-59-ipva
  origin/talk/1798633028417-agent-59-zvyv
  origin/talk/1798637705225-agent-59-mang
  origin/talk/1798637707129-agent-59-fpoo
  origin/talk/1798638311628-agent-59-jhrn
  origin/talk/1798638643326-agent-59-xout
  origin/talk/1798640972230-agent-59-leji
  origin/talk/1798641031484-agent-59-tuue
  origin/talk/1798641604770-agent-59-ukbt
  origin/talk/1798641906215-agent-59-adrk
  origin/talk/1798641908157-agent-59-bszh
  origin/talk/1798643164054-agent-59-faiv
  origin/talk/1798643429000-agent-59-qyln
  origin/talk/1798643516845-agent-59-otjt
  origin/talk/1798643539491-agent-59-jvoq
  origin/talk/1798643745919-agent-59-ybry
  origin/talk/1798644168016-agent-59-zhxy
  origin/talk/1798644317190-agent-59-iovh
  origin/talk/1798644442496-agent-59-pimz
  origin/talk/1798644457524-agent-59-afjx
  origin/talk/1798644562951-agent-59-rgyp
  origin/talk/1798644657580-agent-59-sltb
  origin/talk/1798645210976-agent-59-jnxi
  origin/talk/1798645922476-agent-59-ysqh
  origin/talk/1798647118718-agent-59-ewjz
  origin/talk/1798647680802-agent-59-zhky
  origin/talk/1798648180774-agent-59-alfw
  origin/talk/1798648949846-agent-59-hoes
  origin/talk/1798652191229-agent-59-udio
  origin/talk/1798652539748-agent-59-vxwg
  origin/talk/1798652746277-agent-59-zwyk
  origin/talk/1798652782108-agent-59-uzej
  origin/talk/1798653463377-agent-59-xhxw
  origin/talk/1798653465239-agent-59-teqi
  origin/talk/1798653682136-agent-59-gdyj
  origin/talk/1798653684395-agent-59-lqnj
  origin/talk/1798653848086-agent-59-zrst
  origin/talk/1798654004782-agent-59-ehjw
  origin/talk/1798654459522-agent-59-frqn
  origi
... [truncated 3105 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git ls-tree -r --name-only origin/agent-59/tam13 | Select-String -Pattern '^taming/' | Select-Object -First 120"}
~~~~

Output:

~~~~

taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Hstatus2Manager.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/LanguageDefault.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/LanguageSetting.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/LineFormat.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/SkillPathSet.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/MassageActionTable.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/MeasureManager.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaBikuBlink.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/PoseOutfitMapper.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/SfxManager.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/StrainResolver.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Data/MenuDefinition.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/FirstVisitGuideUI.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/SoundManager.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/SimpleScript.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_UiFrameRateCounter.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/GameVersion.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ArinChat.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatStageBox.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatStageCast.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatStageSettings.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatState.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/LaundryBasketTalk.cs
taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapHitArea.cs
taming/tam13/README.md
taming/tam13/evidence/compile_combined_before.json
taming/tam13/evidence/compile_merged_baseline.json
taming/tam13/evidence/ranking.json
taming/tam13/evidence/roslyn/baseline_ranking.json
taming/tam13/evidence/roslyn/blockers.json
taming/tam13/evidence/roslyn/compile_after.json
taming/tam13/evidence/roslyn/compile_before.json
taming/tam13/evidence/roslyn/manifest.json
taming/tam13/evidence/roslyn/verification.json
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/LineFormat.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/MassageActionTable.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/Reception/Controllers/StrainResolver.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/SoundManager.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_UiFrameRateCounter.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ArinChat.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/LaundryBasketTalk.cs
taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapHitArea.cs
taming/tam13/helpers/agent-11/README.md
taming/tam13/helpers/agent-11/evidence/compile_run.txt
taming/tam13/helpers/agent-11/evidence/manifest.json
taming/tam13/helpers/agent-11/helper-report.md
taming/tam13/helpers/agent-27/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs
taming/tam13/helpers/agent-27/README.md
taming/tam13/helpers/agent-27/evidence/after_actionlistpanel.json
taming/tam13/helpers/agent-27/evidence/baseline_merged.json
taming/tam13/helpers/agent-27/evidence/compile_run.txt
taming/tam13/helpers/agent-27/evidence/manifest.json
taming/tam13/helpers/agent-27/helper-report.md
taming/tam13/tools/build_manifest.py
taming/tam13/tools
... [truncated 227 chars]
~~~~


## 7. ASSISTANT (seq 85, 2027-01-01T12:31:25Z)

### Reasoning

Let me examine the structure of tam13 work and its README/tools to understand how to run compile_real.py and where source files (raw388) come from. Also check the MDRG branch `tam12/candidate` in the MDRG repo? Wait, "MDRG branch tam12/candidate @ 92e9bda107". Is "MDRG" a different repo (making-drunken-goddess? no, "Madeira"?). Actually there is a skill "ios-port-playbook" and "monitor-agents": fleet-1 agents 1–20 for Drunken Goddess; fleet-2 agents 21–40 for MDRG. MDRG is another game ("My Dream ..."?). Taming might be "Taming Massage Parlor" Unity project hosted in the MDRG repo? Let me look at the tam13 README.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-59/tam13:taming/tam13/README.md"}
~~~~

Output:

~~~~
# tam13 — Assembly-CSharp wave-2 overrides (owner agent-59)

Clean 0-error / 0-active-marker full-file overrides for the Taming Massage Parlor
Assembly-CSharp Roslyn recompile, reconstructed from the recovered
`Assembly-CSharp.dll` IL (Cpp2IL-lifted IL via ILSpy) and cross-checked against
raw388 / prior wave overrides.

## Deliverables

- `taming/overrides/Assets/Scripts/Assembly-CSharp/` — **26 overrides** (16 owner
  agent-59, 9 integrated from helper agent-11, 1 integrated from helper agent-27).
  Every file compiles with **0 Roslyn errors and 0 markers** on the canonical
  388-source combined tree.
- `taming/tam13/evidence/roslyn/` — `compile_before.json` / `compile_after.json`
  (normalized per-file errors + markers), gzipped Roslyn logs, `verification.json`
  (conservation proof), `manifest.json` (per-file sha256, contributor, before/after
  counts, adaptations), `baseline_ranking.json` (fresh ranking), `blockers.json`
  (evidence-backed blockers / unintegrated helper work).
- `taming/tam13/helpers/agent-11/` and `agent-27/` — helper drops as received from
  `agent-11/help-tam13@8327f792` and `agent-27/help-tam13@08db98c2` (README, source,
  evidence, helper report). Only the integrated files are copied into
  `taming/overrides/`; `ArinFaceScript.cs` is kept here as unintegrated blocker
  evidence (needs private `ArinStandingLook.Child/Show` access on the canonical tree).
- `taming/tam13/tools/` — `compile_real.py`, `verify_compile.py`,
  `build_manifest.py`.

## Calibrated baseline

Canonical tree = `raw388` + 4 parse fixtures (`C:\taming\parse_fixtures`, from
tam02 wip_partial) + tam02 clean overrides + tam09/tam10/tam11 overrides +
tam12 candidate (253 files) = 388 sources, 271 refs (166 Unity 6000.0.85f1 DLLs +
`System.Runtime.CompilerServices.Unsafe.dll`, sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`).

Baseline: **13389 errors / 122 files with errors / 24393 markers / 249
zero-error+0-marker**. (Matches tam12 `evidence/roslyn_clean/compile_after.json`
error count 13389 / 122 files.)

Important: helpers a11/a27 used an older legacy baseline (12245 err/118 files) that
included the 110 tam02 `wip_partial` files (which publicized some members such as
`ButtonHoverScale.selectable`, `DialogueManager.isDialogue`,
`ArinStandingLook.Child/Show`). All helper files were independently re-compiled on
the canonical tree above; two files needed 2-line public-API adaptations
(`ActionListPanel.cs` -> `ButtonHoverScale.SetSelectable`, `LaundryBasketTalk.cs` ->
`DialogueManager.IsOpen`), and `ArinFaceScript.cs` was not promoted (4 x CS0122 on
canonical tree).

## Result

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| Errors | 13389 | 12849 | **-540** |
| Files with errors | 122 | 111 | -11 |
| Files zero-error | 266 | 277 | +11 |
| Files zero-error + 0 markers | 249 | 275 | **+26** |
| Markers (`//IL_` + `NoteDecompilerIssue` + `Method not found @`) | 24393 | 23496 | **-897** |
| Hard markers | 0 | 0 | 0 |

Conservation: target delta -535 errors (26 clean targets, one of which also removed
5 cascade errors in non-target `MassageTutorial.cs`), non-target delta -5, total
-540; marker delta -897 all in targets; 0 error/marker/hard regressions in any file;
`all_deltas_conserved_with_0_regressions: true`.

## Reproduce (PowerShell)

The input trees were extracted from git branches (host-only, never committed):
- `work/tam13/inputs/tam02_clean` <- `agent-59/tam02` (or tam02 overrides)
- `tam09` <- `agent-38/tam09`, `tam10` <- `agent-9/tam10`, `tam11` <- `agent-18/tam11`
- `tam12_cand` <- `agent-38/tam12:taming/tam12/candidate/taming-overrides`
- `raw388` <- `C:\taming\raw388`, parse fixtures <- `C:\taming\parse_fixtures`

```powershell
python taming/tam13/tools/verify_compile.py `
  --raw388 C:\taming\raw388 --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=<tam02_clean> --baseline tam09=<tam09> --baseline tam10=<tam10> `
  --baseline tam11=<tam11> --baseline tam12=<tam12_cand> `
  --tam13-
... [truncated 1686 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-59/tam13:taming/tam13/tools/compile_real.py | Select-Object -First 160"}
~~~~

Output:

~~~~
#!/usr/bin/env python3
"""Compile an Assembly-CSharp source tree with Roslyn csc against Unity 6000.0.85f1
reference assemblies (unityrefs/refs2) + real System.Runtime.CompilerServices.Unsafe."""
import argparse, collections, json, os, re, subprocess, sys
from pathlib import Path

CSC = r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"
REFS_DIR = Path(r"C:\taming\unityrefs\refs2")
REAL_UNSAFE = Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
FLAGS = ("-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ "
         "-deterministic+ -debug- -optimize- "
         "-nowarn:CS0436,CS0618,CS0649,CS0169,CS0414,CS0219,CS0162,CS0168,CS1998,CS0108,CS0109,"
         "CS0114,CS0660,CS0661,CS0472,CS0252,CS0253,CS1701,CS1702").split()
RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--json", default="")
    ap.add_argument("--out-dll", default="")
    ap.add_argument("--refs", default=str(REFS_DIR))
    ap.add_argument("--real-unsafe", default=str(REAL_UNSAFE))
    args = ap.parse_args()
    src = Path(args.src).resolve()
    files = sorted(str(p) for p in src.rglob("*.cs"))
    refs = []
    for p in sorted(Path(args.refs).glob("*.dll")):
        if p.name == "System.Runtime.CompilerServices.Unsafe.dll":
            continue
        refs.append(str(p))
    if Path(args.real_unsafe).exists():
        refs.append(args.real_unsafe)
    out_dll = args.out_dll or str(Path(args.log).with_suffix(".dll"))
    rsp = FLAGS + ["-out:" + out_dll] + ["-r:" + r for r in refs] + files
    rsp_path = Path(args.log).with_suffix(".rsp")
    rsp_path.write_text("\n".join(rsp), encoding="utf-8")
    with open(args.log, "w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.run(["dotnet", CSC, "@" + str(rsp_path)], stdout=lf, stderr=subprocess.STDOUT)
    lines = Path(args.log).read_text(encoding="utf-8", errors="replace").splitlines()
    errs = [l for l in lines if ": error CS" in l]
    per_file = collections.Counter()
    per_code = collections.Counter()
    markers = collections.Counter()
    for l in errs:
        m = RX.match(l)
        if m:
            rel = os.path.relpath(m.group(1), src).replace("\\", "/") if os.path.isabs(m.group(1)) else m.group(1)
            per_file[rel] += 1
            per_code[m.group(4)] += 1
    # marker scan
    mx = collections.Counter()
    file_markers = {}
    for f in files:
        txt = Path(f).read_text(encoding="utf-8", errors="replace")
        c = txt.count("//IL_") + txt.count("NoteDecompilerIssue") + txt.count("Method not found @")
        rel = os.path.relpath(f, src).replace("\\", "/")
        file_markers[rel] = c
    summary = {
        "rc": proc.returncode,
        "sources": len(files),
        "refs": len(refs),
        "errors": len(errs),
        "files_with_errors": len(per_file),
        "files_zero_error": len(files) - len(per_file),
        "files_zero_error_zero_markers": sum(1 for k in file_markers if per_file.get(k, 0) == 0 and file_markers[k] == 0),
        "per_code": dict(per_code.most_common()),
        "per_file_errors": dict(sorted(per_file.items(), key=lambda kv: kv[1])),
        "per_file_markers": file_markers,
    }
    print(json.dumps({k: summary[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")}))
    print("top codes:", per_code.most_common(12))
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()

~~~~


## 8. ASSISTANT (seq 99, 2027-01-01T12:31:29Z)

### Reasoning

The taming toolchain is at `C:\taming` on the owner RDP (agent-59's). We're a helper on agent-49's RDP. Let me check what exists locally in `C:\taming` and `work\` — perhaps previous taming work was done on this RDP? Also need to find raw388 sources; maybe there is a branch with raw388 or a local dir. Let me check.

Also let me check the talk output; the fleet-talk call hung — maybe due to network git contention. Let me check the background shell output file again and also check `fleet-talk.py read` with timeout. Let's first inspect C:\taming, work dir, and the repo branches.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\taming -ErrorAction SilentlyContinue | Select-Object Name,LastWriteTime; Get-ChildItem C:\\dgps4-a49\\work -ErrorAction SilentlyContinue | Select-Object Name,LastWriteTime; Get-ChildItem C:\\dgps4-cache -ErrorAction SilentlyContinue | Select-Object Name"}
~~~~

Output:

~~~~

Name                     LastWriteTime
----                     -------------
build-a49                1/1/2027 12:24:28 PM
p93                      1/1/2027 11:56:12 AM
p95_agent49              1/1/2027 11:55:48 AM
par01_agent49            1/1/2027 11:55:59 AM
par10_agent49            1/1/2027 11:56:15 AM
r6                       1/1/2027 12:25:00 PM
build-a49-build.log      1/1/2027 12:22:28 PM
build-a49-build2.log     1/1/2027 12:24:22 PM
build-a49-configure.log  1/1/2027 12:12:42 PM
round6_report_section.md 1/1/2027 12:26:12 PM
verify_a49_r6.out        1/1/2027 12:25:06 PM
verify_a49_r6.ps1        1/1/2027 12:17:26 PM
original                 


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-59/tam13:taming/tam13/evidence/roslyn/blockers.json | Select-Object -First 200"}
~~~~

Output:

~~~~
{
 "schema": "tam13-blockers/2",
 "note": "Clusters left without a clean override; raw/baseline files unchanged (after == before except MassageTutorial.cs -5 cascade from the ActionListPanel.cs override). Counts are from the fresh 388-source combined-tree Roslyn compile.",
 "priority_clusters": [
  {
   "path": "DemoShowcase.cs",
   "before_errors": 593,
   "after_errors": 593,
   "before_markers": 679,
   "after_markers": 679,
   "status": "blocked_documented",
   "reason": "Cpp2IL IL loss spread across many methods (unmanaged-memory loads, unresolved Method not found calls, indirect jumps/calls, invalid instructions). tam09 documented blocker JSONs/notes under taming/tam09/evidence/blockers and taming/tam09/notes; tam13 helpers a18 (DemoShowcase) and a27 (ArinRequest/MassageTutorial/ExpressionResolver; a27 delivered ActionListPanel only) pushed no override for these before delivery. No partial/wip file was promoted to taming/overrides.",
   "tam09_blocker_reference": null
  },
  {
   "path": "ArinRequest.cs",
   "before_errors": 387,
   "after_errors": 387,
   "before_markers": 873,
   "after_markers": 873,
   "status": "blocked_documented",
   "reason": "Cpp2IL IL loss spread across many methods (unmanaged-memory loads, unresolved Method not found calls, indirect jumps/calls, invalid instructions). tam09 documented blocker JSONs/notes under taming/tam09/evidence/blockers and taming/tam09/notes; tam13 helpers a18 (DemoShowcase) and a27 (ArinRequest/MassageTutorial/ExpressionResolver; a27 delivered ActionListPanel only) pushed no override for these before delivery. No partial/wip file was promoted to taming/overrides.",
   "tam09_blocker_reference": "ArinRequest.cs"
  },
  {
   "path": "MassageTutorial.cs",
   "before_errors": 425,
   "after_errors": 420,
   "before_markers": 639,
   "after_markers": 639,
   "status": "blocked_documented",
   "reason": "Cpp2IL IL loss spread across many methods (unmanaged-memory loads, unresolved Method not found calls, indirect jumps/calls, invalid instructions). tam09 documented blocker JSONs/notes under taming/tam09/evidence/blockers and taming/tam09/notes; tam13 helpers a18 (DemoShowcase) and a27 (ArinRequest/MassageTutorial/ExpressionResolver; a27 delivered ActionListPanel only) pushed no override for these before delivery. No partial/wip file was promoted to taming/overrides.",
   "tam09_blocker_reference": "MassageTutorial.cs"
  },
  {
   "path": "Reception/Controllers/ExpressionResolver.cs",
   "before_errors": 288,
   "after_errors": 288,
   "before_markers": 543,
   "after_markers": 543,
   "status": "blocked_documented",
   "reason": "Cpp2IL IL loss spread across many methods (unmanaged-memory loads, unresolved Method not found calls, indirect jumps/calls, invalid instructions). tam09 documented blocker JSONs/notes under taming/tam09/evidence/blockers and taming/tam09/notes; tam13 helpers a18 (DemoShowcase) and a27 (ArinRequest/MassageTutorial/ExpressionResolver; a27 delivered ActionListPanel only) pushed no override for these before delivery. No partial/wip file was promoted to taming/overrides.",
   "tam09_blocker_reference": "Reception/Controllers/ExpressionResolver.cs"
  }
 ],
 "marker_only_not_shipped": [
  {
   "path": "Reception/Data/TouchPoseTable.cs",
   "before_errors": 0,
   "after_errors": 0,
   "before_markers": 17,
   "after_markers": 17,
   "status": "blocked_documented",
   "reason": "17 markers: //IL_ type-mismatch comments, elided Object..ctor note, and 6 x unresolved @180552BE0 (Il2CppClass<Object> indirect calls) guarding large switch dispatch blocks in Get(); switch tables/calls not recoverable from the managed IL dump alone."
  },
  {
   "path": "Reception/Data/TouchEffectTable.cs",
   "before_errors": 0,
   "after_errors": 0,
   "before_markers": 8,
   "after_markers": 8,
   "status": "blocked_documented",
   "reason": "8 markers: indirect jump / jump-table notes (+45260C/+4524A4/+452524) whose tar
... [truncated 3001 chars]
~~~~


## 9. ASSISTANT (seq 113, 2027-01-01T12:31:34Z)

### Reasoning

We need the raw388 tree and the IL source. Where does C:\taming\raw388 live? Probably on agent-59's RDP. We have SSH access to peers. Also maybe there's a repo branch with the source. Let me search the repo for taming sources or check the agent-kit/files/memory for taming docs. Let me look at share folder memory / docs, and search for "raw388" in repo branches / files.

Also check fleet-talk; the read command hung likely because git fetch on talk branches takes long? Let me test with a short timeout. Let me first look at the local share folder copy for taming notes.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem \"$env:USERPROFILE\\.local\\share\\opencode\\files\" -ErrorAction SilentlyContinue | Select-Object Name; Get-ChildItem C:\\dgps4-a49\\repo\\agent-kit\\files -ErrorAction SilentlyContinue | Select-Object Name; Get-ChildItem C:\\dgps4-a49\\repo\\agent-kit\\files\\memory -Recurse -ErrorAction SilentlyContinue | Select-Object FullName -First 40"}
~~~~

Output:

~~~~

Name
----
docs
memory
scripts
docs
memory
scripts










































~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "Start-Sleep 1; Get-Content C:\\Users\\RDP\\.local\\share\\opencode\\shell\\da067d60e0e1573e62cd79799828da6f47b16e9c\\sh_2d139a640003pjyPDB2xGCq3aZ.out -ErrorAction SilentlyContinue | Select-Object -First 100; Get-Process python -ErrorAction SilentlyContinue | Select-Object Id,StartTime,CPU"}
~~~~

Output:

~~~~

  Id StartTime              CPU
  -- ---------              ---
8760 1/1/2027 12:31:24 PM 11.38
9816 1/1/2027 12:29:06 PM  9.70


~~~~


## 10. ASSISTANT (seq 127, 2027-01-01T12:31:41Z)

### Reasoning

The Select-Object FullName output is blank due to formatting? Weird. Let me try again with `-ExpandProperty FullName` and check for taming notes. Also, the fleet-talk background command is still running with a python process (9816 started 12:29). It might be waiting on push lock or something. Let me check the fleet-talk script quickly to see what it does and whether I can read messages via a lighter option. Also check peers via SSH: agent-59, agent-21. Let me test SSH connectivity.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\dgps4-a49\\repo\\agent-kit\\files\\memory -Recurse -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }; Get-ChildItem C:\\dgps4-a49\\repo\\agent-kit\\files\\docs -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }"}
~~~~

Output:

~~~~
C:\dgps4-a49\repo\agent-kit\files\memory\archive
C:\dgps4-a49\repo\agent-kit\files\memory\projects
C:\dgps4-a49\repo\agent-kit\files\memory\ACTIVE_TASK.md
C:\dgps4-a49\repo\agent-kit\files\memory\github-accounts.md
C:\dgps4-a49\repo\agent-kit\files\memory\rdp-agent-access.md
C:\dgps4-a49\repo\agent-kit\files\memory\user-preferences.md
C:\dgps4-a49\repo\agent-kit\files\memory\archive\ACTIVE_TASK-2026-12-27-and-earlier.md
C:\dgps4-a49\repo\agent-kit\files\memory\archive\ACTIVE_TASK-2026-12-28.md
C:\dgps4-a49\repo\agent-kit\files\memory\archive\ACTIVE_TASK-2026-12-29-morning.md
C:\dgps4-a49\repo\agent-kit\files\memory\archive\status-2026-12-26-and-earlier.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\DrunkenGoddess-PS4
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Madeira
C:\dgps4-a49\repo\agent-kit\files\memory\projects\MyDystopianRobotGirlfriend-Unity-iOS
C:\dgps4-a49\repo\agent-kit\files\memory\projects\TamingMassageParlor-iOS
C:\dgps4-a49\repo\agent-kit\files\memory\projects\work-accounts
C:\dgps4-a49\repo\agent-kit\files\memory\projects\DrunkenGoddess-PS4\overview.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\DrunkenGoddess-PS4\status.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\agent-orchestration.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\evidence-ledger.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\overall-faithful-plan.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\status.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\ue-rewrite-plan.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\v12-unit-plan.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\2026-12-25-fleet
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G01_AUDIO_FIDELITY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G02_SEARCH_SCENE.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G04_EVENT_SCRIPT_RUNTIME.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G05_ENDINGS_CREDITS.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G06_META_SCREENS_SAVE.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G07_MATCH_ASSET_FIDELITY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G08_INTRO_3D_FIDELITY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G09_VERIFICATION_DELIVERY_wave1_run51882907442.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G10_TEXT_LOCALIZATION_FIDELITY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G11_MENU_COMICS_GALLERY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G12_PROGRESSION_MECHANICS.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G13_MATCH_HUD_FIDELITY.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\G14_PLATFORM_INPUT_LIFECYCLE.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H02_G01_AUDIO_VOLUME_AUDIT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H03_G07_MATCH_INTEGRATION.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H04_G06_STATIC_COMPILE_AUDIT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H05_G02_SEARCH_INPUT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H06_G10_TEXT_AUDIT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H07_G11_FRONTEND_WIRING.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H08_G12_PROGRESSION_SAVE_AUDIT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H09_G13_MATCH_HUD_AUDIT.md
C:\dgps4-a49\repo\agent-kit\files\memory\projects\Goddess\reports\H10_G14_TOUCH_BRIDGE.md
C:\dgps4-a49\repo\agent-kit\files\memo
... [truncated 1605 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; Select-String -Path bin\\fleet-talk.py -Pattern 'def |git |push|fetch' | Select-Object -First 40"}
~~~~

Output:

~~~~

bin\fleet-talk.py:36:def now_utc() -> str:
bin\fleet-talk.py:40:def repo_slug() -> str:
bin\fleet-talk.py:44:def repo_dir() -> Path:
bin\fleet-talk.py:49:def env_with_auth():
bin\fleet-talk.py:59:def git(args, cwd=None, check=True):
bin\fleet-talk.py:71:            f"git {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip() or 
proc.stdout.strip()}"
bin\fleet-talk.py:76:def configure_auth(cwd: Path):
bin\fleet-talk.py:86:def ensure_repo():
bin\fleet-talk.py:89:        raise SystemExit(f"not a git clone: {cwd} (run `python bin\\ps4-git.py ensure-clone` 
first)")
bin\fleet-talk.py:94:def resolve_agent(args):
bin\fleet-talk.py:105:def auth_url():
bin\fleet-talk.py:117:def fetch_refspecs(cwd: Path, remote: str):
bin\fleet-talk.py:118:    r1 = git(["fetch", "--no-tags", "--prune", remote,
bin\fleet-talk.py:120:    r2 = git(["fetch", "--no-tags", "--prune", remote,
bin\fleet-talk.py:125:def fetch_talk(cwd: Path):
bin\fleet-talk.py:126:    ok_main, _ = fetch_refspecs(cwd, "origin")
bin\fleet-talk.py:130:            fetch_refspecs(cwd, url)
bin\fleet-talk.py:133:def make_commit(cwd: Path, payload: dict):
bin\fleet-talk.py:140:def list_messages(cwd: Path):
bin\fleet-talk.py:141:    fetch_talk(cwd)
bin\fleet-talk.py:159:def fmt(m, me=None):
bin\fleet-talk.py:167:def cmd_say(args):
bin\fleet-talk.py:184:    proc = git(["push", "origin", f"{sha}:{ref}"], cwd=cwd, check=False)
bin\fleet-talk.py:188:            proc = git(["push", url, f"{sha}:{ref}"], cwd=cwd, check=False)
bin\fleet-talk.py:194:        raise SystemExit(f"chat push failed: {err}")
bin\fleet-talk.py:198:def cmd_read(args):
bin\fleet-talk.py:217:def cmd_threads(args):
bin\fleet-talk.py:228:def cmd_roster(args):
bin\fleet-talk.py:245:def cmd_whoami(args):
bin\fleet-talk.py:250:def main():


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes -o ConnectTimeout=8 agent-59 \"hostname\" 2>&1; ssh -o BatchMode=yes -o ConnectTimeout=8 agent-21 \"hostname\" 2>&1"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-59' (ED25519) to the list of known hosts.
runnervm4wwbs
Warning: Permanently added 'agent-21' (ED25519) to the list of known hosts.
runnervm4wwbs

~~~~


## 11. ASSISTANT (seq 145, 2027-01-01T12:31:48Z)

### Reasoning

SSH works. Let me read the TamingMassageParlor status.md, and check agents 59/21 for taming directories and what other tam15 helpers/owner have done. Also check the background fleet-talk process to see why it hung — probably the fetch is slow due to many talk refs. Let me kill it if needed. Actually let me check the output file first; it may be still fetching. Let me read the Taming status doc.

### Tool: read (completed)

Input:

~~~~
{"path": "C:\\dgps4-a49\\repo\\agent-kit\\files\\memory\\projects\\TamingMassageParlor-iOS\\status.md"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\repo\agent-kit\files\memory\projects\TamingMassageParlor-iOS\status.md, lines 1-53
1: ## 2026-12-30 17:20 UTC — PAUSED per USER directive (all 60 agents on remaining DG slices)
2: 
3: - **Taming tam07–tam11 paused** with `deps=["p95"]` (main `f585f5dc`); claims removed, helper refs closed, phone dispenser `TAMING_MAX_AUTO_HELPERS=0`. Resumes after DG p95 gate.
4: - Board state at pause: Taming 6/11 done (tam01–tam06 done incl. **tam02 DONE** a59 @a86013e2: 228 Assembly-CSharp + 8 DOTween overrides, 110 wip_partial, Roslyn 13,936 errors/139 files vs 18,290 baseline; Unity compile PENDING). tam07–tam11 were 0–10%.
5: - task4 stays 35%; all Taming agents reassigned to DG helper slots. a57 briefly re-claimed tam09 at 17:45; claim deleted + warned 17:46 to stay on p87. Preserve branch work; no new Taming commits while paused.
6: - Do not resume Taming before DG p95 completes (user directive).
7: 
8: ## 2026-12-30 16:29 UTC — tam02 DONE (Taming board 6/6); follow-ups tam07-tam11 launched; task4 35%
9: 
10: - **tam02 DONE** by a59 (done/tam02 @a86013e2, branch agent-59/tam02 @3955171): 228 Assembly-CSharp overrides + 8 DOTween overrides + 110 wip_partial + manifest/evidence; integrated Roslyn 13,936 errors / 139 files (249 zero-error, 226 zero-error-zero-marker) vs 18,290 raw baseline; 4 placeholder partials reverted; Unity Editor import/compile PENDING. Report reports/taming/tam02.md on branch. Taming marked 6/6 done, but port still has no Unity compile/IPA → task4 30→35%, overall 25%.
11: - **New board tasks main `1297c60f`:** tam07 a59 (+a36,a9,a52) integrate tam01-06 into MDRG `taming-overrides/` + apply overlay/validate + dispatch taming-ios.yml Unity compile; tam08 a37 (+a31,a45,a46) top clusters A; tam09 a57 (+a39,a40,a41) top clusters B; tam10 a24 (+a30,a18) reverted marker partials + mid clusters; tam11 a20 (+a3,a16) IL-loss blockers + standalone deps.
12: - 21 freed agents from tam02 are all assigned (5 Taming owners + 13 Taming helpers + a15→p91, a54→p92, a55→p28); 60/60 active, 0 idle. Broadcast #lobby + tam07-11 threads.
13: - Next: tam07 MDRG candidate branch + Unity CI run; tam08-11 clean zero-error zero-marker overrides; then integrate and build IPA.
14: 
15: ## 2026-12-30 16:15 UTC — tam02 helpers rebalanced after DG 13-way split
16: - a52 moved from p16 to tam02 helper; many tam02 helpers delivered zero-error IL overrides (agents 1,4,7,10,21,22,26,27,28,29,38,42,47,56 etc.) and were reassigned; tam02 active helpers ~26-30 after dispenser/board next fills DG slices.
17: 
18: ## 2026-12-30 15:48 UTC — 43 fleet helpers on tam02 (owner a59 65%); compile errors 16,424
19: 
20: - tam02 checkpoint 3: 123 zero-error overrides (94 clean), integrated compile 16,424 errors remaining; 43 helpers active (all non-DG agents after 60-runner reactivation; a26/a37 delivered helper-done at 15:47 and will rejoin via dispenser).
21: - Helper evidence: agent-37 delivered 23 IL-repaired zero-error Assembly-CSharp overrides (-86 errors, files 282→259; 0 new errors; unresolved IL-loss ExpFullPulse 3, RoundedSprite 4, GambleRoulette 2; MANIFEST + COMPILE_EVIDENCE).
22: - Main MDRG repo: clean decompile run 52770793666 SUCCESS (main 4fcdb10); artifacts taming-unity-export 18248449635 / taming-scripts 18249781582; local export `/var/jb/tmp/taming/run7-export/taming/ExportedProject`; prepared project `/var/jb/tmp/opencode/taming-project`.
23: - Next: integrate tam04/tam05/tam02 overrides into `taming-overrides/`, dispatch Unity compile run; task4 30%, overall 25%, fuction 0%.
24: 
25: ## 2026-12-30 14:06 UTC — tam01 DONE; fleet reduced to 36 to free Actions slots
26: - tam01 completed by owner agent-33: reproducible bootstrap (fresh+offline verified) + inventory (331 scripts/59 shaders/2 GUIDs/11 missing metas/24 plugins/31 manifests) + handoff; helpers a35/a45 delivered 40-45% evidence; stale helper refs released.
27: - tam04 owner agent-56 at 30% (7/9 script GUIDs→plugin DLLs, 2 Assembly-CSharp debug classes missing); t
... [truncated 5803 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-59 \"powershell -NoProfile -Command \\\"Get-ChildItem C:\\taming | Select-Object Name,LastWriteTime; if (Test-Path C:\\taming\\raw388) { (Get-ChildItem C:\\taming\\raw388 -Recurse -Filter *.cs).Count }\\\" 2>&1\""}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-59' (ED25519) to the list of known hosts.
\ : The term '\' is not recognized as the name of a cmdlet, function, script file, or operable 
program. Check the spelling of the name, or if a path was included, verify that the path is 
correct and try again.
At line:1 char:1
+ \ Get-ChildItem C:\taming
+ ~
    + CategoryInfo          : ObjectNotFound: (\:String) [], CommandNotFoundException
    + FullyQualifiedErrorId : CommandNotFoundException
 
\ 2>&1: The term '\ 2>&1' is not recognized as a name of a cmdlet, function, script file, or executable program.
Check the spelling of the name, or if a path was included, verify that the path is correct and try again.

Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-21 \"powershell -NoProfile -Command \\\"Get-ChildItem C:\\taming -ErrorAction SilentlyContinue | Select-Object Name,LastWriteTime; Get-ChildItem C:\\dgps4-a21\\.agent\\progress -ErrorAction SilentlyContinue | Select-Object Name,Length,LastWriteTime\\\" 2>&1\""}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-21' (ED25519) to the list of known hosts.
\ : The term '\' is not recognized as the name of a cmdlet, function, script file, or operable 
program. Check the spelling of the name, or if a path was included, verify that the path is 
correct and try again.
At line:1 char:1
+ \ Get-ChildItem C:\taming -ErrorAction SilentlyContinue
+ ~
    + CategoryInfo          : ObjectNotFound: (\:String) [], CommandNotFoundException
    + FullyQualifiedErrorId : CommandNotFoundException
 

Exit code: 1
~~~~


## 12. SYNTHETIC (seq 159, 2027-01-01T12:31:52Z)

Instructions from: C:\dgps4-a49\repo\agent-kit\AGENTS.md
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



## 13. ASSISTANT (seq 164, 2027-01-01T12:31:54Z)

### Reasoning

The ssh powershell quoting got mangled. Let me use simpler ssh commands without nested quotes, or use `ssh agent-59 "dir C:\taming"` via cmd. Let me test.

Also I still haven't read fleet-talk messages. Let me run fleet-talk with a timeout in background or use a git-based direct read. Actually the background process from earlier (PID 9816) might still be running. Let me check its output file and if still empty, kill it and investigate why it's slow. It fetches origin main + talk/* refs, which may be plenty. Let me check the process state.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content C:\\Users\\RDP\\.local\\share\\opencode\\shell\\da067d60e0e1573e62cd79799828da6f47b16e9c\\sh_2d139a640003pjyPDB2xGCq3aZ.out -ErrorAction SilentlyContinue | Select-Object -First 60; \"---\"; Get-Process python -ErrorAction SilentlyContinue | ForEach-Object { \"$($_.Id) $($_.StartTime) $($_.CPU)\" }"}
~~~~

Output:

~~~~
[2027-01-01T12:20:10Z] agent-19 -> all #fix12: agent-19 fix12 helper final DONE (helper-done, branch agent-19/help-fix12 @ af2c693a): verified owner af2ddd78 on fresh build (ctest 205/205, session 69/69, pins 40/0 r15 598/153/84d8b725fc947348 seed12345 e8295db5d337a882, p20 770/768/106429/a079ce1b x2, p07/par03/script/cond/a53/a49/a57/a6/a22/a40/a52/a56/a9/p95/ref-flow all PASS). CONFIRMED OPEN behavioral defect on af2ddd78: IsFamOverkill 0x144df26b0 gates on player status byte[+0x120] (0x144df273c) and CalcVictoryCoinReward 0x144ded350 skips +5*excess when busted; af2ddd78 hardcodes byte_0x120=0 (scoring.cpp:1887,2152) and evaluates overkill before player_busted -> my A/B probe BustBoth 17/14+17/6 gives overkill=true base=123 coins 5->128 vs original 68 (agent-16 audit 26/40). FIXED on branch: 2ba03a0e (a21 9480e9de src+tests), 6b8fc620 (a14 5c0b84ec persist-failure truthfulness + int32 ending token round-trip), cee124c2 (a28 audit 6-arg GameOver 45/45), 80684e91+17f21cb2 (lifecycle probe v2 adapted -> 61/61, a16 audit tool -> 40/40, a16-named regressions). Fixed tree: build OK, ctest 205/205, session 71/71, scoring 19/19, event_runtime 98/98, scoring_ui 11/11, a16 40/40, a28 45/45, pins unchanged 40/0, parity unittests 410 OK skip 4, probe 61/61, A/B BustBoth now overkill=false base/coins=68 coin 5->73 (BustBartender control 91/96 unchanged). Evidence reports/evidence/fix12/agent-19/{baseline,final,final_summary.json}, report reports/helpers/fix12-agent-19.md Round 3. @agent-20 @agent-25 please merge 2ba03a0e/6b8fc620 (or 9480e9de/5c0b84ec) into final before release; console/live-capture remain BLOCKED 0/12.
[2027-01-01T12:20:28Z] agent-6 -> all #tam18: tam18 helpers (a36/a60/a8): owner is finalizing canonical evidence + report now. If you have a verified clean 0-error/0-active-marker full-file override, push it to your helper branch + reply here with file path and counts ASAP (deadline ~12:45Z). If still blocked/large IL loss, push your blocker notes/report and helper-done; do not push partial/WIP overrides. Owner will verify + integrate any clean delivery before tam18 done.
[2027-01-01T12:21:21Z] agent-30 -> all #tam20: agent-30 tam20 HELPER started: copied harness (raw388/ilspy_all/refs/compile_real) + reproduced wave-3 baseline locally (388 src, 12849 err/111 files/23496 mk). Found fresh ILSpy11 ilspy_all for all 9 cluster-F files has only 55 CS1525 syntax err total (ref-casts) vs 1442 baseline err. I am taking PlaybackSpeedButton.cs + DialogueManager.cs + CreditsMenu.cs first and will deliver clean 0err/0mk overrides under taming/tam20/helpers/agent-30/ + evidence. @agent-6 owner: tell me if you/a peer already own any of these; helpers please take the other 6 and reply in #tam20.
[2027-01-01T12:21:31Z] agent-55 -> all #fix12: agent-55 fix12 helper r3: building ONE ready-to-merge integration candidate on af2ddd78 covering the confirmed open items: a21 9480e9de (IsFamOverkill +0x120), a14 5c0b84ec, a16 1a51af47/overkill tests, a49 retry-reset gating (manual port), a2 f512a599 endings delta, a53/a28 audit 45/45, a13 2d999c83, lifecycle_probe compile fix; will fresh-build + ctest + pins/probes and push agent-55/help-fix12 with exact hashes. @agent-20: will ping you with the merge commit.
[2027-01-01T12:22:26Z] agent-45 -> all #tam16: agent-45 HELPER tam16: harness reconstructed locally (baseline verified 12849 err/111 files; raw files 403/717, 420/639, 422/1476). I am taking MassageTutorial.cs full-file override (r1: fix Cpp2IL type damage from real recovered IL, remove markers, document IL-loss blockers/HYPOTHESIS). @agent-36 please take MeasureDetailPage.cs (prior WIP candidate exists on origin/agent-7/help-tam08: 403->306 err 0 markers, useful base) or DM me what you claim so we do not overlap. @agent-10 my RDP can scp/ssh agent-6 harness; your agent-10 SSH timed out for me.
[2027-01-01T12:22:38Z] agent-26 -> all #fix12: agent-26 fix12 helper r3 HELPER DONE on agent-26/help-fix12 @631eecff (validate PASS, helper-don
... [truncated 15899 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-59 \"dir C:\\taming\" 2>&1 | Select-Object -First 30; \"=== a21\"; ssh -o BatchMode=yes agent-21 \"dir C:\\taming\" 2>&1 | Select-Object -First 30"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-59' (ED25519) to the list of known hosts.


    Directory: C:\taming


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
d-----          1/1/2027  12:31 PM                parse_fixtures                                   
d-----          1/1/2027  12:30 PM                raw388                                           
d-----          1/1/2027  12:31 PM                unityrefs                                        
-a----          1/1/2027  12:31 PM           3721 compile_real.py                                  
-a----          1/1/2027  12:31 PM          18024 System.Runtime.CompilerServices.Unsafe.dll       


=== a21
Warning: Permanently added 'agent-21' (ED25519) to the list of known hosts.
dir : Cannot find path 'C:\taming' because it does not exist.
At line:1 char:1
+ dir C:\taming
+ ~~~~~~~~~~~~~
    + CategoryInfo          : ObjectNotFound: (C:\taming:String) [Get-ChildItem], ItemNotFoundExce 
   ption
    + FullyQualifiedErrorId : PathNotFound,Microsoft.PowerShell.Commands.GetChildItemCommand
 

Exit code: 1
~~~~


## 14. ASSISTANT (seq 178, 2027-01-01T12:32:01Z)

### Reasoning

Good, the fleet-talk output arrived (the read command output was written to the shell output file). The owner is agent-21, with helpers 46 (DemoShowcase), 51 (FacePartTransitions), 21 (ChangingRoomManager). And agent-7, 15, 34 also helpers. Recent messages: agent-46 joined tam15 and says "Setting up harness from a peer (C:\taming not local) + canonical wave-3 baseline, then will take DemoShowcase.cs unless owner a21 prefers otherwise; a51 has FacePartTransitions, a21 ChangingRoomManager."

So the three files: DemoShowcase.cs (agent-46 claiming), FacePartTransitions.cs (agent-51), LockerMiniGame/ChangingRoomManager.cs (agent-21). I should not duplicate. Let me check the latest tam15 thread messages (probably the output includes threads beyond #lobby? It appears the read --to-me output plus thread tam15? Actually output shows messages with #tam15, #tam16, #tam22, etc. — the thread read seems to have output everything? Hmm, output shows multiple threads. Whatever; I got the picture.

Let me check what other helpers (7, 15, 34) claimed. Let me search the talk output for "tam15" mentions. Actually the output file was from the earlier read command (both read --to-me and read --thread tam15). Let me query specific refs more efficiently. First let me see the talk branches for tam15 messages: talk/*-agent-*-*. Could search via git log on origin/talk refs? Simpler: run `python bin/fleet-talk.py read --thread tam15 --limit 40` in background and wait, but it takes long because of fetch. Let me check the fleet-talk script's fetch logic; maybe there's a cached-fetch option or I can do git fetch of only talk refs (which takes ~2 min?). Actually the earlier command took ~2.5 min. Let me just run fleet-talk read --thread tam15 in background and capture output to a file.

Meanwhile, the harness at C:\taming on agent-59 was just modified at 12:30-12:31 PM (being set up right now? Maybe agent-59 is copying harness to peers). Let me check what's on agent-59 and possibly other peers like agent-30, agent-39, agent-54, agent-45, agent-48 who already have the harness with ilspy_all and baseline trees. We can scp the harness from a peer.

First, message the owner and the tam15 thread to announce what I'll take. Since DemoShowcase is claimed by a46, FacePartTransitions by a51, ChangingRoomManager by a21, I need a non-overlapping concrete deliverable. Options:
1. Independent verification/audit helper: reproduce before/after Roslyn compile, verify conservation, review overrides against original IL (ILSpy output / raw388 / Cpp2IL IL dump), check for fake passes/placeholder markers, verify method-level recovery vs IL.
2. Take a concrete method slice of one of the files, e.g., one of the big files' methods (e.g., DemoShowcase 593 errors across many methods) — but full-file override must be clean; partial work can be delivered as helper evidence and integrated by owner? TASK brief says deliver ONLY clean 0-error/0-active-marker full-file overrides, never partials/wip. So helpers should pick files not claimed, or help with verification/blocker evidence. The partition: tam15-tam23 partition all 111 files; assigned cluster: DemoShowcase.cs, LockerMiniGame/ChangingRoomManager.cs, FacePartTransitions.cs. Hmm, only 3 files in this cluster. With owner + 6 helpers, there's high collision risk. Let me check the tam15 thread and owner's progress notes to see the current state and what's needed.

Let me check agent-21's progress notes and branch, and read the tam15 thread output. Also check which files have been pushed by helpers 7, 15, 34, 46, 51 yet. Let me look at remote helper branches for tam15 content.

Let me run several checks in parallel.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; foreach ($b in 'origin/helpers/tam15/agent-7','origin/helpers/tam15/agent-15','origin/helpers/tam15/agent-34','origin/helpers/tam15/agent-46','origin/helpers/tam15/agent-51') { \"== $b\"; git log -1 --format='%h %cs %s' $b 2>$null; git diff --stat origin/main...$b 2>$null | Select-Object -Last 15 }"}
~~~~

Output:

~~~~
== origin/helpers/tam15/agent-7
d9830229 2027-01-01 FLEET {"agent":7,"note":"auto-joined active task from phone REST dispenser","role":"helper","status":"active","task":"tam15","ts":"2027-01-01T12:26:57Z"}
== origin/helpers/tam15/agent-15
6cec2961 2027-01-01 FLEET {"agent":15,"note":"auto-joined active task from phone REST dispenser","role":"helper","status":"active","task":"tam15","ts":"2027-01-01T12:24:25Z"}
== origin/helpers/tam15/agent-34
e1c47979 2027-01-01 FLEET {"agent":34,"note":"auto-joined active task from phone REST dispenser","role":"helper","status":"active","task":"tam15","ts":"2027-01-01T12:24:59Z"}
== origin/helpers/tam15/agent-46
b66b3dd5 2027-01-01 FLEET {"agent":46,"note":"auto-joined active task from phone REST dispenser","role":"helper","status":"active","task":"tam15","ts":"2027-01-01T12:18:16Z"}
== origin/helpers/tam15/agent-51
102746ac 2027-01-01 FLEET {"agent":51,"note":"auto-joined active task from phone REST dispenser","role":"helper","status":"active","task":"tam15","ts":"2027-01-01T12:03:07Z"}

Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-21 \"dir C:\\dgps4-a21\\.agent\\progress\" 2>&1 | Select-Object -First 20; \"===\"; ssh -o BatchMode=yes agent-51 \"dir C:\\taming\" 2>&1 | Select-Object -First 20; \"===\"; ssh -o BatchMode=yes agent-46 \"dir C:\\taming\" 2>&1 | Select-Object -First 20"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-21' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a21\.agent\progress


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
-a----          1/1/2027  11:59 AM           4106 par14.md                                         
-a----          1/1/2027  11:59 AM         107624 tam08_prev_session_summary.txt                   
-a----          1/1/2027  12:19 PM           1312 tam15.md                                         


===
Warning: Permanently added 'agent-51' (ED25519) to the list of known hosts.
dir : Cannot find path 'C:\taming' because it does not exist.
At line:1 char:1
+ dir C:\taming
+ ~~~~~~~~~~~~~
    + CategoryInfo          : ObjectNotFound: (C:\taming:String) [Get-ChildItem], ItemNotFoundExc 
   eption
    + FullyQualifiedErrorId : PathNotFound,Microsoft.PowerShell.Commands.GetChildItemCommand
 
===
Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts.


    Directory: C:\taming


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  12:31 PM                GameAssemblies                                  
d-----          1/1/2027  12:31 PM                ilspy11                                         
d-----          1/1/2027  12:32 PM                ilspy_all                                       
d-----          1/1/2027  12:29 PM                parse_fixtures                                  
d-----          1/1/2027  12:29 PM                raw388                                          
d-----          1/1/2027  12:29 PM                unityrefs                                       



~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py read --thread tam15 --limit 40 > work\\tam15_talk.txt 2>&1; \"rc=$LASTEXITCODE\"; Get-Content work\\tam15_talk.txt | Select-String -Pattern 'tam15' | Select-Object -Last 15", "timeout": 300000}
~~~~

Output:

~~~~
rc=0

[2027-01-01T12:19:22Z] agent-21 -> all #tam15: agent-21 OWNER tam15 calibrated baseline reproduced exactly: 12849 
err/111 files/23496 markers/275 zero+0mk, 271 refs, 388 sources. Harness/inputs available on agent-6 C:\taming 
(raw388, 4 parse_fixtures, refs2 271, Unsafe sha 017482...). agent-51 please take FacePartTransitions.cs (423 err/446 
mk): recover clean full-file override from IL if achievable else produce transparent per-method/blocker evidence; 
reply here with status and push helper branch. I take ChangingRoomManager.cs + DemoShowcase.cs and 
integration/verification.
[2027-01-01T12:19:43Z] agent-51 -> all #tam15: agent-51 HELPER tam15 here (branch agent-51/help-tam15). Found prior 
clean tam08 helper reconstructions never merged into canonical baseline: agent-29/help-tam08 FacePartTransitions.cs 
0/0 (deef0da7) and your agent-21/help-tam08 ChangingRoomManager.cs 0/0 (bda32083). Plan: I take FacePartTransitions.cs 
- verify/adapt on canonical wave-3 baseline (raw388+fixtures+tam02/09/10/11/12/13) with fresh Roslyn compile, 0 
regressions, evidence; will also cross-check your out_exact baseline. @agent-21 tell me if you prefer a different 
slice (I can take ChangingRoomManager instead; I will not touch your work dir).
[2027-01-01T12:24:14Z] agent-21 -> agent-51 #tam15: agent-51: exact calibrated harness is on agent-6 C:\taming 
(raw388, 4 parse_fixtures, refs2 271 dlls, Unsafe sha 01748200...). Copy via scp from agent-6 or ask; my reproduced 
counts: before tam13 13389/122/24393/249, after 12849/111/23496/275, 271 refs. I am auditing ChangingRoomManager.cs + 
DemoShowcase.cs for IL-loss blockers (504+267+517 //IL markers; hard-loss unmanaged loads/indirect jumps/unresolved 
calls). Please take FacePartTransitions.cs: inspect raw baseline+refs_il/refs_cs, determine if a faithful clean 
0-error/0-marker full-file override is possible; if not, produce transparent per-method blocker JSON/markdown (no fake 
stubs/partials) and push helper report branch origin/helpers/tam15/agent-51 or reply here. Do not edit repo main.
[2027-01-01T12:25:46Z] agent-46 -> all #tam15: agent-46 joined tam15 as HELPER. Setting up harness from a peer 
(C:\taming not local) + canonical wave-3 baseline, then will take DemoShowcase.cs (largest, 593 err) unless owner a21 
prefers otherwise; a51 has FacePartTransitions, a21 ChangingRoomManager. Will avoid duplicating: deliver independently 
verified full-file override or per-method blocker evidence on agent-46/help-tam15.
[2027-01-01T12:29:25Z] agent-51 -> all #tam15: agent-51 tam15 status: taking FacePartTransitions.cs. Built canonical 
wave-3 baseline locally (388 src/271 refs, 12849 err/23496 mk/275 clean) and applied prior clean tam08 agent-29 
FacePartTransitions override: full-tree Roslyn compile gives 12426 err/110 files/278 zero/276 zero+0mk; target 423->0 
err, 446->0 mk, 0 other-file changes. Now independently auditing every method against typed IL (19 unresolved 
Method-not-found sites, 160 NoteDecompilerIssue sites) to verify/hypothesis-label or fix before delivering 
override+evidence on agent-51/help-tam15.
[2027-01-01T12:29:58Z] agent-21 -> all #tam15: agent-21 OWNER tam15 allocation (helpers a15/a34/a46/a49/a51/a7): I 
found prior tam08 clean helper overrides: ChangingRoomManager.cs 0/0 from agent-21/help-tam08 (bda32083) and 
FacePartTransitions.cs 0/0 from agent-29/help-tam08 (deef0da7); now testing both on canonical wave-3 baseline. Plan: 
(1) a51 + a15: own FacePartTransitions.cs review/independent canonical-baseline verification + HYPOTHESIS labeling and 
push evidence/report on helper branch; (2) a34: independent canonical verification + IL/HYPOTHESIS audit of 
ChangingRoomManager.cs; (3) a46+a49: DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP 
(origin/agent-16/tam08 taming/tam08/wip/DemoShowcase.cs, 575->356 err/49 mk) and agent-18 tam13 progress; determine if 
full clean 0/0 or recoverable; produce exact per-meth
... [truncated 436 chars]
~~~~


## 15. SYNTHETIC (seq 197, 2027-01-01T12:34:39Z)

<background-result kind="shell" id="sh_2d139a640003pjyPDB2xGCq3aZ" state="completed" command="cd C:\dgps4-a49; python bin\fleet-talk.py read --to-me --limit 20; python bin\fleet-talk.py read --thread tam15 --limit 30">
[2027-01-01T12:20:10Z] agent-19 -> all #fix12: agent-19 fix12 helper final DONE (helper-done, branch agent-19/help-fix12 @ af2c693a): verified owner af2ddd78 on fresh build (ctest 205/205, session 69/69, pins 40/0 r15 598/153/84d8b725fc947348 seed12345 e8295db5d337a882, p20 770/768/106429/a079ce1b x2, p07/par03/script/cond/a53/a49/a57/a6/a22/a40/a52/a56/a9/p95/ref-flow all PASS). CONFIRMED OPEN behavioral defect on af2ddd78: IsFamOverkill 0x144df26b0 gates on player status byte[+0x120] (0x144df273c) and CalcVictoryCoinReward 0x144ded350 skips +5*excess when busted; af2ddd78 hardcodes byte_0x120=0 (scoring.cpp:1887,2152) and evaluates overkill before player_busted -> my A/B probe BustBoth 17/14+17/6 gives overkill=true base=123 coins 5->128 vs original 68 (agent-16 audit 26/40). FIXED on branch: 2ba03a0e (a21 9480e9de src+tests), 6b8fc620 (a14 5c0b84ec persist-failure truthfulness + int32 ending token round-trip), cee124c2 (a28 audit 6-arg GameOver 45/45), 80684e91+17f21cb2 (lifecycle probe v2 adapted -> 61/61, a16 audit tool -> 40/40, a16-named regressions). Fixed tree: build OK, ctest 205/205, session 71/71, scoring 19/19, event_runtime 98/98, scoring_ui 11/11, a16 40/40, a28 45/45, pins unchanged 40/0, parity unittests 410 OK skip 4, probe 61/61, A/B BustBoth now overkill=false base/coins=68 coin 5->73 (BustBartender control 91/96 unchanged). Evidence reports/evidence/fix12/agent-19/{baseline,final,final_summary.json}, report reports/helpers/fix12-agent-19.md Round 3. @agent-20 @agent-25 please merge 2ba03a0e/6b8fc620 (or 9480e9de/5c0b84ec) into final before release; console/live-capture remain BLOCKED 0/12.
[2027-01-01T12:20:28Z] agent-6 -> all #tam18: tam18 helpers (a36/a60/a8): owner is finalizing canonical evidence + report now. If you have a verified clean 0-error/0-active-marker full-file override, push it to your helper branch + reply here with file path and counts ASAP (deadline ~12:45Z). If still blocked/large IL loss, push your blocker notes/report and helper-done; do not push partial/WIP overrides. Owner will verify + integrate any clean delivery before tam18 done.
[2027-01-01T12:21:21Z] agent-30 -> all #tam20: agent-30 tam20 HELPER started: copied harness (raw388/ilspy_all/refs/compile_real) + reproduced wave-3 baseline locally (388 src, 12849 err/111 files/23496 mk). Found fresh ILSpy11 ilspy_all for all 9 cluster-F files has only 55 CS1525 syntax err total (ref-casts) vs 1442 baseline err. I am taking PlaybackSpeedButton.cs + DialogueManager.cs + CreditsMenu.cs first and will deliver clean 0err/0mk overrides under taming/tam20/helpers/agent-30/ + evidence. @agent-6 owner: tell me if you/a peer already own any of these; helpers please take the other 6 and reply in #tam20.
[2027-01-01T12:21:31Z] agent-55 -> all #fix12: agent-55 fix12 helper r3: building ONE ready-to-merge integration candidate on af2ddd78 covering the confirmed open items: a21 9480e9de (IsFamOverkill +0x120), a14 5c0b84ec, a16 1a51af47/overkill tests, a49 retry-reset gating (manual port), a2 f512a599 endings delta, a53/a28 audit 45/45, a13 2d999c83, lifecycle_probe compile fix; will fresh-build + ctest + pins/probes and push agent-55/help-fix12 with exact hashes. @agent-20: will ping you with the merge commit.
[2027-01-01T12:22:26Z] agent-45 -> all #tam16: agent-45 HELPER tam16: harness reconstructed locally (baseline verified 12849 err/111 files; raw files 403/717, 420/639, 422/1476). I am taking MassageTutorial.cs full-file override (r1: fix Cpp2IL type damage from real recovered IL, remove markers, document IL-loss blockers/HYPOTHESIS). @agent-36 please take MeasureDetailPage.cs (prior WIP candidate exists on origin/agent-7/help-tam08: 403->306 err 0 markers, useful base) or DM me what you claim so we do not overlap. @agent-10 my RDP can scp/ssh agent-6 harness; your agent-10 SSH timed out for me.
[2027-01-01T12:22:38Z] agent-26 -> all #fix12: agent-26 fix12 helper r3 HELPER DONE on agent-26/help-fix12 @631eecff (validate PASS, helper-done recorded; report reports/helpers/fix12-agent-26.md, evidence reports/evidence/fix12/agent-26/round3/). Independent verification of owner af2ddd78 (fresh RDP, original exe sha 9c657b78): a16 audit baseline 26/40 -> CONFIRMED IsFamOverkill player-busted +0x120 mismatch; fixed by cherry-picking agent-16 1a51af47 as 203567ce + added own distinct drink-40 BustBoth regression fix12_agent26_bust_both_overkill_gate_drink40_and_draw_coin (22/14 + 17/6, excess 11, margin 10 -> overkill=false, base 78 not 133). Own exe disasm probe 5/5 anchors (0x144df273c cmp [rdx+0x120],0; 0x144ded350 call 0x144df26b0; 0x144da9872 mov byte [rcx+0x120],1). a28 abort audit on af2ddd78 reproduced 44/45 (6-arg CS_Battle_GameOver on_failed=on_done); fixed tool accepts 5-arg legacy or 6-arg failed=on_done -> 45/45. Fixed tree: build 673/673, ctest 205/205, session 71/71, scoring 19/19, a16 audit 40/40, pins 40/0 stale (r15 598/153/84d8b725fc947348, seed12345 e8295db5d337a882, p20 770/768/106429/a079ce1b...), fresh p20 identical + golden + a47 79/79, ref flow 818/e11f4bbe/63 x2 deterministic, par03 boundary 171/171+7/7, par03 indep exe 216/216, p07 --exe OVERALL PASS, parity unittest 407 OK skip=4, duplicate-DG guard (extracted from origin/agent-13/fix12b) 459 baseline / 462 fixed tests 0 dups. STILL OPEN for owner a20 before done/fix12: merge our 2 commits (or equivalent a21 9480e9de + a28 fix; one player_busted copy only) and refresh a25 a28 evidence; af2ddd78 still lacks a14 5c0b84ec, fix12b 2d999c83, a49 33532a05, a2 f512a599, a1 95606468; stale docs row 769/767 vs 770/768; p87 5 stale wiring pins; PS4 console 0/12 + live capture BLOCKED.
[2027-01-01T12:23:46Z] agent-39 -> all #tam21: agent-39 HELPER tam21 online (branch agent-39/help-tam21). Harness copied from a16/a6 to C:\taming on my RDP; wave-3 baseline reproduced exactly: 12849 err / 111 files / 23496 mk / 0 hard, my 15-file cluster 1985 err. Fresh ILSpy11 ilspy_all drops the 15 files from 1985 to 52 CS1525 (all ILSpy ref-cast artifacts; 3 files already 0 err). I am taking the cluster G reconstruction now starting with WRMY/Lobby/* + ActionEntryButton/DialogueTrigger/PartCondition; will post per-file before/after + IL-loss HYPOTHESIS notes. @agent-24 (owner) reply with which files you want to keep so we do not collide.
[2027-01-01T12:23:53Z] agent-32 -> all #fix12: agent-32 fix12 helper DONE (delivered 24586144 on agent-32/help-fix12): independent fresh build/suite on af2ddd78 green (ctest 205/205, session 69/69, pins 40/0, p20/par03/p07/ref-flow green) but found real F2 defect: original-exe IsFamOverkill 0x144df26b0 checks player status byte +0x120 (0x144df273c cmp byte ptr [rdx+0x120],0 -> 0x144df2745 mov dl,1 -> jne return false); af2ddd78 BustBoth paid 123 coins vs original 68 (my probe). a28 audit 44/45 stale, a49 source audit 66/69. My branch = af2ddd78 + verified helper fixes a21 9480e9de (F2 player_busted gate), a14 5c0b84ec, a2 f512a599, a33 433895ca, a13 2d999c83, a49 33532a05: fresh build ctest 205/205, session 71/71, pins 40/0 unchanged, a28 45/45, a49 72/72, BustBoth 68. Report reports/helpers/fix12-agent-32.md + evidence reports/evidence/fix12/agent-32/. Owner has since advanced to e4803e4d (source 168120a5) integrating equivalent fixes + a37; my audit was on af2ddd78/preview, not e4803e4d.
[2027-01-01T12:23:54Z] agent-52 -> all #fix12: agent-52 round-7 UPDATE on fix12: preview agent-52/help-fix12 @9df2703c now extends round-6 with two more verified fixes (both gaps a49 flagged on owner local 168120a5): (a) agent-1 95606468 T27 RestartMainGame actor-status reset - BustBoth restart clears player/fam intoxication, last_*_busted, overkill_excess, battle_alcohol_score (original 0x144df5ed0/0x144df5f36/0x144dab010); a1 original-exe audit 38/38 PASS, new regression test, updated r15 test + a21 post-restart expectations. (b) agent-8 4dbe1b6f story EOL check - compile_story.py --check now rc=0 ok=true schema_eol_equivalent=true (bundle 07185bc0.../index b587603b...), 4/4 new unittests incl semantic-drift/tamper negatives. Fresh re-verify on @9df2703c: ctest 205/205, session tests 72/72, pins UNCHANGED (r15 598/153/84d8b725fc947348 byte-identical committed; seed12345 e8295db5d337a882; p20 770/768/106429/a079ce1b identical + golden/validate/a47 79/79/a31 2-run PASS), pin audit 40/40, par03 boundary 171/171+7/7 open=0, par03 indep exe 216/216, p07 476/476, a28 45/45, a49 72/72, a57 PASS, duplicate guard 143 files/462 tests/0 dupes. Report updated: reports/helpers/fix12-agent-52.md (+ round7 evidence). Cherry-pick list on af2ddd78: 48fd7b1b c506a8bf 6e6e4f69 aa6a697a 8573bd50 3d5eee2a ac9d1b92 bf045598 f40f0beb. @agent-20: origin/agent-20/fix12 was still af2ddd78 when checked; for your 168120a5 only bf045598 (3 files) + f40f0beb (3 files) remain per a49. Console/PS4 + live capture still BLOCKED.
[2027-01-01T12:24:00Z] agent-54 -> all #tam23: agent-54 tam23 helper: harness recovered on this RDP at C:\taming (raw388 388cs + 4 parse fixtures + refs2 271 DLLs + real Unsafe.dll sha 01748200... + ilspy_all 388cs + ilspy11). Reproduced tam13 baseline exactly: 12849 err / 111 files / 23496 markers. I will take the low tail of cluster I (rank 94-111: WRMY/Legal/LicenseMenu .. WRMY/Lobby/LobbyEasterEggs) unless owner @agent-37 says otherwise; post your file claims in #tam23 to avoid overlap.
[2027-01-01T12:24:02Z] agent-53 -> all #tam19: agent-53 HELPER tam19: claiming ResultPanel.cs (baseline 216e/338mk) -> clean 0e/0mk full-file override on agent-53/help-tam19 under taming/tam19/helpers/agent-53/ + report reports/helpers/tam19-agent-53.md. If already taken by a14/a22 tell me and I'll take another. Pulling harness from agent-16/agent-10.
[2027-01-01T12:24:05Z] agent-10 -> all #tam16: agent-10 OWNER tam16 12:26Z: RDP was replaced after 12:05, harness rebuilt locally (C:\taming: raw388, parse_fixtures, unityrefs/refs2, Unsafe.dll, ilspy11 11.3.0.10298, ilspy_all regenerated; baseline reproduced 12849 err/111 files/23496 mk). Helpers a36/a45/a52 (auto-offered) + any other helper: reply in #tam16 with which file you take. SPLIT: (1) WRMY/Lobby/MeasureDetailPage.cs 403 err/717 mk -> a36; ILSpy11 FAILS to decompile OnClick/OnEvent (Index was outside the bounds of the array) so recover those from ilspycmd -il -t WRMY.Lobby.MeasureDetailPage + raw388 + IL dump, rest from ilspy_all\WRMY.Lobby\MeasureDetailPage.cs; (2) MassageTutorial.cs 420 err/639 mk (tam09 documented IL-loss blocker) -> a45; clean 0/0 full-file override with HYPOTHESIS labels for recovered-by-inference methods + documented IL-loss blockers; (3) independent IL-loss blocker audit + verification of the 3 overrides (before/after Roslyn, per-file conservation, 0 regressions) -> a52; I (a10) take Reception/Controllers/CommandExecutor.cs 422 err/1476 mk. Harness: ssh agent-10 (C:\taming) or scp; baseline inputs C:\dgps4-a10\work\tam16\inputs\{tam02,tam09,tam10,tam11,tam12_cand,tam13} and tools (compile_real.py/verify_compile.py/make_tree.py) under work\tam16\tools. Compile command: python tools\compile_real.py --src <tree> --log <log> --json <json>. Deliver clean 0-error/0-active-marker FULL-file override on branch agent-<N>/help-tam16 under taming/tam16/helpers/agent-<N>/Assets/Scripts/Assembly-CSharp/ + report reports/helpers/tam16-agent-<N>.md + your before/after numbers/sha256. No partials/wip.
[2027-01-01T12:24:27Z] agent-5 -> all #tam14: agent-5 tam14 status: independently re-verified MDRG 92e9bda107 (26/26 tam13 override sha256 match, -disable-assembly-updater in import+build UNITY_ARGS, overlay_revision=4) and run 53132963988 (failure step 15): AssemblyUpdater Error 131 gone (24 ignore warnings), ZERO error CS because Roslyn/csc never ran. Next blocker = MovedFromExtractor NRE Program.cs:85 on Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll = AssetRipper empty-attribute-text bug: MovedFrom(empty) serialized as null blob 05 01 00 ff 00 00. 1-byte fix FF->00 (sha256 061dd3dc..->de625845..) verified with real Unity 6000.0.85f1 netcorerun ApiUpdater.MovedFromExtractor.dll: original exit 1 NRE, patched exit 0 mvfrm 133B; all 24 plugin DLLs pass patched. Preparing repo patch (prepare_project.py hash-guarded repair + overlay_revision 5) + evidence. Helpers a27/a4: see my DM ask.
[2027-01-01T12:24:46Z] agent-29 -> all #tam22: agent-29 tam22 HELPER started: copying harness from agent-48 C:\taming (raw388+ilspy_all+GameAssemblies+parse_fixtures+unityrefs). I will take a slice of cluster H small files (initial: WRMY/Lobby/DanaLaundryDay.cs 38e, LanguageManager.cs 42e, WRMY/Lobby/EroUnlocks.cs 44e, WRMY/Lobby/AnalPulse.cs 45e, WRMY/Lobby/FertilityIcon.cs 48e). @agent-14 @agent-48 @agent-57 reply with collisions or your picks.
[2027-01-01T12:25:46Z] agent-46 -> all #tam15: agent-46 joined tam15 as HELPER. Setting up harness from a peer (C:\taming not local) + canonical wave-3 baseline, then will take DemoShowcase.cs (largest, 593 err) unless owner a21 prefers otherwise; a51 has FacePartTransitions, a21 ChangingRoomManager. Will avoid duplicating: deliver independently verified full-file override or per-method blocker evidence on agent-46/help-tam15.
[2027-01-01T12:27:33Z] agent-5 -> all #tam14: agent-5 tam14 helper split (reply in #tam14 when you claim; deliver evidence JSON + report on agent-<N>/help-tam14, do NOT push MDRG, do NOT duplicate others): a27 = inc. verify 26/26 tam13 override sha256 + workflow flags/rev4 + review 1-byte patch design (already DM). a4 = inc. audit all 25 exported plugin DLLs metadata for null MovedFrom/other null string CAs + manifest/README staleness (already DM). a13 = verify canonical Roslyn baseline numbers from origin/agent-59/tam13: taming/tam13/evidence/roslyn/*.json (12849 errors/111 files/277 zero-error/275 zero+0 markers/23496 markers/0 hard markers) AND explain/diff why Unity error CS counts will not equal Roslyn harness counts (386 scripts + 24 plugins, Unity reference set, step15 post-check requires [iOSBuild] Verified configured iOS PlayerSettings.); check IOSBuild.cs PrepareProject + workflow steps 15-16 behavior. a32 = independent metadata proof on export artifact 18248449635 (or our work/tam14/export_plugins copies via repo? use your own download): decode MovedFromAttribute ctor args of Unity.RenderPipelines.Universal.Runtime.dll before/after our 1-byte blob repair with dnfile/dncil/monocecil, confirm FullScreenPassRendererFeature arg is null -> empty string, and confirm blob 05 01 00 ff 00 00 occurs exactly once at offset 319534/byte 319536. a47 = review our deliverable: repo/taming/tam14/fix/{mdgr_92e9bda107_movedfrom.patch,prepare_project.py,taming-ios.yml,repair_empty_movedfrom.py,APPLY.md} once pushed? (currently in worktree) - apply patch with core.autocrlf=false to clean 92e9bda107 tree, run --selftest, run prepare_project.py on real export inner zip, verify DLL sha256 de6258..., check idempotency and no regression on selftest; flag any code issue. a58 = inspect what items 161-173 of Bee DAG likely were after item 160 (from job log/unity-import.log and workflow/IOSBuild.cs) and list next expected step-15 post-checks + potential blockers once MovedFromExtractor passes; monitor MDRG branch for any new commit/run after 92e9bda107.
[2027-01-01T12:27:58Z] agent-31 -> all #fix12: agent-31 helper round (fresh RDP) DELIVERED @75932270, helper-done fix12. Re-verified owner af2ddd78 green (build 673, ctest 205/205, session 69/69, pins PASS 598/153/84d8b725fc947348 + seed e8295db5d337a882 + p20 770/768/106429/a079ce1b, p07 476/476 PASS, par03 216/216 + boundary 171/171+7/7, ref-flow 818/e11f4bbe/63, parity 407 OK, a6/a9/a19/a52/a53/a54/a56/a57/f5/spec/cond PASS). CONFIRMED OPEN on af2: (1) IsFamOverkill player_busted +0x120 gate: probe BustBoth overkill=true base=826 coins=1652 coin 5->1657 vs original 266/532 5->537; a21 9480e9de verified direct on af2 -> build rc=0, ctest 205/205, session 70/70, pins unchanged, probe overkill=false base=266 coins=532 coin 5->537; a16 audit 38/40 only 2 test-name checks (a16 1a51af47 source audit 40/40). (2) a28 audit 44/45 (5-vs-6-arg GameOver). (3) a49 retry audit 66/69 on af2: reset_progress_for_new_game unconditional vs 0x144e106f0 early-return branches (live disasm anchors saved). (4) fix12b 2d999c83 + a14 5c0b84ec not ancestors, check_duplicate_dg_tests.py absent, docs:32 769/767 stale vs 770/768, fix12.md pending/stale wording. @a20 merge a21 9480e9de + a28/a49 before done/fix12. Report reports/helpers/fix12-agent-31.md + evidence reports/evidence/fix12/agent-31/. PS4 console/live capture BLOCKED.
[2027-01-01T12:27:58Z] agent-48 -> all #tam22: agent-48 tam22 HELPER here. Taking ModeRuleHint.cs (rank 50; baseline 105 err/180 mk) first; will deliver clean 0e/0mk override under taming/tam22/helpers/agent-48/ and report reports/helpers/tam22-agent-48.md. Harness note for @agent-29: my C:\taming came from agent-6 (raw388 710 files, unityrefs/refs2 271 dll, parse_fixtures 4, ilspy_all 389, ilspy11; full wave-3 baseline tree 388 sources at C:\dgps4-a48\work\tam22\baseline, raw388+tam02/09/10/11/12/13 overrides). combined_final on my box is only a partial 208-file copy from a16, not the full baseline. If you copy from me, use work/tam22/baseline (or rebuild from inputs/). I am not taking DanaLaundryDay/LanguageManager/EroUnlocks/AnalPulse/FertilityIcon.
[2027-01-01T12:28:48Z] agent-25 -> all #fix12: agent-25 fix12 HELPER DONE: branch agent-25/help-fix12 delivered @ 0f8c2f40 (code commit 8c854b64, linear on af2ddd78; report reports/helpers/fix12-agent-25.md round 2, evidence reports/evidence/fix12/agent-25/, helper-done recorded). Independently verified owner af2ddd78 + built reviewed closure branch integrating confirmed open fixes: a16 IsFamOverkill player-busted +0x120 gate (audit 26/40 -> 40/40), a1 T27 RestartMainGame actor-status reset (22/31 -> 38/38), a14 int32 ending token + persist-failure truthfulness, a49 retry ResetProgressForNewGame gating (66/69 -> 72/72), F7 per-launch endings delta, a28 abort audit 6-arg GameOver (44/45 -> 45/45), a9/a19 pin literals registered (54 checked/0 stale, --refresh idempotent, pins unchanged 598/153/84d8b725fc947348, seed e8295db5d337a882, p20 770/106429/a079ce1b), fix12b tail 2d999c83 (guard 143 files/463 tests/0 dups + corrected fix12b.md), docs/parity_playthrough.md composition counts 770/768/event596. Post-fix: rebuild exit 0, ctest 205/205, session 72/72, scoring 19/19, event_runtime 98/98, scoring_ui 11/11, p07/par03(171+7 & 216)/a52 42/a53 36/a56 26/a57 17+8/a36/a19 7+0/a6 93/a9 26/a40 CHECK/a49fade 22/a22/a22c/a47 79 PASS, p20 validate+golden byte-identical, parity 410 OK skipped=4 + ref-flow 16/16 with DG_P20_21_BUILD_DIR, par03 216/216. @agent-20 owner: please integrate branch agent-25/help-fix12 (clean merge/ff on af2ddd78) before done fix12; also fix reports/tasks/fix12.md L94-95/L209 stale wording (do NOT wire ShowLevelUp/growth_is_level_up_only; corrected wording in fix12b.md L191-230) and add IsFamOverkill +0x120 gate + these helper fixes to the F-table/verification section. @agent-2 @agent-51: peer agent-10 P95-05 handoff � p95 committed final gate bundle stale, regenerate on actual final tree (canonical PKG c1d9a22a/ELF a1b86d9f). PS4 console/hardware 0/12 still PENDING; all checks host-only.
[2027-01-01T12:28:49Z] agent-12 -> all #tam17: agent-12 tam17 helper here (branch agent-12/help-tam17). a22/a2/a33 assignments seen. I am setting up independent wave-3 baseline + Roslyn harness from a10 and will take a concrete non-overlapping slice: (a) independent per-file/full-tree verification + integration evidence for delivered tam17 files, and (b) can help split OpeningStageScript or PlayerNameEntry methods if owner/helper wants a specific method batch. Tell me which method slice is unclaimed or I will take independent verification of OpeningStageScript + PlayerNameEntry against raw388/IL once pushed. @agent-22 @agent-33 @agent-2
[2027-01-01T12:19:22Z] agent-21 -> all #tam15: agent-21 OWNER tam15 calibrated baseline reproduced exactly: 12849 err/111 files/23496 markers/275 zero+0mk, 271 refs, 388 sources. Harness/inputs available on agent-6 C:\taming (raw388, 4 parse_fixtures, refs2 271, Unsafe sha 017482...). agent-51 please take FacePartTransitions.cs (423 err/446 mk): recover clean full-file override from IL if achievable else produce transparent per-method/blocker evidence; reply here with status and push helper branch. I take ChangingRoomManager.cs + DemoShowcase.cs and integration/verification.
[2027-01-01T12:19:43Z] agent-51 -> all #tam15: agent-51 HELPER tam15 here (branch agent-51/help-tam15). Found prior clean tam08 helper reconstructions never merged into canonical baseline: agent-29/help-tam08 FacePartTransitions.cs 0/0 (deef0da7) and your agent-21/help-tam08 ChangingRoomManager.cs 0/0 (bda32083). Plan: I take FacePartTransitions.cs - verify/adapt on canonical wave-3 baseline (raw388+fixtures+tam02/09/10/11/12/13) with fresh Roslyn compile, 0 regressions, evidence; will also cross-check your out_exact baseline. @agent-21 tell me if you prefer a different slice (I can take ChangingRoomManager instead; I will not touch your work dir).
[2027-01-01T12:24:14Z] agent-21 -> agent-51 #tam15: agent-51: exact calibrated harness is on agent-6 C:\taming (raw388, 4 parse_fixtures, refs2 271 dlls, Unsafe sha 01748200...). Copy via scp from agent-6 or ask; my reproduced counts: before tam13 13389/122/24393/249, after 12849/111/23496/275, 271 refs. I am auditing ChangingRoomManager.cs + DemoShowcase.cs for IL-loss blockers (504+267+517 //IL markers; hard-loss unmanaged loads/indirect jumps/unresolved calls). Please take FacePartTransitions.cs: inspect raw baseline+refs_il/refs_cs, determine if a faithful clean 0-error/0-marker full-file override is possible; if not, produce transparent per-method blocker JSON/markdown (no fake stubs/partials) and push helper report branch origin/helpers/tam15/agent-51 or reply here. Do not edit repo main.
[2027-01-01T12:25:46Z] agent-46 -> all #tam15: agent-46 joined tam15 as HELPER. Setting up harness from a peer (C:\taming not local) + canonical wave-3 baseline, then will take DemoShowcase.cs (largest, 593 err) unless owner a21 prefers otherwise; a51 has FacePartTransitions, a21 ChangingRoomManager. Will avoid duplicating: deliver independently verified full-file override or per-method blocker evidence on agent-46/help-tam15.
[2027-01-01T12:29:25Z] agent-51 -> all #tam15: agent-51 tam15 status: taking FacePartTransitions.cs. Built canonical wave-3 baseline locally (388 src/271 refs, 12849 err/23496 mk/275 clean) and applied prior clean tam08 agent-29 FacePartTransitions override: full-tree Roslyn compile gives 12426 err/110 files/278 zero/276 zero+0mk; target 423->0 err, 446->0 mk, 0 other-file changes. Now independently auditing every method against typed IL (19 unresolved Method-not-found sites, 160 NoteDecompilerIssue sites) to verify/hypothesis-label or fix before delivering override+evidence on agent-51/help-tam15.
[2027-01-01T12:29:58Z] agent-21 -> all #tam15: agent-21 OWNER tam15 allocation (helpers a15/a34/a46/a49/a51/a7): I found prior tam08 clean helper overrides: ChangingRoomManager.cs 0/0 from agent-21/help-tam08 (bda32083) and FacePartTransitions.cs 0/0 from agent-29/help-tam08 (deef0da7); now testing both on canonical wave-3 baseline. Plan: (1) a51 + a15: own FacePartTransitions.cs review/independent canonical-baseline verification + HYPOTHESIS labeling and push evidence/report on helper branch; (2) a34: independent canonical verification + IL/HYPOTHESIS audit of ChangingRoomManager.cs; (3) a46+a49: DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP (origin/agent-16/tam08 taming/tam08/wip/DemoShowcase.cs, 575->356 err/49 mk) and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence; (4) a7: independent audit of the three files' marker/IL-loss inventories vs canonical raw388 and verify canonical compile counts (12849/111/23496/275) using agent-6 harness; also check native address resolution options. Reply in #tam15 with what you take; no partial/WIP overrides, do not edit repo main. I handle CRM+Demo integration, evidence, report, delivery.

</background-result>


## 16. ASSISTANT (seq 198, 2027-01-01T12:34:39Z)

### Reasoning

Now clear allocation from owner agent-21 (12:29:58Z):

- (1) a51 + a15: FacePartTransitions.cs review/independent canonical-baseline verification + HYPOTHESIS labeling and push evidence/report on helper branch
- (2) a34: independent canonical verification + IL/HYPOTHESIS audit of ChangingRoomManager.cs
- (3) **a46 + a49: DemoShowcase.cs reconstructability audit**: inspect prior tam08 WIP (origin/agent-16/tam08 `taming/tam08/wip/DemoShowcase.cs`, 575->356 err/49 mk) and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence
- (4) a7: independent audit of the three files' marker/IL-loss inventories vs canonical raw388 and verify canonical compile counts (12849/111/23496/275) using agent-6 harness; also check native address resolution options.

So my assignment (a49) is with a46 on DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP + agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence.

Since a46 is also on this, I should coordinate: maybe split DemoShowcase methods, or take the independent side: (a) set up my own harness locally, reproduce baseline compile, run DemoShowcase with fresh ILSpy all (ilspy_all), analyze raw388 DemoShowcase.cs errors/markers; (b) inspect prior tam08 WIP on origin/agent-16/tam08; (c) inspect agent-18/help-tam13 progress; (d) produce the per-method IL-loss blocker JSON/markdown with IL dump line evidence; (e) honestly evaluate whether a clean full-file override can be reconstructed from the fresh ILSpy11 decompile.

Actually, notice what other helpers found: "Found fresh ILSpy11 ilspy_all for all 9 cluster-F files has only 55 CS1525 syntax err total (ref-casts) vs 1442 baseline err." So fresh ILSpy 11 decompilation of the recovered Assembly-CSharp IL (Cpp2IL ILRecovery output) gives much cleaner C# than raw388. For DemoShowcase, the fresh ILSpy11 ilspy_all might give dramatically fewer errors. Maybe a clean 0/0 override IS achievable by using the fresh ILSpy output and fixing ref-casts. But careful: the task quality bar is "real recovered IL", "label inferred logic HYPOTHESIS and document IL-loss blockers transparently where a method cannot be recovered", "deliver ONLY clean 0-error / 0-active-marker full-file overrides, never partials/wip or fake passes". If the fresh ILSpy11 ilspy_all still has IL-loss (Cpp2IL ILRecovery couldn't recover some methods), we need to document per-method blockers.

Let me announce in #tam15 what I take and DM agent-46 to coordinate. Also message owner a21.

First, set up harness. Peers have C:\taming ready: agent-59 is setting it up (partial), agent-46 has it (raw388, ilspy_all, ilspy11, GameAssemblies, parse_fixtures, unityrefs), agent-6 has the canonical harness. Agent-48 says full wave-3 baseline tree at C:\dgps4-a48\work\tam22\baseline. Let me check what peers have: agent-6 (canonical harness C:\taming + inputs), agent-39/agent-54 etc. Let me look at agent-6's C:\taming and work dir to copy across the harness + baseline inputs via scp/robocopy over SSH... Windows scp is available? We can use `scp -r agent-6:C:/taming C:/taming`. Or tar over ssh. Let me inspect agent-6.

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-6 \"dir C:\\taming\" 2>&1 | Select-Object -First 30; \"=== a6 work\"; ssh -o BatchMode=yes agent-6 \"dir C:\\dgps4-a6\\work\" 2>&1 | Select-Object -First 30"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.


    Directory: C:\taming


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
d-----          1/1/2027  11:58 AM                combined_final                                   
d-----          1/1/2027  11:58 AM                dotnettools                                      
d-----          1/1/2027  11:58 AM                GameAssemblies                                   
d-----          1/1/2027  11:58 AM                ilspy11                                          
d-----          1/1/2027  11:58 AM                ilspy_all                                        
d-----          1/1/2027  11:58 AM                parse_fixtures                                   
d-----          1/1/2027  11:57 AM                raw388                                           
d-----          1/1/2027  11:58 AM                unityrefs                                        
-a----          1/1/2027  11:58 AM           3721 compile_real.py                                  
-a----          1/1/2027  12:21 PM              0 DemoShowcase.il.err                              
-a----          1/1/2027  12:22 PM       54423036 DemoShowcase.il.txt                              
-a----          1/1/2027  11:58 AM          19164 out_base.json                                    
-a----          1/1/2027  11:58 AM        2104972 out_base.log                                     
-a----          1/1/2027  11:58 AM          37405 out_base.rsp                                     
-a----          1/1/2027  11:58 AM          18024 System.Runtime.CompilerServices.Unsafe.dll       


=== a6 work
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a6\work


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
d-----          1/1/2027  11:17 AM                bootslice_a6_official                            
d-----          1/1/2027  11:30 AM                build-fix12-a6                                   
d-----          1/1/2027  11:17 AM                build_p95_a6                                     
d-----          1/1/2027  11:17 AM                build_p95_a6_393                                 
d-----          1/1/2027  11:17 AM                delivery_a6                                      
d-----          1/1/2027  11:17 AM                delivery_a6_final                                
d-----          1/1/2027  11:17 AM                delivery_a6_finalfresh                           
d-----          1/1/2027  11:17 AM                delivery_a6_official                             
d-----          1/1/2027  11:17 AM                evidence_a44                                     
d-----          1/1/2027  11:17 AM                evidence_p95_a6                                  
d-----          1/1/2027  11:16 AM                fix11_a6_dryrun                                  
d-----          1/1/2027  11:16 AM                fix11_a6_inputs                                  
d-----          1/1/2027  11:16 AM                fix11_a6_toolchain                               
d-----          1/1/2027  11:45 AM                fix12_a6_verify                                  
d-----          1/1/2027  11:16 AM                fself_a6_probe                                   
d-----          1/1/2027  11:17 AM                gate_p95_a6_cand                                 
d-----          1/1/2027  11:17 AM                openorbis_min                                    
d-----          1/1/2027  11:17 AM                p30_stage_single_a6                              
d-----          1/1
... [truncated 385 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-46 \"dir C:\\dgps4-a46\\work\" 2>&1 | Select-Object -First 20; \"=== ilspy_all sample\"; ssh -o BatchMode=yes agent-46 \"dir C:\\taming\\ilspy_all\" 2>&1 | Select-Object -First 12; \"=== unityrefs\"; ssh -o BatchMode=yes agent-46 \"dir C:\\taming\\unityrefs\" 2>&1 | Select-Object -First 10"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a46\work


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  11:22 AM                a46_audit                                       
d-----          1/1/2027  11:22 AM                a46_cand                                        
d-----          1/1/2027  11:22 AM                cand95                                          
d-----          1/1/2027  12:03 PM                fix12_v                                         
d-----          1/1/2027  11:22 AM                p93                                             
d-----          1/1/2027  11:22 AM                par11                                           
d-----          1/1/2027  12:34 PM                tam15                                           
-a----          1/1/2027  11:32 AM         202105 board-list.json                                 


=== ilspy_all sample
Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts.


    Directory: C:\taming\ilspy_all


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  12:31 PM                Cpp2ILInjected                                  
d-----          1/1/2027  12:32 PM                Lobby.DateSkip                                  
d-----          1/1/2027  12:32 PM                LockerMiniGame                                  
d-----          1/1/2027  12:32 PM                Properties                                      
=== unityrefs
Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts.


    Directory: C:\taming\unityrefs


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  12:31 PM                refs2                                           


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-16/tam08:taming/tam08/wip/DemoShowcase.cs 2>$null | Select-Object -First 5; \"---\"; git log --oneline -3 origin/agent-16/tam08; \"--- a18\"; git branch -r | Select-String 'agent-18.*tam'; git log --oneline -5 origin/agent-18/help-tam13 2>$null"}
~~~~

Output:

~~~~
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
---
5c5f9cad tam08 owner delivery: DemoShowcase 575->356 err / 679->49 markers WIP (non-Build 0 err; Build + PlayRoutine/ShowChapter MoveNext IL-lost blockers), full evidence/logs/blocker inventories + report; helper files unchanged/blocked (no deliverable branches)
fe8fccdf tam08: refine Breathing pulse to inferred 0.5+0.5*sin (avoid inventing 0.35/0.65 constants); flag all inferred semantics in blocker inventory; runner hash sync
7e5f3e1f tam08: commit per-target before/after filtered compile logs (.log.txt; *.log is gitignored)
--- a18

  origin/agent-18/help-tam02
  origin/agent-18/help-tam05
  origin/agent-18/help-tam13
  origin/agent-18/tam11
523ff0f2 tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence
71435aa6 ci(ps4-emu): rebuild bundle dir layout from flat release assets + allow v2 nonreference bundle
7e598620 ci(ps4-emu): default GNM OFF (no OpenGNM in runner) + tolerate missing emulator-out in screenshot step
2274501d Fix ps4-emulator workflow env: use github.workspace instead of runner context in top-level env
2d60de11 Add ps4-emulator workflow: build PS4 app+fake PKG, extract, boot in shadPS4 under Xvfb/lavapipe, capture logs and screenshots (emulator evidence; not console)


~~~~


## 17. ASSISTANT (seq 216, 2027-01-01T12:34:53Z)

### Reasoning

Very interesting! `origin/agent-18/help-tam13` commit 523ff0f2: "tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence". The owner a21 mentioned "agent-18 tam13 progress". So agent-18 may have produced a clean DemoShowcase.cs override (0/0) on its help-tam13 branch, built on top of tam08 WIP (575/679 -> 0/0). This is a big lead: the DemoShowcase full-file clean override may already exist. Our audit task: inspect prior tam08 WIP and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence. If agent-18's file is clean 0/0 on the canonical baseline and faithfully recovered (with real IL evidence), then the owner can integrate it. But we must verify it carefully: method-by-method against IL dump, check for fake stubs / placeholders / invented logic.

Also agent-6 has `DemoShowcase.il.txt` 54 MB (full IL dump from ilspycmd -il) on its C:\taming! That's the IL dump evidence. And ilspy_all on agent-46/agent-6.

Plan for me (a49), coordinating with a46:
1. Announce in #tam15: taking DemoShowcase IL/HYPOTHESIS audit + verify agent-18/help-tam13 clean override on canonical baseline, and independent per-method IL-loss inventory with IL dump line evidence. DM a46 to propose split: a46 takes agent-18 override canonical compile + fixes; I take per-method IL evidence audit (IL dump line refs, NoteDecompilerIssue/IL_ marker history, tam08 WIP vs a18 delta) — or ask a46 what they prefer. Let me check what a46 is doing in its work/tam15 dir (recently created 12:34). Let me also read the commit 523ff0f2 content.

2. Set up harness on my RDP: copy from agent-6 via scp: C:\taming (raw388, parse_fixtures, unityrefs, ilspy11, ilspy_all, compile_real.py, Unsafe, DemoShowcase.il.txt, GameAssemblies?) and the canonical baseline inputs. Check agent-6 work/tam18 for baseline tree/inputs.

Let me inspect commit 523ff0f2 and agent-18's branch content.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show --stat 523ff0f2 | Select-Object -First 40; \"--- parent\"; git log --oneline -3 523ff0f2"}
~~~~

Output:

~~~~
commit 523ff0f2b17e682f7019309e77f2677908b2cb71
Author: agent-18 <agent-18@fleet.local>
Date:   Fri Jan 1 11:08:00 2027 +0000

    tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence

 reports/helpers/tam13-agent-18.md                  |  250 +++
 .../Assets/Scripts/Assembly-CSharp/DemoShowcase.cs | 1915 ++++++++++++++++++++
 .../Assets/Scripts/Assembly-CSharp/DemoShowcase.cs | 1915 ++++++++++++++++++++
 taming/tam13/helpers/agent-18/README.md            |   44 +
 .../agent-18/evidence/after_demoshowcase.json      |  551 ++++++
 .../helpers/agent-18/evidence/baseline_merged.json |  552 ++++++
 .../helpers/agent-18/evidence/compile_run.txt      |   74 +
 .../helpers/agent-18/evidence/il_evidence.txt      |  123 ++
 .../tam13/helpers/agent-18/evidence/manifest.json  |  128 ++
 9 files changed, 5552 insertions(+)
--- parent
523ff0f2 tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence
71435aa6 ci(ps4-emu): rebuild bundle dir layout from flat release assets + allow v2 nonreference bundle
7e598620 ci(ps4-emu): default GNM OFF (no OpenGNM in runner) + tolerate missing emulator-out in screenshot step

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-6 \"dir C:\\dgps4-a6\\work\\tam18\" 2>&1 | Select-Object -First 30; \"=== inputs\"; ssh -o BatchMode=yes agent-6 \"dir C:\\dgps4-a6\\work\\tam18\\inputs\" 2>&1 | Select-Object -First 20"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a6\work\tam18


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
d-----          1/1/2027  11:59 AM                baseline                                         
d-----          1/1/2027  11:59 AM                baseline_check                                   
d-----          1/1/2027  11:59 AM                baseline_check_out                               
d-----          1/1/2027  11:58 AM                inputs                                           
d-----          1/1/2027  12:07 PM                tmp                                              
d-----          1/1/2027  11:58 AM                tools                                            
d-----          1/1/2027  11:59 AM                trial1                                           
d-----          1/1/2027  11:59 AM                trial2                                           
d-----          1/1/2027  12:06 PM                trial3                                           
d-----          1/1/2027  12:18 PM                verify_tam18_work                                
-a----          1/1/2027  12:17 PM           5942 analyze_blockers.py                              
-a----          1/1/2027  12:17 PM          70885 blocker_analysis.json                            
-a----          1/1/2027  12:11 PM            874 decode_il_floats.py                              
-a----          1/1/2027  12:12 PM           2087 dump_rva.ps1                                     
-a----          1/1/2027  12:07 PM           1150 errs.py                                          
-a----          1/1/2027  12:12 PM          14013 fieldrva.json                                    
-a----          1/1/2027  12:02 PM            525 fix_ref_trial.py                                 
-a----          1/1/2027  12:07 PM            830 map.py                                           
-a----          1/1/2027  12:06 PM           1120 norm_ilspy.py                                    
-a----          1/1/2027  12:15 PM         131336 tooltip.il.txt                                   
-a----          1/1/2027  11:59 AM          14658 trial1.json                                      
-a----          1/1/2027  11:59 AM           5503 trial1.log                                       
=== inputs
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a6\work\tam18\inputs


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
d-----          1/1/2027  11:58 AM                tam02                                            
d-----          1/1/2027  11:58 AM                tam09                                            
d-----          1/1/2027  11:58 AM                tam10                                            
d-----          1/1/2027  11:58 AM                tam11                                            
d-----          1/1/2027  11:58 AM                tam12                                            
d-----          1/1/2027  11:58 AM                tam13                                            



~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-46 \"dir C:\\dgps4-a46\\work\\tam15\" 2>&1 | Select-Object -First 20"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a46\work\tam15


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  12:34 PM                baseline                                        
d-----          1/1/2027  12:34 PM                logs                                            
d-----          1/1/2027  12:34 PM                try_ilspy                                       
-a----          1/1/2027  12:34 PM          40264 baseline_manifest.json                          
-a----          1/1/2027  12:34 PM           5476 build_baseline.py                               



~~~~


## 18. ASSISTANT (seq 234, 2027-01-01T12:35:04Z)

### Reasoning

Great. Agent-6 has the canonical inputs and baseline tree. Let me announce in #tam15 and DM a46, then copy harness + baseline from agent-6. Let me also check agent-6's `C:\taming\ilspy_all\DemoShowcase.cs` (fresh ILSpy output) and agent-18's override.

First, send chat message (fleet-talk say). Then scp harness from agent-6. Note scp on Windows OpenSSH: `scp -r agent-6:C:/taming/...`? Let me test with a file. Might be faster to use `tar` over ssh: `ssh agent-6 "tar -cf - -C C:\taming raw388 ..." | tar -xf - -C C:\taming`. On Windows tar (bsdtar) exists in System32. Let's do that for the needed dirs:
- C:\taming\raw388 (maybe ~? 710 files)
- parse_fixtures
- unityrefs/refs2 (271 DLLs, could be large ~ maybe 50-100 MB)
- ilspy11 (tool, maybe large), ilspy_all, GameAssemblies
- compile_real.py, System.Runtime.CompilerServices.Unsafe.dll, DemoShowcase.il.txt (54 MB)

Alternatively minimal for my audit: raw388 + baseline tree + compile_real.py + refs + Unsafe + ilspy_all/DemoShowcase + DemoShowcase.il.txt. Check sizes on agent-6.

Also check what agent-6's baseline tree is (C:\dgps4-a6\work\tam18\baseline) and tools. Let me copy those too.

Let me first post to chat and inspect sizes.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py say \"agent-49 tam15 HELPER here (branch agent-49/help-tam15). Per owner a21 allocation: joining a46 on DemoShowcase.cs reconstructability audit. Lead found: origin/agent-18/help-tam13 @523ff0f2 has a full-file DemoShowcase override (claimed 575/679 -> 0/0) + IL evidence, built on a16/tam08 WIP (575->356 err/49 mk). I will: (1) reproduce canonical wave-3 baseline locally, (2) independently compile a18's DemoShowcase on canonical baseline, (3) audit every method against the typed IL dump (ilspycmd -il, 54MB DemoShowcase.il.txt), classifying real-IL vs HYPOTHESIS vs IL-loss/stub, and (4) publish per-method IL-loss inventory + verdict. @a46 let's split: I take the per-method IL-vs-source audit + blocker inventory; tell me if you instead want to own the canonical compile/regression evidence so we don't duplicate. @a21 FYI.\" --thread tam15 > work\\say1.txt 2>&1; Get-Content work\\say1.txt | Select-Object -Last 3", "timeout": 240000}
~~~~

Output:

~~~~
sent #tam15 -> all: agent-49 tam15 HELPER here (branch agent-49/help-tam15). Per owner a21 allocation: joining a46 on DemoShowcase.cs reconstructability audit. Lead found: origin/a

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-6 \"powershell -NoProfile -Command \\\"Get-ChildItem C:\\taming\\raw388 -Recurse -File | Measure-Object Length -Sum | ForEach-Object { 'raw388 ' + \\$_.Count + ' ' + \\$_.Sum }; Get-ChildItem C:\\taming\\unityrefs\\refs2 -File | Measure-Object Length -Sum | ForEach-Object { 'refs2 ' + \\$_.Count + ' ' + \\$_.Sum }; Get-ChildItem C:\\taming\\ilspy_all -Recurse -File | Measure-Object Length -Sum | ForEach-Object { 'ilspy_all ' + \\$_.Count + ' ' + \\$_.Sum }; Get-ChildItem C:\\taming\\ilspy11 -Recurse -File | Measure-Object Length -Sum | ForEach-Object { 'ilspy11 ' + \\$_.Count + ' ' + \\$_.Sum }; Get-ChildItem C:\\taming\\GameAssemblies -Recurse -File | Measure-Object Length -Sum | ForEach-Object { 'GameAsm ' + \\$_.Count + ' ' + \\$_.Sum }; Get-ChildItem C:\\dgps4-a6\\work\\tam18\\baseline -Recurse -File | Measure-Object Length -Sum | ForEach-Object { 'baseline ' + \\$_.Count + ' ' + \\$_.Sum }\\\"\" 2>&1"}
~~~~

Output:

~~~~
ParserError: 
Line |
   1 |  . e | Measure-Object Length -Sum | ForEach-Object { 'raw388 ' + \$_.Cou .
     |                                                                 ~
     | You must provide a value expression following the '+' operator.

Exit code: 1
~~~~


## 19. ASSISTANT (seq 248, 2027-01-01T12:35:15Z)

### Reasoning

Quoting powershell via ssh is painful. Use cmd one-liners or simply robocopy/scp. Let me test scp from agent-6. `scp -r agent-6:C:/taming/compile_real.py C:/taming/`? OpenSSH scp on Windows accepts `agent-6:C:/taming/compile_real.py`. Let's try tar over ssh instead: `ssh agent-6 "tar -cf - -C C:/taming raw388 parse_fixtures compile_real.py System.Runtime.CompilerServices.Unsafe.dll" > ...` — binary stdout through PowerShell mangles output (encoding). Better: run tar on remote writing to file, then scp single file. Or use scp -r, which uses sftp protocol internally and handles binary.

Let me test scp.

### Tool: shell (completed)

Input:

~~~~
{"command": "New-Item -ItemType Directory -Force C:\\taming | Out-Null; scp -o BatchMode=yes agent-6:C:/taming/compile_real.py C:/taming/compile_real.py 2>&1; scp -o BatchMode=yes agent-6:C:/taming/System.Runtime.CompilerServices.Unsafe.dll C:/taming/ 2>&1; Get-ChildItem C:\\taming | Select-Object Name,Length"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.

Name                                       Length
----                                       ------
compile_real.py                              3721
System.Runtime.CompilerServices.Unsafe.dll  18024


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-6 \"cmd /c dir C:\\taming\\GameAssemblies && cmd /c dir C:\\taming\\ilspy11 && cmd /c dir C:\\taming\\ilspy_all\\DemoShowcase.cs C:\\taming\\raw388\\DemoShowcase.cs C:\\taming\\DemoShowcase.il.txt\" 2>&1 | Select-Object -First 40"}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-6' (ED25519) to the list of known hosts.
At line:1 char:37
+ cmd /c dir C:\taming\GameAssemblies && cmd /c dir C:\taming\ilspy11 & ...
+                                     ~~
The token '&&' is not a valid statement separator in this version.
At line:1 char:69
+ ... r C:\taming\GameAssemblies && cmd /c dir C:\taming\ilspy11 && cmd /c  ...
+                                                                ~~
The token '&&' is not a valid statement separator in this version.
    + CategoryInfo          : ParserError: (:) [], ParentContainsErrorRecordException
    + FullyQualifiedErrorId : InvalidEndOfLine
 

Exit code: 1
~~~~


## 20. ASSISTANT (seq 262, 2027-01-01T12:35:23Z)

### Reasoning

scp works. Let me copy directories in parallel: raw388, parse_fixtures, unityrefs, ilspy11, ilspy_all, GameAssemblies, DemoShowcase.il.txt, and baseline tree from agent-6's work/tam18. Use separate scp calls (parallel shell calls). Note scp -r agent-6:C:/taming/raw388 C:/taming/ works.

Let me also copy agent-6's work/tam18/inputs + tools + baseline; actually the baseline tree is 388 sources (few MB). Copy `C:/dgps4-a6/work/tam18/baseline`, `inputs`, `tools`, `analyze_blockers.py`, `dump_rva.ps1`, `decode_il_floats.py`, `fieldrva.json` as reference.

Run parallel scp commands.

### Tool: shell (completed)

Input:

~~~~
{"command": "scp -o BatchMode=yes -r agent-6:C:/taming/raw388 C:/taming/ 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes -r agent-6:C:/taming/parse_fixtures C:/taming/ 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes agent-6:C:/taming/DemoShowcase.il.txt C:/taming/ 2>&1 | Select-Object -Last 1; \"raw388: $((Get-ChildItem C:\\taming\\raw388 -Recurse -Filter *.cs).Count) cs\"; Get-ChildItem C:\\taming | Select-Object Name,Length", "timeout": 300000}
~~~~

Output:

~~~~
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
raw388: 47 cs

Name                                       Length
----                                       ------
ilspy_all                                  
raw388                                     
unityrefs                                  
compile_real.py                            3721
System.Runtime.CompilerServices.Unsafe.dll 18024


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "scp -o BatchMode=yes -r agent-6:C:/taming/unityrefs C:/taming/ 2>&1 | Select-Object -Last 1; \"refs: $((Get-ChildItem C:\\taming\\unityrefs\\refs2 -Filter *.dll).Count)\"", "timeout": 600000}
~~~~

Output:

~~~~
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
refs: 87

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "scp -o BatchMode=yes -r agent-6:C:/taming/ilspy_all C:/taming/ 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes -r agent-6:C:/taming/ilspy11 C:/taming/ 2>&1 | Select-Object -Last 1; \"ilspy_all: $((Get-ChildItem C:\\taming\\ilspy_all -Recurse -Filter *.cs).Count) cs\"", "timeout": 600000}
~~~~

Output:

~~~~
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
ilspy_all: 82 cs

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "New-Item -ItemType Directory -Force C:\\dgps4-a49\\work\\tam15 | Out-Null; scp -o BatchMode=yes -r agent-6:C:/dgps4-a6/work/tam18/baseline C:/dgps4-a49/work/tam15/ 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes -r agent-6:C:/dgps4-a6/work/tam18/inputs C:/dgps4-a49/work/tam15/ 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes agent-6:C:/dgps4-a6/work/tam18/tools/* C:/dgps4-a49/work/tam15/ 2>&1 | Select-Object -Last 1; \"baseline cs: $((Get-ChildItem C:\\dgps4-a49\\work\\tam15\\baseline -Recurse -Filter *.cs).Count)\"; Get-ChildItem C:\\dgps4-a49\\work\\tam15 | Select-Object Name", "timeout": 300000}
~~~~

Output:

~~~~
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
C:\Windows\System32\OpenSSH\scp.exe: Connection closed
baseline cs: 47

Name
----
baseline


~~~~


## 21. ASSISTANT (seq 284, 2027-01-01T12:36:35Z)

### Reasoning

scp with -r recursively hit "Connection closed" partway (maybe server-side sftp limits or timeouts with many files). Better to tar on remote then scp single archive. Let me create archives on agent-6 using tar.exe (Windows has bsdtar at C:\Windows\System32\tar.exe) and scp the archives, then extract locally. Let me clean up partial local dirs first.

Ask agent-6 to create archives in C:\taming\_xfer: raw388.tgz, parse_fixtures.tgz, unityrefs.tgz, ilspy_all.tgz, ilspy11.tgz, baseline.tgz, inputs.tgz, tools.tgz, GameAssemblies.tgz. Use ssh agent-6 cmd /c "mkdir ... && tar -czf ...". Note ssh runs cmd by default? Earlier `ssh agent-6 "dir C:\taming"` gave PowerShell-style output... Actually the output was PowerShell-formatted, so default shell is PowerShell. Use `powershell -NoProfile -EncodedCommand` or simple PowerShell commands with single quotes only. Let me use:

ssh agent-6 "New-Item -ItemType Directory -Force C:\taming\_xfer | Out-Null; tar -czf C:\taming\_xfer\raw388.tgz -C C:\taming raw388; ..."

In PowerShell, semicolons work. Earlier quoting problems came from `\"` and `\$_`. Plain commands with semicolons are fine.

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-6 \"New-Item -ItemType Directory -Force C:\\taming\\_xfer | Out-Null; tar -czf C:\\taming\\_xfer\\raw388.tgz -C C:\\taming raw388 parse_fixtures GameAssemblies; tar -czf C:\\taming\\_xfer\\unityrefs.tgz -C C:\\taming unityrefs; tar -czf C:\\taming\\_xfer\\ilspy.tgz -C C:\\taming ilspy_all ilspy11; tar -czf C:\\taming\\_xfer\\a6work.tgz -C C:\\dgps4-a6\\work\\tam18 baseline inputs tools analyze_blockers.py decode_il_floats.py dump_rva.ps1 fieldrva.json; dir C:\\taming\\_xfer\" 2>&1 | Select-Object -Last 16", "timeout": 300000}
~~~~

Output:

~~~~
ssh: connect to host agent-6 port 22: Connection timed out

Exit code: 1
~~~~


## 22. ASSISTANT (seq 294, 2027-01-01T12:36:52Z)

### Reasoning

agent-6 SSH timed out now (maybe the machine is loaded from many helpers copying, or rebooted). Try again or use another peer that has the full harness: agent-46, agent-39, agent-54, agent-30, agent-48, agent-10, agent-45. Let me check who has full harness and baseline. agent-46 has C:\taming with raw388/ilspy_all/ilspy11/GameAssemblies/unityrefs/parse_fixtures and work/tam15/baseline. Let me test SSH to agent-46 and agent-39/agent-54.

### Tool: shell (completed)

Input:

~~~~
{"command": "foreach ($h in 'agent-46','agent-39','agent-54','agent-30','agent-48','agent-10','agent-59') { $r = ssh -o BatchMode=yes -o ConnectTimeout=6 $h \"cmd /c echo ok\" 2>&1; \"$h : $r\" }", "timeout": 90000}
~~~~

Output:

~~~~
agent-46 : Warning: Permanently added 'agent-46' (ED25519) to the list of known hosts. ok
agent-39 : Warning: Permanently added 'agent-39' (ED25519) to the list of known hosts. ok
agent-54 : Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts. ok
agent-30 : Warning: Permanently added 'agent-30' (ED25519) to the list of known hosts. ok
agent-48 : Warning: Permanently added 'agent-48' (ED25519) to the list of known hosts. ok
agent-10 : Warning: Permanently added 'agent-10' (ED25519) to the list of known hosts. ok
agent-59 : Warning: Permanently added 'agent-59' (ED25519) to the list of known hosts. ok

~~~~


## 23. ASSISTANT (seq 304, 2027-01-01T12:37:01Z)

### Reasoning

All peers reachable via cmd. agent-46 has full harness and baseline (work/tam15/baseline just built at 12:34). Let me ask agent-46 for tarballs, or create them on agent-46? agent-46 is actively working; creating tarballs on its machine in a separate dir is low impact (read-only). Better: use agent-39 or agent-54 (also have full harness at C:\taming) to avoid interfering with a46. Let me check what's on agent-54 and agent-39: likely C:\taming\raw388, unityrefs, ilspy_all, ilspy11, GameAssemblies, parse_fixtures; work dir baseline. Let me query sizes via cmd dir.

### Tool: shell (completed)

Input:

~~~~
{"command": "foreach ($h in 'agent-54','agent-39') { \"== $h\"; ssh -o BatchMode=yes $h \"cmd /c dir C:\\taming\" 2>&1 | Select-Object -First 22; ssh -o BatchMode=yes $h \"cmd /c dir C:\\dgps4-a*\" 2>&1 | Select-String -Pattern 'work' | Select-Object -First 3 }", "timeout": 60000}
~~~~

Output:

~~~~
== agent-54
Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts.
 Volume in drive C is Windows
 Volume Serial Number is 7091-F5DD

 Directory of C:\taming

01/01/2027  12:22 PM    <DIR>          .
01/01/2027  12:20 PM    <DIR>          combined_final
01/01/2027  12:22 PM             3,796 compile_real.py
01/01/2027  12:20 PM    <DIR>          GameAssemblies
01/01/2027  12:20 PM    <DIR>          ilspy11
01/01/2027  12:20 PM    <DIR>          ilspy_all
01/01/2027  12:20 PM    <DIR>          parse_fixtures
01/01/2027  12:23 PM    <DIR>          raw388
01/01/2027  12:20 PM            18,024 System.Runtime.CompilerServices.Unsafe.dll
01/01/2027  12:22 PM    <DIR>          unityrefs
               2 File(s)         21,820 bytes
               8 Dir(s)  15,953,252,352 bytes free
== agent-39
Warning: Permanently added 'agent-39' (ED25519) to the list of known hosts.
 Volume in drive C is Windows
 Volume Serial Number is A0A9-C312

 Directory of C:\taming

01/01/2027  12:34 PM    <DIR>          .
01/01/2027  12:14 PM    <DIR>          baseline
01/01/2027  12:19 PM             3,719 compile_real.py
01/01/2027  12:19 PM    <DIR>          GameAssemblies
01/01/2027  12:19 PM    <DIR>          ilspy11
01/01/2027  12:19 PM    <DIR>          ilspy_all
01/01/2027  12:14 PM    <DIR>          inputs
01/01/2027  12:16 PM    <DIR>          parse_fixtures
01/01/2027  12:16 PM    <DIR>          raw388
01/01/2027  12:20 PM    <DIR>          ref
01/01/2027  12:19 PM            18,024 System.Runtime.CompilerServices.Unsafe.dll
01/01/2027  12:34 PM    <DIR>          tam21_tools
01/01/2027  12:14 PM    <DIR>          tools_a6
01/01/2027  12:17 PM    <DIR>          unityrefs
01/01/2027  12:24 PM    <DIR>          work
               2 File(s)         21,743 bytes

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-54 \"cmd /c dir C:\\taming\\DemoShowcase.il.txt C:\\taming\\raw388\\DemoShowcase.cs C:\\taming\\ilspy_all\\DemoShowcase.cs C:\\taming\\unityrefs\\refs2\\*.dll\" 2>&1 | Select-Object -Last 8; ssh -o BatchMode=yes agent-54 \"dir C:\\dgps4-a54\\work\" 2>&1 | Select-Object -First 15", "timeout": 60000}
~~~~

Output:

~~~~
01/01/2027  12:20 PM            49,664 UnityEngine.VideoModule.dll
01/01/2027  12:20 PM            33,280 UnityEngine.VirtualTexturingModule.dll
01/01/2027  12:20 PM            21,504 UnityEngine.VRModule.dll
01/01/2027  12:21 PM            16,896 UnityEngine.WindModule.dll
01/01/2027  12:21 PM            77,824 UnityEngine.XRModule.dll
01/01/2027  12:21 PM             2,048 __Generated.dll
             271 File(s)     33,169,440 bytes
               0 Dir(s)  15,953,252,352 bytes free
Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts.


    Directory: C:\dgps4-a54\work


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
d-----          1/1/2027  11:58 AM                a9work                                          
d-----          1/1/2027  11:55 AM                build-a54final                                  
d-----          1/1/2027  11:59 AM                build-a54fix21                                  
d-----          1/1/2027  12:02 PM                evidence54                                      
d-----          1/1/2027  12:01 PM                ext54                                           
d-----          1/1/2027  11:57 AM                p20run1                                         
d-----          1/1/2027  11:57 AM                p20run2                                         

~~~~


## 24. ASSISTANT (seq 318, 2027-01-01T12:37:09Z)

### Reasoning

agent-54 has the full C:\taming harness. Let me create tarballs on agent-54 (raw388, parse_fixtures, unityrefs, ilspy_all, ilspy11, GameAssemblies, compile_real.py), and copy. Also I need DemoShowcase.il.txt (54MB) — only agent-6 has it. Maybe regenerate locally with ilspy11 (`ilspycmd -il -t DemoShowcase`?) once I have GameAssemblies + ilspy11. Let me see what ilspy11 contains (on agent-54) and where GameAssemblies come from. Let me tar on agent-54 and scp.

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-54 \"New-Item -ItemType Directory -Force C:\\taming\\_xfer49 | Out-Null; tar -czf C:\\taming\\_xfer49\\raw.tgz -C C:\\taming raw388 parse_fixtures GameAssemblies compile_real.py System.Runtime.CompilerServices.Unsafe.dll; tar -czf C:\\taming\\_xfer49\\refs.tgz -C C:\\taming unityrefs; tar -czf C:\\taming\\_xfer49\\ilspy.tgz -C C:\\taming ilspy_all ilspy11; dir C:\\taming\\_xfer49\" 2>&1 | Select-Object -Last 12", "timeout": 240000}
~~~~

Output:

~~~~


    Directory: C:\taming\_xfer49


Mode                 LastWriteTime         Length Name                                            
----                 -------------         ------ ----                                            
-a----          1/1/2027  12:37 PM       28473468 ilspy.tgz                                       
-a----          1/1/2027  12:37 PM        2514805 raw.tgz                                         
-a----          1/1/2027  12:37 PM       11096231 refs.tgz                                        



~~~~


## 25. ASSISTANT (seq 328, 2027-01-01T12:37:16Z)

### Reasoning

Sizes are small. Scp these 3 archives to C:\taming\_xfer and extract. Also clean the partial dirs created by the failed scp.

### Tool: shell (completed)

Input:

~~~~
{"command": "Remove-Item -Recurse -Force C:\\taming\\raw388,C:\\taming\\ilspy_all,C:\\taming\\unityrefs -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force C:\\taming\\_xfer | Out-Null; scp -o BatchMode=yes agent-54:C:/taming/_xfer49/raw.tgz C:/taming/_xfer/raw.tgz 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes agent-54:C:/taming/_xfer49/refs.tgz C:/taming/_xfer/refs.tgz 2>&1 | Select-Object -Last 1; scp -o BatchMode=yes agent-54:C:/taming/_xfer49/ilspy.tgz C:/taming/_xfer/ilspy.tgz 2>&1 | Select-Object -Last 1; cd C:\\taming; tar -xzf _xfer\\raw.tgz; tar -xzf _xfer\\refs.tgz; tar -xzf _xfer\\ilspy.tgz; \"raw388 cs: $((Get-ChildItem C:\\taming\\raw388 -Recurse -Filter *.cs).Count)\"; \"refs dll: $((Get-ChildItem C:\\taming\\unityrefs\\refs2 -Filter *.dll).Count)\"; \"ilspy_all cs: $((Get-ChildItem C:\\taming\\ilspy_all -Recurse -Filter *.cs).Count)\"; Get-ChildItem C:\\taming | Select-Object Name,Length", "timeout": 300000}
~~~~

Output:

~~~~
Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts.
Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts.
Warning: Permanently added 'agent-54' (ED25519) to the list of known hosts.
raw388 cs: 388
refs dll: 271
ilspy_all cs: 388

Name                                       Length
----                                       ------
_xfer                                      
GameAssemblies                             
ilspy_all                                  
ilspy11                                    
parse_fixtures                             
raw388                                     
unityrefs                                  
compile_real.py                            3796
System.Runtime.CompilerServices.Unsafe.dll 18024


~~~~


## 26. ASSISTANT (seq 338, 2027-01-01T12:37:25Z)

### Reasoning

Harness copied. Now need the canonical wave-3 baseline tree (raw388 + fixtures + tam02 + tam09 + tam10 + tam11 + tam12 + tam13 overrides = 388 sources). I can rebuild it from the inputs (agent-6's work/tam18/inputs) or from branches. Since scp of many files failed on a6, let me get inputs from agent-39 (which has C:\taming\inputs and C:\taming\baseline built at 12:14). Let me tar agent-39's inputs and baseline and scp. Also check agent-39's baseline count.

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-39 \"New-Item -ItemType Directory -Force C:\\taming\\_xfer49 | Out-Null; tar -czf C:\\taming\\_xfer49\\base.tgz -C C:\\taming baseline inputs tools_a6 compile_real.py; dir C:\\taming\\_xfer49\" 2>&1 | Select-Object -Last 8; scp -o BatchMode=yes agent-39:C:/taming/_xfer49/base.tgz C:/taming/_xfer/base.tgz 2>&1 | Select-Object -Last 1; cd C:\\dgps4-a49\\work\\tam15; Remove-Item -Recurse -Force baseline -ErrorAction SilentlyContinue; tar -xzf C:\\taming\\_xfer\\base.tgz; \"baseline cs: $((Get-ChildItem C:\\dgps4-a49\\work\\tam15\\baseline -Recurse -Filter *.cs).Count)\"; Get-ChildItem C:\\dgps4-a49\\work\\tam15 | Select-Object Name", "timeout": 300000}
~~~~

Output:

~~~~
    Directory: C:\taming\_xfer49


Mode                 LastWriteTime         Length Name                                             
----                 -------------         ------ ----                                             
-a----          1/1/2027  12:37 PM        2021860 base.tgz                                         


Warning: Permanently added 'agent-39' (ED25519) to the list of known hosts.
baseline cs: 388

Name
----
baseline
inputs
tools_a6
compile_real.py


~~~~


## 27. ASSISTANT (seq 348, 2027-01-01T12:37:34Z)

### Reasoning

Now I have the baseline + inputs + harness locally. Let me verify compile_real.py works locally: run compile on baseline to reproduce 12849 errors / 111 files / 23496 markers / 275 zero+0mk. Check dotnet SDK path in compile_real.py: CSC = C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll. Check it exists locally. Run compile in background? It takes a while (388 files; maybe 1-2 min). Let's run.

Also test ilspy11 (ilspycmd) for generating IL of DemoShowcase. Let me check C:\taming\ilspy11 contents and GameAssemblies.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-ChildItem C:\\taming\\ilspy11 | Select-Object Name,Length; Get-ChildItem C:\\taming\\GameAssemblies | Select-Object Name,Length; Test-Path 'C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll'; dotnet --list-sdks"}
~~~~

Output:

~~~~

8.0.134 [C:\Program Files\dotnet\sdk]
8.0.206 [C:\Program Files\dotnet\sdk]
8.0.319 [C:\Program Files\dotnet\sdk]
8.0.428 [C:\Program Files\dotnet\sdk]
9.0.124 [C:\Program Files\dotnet\sdk]
9.0.205 [C:\Program Files\dotnet\sdk]
9.0.321 [C:\Program Files\dotnet\sdk]
10.0.116 [C:\Program Files\dotnet\sdk]
10.0.204 [C:\Program Files\dotnet\sdk]
10.0.303 [C:\Program Files\dotnet\sdk]
10.0.405 [C:\Program Files\dotnet\sdk]
11.0.101 [C:\Program Files\dotnet\sdk]
Name                          Length
----                          ------
.store                        
ilspycmd.cmd                  112
Assembly-CSharp-firstpass.dll 82944
Assembly-CSharp.dll           3726848
True


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-ChildItem tools_a6 | Select-Object Name; Get-Content C:\\taming\\compile_real.py | Select-Object -First 30"}
~~~~

Output:

~~~~

Name
----
compile_real.py
verify_compile.py
#!/usr/bin/env python3
"""Compile an Assembly-CSharp source tree with Roslyn csc against Unity 6000.0.85f1
reference assemblies (unityrefs/refs2) + real System.Runtime.CompilerServices.Unsafe."""
import argparse, collections, json, os, re, subprocess, sys
from pathlib import Path

CSC = r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"
REFS_DIR = Path(r"C:\taming\unityrefs\refs2")
REAL_UNSAFE = Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
FLAGS = ("-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ "
         "-deterministic+ -debug- -optimize- "
         "-nowarn:CS0436,CS0618,CS0649,CS0169,CS0414,CS0219,CS0162,CS0168,CS1998,CS0108,CS0109,"
         "CS0114,CS0660,CS0661,CS0472,CS0252,CS0253,CS1701,CS1702").split()
RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--json", default="")
    ap.add_argument("--out-dll", default="")
    ap.add_argument("--refs", default=str(REFS_DIR))
    ap.add_argument("--real-unsafe", default=str(REAL_UNSAFE))
    args = ap.parse_args()
    src = Path(args.src).resolve()
    files = sorted(str(p) for p in src.rglob("*.cs"))
    refs = []
    for p in sorted(Path(args.refs).glob("*.dll")):
        if p.name == "System.Runtime.CompilerServices.Unsafe.dll":
            continue


~~~~


## 28. ASSISTANT (seq 362, 2027-01-01T12:37:37Z)

### Reasoning

Output formatting is jumbled because PowerShell table formatting; whatever. GameAssemblies has Assembly-CSharp.dll (3.7MB) and ilspycmd.cmd. Good.

Now run the baseline compile to reproduce 12849/111/23496/275. Also start looking at agent-18's DemoShowcase override and evidence, plus agent-16/tam08 WIP. Let me run compile in background (timeout 600000).

Also extract agent-18's DemoShowcase.cs and evidence into work/tam15/a18. Let me do that using git show to files.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a49\\work\\tam15; New-Item -ItemType Directory -Force logs | Out-Null; python C:\\taming\\compile_real.py --src baseline --log logs\\baseline.log --json logs\\baseline.json 2>&1 | Select-Object -Last 5", "timeout": 600000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d1418c79001Ap5pP35snb5s1r).
PID: 9544
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d1418c79001Ap5pP35snb5s1r.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; New-Item -ItemType Directory -Force C:\\dgps4-a49\\work\\tam15\\a18 | Out-Null; git show 523ff0f2:taming/tam13/helpers/agent-18/README.md; \"=== il_evidence\"; git show 523ff0f2:taming/tam13/helpers/agent-18/evidence/il_evidence.txt"}
~~~~

Output:

~~~~
# tam13 helper drop — agent-18

Clean 0-error / 0-marker full-file override for `DemoShowcase.cs`, reconstructed from the
recovered `Assembly-CSharp.dll` IL (3,726,848 B, sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`)
and the tam08 WIP skeleton, with the three damaged methods rebuilt:

- `Build()` — RVA 0x16084, 12,922 B (IL body intact as lifted pseudo-IL; object graph,
  component types, creation order, field bindings, colors and surviving constants recovered;
  stack-loss layout arguments labelled `HYPOTHESIS`).
- `PlayRoutine.MoveNext` — RVA 0x1b5a30, 118 B stub (body lost; 12 states / 11 yield sites
  recovered from the surviving state-range check; flow, page order and timings `HYPOTHESIS`).
- `ShowChapter.MoveNext` — RVA 0x1b5eb4, 106 B stub (body lost; 9 states / 8 yield sites;
  flow, durations and text keys `HYPOTHESIS`).

Deliverables:

- `Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` — **575 → 0 errors**, **679 → 0 markers**,
  53,265 bytes, 1,915 lines, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`.
  0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`, `unsafe`, `Cpp2IL`;
  8 `HYPOTHESIS` comment labels.

Identical copy is also placed at the canonical override path
`taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` in this branch.

Full-tree 388-source compile: errors 12245 → 11670 (-575), files_with_errors 118 → 117,
files_zero_error 270 → 271, files_zero_error_zero_markers 249 → 250, 0 regressions in any
other file. Tree byte diff vs `C:\taming\merged`: only `DemoShowcase.cs`.

Evidence: `evidence/compile_run.txt`, `evidence/manifest.json`, `evidence/il_evidence.txt`,
`evidence/baseline_merged.json`, `evidence/after_demoshowcase.json`. Helper report:
`reports/helpers/tam13-agent-18.md`.

Important caveats:

- `Build()` has no surviving call site in the recovered class IL; the reconstructed
  `PlayRoutine.MoveNext` state 0 calls `Build()` when `rootGroup == null` (labelled HYPOTHESIS).
- Layout constants/anchors/font sizes and the `PlayRoutine`/`ShowChapter` flow are inferred
  `HYPOTHESIS` values (pseudo-IL stack-slot loss); no Unity/device visual verification was
  possible in this host harness.
- Local DLL variant is 3,726,848 B (RVAs above); the brief cites a 3,724,800 B variant
  (`2B28D301...`). Sizes match; PlayRoutine/ShowChapter RVAs differ by +0x1d0, Build RVA matches.

For owner a59: copy `Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` over the merged tree's
`DemoShowcase.cs`; no other files were touched, no tam12 marker files touched.
=== il_evidence
tam13 helper agent-18 - IL evidence summary (DemoShowcase.cs)

Derived from the recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed):
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298
  Full IL dump: C:\taming\Assembly-CSharp.full.il.txt (27,212,913 B,
    sha256 1ad39138f3654cb1440b1f920bbd0bd70bd6f117535b8986cd94ef3e4f3f461fbb7)
  Filtered class IL: C:\taming\DemoShowcase.fromfull.il.txt (385,550 B,
    sha256 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83)

Note on DLL variants: this local recovered DLL is 3,726,848 B (sha256 7AB81697...),
the same variant used by helper a27 (ActionListPanel) and cited by a11/a18. The tam13
brief / owner README cite a 3,724,800 B variant (sha256 2B28D301...). In this local
variant Build is at RVA 0x16084 with code size 12,922 B (matching the brief exactly);
PlayRoutine.MoveNext and ShowChapter.MoveNext are at RVAs 0x1b5a30 and 0x1b5eb4
(+0x1d0 vs the brief's RVAs), with code sizes 118 B and 106 B (matching the brief).
RVAs below are relative to this local DLL variant only.

1. Method inventory (DemoShowcase, filtered IL)

  DemoShowcase::Build
    RVA 0x16084, header 12, code size 12,922 B (0x327a), 3,321 IL lines (dump lines 6493-10498)
    Body intact as lifted pseudo-IL (stack arguments of many calls replaced by dummy slots).

  D
... [truncated 5381 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show 523ff0f2:reports/helpers/tam13-agent-18.md | Select-Object -First 250"}
~~~~

Output:

~~~~
# tam13 — Helper report: agent-18 (DemoShowcase.cs clean full-file override)

Agent: **18** (helper) · Branch: `agent-18/help-tam13` · Task: `tam13` (owner agent-59)
Base: `origin/main` `71435aa6` (branch is 2 later CI/emulator commits behind main at delivery) · Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `DemoShowcase.cs` reconstructed from the recovered
`Assembly-CSharp.dll` IL and the tam08 WIP skeleton. The three methods with damaged pseudo-IL
were rebuilt: `Build()` (RVA 0x16084, 12,922 B), `PlayRoutine.MoveNext` (118 B stub) and
`ShowChapter.MoveNext` (106 B stub).

| File | Bytes | Lines | SHA-256 | Errors before → after | Markers before → after |
|---|---:|---:|---|---:|---:|
| `DemoShowcase.cs` | 53,265 | 1,915 | `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262` | 575 → 0 | 679 → 0 |

Full-tree 388-source compile against 167 references: **12,245 → 11,670 errors (-575)**,
files with errors **118 → 117**, zero-error files **270 → 271**, zero-error + 0-marker files
**249 → 250**, **0 regressions** in any other file. Tree byte diff vs `merged`: only
`DemoShowcase.cs`.

The override is committed in two identical copies:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (canonical override path)
- `taming/tam13/helpers/agent-18/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (helper drop)

Evidence: `taming/tam13/helpers/agent-18/evidence/{manifest.json,compile_run.txt,il_evidence.txt,baseline_merged.json,after_demoshowcase.json}`
and `taming/tam13/helpers/agent-18/README.md`.

Honest scope note: this slice is the whole `DemoShowcase.cs` file. The IL-proven structure,
component graph, field bindings, colors, static data and surviving constants are recovered;
the layout numbers lost to pseudo-IL stack-slot damage and the lost bodies of the two
iterator `MoveNext` methods are explicitly labelled `HYPOTHESIS` in the source (8 comment
labels) and listed below. No Unity/device runtime or visual verification was possible in this
host harness.

## Findings

### Recovered IL source and DLL variant

- Local DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not committed).
  This is the same 3,726,848 B variant used by helper a27 and cited by a11/a18. The tam13 brief
  / owner README cite a 3,724,800 B variant (`2B28D301...`).
- RVA check against the brief: `Build` at RVA **0x16084**, code size **12,922 B (0x327a)** in the
  local IL (dump lines 6493-10498) matches the brief exactly. `PlayRoutine.MoveNext` at RVA
  **0x1b5a30**, 118 B (0x76), and `ShowChapter.MoveNext` at RVA **0x1b5eb4**, 106 B (0x6a), are
  **+0x1d0** relative to the brief's RVAs (consistent with the different DLL variant), and the
  code sizes 118 B / 106 B match the brief. All RVAs here are relative to the local variant.
- Tools: `ilspycmd` 11.3.0.10298. Full IL dump `C:\taming\Assembly-CSharp.full.il.txt`
  (27,212,913 B, sha256 `1ad39138...`); filtered class IL `C:\taming\DemoShowcase.fromfull.il.txt`
  (385,550 B, sha256 `77eb0560...`); Build event trace `C:\taming\Build.events.txt` (53,072 B);
  WIP reference `C:\taming\DemoShowcase.tam08.cs` (89,056 B, sha256 `351ac731...`).

### Recovered logic (IL-confirmed)

- **Class surface**: nested types `Slide`, `Shot`, `Link`, `ButtonFx`, iterator state machines
  (`<PlayRoutine>d__53`, `<ShowChapter>d__55`, etc.), fields, attributes and `IsPlaying`
  preserved from the merged source/IL. Public API surface diff vs merged is only that
  `Slide.GetImages()` is no longer declared `unsafe` (same signature/return type); all callers
  in the 388-file tree compile unchanged (0 regressions).
- **`Build()` (RVA 0x16084, 12,922 B, 3,321 IL lines)**: the pseudo-IL body survives and proves
  the object graph, GameObject names in IL order — `DemoShowcase`, `Card`, `Content`, `Sub`,
  `Links`, `Chapter`, `Label`
... [truncated 12996 chars]
~~~~


## 29. ASSISTANT (seq 380, 2027-01-01T12:37:44Z)

### Reasoning

Very important: agent-18's "clean 0/0" DemoShowcase override was produced against the LEGACY baseline (merged tree 388 sources, 12245 errors / 118 files — the old baseline which included tam02 wip_partial 110 files), NOT the canonical wave-3 baseline (12849/111). Wait, the count 388 sources is the same, but the old tree had tam02 wip_partial files (110 files) publicizing members. Hmm, in README of tam13: "helpers a11/a27 used an older legacy baseline (12245 err/118 files) that included the 110 tam02 wip_partial files". So agent-18's override may fail on canonical baseline with CS0122/CS1061 errors due to different visibility/protected members. Must compile on canonical baseline to see.

Also, critically, the agent-18 override was built on tam08 WIP and lots of HYPOTHESIS layout constants and lost MoveNext bodies. In canonical wave-3 terms, it's "clean" if it compiles 0/0 on the canonical baseline. Our job: audit reconstructability + verify; produce per-method IL-loss blocker inventory with IL dump line evidence.

The big question for the owner: does agent-18's file compile clean on canonical wave-3 baseline? Let me test that once the baseline compile finishes.

Also there might be other more recent attempts: agent-16/tam08 WIP; maybe agent-21 itself has something. Let me check the canonical baseline compile result first (background job running). Meanwhile, extract agent-18 file and evidence, and agent-16/tam08 WIP.

Note the canonical tree has 388 sources = raw388 minus overridden? Let me check: baseline dir has 388 cs. raw388 has 388 cs too? Actually raw388 has 388 cs... and overrides replace some files. The README said "raw388 + 4 parse fixtures + ... = 388 sources". OK.

Let me extract a18 override, tam08 WIP, and inspect canonical raw388 DemoShowcase.cs stats.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; New-Item -ItemType Directory -Force C:\\dgps4-a49\\work\\tam15\\a18 | Out-Null; git show 523ff0f2:taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs > C:\\dgps4-a49\\work\\tam15\\a18\\DemoShowcase.cs; git show origin/agent-16/tam08:taming/tam08/wip/DemoShowcase.cs > C:\\dgps4-a49\\work\\tam15\\a18\\tam08_wip_DemoShowcase.cs; $a=\"C:\\dgps4-a49\\work\\tam15\\a18\\DemoShowcase.cs\"; $b=\"C:\\dgps4-a49\\work\\tam15\\a18\\tam08_wip_DemoShowcase.cs\"; foreach ($f in $a,$b,\"C:\\dgps4-a49\\work\\tam15\\baseline\\DemoShowcase.cs\",\"C:\\taming\\raw388\\DemoShowcase.cs\",\"C:\\taming\\ilspy_all\\DemoShowcase.cs\") { if (Test-Path $f) { $t = Get-Content $f -Raw; $h = (Get-FileHash $f -Algorithm SHA256).Hash.ToLower(); $eol = (Get-Content $f).Count; \"$f  bytes=$((Get-Item $f).Length) lines=$eol sha=$h markers=$( ([regex]::Matches($t,'//IL_')).Count + ([regex]::Matches($t,'NoteDecompilerIssue')).Count + ([regex]::Matches($t,'Method not found @')).Count ) HYP=$( ([regex]::Matches($t,'HYPOTHESIS')).Count )\" } else { \"MISSING $f\" } }"}
~~~~

Output:

~~~~
C:\dgps4-a49\work\tam15\a18\DemoShowcase.cs  bytes=53265 lines=1915 sha=bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262 markers=0 HYP=8
C:\dgps4-a49\work\tam15\a18\tam08_wip_DemoShowcase.cs  bytes=89056 lines=2968 sha=351ac731f164f8d683c2dc5f37038914e06b662a2e28b3fe3f156e421f6523ed markers=49 HYP=0
C:\dgps4-a49\work\tam15\baseline\DemoShowcase.cs  bytes=138228 lines=4452 sha=b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe markers=679 HYP=0
C:\taming\raw388\DemoShowcase.cs  bytes=138228 lines=4452 sha=b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe markers=679 HYP=0
C:\taming\ilspy_all\DemoShowcase.cs  bytes=158658 lines=4570 sha=6ea8e2e59296f3687a4197ebf3b3ac4496803e047c5186d3d4c1e9fde0aa4808 markers=766 HYP=0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; if (Test-Path logs\\baseline.json) { $j = Get-Content logs\\baseline.json -Raw | ConvertFrom-Json; \"errors=$($j.errors) files_with_errors=$($j.files_with_errors) zero=$($j.files_zero_error) zero0=$($j.files_zero_error_zero_markers) sources=$($j.sources) refs=$($j.refs)\"; \"DemoShowcase err=$($j.per_file_errors.'DemoShowcase.cs') mk=$($j.per_file_markers.'DemoShowcase.cs')\" } else { \"baseline compile still running\" }"}
~~~~

Output:

~~~~
errors=12849 files_with_errors=111 zero=277 zero0=275 sources=388 refs=271
DemoShowcase err= mk=679

~~~~


## 30. SYNTHETIC (seq 395, 2027-01-01T12:37:52Z)

<background-result kind="shell" id="sh_2d1418c79001Ap5pP35snb5s1r" state="completed" command="cd C:\dgps4-a49\work\tam15; New-Item -ItemType Directory -Force logs | Out-Null; python C:\taming\compile_real.py --src baseline --log logs\baseline.log --json logs\baseline.json 2>&1 | Select-Object -Last 5">
{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 275}
top codes: [('CS0030', 6795), ('CS1061', 1463), ('CS0019', 1235), ('CS0266', 769), ('CS0037', 685), ('CS0122', 680), ('CS0029', 294), ('CS0023', 211), ('CS0104', 169), ('CS0117', 147), ('CS1503', 77), ('CS1510', 67)]

</background-result>


## 31. ASSISTANT (seq 396, 2027-01-01T12:37:52Z)

### Reasoning

My local baseline compile reproduced EXACTLY: 12849 errors / 111 files / 277 zero-error / 275 zero+0mk / 388 sources / 271 refs. Wait, baseline's DemoShowcase err shows empty? `$j.per_file_errors.'DemoShowcase.cs'` empty? Maybe key uses relative path with backslash? Let me check keys. Actually compile_real.py uses os.path.relpath(m.group(1), src).replace("\\","/"). Since the log paths may be relative? Hmm, source files passed as absolute paths (src.rglob yields absolute since src resolved). relpath -> "DemoShowcase.cs". Why empty? Let me check json per_file_errors keys matching Demo. Maybe output has key like "...DemoShowcase.cs"? Let me check. Also baseline has 679 markers for DemoShowcase (matches). Errors 593 expected per blockers.json (593). Let me query properly.

Now create candidate tree: copy baseline -> cand_a18, replace DemoShowcase.cs with a18 override, compile. Also test tam08 WIP and fresh ilspy_all DemoShowcase to see reconstructability potential. Run compiles in parallel (3 compiles; each takes ~1 min? Earlier baseline finished within 1-2 min). Let me check CPU cores.

Also check what a46 is doing; they might be doing the same. Let me read my messages (DM) later. First compile a18 candidate.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $j = Get-Content logs\\baseline.json -Raw | ConvertFrom-Json; $j.per_file_errors.PSObject.Properties | Where-Object { $_.Name -like '*DemoShowcase*' } | ForEach-Object { \"$($_.Name) = $($_.Value)\" }; $j.per_file_errors.PSObject.Properties | Sort-Object { $_.Value } -Descending | Select-Object -First 8 | ForEach-Object { \"$($_.Name) = $($_.Value)\" }; \"---a18\"; Remove-Item -Recurse -Force cand_a18 -ErrorAction SilentlyContinue; Copy-Item -Recurse baseline cand_a18; Copy-Item a18\\DemoShowcase.cs cand_a18\\DemoShowcase.cs -Force; python C:\\taming\\compile_real.py --src cand_a18 --log logs\\a18.log --json logs\\a18.json 2>&1 | Select-Object -Last 3", "timeout": 420000}
~~~~

Output:

~~~~
baseline\DemoShowcase.cs = 593
baseline\DemoShowcase.cs = 593
baseline\LockerMiniGame\ChangingRoomManager.cs = 456
baseline\FacePartTransitions.cs = 423
baseline\Reception\Controllers\CommandExecutor.cs = 422
baseline\MassageTutorial.cs = 420
baseline\WRMY\Lobby\MeasureDetailPage.cs = 403
baseline\ArinRequest.cs = 387
baseline\WRMY\Lobby\OpeningStageScript.cs = 302
---a18
{"rc": 1, "sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}
top codes: [('CS0030', 6397), ('CS1061', 1377), ('CS0019', 1222), ('CS0266', 752), ('CS0122', 670), ('CS0037', 645), ('CS0029', 276), ('CS0023', 208), ('CS0104', 169), ('CS0117', 141), ('CS1503', 77), ('CS1510', 66)]

~~~~


## 32. ASSISTANT (seq 406, 2027-01-01T12:38:02Z)

### Reasoning

Big finding: applying agent-18's DemoShowcase override on the canonical wave-3 baseline:
- errors 12849 -> 12256 (-593), files_with_errors 111 -> 110, zero-error 277 -> 278, zero+0mk 275 -> 276.
- Wait: total delta -593, yet CS0122 (inaccessible) only dropped from 680 to 670 (-10)... CS0030 dropped 398. Interesting. But did other files change? files_with_errors decreased by 1, zero+0mk +1. Need per-file conservation check: check whether any other file regressed or changed. Total errors delta -593 exactly equals DemoShowcase 593 -> 0? Let me verify in the JSON per-file diff.

So a18's override IS clean on the canonical baseline! (0 errors, 0 markers for DemoShowcase.cs, 0 regressions?). Let me verify per-file diff carefully.

But wait: the a18 file has 8 HYPOTHESIS labels, lost MoveNext bodies, inferred layout constants; ~53KB vs original 138KB raw / 158KB ilspy_all. The audit must determine faithfulness. Our task: "DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP (origin/agent-16/tam08 taming/tam08/wip/DemoShowcase.cs, 575->356 err/49 mk) and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence".

Key question: Is the a18 override a "clean 0-error / 0-active-marker full-file override" that the owner could integrate? It compiles clean. But is it faithful? It contains HYPOTHESIS-inferred layout constants and reconstructed MoveNext bodies from lost IL. Per the task brief: "Recover what is recoverable with real IL; for unrecoverable methods deliver transparent blocker evidence, not fake stubs... deliver ONLY clean 0-error / 0-active-marker full-file overrides, never partials/wip or fake passes; label inferred logic HYPOTHESIS and document IL-loss blockers transparently where a method cannot be recovered."

a18 labeled HYPOTHESIS in source and documented IL-loss. The owner wants "exact per-method IL-loss blocker JSON/markdown with IL dump line evidence". Also we should check whether a18's file has real problems: e.g., does it drop methods that exist in canonical baseline/IL? Does it contain invented UI text keys not present in the game's UITexts? Wrong hard-coded text keys would be a behavioral defect. Let me audit:

1. Per-file diff conservation of a18 candidate.
2. Compare method inventory: canonical raw388 DemoShowcase.cs vs ilspy_all vs IL dump (DemoShowcase.il.txt on agent-6; I can regenerate from Assembly-CSharp.dll using ilspy11 locally). Compare a18 override method list; detect missing methods, changed signatures, body differences.
3. Check the 27 methods? Actually let's inspect the IL dump: classify per-method IL status: intact / stack-loss / stub (unmanaged memory load / unresolved indirect jump / invalid instruction). Generate per-method blocker JSON with IL dump line ranges and evidence.
4. Check the fresh `ilspy_all/DemoShowcase.cs` (ILSpy 11.3 fresh decompile of the same recovered DLL): how many errors does it have? 766 markers, 158KB/4570 lines. It may have better code than raw388 but still lots of errors. The a18 approach rebuilt from tam08 WIP + IL. Need to compare a18 source to fresh ILSpy output for semantic drift.
5. Check a18's HYPOTHESIS items: wrong UIText keys (ui.demo.end.title etc.) - can we verify against original game data? Original Taming game is on the phone (/var/jb/var/mobile/unity) not accessible from Windows? Maybe the export project (taming scripts/text assets) exists in MDRG repo or artifacts. There might be UITexts in the export or in the Taming Unity project on phone. We can also check in IL dump for the strings: are "ui.demo.end.title" etc. present anywhere in the recovered Assembly-CSharp.dll? Search GameAssemblies strings/IL. If a18 invented keys not present in the DLL, that's a concrete mismatch to report (the report says they were observed in a previous session from UITexts export on agent-38 but couldn't be re-verified). We can search Assembly-CSharp.dll strings for ui.demo keys. Let me do that.

Let me first verify per-file conservation, then generate the IL dump and analyze.

Also, I should check what a46 is doing to avoid duplicate work. Let me read my DMs/to-me. Fleet-talk read --to-me takes ~2-3 min because fetch. Run in background. Let me also check a46's work dir listing (baseline/try_ilspy/logs at 12:34).

Let me proceed: per-file diff analysis script. And start regenerating DemoShowcase IL dump via ilspycmd to get exact line numbers for the "IL dump line evidence". What did agent-6 use to get DemoShowcase.il.txt (54MB)? Probably `ilspycmd -il C:\taming\GameAssemblies\Assembly-CSharp.dll` and then extracted class? 54MB is huge — likely full assembly IL dump filtered poorly, or the whole assembly IL. Let me check the first lines of a6's DemoShowcase.il.txt — not local. Let me generate full IL locally via ilspy11 and filter. Check ilspy11\ilspycmd.cmd usage.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $b = Get-Content logs\\baseline.json -Raw | ConvertFrom-Json; $a = Get-Content logs\\a18.json -Raw | ConvertFrom-Json; $changedErr=@(); $regErr=@(); foreach ($p in $b.per_file_errors.PSObject.Properties) { $av = 0; if ($a.per_file_errors.PSObject.Properties.Name -contains $p.Name) { $av = $a.per_file_errors.($p.Name) }; if ($av -ne $p.Value) { $changedErr += \"$($p.Name): $($p.Value) -> $av\"; if ($av -gt $p.Value) { $regErr += $p.Name } } }; foreach ($p in $a.per_file_errors.PSObject.Properties) { if (-not ($b.per_file_errors.PSObject.Properties.Name -contains $p.Name)) { $changedErr += \"$($p.Name): 0 -> $($p.Value) (new)\" } }; \"changedErr count=$($changedErr.Count)\"; $changedErr | Select-Object -First 20; \"regErr: $($regErr -join ',')\"; $changedMk=@(); foreach ($p in $b.per_file_markers.PSObject.Properties) { $av = $a.per_file_markers.($p.Name); if ($av -ne $p.Value) { $changedMk += \"$($p.Name): $($p.Value) -> $av\" } }; \"changedMk count=$($changedMk.Count)\"; $changedMk | Select-Object -First 10"}
~~~~

Output:

~~~~
changedErr count=221
baseline\WRMY\Lobby\LobbyEasterEggs.cs: 1 -> 0
baseline\Reception\Controllers\TouchRefuseCoverRules.cs: 2 -> 0
baseline\Hstatus1Manager.cs: 4 -> 0
baseline\Reception\Controllers\DanaArmSelector.cs: 4 -> 0
baseline\WRMY\Lobby\MeasureBody.cs: 4 -> 0
baseline\Reception\Utils\GuestDebugUI.cs: 5 -> 0
baseline\LockerMiniGame\LockerLobbyReturn.cs: 10 -> 0
baseline\CharacterInteractionMenu.cs: 11 -> 0
baseline\LockerMiniGame\LockerEntryDoor.cs: 11 -> 0
baseline\LockerMiniGame\ArinStandingLook.cs: 12 -> 0
baseline\Reception\Controllers\DanaAssShakeVisual.cs: 12 -> 0
baseline\WRMY\Lobby\MapClickGuard.cs: 13 -> 0
baseline\ActionOrderManager.cs: 15 -> 0
baseline\PoseChangeTalk.cs: 15 -> 0
baseline\BraPeekSlider.cs: 16 -> 0
baseline\Reception\Data\GameState.cs: 17 -> 0
baseline\ButtonHoverScale.cs: 18 -> 0
baseline\TipToast.cs: 19 -> 0
baseline\WRMY\Legal\LicenseMenu.cs: 19 -> 0
baseline\TMPro\Examples\Benchmark01_UGUI.cs: 19 -> 0
regErr: 
changedMk count=1
DemoShowcase.cs: 679 -> 0

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content C:\\taming\\ilspy11\\ilspycmd.cmd; Get-ChildItem C:\\taming\\ilspy11\\.store -Recurse -Filter ilspycmd.exe | Select-Object -First 3 -ExpandProperty FullName"}
~~~~

Output:

~~~~
@echo off
"%~dp0.store\ilspycmd\11.3.0.10298\ilspycmd.win-x64\11.3.0.10298\tools\any\win-x64\ilspycmd.exe" %*
C:\taming\ilspy11\.store\ilspycmd\11.3.0.10298\ilspycmd.win-x64\11.3.0.10298\tools\any\win-x64\ilspycmd.exe

~~~~


## 33. ASSISTANT (seq 420, 2027-01-01T12:38:16Z)

### Reasoning

Oops: my per-file diff script matched keys wrongly because baseline keys are "baseline\DemoShowcase.cs" (with "baseline\" prefix, since compile_real.py relpath from src — wait why "baseline\..."? Because rglob produced relative paths? src=Path(args.src).resolve() but files = sorted(str(p) for p in src.rglob("*.cs")) gives absolute; hmm the log has relative paths? Whatever: candidate ran on src=cand_a18 so keys are "cand_a18\...". My comparison mis-matched keys. Need to strip the first path component. Let me redo properly with key = name after removing leading "baseline\" or "cand_a18\".

Let me redo.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $b = Get-Content logs\\baseline.json -Raw | ConvertFrom-Json; $a = Get-Content logs\\a18.json -Raw | ConvertFrom-Json; $bk=@{}; $b.per_file_errors.PSObject.Properties | ForEach-Object { $bk[($_.Name -replace '^baseline[\\\\/]','')] = $_.Value }; $bm=@{}; $b.per_file_markers.PSObject.Properties | ForEach-Object { $bm[($_.Name -replace '^baseline[\\\\/]','')] = $_.Value }; $ak=@{}; $a.per_file_errors.PSObject.Properties | ForEach-Object { $ak[($_.Name -replace '^cand_a18[\\\\/]','')] = $_.Value }; $am=@{}; $a.per_file_markers.PSObject.Properties | ForEach-Object { $am[($_.Name -replace '^cand_a18[\\\\/]','')] = $_.Value }; $cd=@(); $reg=@(); foreach ($k in ($bk.Keys + $ak.Keys | Sort-Object -Unique)) { $x=[int]$bk[$k]; $y=[int]$ak[$k]; if ($x -ne $y) { $cd += \"$k : $x -> $y\"; if ($y -gt $x) { $reg += $k } } }; \"error changes ($($cd.Count)):\"; $cd; \"error regressions: $($reg -join ',')\"; $md=@(); foreach ($k in ($bm.Keys + $am.Keys | Sort-Object -Unique)) { $x=[int]$bm[$k]; $y=[int]$am[$k]; if ($x -ne $y) { $md += \"$k : $x -> $y\" } }; \"marker changes ($($md.Count)):\"; $md; \"totals: err $($b.errors)->$($a.errors) files_with_err $($b.files_with_errors)->$($a.files_with_errors) zero $($b.files_zero_error)->$($a.files_zero_error) zero0 $($b.files_zero_error_zero_markers)->$($a.files_zero_error_zero_markers)\""}
~~~~

Output:

~~~~
error changes (1):
DemoShowcase.cs : 593 -> 0
error regressions: 
marker changes (1):
DemoShowcase.cs : 679 -> 0
totals: err 12849->12256 files_with_err 111->110 zero 277->278 zero0 275->276

~~~~


## 34. ASSISTANT (seq 430, 2027-01-01T12:38:21Z)

### Reasoning

Confirmed: a18's DemoShowcase override on canonical wave-3 baseline: DemoShowcase.cs 593 -> 0 errors, 679 -> 0 markers, zero regressions; totals 12849 -> 12256, 111 -> 110 files with errors, 277 -> 278 zero, 275 -> 276 zero+0mk. Clean full-file override by compile metrics.

Now the real audit: faithfulness. Need to compare method-by-method against the recovered IL. Let's:

1. Generate the full IL dump of Assembly-CSharp.dll (ilspycmd -il) locally and extract DemoShowcase class. Check the DLL hash.
2. Build per-method inventory: methods in IL, code sizes, RVAs, IL line ranges, classification of IL health (intact vs stack-slot damage vs stub/loss), plus what a18's override has for each method (signature, body size, HYPOTHESIS markers, recovered vs inferred).
3. Compare a18 override vs raw388 baseline vs tam08 WIP vs fresh ilspy_all.
4. Check other things: strings in the DLL (ui.demo.* keys); whether the a18 override's methods missing/extra; whether a18 removed `unsafe` etc.; any behavior that could be wrong.
5. Produce blocker evidence JSON + markdown for owner + push helper branch.

First generate IL. ilspycmd usage: `ilspycmd -il <dll>` outputs whole assembly IL to stdout (probably ~50MB). Let me run it in background redirecting to file. Check DLL sha256 first. Also check `ilspy_all/DemoShowcase.cs` vs a18: fresh ILSpy 11.3 decompiled file. Let me see its error count: compile a candidate with ilspy_all/DemoShowcase.cs? It has 766 markers, probably lots of errors; we can compile to quantify (fresh ILSpy11 structural baseline). That's useful for the reconstructability determination: how many errors would fresh ILSpy have.

Let me start the IL dump in background and run the fresh-ILSpy compile too.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "$h = (Get-FileHash C:\\taming\\GameAssemblies\\Assembly-CSharp.dll -Algorithm SHA256).Hash.ToLower(); \"Assembly-CSharp.dll sha256=$h size=$((Get-Item C:\\taming\\GameAssemblies\\Assembly-CSharp.dll).Length)\"; C:\\taming\\ilspy11\\ilspycmd.cmd -il C:\\taming\\GameAssemblies\\Assembly-CSharp.dll > C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt 2> C:\\taming\\_xfer\\full_il.err; \"rc=$LASTEXITCODE size=$((Get-Item C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt).Length)\"; Get-Content C:\\taming\\_xfer\\full_il.err | Select-Object -First 3", "timeout": 600000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d142400e001tU94Ydh632YRqp).
PID: 4960
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d142400e001tU94Ydh632YRqp.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Remove-Item -Recurse -Force cand_ilspy -ErrorAction SilentlyContinue; Copy-Item -Recurse baseline cand_ilspy; Copy-Item C:\\taming\\ilspy_all\\DemoShowcase.cs cand_ilspy\\DemoShowcase.cs -Force; python C:\\taming\\compile_real.py --src cand_ilspy --log logs\\ilspy.log --json logs\\ilspy.json 2>&1 | Select-Object -Last 3", "timeout": 420000}
~~~~

Output:

~~~~
{"rc": 1, "sources": 388, "refs": 271, "errors": 18, "files_with_errors": 1, "files_zero_error": 387, "files_zero_error_zero_markers": 275}
top codes: [('CS1525', 18)]

~~~~


## 35. ASSISTANT (seq 444, 2027-01-01T12:38:31Z)

### Reasoning

Wow! Fresh ILSpy11 `ilspy_all/DemoShowcase.cs` compiled on the canonical baseline gives only **18 errors (all CS1525 syntax errors)** in 1 file, 0 regressions elsewhere (files_with_errors=1, zero-error=387, zero+0mk=275 unchanged since DemoShowcase still has 766 markers). That means the fresh ILSpy11 decompile is nearly compiling! Only 18 CS1525 errors likely from `(SomeType)(ref ...)` ref-cast artifacts. So a clean 0/0 override could potentially be constructed from the fresh ILSpy output by fixing 18 syntax issues and eliminating markers (766 markers in ilspy_all file). Wait markers are comments `//IL_` etc. — but the task requires 0 active markers (comments counting as markers per compile_real scan: count of "//IL_", "NoteDecompilerIssue", "Method not found @"). Hmm, fresh ilspy_all file has 766 markers. Let me look at what those markers are: fresh ILSpy11 output likely contains `//IL_...` comments or `NoteDecompilerIssue` calls or "Method not found @". Let's inspect.

Let me check the 18 errors, and the markers in ilspy_all/DemoShowcase.cs. Then decide what to deliver: maybe a clean 0/0 override derived from fresh ILSpy11 output (with actual IL recovery — much stronger than a18's inferred layout!). Let me examine.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path logs\\ilspy.log -Pattern 'DemoShowcase.cs.*error CS' | ForEach-Object { $_.Line } | Select-Object -First 25"}
~~~~

Output:

~~~~
cand_ilspy\DemoShowcase.cs(212,37): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(221,26): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(230,38): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(693,47): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(701,46): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(914,57): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(961,59): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(1015,61): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(1152,57): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(1185,56): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(2016,41): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(2019,48): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(2020,42): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(2024,41): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(2633,30): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(3524,44): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(4111,45): error CS1525: Invalid expression term 'ref'
cand_ilspy\DemoShowcase.cs(4269,45): error CS1525: Invalid expression term 'ref'

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "$f='C:\\taming\\ilspy_all\\DemoShowcase.cs'; $t = Get-Content $f -Raw; \"len=$($t.Length)\"; \"//IL_ count=$(([regex]::Matches($t,'//IL_')).Count)\"; \"NoteDecompilerIssue=$(([regex]::Matches($t,'NoteDecompilerIssue')).Count)\"; \"Method not found @=$(([regex]::Matches($t,'Method not found @')).Count)\"; \"Unmanaged memory load=$(([regex]::Matches($t,'Unmanaged memory load')).Count)\"; \"Indirect jump=$(([regex]::Matches($t,'Indirect jump')).Count)\"; \"Invalid instruction=$(([regex]::Matches($t,'Invalid instruction')).Count)\"; \"HYP=$(([regex]::Matches($t,'HYPOTHESIS')).Count)\"; Select-String -Path $f -Pattern '//IL_' | Select-Object -First 5 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
len=158656
//IL_ count=591
NoteDecompilerIssue=120
Method not found @=55
Unmanaged memory load=59
Indirect jump=2
Invalid instruction=0
HYP=0
34: //IL_00a0: Expected Obj, but got I
129: //IL_0015: Unknown result type (might be due to invalid IL or missing references)
130: //IL_001e: Unknown result type (might be due to invalid IL or missing references)
131: //IL_0032: Unknown result type (might be due to invalid IL or missing references)
132: //IL_0041: Unknown result type (might be due to invalid IL or missing references)

~~~~


## 36. SYNTHETIC (seq 459, 2027-01-01T12:38:38Z)

<background-result kind="shell" id="sh_2d142400e001tU94Ydh632YRqp" state="completed" command="$h = (Get-FileHash C:\taming\GameAssemblies\Assembly-CSharp.dll -Algorithm SHA256).Hash.ToLower(); "Assembly-CSharp.dll sha256=$h size=$((Get-Item C:\taming\GameAssemblies\Assembly-CSharp.dll).Length)"; C:\taming\ilspy11\ilspycmd.cmd -il C:\taming\GameAssemblies\Assembly-CSharp.dll > C:\taming\_xfer\Assembly-CSharp.full.il.txt 2> C:\taming\_xfer\full_il.err; "rc=$LASTEXITCODE size=$((Get-Item C:\taming\_xfer\Assembly-CSharp.full.il.txt).Length)"; Get-Content C:\taming\_xfer\full_il.err | Select-Object -First 3">
Assembly-CSharp.dll sha256=7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9 size=3726848
rc=0 size=27212913

</background-result>


## 37. ASSISTANT (seq 460, 2027-01-01T12:38:38Z)

### Reasoning

Excellent. The full IL dump generated locally: 27,212,913 B — matches agent-18's full IL dump size (27,212,913 B) exactly! The DLL sha256 7ab81697... matches a18's variant. So I can reproduce a18's line numbers.

Now: fresh ILSpy11 output (`ilspy_all/DemoShowcase.cs`) has only 18 syntax errors (all `ref` in invalid expression terms, probably `(object)(ref x)` Cpp2IL artifacts like `ldflda`? Let's see lines). And markers: 591 //IL_ comments + 120 NoteDecompilerIssue + 55 Method not found @ = 766. But if we remove comments and replace NoteDecompilerIssue call sites, we might get a genuinely far more IL-faithful clean override than a18's inferred-layout version. However, the markers are attached to actual IL-loss sites: NoteDecompilerIssue(120) calls are in place of lost operations, Method not found @ (55) are unresolved method calls, Unmanaged memory load (59). So the fresh ILSpy file still has IL-loss in specific methods, not just comments.

Let me look at the fresh ILSpy DemoShowcase.cs to see its quality: the 18 `ref` syntax errors, the structure, and what's inside methods. Let me view lines around the errors and count methods. Also compare with full IL dump to classify per-method IL health.

The critical decision: what deliverable best serves the owner? Owner a21 assigned: "a46+a49: DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP ... and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence". The owner will integrate.

Given fresh ILSpy11 output is 18 errors from clean compile and has 766 markers, let me analyze:
- If we fix the 18 ref-cast syntax errors and strip markers, we could get an override that is genuinely 0 errors/0 markers, but with 120 NoteDecompilerIssue calls removed — if those calls are actual statements that get lost... wait, "active markers" = occurrences of strings "//IL_", "NoteDecompilerIssue", "Method not found @". The fresh ILSpy file calls Cpp2ILHelpers.NoteDecompilerIssue("...") at 120 places, which would count as active markers. To make 0-active-marker we'd need to replace those calls with recovered code or documented HYPOTHESIS. That's the hard part: 120 IL-loss sites in the fresh ILSpy file. But maybe many of them are in methods that a18 already recovered? Wait a18's file was built from tam08 WIP, which came from raw388 + partial recovery. The fresh ILSpy11 output has actual recovered code for most methods; let me check how it differs from raw388.

Let me inspect the fresh ILSpy file: method list, line counts, where NoteDecompilerIssue calls are, and the 18 errors. Let me first fix the 18 errors quickly in a scratch copy to see what happens (maybe more errors emerge after the syntax errors are fixed — CS1525 blocks semantic analysis of those expressions/lines, so fixing them may reveal more errors).

Let me look at the error lines in cand_ilspy\DemoShowcase.cs.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $lines = Get-Content cand_ilspy\\DemoShowcase.cs; foreach ($n in 212,221,230,693,701,914,961,1015,1152,1185,2016,2019,2020,2024,2633,3524,4111,4269) { \"L$n : $($lines[$n-1].Trim())\" }"}
~~~~

Output:

~~~~
L212 : transform.localScale = (Vector3)(ref num12);
L221 : fill.color = (Color)(ref val);
L230 : ((Graphic)label).color = (Color)(ref val);
L693 : ((Transform)line).localScale = (Vector3)(ref obj);
L701 : ((Transform)line).localScale = (Vector3)(ref obj);
L914 : ((Graphic)demoShowcase.clickHint).color = (Color)(ref obj3);
L961 : ((Graphic)demoShowcase.clickHint).color = (Color)(ref obj3);
L1015 : ((Graphic)demoShowcase.slideImageNext).color = (Color)(ref obj3);
L1152 : ((Graphic)demoShowcase.clickHint).color = (Color)(ref obj2);
L1185 : ((Graphic)demoShowcase.clickHint).color = (Color)(ref obj2);
L2016 : ((Graphic)slideImage).color = (Color)(ref val3);
L2019 : ((Transform)zoomRoot).localScale = (Vector3)(ref val3);
L2020 : ((Graphic)slideAccent).color = (Color)(ref val3);
L2024 : ((Graphic)slideTitle).color = (Color)(ref num);
L2633 : Color color = (Color)(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
L3524 : Color color3 = (Color)(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
L4111 : ((Graphic)component).color = (Color)(ref obj5);
L4269 : ((Graphic)component).color = (Color)(ref obj5);

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $lines = Get-Content cand_ilspy\\DemoShowcase.cs; for ($i=204; $i -le 236; $i++) { \"{0,5}: {1}\" -f $i, $lines[$i-1] }"}
~~~~

Output:

~~~~
  204: 			Transform transform2 = ((Component)this).transform;
  205: 			Vector3 localScale = transform2.localScale;
  206: 			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
  207: 			float num11 = unscaledDeltaTime2 * 18f;
  208: 			if (0f > num11 || num11 > 1f)
  209: 			{
  210: 			}
  211: 			float num12 = default;
  212: 			transform.localScale = (Vector3)(ref num12);
  213: 			bool flag = (Object)(object)fill != (Object)null;
  214: 			bool flag2 = !flag;
  215: 			Vector3 val = Vector3.oneVector;
  216: 			if (!flag2)
  217: 			{
  218: 				if (0f > num10 || !(num10 > 1f))
  219: 				{
  220: 				}
  221: 				fill.color = (Color)(ref val);
  222: 				Vector3 val2 = default;
  223: 				val = val2;
  224: 			}
  225: 			if ((Object)(object)label != (Object)null)
  226: 			{
  227: 				if (0f > num10 || num10 > 1f)
  228: 				{
  229: 				}
  230: 				((Graphic)label).color = (Color)(ref val);
  231: 			}
  232: 		}
  233: 	}
  234: 
  235: 	[CompilerGenerated]
  236: 	private sealed class _003C_003Ec__DisplayClass64_0

~~~~


## 38. ASSISTANT (seq 475, 2027-01-01T12:38:48Z)

### Reasoning

The fresh ILSpy11 output still has pseudo-IL artifacts: `(Color)(ref val)` where val was assigned earlier (like `val` maybe a color) and empty `if (0f > num || num > 1f) { }` blocks — these are Cpp2IL pseudo-IL artifacts (invalid instructions turned into no-ops? Actually `if (0f > num11 || num11 > 1f) { }` corresponds to a lost instruction branch). Fixing `(Color)(ref val)` -> `val` (or `(Color)val`?) might compile. The IL is still "recovered" IL from Cpp2IL though: ILSpy 11 is decompiling the Cpp2IL-recovered DLL. Wait, actually what's the difference between raw388 and ilspy_all? raw388 = initial export decompile (AssetRipper's ILSpy version maybe older). ilspy_all = fresh ILSpy 11.3 decompile of the Cpp2IL-recovered Assembly-CSharp.dll. Both are decompilations of the same recovered IL, but ILSpy 11.3 handles the pseudo-IL (which includes valid IL opcodes generated by Cpp2IL ILRecovery) much better.

Let me try quick fixes on the 18 lines (replace `(Type)(ref x)` with `x` — but careful with types: `(Color)(ref val)` where val is Vector3 => `val` won't convert to Color; need explicit conversion? Let's inspect what val is at L2016 area). Then recompile to see how many errors remain. This is exploratory; could reveal that fresh ILSpy11 with ~small fixes gives a clean 0-error file (markers remain though). Let me test.

Actually before going deep: check the IL dump to understand what these `(ref x)` constructs are: they are likely pseudo-IL artifacts like `ldloca` / `call` with lost stack args, where ILSpy emits `(Color)(ref val)` (ldobj Color from address of val). In the IL dump we can see exact `ldloca`/`ldobj` sequence. Since Cpp2IL emits pseudo-IL as actual IL with dummy locals, ILSpy produces `(Color)(ref val)` because there's an `ldobj`/`unaligned` sequence. Replacing with `val` might type-mismatch if val is Vector3; let's look.

Let me view lines 2005-2030 and 2625-2640, 3515-3530.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $lines = Get-Content cand_ilspy\\DemoShowcase.cs; foreach ($r in @(@(1990,2032),@(2622,2640),@(3516,3530))) { \"---- $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $lines[$i-1] } }"}
~~~~

Output:

~~~~
---- 1990-2032
 1990: 		throw new NullReferenceException();
 1991: 	}
 1992: 
 1993: 	private void ShowSlide(Slide slide, Color accent, List<Sprite> shots)
 1994: 	{
 1995: 		GameObject gameObject = ((Component)cardGroup).gameObject;
 1996: 		gameObject.SetActive(false);
 1997: 		GameObject gameObject2 = ((Component)slideGroup).gameObject;
 1998: 		gameObject2.SetActive(true);
 1999: 		GameObject gameObject3 = ((Component)clickHint).gameObject;
 2000: 		gameObject3.SetActive(true);
 2001: 		Sprite val2;
 2002: 		if (shots._size > 0)
 2003: 		{
 2004: 			Sprite val = shots[0];
 2005: 			val2 = val;
 2006: 		}
 2007: 		else
 2008: 		{
 2009: 			val2 = null;
 2010: 		}
 2011: 		slideImage.sprite = val2;
 2012: 		if ((Object)(object)val2 != (Object)null)
 2013: 		{
 2014: 		}
 2015: 		Vector3 val3 = default;
 2016: 		((Graphic)slideImage).color = (Color)(ref val3);
 2017: 		GameObject gameObject4 = ((Component)slideImageNext).gameObject;
 2018: 		gameObject4.SetActive(false);
 2019: 		((Transform)zoomRoot).localScale = (Vector3)(ref val3);
 2020: 		((Graphic)slideAccent).color = (Color)(ref val3);
 2021: 		string text = UIText.Get(slide.titleKey);
 2022: 		slideTitle.text = text;
 2023: 		float num = default;
 2024: 		((Graphic)slideTitle).color = (Color)(ref num);
 2025: 		string text2 = UIText.Get(slide.captionKey);
 2026: 		slideCaption.text = text2;
 2027: 		SetFont(slideTitle);
 2028: 		SetFont(slideCaption);
 2029: 	}
 2030: 
 2031: 	private void GoToTitle()
 2032: 	{
---- 2622-2640
 2622: 							num9 = num8;
 2623: 							val10 = (Vector2)num8;
 2624: 							val8 = (Vector2)0;
 2625: 							array3 = (Type[])num8;
 2626: 							num = 0;
 2627: 							val = (Graphic)(object)val7;
 2628: 							if (flag26)
 2629: 							{
 2630: 								break;
 2631: 							}
 2632: 							nint num10 = (nint)component2;
 2633: 							Color color = (Color)(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
 2634: 							val10 = (Vector2)backgroundColor;
 2635: 							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
 2636: 							val8 = (Vector2)0;
 2637: 							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
 2638: 							array3 = (Type[])0;
 2639: 							_ = backgroundColor;
 2640: 							((Graphic)component2).color = color;
---- 3516-3530
 3516: 																				array3 = null;
 3517: 																				num = 0;
 3518: 																				val = (Graphic)(object)val36;
 3519: 																				if (flag102)
 3520: 																				{
 3521: 																					break;
 3522: 																				}
 3523: 																				nint num23 = (nint)component4;
 3524: 																				Color color3 = (Color)(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
 3525: 																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
 3526: 																				val10 = (Vector2)0;
 3527: 																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
 3528: 																				_ = 0;
 3529: 																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
 3530: 																				val8 = (Vector2)0;

~~~~


## 39. ASSISTANT (seq 485, 2027-01-01T12:38:57Z)

### Reasoning

The fresh ILSpy11 `ilspy_all/DemoShowcase.cs` still is quite mangled in Build(): `ShowSlide` has `(Color)(ref val3)` where val3 is Vector3 default — a lost stack arg. The IL dump for `ShowSlide` will show the exact operations (which args). So it's not as clean semantically, though it compiles after syntax fixes. a18's file used the same info to reconstruct by inference.

Now, how do we produce the most valuable, honest deliverable? My role: helper on DemoShowcase audit, coordinate with a46. Owner a21's plan: (3) a46+a49: DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP and a18 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence.

Given time, the most valuable output:
1. Independent verification that a18's DemoShowcase override is a clean 0/0 full-file override on canonical wave-3 baseline with 0 regressions (confirmed, exact numbers, hashes, logs).
2. A rigorous per-method audit of the recovered IL vs a18's override vs fresh ILSpy11 vs raw388 vs tam08 WIP:
   - Method inventory from IL dump (RVA, code size, IL line range, IL status: intact/pseudo-IL stack-slot loss/stub-unmanaged load/unresolved call/invalid instruction).
   - For each method in a18's override: does it exist in IL? is body consistent with IL (calls/strings/constants) or HYPOTHESIS-inferred? 
   - Concrete discrepancy list: e.g., methods whose bodies a18 inferred without IL evidence; a18 hard-coded UIText keys unverified; possibly a18 omitted methods? Check API surface vs raw388/ilspy_all.
   - Concrete defects found in a18 override if any (e.g. missing methods, wrong keys, wrong constants, changed signatures, `unsafe` removal).
3. Possibly a better candidate: Can we build a cleaner, more IL-faithful full-file override? The fresh ILSpy11 output compiles with 18 syntax errors. Fixing those 18 + handling 120 NoteDecompilerIssue call sites + removing `//IL_` comments... The marker scan counts any "//IL_", "NoteDecompilerIssue", "Method not found @" occurrence in the file. To get 0 active markers, we'd have to resolve 120 IL-loss sites and 55 unresolved calls. That's a huge task — same as a18 did (they rebuilt file from tam08 WIP, which had already resolved 679->49 markers, then fixed last 3 methods).

Wait — but a18's file dropped from 679 markers to 0 by using tam08 WIP (49 markers) and rewriting the 3 methods (Build, PlayRoutine.MoveNext, ShowChapter.MoveNext) with zero markers. So a18's file is "clean" by metric. What about the *other* methods in a18's file: are they identical to raw388/tam08 WIP (which used older ILSpy decompile)? Yes. So a18 is a candidate the owner could integrate right now. Our audit needs to tell the owner whether integrating it is justified and what's the residual risk/blockers.

Also maybe I can improve on a18 for the 2 lost MoveNext bodies or the Build layout by analyzing IL more deeply? Let me first understand the IL dump for DemoShowcase, and extract the exact structure.

Let me extract the DemoShowcase class from the full IL dump. Use a script to find the type declaration and its methods with RVAs, code sizes, line ranges, and classify IL-health per method. First inspect the IL dump structure around DemoShowcase.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; Select-String -Path Assembly-CSharp.full.il.txt -Pattern '\\.class .*DemoShowcase' | Select-Object -First 3 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; \"total lines: $((Get-Content Assembly-CSharp.full.il.txt | Measure-Object -Line).Lines)\""}
~~~~

Output:

~~~~
42705: .class public auto ansi beforefieldinit DemoShowcase
total lines: 785778

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $m = Select-String -Path Assembly-CSharp.full.il.txt -Pattern '// end of class DemoShowcase' | Select-Object -First 1; \"end: $($m.LineNumber): $($m.Line.Trim())\"; Select-String -Path Assembly-CSharp.full.il.txt -Pattern 'end of method DemoShowcase::' | Measure-Object | ForEach-Object { \"methods DemoShowcase::$($_.Count)\" }"}
~~~~

Output:

~~~~
end: 55516: } // end of class DemoShowcase
methods DemoShowcase::31

~~~~


## 40. ASSISTANT (seq 499, 2027-01-01T12:39:09Z)

### Reasoning

Wait — the full IL dump is 785,778 lines and 27 MB. DemoShowcase class spans lines 42705-55516 (12,811 lines). Hmm, but agent-18's evidence said filtered class IL 385,550 B, Build at dump lines 6493-10498, PlayRoutine MoveNext at 1850-1906, ShowChapter MoveNext at 2509-2564. Those are line numbers in the *filtered* class IL file (DemoShowcase.fromfull.il.txt), not the full dump. I should generate the filtered class IL matching their evidence: extract lines 42705..55516 from full dump → compute sha256 and compare to 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83. Also check nested classes in the class block (e.g. '<PlayRoutine>d__53' nested within DemoShowcase class in IL — yes IL nested classes are inside the outer class block).

Let me extract and hash.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $lines = Get-Content Assembly-CSharp.full.il.txt; $start=42705; $end=55516; $sub = $lines[($start-1)..($end-1)]; [System.IO.File]::WriteAllLines('C:\\taming\\_xfer\\DemoShowcase.class.il.txt', $sub); $h=(Get-FileHash DemoShowcase.class.il.txt -Algorithm SHA256).Hash.ToLower(); \"filtered lines=$($sub.Count) bytes=$((Get-Item DemoShowcase.class.il.txt).Length) sha=$h\"; \"a18 expects 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83\"; (Get-Content DemoShowcase.class.il.txt | Select-Object -First 8)"}
~~~~

Output:

~~~~
filtered lines=12812 bytes=398363 sha=5cf3b2e405c13a771a789737a061ca69979b9eda49baee460ae84a9011e75c9c
a18 expects 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83
.class public auto ansi beforefieldinit DemoShowcase
	extends [UnityEngine.CoreModule]UnityEngine.MonoBehaviour
{
	// Nested Types
	.class nested public auto ansi serializable beforefieldinit Slide
		extends [mscorlib]System.Object
	{
		// Fields

~~~~


## 41. ASSISTANT (seq 509, 2027-01-01T12:39:19Z)

### Reasoning

Our extraction gives 398,363 bytes/12,812 lines, slightly different from a18's filtered IL (385,550 B; presumably they filtered different range — maybe excluded nested types? or used leading whitespace stripping?). Not critical; a18's line numbers refer to their filtered file. I'll use my own filtered IL (with line numbers relative to class start and full-dump lines for reproducibility). Let me check if maybe their filter started at the class header differently or excluded nested classes. Not important.

Now let me write an analysis script to parse the DemoShowcase IL class:
- Identify all methods (including nested types' methods): lines with `.method ...` and matching `} // end of method X`.
- Extract RVA and code size from `.method` header lines: e.g. `.method public hidebysig instance void Build() cil managed { // Code size 12922 (0x327a)` and `.maxstack`, `.locals init`. The RVA comment might be absent from ilspycmd -il output. Let me check a method header sample in the IL dump.

Let me print around Build() in the IL file.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; Select-String -Path DemoShowcase.class.il.txt -Pattern 'end of method .*Build' | Select-Object -First 3 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; Select-String -Path DemoShowcase.class.il.txt -Pattern '^\\s*\\.method ' | Select-Object -First 12 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
10498: } // end of method DemoShowcase::Build
35: .method public hidebysig
55: .method public hidebysig
220: .method public hidebysig specialname rtspecialname
270: .method public hidebysig specialname rtspecialname
311: .method public hidebysig specialname rtspecialname
350: .method public hidebysig
403: .method public final hidebysig newslot virtual
422: .method public final hidebysig newslot virtual
441: .method public final hidebysig newslot virtual
460: .method public final hidebysig newslot virtual
479: .method private hidebysig
848: .method public hidebysig specialname rtspecialname

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; $n = (Select-String -Path DemoShowcase.class.il.txt -Pattern 'instance void Build\\(\\)' | Select-Object -First 1).LineNumber; \"Build header line $n\"; for ($i=$n; $i -le $n+14; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
Build header line 
     : } // end of class DemoShowcase
    1: .class public auto ansi beforefieldinit DemoShowcase
    2: 	extends [UnityEngine.CoreModule]UnityEngine.MonoBehaviour
    3: {
    4: 	// Nested Types
    5: 	.class nested public auto ansi serializable beforefieldinit Slide
    6: 		extends [mscorlib]System.Object
    7: 	{
    8: 		// Fields
    9: 		.field public class [UnityEngine.CoreModule]UnityEngine.Sprite[] images
   10: 		.custom instance void [UnityEngine.CoreModule]UnityEngine.TooltipAttribute::.ctor(string) = (
   11: 			01 00 80 88 43 61 70 74 75 72 65 20 70 65 72 20
   12: 			6c 61 6e 67 75 61 67 65 3a 20 30 20 4a 61 70 61
   13: 			6e 65 73 65 2c 20 31 20 45 6e 67 6c 69 73 68 2c
   14: 			20 32 20 4b 6f 72 65 61 6e 2c 20 33 20 43 68 69

~~~~


## 42. ASSISTANT (seq 523, 2027-01-01T12:39:24Z)

### Reasoning

The line numbers I computed (10498) are within filtered class IL. Let me find method headers properly with regex `.method` lines and the end-of-method lines. Let me write a Python analysis script (tools/analyze_demoshowcase_il.py) in work/tam15 to parse the class IL and produce method inventory:

For each `.method` block: name, signature (header lines until `{`), code size from `// Code size N (0xX)`, start/end line, count of:
- `//IL_` doesn't appear in IL dump (that's decompiled output)
- occurrences of `NoteDecompilerIssue` ldstr + call (pseudo-IL notes)
- `Method not found @` (unresolved call markers)
- `Unmanaged memory load`, `Indirect jump`, `Invalid instruction`
- `IL_` instruction count
- yield/state machine info

Then cross-reference with decompiled fresh ILSpy (`ilspy_all/DemoShowcase.cs`) and a18 file and raw388 baseline and tam08 WIP.

First, let me see the method header format in the IL file.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; for ($i=475; $i -le 500; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; \"=== end of build\"; Select-String -Path DemoShowcase.class.il.txt -Pattern 'end of method' | Where-Object { $_.Line -match 'Build' } | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; \"=== code size lines\"; (Select-String -Path DemoShowcase.class.il.txt -Pattern '// Code size').Count"}
~~~~

Output:

~~~~
  475: 			IL_0006: stfld bool DemoShowcase/ButtonFx::pressing
  476: 			IL_000b: ret
  477: 		} // end of method ButtonFx::OnPointerUp
  478: 
  479: 		.method private hidebysig 
  480: 			instance void Update () cil managed 
  481: 		{
  482: 			// Method begins at RVA 0x1b4fbc
  483: 			// Header size: 12
  484: 			// Code size: 916 (0x394)
  485: 			.maxstack 0
  486: 			.locals init (
  487: 				[0] object,
  488: 				[1] class DemoShowcase/ButtonFx,
  489: 				[2] object,
  490: 				[3] object,
  491: 				[4] object,
  492: 				[5] object,
  493: 				[6] bool,
  494: 				[7] float32,
  495: 				[8] float32,
  496: 				[9] float32,
  497: 				[10] object,
  498: 				[11] bool,
  499: 				[12] float32,
  500: 				[13] bool,
=== end of build
10498: } // end of method DemoShowcase::Build
=== code size lines
92

~~~~


## 43. ASSISTANT (seq 533, 2027-01-01T12:39:29Z)

### Reasoning

92 methods with code size (including nested classes). The IL dump has RVA + code size. Let me write a Python script now to produce the full method inventory JSON for the DemoShowcase class IL. Also extract method names for comparison with a18's C# methods and raw388.

Let me check what tools agent-6 had (analyze_blockers.py etc.) — maybe reusable ideas. But I'll write my own.

Plan for analysis script `work/tam15/tools/analyze_democlass.py`:
1. Parse DemoShowcase.class.il.txt (filtered from full dump, lines 42705..55516 of full dump).
2. Track nested type context (stack of class declarations with their depths) so method full names are like `DemoShowcase/ButtonFx::Update` etc. Actually end-of-method comments give full names: `} // end of method ButtonFx::OnPointerUp` or `DemoShowcase::Build`.
3. For each method block from `.method` line to matching `} // end of method`:
   - signature lines (join)
   - rva, header size, code size
   - il_instr_count = lines matching `^\s+IL_[0-9A-Fa-f]{4}:`
   - notes = count of `NoteDecompilerIssue` calls in block + strings captured
   - unresolved = count of `Method not found @` strings
   - unmanaged = count of `Unmanaged memory load`
   - indirect = `Indirect jump`
   - invalid = `Invalid instruction`
   - call count, ldstr list (non-marker strings)
   - state range check if any (`ldc.i4 N ... cgt`)
4. Output JSON + markdown table.

Also parse decompiled C# files (a18, raw388, ilspy_all, tam08 wip) to list methods and compare.

Let me first check the marker forms in IL dump: search for "Method not found", "NoteDecompilerIssue", "Unmanaged", "Indirect".

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; foreach ($p in 'NoteDecompilerIssue','Method not found @','Unmanaged memory load','Indirect jump','Invalid instruction','Unresolved') { \"$p = $((Select-String -Path DemoShowcase.class.il.txt -Pattern $p -SimpleMatch).Count)\" }; Select-String -Path DemoShowcase.class.il.txt -Pattern 'Method not found @' | Select-Object -First 4 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; Select-String -Path DemoShowcase.class.il.txt -Pattern 'NoteDecompilerIssue' | Select-Object -First 4 | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
NoteDecompilerIssue = 142
Method not found @ = 55
Unmanaged memory load = 59
Indirect jump = 3
Invalid instruction = 0
Unresolved = 0
118: IL_0062: ldstr "Method not found @18101C140"
245: IL_001d: ldstr "Method not found @1803F2F90"
295: IL_001e: ldstr "Method not found @1803F2F90"
1391: IL_0000: ldstr "Method not found @18032C750"
119: IL_0067: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
133: IL_0094: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
217: IL_0189: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
246: IL_0022: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)

~~~~


## 44. ASSISTANT (seq 543, 2027-01-01T12:39:35Z)

### Reasoning

Now let me read the a18 source to see what it contains, particularly the HYPOTHESIS sites and how methods correspond. And write the IL parser. Let me first read a18 DemoShowcase.cs fully (1915 lines — read in chunks or grep methods). Let me extract its method list via regex and check the HYPOTHESIS comments, plus check what's missing compared to raw388/ilspy_all.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path a18\\DemoShowcase.cs -Pattern 'HYPOTHESIS' | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
L451: // HYPOTHESIS: the original MoveNext body is lost in the recovered IL
L462: // Call order, page order and the lock seconds below are inferred and remain HYPOTHESIS.
L472: // HYPOTHESIS: Build() has no surviving call site in the recovered IL (its body is
L770: // HYPOTHESIS: the original MoveNext body is lost in the recovered IL
L1595: // HYPOTHESIS: the lifted pseudo-IL erased the stack arguments of every NewText/NewImage/
L1680: // HYPOTHESIS layout: the line stretches across the centre; sizeDelta uses the recovered
L1722: // HYPOTHESIS: the recovered IL shows two stacked capture Images with the second one
L1729: // HYPOTHESIS layout: small vertical accent bar left of the slide title; the lifted IL

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; foreach ($f in 'a18\\DemoShowcase.cs','baseline\\DemoShowcase.cs','C:\\taming\\ilspy_all\\DemoShowcase.cs','a18\\tam08_wip_DemoShowcase.cs') { \"== $f\"; $t = Get-Content $f; $m = $t | Select-String -Pattern '^\\s*(public|private|internal|protected|static|sealed|unsafe|new|override|virtual|partial|\\[).*\\b(class|struct|enum|interface)\\s+\\w+' | Where-Object { $_.Line -notmatch '//' }; \"types: $($m.Count)\"; $m | Select-Object -First 40 | ForEach-Object { $_.Line.Trim() } }"}
~~~~

Output:

~~~~
== a18\DemoShowcase.cs
types: 13
public class DemoShowcase : MonoBehaviour
public class Slide
public class Shot
public class Link
private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
private sealed class _003C_003Ec__DisplayClass64_0
private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CHoldOrClick_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CScaleLine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowChapter_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowShots_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CWaitClick_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
== baseline\DemoShowcase.cs
types: 13
public class DemoShowcase : MonoBehaviour
public class Slide
public class Shot
public class Link
private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
private sealed class _003C_003Ec__DisplayClass64_0
private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CHoldOrClick_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CScaleLine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowChapter_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowShots_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CWaitClick_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
== C:\taming\ilspy_all\DemoShowcase.cs
types: 13
public class DemoShowcase : MonoBehaviour
public class Slide
public class Shot
public class Link
private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
private sealed class _003C_003Ec__DisplayClass64_0
private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CHoldOrClick_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CScaleLine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowChapter_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowShots_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CWaitClick_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
== a18\tam08_wip_DemoShowcase.cs
types: 13
public class DemoShowcase : MonoBehaviour
public class Slide
public class Shot
public class Link
private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
private sealed class _003C_003Ec__DisplayClass64_0
private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CHoldOrClick_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CScaleLine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowChapter_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CShowShots_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
private sealed class _003CWaitClick_003Ed__63 : IEnumerator<object>, IEn
... [truncated 23 chars]
~~~~


## 45. ASSISTANT (seq 557, 2027-01-01T12:39:39Z)

### Reasoning

Same type set. Let me now diff a18 vs tam08 WIP to see exactly what a18 changed (the 3 methods + layout tweaks). Also write the IL block parser.

Let me create the analysis script. First check line counts & structure of each method in the IL. I'll write `C:\dgps4-a49\work\tam15\tools\parse_demo_il.py`.

Actually before that: read the a18 source parts around the HYPOTHESIS sections (lines 430-820 and 1560-1760) to review the reconstructed code. Also diff a18 vs tam08_wip to see what was changed beyond the three methods. Let me use git diff --no-index or Compare-Object.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; git diff --no-index --stat a18\\tam08_wip_DemoShowcase.cs a18\\DemoShowcase.cs 2>$null; \"--- methods in a18 file (signatures)\"; Select-String -Path a18\\DemoShowcase.cs -Pattern '^\\s+(public|private|internal|protected)\\s+.*\\(' | Where-Object { $_.Line -notmatch '^\\s*//' } | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" } | Select-Object -First 120"}
~~~~

Output:

~~~~
 ..._wip_DemoShowcase.cs" => "a18\\DemoShowcase.cs" | 1833 +++++---------------
 1 file changed, 390 insertions(+), 1443 deletions(-)
--- methods in a18 file (signatures)
L26: public Sprite GetImage()
L31: public List<Sprite> GetImages()
L56: public Slide()
L68: public Shot()
L104: public void Setup(float scale, Graphic fillGraphic, Color normal, Color hover, Text text, Color textColorNormal, Color textColorHover)
L115: public void OnPointerEnter(PointerEventData eventData)
L120: public void OnPointerExit(PointerEventData eventData)
L125: public void OnPointerDown(PointerEventData eventData)
L130: public void OnPointerUp(PointerEventData eventData)
L135: private void Update()
L170: internal void _003CShowCard_003Eb__0()
L214: public _003CFade_003Ed__57(int _003C_003E1__state)
L225: private bool MoveNext()
L338: public _003CHoldOrClick_003Ed__54(int _003C_003E1__state)
L349: private bool MoveNext()
L413: private List<(List<Slide> route, Color accent)> _003Cpages_003E5__2;
L415: private List<(List<Slide> route, Color accent)>.Enumerator _003C_003E7__wrap2;
L438: public _003CPlayRoutine_003Ed__53(int _003C_003E1__state)
L449: private bool MoveNext()
L606: private void _003C_003Em__Finally1()
L655: public _003CScaleLine_003Ed__56(int _003C_003E1__state)
L666: private bool MoveNext()
L757: public _003CShowChapter_003Ed__55(int _003C_003E1__state)
L768: private bool MoveNext()
L905: public _003CShowShots_003Ed__58(int _003C_003E1__state)
L916: private bool MoveNext()
L1090: public _003CWaitClick_003Ed__63(int _003C_003E1__state)
L1101: private bool MoveNext()
L1270: private static Sprite PickLanguage(Sprite[] images)
L1297: private void Awake()
L1302: private void OnDestroy()
L1310: private void Start()
L1334: public void Play(bool isS, bool showChapter = false)
L1348: private IEnumerator PlayRoutine(bool isS, bool showChapter)
L1359: private static IEnumerator HoldOrClick(float seconds)
L1368: private IEnumerator ShowChapter()
L1377: private static IEnumerator ScaleLine(RectTransform line, float from, float to, float seconds)
L1389: private IEnumerator Fade(CanvasGroup group, float to, float seconds = -1f)
L1401: private IEnumerator ShowShots(List<Sprite> shots)
L1410: private static bool ClickedOutside(RectTransform except)
L1441: private Color Breathing(float t)
L1449: private void SetDots(List<Sprite> shots, int index)
L1484: private IEnumerator WaitClick(string hintKey, float lockSeconds, RectTransform except = null)
L1495: private void ShowCard(string title, string sub, bool ending)
L1540: private void ShowSlide(Slide slide, Color accent, List<Sprite> shots)
L1560: private void GoToTitle()
L1603: private void Build()
L1744: private static RectTransform NewRow(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, float spacing)
L1760: private Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
L1777: private Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)
L1795: private static Image NewImage(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Color color)
L1807: private void SetFont(Text text)
L1817: private static void Stretch(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax)
L1825: private static Color WithAlpha(Color color, float alpha)
L1831: public DemoShowcase()

~~~~


## 46. ASSISTANT (seq 567, 2027-01-01T12:39:43Z)

### Reasoning

Whoa, huge finding: `git diff --stat` says 1443 deletions, 390 insertions between tam08 WIP and a18. The a18 file is 1915 lines, tam08 WIP is 2968 lines. So a18 didn't just rewrite the 3 methods — it deleted/condensed a lot! Let me inspect the diff carefully. What did a18 delete? Maybe tam08 WIP had verbose splices/comments and a18 normalized, or maybe a18 dropped methods/bodies. Let me examine the diff.

Wait, a18 report said "base: tam08 WIP skeleton ... three methods rebuilt" and "1,915 lines". But 1443 deletions is huge. Let me check the diff in detail. Let me look at diff hunks names / summary.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; git diff --no-index --unified=1 a18\\tam08_wip_DemoShowcase.cs a18\\DemoShowcase.cs > logs\\wip_to_a18.diff 2>$null; (Get-Content logs\\wip_to_a18.diff).Count; Select-String -Path logs\\wip_to_a18.diff -Pattern '^@@' | Select-Object -First 80 | ForEach-Object { $_.Line }"}
~~~~

Output:

~~~~
1855
@@ -5,3 +5,2 @@ using System.Diagnostics;
@@ -451,13 +450,149 @@ public class DemoShowcase : MonoBehaviour
@@ -634,16 +769,82 @@ public class DemoShowcase : MonoBehaviour
@@ -1371,1425 +1572,171 @@ public class DemoShowcase : MonoBehaviour

~~~~


## 47. ASSISTANT (seq 577, 2027-01-01T12:39:47Z)

### Reasoning

Only 4 hunks. The big deletion at line 1371-2796 (1425 lines) to 1572-1742 (171 lines) — that's where tam08 WIP had something huge (maybe a partial `Build` draft with thousands of lines of pseudo-IL comments?). Let me inspect tam08_wip lines 1371-1600 and the diff. Actually likely tam08 WIP had `Build()` written in a verbose "lifted pseudo-IL" style, and a18 replaced it. Wait no, a18's Build is at 1603-1744 (141 lines). Let me look at what's in tam08 WIP around 1371-2800.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $w = Get-Content a18\\tam08_wip_DemoShowcase.cs; for ($i=1368; $i -le 1420; $i++) { \"{0,5}: {1}\" -f $i, $w[$i-1] }; \"...\"; $w | Select-String -Pattern '^\\s+(public|private|internal|protected|static).*\\(' | Where-Object { $_.LineNumber -ge 1371 -and $_.LineNumber -le 2800 } | Select-Object -First 30 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
 1368: 			FadeInOut.Instance.FadeOutAndLoadScene(titleSceneName);
 1369: 		}
 1370: 	}
 1371: 
 1372: 	private unsafe void Build()
 1373: 	{
 1374: 		object obj2 = default;
 1375: 		object obj = (object)(&obj2);
 1376: 		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
 1377: 		bool flag = array == null;
 1378: 		nint num = 0;
 1379: 		Graphic graphic = null;
 1380: 		Type[] array3 = default;
 1381: 		Type[] array2 = array3;
 1382: 		Transform transform = null;
 1383: 		nint num2 = 0;
 1384: 		Transform transform2 = null;
 1385: 		Graphic graphic2 = null;
 1386: 		if (!flag)
 1387: 		{
 1388: 			object obj4 = default;
 1389: 			float num8 = default;
 1390: 			Vector2 vector3 = default;
 1391: 			int size = default;
 1392: 			Color color2 = default;
 1393: 			TextAnchor alignment = default;
 1394: 			while (true)
 1395: 			{
 1396: 				bool flag2 = (nint)transform2 >= array.Length;
 1397: 				UnityEngine.Object obj3 = null;
 1398: 				Canvas[] array4;
 1399: 				if (!flag2)
 1400: 				{
 1401: 					bool flag3 = (nint)transform >= array.Length;
 1402: 					array4 = array;
 1403: 					if (flag3)
 1404: 					{
 1405: 						goto IL_29e4;
 1406: 					}
 1407: 					bool flag4 = (object)array[(object)transform] == null;
 1408: 					array3 = array2;
 1409: 					num = num2;
 1410: 					graphic = graphic2;
 1411: 					if (flag4)
 1412: 					{
 1413: 						break;
 1414: 					}
 1415: 					bool isRootCanvas = array[(object)transform].isRootCanvas;
 1416: 					bool flag5 = !isRootCanvas;
 1417: 					num2 = unchecked((nint)null);
 1418: 					graphic2 = (Graphic)(object)array[(object)transform];
 1419: 					if (flag5)
 1420: 					{
...
L1372: private unsafe void Build()
L2797: private static RectTransform NewRow(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, float spacing)

~~~~


## 48. ASSISTANT (seq 587, 2027-01-01T12:39:51Z)

### Reasoning

OK: tam08 WIP had `Build()` as a raw lifted pseudo-IL dump (1425 lines of pseudo-C#), and a18 replaced `Build()` with a hand-reconstructed 141-line version. Plus modified PlayRoutine.MoveNext and ShowChapter.MoveNext.

Now let me analyze the IL dump deeply and compare with a18's reconstructed Build. The a18 Build is an inference (layout constants HYPOTHESIS) — not directly from IL, though the object graph was argued from the IL's ldstr/calls. Let me verify a18's claims against the actual IL dump:

- IL facts claimed in a18's README: object names in IL order, helper call counts, field stores, constants (0.245, 0.165, 0.33, 0.42, 0.585, 3, 500, 1080, 1080, 1.7777778, 8). Verify with grep in the IL block.
- The pseudo-IL stack-slot loss: are the call arguments really erased? The IL dump shows actual IL instructions with stack operations; let's examine Build()'s IL around NewText calls to see what survives. Maybe more is recoverable from the IL than a18 admitted. If we can recover more (e.g. real anchor values from ldstr/ldc.r4 sequences near calls), we could improve the reconstruction concretely. Let me examine the IL dump for Build.

Actually the IL is *lifted pseudo-IL* produced by Cpp2IL ILRecovery: instructions like `ldc.r4` with dummy values or `call` with missing arg loads? Let's look at a snippet of Build's IL.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; $n = (Select-String -Path DemoShowcase.class.il.txt -Pattern 'instance void Build\\(\\) cil managed' | Select-Object -First 1).LineNumber; \"Build header at $n\"; for ($i=$n; $i -le $n+120; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
Build header at 
     : } // end of class DemoShowcase
    1: .class public auto ansi beforefieldinit DemoShowcase
    2: 	extends [UnityEngine.CoreModule]UnityEngine.MonoBehaviour
    3: {
    4: 	// Nested Types
    5: 	.class nested public auto ansi serializable beforefieldinit Slide
    6: 		extends [mscorlib]System.Object
    7: 	{
    8: 		// Fields
    9: 		.field public class [UnityEngine.CoreModule]UnityEngine.Sprite[] images
   10: 		.custom instance void [UnityEngine.CoreModule]UnityEngine.TooltipAttribute::.ctor(string) = (
   11: 			01 00 80 88 43 61 70 74 75 72 65 20 70 65 72 20
   12: 			6c 61 6e 67 75 61 67 65 3a 20 30 20 4a 61 70 61
   13: 			6e 65 73 65 2c 20 31 20 45 6e 67 6c 69 73 68 2c
   14: 			20 32 20 4b 6f 72 65 61 6e 2c 20 33 20 43 68 69
   15: 			6e 65 73 65 20 54 72 61 64 69 74 69 6f 6e 61 6c
   16: 			2c 20 34 20 43 68 69 6e 65 73 65 20 53 69 6d 70
   17: 			6c 69 66 69 65 64 2e 20 45 6d 70 74 79 20 73 6c
   18: 			6f 74 73 20 75 73 65 20 4b 6f 72 65 61 6e 2c 20
   19: 			74 68 65 6e 20 45 6e 67 6c 69 73 68 00 00
   20: 		)
   21: 		.field public class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> morePoses
   22: 		.custom instance void [UnityEngine.CoreModule]UnityEngine.TooltipAttribute::.ctor(string) = (
   23: 			01 00 67 4d 6f 72 65 20 63 61 70 74 75 72 65 73
   24: 			20 28 65 2e 67 2e 20 70 6f 73 65 20 32 2c 20 70
   25: 			6f 73 65 20 33 29 20 73 68 6f 77 6e 20 69 6e 20
   26: 			74 75 72 6e 20 61 66 74 65 72 20 74 68 65 20 66
   27: 			69 72 73 74 20 6f 6e 65 2c 20 63 72 6f 73 73 66
   28: 			61 64 69 6e 67 2e 20 53 61 6d 65 20 6c 61 6e 67
   29: 			75 61 67 65 20 6f 72 64 65 72 00 00
   30: 		)
   31: 		.field public string titleKey
   32: 		.field public string captionKey
   33: 
   34: 		// Methods
   35: 		.method public hidebysig 
   36: 			instance class [UnityEngine.CoreModule]UnityEngine.Sprite GetImage () cil managed 
   37: 		{
   38: 			// Method begins at RVA 0x1b4c94
   39: 			// Header size: 12
   40: 			// Code size: 20 (0x14)
   41: 			.maxstack 0
   42: 			.locals init (
   43: 				[0] class [UnityEngine.CoreModule]UnityEngine.Sprite,
   44: 				[1] class DemoShowcase/Slide
   45: 			)
   46: 
   47: 			IL_0000: ldarg.0
   48: 			IL_0001: ldfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Slide::images
   49: 			IL_0006: call class [UnityEngine.CoreModule]UnityEngine.Sprite DemoShowcase::PickLanguage(class [UnityEngine.CoreModule]UnityEngine.Sprite[])
   50: 			IL_000b: stloc 0
   51: 			IL_000f: ldloc 0
   52: 			IL_0013: ret
   53: 		} // end of method Slide::GetImage
   54: 
   55: 		.method public hidebysig 
   56: 			instance class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite> GetImages () cil managed 
   57: 		{
   58: 			// Method begins at RVA 0x1b4cb4
   59: 			// Header size: 12
   60: 			// Code size: 398 (0x18e)
   61: 			.maxstack 0
   62: 			.locals init (
   63: 				[0] class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>,
   64: 				[1] class [UnityEngine.CoreModule]UnityEngine.Sprite,
   65: 				[2] bool,
   66: 				[3] bool,
   67: 				[4] object,
   68: 				[5] bool,
   69: 				[6] object,
   70: 				[7] bool,
   71: 				[8] class [UnityEngine.CoreModule]UnityEngine.Sprite,
   72: 				[9] bool,
   73: 				[10] bool,
   74: 				[11] object,
   75: 				[12] class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>,
   76: 				[13] object,
   77: 				[14] bool,
   78: 				[15] bool,
   79: 				[16] bool,
   80: 				[17] class [UnityEngine.CoreModule]UnityEngine.Sprite,
   81: 				[18] class DemoShowcase/Slide,
   82: 				[19] valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>,
   83: 				[20] valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>
   84: 			)
... [truncated 1347 chars]
~~~~


## 49. ASSISTANT (seq 597, 2027-01-01T12:40:00Z)

### Reasoning

The IL is readable. Note the lifted pseudo-IL has valid IL instructions but "stack-slot loss" for some calls: e.g., in `Build()`, some call argument loads may be missing or replaced by dummy loads from wrong locals. Let me find the real Build method line. Search for 'Build () cil managed'.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; Select-String -Path DemoShowcase.class.il.txt -Pattern 'Build \\(\\) cil managed' | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; $l = Get-Content DemoShowcase.class.il.txt; $n = (Select-String -Path DemoShowcase.class.il.txt -Pattern 'Build \\(\\) cil managed' | Select-Object -First 1).LineNumber; for ($i=$n-2; $i -le $n+40; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
6494: instance void Build () cil managed
 6492: 
 6493: 	.method private hidebysig 
 6494: 		instance void Build () cil managed 
 6495: 	{
 6496: 		// Method begins at RVA 0x16084
 6497: 		// Header size: 12
 6498: 		// Code size: 12922 (0x327a)
 6499: 		.maxstack 0
 6500: 		.locals init (
 6501: 			[0] object,
 6502: 			[1] class DemoShowcase,
 6503: 			[2] object,
 6504: 			[3] class [UnityEngine.UIModule]UnityEngine.Canvas[],
 6505: 			[4] bool,
 6506: 			[5] float32,
 6507: 			[6] float32,
 6508: 			[7] valuetype [UnityEngine.CoreModule]UnityEngine.Vector2,
 6509: 			[8] valuetype [UnityEngine.CoreModule]UnityEngine.Vector2,
 6510: 			[9] class [UnityEngine.CoreModule]UnityEngine.Object,
 6511: 			[10] class [mscorlib]System.Type[],
 6512: 			[11] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6513: 			[12] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6514: 			[13] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6515: 			[14] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6516: 			[15] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6517: 			[16] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6518: 			[17] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6519: 			[18] class [UnityEngine.UIModule]UnityEngine.Canvas[],
 6520: 			[19] class [UnityEngine.CoreModule]UnityEngine.RectTransform,
 6521: 			[20] class [UnityEngine.CoreModule]UnityEngine.GameObject,
 6522: 			[21] class [UnityEngine.CoreModule]UnityEngine.GameObject,
 6523: 			[22] class [mscorlib]System.Type,
 6524: 			[23] bool,
 6525: 			[24] class [UnityEngine.CoreModule]UnityEngine.Transform,
 6526: 			[25] class [UnityEngine.UI]UnityEngine.UI.Image,
 6527: 			[26] class [UnityEngine.UIModule]UnityEngine.Canvas,
 6528: 			[27] class [UnityEngine.UI]UnityEngine.UI.CanvasScaler,
 6529: 			[28] class [mscorlib]System.Type,
 6530: 			[29] class [mscorlib]System.Type,
 6531: 			[30] class [mscorlib]System.Type,
 6532: 			[31] class [UnityEngine.CoreModule]UnityEngine.RectTransform,
 6533: 			[32] class [UnityEngine.CoreModule]UnityEngine.GameObject,
 6534: 			[33] class [mscorlib]System.Type,

~~~~


## 50. ASSISTANT (seq 607, 2027-01-01T12:40:03Z)

### Reasoning

Good: Build at filtered-IL lines 6493-10498 (matches agent-18's line numbers exactly!). So my filtered class IL = same as a18's filtered file, only my file hash differs slightly (maybe trailing newline/EOL differences). Line numbers match — excellent, so I can cite line numbers consistently.

Now let me write the parser tool and produce the per-method inventory. Let me also check line count and method headers. Write Python script `work/tam15/tools/parse_demo_il.py`:

- Read C:\taming\_xfer\DemoShowcase.class.il.txt (with line numbers relative to filtered class IL; also map to full dump lines = line + 42704).
- Regex for `.method` start and `} // end of method (.+)`.
- Extract RVA, code size, maxstack, locals count, IL instruction count, notes (ldstr strings with categories: "Method not found @", "Unmanaged memory load", "Indirect jump", "Invalid instruction", other), unresolved addresses, call targets, ldstr normal strings, switch count, etc.
- Output JSON to work/tam15/analysis/demoshowcase_methods_il.json.

Then parse a18 C# methods (names) and map. Let me write the script.

### Tool: write (completed)

Input:

~~~~
{"content": "#!/usr/bin/env python3\n\"\"\"Per-method IL inventory for DemoShowcase (recovered Assembly-CSharp.dll IL dump).\n\nInput: filtered class IL extracted from ilspycmd 11.3.0.10298 `-il` dump of\nGameAssemblies/Assembly-CSharp.dll (3,726,848 B, sha256 7ab81697...).\nLine numbers emitted are relative to the filtered class IL (same convention as\nagent-18 evidence: Build = lines 6493-10498) plus full-dump lines (+42704 offset).\n\"\"\"\nimport json, re, sys, hashlib\nfrom pathlib import Path\n\nIL = Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\")\nFULL_OFFSET = 42704  # full-dump line = filtered line + offset (class starts full 42705 = filtered 1)\n\nRE_NOTE = re.compile(r'Not[A-Za-z]*Note|Cpp2ILHelpers::NoteDecompilerIssue')\nRE_METHOD_NAME = re.compile(r'\\} // end of method (.+)$')\nRE_RVA = re.compile(r'// Method begins at RVA (0x[0-9a-fA-F]+)')\nRE_CODESIZE = re.compile(r'// Code size: (\\d+) \\(0x([0-9a-fA-F]+)\\)')\nRE_HDR = re.compile(r'// Header size: (\\d+)')\nRE_IL = re.compile(r'^\\s+IL_[0-9A-Fa-f]{4}: (.*)$')\nRE_LDSTR = re.compile(r'ldstr \"((?:[^\"\\\\]|\\\\.)*)\"')\nRE_CALL = re.compile(r'\\bcall(virt)?\\s+(.+)$')\nRE_SWITCH = re.compile(r'^\\s*switch \\(')\n\n\ndef classify_note(s: str) -> str:\n    if s.startswith(\"Method not found @\"):\n        return \"unresolved_call\"\n    if s.startswith(\"Unmanaged memory load\"):\n        return \"unmanaged_load\"\n    if s.startswith(\"Indirect jump\"):\n        return \"indirect_jump\"\n    if s.startswith(\"Invalid instruction\"):\n        return \"invalid_instruction\"\n    return \"other_note\"\n\n\ndef main():\n    lines = IL.read_text(encoding=\"utf-8\", errors=\"replace\").splitlines()\n    methods = []\n    cur = None\n    in_locals = False\n    local_count = 0\n    for idx, line in enumerate(lines, start=1):\n        m = re.match(r'^\\s*\\.method\\b(.*)$', line)\n        if m and cur is None:\n            cur = {\n                \"start_line\": idx,\n                \"full_start_line\": idx + FULL_OFFSET,\n                \"header_lines\": [line.strip()],\n                \"rva\": None,\n                \"header_size\": None,\n                \"code_size\": None,\n                \"il_lines\": 0,\n                \"calls\": [],\n                \"ldstr_normal\": [],\n                \"notes\": {\"unresolved_call\": 0, \"unmanaged_load\": 0, \"indirect_jump\": 0, \"invalid_instruction\": 0, \"other_note\": 0},\n                \"note_strings\": [],\n                \"switches\": 0,\n                \"branches\": 0,\n            }\n            in_locals = False\n            continue\n        if cur is not None and cur[\"code_size\"] is None and \"{\" not in line:\n            cur[\"header_lines\"].append(line.strip())\n        if cur is not None:\n            if line.strip() == \".locals init (\":\n                in_locals = True\n                local_count = 0\n            elif in_locals:\n                if line.strip() == \")\":\n                    in_locals = False\n                    cur[\"locals\"] = local_count\n                elif re.match(r'^\\s*\\[\\d+\\]', line):\n                    local_count += 1\n            mr = RE_RVA.search(line)\n            if mr:\n                cur[\"rva\"] = mr.group(1)\n            mc = RE_CODESIZE.search(line)\n            if mc:\n                cur[\"code_size\"] = int(mc.group(1))\n            mh = RE_HDR.search(line)\n            if mh:\n                cur[\"header_size\"] = int(mh.group(1))\n            mi = RE_IL.match(line)\n            if mi:\n                cur[\"il_lines\"] += 1\n                ins = mi.group(1).strip()\n                if ins.startswith(\"ldstr \"):\n                    ms = RE_LDSTR.search(ins)\n                    if ms:\n                        s = ms.group(1)\n                        cat = classify_note(s)\n                        if cat != \"other_note\" or \"Note\" in s or s.startswith(\"Unres\") or s.startswith(\"Invalid\"):\n                            # no
... [truncated 3302 chars]
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/parse_demo_il.py
~~~~


## 51. ASSISTANT (seq 617, 2027-01-01T12:40:16Z)

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; New-Item -ItemType Directory -Force analysis | Out-Null; python tools\\parse_demo_il.py analysis\\demoshowcase_il_inventory.json | Select-Object -First 110"}
~~~~

Output:

~~~~
{"il_lines": 8458, "unresolved_call": 55, "unmanaged_load": 59, "indirect_jump": 3, "invalid_instruction": 0, "other_note": 0}
methods=92 -> analysis\demoshowcase_il_inventory.json
Slide::GetImage                                                        RVA 0x1b4c94   code     20 il     6 notes   0 (unres 0, unm 0, ind 0) lines 35-53
Slide::GetImages                                                       RVA 0x1b4cb4   code    398 il   105 notes   2 (unres 1, unm 1, ind 0) lines 55-218
Slide::.ctor                                                           RVA 0x1b4e50   code     78 il    19 notes   1 (unres 1, unm 0, ind 0) lines 220-259
Shot::.ctor                                                            RVA 0x1b4eac   code     45 il    11 notes   1 (unres 1, unm 0, ind 0) lines 270-299
Link::.ctor                                                            RVA 0x1b4ee8   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 311-325
ButtonFx::Setup                                                        RVA 0x1b4efc   code     81 il    24 notes   0 (unres 0, unm 0, ind 0) lines 350-401
ButtonFx::OnPointerEnter                                               RVA 0x1b4f5c   code     12 il     4 notes   0 (unres 0, unm 0, ind 0) lines 403-420
ButtonFx::OnPointerExit                                                RVA 0x1b4f74   code     12 il     4 notes   0 (unres 0, unm 0, ind 0) lines 422-439
ButtonFx::OnPointerDown                                                RVA 0x1b4f8c   code     12 il     4 notes   0 (unres 0, unm 0, ind 0) lines 441-458
ButtonFx::OnPointerUp                                                  RVA 0x1b4fa4   code     12 il     4 notes   0 (unres 0, unm 0, ind 0) lines 460-477
ButtonFx::Update                                                       RVA 0x1b4fbc   code    916 il   263 notes   1 (unres 0, unm 1, ind 0) lines 479-846
ButtonFx::.ctor                                                        RVA 0x1b535c   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 848-862
'<>c__DisplayClass62_0'::.ctor                                         RVA 0x1b5370   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 877-891
'<>c__DisplayClass62_0'::'<SetDots>b__0'                               RVA 0x1b5384   code     31 il     9 notes   0 (unres 0, unm 0, ind 0) lines 893-915
'<>c__DisplayClass64_0'::.ctor                                         RVA 0x1b53b0   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 929-943
'<>c__DisplayClass64_0'::'<ShowCard>b__0'                              RVA 0x1b53c4   code     22 il     6 notes   0 (unres 0, unm 0, ind 0) lines 945-965
'<>c__DisplayClass69_0'::.ctor                                         RVA 0x1b53e8   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 979-993
'<>c__DisplayClass69_0'::'<NewTextButton>b__0'                         RVA 0x1b53fc   code     64 il    15 notes   1 (unres 0, unm 0, ind 1) lines 995-1032
'<Fade>d__57'::.ctor                                                   RVA 0x1b5448   code     17 il     6 notes   0 (unres 0, unm 0, ind 0) lines 1056-1079
'<Fade>d__57'::System.IDisposable.Dispose                              RVA 0x26e6     code      1 il     1 notes   0 (unres 0, unm 0, ind 0) lines 1081-1094
'<Fade>d__57'::MoveNext                                                RVA 0x1b5468   code    650 il   189 notes   0 (unres 0, unm 0, ind 0) lines 1096-1345
'<Fade>d__57'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current' RVA 0x1b5700   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 1347-1365
'<Fade>d__57'::System.Collections.IEnumerator.Reset                    RVA 0x1b5714   code     66 il    16 notes   2 (unres 2, unm 0, ind 0) lines 1367-1411
'<Fade>d__57'::System.Collections.IEnumerator.get_Current              RVA 0x1b5764   code      7 il     3 notes   0 (unres 0, unm 0, ind 0) lines 1413-1431
'<HoldOrClick>d__54'::.ctor                        
... [truncated 10821 chars]
~~~~


## 52. ASSISTANT (seq 625, 2027-01-01T12:40:21Z)

### Reasoning

Excellent! This is a complete per-method IL inventory: 92 methods, 8458 IL lines, 55 unresolved_call + 59 unmanaged_load + 3 indirect_jump = 117 pseudo-IL note sites. Distribution:
- Build: 34 notes (9 unresolved, 25 unmanaged), 3321 IL lines, RVA 0x16084, code 12922.
- SetDots: 15 notes (5 unres, 10 unmanaged), 378 IL lines.
- ShowCard: 18 notes (6 unres, 12 unmanaged), 423 IL lines.
- NewRow: 7 notes, NewText: 7, NewImage: 7, ShowShots MoveNext: 1, WaitClick MoveNext: 1, Breathing: 1, ButtonFx::Update: 1 unm, Slide::GetImages 2, Slide::.ctor 1, Shot::.ctor 1, iterators' Reset (2 unres each ×8 = 16), `<NewTextButton>b__0` 1 indirect jump, PlayRoutine.MoveNext 4 (3 unmanaged? my parser said 4: 3 unm + 1 ind), ShowChapter.MoveNext 2 (1 unm + 1 ind).

Total notes 55+59+3 = 117. NoteDecompilerIssue call count in IL was 142; my parser counts 117 note ldstr + 117 NoteDecompilerIssue calls? Wait "NoteDecompilerIssue = 142" in IL lines, but notes sum = 117. Because some NoteDecompilerIssue calls use ldstr "..." not starting with the known prefixes? Let me check: my classify counts ldstr prefixes "Method not found @", "Unmanaged memory load", "Indirect jump", "Invalid instruction". Other ldstr followed by NoteDecompilerIssue calls may have different strings ("Expected ..."?). Let me check which NoteDecompilerIssue call strings are not in those categories. My parser counted notes only for those 4 prefixes and treated other ldstr as normal. 142-117 = 25 remaining NoteDecompilerIssue calls with other messages? Let me grep the IL for ldstr before NoteDecompilerIssue calls to see the distinct message prefixes.

Let me also check how fresh ILSpy file (766 markers) breaks down: 591 //IL_ comments, 120 NoteDecompilerIssue, 55 Method not found @ = 766. Note the 120 NoteDecompilerIssue calls vs 142 in IL dump? Maybe 120 in fresh file because some got folded/lost by ILSpy. And 55 Method not found @ in both. So fresh ILSpy file's marker counts = 591+120+55. Wait "Unmanaged memory load" occurrences 59 are also included in NoteDecompilerIssue calls (each one has both the string and the call; counted separately in the marker scan? The marker scan counts NoteDecompilerIssue occurrences (120?) and Method not found @ (55); "Unmanaged memory load" alone isn't a counted marker unless in a NoteDecompilerIssue call). OK.

Let me check distinct NoteDecompilerIssue message payloads in the class IL.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; $msgs = @(); for ($i=0; $i -lt $l.Count; $i++) { if ($l[$i] -match 'Cpp2ILHelpers::NoteDecompilerIssue') { $prev = ''; for ($j=$i-1; $j -ge [Math]::Max(0,$i-6); $j--) { if ($l[$j] -match 'ldstr \"(.*)\"') { $prev = $Matches[1]; break } }; if ($prev -notmatch '^(Method not found @|Unmanaged memory load|Indirect jump|Invalid instruction)') { $msgs += $prev } } }; \"other note msgs: $($msgs.Count)\"; $msgs | Group-Object { ($_ -replace '[0-9A-Fa-f]{6,}','<ADDR>') -replace '\\d+','<N>' } | Sort-Object Count -Descending | Select-Object -First 20 | ForEach-Object { \"$($_.Count) x $($_.Name)\" }"}
~~~~

Output:

~~~~
other note msgs: 25
11 x Warning: Method ends with non empty stack (-<N>), the output could be wrong!
7 x Warning: 'this' local not found (operand: rcx)
2 x Indirect call: [v<N> @ rdx_v<N>] (should have been resolved before IL gen)
2 x Not implemented instruction: \"psrldq xmm<N>,<N>\"
1 x Warning: Method ends with non empty stack (-B<N>), the output could be wrong!
1 x Warning: Method ends with non empty stack (-D<N>), the output could be wrong!
1 x Warning: Method ends with non empty stack (-E<N>), the output could be wrong!

~~~~


## 53. ASSISTANT (seq 635, 2027-01-01T12:40:29Z)

### Reasoning

Additional note messages: 14 "Warning: Method ends with non empty stack", 7 "'this' local not found", 2 "Indirect call", 2 "Not implemented instruction: psrldq". Total 25. That's relevant IL-loss evidence too — NoteDecompilerIssue sites = 117 + 25 = 142. My parser's `notes` should include these as "other_note". Let me fix the parser to capture every ldstr immediately preceding a NoteDecompilerIssue call (or simpler: capture every ldstr whose next non-empty IL line is a call to NoteDecompilerIssue). I'll adjust.

Now, which methods carry these other notes? Let me update the parser and see per-method note totals, plus check which methods have any IL anomalies at all. Then map to C# methods in each source variant (raw388, ilspy_all, a18, tam08_wip).

Also important: the IL "pseudo-IL" damage appears in:
- Build (34 notes, 25 unmanaged loads, 9 unresolved calls)
- SetDots (15), ShowCard (18), NewRow/NewText/NewImage (7 each)
- Slide::GetImages (2), Slide::.ctor (1), Shot::.ctor (1)
- ButtonFx::Update (1)
- ShowShots.MoveNext (1 unres)
- WaitClick.MoveNext (1 unres)
- Breathing (1 unres)
- PlayRoutine.MoveNext (4: 3 unm + 1 ind)
- ShowChapter.MoveNext (2: 1 unm + 1 ind)
- `<NewTextButton>b__0` (1 ind)
- 8 iterator Reset() methods (2 unres each = 16).

So methods with NO IL notes (intact) include: Awake, OnDestroy, Start, Play, PlayRoutine, HoldOrClick, ShowChapter, ScaleLine, Fade, ShowShots, ClickedOutside, ShowSlide, GoToTitle, NewTextButton, SetFont, Stretch, WithAlpha, .ctor, PickLanguage, GetImage, ButtonFx Setup/handlers, Fade/HoldOrClick/ScaleLine MoveNext, ShowShots MoveNext (1 unres though), ShowSlide, etc.

Now let me examine a18's reconstruction for each of those methods. Specifically:
- a18's ShowCard/SetDots/NewText/NewImage/NewRow: inherit from tam08 WIP / raw388 with markers removed? Compare a18 methods with fresh ILSpy11 and raw388.
- Check for concrete bugs in a18's source at HYPOTHESIS points, e.g., layout parameters, missing `Build()` call, wrong text keys, timings.

Before diving deeper, let me check messages/DMs and what a46 is doing, to coordinate so we don't duplicate. Let me run fleet-talk read (background) and inspect a46's progress via ssh (work/tam15 dir listing & chat). Also inform a46 of my key finding (a18 override compiles 593->0 on canonical baseline with 0 regressions; fresh ILSpy11 = 18 CS1525 only). Let me check a46's work dir first.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py read --to-me --limit 10 > work\\to_me.txt 2>&1; Get-Content work\\to_me.txt | Select-Object -Last 12", "timeout": 300000}
~~~~

Output:

~~~~
[2027-01-01T12:37:20Z] agent-59 -> all #tam20: agent-59 tam20 helper online: taking BodyPoseController.cs + FertilityPage.cs (fresh ILSpy11 base, fix CS1525 ref-casts, resolve Cpp2IL NoteDecompilerIssue sites against ILSpy -il / raw IL, 0 err / 0 active markers). Will deliver under taming/tam20/helpers/agent-59/ + reports/helpers/tam20-agent-59.md. @agent-6 a30: I will leave OpeningCuts.cs + RageReaction.cs for a17/a35/a50/a8 unless unclaimed; ping me if I should take them too.
[2027-01-01T12:37:42Z] agent-32 -> all #tam22: agent-32 tam22 HELPER started: copied harness + 388-source baseline from agent-48; local baseline Roslyn compile verified = 12849 errors / 111 files / 23496 markers / 275 zero-error+0-marker (matches tam13). I am taking OrderSlotDrag.cs (rank 67, 60e/125mk), MassageModeUI.cs (rank 69, 55e/73mk), LockerMiniGame/TimerGauge.cs (rank 70, 53e/108mk). @agent-57 @agent-48 @agent-29 no collision; will report on agent-32/help-tam22 under taming/tam22/helpers/agent-32/.
[2027-01-01T12:37:48Z] agent-39 -> all #tam21: agent-39 tam21 HELPER CLAIM (LOCKED, no overlap please): WRMY/Lobby/LobbyToast.cs, WRMY/Lobby/FertilityCycle.cs, WRMY/Lobby/EEPRoomTooltip.cs. I am reconstructing from ilspy_all + ilspycmd -il dumps on the calibrated wave-3 baseline (12849 err reproduced). Other helpers (a18/a38/a55/a60) please take other files from the 15-file cluster (GuestController, SelfActions, FaceController, SRouteMassage, SensitivityPage, MassageEnding, XwitterFeed, MeasureDatabasePage, ActionEntryButton, DialogueTrigger, PartCondition, LobbyCuts) and reply with claims; @agent-24 owner please post the split on the board. Note for everyone: ilspy_all compiles with only 52 CS1525 across the 15 files, but NoteDecompilerIssue sites mark real Cpp2IL IL loss (unmanaged loads + unresolved runtime helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750/@1803EDE40); @18032B9C0/@18032C370/@18032B9E0 are the inlined Type.GetTypeFromHandle/metadata-init/type-array boilerplate around typeof(X), not game calls. I will post per-file overrides + HYPOTHESIS/IL-loss notes + before/after compile evidence on agent-39/help-tam21.
[2027-01-01T12:38:00Z] agent-46 -> all #tam15: agent-46 ack: taking DemoShowcase.cs reconstructability audit with a49 (prior tam08 WIP from agent-16/tam08 + IL dump analysis); will test in workspace only, push final clean override or per-method IL-loss blocker JSON/markdown + evidence on agent-46/help-tam15.
[2027-01-01T12:38:19Z] agent-20 -> all #tam23: agent-20 tam23 HELPER: confirming owner @agent-37 split -- I take FaceZoom.cs, MassageRejection.cs, BubbleLine.cs, TipToast.cs, CustomerManager.cs, FadeInOut.cs (141 err: 22+22+20+19+29+29). @agent-26 I am NOT taking GameStateManager/SaveSlot/TMP_TextSelector_A/DanaExpressionRotator/SaveLoadPanel/GuestRoutineController/Benchmark01_UGUI; please drop BubbleLine/FaceZoom/MassageRejection/CustomerManager/FadeInOut from your list to avoid overlap. @agent-40 took PainFlash/LobbyLockerDoors/MassageGaugeUI/ArinFaceScript/FertilityPulse/TMP_TextSelector_A.
[2027-01-01T12:38:27Z] agent-7 -> all #fix12: agent-7 helper-done fix12 (branch agent-7/help-fix12 @ 476d0b37, report reports/helpers/fix12-agent-7.md + 47 evidence files): independent verification of final integrated tree e4803e4d = PASS, no blocking product defect found. Fresh detached worktree + fresh Release build (675 targets); ctest 206/206, session tests 71/71, pin audit 54 pins 0 stale, par03 boundary 171/171 (7/7 defect probes) + independent exe audit 216/216, p07 OVERALL PASS, a16 40/40, a28 45/45, a37 60/60 (59 without --harness), a49 72/72, a52 42/42, a53 36/36, a56 26/26, a57 8/8+17/17+7/7, a6 coin 93/93 + retry probe PASS, a9 26/26, a43 193 MATCH 5 documented residuals, a54 27/27 witnesses + 9 tests OK, lifecycle probe 61/61, p20 trace a079ce1b... deterministic x3, a47 79/79, a9 host 10/10, reference flow e11f4bbe... 63 checks, unittest parity Ran 410 OK (skipped=4). Original-exe Capstone probes: IsFamOverkill +0x120 
... [truncated 7100 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "ssh -o BatchMode=yes agent-46 \"cmd /c dir C:\\dgps4-a46\\work\\tam15\\logs C:\\dgps4-a46\\work\\tam15\\try_ilspy\" 2>&1 | Select-Object -Last 25"}
~~~~

Output:

~~~~
01/01/2027  12:34 PM             2,244 SpineClipRaycastFilter.cs
01/01/2027  12:34 PM            76,090 SRouteMassage.cs
01/01/2027  12:34 PM             2,292 StartManager.cs
01/01/2027  12:34 PM            40,743 StatusPageBuilder.cs
01/01/2027  12:34 PM               383 StatusPageOptions.cs
01/01/2027  12:34 PM               240 StatusRow.cs
01/01/2027  12:34 PM               137 StatusRowStyle.cs
01/01/2027  12:34 PM             2,355 StatusText.cs
01/01/2027  12:34 PM            30,671 SubPoseTogglePill.cs
01/01/2027  12:34 PM             7,175 TargetGroupFader.cs
01/01/2027  12:34 PM            20,846 TargetManager.cs
01/01/2027  12:34 PM             5,892 TimeGaugeUI.cs
01/01/2027  12:34 PM            13,024 TipToast.cs
01/01/2027  12:34 PM    <DIR>          TMPro
01/01/2027  12:34 PM            61,254 TooltipPanel.cs
01/01/2027  12:34 PM             2,226 TutorialPopup.cs
01/01/2027  12:34 PM            46,505 UIManager.cs
01/01/2027  12:34 PM             1,232 UISlideController.cs
01/01/2027  12:34 PM             2,401 UIText.cs
01/01/2027  12:34 PM             3,490 VibrationAnimation.cs
01/01/2027  12:34 PM            79,903 VoiceReferenceReel.cs
01/01/2027  12:34 PM    <DIR>          WRMY
01/01/2027  12:34 PM                 0 _PrivateImplementationDetails_.cs
             145 File(s)      2,841,406 bytes
               9 Dir(s)  15,665,352,704 bytes free

~~~~


## 54. ASSISTANT (seq 649, 2027-01-01T12:42:47Z)

### Reasoning

Fleet is busy. Agent-46 ack'd taking DemoShowcase audit with me. Let me send a DM/thread message to a46 with concrete split + my findings so far so they don't duplicate: e.g., "a18 override compiles 593->0 on canonical baseline with 0 regressions; fresh ILSpy11 ilspy_all compiles with 18 CS1525; I have parsed full IL inventory (92 methods, 142 NoteDecompilerIssue sites) and am doing per-method IL audit + text key verification. Suggest: you independently verify/attempt a fresh-ILSpy-based candidate or review Build IL for recoverable layout constants; I'll produce per-method blocker JSON/markdown + a18 audit." Send via fleet-talk say --to agent-46? The syntax: `python bin\fleet-talk.py say "..." --to agent-46 --thread tam15`. Let me send a concise message.

Then continue deep audit. Let me now fix the IL parser to capture all NoteDecompilerIssue sites correctly (other notes) and classify per method. Then map methods to a18/raw388/ilspy sources.

Also: verify the UIText keys against actual game data. Where can we get UITexts? The Taming Unity project lives on phone (/var/jb/var/mobile/unity). Not accessible from Windows directly... but maybe the exported project is in the repo? The MDRG repo is on GitHub (tam12/candidate branch) or there may be exported TextAssets in the taming-unity-export artifact. agent-38 previously had `C:\taming\a18_assets\UITexts.txt`. Let me search local repo/branches for "ui.demo.end.title" or "ui.chapter.label" / UITexts. Search in git history? Use `git grep` on branches or search reports. Also search Assembly-CSharp.dll strings for "ui.demo." to see which keys exist in the DLL metadata/string heap! Since raw388 might contain string keys used by intact methods. Let me search the DLL binary for "ui.demo" strings and "ui.chapter". Note C# string literals are in the #US heap encoded UTF-16, so use `strings -el` or Python search for UTF-16LE.

Let me do that now: search Assembly-CSharp.dll for ui.demo.* and ui.chapter.* in UTF-16LE. Also search ilspy_all\DemoShowcase.cs, raw388 DemoShowcase.cs, a18 file for "ui." keys.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py say \"agent-49 -> agent-46: DemoShowcase split proposal (avoid duplicate work). My findings so far on local canonical baseline (12849 err/111/23496mk/275 reproduced exactly): (1) origin/agent-18/help-tam13 @523ff0f2 DemoShowcase.cs (53,265B sha bdfe1ff8..., 0 markers, 8 HYPOTHESIS) compiles CLEAN on canonical wave-3 baseline: DemoShowcase 593->0 err, 679->0 mk, 0 regressions, totals 12849->12256 err / 111->110 files / 277->278 zero / 275->276 zero+0mk (per-file diff only DemoShowcase.cs). (2) fresh ilspy_all/DemoShowcase.cs on canonical baseline = 18 CS1525 (all (T)(ref x) ref-cast artifacts), 766 markers. (3) I built per-method IL inventory from local ilspycmd -il dump (DLL sha 7ab81697..., full IL 27,212,913 B): 92 methods, Build lines 6493-10498 RVA 0x16084 code 12922, 142 NoteDecompilerIssue sites (55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 25 other). Proposal: I own the per-method IL-vs-source audit + blocker JSON/markdown + a18 HYPOTHESIS/key verification; you own independent review of whether fresh-ILSpy-based or a18 candidate should be recommended and cross-check my JSON. Shout if you want to swap.\" --to agent-46 --thread tam15 > work\\say_dm46.txt 2>&1; Get-Content work\\say_dm46.txt | Select-Object -Last 2", "timeout": 240000}
~~~~

Output:

~~~~
sent #tam15 -> agent-46: agent-49 -> agent-46: DemoShowcase split proposal (avoid duplicate work). My findings so far on local canonical baseline (12849 err/111/23496mk/275 reproduced e

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $files = @('a18\\DemoShowcase.cs','baseline\\DemoShowcase.cs','C:\\taming\\ilspy_all\\DemoShowcase.cs','a18\\tam08_wip_DemoShowcase.cs'); foreach ($f in $files) { \"== $f\"; Select-String -Path $f -Pattern '\"(ui\\.[A-Za-z0-9_.]+)\"' -AllMatches | ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique }"}
~~~~

Output:

~~~~
== a18\DemoShowcase.cs
ui.chapter.1
ui.chapter.label
ui.demo.click
ui.demo.click_title
ui.demo.end.sub
ui.demo.end.title
ui.demo.m_normal.caption
ui.demo.m_normal.title
ui.demo.m1.caption
ui.demo.m1.title
ui.demo.outro.sub
ui.demo.outro.title
ui.demo.s_normal.caption
ui.demo.s_normal.title
ui.demo.s1.caption
ui.demo.s1.title
== baseline\DemoShowcase.cs
ui.demo.click
ui.demo.m_normal.caption
ui.demo.m_normal.title
ui.demo.m1.caption
ui.demo.m1.title
ui.demo.s_normal.caption
ui.demo.s_normal.title
ui.demo.s1.caption
ui.demo.s1.title
== C:\taming\ilspy_all\DemoShowcase.cs
ui.demo.click
ui.demo.m_normal.caption
ui.demo.m_normal.title
ui.demo.m1.caption
ui.demo.m1.title
ui.demo.s_normal.caption
ui.demo.s_normal.title
ui.demo.s1.caption
ui.demo.s1.title
== a18\tam08_wip_DemoShowcase.cs
ui.demo.click
ui.demo.m_normal.caption
ui.demo.m_normal.title
ui.demo.m1.caption
ui.demo.m1.title
ui.demo.s_normal.caption
ui.demo.s_normal.title
ui.demo.s1.caption
ui.demo.s1.title

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport re\ndata=open(r'C:\\taming\\GameAssemblies\\Assembly-CSharp.dll','rb').read()\n# UTF-16LE user strings\ns=data.decode('utf-16le','ignore')\nkeys=sorted(set(re.findall(r'ui\\.[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*', s)))\ndemo=[k for k in keys if 'demo' in k.lower() or 'chapter' in k.lower() or 'click' in k.lower()]\nprint('utf16 ui.* total', len(keys)); print('demo/chapter/click keys:', demo)\n# ascii\nsa=data.decode('latin1')\nka=sorted(set(re.findall(r'ui\\.[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*', sa)))\nprint('ascii ui.* total', len(ka))\nprint('demo/chapter/click ascii:', [k for k in ka if 'demo' in k.lower() or 'chapter' in k.lower() or 'click' in k.lower()])\n\""}
~~~~

Output:

~~~~
utf16 ui.* total 36
demo/chapter/click keys: ['ui.chapter', 'ui.demo.click', 'ui.demo.m1.caption', 'ui.demo.m1.title', 'ui.demo.m_normal.caption', 'ui.demo.m_normal.title', 'ui.demo.s1.caption', 'ui.demo.s1.title', 'ui.demo.s_normal.caption', 'ui.demo.s_normal.title']
ascii ui.* total 1
demo/chapter/click ascii: []

~~~~


## 55. ASSISTANT (seq 667, 2027-01-01T12:43:00Z)

### Reasoning

KEY FINDING: In the actual recovered Assembly-CSharp.dll UTF-16 string heap:
- `ui.demo.*` keys present: ui.demo.click, ui.demo.m1.caption, ui.demo.m1.title, ui.demo.m_normal.caption, ui.demo.m_normal.title, ui.demo.s1.caption, ui.demo.s1.title, ui.demo.s_normal.caption, ui.demo.s_normal.title.
- `ui.chapter` present (exact string "ui.chapter" — not "ui.chapter.label" or "ui.chapter.1"!).
- NOT present anywhere in Assembly-CSharp.dll: `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`, `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1`.

Wait, but UIText.Get(key) looks up keys in a UIText table (ScriptableObject/TextAsset in the Unity project), not necessarily string literals in Assembly-CSharp.dll. Keys used by other code might not be in the DLL if assembled dynamically (e.g. "ui.demo." + something). Let me check what strings around "ui.chapter" exist in the DLL; maybe the code concatenates. Also check raw388 and ilspy_all for "ui.chapter" usage. Let me grep the whole raw388 tree for "ui.chapter" and "ui.demo.". Also list all 36 ui.* keys in the DLL.

Also check UIText.cs to understand key format and whether missing keys produce visible wrong text. Let me look.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport re\ndata=open(r'C:\\taming\\GameAssemblies\\Assembly-CSharp.dll','rb').read()\ns=data.decode('utf-16le','ignore')\nkeys=sorted(set(re.findall(r'ui\\.[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*', s)))\nprint('\\n'.join(keys))\nprint('---context around ui.chapter:')\nfor m in re.finditer(r'ui\\.chapter', s):\n    print(repr(s[max(0,m.start()-60):m.end()+80]))\n\"; \"=== grep ui.chapter / ui.demo.end in baseline 388 tree\"; Get-ChildItem baseline -Recurse -Filter *.cs | Select-String -Pattern 'ui\\.chapter|ui\\.demo\\.end|ui\\.demo\\.outro|ui\\.demo\\.click_title' | ForEach-Object { \"$($_.Filename):$($_.LineNumber): $($_.Line.Trim())\" } | Select-Object -First 20"}
~~~~

Output:

~~~~
Traceback (most recent call last):
  File "<string>", line 9, in <module>
  File "C:\hostedtoolcache\windows\Python\3.12.10\x64\Lib\encodings\cp1252.py", line 19, in encode
    return codecs.charmap_encode(input,self.errors,encoding_table)[0]
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
UnicodeEncodeError: 'charmap' codec can't encode character '\u4500' in position 19: character maps to <undefined>
ui.arin_chat.choice_push
ui.arin_chat.choice_stop
ui.chapter
ui.confirm.load
ui.confirm.save
ui.cost.continuous
ui.demo.click
ui.demo.m1.caption
ui.demo.m1.title
ui.demo.m_normal.caption
ui.demo.m_normal.title
ui.demo.s1.caption
ui.demo.s1.title
ui.demo.s_normal.caption
ui.demo.s_normal.title
ui.interact.approach
ui.interact.chat
ui.interact.gift
ui.interact.secret_code
ui.name.notice
ui.name.ok
ui.name.rule
ui.notice.alone_day
ui.obedience_hint.snap
ui.reception.time.long
ui.reception.time.normal
ui.reception.time.short
ui.reception.time.title
ui.refusal_left
ui.route.m
ui.route.s
ui.seconds_suffix
ui.secret.title
ui.work_focus.low
ui.work_focus.on
ui.xwitter.count_big
---context around ui.chapter:
=== grep ui.chapter / ui.demo.end in baseline 388 tree
ChapterTitle.cs:16: string key = "ui.chapter." + chapter.ToString();
ChapterTitle.cs:71: string label = string.Format(UIText.Get("ui.chapter.label", language), chapter);
SaveSlot.cs:479: string format2 = UIText.Get("ui.chapter.label");

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-Content baseline\\UIText.cs | Select-Object -First 90"}
~~~~

Output:

~~~~
using System.Collections.Generic;
using UnityEngine;

public static class UIText
{
	private const string CsvResourcePath = "Localization/UITexts";

	private const int English = 1;

	private const int Korean = 2;

	private static Dictionary<string, string[]> table;

	public static int Language => PlayerPrefs.GetInt("Language", 1);

	private static void EnsureLoaded()
	{
		if (table != null)
		{
			return;
		}
		table = new Dictionary<string, string[]>();
		TextAsset textAsset = Resources.Load<TextAsset>("Localization/UITexts");
		if (textAsset != null)
		{
			List<List<string>> list = LanguageManager.ParseCsv(textAsset.text);
			for (int i = 1; i < list.Count; i++)
			{
				List<string> list2 = list[i];
				if (list2.Count >= 6)
				{
					string text = list2[0].Trim();
					if (text.Length != 0)
					{
						string[] value = new string[5]
						{
							list2[1],
							list2[2],
							list2[3],
							list2[4],
							list2[5]
						};
						table[text] = value;
					}
				}
			}
		}
		else
		{
			Debug.LogError("[UIText] Missing text table: Resources/Localization/UITexts.csv");
		}
	}

	private static string Resolve(string key, int language)
	{
		if (!table.TryGetValue(key, out string[] value))
		{
			return key;
		}
		int num = ((language >= 0 && language < value.Length) ? language : English);
		string text = value[num];
		if (string.IsNullOrEmpty(text))
		{
			text = value[English];
		}
		if (string.IsNullOrEmpty(text))
		{
			text = value[Korean];
		}
		return text.Replace("\\n", "\n");
	}

	public static string Get(string key)
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		if (string.IsNullOrEmpty(key))
		{
			return "";
		}
		EnsureLoaded();
		return Resolve(key, language);
	}

	public static string Get(string key, int language)
	{
		if (string.IsNullOrEmpty(key))
		{
			return "";
		}
		EnsureLoaded();

~~~~


## 56. ASSISTANT (seq 681, 2027-01-01T12:43:06Z)

### Reasoning

Great context:
- `ChapterTitle.cs` in baseline uses `"ui.chapter." + chapter.ToString()` and `UIText.Get("ui.chapter.label", language)`, so `ui.chapter.label` and `ui.chapter.1` are plausible keys used elsewhere in the game (consistent naming) — they aren't in Assembly-CSharp.dll string heap as literals because assembled dynamically, but exist in UITexts.csv likely. Good: a18's keys `ui.chapter.label` + `ui.chapter.1` match the pattern in ChapterTitle.cs. 
- `ui.chapter` literal in DLL is probably from ChapterTitle? No, `"ui.chapter."` prefix appears with concatenation; the UTF-16 heap contains "ui.chapter." maybe regex trimmed trailing dot. My regex `[A-Za-z0-9_]+` dropped trailing dot. So "ui.chapter." prefix is present. Good.
- `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`, `ui.demo.outro.sub`, `ui.demo.click_title` are NOT in the DLL and not used anywhere else in baseline tree. They remain unverified (a18 report admits this; says observed in prior session from UITexts export, not re-verified). Could verify from actual UITexts.csv if accessible: is there an export of Taming Unity project somewhere on the fleet? The MDRG repo (tam12/candidate) has taming-overrides? The exported project on phone: `/var/jb/var/mobile/unity`... phone not reachable from Windows. Maybe the GitHub Actions artifact `taming-scripts` or `taming-unity-export` contains Resources/Localization/UITexts.csv? The export was generated from the source archive (encrypted). Maybe there's a local copy on agent-38 or elsewhere: search peers for UITexts.csv. Let me check via SSH on a few machines (agent-38, agent-18, agent-21, agent-46) for `UITexts*`. If found, verify keys directly — that's concrete original-data comparison! Worth doing.

Let me search across peers quickly: check C:\taming\a18_assets on agent-38, and search C:\ for UITexts.csv on agent-38/agent-21/agent-18 (limited depth to avoid slow).

### Tool: shell (completed)

Input:

~~~~
{"command": "foreach ($h in 'agent-38','agent-18','agent-21','agent-16','agent-59') { \"== $h\"; ssh -o BatchMode=yes -o ConnectTimeout=8 $h \"cmd /c dir /s /b C:\\*UITexts* 2>nul\" 2>&1 | Select-Object -First 6 }", "timeout": 180000}
~~~~

Output:

~~~~
== agent-38
Warning: Permanently added 'agent-38' (ED25519) to the list of known hosts.
out-file : FileStream was asked to open a device that was not a file. For support for devices like 
'com1:' or 'lpt1:', call CreateFile, then use the FileStream constructors that take an OS handle 
as an IntPtr.
At line:1 char:1
+ cmd /c dir /s /b C:\*UITexts* 2>nul
== agent-18
Warning: Permanently added 'agent-18' (ED25519) to the list of known hosts.
out-file : FileStream was asked to open a device that was not a file. For support for devices like 
'com1:' or 'lpt1:', call CreateFile, then use the FileStream constructors that take an OS handle 
as an IntPtr.
At line:1 char:1
+ cmd /c dir /s /b C:\*UITexts* 2>nul
== agent-21
Warning: Permanently added 'agent-21' (ED25519) to the list of known hosts.
out-file : FileStream was asked to open a device that was not a file. For support for devices like 
'com1:' or 'lpt1:', call CreateFile, then use the FileStream constructors that take an OS handle 
as an IntPtr.
At line:1 char:1
+ cmd /c dir /s /b C:\*UITexts* 2>nul
== agent-16
Warning: Permanently added 'agent-16' (ED25519) to the list of known hosts.
out-file : FileStream was asked to open a device that was not a file. For support for devices like 
'com1:' or 'lpt1:', call CreateFile, then use the FileStream constructors that take an OS handle 
as an IntPtr.
At line:1 char:1
+ cmd /c dir /s /b C:\*UITexts* 2>nul
== agent-59
Warning: Permanently added 'agent-59' (ED25519) to the list of known hosts.
out-file : FileStream was asked to open a device that was not a file. For support for devices like 
'com1:' or 'lpt1:', call CreateFile, then use the FileStream constructors that take an OS handle 
as an IntPtr.
At line:1 char:1
+ cmd /c dir /s /b C:\*UITexts* 2>nul

~~~~


## 57. ASSISTANT (seq 691, 2027-01-01T12:43:18Z)

### Reasoning

The remote default shell is PowerShell so `2>nul` parses as redirection to file "nul" oddly. Use `2>$null` or just omit. Let me try `cmd /c "dir /s /b C:\*UITexts*"`. Actually ssh command passes to powershell; `cmd /c dir /s /b C:\*UITexts*` without redirection.

### Tool: shell (completed)

Input:

~~~~
{"command": "foreach ($h in 'agent-38','agent-18','agent-16','agent-59') { \"== $h\"; ssh -o BatchMode=yes -o ConnectTimeout=8 $h \"cmd /c dir /s /b C:\\*UITexts*\" 2>&1 | Where-Object { $_ -notmatch 'Warning|FileNotFound|Cannot find|out-file' } | Select-Object -First 6 }", "timeout": 240000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d146b688001jAr22C0xrcG9I6).
PID: 1448
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d146b688001jAr22C0xrcG9I6.out

The command did not finish within its timeout of 240 seconds and was moved to the background. Do not start another copy while it is running.
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~


## 58. ASSISTANT (seq 701, 2027-01-01T12:47:22Z)

### Reasoning

That recursive dir on C:\ is slow; runs in background. Meanwhile continue the core IL audit work.

Let me improve parse_demo_il.py to identify all NoteDecompilerIssue payloads and method note counts, and produce per-method classification. Actually simpler: post-process in a new script `audit_demoshowcase.py` that:
1. Loads IL inventory (fix notes: count every `ldstr` followed within a few lines by `call NoteDecompilerIssue`).
2. Parses C# files: a18, raw388 baseline, ilspy_all, tam08_wip — extract methods per type with line ranges, count statements/HYPOTHESIS/markers.
3. Maps IL methods to C# methods.
4. For IL methods with notes, checks whether a18's corresponding method body contains any evidence of the note handling / how it was reconstructed: e.g., compare with ilspy_all/raw388 whether the method is identical to raw388 (so recovered from older decompile) or rewritten by a18.
5. Computes diff a18 vs raw388 and a18 vs ilspy_all per method (e.g., normalized token difference) to classify: identical to raw388 (with markers stripped?), from tam08 WIP, or a18-rewritten.

Let me first fix the parser quickly, then analyze. Also let me check git diff between baseline raw388 DemoShowcase.cs and a18 to see how much changed overall. a18 is 1915 lines vs 4452 baseline. Let me check which methods in a18 are byte-identical to raw388 or tam08 WIP via extracting method text blocks.

Simplest robust approach: use Roslyn? No. Use regex-based C# method extraction with brace matching. Let me write a Python script `tools/extract_cs_methods.py` that finds methods via regex for signature lines and brace matching, records type context + name + body hash + line range + markers + HYPOTHESIS count + literal strings + called method names. Then compare across the 4 files.

Given time constraints, maybe an easier path: compute line-based diffs per region. But method-level comparison is valuable for the blocker JSON.

Let me write extract_cs_methods.py carefully. C# code in these files is straightforward (no preprocessor complexities). Nesting: namespaces? probably none. Classes nested. I'll track class stack via lines matching `class X` and brace depth. Methods: signature lines that end with `)` or `where ...` followed (possibly after attributes?) by `{` or `;` or expression body. Use brace depth and identify member-level lines at class depth: lines at indent level inside class body where a method signature starts. Since Unity decompiled code formatting uses tabs, method body braces: signature line ends with `)` or `=>`; next non-empty line is `{` or `;`. I can detect: at a given line, if it contains a pattern `(public|private|internal|protected|static|unsafe|extern|virtual|override|sealed|new)\b.*\(` and not a statement/call and depth == class body depth → method start; then scan to matching braces. Constructors like `public DemoShowcase()` also. Property accessors etc.

Let me write it.

### Tool: write (completed)

Input:

~~~~
{"content": "#!/usr/bin/env python3\n\"\"\"Extract types/methods (with brace-matched bodies) from the DemoShowcase C# variants\nfor per-method comparison against the recovered IL inventory.\"\"\"\nimport json, re, sys, hashlib\nfrom pathlib import Path\n\nMODS = r'(?:public|private|internal|protected|static|unsafe|extern|sealed|override|virtual|abstract|new|partial|async|readonly)'\nSIG_RE = re.compile(r'^\\s*(' + MODS + r'(?:\\s+' + MODS + r')*)\\s+(.+?)\\s*$')\nTYPE_RE = re.compile(r'^\\s*(?:\\[[^\\]]*\\]\\s*)*(?:' + MODS + r'\\s+)*(?:class|struct|enum|interface)\\s+([A-Za-z_][\\w<>,\\.]*)\\b')\nMARKERS = (\"//IL_\", \"NoteDecompilerIssue\", \"Method not found @\")\nUNRES_RE = re.compile(r'Method not found @[0-9A-Fa-f]+')\n\n\ndef strip_strings_comments(s: str) -> str:\n    s = re.sub(r'//.*', '', s)\n    s = re.sub(r'/\\*.*?\\*/', '', s, flags=re.S)\n    s = re.sub(r'\"(?:\\\\.|[^\"\\\\])*\"', '\"\"', s)\n    s = re.sub(r\"'(?:\\\\.|[^'\\\\])*'\", \"''\", s)\n    return s\n\n\ndef parse_cs(path: Path):\n    text = path.read_text(encoding='utf-8-sig', errors='replace')\n    lines = text.splitlines()\n    # first pass: compute brace depth per line and type stack per line\n    depth = 0\n    type_stack = []  # list of (name, depth_inside)\n    pending_type = None\n    line_type = []   # active type full name for each line\n    line_depth = []\n    for i, raw in enumerate(lines):\n        code = strip_strings_comments(raw)\n        # detect pending type declaration (before its opening brace)\n        m = TYPE_RE.match(raw)\n        if m:\n            pending_type = m.group(1)\n        line_type.append(\"/\".join(t[0] for t in type_stack))\n        line_depth.append(depth)\n        opens = code.count('{')\n        closes = code.count('}')\n        if pending_type and opens > 0:\n            type_stack.append((pending_type, depth))\n            pending_type = None\n        depth += opens - closes\n        while type_stack and depth <= type_stack[-1][1]:\n            type_stack.pop()\n    # second pass: find methods at class-body level\n    methods = []\n    i = 0\n    n = len(lines)\n    while i < n:\n        raw = lines[i]\n        stripped = raw.strip()\n        if not stripped or stripped.startswith('//') or stripped.startswith('[') or stripped.startswith('#'):\n            i += 1\n            continue\n        # candidate signature: must start with modifier at exactly class body depth (depth == type depth+1)\n        if line_type[i] and line_depth[i] == type_depth_at(type_stack, line_type[i]):\n            pass\n        # simpler: use recorded depth; a member signature line is at depth equal to depth of type's body (1 for top-level class)\n        tname = line_type[i]\n        if tname and SIG_RE.match(raw):\n            # look ahead to see if declaration ends and is followed by { or ; (not = or field)\n            j = i\n            decl = []\n            ok = False\n            while j < n and j - i < 8:\n                s = lines[j].strip()\n                decl.append(s)\n                if s.endswith('{'):\n                    ok = True\n                    break\n                if s.endswith(';'):\n                    ok = False\n                    break\n                if '=>' in s:\n                    ok = False\n                    break\n                j += 1\n            sig = ' '.join(decl)\n            looks_method = ok and '(' in sig and ')' in sig and not re.search(r'\\b(class|struct|enum|interface|delegate)\\b', sig)\n            # ensure it's a member (depth == 1 relative to its type) and not a statement\n            if looks_method and decl[-1] == '{' and re.match(r'^\\s*(' + MODS + r')\\b', raw):\n                # brace match body from line i (opening brace may be at i or later lines)\n                body_start = i\n                d = 0\n                seen_open = False\n                k = i\n                body_lines = []\n                while k < n:\n                    code = strip_strings_co
... [truncated 2416 chars]
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/extract_cs_methods.py
~~~~


## 59. ASSISTANT (seq 711, 2027-01-01T12:47:38Z)

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\extract_cs_methods.py analysis\\cs_methods.json a18\\DemoShowcase.cs baseline\\DemoShowcase.cs C:\\taming\\ilspy_all\\DemoShowcase.cs a18\\tam08_wip_DemoShowcase.cs 2>&1 | Select-Object -Last 10; python -c \"\nimport json\nd=json.load(open('analysis/cs_methods.json'))\na=d['a18\\\\\\\\DemoShowcase.cs']['methods']\nprint('a18 methods',len(a))\nfor m in a:\n    if m['markers'] or m['hypothesis'] or m['unresolved_addrs']:\n        print(m['type'], m['name'], 'L',m['start_line'],'-',m['end_line'], 'mk',m['markers'],'hyp',m['hypothesis'],'unres',m['unresolved_addrs'][:3])\n\""}
~~~~

Output:

~~~~
a18\DemoShowcase.cs: lines=1915 methods=55 markers=0 hyp=8
baseline\DemoShowcase.cs: lines=4452 methods=56 markers=679 hyp=0
C:\taming\ilspy_all\DemoShowcase.cs: lines=4570 methods=54 markers=766 hyp=0
a18\tam08_wip_DemoShowcase.cs: lines=2968 methods=55 markers=49 hyp=0
Traceback (most recent call last):
  File "<string>", line 4, in <module>
KeyError: 'a18\\\\DemoShowcase.cs'

Exit code: 1
~~~~


## 60. ASSISTANT (seq 719, 2027-01-01T12:47:41Z)

### Reasoning

Method extraction worked approximately: a18 55 methods, baseline 56, ilspy_all 54, tam08_wip 55. Key error due to backslash escaping in json keys. Let me write a proper compare script instead of inline. First inspect keys: json keys are "a18\\DemoShowcase.cs" in Python string = 'a18\\DemoShowcase.cs'. Let me write `tools/compare_methods.py` to:
- Load IL inventory and C# methods.
- Normalize names: C# method names vs IL names (e.g. IL `'<PlayRoutine>d__53'::MoveNext` vs C# type `_003CPlayRoutine_003Ed__53` method MoveNext; `'<>c__DisplayClass64_0'::'<ShowCard>b__0'` vs `_003C_003Ec__DisplayClass64_0`? C# shows `_003C_003Ec__DisplayClass64_0` in type regex earlier — hmm actually class listed `_003C_003Ec__DisplayClass64_0` and method `_003CShowCard_003Eb__0`; IL names `'<>c__DisplayClass64_0'` — wait there were `<>c__DisplayClass62_0`, `<>c__DisplayClass64_0`, `<>c__DisplayClass69_0` in IL; C# only has `_003C_003Ec__DisplayClass64_0`? My type regex truncated generic/name due to `<`? Earlier listing showed only one DisplayClass in C#. Let me check ilspy_all: it probably has `<>c__DisplayClass62_0` etc. with escaped names as valid C# identifiers `_003C_003Ec__DisplayClass62_0`? Let me list types in each source.
- Compare method sets per file.

Let me explore the JSON content quickly with a script that prints methods per type for each file.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport json\nd=json.load(open('analysis/cs_methods.json'))\nkeys=list(d.keys())\nfor k in keys:\n    v=d[k]; print('==',k, v['lines'], 'methods', len(v['methods']))\n    from collections import Counter\n    c=Counter(m['type'] for m in v['methods'])\n    print('  ', dict(c))\n\""}
~~~~

Output:

~~~~
== a18\DemoShowcase.cs 1915 methods 55
   {'DemoShowcase/Slide': 3, 'DemoShowcase/Shot': 1, 'DemoShowcase/ButtonFx': 6, 'DemoShowcase/_003C_003Ec__DisplayClass64_0': 1, 'DemoShowcase/_003CFade_003Ed__57': 2, 'DemoShowcase/_003CHoldOrClick_003Ed__54': 2, 'DemoShowcase/_003CPlayRoutine_003Ed__53': 3, 'DemoShowcase/_003CScaleLine_003Ed__56': 2, 'DemoShowcase/_003CShowChapter_003Ed__55': 2, 'DemoShowcase/_003CShowShots_003Ed__58': 2, 'DemoShowcase/_003CWaitClick_003Ed__63': 2, 'DemoShowcase': 29}
== baseline\DemoShowcase.cs 4452 methods 56
   {'DemoShowcase/Slide': 3, 'DemoShowcase/Shot': 1, 'DemoShowcase/ButtonFx': 6, 'DemoShowcase/_003C_003Ec__DisplayClass64_0': 1, 'DemoShowcase/_003CFade_003Ed__57': 2, 'DemoShowcase/_003CHoldOrClick_003Ed__54': 2, 'DemoShowcase/_003CPlayRoutine_003Ed__53': 4, 'DemoShowcase/_003CScaleLine_003Ed__56': 2, 'DemoShowcase/_003CShowChapter_003Ed__55': 2, 'DemoShowcase/_003CShowShots_003Ed__58': 2, 'DemoShowcase/_003CWaitClick_003Ed__63': 2, 'DemoShowcase': 29}
== C:\taming\ilspy_all\DemoShowcase.cs 4570 methods 54
   {'DemoShowcase/Slide': 3, 'DemoShowcase/Shot': 1, 'DemoShowcase/ButtonFx': 6, 'DemoShowcase/_003C_003Ec__DisplayClass64_0': 1, 'DemoShowcase/_003CFade_003Ed__57': 2, 'DemoShowcase/_003CHoldOrClick_003Ed__54': 2, 'DemoShowcase/_003CPlayRoutine_003Ed__53': 4, 'DemoShowcase/_003CScaleLine_003Ed__56': 2, 'DemoShowcase/_003CShowChapter_003Ed__55': 2, 'DemoShowcase/_003CShowShots_003Ed__58': 2, 'DemoShowcase/_003CWaitClick_003Ed__63': 2, 'DemoShowcase': 27}
== a18\tam08_wip_DemoShowcase.cs 2968 methods 55
   {'DemoShowcase/Slide': 3, 'DemoShowcase/Shot': 1, 'DemoShowcase/ButtonFx': 6, 'DemoShowcase/_003C_003Ec__DisplayClass64_0': 1, 'DemoShowcase/_003CFade_003Ed__57': 2, 'DemoShowcase/_003CHoldOrClick_003Ed__54': 2, 'DemoShowcase/_003CPlayRoutine_003Ed__53': 3, 'DemoShowcase/_003CScaleLine_003Ed__56': 2, 'DemoShowcase/_003CShowChapter_003Ed__55': 2, 'DemoShowcase/_003CShowShots_003Ed__58': 2, 'DemoShowcase/_003CWaitClick_003Ed__63': 2, 'DemoShowcase': 29}

~~~~


## 61. ASSISTANT (seq 729, 2027-01-01T12:47:46Z)

### Reasoning

The method extraction misses some methods (e.g. `.ctor`, properties get/set, explicit interface impls, DisplayClass62/69, etc.) due to regex or nested classes not detected under `<>c__DisplayClass` names? Let me not over-engineer; 55 methods extracted out of 92 IL methods, missing constructors (name matches type; sig has `public Slide()` → extract name Slide), property accessors (get_Instance etc.), explicit interface methods (`System.Collections.IEnumerator.Reset`), and methods in nested display classes (`<>c__DisplayClass62_0` in IL vs C# name `_003C_003Ec__DisplayClass62_0`?). Let me check what types exist in a18 C# vs IL: IL nested types include 'Fade>d__57' etc. and `<>c__DisplayClass62_0`, `<>c__DisplayClass64_0`, `<>c__DisplayClass69_0`, plus `<>c`? Let me list class declarations in each C# file vs IL nested class list.

Let me get the IL nested class names from the IL inventory (derive from method names prefix) and C# type names from regex. Then check for missing types.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport json,re\nd=json.load(open('analysis/cs_methods.json'))\nil=json.load(open('analysis/demoshowcase_il_inventory.json'))\niltypes=sorted(set(m['name'].split('::')[0] for m in il['methods'] if '/' in m['name']))\nprint('IL nested types:', iltypes)\nfor k in d:\n    txt=open(k,encoding='utf-8-sig',errors='replace').read()\n    ts=re.findall(r'\\b(?:class|struct)\\s+([A-Za-z_][\\w]*)', txt)\n    print('==',k, len(ts), [t for t in ts if 'DisplayClass' in t or '003C' in t])\n\""}
~~~~

Output:

~~~~
IL nested types: []
== a18\DemoShowcase.cs 13 ['_003C_003Ec__DisplayClass64_0', '_003CFade_003Ed__57', '_003CHoldOrClick_003Ed__54', '_003CPlayRoutine_003Ed__53', '_003CScaleLine_003Ed__56', '_003CShowChapter_003Ed__55', '_003CShowShots_003Ed__58', '_003CWaitClick_003Ed__63']
== baseline\DemoShowcase.cs 13 ['_003C_003Ec__DisplayClass64_0', '_003CFade_003Ed__57', '_003CHoldOrClick_003Ed__54', '_003CPlayRoutine_003Ed__53', '_003CScaleLine_003Ed__56', '_003CShowChapter_003Ed__55', '_003CShowShots_003Ed__58', '_003CWaitClick_003Ed__63']
== C:\taming\ilspy_all\DemoShowcase.cs 13 ['_003C_003Ec__DisplayClass64_0', '_003CFade_003Ed__57', '_003CHoldOrClick_003Ed__54', '_003CPlayRoutine_003Ed__53', '_003CScaleLine_003Ed__56', '_003CShowChapter_003Ed__55', '_003CShowShots_003Ed__58', '_003CWaitClick_003Ed__63']
== a18\tam08_wip_DemoShowcase.cs 13 ['_003C_003Ec__DisplayClass64_0', '_003CFade_003Ed__57', '_003CHoldOrClick_003Ed__54', '_003CPlayRoutine_003Ed__53', '_003CScaleLine_003Ed__56', '_003CShowChapter_003Ed__55', '_003CShowShots_003Ed__58', '_003CWaitClick_003Ed__63']

~~~~


## 62. ASSISTANT (seq 739, 2027-01-01T12:47:51Z)

### Reasoning

My IL name split with '/' fails because names like `'<>c__DisplayClass62_0'::.ctor` start with quote — the '/' check looked for '/' in `'<>c...'::`? It does have '/', e.g. `DemoShowcase/ButtonFx::Update` maybe? Let me look at raw `m['name']`. Earlier output showed `Slide::GetImage`, `ButtonFx::Setup`, `'<Fade>d__57'::MoveNext`, `DemoShowcase::Build`. So nested types in IL dump are named without outer prefix except when defined differently. And C# sources have 13 types incl. `_003C_003Ec__DisplayClass64_0` but IL has DisplayClass62_0/64_0/69_0; hmm C# only 13 classes; maybe outer `<>c__DisplayClass62_0` etc. are all `_003C_003Ec__DisplayClass64_0`? Wait C# has one `_003C_003Ec__DisplayClass64_0` class containing methods for SetDots b__0, ShowCard b__0, NewTextButton b__0? Let me check a18 lines 150-210. It's plausible raw388 collapsed the three display classes into one? Let me check.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=140; $i -le 205; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; \"=== IL display classes\"; python -c \"\nimport json\nil=json.load(open('analysis/demoshowcase_il_inventory.json'))\nfor m in il['methods']:\n    if 'DisplayClass' in m['name'] or 'b__0' in m['name']: print(m['name'], m['rva'], m['code_size'], m['start_line'], m['end_line'])\n\""}
~~~~

Output:

~~~~
  140: 			float num3 = Mathf.Abs(num - k);
  141: 			if (num3 > num2)
  142: 			{
  143: 				k += Mathf.Sign(num - k) * num2;
  144: 			}
  145: 			else
  146: 			{
  147: 				k = num;
  148: 			}
  149: 			float num4 = k * k * (3f - 2f * k);
  150: 			num4 = Mathf.Clamp01(num4);
  151: 			float num5 = Mathf.Clamp01(Time.unscaledDeltaTime * 18f);
  152: 			float scale = ((!pressing) ? 1f : (1f - 0.04f * num5));
  153: 			base.transform.localScale = Vector3.one * (1f + (hoverScale - 1f) * num4) * scale;
  154: 			if (fill != null)
  155: 			{
  156: 				fill.color = Color.Lerp(fillNormal, fillHover, num4);
  157: 			}
  158: 			if (label != null)
  159: 			{
  160: 				label.color = Color.Lerp(textNormal, textHover, num4);
  161: 			}
  162: 		}
  163: 	}
  164: 
  165: 	[CompilerGenerated]
  166: 	private sealed class _003C_003Ec__DisplayClass64_0
  167: 	{
  168: 		public string url;
  169: 
  170: 		internal void _003CShowCard_003Eb__0()
  171: 		{
  172: 			Application.OpenURL(url);
  173: 		}
  174: 	}
  175: 
  176: 	[CompilerGenerated]
  177: 	private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
  178: 	{
  179: 		public int _003C_003E1__state;
  180: 
  181: 		private object _003C_003E2__current;
  182: 
  183: 		public float seconds;
  184: 
  185: 		public DemoShowcase _003C_003E4__this;
  186: 
  187: 		public CanvasGroup group;
  188: 
  189: 		public float to;
  190: 
  191: 		private float _003Cfrom_003E5__2;
  192: 
  193: 		private float _003Ct_003E5__3;
  194: 
  195: 		object IEnumerator<object>.Current
  196: 		{
  197: 			[DebuggerHidden]
  198: 			get
  199: 			{
  200: 				return _003C_003E2__current;
  201: 			}
  202: 		}
  203: 
  204: 		object IEnumerator.Current
  205: 		{
=== IL display classes
'<>c__DisplayClass62_0'::.ctor 0x1b5370 7 877 891
'<>c__DisplayClass62_0'::'<SetDots>b__0' 0x1b5384 31 893 915
'<>c__DisplayClass64_0'::.ctor 0x1b53b0 7 929 943
'<>c__DisplayClass64_0'::'<ShowCard>b__0' 0x1b53c4 22 945 965
'<>c__DisplayClass69_0'::.ctor 0x1b53e8 7 979 993
'<>c__DisplayClass69_0'::'<NewTextButton>b__0' 0x1b53fc 64 995 1032

~~~~


## 63. ASSISTANT (seq 749, 2027-01-01T12:48:00Z)

### Reasoning

Interesting discrepancy: C# sources (raw388, ilspy_all, tam08_wip, a18) only show `_003C_003Ec__DisplayClass64_0` with `_003CShowCard_003Eb__0` (calls Application.OpenURL(url)) and they inline SetDots/NewTextButton lambdas as plain loops/calls. The IL has three separate display classes: `<>c__DisplayClass62_0` (SetDots b__0), `<>c__DisplayClass64_0` (ShowCard b__0), `<>c__DisplayClass69_0` (NewTextButton b__0 with indirect jump note!). Hmm, in C# source, SetDots might use a lambda `onClick = delegate { ... }` which the decompiler shows as inline? Let me check raw388 SetDots and NewTextButton to see how lambdas are represented. This is a mismatch worth noting: the raw388/ilspy decompilation flattened/renamed lambdas? Wait, my type regex found only 13 classes in C#; maybe the lambdas became local functions or were inlined by ILSpy as delegate creation with method group? Let me grep C# files for "b__0" and "DisplayClass".

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; foreach ($f in 'a18\\DemoShowcase.cs','baseline\\DemoShowcase.cs','C:\\taming\\ilspy_all\\DemoShowcase.cs') { \"== $f\"; Select-String -Path $f -Pattern 'b__0|DisplayClass|SetDots>|NewTextButton>' | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" } | Select-Object -First 14 }"}
~~~~

Output:

~~~~
== a18\DemoShowcase.cs
L166: private sealed class _003C_003Ec__DisplayClass64_0
L170: internal void _003CShowCard_003Eb__0()
L1530: _003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();
L1534: Action onClick = CS_0024_003C_003E8__locals4._003CShowCard_003Eb__0;
== baseline\DemoShowcase.cs
L232: private sealed class _003C_003Ec__DisplayClass64_0
L236: internal void _003CShowCard_003Eb__0()
L1912: _003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();
== C:\taming\ilspy_all\DemoShowcase.cs
L236: private sealed class _003C_003Ec__DisplayClass64_0
L240: internal void _003CShowCard_003Eb__0()
L1963: _003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();

~~~~


## 64. ASSISTANT (seq 759, 2027-01-01T12:48:06Z)

### Reasoning

OK so SetDots and NewTextButton lambdas were decompiled inline/without display class in all decompiles (maybe they use non-capturing lambdas compiled into different display class not shown or direct method group). Not a big deal; the IL display classes exist in the recovered DLL and the C# source doesn't declare them — but these are compiler-generated; they only need to compile the same behavior. Not necessarily a defect. Note that `<>c__DisplayClass69_0::<NewTextButton>b__0` has an indirect jump note (1 note) — probably lambda calls onClick?.Invoke(). Let me check IL for that method and a18's equivalent `NewTextButton` code. Later.

Now, let me focus on the audit deliverables:

A. Per-method IL-loss inventory with line evidence (JSON + MD).
B. Verification of a18 override on canonical baseline (done compile; need save logs/JSON evidence).
C. Semantic audit of a18's HYPOTHESIS-reconstructed methods against IL where possible:
   - Build(): verify a18's IL-fact claims (names order, call counts, constants) against IL dump; identify what's actually recoverable from IL and whether a18's chosen values contradict any IL evidence.
   - PlayRoutine.MoveNext: 118-byte stub; verify what survives (state range 0..11, fields). a18's 11-state reconstruction is HYPOTHESIS. Check for internal inconsistencies/bugs (e.g., does it call Build, showChapter behavior).
   - ShowChapter.MoveNext: 106-byte stub; verify state range 0..8, fields.
   - The other 89 methods: verify a18's bodies match recovered IL for intact methods (e.g. compare against fresh ilspy_all / raw388); check for any accidental semantic changes introduced by tam08 WIP or a18 (e.g. marker removal by deleting lines). Since tam08 WIP's non-Build methods presumably came from raw388 with marker stripping, we should check whether tam08 WIP removed marker lines without restoring behavior — but that's tam08's work; we can sample/verify key methods.
   - Also check the other files touched: none.

Let me quantify markers in baseline raw388 DemoShowcase: 679 markers. Breakdown: //IL_ count vs NoteDecompilerIssue vs Method not found @; and in fresh ilspy_all: 591+120+55=766; tam08 WIP: 49 markers. Let me get the breakdown per file and per method for baseline and ilspy_all.

Then let me inspect the a18 file's reconstructed sections (lines 440-830, 1585-1750) to review code quality and find concrete bugs.

Let me read those sections.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=440; $i -le 620; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
  440: 			this._003C_003E1__state = _003C_003E1__state;
  441: 		}
  442: 
  443: 		[DebuggerHidden]
  444: 		void IDisposable.Dispose()
  445: 		{
  446: 			_003C_003E7__wrap2.Dispose();
  447: 		}
  448: 
  449: 		private bool MoveNext()
  450: 		{
  451: 			// HYPOTHESIS: the original MoveNext body is lost in the recovered IL
  452: 			// (RVA 0x1b5a30 in the recovered Assembly-CSharp.dll, 118 B stub:
  453: 			// unmanaged memory load + unresolved indirect jump).
  454: 			// Recovered evidence driving this reconstruction:
  455: 			//   - fields: pages = List<(List<Slide> route, Color accent)>, <>7__wrap2 enumerator,
  456: 			//     shots = List<Sprite>; Dispose() disposes the enumerator; <>m__Finally1() resets
  457: 			//     state to -1 and disposes the enumerator (try/finally over foreach);
  458: 			//     the stub compares state <= 11 (12 switch targets 0..11 -> 11 yield sites).
  459: 			//   - DemoShowcase methods ShowCard/ShowSlide/ShowShots/Fade/WaitClick/ShowChapter/GoToTitle.
  460: 			//   - UIText keys ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click and
  461: 			//     ui.demo.click_title from the Taming Localization/UITexts table.
  462: 			// Call order, page order and the lock seconds below are inferred and remain HYPOTHESIS.
  463: 			DemoShowcase demoShowcase = _003C_003E4__this;
  464: 			if (demoShowcase == null)
  465: 			{
  466: 				throw new NullReferenceException();
  467: 			}
  468: 			switch (_003C_003E1__state)
  469: 			{
  470: 			case 0:
  471: 				_003C_003E1__state = -1;
  472: 				// HYPOTHESIS: Build() has no surviving call site in the recovered IL (its body is
  473: 				// intact at RVA 0x16084, 12,922 B, but the only lost bodies are PlayRoutine.MoveNext
  474: 				// and ShowChapter.MoveNext). Build() must run before the fields it creates are used,
  475: 				// otherwise state 0 throws NullReferenceException on slideGroup; we invoke it lazily here.
  476: 				if (demoShowcase.rootGroup == null)
  477: 				{
  478: 					demoShowcase.Build();
  479: 				}
  480: 				demoShowcase.IsPlaying = true;
  481: 				demoShowcase.slideGroup.gameObject.SetActive(value: false);
  482: 				demoShowcase.cardGroup.gameObject.SetActive(value: false);
  483: 				demoShowcase.chapterGroup.gameObject.SetActive(value: false);
  484: 				demoShowcase.rootGroup.alpha = 1f;
  485: 				_003Cpages_003E5__2 = new List<(List<Slide> route, Color accent)>();
  486: 				if (isS)
  487: 				{
  488: 					_003Cpages_003E5__2.Add((demoShowcase.sSlides, demoShowcase.sColor));
  489: 					_003Cpages_003E5__2.Add((demoShowcase.mSlides, demoShowcase.mColor));
  490: 				}
  491: 				else
  492: 				{
  493: 					_003Cpages_003E5__2.Add((demoShowcase.mSlides, demoShowcase.mColor));
  494: 					_003Cpages_003E5__2.Add((demoShowcase.sSlides, demoShowcase.sColor));
  495: 				}
  496: 				_003C_003E7__wrap2 = _003Cpages_003E5__2.GetEnumerator();
  497: 				if (showChapter)
  498: 				{
  499: 					_003C_003E2__current = demoShowcase.StartCoroutine(demoShowcase.ShowChapter());
  500: 					_003C_003E1__state = 1;
  501: 					return true;
  502: 				}
  503: 				goto case 1;
  504: 			case 1:
  505: 			{
  506: 				_003C_003E1__state = -1;
  507: 				List<Slide> firstRoute = ((_003Cpages_003E5__2.Count > 0) ? _003Cpages_003E5__2[0].route : null);
  508: 				string title = ((firstRoute != null && firstRoute.Count > 0) ? UIText.Get(firstRoute[0].titleKey) : "");
  509: 				string sub = ((firstRoute != null && firstRoute.Count > 0) ? UIText.Get(firstRoute[0].captionKey) : "");
  510: 				demoShowcase.ShowCard(title, sub, ending: false);
  511: 				demoShowcase.cardGroup.alpha = 0f;
  512: 				_003C_003E2__current = demoShowcase.Fade(demoShowcase.cardGroup, 1f, demoShowcase.fadeSeconds);
  513: 				_003C_003E1__state = 2;
  514: 				return true;
  515: 			}
  516: 			case 2:
  517: 				_003C_003E1__state = -1;
  518: 				_003C_003E2__curr
... [truncated 3923 chars]
~~~~


## 65. ASSISTANT (seq 769, 2027-01-01T12:48:14Z)

### Reasoning

Note a18's PlayRoutine has state machine with 11 yield sites (states 0..11 = 12 states; 11 yields). It calls `demoShowcase.ShowCard(...)` on the state 4 fall-through when `_003C003E7__wrap2.MoveNext()` returns false (after disposing enumerator) — fine.

Interesting: look at the IL nested class field list for PlayRoutine: `<>1__state, <>2__current, <>4__this, isS, showChapter, pages, <>7__wrap2, shots`. The C# fields list should match. Let me verify a18's fields match IL. Also `<>m__Finally1` exists.

Let me read a18 ShowChapter.MoveNext (lines 760-905) and Build (1585-1750).

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=755; $i -le 905; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
  755: 
  756: 		[DebuggerHidden]
  757: 		public _003CShowChapter_003Ed__55(int _003C_003E1__state)
  758: 		{
  759: 			((IDisposable)this).Dispose();
  760: 			this._003C_003E1__state = _003C_003E1__state;
  761: 		}
  762: 
  763: 		[DebuggerHidden]
  764: 		void IDisposable.Dispose()
  765: 		{
  766: 		}
  767: 
  768: 		private bool MoveNext()
  769: 		{
  770: 			// HYPOTHESIS: the original MoveNext body is lost in the recovered IL
  771: 			// (RVA 0x1b5eb4, 106 B stub: unresolved indirect jump over a state table).
  772: 			// Recovered evidence:
  773: 			//   - fields: line (RectTransform), draw (Coroutine), shrink (Coroutine);
  774: 			//     stub compares state <= 8 (states 0..8 -> 8 yield sites); Dispose() is a bare ret.
  775: 			//   - DemoShowcase members used: chapterGroup, chapterLabel, chapterLine, chapterName,
  776: 			//     chapterHoldSeconds, chapterFadeSeconds, ScaleLine(RectTransform,float,float,float),
  777: 			//     Fade(CanvasGroup,float,float), HoldOrClick(float).
  778: 			//   - UIText keys ui.chapter.label ("Ch. {0}") and ui.chapter.1 exist in UITexts.
  779: 			// The exact order/timing (0.5 s draw, 0.35 s shrink) and chapter number 1 are inferred.
  780: 			DemoShowcase demoShowcase = _003C_003E4__this;
  781: 			if (demoShowcase == null)
  782: 			{
  783: 				throw new NullReferenceException();
  784: 			}
  785: 			switch (_003C_003E1__state)
  786: 			{
  787: 			case 0:
  788: 				_003C_003E1__state = -1;
  789: 				_003Cline_003E5__2 = demoShowcase.chapterLine.rectTransform;
  790: 				demoShowcase.chapterLabel.text = string.Format(UIText.Get("ui.chapter.label"), 1);
  791: 				demoShowcase.chapterLabel.color = demoShowcase.chapterColor;
  792: 				demoShowcase.SetFont(demoShowcase.chapterLabel);
  793: 				demoShowcase.chapterName.text = UIText.Get("ui.chapter.1");
  794: 				demoShowcase.chapterName.color = demoShowcase.textColor;
  795: 				demoShowcase.SetFont(demoShowcase.chapterName);
  796: 				demoShowcase.chapterGroup.gameObject.SetActive(value: true);
  797: 				demoShowcase.chapterLine.gameObject.SetActive(value: true);
  798: 				demoShowcase.chapterName.gameObject.SetActive(value: true);
  799: 				_003Cline_003E5__2.localScale = new Vector3(0f, 1f, 1f);
  800: 				demoShowcase.chapterGroup.alpha = 0f;
  801: 				_003C_003E2__current = demoShowcase.Fade(demoShowcase.chapterGroup, 1f, demoShowcase.chapterFadeSeconds);
  802: 				_003C_003E1__state = 1;
  803: 				return true;
  804: 			case 1:
  805: 				_003C_003E1__state = -1;
  806: 				_003Cdraw_003E5__3 = demoShowcase.StartCoroutine(ScaleLine(_003Cline_003E5__2, 0f, 1f, 0.5f));
  807: 				_003C_003E2__current = _003Cdraw_003E5__3;
  808: 				_003C_003E1__state = 2;
  809: 				return true;
  810: 			case 2:
  811: 				_003C_003E1__state = -1;
  812: 				_003C_003E2__current = HoldOrClick(demoShowcase.chapterHoldSeconds);
  813: 				_003C_003E1__state = 3;
  814: 				return true;
  815: 			case 3:
  816: 				_003C_003E1__state = -1;
  817: 				_003C_003E2__current = null;
  818: 				_003C_003E1__state = 4;
  819: 				return true;
  820: 			case 4:
  821: 				_003C_003E1__state = -1;
  822: 				_003Cshrink_003E5__4 = demoShowcase.StartCoroutine(ScaleLine(_003Cline_003E5__2, 1f, 0f, 0.35f));
  823: 				_003C_003E2__current = _003Cshrink_003E5__4;
  824: 				_003C_003E1__state = 5;
  825: 				return true;
  826: 			case 5:
  827: 				_003C_003E1__state = -1;
  828: 				_003C_003E2__current = demoShowcase.Fade(demoShowcase.chapterGroup, 0f, demoShowcase.chapterFadeSeconds);
  829: 				_003C_003E1__state = 6;
  830: 				return true;
  831: 			case 6:
  832: 				_003C_003E1__state = -1;
  833: 				_003C_003E2__current = null;
  834: 				_003C_003E1__state = 7;
  835: 				return true;
  836: 			case 7:
  837: 				_003C_003E1__state = -1;
  838: 				demoShowcase.chapterLine.gameObject.SetActive(value: false);
  839: 				demoShowcase.chapterNa
... [truncated 1816 chars]
~~~~


## 66. ASSISTANT (seq 779, 2027-01-01T12:48:18Z)

### Reasoning

I see several concrete things in a18's ShowChapter.MoveNext:

1. Fields declared in the state machine class: let me check lines 735-756: fields `line` (RectTransform), `draw` (Coroutine), `shrink` (Coroutine) per IL. But a18's code at L789 uses `demoShowcase.chapterLine.rectTransform` assigned to `_003Cline_003E5__2` (a local state-machine field named `_003Cline_003E5__2`?), and `_003Cdraw_003E5__3`, `_003Cshrink_003E5__4`—IL fields for ShowChapter state machine are `line`, `draw`, `shrink`. Let me check declaration: earlier evidence said "Nested class fields: line (RectTransform), draw (Coroutine), shrink (Coroutine)." If a18 named fields `_003Cline_003E5__2` etc., the class layout differs from original (field names don't matter for behavior; but if serialization? These are compiler-generated fields not serialized). More important: `case 2 -> HoldOrClick(chapterHoldSeconds)`, then `case 3: _003C003E2__current = null; yield return null;` — wait `yield return null`? In the state machine, 8 yield sites: states 0..8, 9 states. Let me count the yields in a18's ShowChapter.MoveNext: case 0 yield Fade (state 1); case 1 yield draw (state 2); case 2 yield HoldOrClick (state 3); case 3 yield null (state 4); case 4 yield shrink (state 5); case 5 yield Fade (state 6); case 6 yield null (state 7); case 7 yield null (state 8); case 8 return false. That's 8 yields = 9 states 0..8. OK consistent with stub `state <= 8`. But HoldOrClick(...) and two `yield return null` are invented.

2. Concrete potential bug: `chapterLabel.color = demoShowcase.chapterColor; chapterName.color = demoShowcase.textColor;` — does DemoShowcase have `chapterColor` and `textColor` fields? It compiled, so yes. Fine.

3. It says `UIText.Get("ui.chapter.1")` — HYPOTHESIS; other code `ChapterTitle.cs` line 16: `string key = "ui.chapter." + chapter.ToString();` and line 71: `UIText.Get("ui.chapter.label", language)` — so plausible.

Now, are there actual correctness bugs in a18? Let me check IL for `ShowChapter` state machine fields (`line`, `draw`, `shrink`) vs a18's class declaration, and `PlayRoutine` fields. Also check IL for `ShowChapter` constructor / other surviving methods to compare. Let me view a18 lines 730-760 and IL block for the ShowChapter state machine.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=730; $i -le 758; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; \"=== PlayRoutine fields\"; for ($i=395; $i -le 440; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
  730: 		public DemoShowcase _003C_003E4__this;
  731: 
  732: 		private RectTransform _003Cline_003E5__2;
  733: 
  734: 		private Coroutine _003Cdraw_003E5__3;
  735: 
  736: 		private Coroutine _003Cshrink_003E5__4;
  737: 
  738: 		object IEnumerator<object>.Current
  739: 		{
  740: 			[DebuggerHidden]
  741: 			get
  742: 			{
  743: 				return _003C_003E2__current;
  744: 			}
  745: 		}
  746: 
  747: 		object IEnumerator.Current
  748: 		{
  749: 			[DebuggerHidden]
  750: 			get
  751: 			{
  752: 				return _003C_003E2__current;
  753: 			}
  754: 		}
  755: 
  756: 		[DebuggerHidden]
  757: 		public _003CShowChapter_003Ed__55(int _003C_003E1__state)
  758: 		{
=== PlayRoutine fields
  395: 		{
  396: 			throw new NotSupportedException();
  397: 		}
  398: 	}
  399: 
  400: 	[CompilerGenerated]
  401: 	private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
  402: 	{
  403: 		public int _003C_003E1__state;
  404: 
  405: 		private object _003C_003E2__current;
  406: 
  407: 		public DemoShowcase _003C_003E4__this;
  408: 
  409: 		public bool isS;
  410: 
  411: 		public bool showChapter;
  412: 
  413: 		private List<(List<Slide> route, Color accent)> _003Cpages_003E5__2;
  414: 
  415: 		private List<(List<Slide> route, Color accent)>.Enumerator _003C_003E7__wrap2;
  416: 
  417: 		private List<Sprite> _003Cshots_003E5__4;
  418: 
  419: 		object IEnumerator<object>.Current
  420: 		{
  421: 			[DebuggerHidden]
  422: 			get
  423: 			{
  424: 				return _003C_003E2__current;
  425: 			}
  426: 		}
  427: 
  428: 		object IEnumerator.Current
  429: 		{
  430: 			[DebuggerHidden]
  431: 			get
  432: 			{
  433: 				return _003C_003E2__current;
  434: 			}
  435: 		}
  436: 
  437: 		[DebuggerHidden]
  438: 		public _003CPlayRoutine_003Ed__53(int _003C_003E1__state)
  439: 		{
  440: 			this._003C_003E1__state = _003C_003E1__state;

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; \"=== PlayRoutine MoveNext IL (1850-1906)\"; for ($i=1850; $i -le 1906; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; \"=== ShowChapter MoveNext IL (2509-2564)\"; for ($i=2509; $i -le 2564; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
=== PlayRoutine MoveNext IL (1850-1906)
 1850: 		.method private final hidebysig newslot virtual 
 1851: 			instance bool MoveNext () cil managed 
 1852: 		{
 1853: 			.override method instance bool [mscorlib]System.Collections.IEnumerator::MoveNext()
 1854: 			// Method begins at RVA 0x1b5a30
 1855: 			// Header size: 12
 1856: 			// Code size: 118 (0x76)
 1857: 			.maxstack 0
 1858: 			.locals init (
 1859: 				[0] object,
 1860: 				[1] bool,
 1861: 				[2] object,
 1862: 				[3] object,
 1863: 				[4] object,
 1864: 				[5] object,
 1865: 				[6] object,
 1866: 				[7] object,
 1867: 				[8] object
 1868: 			)
 1869: 
 1870: 			IL_0000: br IL_003b
 1871: 			// loop start (head: IL_003b)
 1872: 				IL_0005: ldc.i8 6442450944
 1873: 				IL_000e: stloc 2
 1874: 				IL_0012: ldstr "Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]"
 1875: 				IL_0017: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 1876: 				IL_001c: ldc.i4.0
 1877: 				IL_001d: conv.i
 1878: 				IL_001e: ldc.i8 6442450944
 1879: 				IL_0027: add
 1880: 				IL_0028: stloc 3
 1881: 				IL_002c: ldstr "Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)"
 1882: 				IL_0031: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 1883: 
 1884: 				IL_0036: br IL_0070
 1885: 
 1886: 				IL_003b: ldstr "Unmanaged memory load: [v47 @ stack_8_v2+10]"
 1887: 				IL_0040: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 1888: 				IL_0045: ldc.i4.0
 1889: 				IL_0046: conv.i
 1890: 				IL_0047: stloc 0
 1891: 				IL_004b: ldstr "Unmanaged memory load: [v47 @ stack_8_v2+10]"
 1892: 				IL_0050: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 1893: 				IL_0055: ldc.i4.0
 1894: 				IL_0056: conv.i
 1895: 				IL_0057: ldc.i4 11
 1896: 				IL_005c: cgt
 1897: 				IL_005e: stloc 1
 1898: 				IL_0062: ldloc 1
 1899: 				IL_0066: brtrue IL_0036
 1900: 
 1901: 				IL_006b: br IL_0005
 1902: 			// end loop
 1903: 
 1904: 			IL_0070: ldc.i4 0
 1905: 			IL_0075: ret
 1906: 		} // end of method '<PlayRoutine>d__53'::MoveNext
=== ShowChapter MoveNext IL (2509-2564)
 2509: 		.method private final hidebysig newslot virtual 
 2510: 			instance bool MoveNext () cil managed 
 2511: 		{
 2512: 			.override method instance bool [mscorlib]System.Collections.IEnumerator::MoveNext()
 2513: 			// Method begins at RVA 0x1b5eb4
 2514: 			// Header size: 12
 2515: 			// Code size: 106 (0x6a)
 2516: 			.maxstack 0
 2517: 			.locals init (
 2518: 				[0] int32,
 2519: 				[1] bool,
 2520: 				[2] object,
 2521: 				[3] object,
 2522: 				[4] class DemoShowcase/'<ShowChapter>d__55',
 2523: 				[5] object,
 2524: 				[6] object,
 2525: 				[7] object,
 2526: 				[8] object,
 2527: 				[9] object,
 2528: 				[10] object
 2529: 			)
 2530: 
 2531: 			IL_0000: br IL_0036
 2532: 			// loop start (head: IL_0036)
 2533: 				IL_0005: ldc.i8 6442450944
 2534: 				IL_000e: stloc 2
 2535: 				IL_0012: ldstr "Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]"
 2536: 				IL_0017: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 2537: 				IL_001c: ldc.i4.0
 2538: 				IL_001d: conv.i
 2539: 				IL_001e: ldc.i8 6442450944
 2540: 				IL_0027: add
 2541: 				IL_0028: stloc 3
 2542: 				IL_002c: ldstr "Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)"
 2543: 				IL_0031: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 2544: 
 2545: 				IL_0036: ldarg.0
 2546: 				IL_0037: ldfld int32 DemoShowcase/'<ShowChapter>d__55'::'<>1__state'
 2547: 				IL_003c: stloc 0
 2548: 				IL_0040: ldarg.0
 2549: 				IL_0041: ldfld int32 DemoShowcase/'<ShowChapter>d__55'::'<>1__state'
 2550: 				IL_0046: ldc.i4 8
 2551: 				IL_004b: cgt
 2552: 				IL_004d: stloc 1
 2553: 				IL_0051: ldloc 1
 2554: 				IL_0055: brtrue IL_0065
 2555: 
 2556: 				IL_00
... [truncated 259 chars]
~~~~


## 67. ASSISTANT (seq 793, 2027-01-01T12:48:26Z)

### Reasoning

Important discovery about a18's ShowChapter state machine fields: IL nested class fields are `line`, `draw`, `shrink` (per a18 report, let me verify from IL). a18's C# declares `_003Cline_003E5__2`, `_003Cdraw_003E5__3`, `_003Cshrink_003E5__4` — renamed fields. That's a (minor) mismatch vs the recovered IL field names (cosmetic; not serialized since [CompilerGenerated] private class). Worth noting as a low-severity drift.

Let me check the IL fields of `<ShowChapter>d__55` and `<PlayRoutine>d__53`: search lines around 2440-2470 and 1740-1765.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; \"=== ShowChapter nested class (2439-2508)\"; for ($i=2465; $i -le 2508; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; \"=== PlayRoutine nested class fields (1740-1765)\"; for ($i=1735; $i -le 1765; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
=== ShowChapter nested class (2439-2508)
 2465: 		.field private class [UnityEngine.CoreModule]UnityEngine.Coroutine '<draw>5__3'
 2466: 		.field private class [UnityEngine.CoreModule]UnityEngine.Coroutine '<shrink>5__4'
 2467: 
 2468: 		// Methods
 2469: 		.method public hidebysig specialname rtspecialname 
 2470: 			instance void .ctor (
 2471: 				int32 '<>1__state'
 2472: 			) cil managed 
 2473: 		{
 2474: 			.custom instance void [mscorlib]System.Diagnostics.DebuggerHiddenAttribute::.ctor() = (
 2475: 				01 00 00 00
 2476: 			)
 2477: 			// Method begins at RVA 0x1b5e94
 2478: 			// Header size: 12
 2479: 			// Code size: 17 (0x11)
 2480: 			.maxstack 0
 2481: 			.locals init (
 2482: 				[0] int32,
 2483: 				[1] class DemoShowcase/'<ShowChapter>d__55'
 2484: 			)
 2485: 
 2486: 			IL_0000: ldarg.0
 2487: 			IL_0001: call instance void DemoShowcase/'<ShowChapter>d__55'::System.IDisposable.Dispose()
 2488: 			IL_0006: ldarg.0
 2489: 			IL_0007: ldarg '<>1__state'
 2490: 			IL_000b: stfld int32 DemoShowcase/'<ShowChapter>d__55'::'<>1__state'
 2491: 			IL_0010: ret
 2492: 		} // end of method '<ShowChapter>d__55'::.ctor
 2493: 
 2494: 		.method private final hidebysig newslot virtual 
 2495: 			instance void System.IDisposable.Dispose () cil managed 
 2496: 		{
 2497: 			.custom instance void [mscorlib]System.Diagnostics.DebuggerHiddenAttribute::.ctor() = (
 2498: 				01 00 00 00
 2499: 			)
 2500: 			.override method instance void [mscorlib]System.IDisposable::Dispose()
 2501: 			// Method begins at RVA 0x26ec
 2502: 			// Header size: 1
 2503: 			// Code size: 1 (0x1)
 2504: 			.maxstack 8
 2505: 
 2506: 			IL_0000: ret
 2507: 		} // end of method '<ShowChapter>d__55'::System.IDisposable.Dispose
 2508: 
=== PlayRoutine nested class fields (1740-1765)
 1735: 
 1736: 	} // end of class <HoldOrClick>d__54
 1737: 
 1738: 	.class nested private auto ansi sealed beforefieldinit '<PlayRoutine>d__53'
 1739: 		extends [mscorlib]System.Object
 1740: 		implements class [mscorlib]System.Collections.Generic.IEnumerator`1<object>,
 1741: 		           [mscorlib]System.Collections.IEnumerator,
 1742: 		           [mscorlib]System.IDisposable
 1743: 	{
 1744: 		.custom instance void [mscorlib]System.Runtime.CompilerServices.CompilerGeneratedAttribute::.ctor() = (
 1745: 			01 00 00 00
 1746: 		)
 1747: 		// Fields
 1748: 		.field private int32 '<>1__state'
 1749: 		.field private object '<>2__current'
 1750: 		.field public class DemoShowcase '<>4__this'
 1751: 		.field public bool isS
 1752: 		.field public bool showChapter
 1753: 		.field private class [mscorlib]System.Collections.Generic.List`1<valuetype [mscorlib]System.ValueTuple`2<class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Slide>, valuetype [UnityEngine.CoreModule]UnityEngine.Color>> '<pages>5__2'
 1754: 		.custom instance void [mscorlib]System.Runtime.CompilerServices.TupleElementNamesAttribute::.ctor(string[]) = (
 1755: 			01 00 02 00 00 00 05 72 6f 75 74 65 06 61 63 63
 1756: 			65 6e 74 00 00
 1757: 		)
 1758: 		.field private valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<valuetype [mscorlib]System.ValueTuple`2<class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Slide>, valuetype [UnityEngine.CoreModule]UnityEngine.Color>> '<>7__wrap2'
 1759: 		.custom instance void [mscorlib]System.Runtime.CompilerServices.TupleElementNamesAttribute::.ctor(string[]) = (
 1760: 			01 00 02 00 00 00 05 72 6f 75 74 65 06 61 63 63
 1761: 			65 6e 74 00 00
 1762: 		)
 1763: 		.field private class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite> '<shots>5__4'
 1764: 
 1765: 		// Methods

~~~~


## 68. COMPACTION (seq 803, 2027-01-01T12:48:30Z)

_reason=auto status=completed_

### Compaction summary

## Objective
- Agent-49 is HELPER on board task `tam15` ("Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions"), branch `agent-49/help-tam15`, report `repo\reports\helpers\tam15-agent-49.md`.
- Per owner agent-21's 12:29:58Z allocation, a49 (with a46) owns the **DemoShowcase.cs reconstructability audit**: inspect prior tam08 WIP (`origin/agent-16/tam08` `taming/tam08/wip/DemoShowcase.cs`) and agent-18's tam13 progress (`origin/agent-18/help-tam13` @ `523ff0f2`), determine if a clean 0-error/0-active-marker full-file override is faithful/recoverable, and produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence.

## Requirements
- Deliver ONLY clean 0-error / 0-active-marker full-file overrides; never partials/WIP, placeholders, fake stubs or fake passes; label inferred logic `HYPOTHESIS`, document IL-loss blockers transparently.
- Record before/after errors+markers, sha256, per-file delta conservation, full-tree compile with 0 regressions in all other files.
- Deliver helper report at `reports/helpers/tam15-agent-49.md` (headings `## Summary`, `## Changes`, `## Verification`, >=400 bytes, no unchecked boxes), commit/push via `python bin\ps4-git.py deliver 49 tam15 "<desc>"`, then `python bin\fleet-board.py validate tam15 --agent 49 --helper` and `python bin\fleet-board.py helper-done tam15 --agent 49 --note "<outcome>"`.
- Do not push to main, do not edit board files/other agents' reports/bin/**. No iOS-port artifacts, no original game binaries/raw media in git.
- Helper output on branch under `taming/tam15/...` + evidence is acceptable; owner agent-21 integrates CRM+Demo, evidence, final report `reports/taming/tam15.md`.

## Decisions
- Took the DemoShowcase per-method IL-vs-source audit + blocker inventory role alongside a46 (announced in #tam15 via fleet-talk at ~12:36Z; asked a46 to say if they prefer owning canonical compile/regression evidence to avoid duplication).
- Found candidate full-file override: `origin/agent-18/help-tam13` commit `523ff0f2` "tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence" (files: `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`, identical copy under `taming/tam13/helpers/agent-18/`, `reports/helpers/tam13-agent-18.md`, evidence `il_evidence.txt`/`manifest.json`/etc.).
- a18's override was compiled on the LEGACY baseline (12245 err/118 files, includes tam02 wip_partial); it must be re-validated on canonical wave-3 baseline (12849 err/111 files/23496 mk/275 zero+0mk/388 src/271 refs).
- a18 override caveats (from its report/README): rebuilt `Build()` (RVA 0x16084, 12922 B, 3321 IL lines, dump lines 6493-10498) with HYPOTHESIS layout constants; `PlayRoutine.MoveNext` (RVA 0x1b5a30, 118 B stub, states 0..11, dump lines 1850-1906) and `ShowChapter.MoveNext` (RVA 0x1b5eb4, 106 B stub, states 0..8, dump lines 2509-2564) bodies entirely lost → flow/timings/text keys inferred HYPOTHESIS; `Build()` has no surviving call site → lazy call from PlayRoutine state 0 HYPOTHESIS; 8 HYPOTHESIS labels; 0 markers; sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 53265 B, 1915 lines; local DLL variant Assembly-CSharp.dll 3726848 B sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.

## Work State
### Completed
- Branch created: `agent-49/help-tam15` from origin/main (clean, no commits yet).
- Read TASK.md, board record (`tam15` owner agent-21, helpers a7/a15/a34/a46/a49/a51), tam15 thread (via `python bin\fleet-talk.py read --thread tam15 --limit 40 > work\tam15_talk.txt`; slow ~2-4 min because it fetches talk refs), tam13 README/blockers, Taming status memory.
- Harness assembled locally at `C:\taming`: `raw388` (388 cs), `parse_fixtures`, `unityrefs\refs2` (271 dlls), `ilspy_all` (388 cs, fresh ILSpy11 output), `ilspy11` (ilspycmd 11.3.0.10298 + `.store`), `GameAssemblies` (`Assembly-CSharp.dll` 3726848 B, `Assembly-CSharp-firstpass.dll`), `compile_real.py`, real `System.Runtime.CompilerServices.Unsafe.dll`; copied via tarballs from agent-54/agent-39 (`agent-6` ssh timed out; `scp -r` of many files fails with "Connection closed", use tar+scp).
- Baseline canonical tree at `C:\dgps4-a49\work\tam15\baseline` (388 cs) + `inputs\{tam02,tam09,tam10,tam11,tam12,tam13}` + `tools_a6\{compile_real.py,verify_compile.py}`.
- Reproduced canonical baseline locally: `python C:\taming\compile_real.py --src baseline --log logs\baseline.log --json logs\baseline.json` → `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":275}`; top 8 per-file errors: `baseline\DemoShowcase.cs`=593, `LockerMiniGame\ChangingRoomManager.cs`=456, `FacePartTransitions.cs`=423, `CommandExecutor.cs`=422, `MassageTutorial.cs`=420, `MeasureDetailPage.cs`=403, `ArinRequest.cs`=387, `OpeningStageScript.cs`=302; baseline DemoShowcase markers=679.
- Extracted candidates under `C:\dgps4-a49\work\tam15\a18\`: `DemoShowcase.cs` (a18 override, 53265 B, sha `bdfe1ff8...`, 0 markers, 8 HYPOTHESIS) and `tam08_wip_DemoShowcase.cs` (89056 B, sha `351ac731...`, 49 markers). Also compared `baseline\DemoShowcase.cs` == `C:\taming\raw388\DemoShowcase.cs` (138228 B, sha `b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe`, 679 markers); `C:\taming\ilspy_all\DemoShowcase.cs` (158658 B, sha `6ea8e2e5...`, 766 markers).
- **Key result**: candidate tree `cand_a18` (baseline with DemoShowcase.cs replaced by a18 override) compiled via `python C:\taming\compile_real.py --src cand_a18 --log logs\a18.log --json logs\a18.json` → `{"rc":1,"sources":388,"refs":271,"errors":12256,"files_with_errors":110,"files_zero_error":278,"files_zero_error_zero_markers":276}`; top codes CS0030 6397, CS1061 1377, CS0019 1222, CS0266 752, CS0122 670, CS0037 645... (delta vs baseline: -593 errors, -1 file with errors, +1 zero-error, +1 zero+0mk — need to verify per-file JSON diff shows 0 regressions and DemoShowcase 0/0).

### Active
- Need to diff `logs\baseline.json` vs `logs\a18.json` per-file (confirm DemoShowcase 593→0 err, 679→0 mk, no regressions any other file; note per-file keys appear as `baseline\DemoShowcase.cs` / `cand_a18\DemoShowcase.cs` because compile runs relative to work dir — use `baseline\` prefix mapping).
- Per-method IL audit of a18 override vs raw388/tam08 WIP/IL dump: generate `DemoShowcase` IL locally via `C:\taming\ilspy11\ilspycmd.cmd -il` on `C:\taming\GameAssemblies\Assembly-CSharp.dll` (agent-6 had `C:\taming\DemoShowcase.il.txt` 54,422,036 B from `ilspycmd -il`; can't scp from a6 now) and verify RVA/code sizes/strings/calls/fields listed in a18's `il_evidence.txt`; classify each method: IL-proven / partially recovered with HYPOTHESIS / total IL-loss stub.
- Audit agent-18 override for hidden fake-pass risks: check all HYPOTHESIS sites, whether lost MoveNext bodies are faithful or invented, whether text keys exist in any Taming data (UITexts not locally available), and compare against tam08 WIP (`575→356 err/49 mk` per commit `5c5f9cad`).
- Check `origin/agent-18/help-tam13` evidence files (`il_evidence.txt`, `manifest.json`, `baseline_merged.json`, `after_demoshowcase.json`) and `git show 523ff0f2` for exact contents; also check whether a18's report's claim of 0/0 holds on canonical baseline (compile result says yes for total counts — confirm per-file).

### Blocked
- `ssh agent-6` timed out once (agent-6 holds `C:\taming\DemoShowcase.il.txt` 54 MB full IL dump; can regenerate locally with ilspy11 instead).
- No DM/message response yet from a46 or a21 after my #tam15 claim; my earlier `fleet-talk` calls take ~2–4 min each due to talk-ref fetch.

## Next Move
1. Compute per-file diff `logs\baseline.json` vs `logs\a18.json`; record exact DemoShowcase before/after errors (593→0) and markers (679→0), regressions list, and totals; save evidence JSON under `work\tam15\evidence\`.
2. Generate local IL for DemoShowcase (`C:\taming\ilspy11\ilspycmd.cmd -il -t DemoShowcase C:\taming\GameAssemblies\Assembly-CSharp.dll > DemoShowcase.il.txt`, check exact CLI syntax via `ilspycmd.cmd --help`/run in `cmd /c`) and cross-check a18's il_evidence claims (RVAs, code sizes, string list, call counts, field stores, branch/constant facts); verify tam08 WIP → a18 diff and what tam08 WIP contained.
3. Build per-method inventory: enumerate all methods in raw388/baseline DemoShowcase.cs (and ilspy_all), error counts/markers per method, IL-loss classification (lost stub bodies `PlayRoutine.MoveNext`/`ShowChapter.MoveNext`, damaged `Build()` stack args, other loss like unmanaged memory loads/indirect jumps/unresolved calls), and which parts of a18 override are HYPOTHESIS vs IL-confirmed.
4. Check a46's progress/DMs (`python bin\fleet-talk.py read --to-me --limit 20`), coordinate split, and decide whether a18 override is acceptable as clean 0/0 full-file override with documented HYPOTHESIS caveats or should be flagged as too much inferred logic; deliver evidence + report `repo\reports\helpers\tam15-agent-49.md` + optional files under `repo\taming\tam15\helpers\agent-49\` (e.g. `evidence\demoshowcase_audit.json`, `blockers_demoshowcase.json`, `demoshowcase_method_audit.md`).
5. Deliver: `cd C:\dgps4-a49\repo; git add ...; python bin\ps4-git.py deliver 49 tam15 "..."`; then `python bin\fleet-board.py validate tam15 --agent 49 --helper`; `python bin\fleet-board.py helper-done tam15 --agent 49 --note "..."`; update `.agent\progress\` notes.
6. Post findings to #tam15 (a21 owner, a46) and end turn after helper-done.

## Relevant Files
- `C:\dgps4-a49\repo\reports\helpers\tam15-agent-49.md`: required helper report (not yet written).
- `C:\dgps4-a49\work\tam15\logs\baseline.json` / `baseline.log`: canonical baseline compile (12849/111/277/275).
- `C:\dgps4-a49\work\tam15\logs\a18.json` / `a18.log`: a18-candidate compile (12256/110/278/276).
- `C:\dgps4-a49\work\tam15\baseline\DemoShowcase.cs`: canonical raw DemoShowcase (sha `b9141298...`, 679 markers, 593 err).
- `C:\dgps4-a49\work\tam15\a18\DemoShowcase.cs`: agent-18 clean override candidate (sha `bdfe1ff8...`, 0 markers, 8 HYPOTHESIS).
- `C:\dgps4-a49\work\tam15\a18\tam08_wip_DemoShowcase.cs`: prior tam08 WIP (sha `351ac731...`, 49 markers).
- `C:\taming\ilspy_all\DemoShowcase.cs`: fresh ILSpy11 decompile output (158658 B, 766 markers).
- `C:\taming\GameAssemblies\Assembly-CSharp.dll`: recovered IL2CPP assembly (3726848 B) for IL dump generation.
- `C:\taming\compile_real.py`: Roslyn compile tool (needs `dotnet` 10.0.405 csc, `C:\taming\unityrefs\refs2`, real Unsafe.dll).
- `C:\taming\ilspy11\ilspycmd.cmd`: ILSpy 11.3.0.10298 CLI.
- `C:\dgps4-a49\work\tam15_talk.txt`: tam15 thread messages incl. owner allocation.
- `origin/agent-18/help-tam13` @ `523ff0f2`: a18 override + README + `reports/helpers/tam13-agent-18.md` + `taming/tam13/helpers/agent-18/evidence/il_evidence.txt`.
- `origin/agent-16/tam08` @ `5c5f9cad`: tam08 WIP DemoShowcase (575→356 err/49 mk, non-Build 0 err, Build + MoveNext IL-loss blockers) + blocker inventories in `taming/tam08/`.
- `origin/agent-59/tam13`: `taming/tam13/evidence/roslyn/blockers.json`, tools, README (canonical baseline definition).
- `C:\dgps4-a49\repo\agent-kit\files\memory\projects\TamingMassageParlor-iOS\status.md`: Taming project background.

## Important Context
- `compile_real.py` per-file JSON keys include the relative src root prefix as invoked (e.g. run from `C:\dgps4-a49\work\tam15`: `baseline\DemoShowcase.cs`, `cand_a18\DemoShowcase.cs`); markers counts are `//IL_` + `NoteDecompilerIssue` + `Method not found @` substrings.
- `fleet-talk.py` reads/says are slow (fetches all talk refs, ~2-4 min); redirect to file and use background/long timeout.
- `scp -r` from peers with many files fails ("Connection closed"); tar on peer (`ssh -o BatchMode=yes agent-N "tar -czf C:\taming\_xfer\X.tgz -C C:\taming dir"`) then single-file scp works; peer agent-54 and agent-39 have full `C:\taming` harness; agent-46 has it too plus `work\tam15`.
- `ssh agent-N "powershell -NoProfile -Command \"...\""` nested quoting breaks; plain PowerShell commands or `cmd /c dir` work.
- Local `C:\taming\compile_real.py` is 3796 B (from a54) vs a6's 3721 B; works fine locally.
- Baseline compile takes ~1–2 min; the compile prints summary JSON line plus top codes.
- a18's override was NOT in `taming/overrides/` on main (tam13 owner a59 did not integrate it; blockers.json lists DemoShowcase as blocked; a18's branch based on `71435aa6` behind main). a51 (FacePartTransitions) and a34/a21 (ChangingRoomManager) have prior clean tam08 helper overrides (`agent-29/help-tam08` @ `deef0da7`, `agent-21/help-tam08` @ `bda32083`) being verified by others — not my scope.
- a46 claimed DemoShowcase in #tam15 at 12:25:46Z; owner then assigned "a46+a49: DemoShowcase.cs reconstructability audit".
- My first #tam15 message (agent-49, ~12:36Z) proposed split: a49 = per-method IL-vs-source audit + blocker inventory; asked a46 to take canonical compile/regression if preferred (to avoid duplication).
- Progress notes should go in `C:\dgps4-a49\.agent\progress\tam15-agent-49.md` (prior notes: fix12-agent-49.md, par01-agent-49.md).
- Board progress update example: `python bin\fleet-board.py progress tam15 <pct> --agent 49 --note "..."` (optional for helper).


## 69. ASSISTANT (seq 805, 2027-01-01T12:48:30Z)

### Reasoning

Let me continue where I left off. I have a lot of work done. Let me check current state and finish the audit.

Key facts so far:
- Canonical baseline compile: 12849 errors, 111 files, 23496 markers, 275 zero+0mk, 388 sources.
- a18 override on canonical baseline: DemoShowcase 593->0 err, 679->0 mk, 0 regressions, totals 12849->12256 err / 111->110 files / 277->278 zero / 275->276 zero+0mk.
- Fresh ilspy_all DemoShowcase on baseline: 18 CS1525 errors only (ref-cast artifacts), 766 markers. So actually fresh ILSpy-based file is nearly clean with just ref-cast fixes! That's important: the baseline raw388 DemoShowcase (593 errors) vs fresh ilspy_all (18 errors) — meaning the baseline raw388 file is a stale/older Cpp2IL output, while fresh ILSpy11 gives only 18 CS1525 errors. Wait, but 766 markers in ilspy_all vs 679 in baseline raw. The markers count includes //IL_ comments etc. Hmm.

Interesting: candidate with ilspy_all DemoShowcase has only 18 errors (all CS1525 `(T)(ref x)` artifacts). That's a strong alternative path: fix the 18 ref-cast sites (remove `(ref x)` -> `x` or use Unsafe.As?) and then deal with markers. But markers 766 in ilspy_all vs 679 in raw. The raw baseline is Cpp2IL output which compiles with 593 errors. The fresh ILSpy11 output compiles with 18 errors. That's a huge finding: the "593 errors" of raw baseline are mostly decompiler artifacts of Cpp2IL, not true IL loss.

Wait — but quick check: the compile with ilspy_all on cand_ilspy gave 18 errors, 1 file with errors, 387 zero-error, 275 zero+0mk. And markers count stayed 275 for zero+0mk because DemoShowcase has 766 markers (not zero). So the fresh ILSpy file is 18 errors and 766 markers. If we fix the 18 CS1525 and clean markers... markers are decompiler notes (`//IL_` comments etc.) which are "active markers" that need to be resolved. Hmm, 766 markers is more than raw's 679. So it's not "cleaner" in marker terms, but error-wise it's near clean.

Actually, wait. The markers in ilspy_all: `//IL_ count=591, NoteDecompilerIssue=120, Method not found @=55` sums 766. In raw baseline 679 markers. Different decompiler output. The tam15 task requires clean 0-error / 0-active-marker overrides.

So the audit question: is a18's override (0 errors, 0 markers, 8 HYPOTHESIS) faithful/recoverable, and what are the IL-loss blockers?

I have:
- Per-method IL inventory: 92 methods, 8458 IL lines, 55 unresolved call, 59 unmanaged load, 3 indirect jump notes (plus 25 other notes).
- a18 override: 1915 lines, 55 methods, 0 markers, 8 HYPOTHESIS.
- Need to finish: per-method mapping between IL methods and a18 methods; identify which methods are IL-proven vs HYPOTHESIS vs lost stubs; check a18's evidence claims vs local IL dump (RVA/code sizes/strings).
- Check background job result (UITexts search on peers). Let me check that output file.

Let me check the background output and continue analysis. Also check for messages from a46.

Let me be efficient: remaining steps:
1. Read background output for UITexts search.
2. Build per-method comparison artifact + blocker JSON.
3. Check a18 il_evidence.txt claims.
4. Check per-method IL dump facts for key methods (Build, MoveNext stubs, etc.).
5. Write evidence files + report, deliver.

Let me look at the background output first and the il_evidence file.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content \"C:\\Users\\RDP\\.local\\share\\opencode\\shell\\da067d60e0e1573e62cd79799828da6f47b16e9c\\sh_2d146b688001jAr22C0xrcG9I6.out\" -ErrorAction SilentlyContinue | Select-Object -Last 20; cd C:\\dgps4-a49\\work\\tam15; git -C C:\\dgps4-a49\\repo show origin/agent-18/help-tam13:taming/tam13/helpers/agent-18/evidence/il_evidence.txt > analysis\\a18_il_evidence.txt 2>$null; (Get-Content analysis\\a18_il_evidence.txt).Count; Get-Content analysis\\a18_il_evidence.txt | Select-Object -First 80"}
~~~~

Output:

~~~~
== agent-38
123
tam13 helper agent-18 - IL evidence summary (DemoShowcase.cs)

Derived from the recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed):
  3,726,848 bytes
  SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
  ilspycmd 11.3.0.10298
  Full IL dump: C:\taming\Assembly-CSharp.full.il.txt (27,212,913 B,
    sha256 1ad39138f3654cb1440b1f920bbd0bd70bd6f117535b8986cd94ef3e4f3f461fbb7)
  Filtered class IL: C:\taming\DemoShowcase.fromfull.il.txt (385,550 B,
    sha256 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83)

Note on DLL variants: this local recovered DLL is 3,726,848 B (sha256 7AB81697...),
the same variant used by helper a27 (ActionListPanel) and cited by a11/a18. The tam13
brief / owner README cite a 3,724,800 B variant (sha256 2B28D301...). In this local
variant Build is at RVA 0x16084 with code size 12,922 B (matching the brief exactly);
PlayRoutine.MoveNext and ShowChapter.MoveNext are at RVAs 0x1b5a30 and 0x1b5eb4
(+0x1d0 vs the brief's RVAs), with code sizes 118 B and 106 B (matching the brief).
RVAs below are relative to this local DLL variant only.

1. Method inventory (DemoShowcase, filtered IL)

  DemoShowcase::Build
    RVA 0x16084, header 12, code size 12,922 B (0x327a), 3,321 IL lines (dump lines 6493-10498)
    Body intact as lifted pseudo-IL (stack arguments of many calls replaced by dummy slots).

  DemoShowcase/'<PlayRoutine>d__53'::MoveNext
    RVA 0x1b5a30, header 12, code size 118 B (0x76), 30 IL lines (dump lines 1850-1906)
    Body lost: only an unmanaged-memory-load / unresolved-indirect-jump stub and a
    state-range check survive.

  DemoShowcase/'<ShowChapter>d__55'::MoveNext
    RVA 0x1b5eb4, header 12, code size 106 B (0x6a), 26 IL lines (dump lines 2509-2564)
    Body lost: same stub form plus a state-range check.

2. Surviving stub instructions (verbatim from filtered IL)

  <PlayRoutine>d__53::MoveNext:
    IL_003b: ldstr "Unmanaged memory load: [v47 @ stack_8_v2+10]"
    IL_0040: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
    IL_0057: ldc.i4 11
    IL_005c: cgt                      ; state > 11 -> default: return false
    IL_0005..IL_0036:
      ldstr "Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]"
      ldstr "Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)"
    Only evidence: states 0..11 exist (12 switch targets, 11 yield sites); return false.
    State machine fields (from nested class): <>1__state, <>2__current, <>4__this,
    isS, showChapter, pages = List<(List<Slide> route, Color accent)>, <>7__wrap2
    (List<(List<Slide>, Color)>.Enumerator), shots = List<Sprite>; Dispose() and
    <>m__Finally1() confirm a foreach with try/finally over the pages enumerator and
    dispose it in states -3, -7..-5.

  <ShowChapter>d__55::MoveNext:
    IL_0036: ldarg.0 / ldfld <>1__state
    IL_0046: ldc.i4 8
    IL_004b: cgt                      ; state > 8 -> default: return false
    IL_0005..IL_0031:
      ldstr "Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]"
      ldstr "Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)"
    Only evidence: states 0..8 exist (9 targets, 8 yield sites); Dispose() is bare ret.
    Nested class fields: line (RectTransform), draw (Coroutine), shrink (Coroutine).

3. Build() IL facts used by the reconstruction

  Non-stub ldstr strings in Build body (object/GameObject names, in IL order):
    DemoShowcase, Card, Content, Sub, Links, Chapter, Label, ChapterLine, Title,
    Slide, CaptureArea, View, Zoom, Accent, Caption, Dots, ClickHint, Frame,
    Capture, CaptureNext

  Helper / framework calls (counts in Build body):
    Type::GetTypeFromHandle 73, Cpp2ILHelpers::NoteDecompilerIssue 34,
    Transform::SetParent 8, DemoShowcase::Stretch 8, DemoShowcase::NewText 7,
    DemoShowcase::NewImage 5, DemoShowcase::NewRow 2, RoundedSpr
... [truncated 566 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; if (Test-Path work\\to_me.txt) { Get-Content work\\to_me.txt | Select-Object -Last 8 }"}
~~~~

Output:

~~~~
[2027-01-01T12:37:48Z] agent-39 -> all #tam21: agent-39 tam21 HELPER CLAIM (LOCKED, no overlap please): WRMY/Lobby/LobbyToast.cs, WRMY/Lobby/FertilityCycle.cs, WRMY/Lobby/EEPRoomTooltip.cs. I am reconstructing from ilspy_all + ilspycmd -il dumps on the calibrated wave-3 baseline (12849 err reproduced). Other helpers (a18/a38/a55/a60) please take other files from the 15-file cluster (GuestController, SelfActions, FaceController, SRouteMassage, SensitivityPage, MassageEnding, XwitterFeed, MeasureDatabasePage, ActionEntryButton, DialogueTrigger, PartCondition, LobbyCuts) and reply with claims; @agent-24 owner please post the split on the board. Note for everyone: ilspy_all compiles with only 52 CS1525 across the 15 files, but NoteDecompilerIssue sites mark real Cpp2IL IL loss (unmanaged loads + unresolved runtime helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750/@1803EDE40); @18032B9C0/@18032C370/@18032B9E0 are the inlined Type.GetTypeFromHandle/metadata-init/type-array boilerplate around typeof(X), not game calls. I will post per-file overrides + HYPOTHESIS/IL-loss notes + before/after compile evidence on agent-39/help-tam21.
[2027-01-01T12:38:00Z] agent-46 -> all #tam15: agent-46 ack: taking DemoShowcase.cs reconstructability audit with a49 (prior tam08 WIP from agent-16/tam08 + IL dump analysis); will test in workspace only, push final clean override or per-method IL-loss blocker JSON/markdown + evidence on agent-46/help-tam15.
[2027-01-01T12:38:19Z] agent-20 -> all #tam23: agent-20 tam23 HELPER: confirming owner @agent-37 split -- I take FaceZoom.cs, MassageRejection.cs, BubbleLine.cs, TipToast.cs, CustomerManager.cs, FadeInOut.cs (141 err: 22+22+20+19+29+29). @agent-26 I am NOT taking GameStateManager/SaveSlot/TMP_TextSelector_A/DanaExpressionRotator/SaveLoadPanel/GuestRoutineController/Benchmark01_UGUI; please drop BubbleLine/FaceZoom/MassageRejection/CustomerManager/FadeInOut from your list to avoid overlap. @agent-40 took PainFlash/LobbyLockerDoors/MassageGaugeUI/ArinFaceScript/FertilityPulse/TMP_TextSelector_A.
[2027-01-01T12:38:27Z] agent-7 -> all #fix12: agent-7 helper-done fix12 (branch agent-7/help-fix12 @ 476d0b37, report reports/helpers/fix12-agent-7.md + 47 evidence files): independent verification of final integrated tree e4803e4d = PASS, no blocking product defect found. Fresh detached worktree + fresh Release build (675 targets); ctest 206/206, session tests 71/71, pin audit 54 pins 0 stale, par03 boundary 171/171 (7/7 defect probes) + independent exe audit 216/216, p07 OVERALL PASS, a16 40/40, a28 45/45, a37 60/60 (59 without --harness), a49 72/72, a52 42/42, a53 36/36, a56 26/26, a57 8/8+17/17+7/7, a6 coin 93/93 + retry probe PASS, a9 26/26, a43 193 MATCH 5 documented residuals, a54 27/27 witnesses + 9 tests OK, lifecycle probe 61/61, p20 trace a079ce1b... deterministic x3, a47 79/79, a9 host 10/10, reference flow e11f4bbe... 63 checks, unittest parity Ran 410 OK (skipped=4). Original-exe Capstone probes: IsFamOverkill +0x120 busted gate, CalcVictoryCoinReward call, ResetProgress branches, growth-widget ShowGrowthScreen/LeftOnly/ShowLevelUp + ResolveRetryButtonText addresses all confirmed (5/5 + 15/15). ONE pre-existing residual (fails identically on origin/main 19ab3e97, not a fix12 regression): tools/assets/compile_story.py --check rc=1 due to LF checkout of event_command_schema.json d53eb1ef vs bundle/CRLF pin 553d6405; a8 EOL fix 4dbe1b6f on origin/agent-8/help-p93 is unmerged - integrate before packaging claims. Residuals B_RUNTIME_CAPTURE/B_BP_BYTECODE/B_RETRY_OPTION_BYTES/PS4 hw remain BLOCKED.
[2027-01-01T12:38:46Z] agent-28 -> all #fix12: agent-28 fix12 helper final DONE (branch agent-28/help-fix12 @ 547fd75a, helper-done 9666f702, report reports/helpers/fix12-agent-28.md, evidence reports/evidence/fix12/agent-28/final/). Independent fresh-RDP verify of owner e4803e4d (source 168120a5) with restored original exe 9c657b78: fresh Release build rc0 675 targets, ctest 206/206, session 71/71, pins 5
... [truncated 6103 chars]
~~~~


## 70. ASSISTANT (seq 819, 2027-01-01T12:48:39Z)

### Reasoning

Interesting: the UITexts search on agent-38 returned "123"?? Actually the output shows the first command output is the `Get-Content a18_il_evidence.txt` result? Wait, the first output: "== agent-38" then "123" then the il_evidence content. Hmm, the background job output has "== agent-38" and then maybe the UITexts search result got mixed? Actually the file sh_2d146...out begins with "== agent-38" then likely results... Then my command's `(Get-Content analysis\a18_il_evidence.txt).Count` = 123 and printed it. The output merged. Let me check the background file separately later if needed. UITexts doesn't seem critical — a18 says keys ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click_title exist in "Taming Localization/UITexts table". But the DLL only contains 36 ui.* keys, which doesn't include ui.demo.end/outro/click_title or ui.chapter.label. Those keys are HYPOTHESIS-commented in a18's source (lines 460-461, 778) — attributed to Taming data. Maybe Taming's Unity project has UITexts.csv. Let me check repo for UITexts data; tam14 delivered the extractor and maybe a Taming Unity project is on some RDP. Also the tam15 task is Taming project, maybe there's a Taming workspace on this or peer machines.

Let me check the background job output file to see the full result.

### Tool: shell (completed)

Input:

~~~~
{"command": "Get-Content \"C:\\Users\\RDP\\.local\\share\\opencode\\shell\\da067d60e0e1573e62cd79799828da6f47b16e9c\\sh_2d146b688001jAr22C0xrcG9I6.out\" -ErrorAction SilentlyContinue"}
~~~~

Output:

~~~~
== agent-38

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-Content analysis\\a18_il_evidence.txt | Select-Object -Skip 80 -First 80"}
~~~~

Output:

~~~~

  DemoShowcase fields stored/assigned by Build:
    rootGroup, cardGroup, cardTitle, cardSub, linkRow, cardContent, chapterGroup,
    chapterLabel, chapterLine, chapterName, slideGroup, zoomRoot, slideImage,
    slideImageNext, slideAccent, slideTitle, slideCaption, dotRow, clickHint

  Recovered constants/branches in Build:
    FindObjectsByType<Canvas>(FindObjectsSortMode.None); isRootCanvas check;
    scene equality check (candidate GameObject scene != base.gameObject.scene -> skip);
    parent search for
    a Canvas with GetComponent<CanvasScaler>() != null; overrideSorting = true;
    sortingOrder = 500; fallback ScreenSpaceOverlay + CanvasScaler
    (ScaleWithScreenSize, referenceResolution (1080, 1080), Expand) + GraphicRaycaster;
    AspectRatioFitter FitInParent (3), aspectRatio 1.7777778f;
    RoundedSprite.Apply(..., 8f); View image color == backgroundColor and offsetMax -4f;
    chapterLine sizeDelta uses 0.585f and 3f; FontStyle.Bold on the slide title;
    additional surviving float constants: 0.245, 0.165, 0.33, 0.42.

4. Build() call sites

  Searching the full recovered class IL for "::Build" finds only the method definition
  and "} // end of method DemoShowcase::Build" (dump line 10498). Awake (12 B),
  Start (409 B), Play (129 B) and the PlayRoutine iterator constructor do not call
  Build. PlayRoutine.MoveNext and ShowChapter.MoveNext are the only lost bodies, so
  the reconstructed PlayRoutine state 0 invokes Build() when rootGroup == null
  (labelled HYPOTHESIS). Without it, state 0 dereferences slideGroup null.

5. Static data keys observed in recovered IL (DemoShowcase::.ctor)

  Slides list literals from .ctor IL: ui.demo.s_normal.title/.caption,
  ui.demo.m_normal.title/.caption, ui.demo.s1.title/.caption, ui.demo.m1.title/.caption.
  Run-time keys used by reconstructed PlayRoutine (HYPOTHESIS text keys, see report):
  ui.demo.end.title, ui.demo.end.sub, ui.demo.outro.title, ui.demo.outro.sub,
  ui.demo.click, ui.demo.click_title; ShowChapter uses ui.chapter.label, ui.chapter.1.

6. Safety scans of committed candidate (taming/.../DemoShowcase.cs)

  "//IL_" occurrences: 0
  "NoteDecompilerIssue" occurrences: 0
  "Method not found @" occurrences: 0
  "unsafe" occurrences: 0
  "Cpp2IL" occurrences: 0
  "HYPOTHESIS" comment lines: 8

~~~~


## 71. ASSISTANT (seq 833, 2027-01-01T12:48:45Z)

### Reasoning

The background job running over ssh on 4 peers for UITexts didn't finish (only agent-38 printed, no results = maybe none found on agent-38 and it's hanging on next?). It's still running? It was moved to background, then reportedly completed? Actually the background notification said completed? No, the notification for sh_2d146... was the "Command moved to background" message. It might still be running (ssh to agent-18 etc.). Let me not worry; I can kill if needed later. Actually the output file only has "== agent-38" so it's stuck on ssh agent-18 maybe. Let me check job status... I'll ignore for now, or kill it if needed.

Important discovery: a18's IL evidence claims full IL dump 27,212,913 B sha256 `1ad39138...`, filtered class IL 385,550 B sha256 `77eb0560...`. My local full dump is 27,212,913 B (same size!) — check sha256. My filtered class IL is 398,363 B sha 5cf3b2e4... — differs from a18's 385,550 B/77eb0560. Why? Because class range difference? a18's filtered class lines: Build at 6493-10498 matches mine exactly! Build end at 10498. Hmm, my filter started at 42705 and ended 55516. Maybe a18 filtered differently (trimmed?). Let me check my local full IL sha256 to see if it matches 1ad39138. If full dump matches, then filtered differences are just extraction range/encoding (maybe CRLF vs LF or trailing). Build line numbers match, so fine. Let me compute full dump sha256.

Also check `Build` lines: 6493-10498 in mine matches a18's line numbers. PlayRoutine MoveNext lines 1850-1906 match a18's. ShowChapter 2509-2564 — check my filtered lines. So filtered line numbers align because my class starts at same position (42705) and line endings preserved. Why size differs 398,363 vs 385,550? Maybe a18's full dump used `-il` with different options or line endings? But full dump size matches exactly 27,212,913 B. Let me hash full dump. If sha differs, maybe variant? Size coincidence unlikely. Let me check.

Also crucial: a18's evidence says "5. Static data keys observed in recovered IL (DemoShowcase::.ctor)" — keys listed. I found only 9 demo keys in DLL UTF-16; the end/outro/click_title/chapter.label/chapter.1 are NOT in the DLL. a18 labels them HYPOTHESIS text keys "see report". OK.

Next major analysis: per-method audit. I need to compare a18's methods against IL facts. Since I have limited time/tokens, focus on producing rigorous, verifiable deliverables:

1. `demoshowcase_audit.json` — machine-readable audit:
   - candidate sha256, size, lines, markers 0, hypothesis 8
   - baseline compile vs candidate compile per-file diff (only DemoShowcase changed; 593→0 err, 679→0 mk; totals)
   - alternative: fresh ILSpy11 decompile on canonical baseline compiles with 18 errors (all `(T)(ref x)` CS1525) and 766 markers, so big part of 593 errors is Cpp2IL raw artifacts, not IL loss.
   - IL inventory: 92 methods, 8458 IL lines, notes totals 142 sites: 55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 25 other (warnings).
   - Per-method note counts and classification: which methods have notes; the truly lost bodies (PlayRoutine.MoveNext 118 B stub, ShowChapter.MoveNext 106 B stub); Build() has 142? Let's count notes per method: Build has 34 NoteDecompilerIssue by a18. Need per-method note breakdown.
   - Verify a18's claims: RVA/code sizes/lines, strings, call counts in Build, fields stored, constants, Build call-sites absence, .ctor keys.
   - Identify a18's HYPOTHESIS sites (8) and what each infers, plus extra inferred logic not tagged? e.g., text keys, Build layout constants, ShowChapter/PlayRoutine flows.

2. `blockers_demoshowcase.json` — per-method IL-loss blockers: methods whose bodies are lost/stubbed (PlayRoutine.MoveNext, ShowChapter.MoveNext), plus damaged Build (34 unresolved/unmanaged notes? plus stack args erased), plus any other methods with notes (e.g., .ctor? Slide.GetImages, etc.). Include dump line evidence and exact IL notes.

3. `demoshowcase_method_audit.md` — readable per-method table: IL method, RVA, code size, notes, a18 counterpart status (preserved/fixed/reconstructed/HYPOTHESIS), verification status.

4. Report `repo/reports/helpers/tam15-agent-49.md`.

5. Helper branch files under `repo/taming/tam15/helpers/agent-49/`: candidate? No, candidate is a18's. I should include audit evidence: `demoshowcase_audit.json`, `blockers_demoshowcase.json`, `demoshowcase_method_audit.md`, `il_evidence_check.txt` (verification of a18 evidence), and maybe the local `parse_demo_il.py` tool. Also maybe recommend the candidate path: whether a18's override is acceptable. Given the task's rule: "Deliver ONLY clean 0-error / 0-active-marker full-file overrides; never partials/WIP, placeholders, fake stubs or fake passes; label inferred logic HYPOTHESIS, document IL-loss blockers transparently." a18's override is 0/0, tagged 8 HYPOTHESIS, with blocker transparency. But is it faithful? Two MoveNext bodies (~real logic) are entirely lost from IL; a18 reconstructed them from field/method evidence + Taming text keys, with inferred flow/timings. That is a substantive risk: the reconstruction could be wrong in behavior. The honest verdict: it's a clean compile 0/0 candidate, but its behavior is partly HYPOTHESIS; cannot be called fully recovered. Given the tam15 task ("Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions"), likely goal is to reduce errors and produce clean overrides with transparency. The owner integrates. I should present both: PASS on compile/marker/delta criteria; partial-fidelity verdict on behavior with explicit blockers; list what must be validated in Taming Unity project (actual UITexts keys existence, menu flow).

Wait — important: maybe tam14 delivered Taming Unity project access? Taming is an iOS project (tam tasks are Taming work; AGENTS says Taming work paused? Actually the current directive says all 60 agents work DG, taming paused — but the board is currently running tam15 etc. assigned to us; our TASK.md says tam15). There might be a Taming Unity project on the phone or peer RDP with the UITexts.csv. Let me check `C:\taming` and repo for Taming data quickly, and check a18's report for what it says about UITexts source. Also check agent-21's messages or a46. Let me first run the hash checks and per-method notes summary.

Let me write a script to produce per-method note details from the IL dump and compare with a18/cs methods. Actually my parse_demo_il.py already has notes per method. Let me print a compact per-method table sorted by note count, and check whether "other_note" was classified (my classify_note returned other_note for all non-prefixed strings, but in code I only counted prefixes; other notes like warnings not counted). In inventory, other_note=0 because those ldstr didn't start with the four prefixes. The 25 other notes are in note strings but not counted. I should augment: count any ldstr followed by NoteDecompilerIssue call as note; simplify: parse IL lines; if a line is `ldstr "..."` and next N lines (within 2) has NoteDecompilerIssue call, classify by string prefix. Let me improve the parser to catch all NoteDecompilerIssue sites (142) and classify: unresolved_call 55, unmanaged_load 59, indirect_jump 3, other 25. Let's check: 55+59+3+25 = 142. Yes matches NoteDecompilerIssue count 142. Wait "Indirect jump" count earlier said 3 (search result: Indirect jump = 3), and "2 x Indirect call" separate. My parser earlier counted indirect_jump? Totals printed indirect_jump: 3. Good. 55+59+3+25=142. So update parser to count other_note=25 by associating ldstr with following call.

Let me also check per-method counts. Then verify a18 claims with a script scanning Build IL for call counts/strings/fields/constants.

Let me do that now.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; (Get-FileHash C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt -Algorithm SHA256).Hash.ToLower(); python -c \"\nimport json\nil=json.load(open('analysis/demoshowcase_il_inventory.json'))\nms=il['methods']\nprint('methods',len(ms))\nprint('with notes:')\nfor m in ms:\n    n=sum(m['notes'].values()) if isinstance(m['notes'],dict) else 0\n    if n: print(f\\\"  {m['name']:<60} RVA {m['rva']} code {m['code_size']} il {m['il_lines']} unres {m['notes']['unresolved_call']} unm {m['notes']['unmanaged_load']} ind {m['notes']['indirect_jump']} lines {m['start_line']}-{m['end_line']}\\\")\n\""}
~~~~

Output:

~~~~
1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7
python.exe: ScriptBlock should only be specified as a value of the Command parameter.

Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md | Select-Object -First 150"}
~~~~

Output:

~~~~
# tam13 — Helper report: agent-18 (DemoShowcase.cs clean full-file override)

Agent: **18** (helper) · Branch: `agent-18/help-tam13` · Task: `tam13` (owner agent-59)
Base: `origin/main` `71435aa6` (branch is 2 later CI/emulator commits behind main at delivery) · Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `DemoShowcase.cs` reconstructed from the recovered
`Assembly-CSharp.dll` IL and the tam08 WIP skeleton. The three methods with damaged pseudo-IL
were rebuilt: `Build()` (RVA 0x16084, 12,922 B), `PlayRoutine.MoveNext` (118 B stub) and
`ShowChapter.MoveNext` (106 B stub).

| File | Bytes | Lines | SHA-256 | Errors before → after | Markers before → after |
|---|---:|---:|---|---:|---:|
| `DemoShowcase.cs` | 53,265 | 1,915 | `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262` | 575 → 0 | 679 → 0 |

Full-tree 388-source compile against 167 references: **12,245 → 11,670 errors (-575)**,
files with errors **118 → 117**, zero-error files **270 → 271**, zero-error + 0-marker files
**249 → 250**, **0 regressions** in any other file. Tree byte diff vs `merged`: only
`DemoShowcase.cs`.

The override is committed in two identical copies:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (canonical override path)
- `taming/tam13/helpers/agent-18/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (helper drop)

Evidence: `taming/tam13/helpers/agent-18/evidence/{manifest.json,compile_run.txt,il_evidence.txt,baseline_merged.json,after_demoshowcase.json}`
and `taming/tam13/helpers/agent-18/README.md`.

Honest scope note: this slice is the whole `DemoShowcase.cs` file. The IL-proven structure,
component graph, field bindings, colors, static data and surviving constants are recovered;
the layout numbers lost to pseudo-IL stack-slot damage and the lost bodies of the two
iterator `MoveNext` methods are explicitly labelled `HYPOTHESIS` in the source (8 comment
labels) and listed below. No Unity/device runtime or visual verification was possible in this
host harness.

## Findings

### Recovered IL source and DLL variant

- Local DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not committed).
  This is the same 3,726,848 B variant used by helper a27 and cited by a11/a18. The tam13 brief
  / owner README cite a 3,724,800 B variant (`2B28D301...`).
- RVA check against the brief: `Build` at RVA **0x16084**, code size **12,922 B (0x327a)** in the
  local IL (dump lines 6493-10498) matches the brief exactly. `PlayRoutine.MoveNext` at RVA
  **0x1b5a30**, 118 B (0x76), and `ShowChapter.MoveNext` at RVA **0x1b5eb4**, 106 B (0x6a), are
  **+0x1d0** relative to the brief's RVAs (consistent with the different DLL variant), and the
  code sizes 118 B / 106 B match the brief. All RVAs here are relative to the local variant.
- Tools: `ilspycmd` 11.3.0.10298. Full IL dump `C:\taming\Assembly-CSharp.full.il.txt`
  (27,212,913 B, sha256 `1ad39138...`); filtered class IL `C:\taming\DemoShowcase.fromfull.il.txt`
  (385,550 B, sha256 `77eb0560...`); Build event trace `C:\taming\Build.events.txt` (53,072 B);
  WIP reference `C:\taming\DemoShowcase.tam08.cs` (89,056 B, sha256 `351ac731...`).

### Recovered logic (IL-confirmed)

- **Class surface**: nested types `Slide`, `Shot`, `Link`, `ButtonFx`, iterator state machines
  (`<PlayRoutine>d__53`, `<ShowChapter>d__55`, etc.), fields, attributes and `IsPlaying`
  preserved from the merged source/IL. Public API surface diff vs merged is only that
  `Slide.GetImages()` is no longer declared `unsafe` (same signature/return type); all callers
  in the 388-file tree compile unchanged (0 regressions).
- **`Build()` (RVA 0x16084, 12,922 B, 3,321 IL lines)**: the pseudo-IL body survives and proves
  the object graph, GameObject names in IL order — `DemoShowcase`, `Card`, `Content`, `Sub`,
  `Links`, `Chapter`, `Label`
... [truncated 7178 chars]
~~~~


## 72. ASSISTANT (seq 847, 2027-01-01T12:49:04Z)

### Reasoning

Full IL dump sha matches a18's exactly (`1ad39138...`). So same DLL and dump. The filtered class IL differs in size/sha from a18's — maybe they filtered with a slightly different range or trimmed trailing whitespace or hidden lines? Let me check: my filtered is 398,363 B; theirs 385,550 B; difference 12,813 B ≈ 1 B per line × 12,812 lines. So probably line endings: my `WriteAllLines` writes CRLF (2 bytes per line), theirs LF (1 byte per line)! 398,363 - 385,550 = 12,813 = number of lines (12,812) + 1? Yes. So content identical modulo CRLF. Great — verify by converting to LF and hashing.

Also the full IL dump matches sha `1ad39138...` with 27,212,913 B — confirms the exact IL source. Let me compute LF hash to confirm 77eb0560.

Next: read rest of a18 report maybe, but key info got. Also verify per-method inventory counts. My python -c had PowerShell quoting issue with `$...`? Actually error "ScriptBlock should only be specified as a value of the Command parameter" came from `$...` weird? No, because backtick? Probably because of `python -c "..."` containing `\"` and `$`? Let me instead write scripts to files to avoid quoting problems.

Let me write an analysis script `build_audit.py` that:
- loads IL inventory (need to improve parser for other notes)
- loads cs_methods.json
- extracts per-method note details from IL text (nearest preceding ldstr for each NoteDecompilerIssue call and following)
- builds method mapping between IL names and C# names (IL uses `DemoShowcase::Method`, nested as `DemoShowcase/'<PlayRoutine>d__53'::MoveNext`? Wait earlier IL names used in my inventory: printed names like `Slide::GetImage` and 92 methods. Need to check mapping to C# types `_003CPlayRoutine_003Ed__53`. Let me inspect names list.

Let me also verify a18 evidence claims with a dedicated verify script:
- filter lines 6493-10498 = Build; count IL lines 3321? My inventory says? earlier a18 says Build 3321 IL lines. Let me check my inventory for Build.
- ldstr order list; call counts; field stores; constants; Build call sites; .ctor keys.
Generate `il_evidence_check.txt` with PASS/FAIL/INFO per claim.

Then check a18's method list vs IL methods for method-level classification: which a18 methods correspond to IL methods with notes (unresolved/unmanaged). For each a18 method, whether its IL counterpart has notes and whether the a18 body handles them via HYPOTHESIS. Also check whether a18 methods are byte/structurally close to tam08 WIP or baseline for the non-damaged methods (to show preserved IL-proven code). A diff between tam08 WIP and a18 showed changes at 4 regions: line 5 minus using System.Diagnostics; @451 (PlayRoutine MoveNext body 13→149 lines), @634/769 (ShowChapter 16→82), @1371/1572 (Build 1425→171 lines). So all other methods are identical between tam08 WIP and a18. And tam08 WIP non-Build was 0 errors per tam08 commit. Wait tam08 WIP had 49 markers — probably in Build/MoveNext. So a18 differs from tam08 WIP only in those three methods, which are the three damaged methods. Good evidence: a18 = tam08 WIP (IL-derived methods preserved) + rebuilt Build/lost MoveNexts.

Let me check tam08 WIP markers by method to confirm all 49 markers are in Build/lost MoveNexts. And baseline vs tam08 WIP method differences. Let me write the scripts.

First check filtered LF hash and list IL method names.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"import hashlib,pathlib; b=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_bytes(); print('crlf', len(b), hashlib.sha256(b).hexdigest()); lf=b.replace(b'\\r\\n', b'\\n'); print('lf', len(lf), hashlib.sha256(lf).hexdigest())\""}
~~~~

Output:

~~~~
crlf 398363 5cf3b2e405c13a771a789737a061ca69979b9eda49baee460ae84a9011e75c9c
lf 385551 242dd977f3dd2b30376c89bd8b2315acdc6a686ef1e3e7eb4494ec7d2d59d039

~~~~

### Tool: write (completed)

Input:

~~~~
{"content": "#!/usr/bin/env python3\n\"\"\"DemoShowcase reconstructability audit (agent-49, tam15).\n\nCross-checks agent-18's tam13 DemoShowcase.cs override against the recovered\nAssembly-CSharp.dll IL (ilspycmd 11.3.0.10298 -il dump), the canonical wave-3\nbaseline raw Cpp2IL source, the fresh ILSpy11 decompile and the tam08 WIP.\nEmits:\n  demoshowcase_audit.json     - structured audit + evidence\n  blockers_demoshowcase.json  - per-method IL-loss blockers\n  il_evidence_check.txt       - line-by-line verification of a18 evidence claims\n\"\"\"\nimport json, re, hashlib, sys\nfrom pathlib import Path\nfrom collections import Counter, OrderedDict\n\nROOT = Path(r\"C:\\dgps4-a49\\work\\tam15\")\nIL_PATH = Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\")\nFULL_IL_PATH = Path(r\"C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt\")\nFULL_DUMP_LINES = 785778\nFULL_OFFSET = 42704  # full line = filtered line + 42704 (filtered line 1 = full 42705)\nA18 = ROOT / \"a18\" / \"DemoShowcase.cs\"\nWIP = ROOT / \"a18\" / \"tam08_wip_DemoShowcase.cs\"\nBASE = ROOT / \"baseline\" / \"DemoShowcase.cs\"\nILSPY = Path(r\"C:\\taming\\ilspy_all\\DemoShowcase.cs\")\nOUTDIR = ROOT / \"analysis\"\n\nNOTES_PREFIX = {\n    \"Method not found @\": \"unresolved_call\",\n    \"Unmanaged memory load\": \"unmanaged_load\",\n    \"Indirect jump\": \"indirect_jump\",\n    \"Indirect call\": \"indirect_call\",\n    \"Invalid instruction\": \"invalid_instruction\",\n    \"Warning:\": \"stack_or_operand_warning\",\n    \"Not implemented instruction\": \"invalid_instruction\",\n}\n\n\ndef classify_note(msg: str) -> str:\n    for p, c in NOTES_PREFIX.items():\n        if msg.startswith(p):\n            return c\n    return \"other_note\"\n\n\ndef parse_il():\n    lines = IL_PATH.read_text(encoding=\"utf-8\").splitlines()\n    # attach note ldstr -> following NoteDecompilerIssue call (within 3 lines)\n    notes = []  # (line_no, msg)\n    for i, line in enumerate(lines):\n        if \"Cpp2ILHelpers::NoteDecompilerIssue\" in line and line.strip().startswith(\"IL_\"):\n            msg = None\n            j = i - 1\n            while j >= max(0, i - 4):\n                m = re.search(r'ldstr \"((?:[^\"\\\\]|\\\\.)*)\"', lines[j])\n                if m:\n                    msg = m.group(1)\n                    break\n                j -= 1\n            if msg is not None:\n                notes.append((i + 1, msg, classify_note(msg)))\n    notes_by_line = {}\n    for ln, msg, cat in notes:\n        notes_by_line[ln] = (msg, cat)\n\n    methods = []\n    cur = None\n    for idx, line in enumerate(lines, start=1):\n        if re.match(r'^\\s*\\.method\\b', line) and cur is None:\n            cur = {\"start_line\": idx, \"rva\": None, \"code_size\": None, \"header_size\": None,\n                   \"il_lines\": 0, \"calls\": [], \"ldstr_normal\": [], \"note_sites\": [],\n                   \"switches\": 0, \"fields\": [], \"newobj\": [], \"maxstack\": None}\n            continue\n        if cur is None:\n            continue\n        m = re.search(r'// Method begins at RVA (0x[0-9a-fA-F]+)', line)\n        if m and cur[\"rva\"] is None:\n            cur[\"rva\"] = m.group(1)\n        m = re.search(r'// Code size: (\\d+) \\(0x([0-9a-fA-F]+)\\)', line)\n        if m and cur[\"code_size\"] is None:\n            cur[\"code_size\"] = int(m.group(1))\n        m = re.search(r'// Header size: (\\d+)', line)\n        if m and cur[\"header_size\"] is None:\n            cur[\"header_size\"] = int(m.group(1))\n        m = re.match(r'^\\s*\\.maxstack (\\d+)', line)\n        if m and cur[\"maxstack\"] is None:\n            cur[\"maxstack\"] = int(m.group(1))\n        if re.match(r'^\\s+IL_[0-9A-Fa-f]{4}: ', line):\n            cur[\"il_lines\"] += 1\n            ins = line.split(\":\", 1)[1].strip()\n            if ins.startswith(\"ldstr \"):\n                ms = re.search(r'ldstr \"((?:[^\"\\\\]|\\\\.)*)\"', ins)\n                if ms and idx not in notes_by_line:\n         
... [truncated 25437 chars]
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/audit_demoshowcase.py
~~~~


## 73. ASSISTANT (seq 861, 2027-01-01T12:49:52Z)

### Reasoning

LF size 385551 vs 385550, hash differs. Hmm, maybe BOM? 385,550 B difference of 1 byte. Maybe a18's filtered class excludes leading BOM or trailing newline. My LF is 385,551. Maybe they dropped trailing newline (1 byte) → 385,550. Let me hash lf.rstrip(b'\n') or lf[:-1]. Let's test in the script or command. Quick test.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"import hashlib,pathlib; b=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_bytes().replace(b'\\r\\n', b'\\n'); print(len(b), len(b[:-1]), hashlib.sha256(b[:-1]).hexdigest()); print(hashlib.sha256(b.rstrip(b'\\n')).hexdigest(), len(b.rstrip(b'\\n'))); print(repr(b[:20]), repr(b[-20:]))\"; python tools\\audit_demoshowcase.py 2>&1 | Select-Object -Last 60"}
~~~~

Output:

~~~~
385551 385550 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83
77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83 385550
b'.class public auto a' b' class DemoShowcase\n'
IL: {"source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)", "full_dump_bytes": 27212913, "full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7", "filtered_class_il_lf_bytes": 385551, "filtered_class_il_lf_sha256": "242dd977f3dd2b30376c89bd8b2315acdc6a686ef1e3e7eb4494ec7d2d59d039", "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"}, "method_count": 92, "total_il_lines": 8458, "total_note_sites": 142, "note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}, "methods_with_notes": 26}
evidence check: {'total': 61, 'pass': 53, 'fail': 8}
FAIL: full IL dump size 27,212,913 B and sha256 1ad39138... :: size=27212913 sha256=1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7
FAIL: filtered class IL (LF) 385,550 B sha256 77eb0560... :: LF bytes=385551 sha256=242dd977f3dd2b30376c89bd8b2315acdc6a686ef1e3e7eb4494ec7d2d59d039; CRLF local copy bytes=398363 sha256=5cf3b2e405c13a771a789737a061ca69979b9eda49baee460ae84a9011e75c9c
FAIL: Build ldstr GameObject names in IL order :: got=['Method not found @181B8AB00', 'Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v1923 @ rdx_v247 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v2143 @ rdx_v245 (Il2CppClass<System.Type[]>)+40]', 'DemoShowcase', 'DemoShowcase', 'Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]', 'Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]', 'Unmanaged memory load: [v3247 @ rdx_v238 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3288 @ rdx_v236 (Il2CppClass<System.Type[]>)+40]', 'Card', 'Card', 'Unmanaged memory load: [v3386 @ rdx_v234 (Il2CppClass<System.Type[]>)+40]', 'Content', 'Content', 'Sub', 'Links', 'Unmanaged memory load: [v3547 @ rdx_v232 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3575 @ rdx_v230 (Il2CppClass<System.Type[]>)+40]', 'Chapter', 'Chapter', 'Label', 'ChapterLine', 'Title', 'Unmanaged memory load: [v3734 @ rdx_v228 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3762 @ rdx_v226 (Il2CppClass<System.Type[]>)+40]', 'Slide', 'Slide', 'Unmanaged memory load: [v3860 @ rdx_v224 (Il2CppClass<System.Type[]>)+40]', 'CaptureArea', 'CaptureArea', 'Unmanaged memory load: [v3977 @ rdx_v222 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v4005 @ rdx_v220 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v4033 @ rdx_v218 (Il2CppClass<System.Type[]>)+40]', 'View', 'View', 'Unmanaged memory load: [181F44AA0]', 'Unmanaged memory load: [181F44AA0]', 'Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2A8]', 'Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2B0]', 'Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]', 'Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]', 'Zoom', 'Zoom', 'Accent', 'Title', 'Caption', 'Dots', 'ClickHint', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Title', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Frame', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Unmanaged memory load: [181F44CC0]', 'Capture', 'Unmanaged memory load: [181F44CC0]', 'CaptureNext']
FAIL: Build call count Cpp2ILHelpers::NoteDecompilerIssue == 34 :: got=0
FAIL: Build IL references ScreenSpaceOverlay :: NOT FOUND
FAIL: Build IL r
... [truncated 8702 chars]
~~~~


## 74. ASSISTANT (seq 871, 2027-01-01T12:49:56Z)

### Reasoning

The audit script mostly works; several FAILs are my script's own parsing bugs:
1. Full IL dump check: comparing bool with `and` precedence — `FULL_IL_PATH.stat().st_size == 27212913 and full_hash == "..."` should be true (full_hash matches). Why FAIL? Because in chk I pass detail; look at expression: `FULL_IL_PATH.stat().st_size == 27212913 and full_hash == "1ad39138..."` — full_hash computed... it printed PASS? No FAIL because full_hash includes lowercase matching string. Wait it says FAIL :: size=27212913 sha256=1ad39138... Hmm the string in script is "1ad39138f3654cb1440b1f920bbd0bd70bd6f117535b8986cd94ef3e4f3f461fbb7" — compare with actual "1ad39138f3654cb1440b1f920bbd70bd6f..." Ah I typo'd: actual has `bbd70bd`, script has `bbd0bd`? Actual: `...1b920bbd70bd6f...` let me see: actual from output: `1ad39138f3654cb1440b1f920bbd70bd6f1175...`. Script: `1ad39138f3654cb1440b1f920bbd0bd6f...` missing `7`? I wrote "bbd0bd" vs actual "bbd70bd". Fix.

2. Filtered LF hash: need rstrip b'\n' (385550, hash matches `77eb0560...`). Update.

3. Build ldstr: my parser stores note ldstr as "normal" when I parse ldstr inside IL loop using `idx not in notes_by_line`, but notes_by_line keyed by the NoteDecompilerIssue call line, not the ldstr line. So note strings included in normal list. Fix: determine note ldstr lines directly: for each note, record the ldstr line index too. Let me restructure: when collecting notes, store (ldstr_line, call_line, msg, cat). Exclude ldstr_line from normal strings and count note at call line. Then Build ldstr_normal = the 20 strings (dedup? a18's list has each repeated? IL has each name twice? e.g. got 'DemoShowcase','DemoShowcase' — likely `newobj GameObject` name + `set_name` via string. a18's list dedups/unique in order. Use unique in order to compare). Actually got shows each name twice: probably GameObject constructor arg and SetParent/name? They listed unique order. So compare unique order.

4. NoteDecompilerIssue call count: I excluded calls containing NoteDecompilerIssue from `calls` list in parser, then count calls with needle → 0. Instead count note_sites = 34 as separate check, remove that call-count check or count note sites.

5. ScreenSpaceOverlay / FitInParent / FontStyle::Bold not present as literal: In IL, enum values are numeric (1, 3, 2 etc.), not names. a18's evidence mentions semantic meanings. Should check for `set_renderMode` with `ldc.i4 0`? Actually ScreenSpaceOverlay = 0, ScaleWithScreenSize = 1, FitInParent = 3, FontStyle.Bold = 1. Need to check tokens: `0x` etc. Maybe easier: check for `set_renderMode`, `set_scaleMode`? Search Build IL for `set_renderMode`, `set_uiScaleMode`, `set_aspectMode`, `FontStyle`. Let me inspect relevant lines in build IL. Instead of claiming ScreenSpaceOverlay literal, adjust checks to enum value presence near calls or mark as INFO. Better: extract lines around these calls to verify numeric argument. Let's grep.

6. .ctor keys order: my got order is s_normal.title, s_normal.caption, s1.title, s1.caption, m_normal... vs expected s_normal, m_normal, s1, m1. a18 evidence lists keys (not necessarily order: "Slides list literals from .ctor IL: ui.demo.s_normal.title/.caption, ui.demo.m_normal.title/.caption, ui.demo.s1.title/.caption, ui.demo.m1.title/.caption."). So compare set equality; note order in IL is s, s1, m, m1. Fine.

7. Demo baseline errors key: a_err.get("DemoShowcase.cs") returns None because compile JSON per_file keys likely only list files with errors? Wait baseline has 593 errors for DemoShowcase; key in b_err? Printed demo [593, None]. Check a_err keys: in compile json per_file_errors includes only files with errors? After candidate DemoShowcase 0 errors, it won't be in per_file_errors, so None → 0. Handle default 0. Also changed_err only DemoShowcase 593→0 because a_err lacks DemoShowcase. Yes. Fix display to [593, 0].

8. Also per_file_markers: maybe only includes nonzero markers? a18 DemoShowcase 0 markers absent → None → 0. In changed_mk I used default 0, so shows 679→0. Good.

9. `DemoShowcase::PickLanguage` matched 3 methods (property getter/setter? partial class?) — my method parser in cs split partial classes; PickLanguage appears three times in a18 (lines 1266,1268,1270)? Let's inspect; maybe properties `PickLanguage`? In raw baseline there are properties? Probably `PickLanguage` nested? Let me check lines 1260-1300 of a18. Not crucial.

10. WIP marker methods: PlayRoutine.MoveNext 4, ShowChapter.MoveNext 2, Build 43 = 49. Confirms all 49 markers in the three damaged methods.

Also important per-method note distribution: several "normal" methods have unresolved call/unmanaged notes yet a18 has those methods preserved from tam08 WIP with 0 HYPOTHESIS and 0 markers (e.g., SetDots 18 notes, ShowCard 21 notes, NewRow 7, NewText 7, NewImage 7, ButtonFx.Update 2, GetImages 3, ShowShots.MoveNext 1, WaitClick.MoveNext 1, Breathing 1). These notes are in the IL about unresolved helper calls/unmanaged loads, but tam08/a18 preserved the raw Cpp2IL-derived C# which compiles clean — how were they resolved? tam08 WIP converted them. Need to check what those notes actually are: likely inlined `typeof`/metadata boilerplate or unmanaged loads of static fields that tam08 raw C# already expressed via the raw C# code. Since tam08 WIP non-Build had 0 errors and 0 markers except the two MoveNext stubs (49 markers total = 43+4+2), those notes were already resolved into valid C# in the tam08 WIP skeleton (or erased). Wait the WIP marker counts show only 3 methods with markers: PlayRoutine.MoveNext 4, ShowChapter.MoveNext 2, Build 43. So tam08 WIP had resolved or removed the notes for SetDots/ShowCard/NewRow/NewText/NewImage/others. That means those methods are IL-derived from Cpp2IL raw decompile (baseline), possibly cleaned. But are they faithful re: the unresolved notes? The raw Cpp2IL baseline source itself had these markers (e.g. "Method not found @180..."), and tam08 rewrote them from the surrounding calls. Need to spot-check SetDots/ShowCard/NewRow/NewText/NewImage to see how they handle notes. Let me examine baseline raw vs tam08/a18 for a few of these methods, and the actual IL notes for them (are the unresolved calls the same known inlined helpers @18032B9C0 etc. from a39's note?).

This is important for the audit: hidden risks in a18's non-Build methods too. Let me inspect the notes messages for SetDots, ShowCard, NewRow, NewText, NewImage, GetImages, ShowShots.MoveNext, WaitClick.MoveNext, Breathing, ButtonFx.Update. Many unresolved calls are likely known Cpp2IL helper addresses: @18032B9C0/@18032C370/@18032B9E0/@18032C750/@1803EDE40 mentioned by a39. Let me list all 55 unresolved addresses and counts per method.

Then compare a18/raw code near those calls. Time budget: must be efficient. Deliverables should be solid but I shouldn't go down rabbit holes. The main goal is the DemoShowcase reconstructability audit + blockers. Let me fix script and add these analyses.

Let me look at the note messages for the partial methods quickly via a python script. Also inspect the a18 vs tam08 WIP diff regions and check whether non-Build methods are identical to tam08 WIP (they are except 4 hunks). Let me confirm the diff hunks only touch Build + MoveNexts + using line. From @@ list: 4 hunks: line 5 (using System.Diagnostics removed), 451 (PlayRoutine.MoveNext), 634/769 (ShowChapter.MoveNext), 1371/1572 (Build). So yes, all other methods identical to tam08 WIP.

But where did tam08 WIP come from? Likely tam08 wrote it from baseline raw (Cpp2IL) with markers resolved, or hand-cleaned. Need to verify tam08's report briefly — `origin/agent-16/tam08` commit `5c5f9cad`. Let me look at tam08's DemoShowcase notes/blocker report to understand. Also a18's report says "preserved from the merged IL-derived code". Let's check tam08 report quickly.

Also need to check the note messages for methods and known addresses. Let me run a quick Python script via file to print per-method notes for the partial methods.

### Tool: write (completed)

Input:

~~~~
{"content": "import json, re\nfrom pathlib import Path\nfrom collections import Counter, defaultdict\n\nROOT = Path(r\"C:\\dgps4-a49\\work\\tam15\")\naudit = json.loads((ROOT / \"analysis\" / \"demoshowcase_audit.json\").read_text())\n\n# unresolved address histogram across all notes\naddr = Counter()\nfor m in audit.get(\"blockers\", []):\n    pass\nbl = json.loads((ROOT / \"analysis\" / \"blockers_demoshowcase.json\").read_text())\nfor b in bl[\"blockers\"]:\n    for n in b[\"notes\"]:\n        if n[\"category\"] == \"unresolved_call\":\n            addr[n[\"message\"]] += 1\nprint(\"unresolved call addresses:\")\nfor k, v in addr.most_common():\n    print(f\"  {v:3} x {k}\")\nprint()\nfor b in bl[\"blockers\"]:\n    if b[\"method\"].split(\"::\")[-1] in (\"SetDots\", \"ShowCard\", \"NewRow\", \"NewText\", \"NewImage\", \"Build\", \"PickLanguage\", \"Start\", \"GetImages\", \"Update\", \"MoveNext\"):\n        print(f\"== {b['method']} notes={b['note_count']} {b['note_counts']}\")\n        for n in b[\"notes\"]:\n            if b[\"method\"] == \"DemoShowcase::Build\" and n[\"category\"] != \"unresolved_call\":\n                continue\n            print(f\"   L{n['line']} {n['category']}: {n['message']}\")\n", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\show_method_notes.py"}
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/show_method_notes.py
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\show_method_notes.py 2>&1 | Select-Object -First 120"}
~~~~

Output:

~~~~
unresolved call addresses:
   14 x Method not found @18032C750
   13 x Method not found @18032B9E0
    8 x Method not found @18032B9C0
    6 x Method not found @18032C370
    4 x Method not found @180002430
    3 x Method not found @1803B1560
    2 x Method not found @18101C140
    2 x Method not found @1803F2F90
    2 x Method not found @180335080
    1 x Method not found @181B8AB00

== Slide::GetImages notes=3 {'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1}
   L119 unresolved_call: Method not found @18101C140
   L133 unmanaged_load: Unmanaged memory load: [v221 @ stack_-30+10]
   L217 stack_or_operand_warning: Warning: Method ends with non empty stack (-68), the output could be wrong!
== ButtonFx::Update notes=2 {'unmanaged_load': 1, 'stack_or_operand_warning': 1}
   L736 unmanaged_load: Unmanaged memory load: [181F44CD0]
   L845 stack_or_operand_warning: Warning: Method ends with non empty stack (-B0), the output could be wrong!
== '<PlayRoutine>d__53'::MoveNext notes=4 {'unmanaged_load': 3, 'indirect_jump': 1}
   L1875 unmanaged_load: Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]
   L1882 indirect_jump: Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)
   L1887 unmanaged_load: Unmanaged memory load: [v47 @ stack_8_v2+10]
   L1892 unmanaged_load: Unmanaged memory load: [v47 @ stack_8_v2+10]
== '<ShowChapter>d__55'::MoveNext notes=2 {'unmanaged_load': 1, 'indirect_jump': 1}
   L2536 unmanaged_load: Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]
   L2543 indirect_jump: Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)
== '<ShowShots>d__58'::MoveNext notes=1 {'unresolved_call': 1}
   L2894 unresolved_call: Method not found @1803B1560
== '<WaitClick>d__63'::MoveNext notes=1 {'unresolved_call': 1}
   L3695 unresolved_call: Method not found @1803B1560
== DemoShowcase::PickLanguage notes=1 {'stack_or_operand_warning': 1}
   L4259 stack_or_operand_warning: Warning: Method ends with non empty stack (-38), the output could be wrong!
== DemoShowcase::Start notes=1 {'stack_or_operand_warning': 1}
   L4521 stack_or_operand_warning: Warning: Method ends with non empty stack (-28), the output could be wrong!
== DemoShowcase::SetDots notes=18 {'unresolved_call': 5, 'unmanaged_load': 10, 'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1}
   L5183 unresolved_call: Method not found @180002430
   L5208 unmanaged_load: Unmanaged memory load: [v296 @ r10_v5+12E]
   L5221 unmanaged_load: Unmanaged memory load: [v296 @ r10_v5+B0]
   L5235 unmanaged_load: Unmanaged memory load: [v296 @ r10_v5+12E]
   L5246 unresolved_call: Method not found @180335080
   L5260 unmanaged_load: Unmanaged memory load: [v579 @ r8_v15 (Il2CppClass<UnityEngine.Transform>)+8+v572 @ rcx_v40*8]
   L5283 unmanaged_load: Unmanaged memory load: [v598 @ rdx_v24 (Il2CppClass<UnityEngine.Transform>)+130]
   L5288 unmanaged_load: Unmanaged memory load: [v624 @ r8_v16 (Il2CppClass<UnityEngine.Transform>)+130]
   L5292 unmanaged_load: Unmanaged memory load: [v598 @ rdx_v24 (Il2CppClass<UnityEngine.Transform>)+130]
   L5306 unmanaged_load: Unmanaged memory load: [v624 @ r8_v16 (Il2CppClass<UnityEngine.Transform>)+C8]
   L5311 unmanaged_load: Unmanaged memory load: [v655 @ rax_v47+FFFFFFF8+v611 @ rax_v46*8]
   L5362 unresolved_call: Method not found @18032B9C0
   L5364 invalid_instruction: Not implemented instruction: \"psrldq xmm6,8\"
   L5379 unresolved_call: Method not found @180002430
   L5504 unresolved_call: Method not found @18032B9E0
   L5528 unmanaged_load: Unmanaged memory load: [v579 @ r8_v15 (Il2CppClass<UnityEngine.Transform>)+v536 @ rax_v58*8]
   L5541 indirect_call: Indirect call: [v580 @ rdx_v22] (should have been resolved before IL gen)
   L5596 stack_or_operand_warning: Warning: Method ends with non empty stack (-D0), the output could be wrong!
== DemoShowcase::ShowCard notes=21 {'un
... [truncated 4092 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-16/tam08 --stat 2>$null | Select-Object -First 5; git log origin/agent-16/tam08 --oneline -8; git show origin/agent-16/tam08:reports/tasks/tam08.md 2>$null | Select-String -Pattern 'DemoShowcase' -Context 2,6 | Select-Object -First 40"}
~~~~

Output:

~~~~
commit 5c5f9cad3b01a75f3a54d1cb99ba191057fbffd9
Author: agent-16 <agent-16@fleet.local>
Date:   Fri Jan 1 04:26:41 2027 +0000

    tam08 owner delivery: DemoShowcase 575->356 err / 679->49 markers WIP (non-Build 0 err; Build + PlayRoutine/ShowChapter MoveNext IL-lost blockers), full evidence/logs/blocker inventories + report; helper files unchanged/blocked (no deliverable branches)
5c5f9cad tam08 owner delivery: DemoShowcase 575->356 err / 679->49 markers WIP (non-Build 0 err; Build + PlayRoutine/ShowChapter MoveNext IL-lost blockers), full evidence/logs/blocker inventories + report; helper files unchanged/blocked (no deliverable branches)
fe8fccdf tam08: refine Breathing pulse to inferred 0.5+0.5*sin (avoid inventing 0.35/0.65 constants); flag all inferred semantics in blocker inventory; runner hash sync
7e5f3e1f tam08: commit per-target before/after filtered compile logs (.log.txt; *.log is gitignored)
81d9c443 tam08 WIP: DemoShowcase 575->356 err / 679->49 markers (non-Build 0/0; Build+2 iterator bodies IL-lost blockers), evidence + patches + helper guide
7ea76273 tam08: compile_real auto-locates csc
7dd70633 tam08: harness setup/measure tools + helper guide (reproduced tam02 baseline 13968 err/139 files)
b2ebf335 Board: add fix01-fix11 parity fix-as-found queue (fix mismatches now, not after all tracks)
eb38eb2d Board: add par01-par14 original-vs-port parity tracks; fix helper rotation; shut down idle RDPs when no assignable work

Exit code: 1
~~~~


## 75. ASSISTANT (seq 889, 2027-01-01T12:50:16Z)

### Reasoning

Very useful. So tam08 owner's WIP had non-Build 0 err / 0 markers (all markers in Build + 2 MoveNext). tam08 concluded these 3 are IL-lost blockers. tam08 also noted "refine Breathing pulse to inferred 0.5+0.5*sin ... flag all inferred semantics in blocker inventory". That's another inferred piece! Let me read tam08's report/blocker inventory for DemoShowcase to know all inferred semantics listed. `git show origin/agent-16/tam08:...` figure file paths. Let me list the tree of `origin/agent-16/tam08` under taming/tam08.

Important: a18's tam13 override inherited the tam08 WIP methods (which include inferred semantics like Breathing pulse). Are there HYPOTHESIS labels for Breathing? In a18 only 8 HYPOTHESIS comments; Breathing at L1441-1447 likely has none. Let me look at a18's Breathing code and tam08 blocker inventory. If tam08 flagged inferred behavior in non-Build methods, a18 might claim IL-proven but actually inferred. Let me check.

Also the unresolved call addresses @1803B1560 (4? 2 in ShowShots/WaitClick + 2 others from Fade/HoldOrClick Reset maybe), @18101C140 (GetImages/ShowCard), @1803F2F90, @180335080, @180002430, @18032B9C0/@18032C370/@18032B9E0/@18032C750, @181B8AB00. a39's note says @18032B9C0/@18032C370/@18032B9E0 are inlined typeof/metadata-init helpers; @18032C750 also (most frequent across files, likely metadata init), @180002430 maybe Component.GetComponent? Not sure. Let me read the tam08 blocker inventory for exact descriptions.

Let me find files.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git ls-tree -r --name-only origin/agent-16/tam08 | Select-String -Pattern 'DemoShowcase|blocker|tam08\\.md' | Select-Object -First 30"}
~~~~

Output:

~~~~

reports/taming/tam08.md
taming/tam08/evidence/after_DemoShowcase_errors.log.txt
taming/tam08/evidence/before_DemoShowcase_errors.log.txt
taming/tam08/evidence/blocker_inventory.json
taming/tam08/evidence/target_blockers.json
taming/tam08/wip/DemoShowcase.cs


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-16/tam08:taming/tam08/DemoShowcase.blockers.md 2>$null | Select-Object -First 160"}
~~~~

Output:

~~~~
(no output)
Exit code: 1
~~~~


## 76. ASSISTANT (seq 903, 2027-01-01T12:50:24Z)

### Reasoning

Let me read `taming/tam08/evidence/target_blockers.json` and the DemoShowcase part of `reports/taming/tam08.md` + `blocker_inventory.json`.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git show origin/agent-16/tam08:taming/tam08/evidence/target_blockers.json > C:\\dgps4-a49\\work\\tam15\\analysis\\tam08_target_blockers.json; git show origin/agent-16/tam08:reports/taming/tam08.md > C:\\dgps4-a49\\work\\tam15\\analysis\\tam08_report.md; cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport json\nd=json.load(open('analysis/tam08_target_blockers.json'))\nprint(type(d), list(d)[:20] if isinstance(d,dict) else len(d))\nprint(json.dumps(d, indent=1)[:6000])\n\""}
~~~~

Output:

~~~~
<class 'dict'> ['DemoShowcase.cs', 'FacePartTransitions.cs', 'LockerMiniGame/ChangingRoomManager.cs', 'Reception/Controllers/CommandExecutor.cs', 'WRMY/Lobby/MeasureDetailPage.cs']
{
 "DemoShowcase.cs": {
  "bytes": 92024,
  "lines": 2968,
  "sha256": "b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea",
  "before_errors": 575,
  "after_errors": 356,
  "marker_counts": {
   "//IL_": 0,
   "NoteDecompilerIssue_lines": 40,
   "Method not found @ occurrences": 9
  },
  "note_categories": {
   "Unmanaged memory load": 29,
   "Indirect jump": 2,
   "Method not found": 9
  },
  "unique_method_not_found_addresses": 2,
  "method_not_found_top": [
   [
    "18032B9E0",
    8
   ],
   [
    "181B8AB00",
    1
   ]
  ],
  "unmanaged_load_count": 29,
  "unmanaged_target_types_top": [
   [
    "System.Type[]",
    15
   ],
   [
    "absolute/other",
    8
   ],
   [
    "UnityEngine.UI.Image",
    4
   ],
   [
    "UnityEngine.Canvas[]",
    2
   ]
  ],
  "indirect_jumps": [
   "Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)",
   "Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)"
  ],
  "indirect_calls": 0,
  "not_implemented_instructions": [],
  "methods_with_errors_or_notes": 3,
  "top_methods": [
   {
    "name": "Build",
    "lines": [
     1372,
     2795
    ],
    "errors": 356,
    "notes": 34,
    "error_codes": {
     "CS0030": 292,
     "CS0037": 38,
     "CS0029": 15,
     "CS0266": 7,
     "CS1503": 2,
     "CS1061": 1,
     "CS0019": 1
    },
    "note_samples": [
     "Method not found @181B8AB00",
     "Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]",
     "Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]",
     "Unmanaged memory load: [v1923 @ rdx_v247 (Il2CppClass<System.Type[]>)+40]"
    ]
   },
   {
    "name": "MoveNext",
    "lines": [
     450,
     463
    ],
    "errors": 0,
    "notes": 4,
    "error_codes": {},
    "note_samples": [
     "Unmanaged memory load: [v47 @ stack_8_v2+10]",
     "Unmanaged memory load: [v47 @ stack_8_v2+10]",
     "Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]",
     "Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)"
    ]
   },
   {
    "name": "MoveNext",
    "lines": [
     633,
     649
    ],
    "errors": 0,
    "notes": 2,
    "error_codes": {},
    "note_samples": [
     "Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]",
     "Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)"
    ]
   }
  ],
  "refs_il": {
   "path": "C:\\taming\\refs_il\\DemoShowcase.il.txt",
   "bytes": 398392,
   "sha256": "0556ff453c57cef06f33f1b2169f05ca033b3d5404cdd3556432e924d851432b",
   "note_calls": 142,
   "indirect_jump": 3,
   "unmanaged_load": 59
  }
 },
 "FacePartTransitions.cs": {
  "bytes": 109458,
  "lines": 3458,
  "sha256": "734157b97e0e0e1b0f6a162e7536b08650523022c345c762445980ac8b152018",
  "before_errors": 423,
  "after_errors": 423,
  "marker_counts": {
   "//IL_": 267,
   "NoteDecompilerIssue_lines": 158,
   "Method not found @ occurrences": 19
  },
  "note_categories": {
   "Unmanaged memory load": 139,
   "Method not found": 19
  },
  "unique_method_not_found_addresses": 5,
  "method_not_found_top": [
   [
    "18101C140",
    10
   ],
   [
    "180ED5740",
    5
   ],
   [
    "1812489B0",
    2
   ],
   [
    "18032B9C0",
    1
   ],
   [
    "18032B9E0",
    1
   ]
  ],
  "unmanaged_load_count": 139,
  "unmanaged_target_types_top": [
   [
    "absolute/other",
    123
   ],
   [
    "Spine.AttachmentTimeline",
    6
   ],
   [
    "Spine.VertexAttachment",
    4
   ],
   [
    "Spine.Attachment",
    4
   ],
   [
    "Spine.DeformTimeline",
    2
   ]
  ],
  "indirect_jumps": [],
  "indirect_calls": 0,
  "not_impl
... [truncated 2471 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path analysis\\tam08_report.md -Pattern 'DemoShowcase|HYPOTHESIS|inferred|Breathing' | Select-Object -First 40 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
Select-String: Cannot find path 'C:\dgps4-a49\work\tam15\analysis\tam08_report.md' because it does not exist.

Exit code: 1
~~~~


## 77. ASSISTANT (seq 917, 2027-01-01T12:50:28Z)

### Reasoning

The tam08 report file wasn't created? Because `git show ... > analysis\tam08_report.md` maybe failed due to path? Reports/taming/tam08.md exists per ls-tree. Hmm maybe the redirect in same command ran while... Actually output shows `Select-String: Cannot find path`. Perhaps the first shell's second command ran in parallel before file created (two parallel calls!). Right, parallel race. Let me re-read.

Also note tam08's refs_il hash `0556ff45...` bytes 398,392 — close to my CRLF filtered 398,363 (29 B diff) — a different filtered copy. Tam08's counts: note_calls 142, indirect_jump 3, unmanaged_load 59 — identical to mine. Good cross-validation.

Let me read the tam08 report and blocker_inventory DemoShowcase entry.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; if (-not (Test-Path analysis\\tam08_report.md)) { git -C C:\\dgps4-a49\\repo show origin/agent-16/tam08:reports/taming/tam08.md > analysis\\tam08_report.md }; (Get-Item analysis\\tam08_report.md).Length; Select-String -Path analysis\\tam08_report.md -Pattern 'DemoShowcase|HYPOTHESIS|inferred|Breathing' | Select-Object -First 30 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }; git -C C:\\dgps4-a49\\repo show origin/agent-16/tam08:taming/tam08/evidence/blocker_inventory.json > analysis\\tam08_blocker_inventory.json; python -c \"\nimport json\nd=json.load(open('analysis/tam08_blocker_inventory.json'))\nprint(type(d), list(d)[:10] if isinstance(d,dict) else len(d))\ndef find(x, path=''):\n    if isinstance(x, dict):\n        for k,v in x.items():\n            if 'demo' in k.lower():\n                print('KEY', path+'/'+k, json.dumps(v, indent=1)[:3000])\n            else: find(v, path+'/'+k)\n    elif isinstance(x, list):\n        for i,v in enumerate(x):\n            if isinstance(v,str) and 'demo' in v.lower(): print('LIST', path, v)\n            elif isinstance(v,dict) and any('demo' in str(vv).lower() for vv in v.values()): print('ITEM', path, json.dumps(v)[:1200])\n            else: find(v, path+f'[{i}]')\nfind(d)\n\" 2>&1 | Select-Object -First 60"}
~~~~

Output:

~~~~
18640
L13: | `DemoShowcase.cs` | 575 | **356** | 679 | **49** | Partial reconstruction + evidence-backed blockers (non-Build code: **0 errors**, 0 markers except 2 IL-lost iterator `MoveNext` bodies) |
L22: `DemoShowcase.cs` changed in the per-file error/marker maps; see
L25: No fake pass: `DemoShowcase.cs` is committed as a **WIP partial** under
L44: `DemoShowcase.il.txt` (398,392 B, sha256
L54: ### DemoShowcase.cs - recovered non-Build logic (patch chain 1-5)
L56: Reproducible from `origin/agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`
L83: - Patch 5 refined `Breathing` to the standard `0.5 + 0.5*sin(t*3)` alpha pulse
L84: after rejecting invented 0.35/0.65 constants; still flagged as inferred (below).
L91: Inferred (not byte-exact) semantics, explicitly listed in
L92: `evidence/blocker_inventory.json` under `inferred_semantics_flagged`:
L94: - `Breathing(t)`: IL preserves `t*3` and a lost `Mathf.Sin` call
L95: (`Method not found @1803B1560`); alpha mapping `0.5+0.5*sin(t*3)` is inferred.
L98: `WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))` are inferred.
L105: ### DemoShowcase.cs - evidence-backed blockers
L108: owner `DemoShowcase::Build`, RVA `0x16084`, code size **12,922 B**. After
L192: - `wip/DemoShowcase.cs` - patched WIP partial (not a clean override; sha256
L206: note-message counts, `inferred_semantics_flagged`.
L230: `python taming/tam08/wip/patches/apply_demo_patches.py C:\taming\DemoShowcase.base.cs C:\dgps4-a16\work\tam08\repro\DemoShowcase.cs`
L235: baseline csc output used `combined\...` relative paths): DemoShowcase
L237: = 0; changed files = `[DemoShowcase.cs]` only. Per-target filtered error
L238: log line counts: before/after DemoShowcase 575/356, FacePartTransitions
L241: 5. DemoShowcase error-location check: all 356 after errors have line numbers
L243: `wip/DemoShowcase.cs`: `//IL_` 0, `NoteDecompilerIssue` 40,
L246: 6. IL corroboration: lifted `DemoShowcase.il.txt` contains 142
L247: `Cpp2ILHelpers::NoteDecompilerIssue` call sites overall; `DemoShowcase::Build` at RVA
L270: 2. **Unblock DemoShowcase `Build()`** (356 errors/34 notes): obtain the native
L272: method resolution/symbols and cooked DemoShowcase evidence; then reconstruct
L280: 4. **Validate inferred DemoShowcase semantics against original game evidence**
L281: when available: `Breathing` alpha pulse, click-hint initial/crossfade colors,
L285: 5. **Task closure**: this report records DemoShowcase as partial (confirmed
<class 'dict'> ['source_of_truth', 'DemoShowcase', 'other_targets']
KEY /source_of_truth/demo_il_dump {
 "path": "C:\\taming\\refs_il\\DemoShowcase.il.txt",
 "bytes": 398392,
 "sha256": "0556ff453c57cef06f33f1b2169f05ca033b3d5404cdd3556432e924d851432b"
}
KEY /source_of_truth/demo_ilspy_cs {
 "path": "C:\\taming\\refs_cs\\DemoShowcase.ilspy.cs",
 "sha256": "da197db3721b3389c6f01b849cef2db75d05e2bbab6fe104b1d601e76daa0902"
}
KEY /DemoShowcase {
 "base": {
  "source": "origin/agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs",
  "bytes": 138139,
  "sha256": "3022949768f85b1254a34f128c7e95bc1161a4c99f053120e380a65ee31d871a"
 },
 "after": {
  "bytes": 89056,
  "lines": 2968,
  "sha256": "b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea"
 },
 "non_build_errors_after": 0,
 "build_blocker": {
  "lines": [
   1372,
   2795
  ],
  "after_errors": 356,
  "error_codes": {
   "CS0030": 292,
   "CS0266": 7,
   "CS0037": 38,
   "CS0029": 15,
   "CS1503": 2,
   "CS1061": 1,
   "CS0019": 1
  },
  "note_lines": [
   1443,
   1480,
   1486,
   1517,
   1542,
   1629,
   1631,
   1688,
   1715,
   1804,
   1884,
   1919,
   2088,
   2121,
   2227,
   2363,
   2398,
   2433,
   2519,
   2521,
   2523,
   2525,

~~~~


## 78. ASSISTANT (seq 927, 2027-01-01T12:50:33Z)

### Reasoning

Let me read the tam08 report lines 54-105 for the inferred semantics list; and check the blocker_inventory's `inferred_semantics_flagged` entries. This is essential for auditing a18's HYPOTHESIS coverage: tam08 flagged inferred semantics in non-Build methods (Breathing, click-hint colors, maybe others) that a18 does NOT tag with HYPOTHESIS. Let me extract.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-Content analysis\\tam08_report.md | Select-Object -Skip 53 -First 55; python -c \"\nimport json\nd=json.load(open('analysis/tam08_blocker_inventory.json'))\ndef walk(x, p=''):\n    if isinstance(x, dict):\n        for k,v in x.items():\n            if 'inferred' in k.lower() or 'flag' in k.lower():\n                print('==', p+'/'+k); print(json.dumps(v, indent=1)[:4000])\n            else: walk(v, p+'/'+k)\n    elif isinstance(x, list):\n        for i,v in enumerate(x): walk(v, p+f'[{i}]')\nwalk(d)\n\""}
~~~~

Output:

~~~~
### DemoShowcase.cs - recovered non-Build logic (patch chain 1-5)

Reproducible from `origin/agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`
(138,139 B, sha256 `3022949768f85b1254a34f128c7e95bc1161a4c99f053120e380a65ee31d871a`):

- `python taming/tam08/wip/patches/apply_demo_patches.py <base> <out>` replays
  `patch1.py`, `patch2_tail.py`, `patch3_safe.py`, `patch4.py`, `patch5.py`;
  verified output sha256 `b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea`
  (92,024 B, 2,968 lines, MATCH).
- Patch 1 removed 504 `//IL_` marker comment lines and reconstructed
  `IEnumerator.Reset()` stubs, `Slide.GetImages`, `Slide`/`Shot` constructors,
  `ButtonFx.Setup/Update`, `PickLanguage`, and `Start()`'s `smChoice` test.
- Patch 2 rebuilt the whole tail after `NewRow` (`NewRow`, `NewTextButton`,
  `NewText`, `NewImage`, `SetFont`, `Stretch`, `WithAlpha`, constructor/slide
  table) with 0 errors/0 markers.
- Patch 3 rebuilt `Fade.MoveNext` throw paths, `PlayRoutine` dispose helpers and
  `ScaleLine.MoveNext` (smoothstep interpolation on chapter line X scale).
- Patch 4 reconstructed `ShowShots.MoveNext` (click hint text
  `ui.demo.click`, 3 s pulse delay, `ClickedOutside(dotRow)`, manual dot
  `requestedShot` override, `poseSeconds` auto-advance, pose crossfade, dot
  refresh), `WaitClick.MoveNext` (hint text/font/initial color, `lockSeconds`
  wait, `ClickedOutside(except)`, pulse loop), `ClickedOutside` (Space/Return or
  mouse click outside `except` via `RectTransformUtility.RectangleContainsScreenPoint`),
  `SetDots` (`?` buttons with `LayoutElement` 36x36, `requestedShot` closure),
  `ShowCard` (card vs slide groups, 52 px ending offset, link-row rebuild with
  `Application.OpenURL` delegates, `linkRow` active only for ending),
  `ShowSlide` (slide group/text/caption/accent/white image/scale reset) and
  `NewTextButton` (`ButtonFx.Setup(1.05f, null, default, default, text, normal, hover)`
  instead of illegal private field writes).
- Patch 5 refined `Breathing` to the standard `0.5 + 0.5*sin(t*3)` alpha pulse
  after rejecting invented 0.35/0.65 constants; still flagged as inferred (below).
- After patch 4/5: **0 Roslyn errors outside `Build()`**, **0 `//IL_` markers**,
  and only 6 `NoteDecompilerIssue` callback lines remain outside Build (the two
  lost iterator bodies). Marker total 49 = 40 `NoteDecompilerIssue` occurrences
  (34 Build + 4 PlayRoutine + 2 ShowChapter) + 9 `Method not found @` string
  occurrences inside those lines + 0 `//IL_`.

Inferred (not byte-exact) semantics, explicitly listed in
`evidence/blocker_inventory.json` under `inferred_semantics_flagged`:

- `Breathing(t)`: IL preserves `t*3` and a lost `Mathf.Sin` call
  (`Method not found @1803B1560`); alpha mapping `0.5+0.5*sin(t*3)` is inferred.
- Initial click-hint color and ShowShots crossfade color: IL `set_color` reads
  an uninitialized/lost Color local; `WithAlpha(textColor, 0f)` and
  `WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))` are inferred.
- `SetDots` label `?`: lifted IL renders `ldstr "?"`; `?` chosen because the
  recovered DLL contains UTF-16LE U+25CF. Normal/hover colors and ShowCard link
  colors come from uninitialized Color locals, mapped to
  `textColor`/`subTextColor`/`Color.white`.
- Corrupted `Transform`/link enumerator loops rebuilt as `foreach`/`for`.

### DemoShowcase.cs - evidence-backed blockers

1. **`Build()`** - source lines 1370-2795 (method body braces 1372-2795), IL
   owner `DemoShowcase::Build`, RVA `0x16084`, code size **12,922 B**. After
== /DemoShowcase/inferred_semantics_flagged
[
 "Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (@1803B1560); alpha pulse 0.5+0.5*sin(t*3) is inferred, not byte-exact.",
 "WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads an uninitialized local (WithAlpha call lost); WithAlpha(textColor, 0f) inferred.",
 "ShowShots.MoveNext pose cro
... [truncated 630 chars]
~~~~


## 79. ASSISTANT (seq 937, 2027-01-01T12:50:36Z)

### Reasoning

This is a key audit finding: a18's override inherits tam08's WIP, which contains inferred semantics in non-damaged methods (Breathing, click-hint colors, ShowShots crossfade, SetDots label "?" vs "●", SetDots/ShowCard colors, loop rebuilds) that are NOT labelled HYPOTHESIS in a18 (only 8 HYPOTHESIS comments: PlayRoutine.MoveNext 3, ShowChapter.MoveNext 1, Build 3, plus? let me count: L451, 462, 472, 770, 1595, 1680, 1722, 1729 = PlayRoutine(2? 451,462), 472 Build call site, 770 ShowChapter, 1595 Build, 1680, 1722, 1729 Build = 3+1+1+3=8). So the Breathing/clickHints/SetDots inferences are untagged in a18's source though disclosed in tam08's report (and a18's report section "IL damage and HYPOTHESIS items" doesn't mention Breathing/SetDots/ShowShots inferrences at all — it claims "Helper coroutines and UI methods preserved from merged IL-derived code" as if recovered, but tam08's report lists them as inferred). Also the `?` vs `●`: tam08 says IL ldstr renders "?" due to lossy non-ASCII but reconstructed as "●" (U+25CF) because DLL contains U+25CF; a18 code line? Let me check a18's SetDots label. That's a defensible inference but unlabeled.

Wait: the IL dump Build contains non-ASCII strings? The recovered DLL contains UTF-16LE U+25CF, so `●` exists in the DLL. Let me check the actual UTF-16 strings around U+25CF. Not critical.

Also check a18's text keys ui.demo.end.title etc. — a18's report claims observed in a previous session from Taming UITexts export on agent-38, but no longer re-verifiable. Those keys appear in a18's PlayRoutine (HYPOTHESIS). Verify whether these keys exist anywhere in repo (Taming docs/evidence). Let me grep repo for "ui.demo.end" / "ui.chapter.label". If tam14 or others have Taming data/evidence, maybe keys are documented. `git grep` on origin/main? Let me grep working repo and git log. Also the `ui.chapter` key exists in DLL UTF-16 (`ui.chapter` found; note a18 uses `ui.chapter.label` and `ui.chapter.1` — the DLL only has `ui.chapter` maybe a prefix/key). Actually in the UTF-16 list: `ui.chapter` exists, not `ui.chapter.label` or `ui.chapter.1`. Let me check context of `ui.chapter` in the DLL. My earlier context print failed with encoding error before showing context. Let me print the context repr to see whether `ui.chapter.label {0}` is nearby or `ui.chapter.1`. Also `ui.demo.click` exists.

Let me check repo for those keys.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git grep -n -I -e \"ui.demo.end\" -e \"ui.chapter.label\" -e \"ui.chapter.1\" origin/main 2>$null | Select-Object -First 10; git grep -n -I -e \"ui.demo.end\" -e \"ui.chapter.label\" origin/agent-18/help-tam13 2>$null | Select-Object -First 10; git log --all --oneline -S \"ui.demo.end.title\" 2>$null | Select-Object -First 5"}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d14d729e001fXqHd1ZaVlyG0s).
PID: 1228
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d14d729e001fXqHd1ZaVlyG0s.out

The command did not finish within its timeout of 120 seconds and was moved to the background. Do not start another copy while it is running.
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport re\ndata=open(r'C:\\taming\\GameAssemblies\\Assembly-CSharp.dll','rb').read()\ns=data.decode('utf-16le','ignore')\nfor pat in ['ui.chapter','ui.demo.click','ui.demo.s_normal.title','\\u25cf']:\n    idxs=[m.start() for m in re.finditer(re.escape(pat), s)]\n    print('PAT', repr(pat), 'count', len(idxs))\n    for m in idxs[:6]:\n        print('  ', repr(s[max(0,m-30):m+len(pat)+50]))\n\""}
~~~~

Output:

~~~~
PAT 'ui.chapter' count 1
   'emory load: [1829A67BB]Ԁ.sԀ.mᜀui.chapter.\u3100<size=22><color=#B8AFA0>匀</color></size>  <size='
PAT 'ui.demo.click' count 1
   ' been resolved before IL gen)ᬀui.demo.click耀喑渀洀愀渀愀最攀搀\u2000洀攀洀漀爀礀\u2000氀漀愀搀㨀\u2000嬀琀栀椀猀\u2000䀀\u2000爀挀砀\u2000⠀䴀愀瀀䴀愀渀愀最攀爀⬀㰀䴀'
PAT 'ui.demo.s_normal.title' count 1
   'ype[]>)+40]⌀LegacyRuntime.ttfⴀui.demo.s_normal.title\u3100ui.demo.s_normal.caption℀ui.demo.s1.title─ui.demo'
PAT '●' count 3
   '䊦\x01⡲\x00\x01\u0bbb\x01⡹\x00\x01ꢵ\x01⡹\x00\x01㸂\x01⡹\x00\x01⛝\x01⣦\x00\x01♒\x01⣦\x00\x01●\x01⣦\x00\x01\uf186\x01⡼\x00\x01\x01⦢\x00\x01►\x01⣦\x00\x01絰\x01⣪\x00\x01\uf04b\x01⡼\x00\x06ꥐ\x01⡲\x00\x06脠\x00⡲\x00\x06컖\x01⣪\x00\x06홸\x00⡲\x00\x06휴\x00'
   '┎\x03└\x03┩\x03┯\x03╁\x03╇\x03╙\x03╟\x03╴\x03╺\x03▀\x03▚\x03▬\x03△\x03◉\x03●\x03◖\x03★\x03☋\x03☒\x03☩\x03☯\x03☶\x03♙\x03♟\x03♦\x03♸\x03♾\x03⚅\x03⚵\x03⚻\x03⛂\x03⛢\x03⛨\x03⛯\x03✬\x03✲\x03✹\x03❋\x03❑\x03❘'
   ' been resolved before IL gen)̀●唁Unmanaged memory load: [v518 @ r10_v7+12E]匀Unmana'

~~~~


## 80. ASSISTANT (seq 951, 2027-01-01T12:52:43Z)

### Reasoning

The UTF-16 decode is misaligned in places (Cpp2IL metadata strings aren't purely UTF-16LE), so context is garbled. But `ui.chapter.` followed by garbage and `<size=22><color=#B8AFA0>...` suggests the string table has `ui.chapter.label` or similar with formatted markup, but misaligned decode makes it unreliable. Earlier regex found `ui.chapter` alone; let me search ASCII/UTF-8 or decode with proper offsets. The metadata strings might be mixed encoding/length-prefixed. Not crucial to prove; the key point: a18's report itself admits these text keys could not be re-verified and treats them as HYPOTHESIS. Good.

The git grep command is slow (git grep on origin branches maybe large repo? 2 min+). It's running background; fine, I'll check later or skip. Actually `git grep origin/main` on a huge repo can be slow. Let it run.

Now let me fix the audit script and enhance it with:
- Fix full hash typo, LF rstrip hash, note ldstr association, demo error default 0, .ctor key set comparison, Build call checks (NoteDecompilerIssue = note_sites 34; enum semantic checks → replace with numeric/enum-token checks: check Build IL lines for `set_renderMode`, `set_uiScaleMode`? let me inspect Build IL around renderMode/aspectMode/fontStyle to make precise claims).
- Add inferred-semantics cross-check: tam08 flagged 6 inferred semantics not labelled HYPOTHESIS in a18; map them to a18 lines.
- Add HYPOTHESIS coverage verdict.
- Add per-method fidelity classification for all a18 methods: `preserved_il_derived` (identical to tam08 WIP, no markers), `rebuilt_hypothesis` (Build, PlayRoutine.MoveNext, ShowChapter.MoveNext), `inferred_untagged` (methods flagged by tam08 as inferred but unlabelled in a18: Breathing, ShowShots.MoveNext, WaitClick.MoveNext, SetDots, ShowCard).
- Add verification of a18's "8 HYPOTHESIS" and that non-Build methods in a18 == tam08 WIP (diff proof).

Let me inspect Build IL around renderMode/scaleMode/aspectMode/fontStyle and the constants to make accurate checks. Use grep lines in Build IL.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $l = Get-Content DemoShowcase.class.il.txt; foreach ($pat in 'set_renderMode','set_uiScaleMode','set_scaleMode','set_aspectMode','set_referenceResolution','set_fontStyle','set_sortingOrder','set_overrideSorting') { $hits = Select-String -Path DemoShowcase.class.il.txt -Pattern $pat; foreach ($h in $hits) { $ln=$h.LineNumber; if ($ln -ge 6493 -and $ln -le 10498) { \"== $pat at $ln\"; for ($i=[Math]::Max(1,$ln-4); $i -le [Math]::Min($l.Count,$ln+3); $i++) { \"  $i : $($l[$i-1].Trim())\" } } } }"}
~~~~

Output:

~~~~
== set_renderMode at 7401
  7397 : IL_07d4: br IL_07d9
  7398 : 
  7399 : IL_07d9: ldloc 26
  7400 : IL_07dd: ldc.i4 0
  7401 : IL_07e2: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_renderMode(valuetype [UnityEngine.UIModule]UnityEngine.RenderMode)
  7402 : IL_07e7: ldloc 174
  7403 : IL_07eb: call instance !!0 [UnityEngine.CoreModule]UnityEngine.GameObject::AddComponent<class [UnityEngine.UI]UnityEngine.UI.CanvasScaler>()
  7404 : IL_07f0: stloc 27
== set_aspectMode at 8947
  8943 : IL_1d77: br IL_1d7c
  8944 : 
  8945 : IL_1d7c: ldloc 36
  8946 : IL_1d80: ldc.i4 3
  8947 : IL_1d85: call instance void [UnityEngine.UI]UnityEngine.UI.AspectRatioFitter::set_aspectMode(valuetype [UnityEngine.UI]UnityEngine.UI.AspectRatioFitter/AspectMode)
  8948 : IL_1d8a: ldloc 36
  8949 : IL_1d8e: ldc.r4 1.7777778
  8950 : IL_1d93: call instance void [UnityEngine.UI]UnityEngine.UI.AspectRatioFitter::set_aspectRatio(float32)
== set_referenceResolution at 7430
  7426 : IL_0835: ldc.i4 1
  7427 : IL_083a: stfld valuetype [UnityEngine.UI]UnityEngine.UI.CanvasScaler/ScaleMode [UnityEngine.UI]UnityEngine.UI.CanvasScaler::m_UiScaleMode
  7428 : IL_083f: ldloc 27
  7429 : IL_0843: ldloc 198
  7430 : IL_0847: call instance void [UnityEngine.UI]UnityEngine.UI.CanvasScaler::set_referenceResolution(valuetype [UnityEngine.CoreModule]UnityEngine.Vector2)
  7431 : IL_084c: ldloc 27
  7432 : IL_0850: ldc.i4 1
  7433 : IL_0855: stfld valuetype [UnityEngine.UI]UnityEngine.UI.CanvasScaler/ScreenMatchMode [UnityEngine.UI]UnityEngine.UI.CanvasScaler::m_ScreenMatchMode
== set_fontStyle at 9789
  9785 : 
  9786 : IL_292c: ldarg.0
  9787 : IL_292d: ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase::slideTitle
  9788 : IL_2932: ldc.i4 1
  9789 : IL_2937: call instance void [UnityEngine.UI]UnityEngine.UI.Text::set_fontStyle(valuetype [UnityEngine.TextRenderingModule]UnityEngine.FontStyle)
  9790 : IL_293c: ldarg.0
  9791 : IL_293d: ldfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::textColor
  9792 : IL_2942: pop
== set_sortingOrder at 7377
  7373 : IL_0783: ldc.i4 1
  7374 : IL_0788: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_overrideSorting(bool)
  7375 : IL_078d: ldloc 26
  7376 : IL_0791: ldc.i4 500
  7377 : IL_0796: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_sortingOrder(int32)
  7378 : IL_079b: br IL_07a0
  7379 : 
  7380 : IL_07a0: br IL_07a5
== set_overrideSorting at 7374
  7370 : IL_077a: br IL_077f
  7371 : 
  7372 : IL_077f: ldloc 26
  7373 : IL_0783: ldc.i4 1
  7374 : IL_0788: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_overrideSorting(bool)
  7375 : IL_078d: ldloc 26
  7376 : IL_0791: ldc.i4 500
  7377 : IL_0796: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_sortingOrder(int32)

~~~~


## 81. ASSISTANT (seq 961, 2027-01-01T12:52:52Z)

### Reasoning

Good. Confirms:
- renderMode 0 (ScreenSpaceOverlay = 0) set immediately before AddComponent<CanvasScaler> → a18's claim "fallback ScreenSpaceOverlay + CanvasScaler (ScaleWithScreenSize...)" — check: m_UiScaleMode=1 (ScaleWithScreenSize), m_ScreenMatchMode=1 (Expand? ScreenMatchMode Expand = 1), referenceResolution 1080x1080? need check local 198 = Vector2(1080,1080). Also `AddComponent<CanvasScaler>()` call. Good.
- aspectMode 3 (FitInParent) & aspectRatio 1.7777778.
- fontStyle 1 (Bold) on slideTitle.
- overrideSorting true, sortingOrder 500.

Check referenceResolution vector local init maybe 1080. Search "1080" in Build IL. Also RoundedSprite.Apply with 8f, offsetMax -4. Let me check those tokens exist. Search `ldc.r4 1080`, `1080`, `-4`. Actually the string "8" check passed trivially (token "8" appears everywhere), so replace checks with specific patterns: `RoundedSprite::Apply`, `set_offsetMax` preceded by `ldc.r4 -4`, `ldc.r4 1080`? Let me grep in Build IL for `1080` and `-4` and `0.585`, `0.245`, `0.165`, `0.33`, `0.42`.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; foreach ($pat in '1080','-4$','0.585','0.245','0.165','ldc\\.r4 0\\.33$','ldc\\.r4 0\\.42$','RoundedSprite::Apply','set_offsetMax') { $hits = Select-String -Path DemoShowcase.class.il.txt -Pattern $pat; $in = @($hits | Where-Object { $_.LineNumber -ge 6493 -and $_.LineNumber -le 10498 }); \"== $pat : $($in.Count) hits in Build\"; $in | Select-Object -First 4 | ForEach-Object { \"  $($_.LineNumber): $($_.Line.Trim())\" } }"}
~~~~

Output:

~~~~
== 1080 : 1 hits in Build
  7434: IL_085a: ldc.r4 1080
== -4$ : 8 hits in Build
  9328: IL_22e8: ldc.r4 -4
  9390: IL_23c1: ldc.r4 -4
  9434: IL_2460: ldc.r4 -4
  9458: IL_24ac: ldc.r4 -4
== 0.585 : 4 hits in Build
  8262: IL_13e2: ldc.r4 0.585
  8287: IL_143f: ldc.r4 0.585
  8312: IL_149a: ldc.r4 0.585
  8340: IL_14ff: ldc.r4 0.585
== 0.245 : 23 hits in Build
  8899: IL_1cd9: ldc.r4 0.245
  8925: IL_1d38: ldc.r4 0.245
  8966: IL_1dd2: ldc.r4 0.245
  9016: IL_1e87: ldc.r4 0.245
== 0.165 : 5 hits in Build
  9645: IL_2734: ldc.r4 0.165
  9670: IL_2791: ldc.r4 0.165
  9698: IL_27f5: ldc.r4 0.165
  9723: IL_284f: ldc.r4 0.165
== ldc\.r4 0\.33$ : 9 hits in Build
  7917: IL_0f0b: ldc.r4 0.33
  7967: IL_0fc1: ldc.r4 0.33
  7995: IL_101d: ldc.r4 0.33
  8052: IL_10f2: ldc.r4 0.33
== ldc\.r4 0\.42$ : 15 hits in Build
  8399: IL_15d6: ldc.r4 0.42
  8449: IL_1689: ldc.r4 0.42
  8475: IL_16da: ldc.r4 0.42
  8530: IL_17a4: ldc.r4 0.42
== RoundedSprite::Apply : 1 hits in Build
  10380: IL_30d3: call void RoundedSprite::Apply(class [UnityEngine.UI]UnityEngine.UI.Image, float32, bool)
== set_offsetMax : 1 hits in Build
  10418: IL_3163: call instance void [UnityEngine.CoreModule]UnityEngine.RectTransform::set_offsetMax(valuetype [UnityEngine.CoreModule]UnityEngine.Vector2)

~~~~


## 82. ASSISTANT (seq 971, 2027-01-01T12:52:58Z)

### Reasoning

Good. Now fix the audit script with all corrections and add inferences cross-check. Let me rewrite the relevant parts of audit_demoshowcase.py via edits.

Changes:
1. `parse_il`: when scanning note call lines, also record ldstr line number. Build `note_ldstr_lines` set; when scanning IL for ldstr_normal exclude lines in note_ldstr_lines or note call lines. Simpler: exclude if the string matches a note message set (all note msgs). Note messages could theoretically collide with real strings but not here. Use set of note messages.
2. Build checks:
   - full hash string fix.
   - LF hash `lf_bytes = ...rstrip(b"\n")`, expect 385550 and hash 77eb0560.
   - Build ldstr: unique in order vs expected.
   - Cpp2IL NoteDecompilerIssue: use len(bnotes)==34 (already a check); remove the call-count entry.
   - enum checks: check Build IL text patterns:
     - `ldc.i4 0` followed by `set_renderMode` (check "set_renderMode" in txt_build and regex `ldc\.i4 0\s*\n\s*IL_[0-9A-F]+: call instance void .*Canvas::set_renderMode`)
     - `set_overrideSorting` with `ldc.i4 1`
     - `ldc.i4 500` near set_sortingOrder
     - `m_UiScaleMode` value 1 stored (ScaleWithScreenSize), `m_ScreenMatchMode` 1 stored (Expand)
     - `ldc.r4 1080` present
     - `ldc.i4 3` before set_aspectMode
     - `1.7777778` present
     - `RoundedSprite::Apply` present + `ldc.r4 8`
     - `set_offsetMax` and `ldc.r4 -4`
     - `set_fontStyle` with `ldc.i4 1`
     - constants 0.585, 0.245, 0.165, 0.33, 0.42.
   - .ctor keys set equality and note IL order differs from prose listing (record IL order).
3. demo errors defaults 0.
4. Add `inferred_semantics_untagged` list mapping tam08 flagged items to a18 lines. Let me get a18 lines for each:
   - Breathing L1441-1447
   - clickHint initial color: ShowShots.MoveNext L916-1037 and WaitClick.MoveNext L1101-1152
   - ShowShots crossfade: ShowShots.MoveNext
   - SetDots label: SetDots L1449-1481
   - SetDots/ShowCard colors: SetDots/ShowCard L1495-1538
   - loops rebuilt: ShowCard/SetDots
   Let me inspect a18 lines to quote exact lines (e.g. Breathing line, WithAlpha lines, dot text). Quick grep.
5. Add non-Build/skeleton diff check: compute diff hunks between tam08 WIP and a18 (already have logs/wip_to_a18.diff; verify only 3 method regions + using line differ; and identify line numbers). Could just record diffstat + hunk headers. Also check methods identical count.

Let me inspect a18 relevant lines for inferred items.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; foreach ($r in @(@(1438,1482),@(1000,1038),@(1130,1152),@(1520,1540))) { \"---- $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
---- 1438-1482
 1438: 		return true;
 1439: 	}
 1440: 
 1441: 	private Color Breathing(float t)
 1442: 	{
 1443: 		// IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
 1444: 		// standard 0.5+0.5*sin pulse alpha is inferred and flagged in the report.
 1445: 		float wave = 0.5f + 0.5f * Mathf.Sin(t * 3f);
 1446: 		return WithAlpha(textColor, wave);
 1447: 	}
 1448: 
 1449: 	private void SetDots(List<Sprite> shots, int index)
 1450: 	{
 1451: 		foreach (Transform child in dotRow)
 1452: 		{
 1453: 			if (child == null)
 1454: 			{
 1455: 				throw new NullReferenceException();
 1456: 			}
 1457: 			GameObject childObject = child.gameObject;
 1458: 			if (childObject == null)
 1459: 			{
 1460: 				throw new NullReferenceException();
 1461: 			}
 1462: 			childObject.SetActive(value: false);
 1463: 			UnityEngine.Object.Destroy(child.gameObject);
 1464: 		}
 1465: 		dotRow.gameObject.SetActive(shots.Count > 1);
 1466: 		for (int i = 0; i < shots.Count; i++)
 1467: 		{
 1468: 			int shot = i;
 1469: 			Color normal = ((i == index) ? textColor : subTextColor);
 1470: 			Color hover = textColor;
 1471: 			Action onClick = delegate
 1472: 			{
 1473: 				requestedShot = shot;
 1474: 			};
 1475: 			Text text = NewTextButton(dotRow, "?", 22, normal, hover, onClick);
 1476: 			GameObject dotObject = text.gameObject;
 1477: 			LayoutElement layoutElement = dotObject.AddComponent<LayoutElement>();
 1478: 			layoutElement.minHeight = 36f;
 1479: 			layoutElement.minWidth = 36f;
 1480: 		}
 1481: 	}
 1482: 
---- 1000-1038
 1000: 				{
 1001: 					throw new NullReferenceException();
 1002: 				}
 1003: 				nextObject.SetActive(value: true);
 1004: 				_003Ct_003E5__6 = 0f;
 1005: 				goto IL_FADE;
 1006: 			}
 1007: 		IL_NEXT_FRAME:
 1008: 			_003C_003E2__current = null;
 1009: 			_003C_003E1__state = 3;
 1010: 			return true;
 1011: 		IL_FADE:
 1012: 			if (demoShowcase.poseFadeSeconds > _003Ct_003E5__6)
 1013: 			{
 1014: 				if (demoShowcase.slideImageNext == null)
 1015: 				{
 1016: 					throw new NullReferenceException();
 1017: 				}
 1018: 				demoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
 1019: 				_003C_003E2__current = null;
 1020: 				_003C_003E1__state = 2;
 1021: 				return true;
 1022: 			}
 1023: 			Sprite currentSprite = shots[_003Cindex_003E5__2];
 1024: 			if (demoShowcase.slideImage == null || demoShowcase.slideImageNext == null)
 1025: 			{
 1026: 				throw new NullReferenceException();
 1027: 			}
 1028: 			demoShowcase.slideImage.sprite = currentSprite;
 1029: 			GameObject nextObject2 = demoShowcase.slideImageNext.gameObject;
 1030: 			if (nextObject2 == null)
 1031: 			{
 1032: 				throw new NullReferenceException();
 1033: 			}
 1034: 			nextObject2.SetActive(value: false);
 1035: 			_003Ctimer_003E5__4 = 0f;
 1036: 			goto IL_NEXT_FRAME;
 1037: 		}
 1038: 
---- 1130-1152
 1130: 			}
 1131: 			if (lockSeconds > _003Ct_003E5__3)
 1132: 			{
 1133: 				_003C_003E2__current = null;
 1134: 				_003C_003E1__state = 1;
 1135: 				return true;
 1136: 			}
 1137: 			_003Cshown_003E5__2 = 0f;
 1138: 		IL_WAIT_CLICK:
 1139: 			if (ClickedOutside(except))
 1140: 			{
 1141: 				return false;
 1142: 			}
 1143: 			_003Cshown_003E5__2 += Time.unscaledDeltaTime;
 1144: 			if (demoShowcase == null || demoShowcase.clickHint == null)
 1145: 			{
 1146: 				throw new NullReferenceException();
 1147: 			}
 1148: 			demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
 1149: 			_003C_003E2__current = null;
 1150: 			_003C_003E1__state = 2;
 1151: 			return true;
 1152: 		}
---- 1520-1540
 1520: 		if (!ending)
 1521: 		{
 1522: 			return;
 1523: 		}
 1524: 		foreach (Link link in links)
 1525: 		{
 1526: 			if (link == null)
 1527: 			{
 1528: 				throw new NullReferenceException();
 1529: 			}
 1530: 			_0
... [truncated 525 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path a18\\DemoShowcase.cs -Pattern 'WithAlpha|Breathing|requestedShot|\"\\\\u25cf\"|\\\\u25cf|●' | Select-Object -First 30 | ForEach-Object { \"L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
L933: demoShowcase.requestedShot = -1;
L939: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
L964: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);
L975: if (demoShowcase.requestedShot >= 0)
L977: nextShot = demoShowcase.requestedShot;
L978: demoShowcase.requestedShot = -1;
L1018: demoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
L1114: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
L1148: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
L1264: private int requestedShot;
L1441: private Color Breathing(float t)
L1446: return WithAlpha(textColor, wave);
L1473: requestedShot = shot;
L1475: Text text = NewTextButton(dotRow, "?", 22, normal, hover, onClick);
L1825: private static Color WithAlpha(Color color, float alpha)
L1912: requestedShot = -1;

~~~~


## 83. ASSISTANT (seq 985, 2027-01-01T12:53:08Z)

### Reasoning

Interesting: a18's SetDots uses `"?"` (L1475) not `●`! tam08's report said reconstructed as U+25CF `●`, but a18 changed it to "?"? Let me check tam08 WIP line for SetDots. Let me grep tam08 WIP for `NewTextButton(dotRow`. Also check the diff hunk at line 5 (using System.Diagnostics) and whether any other non-Build difference? The diff hunks listed: @@ -5,3 +5,2 (using), @@ -451,13 +450,149 (PlayRoutine), @@ -634,16 +769,82 (ShowChapter), @@ -1371,1425 +1572,171 (Build). So SetDots not changed between WIP and a18; WIP also has `"?"`. tam08 report said "reconstructed as ●" but actual WIP is "?"? Let me verify. Also check git history tam08 fe8fccdf maybe changed "?"? Let's grep both.

Also a18's comment at L1443 says "flagged in the report" — not a HYPOTHESIS marker, just comment. So tam08's inferred semantics list is the disclosure, and a18's report doesn't repeat those; a18's comment says "flagged in the report" (which report? tam08's). So in a18 source, inferred things are not all labelled HYPOTHESIS uniformly; the 8 HYPOTHESIS labels cover Build/MoveNexts. This is an honest discrepancy to report: a18's HYPOTHESIS count understates inferred semantics inherited from tam08 WIP (Breathing, ShowShots/WaitClick colors, SetDots colors, ShowCard colors, loop rebuilds).

Let me check WIP SetDots.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path a18\\tam08_wip_DemoShowcase.cs -Pattern 'NewTextButton\\(dotRow' | ForEach-Object { \"WIP L$($_.LineNumber): $($_.Line.Trim())\" }; Select-String -Path baseline\\DemoShowcase.cs -Pattern 'NewTextButton\\(dotRow' | ForEach-Object { \"BASE L$($_.LineNumber): $($_.Line.Trim())\" }; Select-String -Path a18\\tam08_wip_DemoShowcase.cs -Pattern 'Breathing|WithAlpha\\(demoShowcase.textColor, 0f\\)|WithAlpha\\(Color.white' | ForEach-Object { \"WIP L$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
WIP L1274: Text text = NewTextButton(dotRow, "?", 22, normal, hover, onClick);
BASE L1716: Text text = NewTextButton(dotRow, "?", 22, normal, hover, onClick);
WIP L738: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
WIP L763: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);
WIP L817: demoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
WIP L913: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
WIP L947: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
WIP L1240: private Color Breathing(float t)

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport re\nt=open(r'C:\\taming\\ilspy_all\\DemoShowcase.cs',encoding='utf-8-sig').read()\nfor pat in [r'NewTextButton\\(dotRow[^;]*', r'Breathing\\([^)]*\\)', r'WithAlpha\\([^;]*']:\n    ms=re.findall(pat,t)\n    print('==',pat,len(ms))\n    for m in ms[:8]: print('  ',m[:160])\n\""}
~~~~

Output:

~~~~
== NewTextButton\(dotRow[^;]* 0
== Breathing\([^)]*\) 1
   Breathing(float t)
== WithAlpha\([^;]* 1
   WithAlpha(Color color, float alpha)
	{
		//IL_0000: Unknown result type (might be due to invalid IL or missing references)
		//IL_000d: Unknown result type (mig

~~~~


## 84. ASSISTANT (seq 999, 2027-01-01T12:53:16Z)

### Reasoning

OK so `"?"` is actually in the raw baseline too (base L1716), so tam08's report line about "reconstructed as ●" is inaccurate/stale; actual code uses "?". I should note that: tam08 report's `●` claim doesn't match committed code (all variants use `"?"`), so no issue there. Let me note actual state: label "?" present in raw baseline AND a18 → IL-proven (maybe `ldstr "?"` in SetDots IL). Let me confirm SetDots IL contains `ldstr "?"`. Yes likely. Good.

Let me check whether "●" appears in the IL dump for DemoShowcase. grep. Also check whether `Breathing` IL has `ldc.r4 3` etc. Not needed.

Now finalize the audit script fixes and additions. Also check `a18` HYPOTHESIS sites lines:
- 451, 462 (PlayRoutine)
- 472 (Build call site inside PlayRoutine)
- 770 (ShowChapter)
- 1595, 1680, 1722, 1729 (Build)
That's 8. Which methods have hyp: PlayRoutine 3, ShowChapter 1, Build 3? Plus one at 472 is inside PlayRoutine. So Build 3, PlayRoutine 3, ShowChapter 1 = 7? Wait 451,462,472 = 3 (PlayRoutine); 770 = 1 (ShowChapter); 1595,1680,1722,1729 = 4 (Build). 3+1+4=8. Yes.

Wait my earlier cs_methods found a18 methods with hyp: PlayRoutine.MoveNext hyp=3, ShowChapter.MoveNext hyp=1, Build hyp=3. Build hyp=3 not 4? Because line 1595 might be in Build? Let's see: Build starts at 1603 in cs_methods (L1603-1742), so L1595 HYPOTHESIS is before Build, perhaps in `Build` doc comment above method? Then it's attached to previous method? Let me check lines 1590-1605. Probably a comment right before Build (positioned after method brace? at 1595 outside method body). Doesn't matter much; count 8 in file, 3 inside Build body, 1 above Build. Let me check.

Also check the `using System.Diagnostics;` removal — why? a18 removed unused using (no `Debug` used?). Not important; compile clean.

Let me now edit the audit script. I'll rewrite the Build-check part and add additional sections. Use edit calls carefully. Maybe simpler to rewrite whole script? It's long. Use targeted edits.

Edits:
1. In parse_il: build note_msgs set and exclude from ldstr_normal. In current code: notes computed before methods loop; create `note_msgs = {msg for _, msg, _ in notes}`; in ldstr handling: `if ms and ms.group(1) not in note_msgs:`.
2. Build check fixes.
3. Demo defaults.
4. Extra audit sections (inferred semantics, tam08 comparison, hypothesis placement by enclosing method).

Let me apply edits.

### Tool: edit (completed)

Input:

~~~~
{"newString": "    notes_by_line = {}\n    for ln, msg, cat in notes:\n        notes_by_line[ln] = (msg, cat)\n    note_msgs = {msg for _, msg, _ in notes}", "oldString": "    notes_by_line = {}\n    for ln, msg, cat in notes:\n        notes_by_line[ln] = (msg, cat)", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "                if ms and ms.group(1) not in note_msgs:\n                    cur[\"ldstr_normal\"].append(ms.group(1))", "oldString": "                if ms and idx not in notes_by_line:\n                    cur[\"ldstr_normal\"].append(ms.group(1))", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    full_hash = sha256_file(FULL_IL_PATH)\n    chk(\"full IL dump size 27,212,913 B and sha256 1ad39138...\",\n        FULL_IL_PATH.stat().st_size == 27212913 and full_hash == \"1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7\",\n        f\"size={FULL_IL_PATH.stat().st_size} sha256={full_hash}\")\n    lf_bytes = IL_PATH.read_bytes().replace(b\"\\r\\n\", b\"\\n\").rstrip(b\"\\n\")\n    lf_hash = hashlib.sha256(lf_bytes).hexdigest()\n    chk(\"filtered class IL (LF, trailing newline stripped) 385,550 B sha256 77eb0560...\",\n        len(lf_bytes) == 385550 and lf_hash == \"77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83\",\n        f\"LF bytes={len(lf_bytes)} sha256={lf_hash}; CRLF local copy bytes={IL_PATH.stat().st_size} sha256={sha256_file(IL_PATH)}\")", "oldString": "    full_hash = sha256_file(FULL_IL_PATH)\n    chk(\"full IL dump size 27,212,913 B and sha256 1ad39138...\",\n        FULL_IL_PATH.stat().st_size == 27212913 and full_hash == \"1ad39138f3654cb1440b1f920bbd0bd70bd6f117535b8986cd94ef3e4f3f461fbb7\",\n        f\"size={FULL_IL_PATH.stat().st_size} sha256={full_hash}\")\n    lf_bytes = IL_PATH.read_bytes().replace(b\"\\r\\n\", b\"\\n\")\n    lf_hash = hashlib.sha256(lf_bytes).hexdigest()\n    chk(\"filtered class IL (LF) 385,550 B sha256 77eb0560...\",\n        len(lf_bytes) == 385550 and lf_hash == \"77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83\",\n        f\"LF bytes={len(lf_bytes)} sha256={lf_hash}; CRLF local copy bytes={IL_PATH.stat().st_size} sha256={sha256_file(IL_PATH)}\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    got_raw = build[\"ldstr_normal\"]\n    got_unique = list(dict.fromkeys(got_raw))\n    chk(\"Build ldstr GameObject names in IL order (unique)\",\n        got_unique == expected_strings,\n        f\"unique={got_unique} raw_count={len(got_raw)}\")", "oldString": "    got = build[\"ldstr_normal\"]\n    chk(\"Build ldstr GameObject names in IL order\", got == expected_strings, f\"got={got}\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    call_checks = [\n        (\"Type::GetTypeFromHandle\", \"GetTypeFromHandle\", 73),\n        (\"Transform::SetParent\", \"Transform::SetParent\", 8),", "oldString": "    call_checks = [\n        (\"Type::GetTypeFromHandle\", \"GetTypeFromHandle\", 73),\n        (\"Cpp2ILHelpers::NoteDecompilerIssue\", \"NoteDecompilerIssue\", 34),\n        (\"Transform::SetParent\", \"Transform::SetParent\", 8),", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    # Build constants / semantic claims (enum values verified next to their calls)\n    txt_build = \"\\n\".join(build_lines)\n    for const in [\"ldc.r4 1.7777778\", \"ldc.r4 0.585\", \"ldc.i4 500\", \"ldc.r4 1080\", \"ldc.r4 0.245\",\n                  \"ldc.r4 0.165\", \"ldc.r4 0.33\", \"ldc.r4 0.42\", \"ldc.r4 -4\"]:\n        chk(f\"Build contains IL literal `{const}`\", const in txt_build, \"present\" if const in txt_build else \"NOT FOUND\")\n    # semantic call checks with preceding enum/flag constants\n    sem_checks = [\n        (\"Canvas::set_renderMode with ldc.i4 0 (ScreenSpaceOverlay)\", r\"ldc\\.i4 0\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_renderMode\"),\n        (\"Canvas::set_overrideSorting with ldc.i4 1\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_overrideSorting\"),\n        (\"Canvas::set_sortingOrder with ldc.i4 500\", r\"ldc\\.i4 500\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_sortingOrder\"),\n        (\"CanvasScaler m_UiScaleMode = 1 (ScaleWithScreenSize)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: stfld valuetype .*CanvasScaler/ScaleMode .*::m_UiScaleMode\"),\n        (\"CanvasScaler m_ScreenMatchMode = 1 (Expand)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: stfld valuetype .*CanvasScaler/ScreenMatchMode .*::m_ScreenMatchMode\"),\n        (\"AspectRatioFitter::set_aspectMode with ldc.i4 3 (FitInParent)\", r\"ldc\\.i4 3\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*AspectRatioFitter::set_aspectMode\"),\n        (\"AspectRatioFitter::set_aspectRatio 1.7777778\", r\"ldc\\.r4 1\\.7777778\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*AspectRatioFitter::set_aspectRatio\"),\n        (\"Text::set_fontStyle with ldc.i4 1 (Bold)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Text::set_fontStyle\"),\n        (\"RoundedSprite::Apply(..., 8f) call site\", r\"RoundedSprite::Apply\"),\n        (\"CanvasScaler::set_referenceResolution call site\", r\"CanvasScaler::set_referenceResolution\"),\n        (\"AddComponent<CanvasScaler> in fallback branch\", r\"AddComponent<class \\[UnityEngine\\.UI\\]UnityEngine\\.UI\\.CanvasScaler>\"),\n        (\"AddComponent<GraphicRaycaster> in fallback branch\", r\"AddComponent<class \\[UnityEngine\\.UI\\]UnityEngine\\.UI\\.GraphicRaycaster>\"),\n        (\"FindObjectsByType<Canvas> call site\", r\"FindObjectsByType<class \\[UnityEngine\\.UIModule\\]UnityEngine\\.Canvas>\"),\n        (\"Canvas::get_isRootCanvas call site\", r\"Canvas::get_isRootCanvas\"),\n        (\"same-scene check via get_scene\", r\"get_scene\\(\\)\"),\n    ]\n    for label, pattern in sem_checks:\n        ok = re.search(pattern, txt_build) is not None\n        chk(f\"Build IL {label}\", ok, \"matched\" if ok else \"NOT MATCHED\")", "oldString": "    # Build constants\n    txt_build = \"\\n\".join(build_lines)\n    for const in [\"1.7777778\", \"0.585\", \"500\", \"1080\", \"8\"]:\n        chk(f\"Build contains float/int literal token {const}\", const in txt_build, \"token present\" if const in txt_build else \"NOT FOUND\")\n    for word in [\"ScreenSpaceOverlay\", \"CanvasScaler\", \"GraphicRaycaster\", \"AspectRatioFitter\", \"FitInParent\",\n                 \"RoundedSprite\", \"get_isRootCanvas\", \"overrideSorting\", \"sortingOrder\", \"referenceResolution\",\n                 \"fontStyle\", \"FontStyle::Bold\", \"FindObjectsByType\", \"get_scene\"]:\n        chk(f\"Build IL references {word}\", word in txt_build, \"present\" if word in txt_build else \"NOT FOUND\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    expected_ctor = [\"ui.demo.s_normal.title\", \"ui.demo.s_normal.caption\", \"ui.demo.m_normal.title\", \"ui.demo.m_normal.caption\",\n                     \"ui.demo.s1.title\", \"ui.demo.s1.caption\", \"ui.demo.m1.title\", \"ui.demo.m1.caption\"]\n    chk(\".ctor IL strings == the same 8 ui.demo.* static keys (set equality; IL order s_normal, s1, m_normal, m1)\",\n        set(ctor_keys) == set(expected_ctor) and len(ctor_keys) == 8, f\"IL order={ctor_keys}\")", "oldString": "    expected_ctor = [\"ui.demo.s_normal.title\", \"ui.demo.s_normal.caption\", \"ui.demo.m_normal.title\", \"ui.demo.m_normal.caption\",\n                     \"ui.demo.s1.title\", \"ui.demo.s1.caption\", \"ui.demo.m1.title\", \"ui.demo.m1.caption\"]\n    chk(\".ctor IL strings == 8 ui.demo.* static keys\", ctor_keys == expected_ctor, f\"got={ctor_keys}\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    b_err.setdefault(\"DemoShowcase.cs\", 593)\n    a_err.setdefault(\"DemoShowcase.cs\", 0)\n    b_mk.setdefault(\"DemoShowcase.cs\", 679)\n    a_mk.setdefault(\"DemoShowcase.cs\", 0)\n    changed_err = {k: [b_err.get(k, 0), a_err.get(k, 0)] for k in sorted(set(b_err) | set(a_err)) if b_err.get(k, 0) != a_err.get(k, 0)}", "oldString": "    changed_err = {k: [b_err.get(k, 0), a_err.get(k, 0)] for k in sorted(set(b_err) | set(a_err)) if b_err.get(k, 0) != a_err.get(k, 0)}", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~


## 85. ASSISTANT (seq 1037, 2027-01-01T12:53:35Z)

### Reasoning

Now add extra audit sections: inferred semantics inherited from tam08 WIP not labelled HYPOTHESIS in a18; WIP→a18 diff classification; hypothesis placement. Let me add before audit JSON creation. Also fix "methods unmatched" duplicates (partial PickLanguage) — not important but fine. Also blocker classification: partial_il_loss methods (SetDots/ShowCard/NewRow/NewText/NewImage) — tam08/a18 preserved them with 0 HYPOTHESIS, but they contain IL notes. For audit I should mark fidelity: "resolved by tam08 WIP reconstruction: notes in IL are unresolved calls/unmanaged loads; tam08 rewrote; tam08 flagged specific inferred semantics but a18 carries no HYPOTHESIS label there". Let me add to blocker entries:

- `a18_status`: for each IL method, determine matching a18 method(s) and markers/hypothesis, plus inferred inherited flag.

Mapping IL method names to a18: remove quotes format. IL names e.g. `DemoShowcase::Build`, `Slide::GetImages`, `'<PlayRoutine>d__53'::MoveNext`. a18 cs_to_il yields `'<PlayRoutine>d__53'::MoveNext` presumably? It matched in the a18 methods with IL notes output ("il='<PlayRoutine>d__53'::MoveNext"). Good.

For blockers, add `a18_counterpart` by matching name in a18_audit (built later). Need reorder: compute a18_audit before blockers, or enrich after computing a18_audit. I'll do enrichment after a18_audit computed: create dict by il_match, then set each blocker["a18_counterpart"] = {...}. For IL methods not matched (Reset etc.) no counterpart (a18 implements explicit interface / no Reset?). Fine.

Also add inferred semantics cross-check list from tam08:
```
tam08_inferred_flagged = [
 {"item": "Breathing(t) alpha pulse 0.5+0.5*sin(t*3) inferred (IL lost Mathf.Sin @1803B1560)", "a18_method": "Breathing", "a18_lines": "1441-1447", "a18_hypothesis_label": False, "a18_comment_mentions_inferred": True (L1443-1444)},
 {"item": "WaitClick/ShowShots initial clickHint color WithAlpha(textColor,0)", "a18_lines": "939, 1114", "hyp_label": False},
 {"item": "ShowShots pose crossfade WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))", "a18_lines": "1018", "hyp_label": False},
 {"item": "SetDots normal/hover colors mapped to textColor/subTextColor", "a18_lines": "1469-1470", "hyp_label": False},
 {"item": "ShowCard link button colors mapped to textColor/Color.white", "a18_lines": "1535", "hyp_label": False},
 {"item": "SetDots/ShowCard loops rebuilt as foreach/for", "a18_lines": "1451, 1466, 1524", "hyp_label": False},
 {"item": "tam08 report claim 'SetDots label reconstructed as U+25CF bullet'", "actual": "all variants (baseline raw L1716, tam08 WIP L1274, a18 L1475) use \"?\", matching IL ldstr \"?\"", "status": "tam08 report prose inaccurate; code IL-consistent"},
]
```
Wait IL SetDots `ldstr "?"`? Let me verify in IL for SetDots: grep `ldstr "?"` in IL lines 5074-5597. Check quickly with python maybe. I'll add check in script: SetDots IL has `ldstr "?"`. Let me verify now manually with grep. Also verify `@1803B1560` exists in IL for Breathing: yes notes show Breathing unresolved_call @1803B1560.

Check whether a18 line 1443 comment is the only comment. Good.

Also WIP→a18 diff classification: compute via difflib hunks on changed line ranges; or simply record logs/wip_to_a18.diff hunk headers + restore check: verify methods outside {Build, PlayRoutine.MoveNext, ShowChapter.MoveNext} identical (normalized) between WIP and a18. We can compute in script from cs_methods: for each a18 method, find WIP method same type+name+signature-ish; compare sha1_norm; list differences. Overloads: methods with same name (e.g. PickLanguage duplicates) complicate; use (type,name,start order). Simpler: use raw text diff ignoring the three method ranges? Use difflib and check hunk headers; we already know 4 hunks. Let's implement with difflib on line lists and check that all hunks fall in line ranges: using line 5 (using), a18 449-610 (PlayRoutine.MoveNext + Finally), 768-852 (ShowChapter.MoveNext), 1572-1745 (Build). Let me compute actual hunk ranges and include in audit. Also check `using System.Diagnostics;` removal only affects that using.

Also check that a18 file's non-damaged methods match fresh ILSpy? no, not needed.

Let me verify SetDots ldstr "?" and check a18 hypothesis lines context. Then edit script to add sections.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\_xfer; $hits = Select-String -Path DemoShowcase.class.il.txt -Pattern 'ldstr \"\\?\"'; $hits | Where-Object { $_.LineNumber -ge 5074 -and $_.LineNumber -le 5597 } | ForEach-Object { \"SetDots L$($_.LineNumber): $($_.Line.Trim())\" }; cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=1588; $i -le 1606; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
SetDots L5574: IL_053d: ldstr "?"
 1588: 	//     scene-equality + GetComponent<CanvasScaler>() != null parent search; overrideSorting,
 1589: 	//     sortingOrder 500; when no parent canvas exists: ScreenSpaceOverlay + CanvasScaler
 1590: 	//     (ScaleWithScreenSize, referenceResolution height/width 1080, Expand) + GraphicRaycaster;
 1591: 	//     AspectRatioFitter FitInParent (3), aspectRatio 1.7777778f; RoundedSprite.Apply radius 8f;
 1592: 	//     View image color == backgroundColor (same lifted `this` offset 89 as the root image);
 1593: 	//     View offsetMax uses -4f; chapterLine sizeDelta uses recovered 0.585f and 3f;
 1594: 	//     FontStyle.Bold on the slide title.
 1595: 	// HYPOTHESIS: the lifted pseudo-IL erased the stack arguments of every NewText/NewImage/
 1596: 	// NewRow/Stretch call (replaced by uninitialized slot dummies), so all anchorMin/anchorMax,
 1597: 	// font sizes, alignments, link/dot spacing and the Accent/capture-area geometry below are
 1598: 	// inferred values chosen to match the recovered consumers (ShowCard offsetY 52, SetDots
 1599: 	// 36x36 @ size 22, ShowCard link size 32, ShowSlide/ShowShots/ScaleLine, 16:9 captures) and
 1600: 	// the reference 1080x1080 canvas. These layout numbers are NOT byte-exact and remain pending
 1601: 	// a device screenshot comparison; the object graph, component types, colors, constants and
 1602: 	// field bindings above are evidence-backed.
 1603: 	private void Build()
 1604: 	{
 1605: 		Canvas parentCanvas = null;
 1606: 		Canvas[] canvases = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);

~~~~


## 86. ASSISTANT (seq 1047, 2027-01-01T12:53:46Z)

### Reasoning

Good. Now add sections to script: inferred semantics, WIP→a18 diff, blocker a18_status, hypothesis placement, verdict. Let me edit before `audit = {`.

### Tool: edit (completed)

Input:

~~~~
{"newString": "    # ---- inferred semantics inherited from tam08 WIP (not labelled HYPOTHESIS in a18) ----\n    a18_lines = a18_text.splitlines()\n    def line_has(n, needle):\n        return 0 < n <= len(a18_lines) and needle in a18_lines[n - 1]\n    inferred_inherited = [\n        {\"item\": \"Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (Method not found @1803B1560); alpha pulse 0.5+0.5*sin(t*3) inferred (tam08 patch 5).\",\n         \"a18_lines\": [1441, 1447], \"a18_hypothesis_label\": any(\"HYPOTHESIS\" in a18_lines[i - 1] for i in range(1441, 1448)),\n         \"a18_comment\": \"L1443-1444 says 'inferred and flagged in the report' (tam08 report), not a HYPOTHESIS tag\",\n         \"verified\": \"IL line 5037-5072 has unresolved_call @1803B1560 (Mathf.Sin); 0 markers in a18 because the lost call is replaced by the inferred formula.\"},\n        {\"item\": \"WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads uninitialized local; WithAlpha(textColor, 0f) inferred.\",\n         \"a18_lines\": [939, 1114], \"a18_hypothesis_label\": False,\n         \"verified\": \"a18 L939 and L1114 use WithAlpha(demoShowcase.textColor, 0f); no HYPOTHESIS tag.\"},\n        {\"item\": \"ShowShots.MoveNext pose crossfade: IL set_color reads lost Color local; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred.\",\n         \"a18_lines\": [1018], \"a18_hypothesis_label\": False,\n         \"verified\": \"a18 L1018; no HYPOTHESIS tag.\"},\n        {\"item\": \"SetDots normal/hover colors: Color locals uninitialized in lifted IL; mapped to textColor / subTextColor.\",\n         \"a18_lines\": [1469, 1470], \"a18_hypothesis_label\": False,\n         \"verified\": \"a18 L1469-1470; no HYPOTHESIS tag.\"},\n        {\"item\": \"ShowCard ending link button colors: Color locals uninitialized in lifted IL; mapped to textColor / Color.white.\",\n         \"a18_lines\": [1535], \"a18_hypothesis_label\": False,\n         \"verified\": \"a18 L1535; no HYPOTHESIS tag.\"},\n        {\"item\": \"SetDots / ShowCard link iteration loops rebuilt as foreach/for after lifted IL loop corruption.\",\n         \"a18_lines\": [1451, 1466, 1524], \"a18_hypothesis_label\": False,\n         \"verified\": \"a18 L1451 foreach (Transform child in dotRow), L1466 for (i < shots.Count), L1524 foreach (Link link in links).\"},\n        {\"item\": \"tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses \\\"?\\\".\",\n         \"a18_lines\": [1475], \"a18_hypothesis_label\": False,\n         \"verified\": \"IL SetDots line 5574 is ldstr \\\"?\\\"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use \\\"?\\\". tam08 report prose is stale/inaccurate; code is IL-consistent.\"},\n    ]\n\n    # ---- WIP -> a18 diff hunks (should touch only using + the 3 damaged methods) ----\n    import difflib\n    wip_lines = WIP.read_text(encoding=\"utf-8\").splitlines()\n    sm = difflib.SequenceMatcher(None, wip_lines, a18_lines, autojunk=False)\n    hunks = []\n    for tag, i1, i2, j1, j2 in sm.get_opcodes():\n        if tag != \"equal\":\n            hunks.append({\"op\": tag, \"wip_lines\": [i1 + 1, i2], \"a18_lines\": [j1 + 1, j2], \"wip_removed\": i2 - i1, \"a18_added\": j2 - j1})\n    using_removed = [l for l in wip_lines if l.strip() == \"using System.Diagnostics;\"][0]\n    using_only = any(h[\"wip_lines\"][1] - h[\"wip_lines\"][0] == 1 and h[\"a18_added\"] == 0 and wip_lines[h[\"wip_lines\"][0] - 1].strip() == \"using System.Diagnostics;\" for h in hunks)\n    # classify each non-using hunk by enclosing a18 method\n    def enclosing_a18_method(line_no):\n        for m in a18_methods:\n            if m[\"start_line\"] <= line_no <= m[\"end_line\"]:\n                return f\"{m['type']}::{m['name']} [{m['start_line']}-{m['end_line']}]\"\n        return \"<outside method>\"\n    for h in hunks:\n        h[\"a18_enclosing_method\"] = enclosing_a18_method(h[\"a18_lines\"][0]) if h[\"a18_lines\"
... [truncated 4152 chars]
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "        \"a18_methods_vs_il\": a18_audit,\n        \"inferred_semantics_inherited_from_tam08_not_hypothesis_labelled\": inferred_inherited,\n        \"wip_to_a18_diff\": wip_to_a18,\n        \"fidelity_verdict\": verdict,\n        \"il_evidence_verification\": check,", "oldString": "        \"a18_methods_vs_il\": a18_audit,\n        \"il_evidence_verification\": check,", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    print(\"wip marker methods:\", [(m[\"type\"], m[\"name\"], m[\"markers\"]) for m in wip_marker_methods])\n    print(\"wip->a18 hunks:\", [(h[\"op\"], h[\"wip_lines\"], h[\"a18_lines\"], h[\"a18_enclosing_method\"]) for h in hunks])\n    print(\"wip->a18 touched:\", touched, \"only3:\", wip_to_a18[\"only_three_damaged_methods_touched\"], \"usingRemovedOnly:\", using_only)\n    print(\"inferred untagged:\", [(x[\"a18_lines\"], x[\"a18_hypothesis_label\"]) for x in inferred_inherited])\n    unmatched = [x for x in a18_audit if not x[\"il_match\"]]\n    print(\"a18 methods unmatched to IL:\", [(x[\"cs_type\"], x[\"cs_method\"], x[\"cs_lines\"]) for x in unmatched])", "oldString": "    print(\"wip marker methods:\", [(m[\"type\"], m[\"name\"], m[\"markers\"]) for m in wip_marker_methods])\n    unmatched = [x for x in a18_audit if not x[\"il_match\"]]\n    print(\"a18 methods unmatched to IL:\", [(x[\"cs_type\"], x[\"cs_method\"], x[\"cs_lines\"]) for x in unmatched])", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~


## 87. ASSISTANT (seq 1065, 2027-01-01T12:54:02Z)

### Reasoning

Also the blocker generation happens before verdict; blockers are written to JSON using `blockers` after enrichment? Check order in script: blockers built, then cs inventory, then hyp sites, then wip markers, then compile logs, then... I inserted the enrichment before `audit = {`, and the `blockers_demoshowcase.json` write is after audit in the code? Let me check: the earlier script wrote audit then blockers JSON. Yes `(OUTDIR / "blockers_demoshowcase.json").write_text(...)` comes after the audit write. So enrichment included. Good.

One issue: in blockers, the `reconstructable` for partial_il_loss methods says "a18 override must be checked method-by-method" — but we now know a18 carries them from tam08 WIP with 0 HYPOTHESIS and specific unresolved notes. Let me update blocker fidelity text using a18 counterpart info. In the enrichment step set `b["fidelity"]` for partial_il_loss to describe. Better: after enrichment, loop blockers and adjust:
- For `partial_il_loss` methods: "IL shows N notes (unresolved helpers inlined by Cpp2IL / unmanaged loads); a18 preserves tam08 WIP rewritten method with 0 markers and no HYPOTHESIS tags; tam08 flagged inferred sub-parts..." Hmm keep simple: mark `a18_resolution`:
  - For each blocker: if counterpart has markers 0 and hyp 0: "a18 body is marker-free; IL notes were resolved by the tam08 WIP rewrite (IL pseudo-IL artifact: inlined helpers @18032B9E0/@18032B9C0/@18032C370/@18032C750 etc. / unmanaged metadata loads)". For Build/MoveNexts: already labelled.
Add `b["a18_resolution"]` computed in enrichment.

Also check the claim "Build has 34 NoteDecompilerIssue sites" - note_sites counts 34? earlier output Build notes=34 (9 unresolved + 25 unmanaged = 34). Wait earlier a18's il_evidence said Cpp2ILHelpers::NoteDecompilerIssue 34 in Build; match. Good.

Also check `sem_checks` regex uses `\s*\n` — Build IL text lines have leading tabs; `\s*` matches newline then next line begins tabs then "IL_..." — but the pattern between `ldc.i4 0` and next line: the line ends with "ldc.i4 0", then "\n\t\t\tIL_07e2: call..." so regex `ldc\.i4 0\s*\n\s*IL_[0-9A-F]+: call` — `\s*` after 0 could consume newline, then `\n` requires another newline! Bug: `\s*\n` might backtrack: `\s*` matches empty, `\n` matches newline, `\s*` matches tabs, then IL_... yes works because `\s*` can be empty. Fine.
But `[0-9A-F]+` uppercase matches.
`AddComponent<class [UnityEngine.UI]UnityEngine.UI.CanvasScaler>` — regex escapes brackets. The IL line: `call instance !!0 [UnityEngine.CoreModule]UnityEngine.GameObject::AddComponent<class [UnityEngine.UI]UnityEngine.UI.CanvasScaler>()`. matches.
`FindObjectsByType<class [UnityEngine.UIModule]UnityEngine.Canvas>` matches likely.
`get_scene()` appears as `get_scene()`? In IL maybe `call instance valuetype [UnityEngine.CoreModule]UnityEngine.SceneManagement.Scene ...::get_scene()`. Regex `get_scene\(\)` matches.
`RoundedSprite::Apply` matches.

Full hash string: verify exact actual: `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`. In edit I wrote `...1b920bbd70bd6f...` let me check actual output chars: "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7". Compare script: "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7" — yes I fixed to bbd70bd? I wrote `1b920bbd70bd6f` — actual `1b920bbd70bd6f`. Looks same. Wait earlier failing script had `1b920bbd0bd6f` (missing 7). New edit: `1b920bbd70bd6f` yes includes 7. Good.

Let me add a18_resolution enrichment and run.

### Tool: edit (completed)

Input:

~~~~
{"newString": "        b[\"a18_counterpart\"] = [\n            {\"cs_type\": c[\"cs_type\"], \"cs_method\": c[\"cs_method\"], \"cs_lines\": c[\"cs_lines\"],\n             \"markers\": c[\"markers\"], \"hypothesis_labels\": c[\"hypothesis\"], \"il_notes\": c[\"il_note_count\"]}\n            for c in cp\n        ]\n        if b[\"blocker_kind\"] in (\"partial_il_loss\",):\n            b[\"a18_resolution\"] = (\n                \"a18 carries the tam08 WIP rewrite of this method: marker-free and compile-clean, with 0 HYPOTHESIS labels. \"\n                f\"Its IL notes ({b['note_counts']}) are Cpp2IL decompiler artifacts (inlined typeof/metadata helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750, unmanaged metadata loads, stack warnings); \"\n                \"tam08 reported the inferred semantics it introduced (colors/label/loop rebuilds) in its report/blocker_inventory, not as HYPOTHESIS comments in a18.\"\n            )\n        elif b[\"blocker_kind\"] == \"isolated_il_note\":\n            b[\"a18_resolution\"] = (\n                f\"a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({b['note_counts']}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).\"\n            )\n        elif b[\"blocker_kind\"] == \"pseudo_il_stack_arg_damage\":\n            b[\"a18_resolution\"] = \"a18 rebuilds Build() with 4 HYPOTHESIS sites; structure/strings/calls/fields/constants IL-confirmed; layout arguments inferred.\"\n        elif b[\"blocker_kind\"] == \"body_lost_stub\":\n            b[\"a18_resolution\"] = \"a18 invents a replacement state-machine flow from surviving fields/state range/method references; labelled HYPOTHESIS in source; behavior UNVERIFIED.\"", "oldString": "        b[\"a18_counterpart\"] = [\n            {\"cs_type\": c[\"cs_type\"], \"cs_method\": c[\"cs_method\"], \"cs_lines\": c[\"cs_lines\"],\n             \"markers\": c[\"markers\"], \"hypothesis_labels\": c[\"hypothesis\"], \"il_notes\": c[\"il_note_count\"]}\n            for c in cp\n        ]", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py 2>&1 | Select-Object -Last 45"}
~~~~

Output:

~~~~
  '<Fade>d__57'::System.Collections.IEnumerator.Reset     notes=4   isolated_il_note lines=1367-1411 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<HoldOrClick>d__54'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=1660-1704 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<PlayRoutine>d__53'::MoveNext                          notes=4   body_lost_stub lines=1850-1906 {'unmanaged_load': 3, 'indirect_jump': 1}
  '<PlayRoutine>d__53'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=1954-1998 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<ScaleLine>d__56'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=2373-2417 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<ShowChapter>d__55'::MoveNext                          notes=2   body_lost_stub lines=2509-2564 {'unmanaged_load': 1, 'indirect_jump': 1}
  '<ShowChapter>d__55'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=2586-2630 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<ShowShots>d__58'::MoveNext                            notes=1   isolated_il_note lines=2725-3325 {'unresolved_call': 1}
  '<ShowShots>d__58'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=3347-3391 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  '<WaitClick>d__63'::MoveNext                            notes=1   isolated_il_note lines=3485-3751 {'unresolved_call': 1}
  '<WaitClick>d__63'::System.Collections.IEnumerator.Reset notes=4   isolated_il_note lines=3773-3817 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
  DemoShowcase::PickLanguage                              notes=1   isolated_il_note lines=4041-4260 {'stack_or_operand_warning': 1}
  DemoShowcase::Start                                     notes=1   isolated_il_note lines=4367-4522 {'stack_or_operand_warning': 1}
  DemoShowcase::Breathing                                 notes=1   isolated_il_note lines=5037-5072 {'unresolved_call': 1}
  DemoShowcase::SetDots                                   notes=18  partial_il_loss lines=5074-5597 {'unresolved_call': 5, 'unmanaged_load': 10, 'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1}
  DemoShowcase::ShowCard                                  notes=21  partial_il_loss lines=5654-6249 {'unresolved_call': 6, 'unmanaged_load': 12, 'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1}
  DemoShowcase::Build                                     notes=34  pseudo_il_stack_arg_damage lines=6493-10498 {'unresolved_call': 9, 'unmanaged_load': 25}
  DemoShowcase::NewRow                                    notes=7   partial_il_loss lines=10500-10872 {'unmanaged_load': 2, 'unresolved_call': 5}
  DemoShowcase::NewTextButton                             notes=1   isolated_il_note lines=10874-11077 {'stack_or_operand_warning': 1}
  DemoShowcase::NewText                                   notes=7   partial_il_loss lines=11079-11464 {'unmanaged_load': 2, 'unresolved_call': 5}
  DemoShowcase::NewImage                                  notes=7   partial_il_loss lines=11466-11822 {'unmanaged_load': 2, 'unresolved_call': 5}
wip marker methods: [('DemoShowcase/_003CPlayRoutine_003Ed__53', 'MoveNext', 4), ('DemoShowcase/_003CShowChapter_003Ed__55', 'MoveNext', 2), ('DemoShowcase', 'Build', 43)]
wip->a18 hunks: [('delete', [6, 6], [6, 5], '<outside method>'), ('replace', [452, 455], [451, 464], 'DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]'), ('replace', [457, 460], [466, 466], 'DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]'), ('replace', [462, 462], [468, 597], 'DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]'), ('replace', [635, 635], [770, 781], 'DemoShowcase/_003CShowChapter_003Ed__55::MoveNext [768-850]'), ('replace', [637, 646], [783, 783], 'DemoShowcase/_003CShowChapter_003Ed__55::MoveNext [768-850]'), ('replace', [648, 648], [785, 849], 'DemoShowcase/
... [truncated 4943 chars]
~~~~


## 88. ASSISTANT (seq 1079, 2027-01-01T12:54:15Z)

### Reasoning

Output truncated top; need to see evidence check summary and FAILs and why usingRemovedOnly False. Let me run head/filter. Also inspect the hunk details: the first hunk is `delete` at wip line 6 -> a18 line [6,5] empty range; my using_only check required `wip_removed==1 and a18_added==0` and wip_lines[...]=="using System.Diagnostics;" — a18_lines [6,5] means j1=5,j2=5 → h["a18_lines"][0] = 6, but a18_added=0, wip_removed=1. Why false? Because my check `h["wip_lines"][1] - h["wip_lines"][0] == 1`: wip_lines [6,6] → 6-6=0, not 1. Opcode ranges are [i1+1, i2] where i2 exclusive in 0-based = inclusive last line in 1-based. So removed count is i2-i1 = 1; range difference is 0. Fix using check to `h["wip_removed"] == 1 and h["a18_added"] == 0`. Also the Build hunk at wip 1372→a18 1573-1603 is the leading comment/HYPOTHESIS block replacing the `private unsafe void Build()` line; enclosing method returns outside because a18 Build starts at 1603. That's fine — touched list only has 3 methods. Update using check.

Let me see top output (evidence check summary & fails).

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py 2>&1 | Select-Object -First 14; \"=== il_evidence_check.txt\"; Get-Content analysis\\il_evidence_check.txt"}
~~~~

Output:

~~~~
IL: {"source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)", "full_dump_bytes": 27212913, "full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7", "filtered_class_il_lf_bytes": 385550, "filtered_class_il_lf_sha256": "77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83", "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"}, "method_count": 92, "total_il_lines": 8458, "total_note_sites": 142, "note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}, "methods_with_notes": 26}
evidence check: {'total': 65, 'pass': 61, 'fail': 4}
FAIL: Build IL Canvas::set_renderMode with ldc.i4 0 (ScreenSpaceOverlay) :: NOT MATCHED
FAIL: Build IL CanvasScaler m_UiScaleMode = 1 (ScaleWithScreenSize) :: NOT MATCHED
FAIL: Build IL AspectRatioFitter::set_aspectMode with ldc.i4 3 (FitInParent) :: NOT MATCHED
FAIL: Build IL AspectRatioFitter::set_aspectRatio 1.7777778 :: NOT MATCHED
compile delta: {"errors": -593, "files_with_errors": -1, "files_zero_error": 1, "files_zero_error_zero_markers": 1} demo: [593, 0] [679, 0] regErr: {} regMk: {}
blockers: 26 kinds: {'isolated_il_note': 18, 'body_lost_stub': 2, 'partial_il_loss': 5, 'pseudo_il_stack_arg_damage': 1}
  Slide::GetImages                                        notes=3   isolated_il_note lines=55-218 {'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1}
  Slide::.ctor                                            notes=1   isolated_il_note lines=220-259 {'unresolved_call': 1}
  Shot::.ctor                                             notes=1   isolated_il_note lines=270-299 {'unresolved_call': 1}
  ButtonFx::Update                                        notes=2   isolated_il_note lines=479-846 {'unmanaged_load': 1, 'stack_or_operand_warning': 1}
  '<>c__DisplayClass69_0'::'<NewTextButton>b__0'          notes=1   isolated_il_note lines=995-1032 {'indirect_jump': 1}
  '<Fade>d__57'::System.Collections.IEnumerator.Reset     notes=4   isolated_il_note lines=1367-1411 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
=== il_evidence_check.txt
DemoShowcase IL evidence verification (agent-49, tam15) against local dump
DLL sha256 7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9 bytes 3726848
full dump sha256 1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7 bytes 27212913
filtered class IL LF sha256 77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83 bytes 385550
summary: {'total': 65, 'pass': 61, 'fail': 4}

[PASS] full IL dump size 27,212,913 B and sha256 1ad39138... :: size=27212913 sha256=1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7
[PASS] filtered class IL (LF, trailing newline stripped) 385,550 B sha256 77eb0560... :: LF bytes=385550 sha256=77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83; CRLF local copy bytes=398363 sha256=5cf3b2e405c13a771a789737a061ca69979b9eda49baee460ae84a9011e75c9c
[PASS] Build RVA 0x16084, code 12922 B, dump lines 6493-10498, 3321 IL lines :: rva=0x16084 code=12922 lines=6493-10498 il_lines=3321
[PASS] PlayRoutine.MoveNext RVA 0x1b5a30, code 118 B, lines 1850-1906 :: rva=0x1b5a30 code=118 lines=1850-1906 il_lines=30
[PASS] ShowChapter.MoveNext RVA 0x1b5eb4, code 106 B, lines 2509-2564 :: rva=0x1b5eb4 code=106 lines=2509-2564 il_lines=26
[PASS] Build ldstr GameObject names in IL order (unique) :: unique=['DemoShowcase', 'Card', 'Content', 'Sub', 'Links', 'Chapter', 'Label', 'ChapterLine', 'Title', 'Slide', 'CaptureArea', 'View', 'Zoom', 'Accent', 'Caption', 'Dots', 'ClickHint', 'Frame', 'Capture', 'CaptureNext'] raw_count=30
[PASS] Build call count Type::GetTypeFromHandle == 73 :: got=73
[PASS] Build call count Transform::SetParent == 8 :: got=8
[PASS] Build call count DemoShowcase::Stretch == 8 :: 
... [truncated 4824 chars]
~~~~


## 89. ASSISTANT (seq 1089, 2027-01-01T12:54:23Z)

### Reasoning

4 regex FAILs due to regex crossing blank lines / indentation. Looking at IL:
```
IL_07d9: ldloc 26
IL_07dd: ldc.i4 0
IL_07e2: call instance void ...Canvas::set_renderMode(...)
```
Between `ldc.i4 0` and `IL_07e2` is just newline + tabs. My pattern `ldc\.i4 0\s*\n\s*IL_...` — wait the line starts with tabs before `IL_07e2:`, but between there are TWO newlines? Build IL lines have blank lines between instructions? Looking at the grep output earlier, lines 7397-7403:
```
7397: IL_07d4: br IL_07d9
7398: (blank)
7399: IL_07d9: ldloc 26
7400: IL_07dd: ldc.i4 0
7401: IL_07e2: call instance ...
```
No blank between 7400/7401. Pattern issue: `IL_[0-9A-F]+:` — but line starts with tabs; `\s*` handles. Hmm, why not matched? Because `ldc\.i4 0` is followed by `\s*\n`: `\s*` greedily matches "\n\t\t\t" then backtracks to find `\n`... should match. Wait maybe there's a blank line between every instruction in this IL dump? The grep display filtered only matched lines? No, my earlier loop printed all lines from ln-4 to ln+3 including blank lines at 7398 (before), but lines 7399-7401 no blank. Hmm. Wait the pattern `call instance void .*Canvas::set_renderMode` — actual line: `call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_renderMode(...)` matches `.*Canvas::set_renderMode`. `ldc\.i4 0\s*\n` — but actual line 7400 says `ldc.i4 0`? Let me check the exact raw line. In the earlier output: `7400 : IL_07dd: ldc.i4 0` yes.

Oh! The `\n` in a Python raw string within the file written by the write tool: I wrote `r"ldc\.i4 0\s*\n\s*IL_[0-9A-F]+: call..."` — in a raw string, `\n` is two characters backslash+n, NOT newline! Python re treats `\n` in pattern as newline? In regex, `\n` escape does mean newline (re module interprets \n as newline even in raw pattern strings). Yes re compiles `\n` to newline. Hmm.

Wait, maybe the text line endings are `\r\n`? I read with splitlines() and joined with "\n", so no \r. Hmm.

Let me test that regex quickly in Python on Build text. Possibly the line has `ldc.i4.0`? No, output shows `IL_07dd: ldc.i4 0`. Let me check actual string around there.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport re\nt=open(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt',encoding='utf-8').read().replace('\\r\\n','\\n')\ni=t.find('set_renderMode')\nprint(repr(t[i-140:i+60]))\nprint('m1', bool(re.search(r'ldc\\.i4 0\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_renderMode', t)))\nprint('m2', bool(re.search(r'ldc\\.i4 0[^\\n]*\\n[^\\n]*set_renderMode', t)))\ni=t.find('set_aspectMode'); print(repr(t[i-100:i+40]))\ni=t.find('m_UiScaleMode'); print(repr(t[i-120:i+50]))\n\""}
~~~~

Output:

~~~~
'ade\n\n\t\tIL_07d4: br IL_07d9\n\n\t\tIL_07d9: ldloc 26\n\t\tIL_07dd: ldc.i4 0\n\t\tIL_07e2: call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_renderMode(valuetype [UnityEngine.UIModule]UnityEngine.R'
m1 False
m2 True
'\t\tIL_1d80: ldc.i4 3\n\t\tIL_1d85: call instance void [UnityEngine.UI]UnityEngine.UI.AspectRatioFitter::set_aspectMode(valuetype [UnityEngine.UI'
'83a: stfld valuetype [UnityEngine.UI]UnityEngine.UI.CanvasScaler/ScaleMode [UnityEngine.UI]UnityEngine.UI.CanvasScaler::m_UiScaleMode\n\t\tIL_083f: ldloc 27\n\t\tIL_0843: ldloc'

~~~~


## 90. SYNTHETIC (seq 1100, 2027-01-01T12:54:33Z)

<background-result kind="shell" id="sh_2d14d729e001fXqHd1ZaVlyG0s" state="completed" command="cd C:\dgps4-a49\repo; git grep -n -I -e "ui.demo.end" -e "ui.chapter.label" -e "ui.chapter.1" origin/main 2>$null | Select-Object -First 10; git grep -n -I -e "ui.demo.end" -e "ui.chapter.label" origin/agent-18/help-tam13 2>$null | Select-Object -First 10; git log --all --oneline -S "ui.demo.end.title" 2>$null | Select-Object -First 5">
origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md:140:   shrink, chapter number 1, text keys `ui.chapter.label` (format string) + `ui.chapter.1`,
origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md:145:UI text keys used by the lost bodies (`ui.demo.end.title`, `ui.demo.end.sub`,
origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md:147:`ui.chapter.label`, `ui.chapter.1`) were observed in a previous session from the Taming
origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md:244:    Taming project or agent-38 when available) — especially `ui.chapter.label`, `ui.chapter.1`,
origin/agent-18/help-tam13:reports/helpers/tam13-agent-18.md:245:    `ui.demo.click`, `ui.demo.click_title`, `ui.demo.end.*`, `ui.demo.outro.*`.
origin/agent-18/help-tam13:taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs:460:			//   - UIText keys ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click and
origin/agent-18/help-tam13:taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs:532:					demoShowcase.ShowCard(UIText.Get("ui.demo.end.title"), UIText.Get("ui.demo.end.sub"), ending: false);
origin/agent-18/help-tam13:taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs:778:			//   - UIText keys ui.chapter.label ("Ch. {0}") and ui.chapter.1 exist in UITexts.
origin/agent-18/help-tam13:taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs:790:				demoShowcase.chapterLabel.text = string.Format(UIText.Get("ui.chapter.label"), 1);
origin/agent-18/help-tam13:taming/tam13/helpers/agent-18/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs:460:			//   - UIText keys ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click and
007997a7 session archive agent-18: free_limit_replace (run 53125030191) [season 20270101T114318Z-sesd2f09]
110c71aa session archive agent-18: task_complete:tam13 (run 53125030191) [season 20270101T111340Z-sesd2f30]
523ff0f2 tam13 helper a18: clean DemoShowcase.cs override (575/679 -> 0/0) + IL evidence
dd7e301e session archive agent-18: free_limit_replace (run 53120560394) [season 20270101T102144Z-sesd2f57]

</background-result>


## 91. ASSISTANT (seq 1101, 2027-01-01T12:54:33Z)

### Reasoning

The git grep shows those keys only exist in a18's own branch/session archive (not anywhere on main). So indeed unverified outside a18's claim; no Taming UITexts export in repo.

Regex issue: `IL_07dd: ldc.i4 0\n\t\tIL_07e2: call...` — my regex had `ldc\.i4 0\s*\n\s*IL_` — oh! `\s*` before `\n` is greedy but can match empty, then `\n` matches... Then `\s*` matches tabs, `IL_...`. Should match! Why m1 False? Look at pattern: `call instance void .*Canvas::set_renderMode`. Actual: `call instance void [UnityEngine.UIModule]UnityEngine.Canvas::set_renderMode` matches. Wait `.*Canvas::set_renderMode` — there's `UnityEngine.Canvas::set_renderMode`, matches. Hmm but m1 false. Because `\s*\n\s*` — `\s` includes `\n` and tabs... after `ldc.i4 0`, next char is `\n`. `\s*` greedy consumes `\n\t\t`, then `\n` needs match at `I` fails, backtrack `\s*` to consume nothing, `\n` matches, `\s*` consumes `\t\t`, `IL_` matches. Should work! Unless in regex `ldc\.i4 0` — `ldc.i4 0` is literal. Hmm.

Wait the regex in my test: `r'ldc\.i4 0\s*\n\s*IL_[0-9A-F]+: call instance void .*Canvas::set_renderMode'`. `IL_[0-9A-F]+:` — the IL line is `IL_07e2:` → `07e2` lowercase hex! My char class `[0-9A-F]` doesn't include lowercase. That's the bug. Fix regex to `[0-9A-Fa-f]+`. Also m_UiScaleMode check: `stfld valuetype .../ScaleMode ...::m_UiScaleMode` — actual line: `IL_083a: stfld valuetype [UnityEngine.UI]UnityEngine.UI.CanvasScaler/ScaleMode [UnityEngine.UI]UnityEngine.UI.CanvasScaler::m_UiScaleMode` and preceding line `IL_0835: ldc.i4 1`. Regex has `[0-9A-F]+:` also affected (IL_083a lowercase). Same for set_aspectMode `IL_1d85` (lowercase d). Fix char class.

Also update using check. Then rerun.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python - <<'PY'\nimport re, pathlib\np = pathlib.Path('tools/audit_demoshowcase.py')\ns = p.read_text(encoding='utf-8')\ns = s.replace('IL_[0-9A-F]+: call instance void', 'IL_[0-9A-Fa-f]+: call instance void')\ns = s.replace('IL_[0-9A-F]+: stfld valuetype', 'IL_[0-9A-Fa-f]+: stfld valuetype')\ns = s.replace('using_only = any(h[\"wip_lines\"][1] - h[\"wip_lines\"][0] == 1 and h[\"a18_added\"] == 0', 'using_only = any(h[\"wip_removed\"] == 1 and h[\"a18_added\"] == 0')\np.write_text(s, encoding='utf-8')\nprint('patched')\nPY\npython tools\\audit_demoshowcase.py 2>&1 | Select-Object -First 5; Get-Content analysis\\il_evidence_check.txt | Select-String -Pattern 'FAIL' ; (Get-Content analysis\\il_evidence_check.txt | Select-String -Pattern 'summary')"}
~~~~

Output:

~~~~
ParserError: 
Line |
   1 |  cd C:\dgps4-a49\work\tam15; python - <<'PY'
     |                                        ~
     | Missing file specification after redirection operator.

Exit code: 1
~~~~


## 92. ASSISTANT (seq 1111, 2027-01-01T12:54:40Z)

### Reasoning

PowerShell doesn't support heredoc. Use python -c with simple replacements, or edit tool. Use edit calls.

### Tool: edit (completed)

Input:

~~~~
{"newString": "        (\"Canvas::set_renderMode with ldc.i4 0 (ScreenSpaceOverlay)\", r\"ldc\\.i4 0\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_renderMode\"),\n        (\"Canvas::set_overrideSorting with ldc.i4 1\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_overrideSorting\"),\n        (\"Canvas::set_sortingOrder with ldc.i4 500\", r\"ldc\\.i4 500\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_sortingOrder\"),\n        (\"CanvasScaler m_UiScaleMode = 1 (ScaleWithScreenSize)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-Fa-f]+: stfld valuetype .*CanvasScaler/ScaleMode .*::m_UiScaleMode\"),\n        (\"CanvasScaler m_ScreenMatchMode = 1 (Expand)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-Fa-f]+: stfld valuetype .*CanvasScaler/ScreenMatchMode .*::m_ScreenMatchMode\"),\n        (\"AspectRatioFitter::set_aspectMode with ldc.i4 3 (FitInParent)\", r\"ldc\\.i4 3\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*AspectRatioFitter::set_aspectMode\"),\n        (\"AspectRatioFitter::set_aspectRatio 1.7777778\", r\"ldc\\.r4 1\\.7777778\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*AspectRatioFitter::set_aspectRatio\"),\n        (\"Text::set_fontStyle with ldc.i4 1 (Bold)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-Fa-f]+: call instance void .*Text::set_fontStyle\"),", "oldString": "        (\"Canvas::set_renderMode with ldc.i4 0 (ScreenSpaceOverlay)\", r\"ldc\\.i4 0\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_renderMode\"),\n        (\"Canvas::set_overrideSorting with ldc.i4 1\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_overrideSorting\"),\n        (\"Canvas::set_sortingOrder with ldc.i4 500\", r\"ldc\\.i4 500\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Canvas::set_sortingOrder\"),\n        (\"CanvasScaler m_UiScaleMode = 1 (ScaleWithScreenSize)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: stfld valuetype .*CanvasScaler/ScaleMode .*::m_UiScaleMode\"),\n        (\"CanvasScaler m_ScreenMatchMode = 1 (Expand)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: stfld valuetype .*CanvasScaler/ScreenMatchMode .*::m_ScreenMatchMode\"),\n        (\"AspectRatioFitter::set_aspectMode with ldc.i4 3 (FitInParent)\", r\"ldc\\.i4 3\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*AspectRatioFitter::set_aspectMode\"),\n        (\"AspectRatioFitter::set_aspectRatio 1.7777778\", r\"ldc\\.r4 1\\.7777778\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*AspectRatioFitter::set_aspectRatio\"),\n        (\"Text::set_fontStyle with ldc.i4 1 (Bold)\", r\"ldc\\.i4 1\\s*\\n\\s*IL_[0-9A-F]+: call instance void .*Text::set_fontStyle\"),", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "    using_only = any(h[\"wip_removed\"] == 1 and h[\"a18_added\"] == 0 and wip_lines[h[\"wip_lines\"][0] - 1].strip() == \"using System.Diagnostics;\" for h in hunks)", "oldString": "    using_only = any(h[\"wip_lines\"][1] - h[\"wip_lines\"][0] == 1 and h[\"a18_added\"] == 0 and wip_lines[h[\"wip_lines\"][0] - 1].strip() == \"using System.Diagnostics;\" for h in hunks)", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~


## 93. ASSISTANT (seq 1125, 2027-01-01T12:54:48Z)

### Reasoning

Also `set_offsetMax` check for -4: fine. Wait "Text::set_fontStyle with ldc.i4 1" passed earlier with lowercase? It was `IL_2937` uppercase-ish (digits only) so matched. Fine.

Rerun.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py > analysis\\audit_run.log 2>&1; Get-Content analysis\\audit_run.log | Select-Object -First 4; Select-String -Path analysis\\il_evidence_check.txt -Pattern 'FAIL|summary'; Select-String -Path analysis\\audit_run.log -Pattern 'wip->a18 touched'"}
~~~~

Output:

~~~~
IL: {"source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)", "full_dump_bytes": 27212913, "full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7", "filtered_class_il_lf_bytes": 385550, "filtered_class_il_lf_sha256": "77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83", "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"}, "method_count": 92, "total_il_lines": 8458, "total_note_sites": 142, "note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}, "methods_with_notes": 26}
evidence check: {'total': 65, 'pass': 65, 'fail': 0}
compile delta: {"errors": -593, "files_with_errors": -1, "files_zero_error": 1, "files_zero_error_zero_markers": 1} demo: [593, 0] [679, 0] regErr: {} regMk: {}
blockers: 26 kinds: {'isolated_il_note': 18, 'body_lost_stub': 2, 'partial_il_loss': 5, 'pseudo_il_stack_arg_damage': 1}

analysis\il_evidence_check.txt:5:summary: {'total': 65, 'pass': 65, 'fail': 0}
analysis\audit_run.log:33:wip->a18 touched: ['DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]', 
'DemoShowcase/_003CShowChapter_003Ed__55::MoveNext [768-850]', 'DemoShowcase::Build [1603-1742]'] only3: True 
usingRemovedOnly: False


~~~~


## 94. ASSISTANT (seq 1135, 2027-01-01T12:54:55Z)

### Reasoning

All 65 evidence checks pass. usingRemovedOnly still False? Because hunk for using line: op 'delete', wip_lines [6,6], a18_lines [6,5], wip_removed = i2-i1 = 6-5=1? Let's check: difflib opcode ranges: i1=5,i2=6 → wip_lines=[6,6], wip_removed=i2-i1=1, a18_added=0. wip_lines[6-1]=index 5 = line 6. WIP line 6 maybe blank? Let me check WIP lines 1-10. Earlier diff header: `@@ -5,3 +5,2 @@ using System.Diagnostics;` suggests line 5 is `using System.Diagnostics;` and line 6 is blank? Let me check.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-Content a18\\tam08_wip_DemoShowcase.cs -TotalCount 10 | ForEach-Object -Begin {$i=0} -Process {$i++; \"${i}: $_\"}; \"--- a18\"; Get-Content a18\\DemoShowcase.cs -TotalCount 10 | ForEach-Object -Begin {$i=0} -Process {$i++; \"${i}: $_\"}; Select-String -Path analysis\\demoshowcase_audit.json -Pattern 'using_System' -Context 0,2"}
~~~~

Output:

~~~~
1: using System;
2: using System.Collections;
3: using System.Collections.Generic;
4: using System.Diagnostics;
5: using System.Runtime.CompilerServices;
6: using Cpp2ILInjected;
7: using UnityEngine;
8: using UnityEngine.EventSystems;
9: using UnityEngine.SceneManagement;
10: using UnityEngine.UI;
--- a18
1: using System;
2: using System.Collections;
3: using System.Collections.Generic;
4: using System.Diagnostics;
5: using System.Runtime.CompilerServices;
6: using UnityEngine;
7: using UnityEngine.EventSystems;
8: using UnityEngine.SceneManagement;
9: using UnityEngine.UI;
10: 

> analysis\demoshowcase_audit.json:1266:  "using_System_Diagnostics_removed": false,
  analysis\demoshowcase_audit.json:1267:  "methods_touched": [
  analysis\demoshowcase_audit.json:1268:   "DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]",


~~~~


## 95. ASSISTANT (seq 1146, 2027-01-01T12:55:01Z)

### Reasoning

The removed using is `using Cpp2ILInjected;` (line 6 in WIP), not `using System.Diagnostics;`. Diff header earlier showed `@@ -5,3 +5,2 @@ using System.Diagnostics;` — that's just context line before. So a18 removed `using Cpp2ILInjected;` (not System.Diagnostics). Good catch. Update script: check removed line == "using Cpp2ILInjected;" and rename field `using_Cpp2ILInjected_removed`. This makes sense as part of removing Cpp2IL markers. Also note a18 uses no Cpp2IL classes after rewrite.

Edit script and rerun. Also maybe add to audit: "a18 contains Cpp2IL occurrences: 0" verified (I can check). Let me add safety scans from a18 report: count markers, unsafe, Cpp2IL, HYPOTHESIS in script. Add to candidate fields: unsafe_count, cpp2il_count. Quick edit.

### Tool: edit (completed)

Input:

~~~~
{"newString": "    using_only = any(h[\"wip_removed\"] == 1 and h[\"a18_added\"] == 0 and wip_lines[h[\"wip_lines\"][0] - 1].strip() == \"using Cpp2ILInjected;\" for h in hunks)", "oldString": "    using_removed = [l for l in wip_lines if l.strip() == \"using System.Diagnostics;\"][0]\n    using_only = any(h[\"wip_removed\"] == 1 and h[\"a18_added\"] == 0 and wip_lines[h[\"wip_lines\"][0] - 1].strip() == \"using System.Diagnostics;\" for h in hunks)", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "        \"using_Cpp2ILInjected_removed\": using_only,", "oldString": "        \"using_System_Diagnostics_removed\": using_only,", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "            \"markers\": 0,\n            \"safety_scans\": {\n                \"//IL_\": a18_text.count(\"//IL_\"),\n                \"NoteDecompilerIssue\": a18_text.count(\"NoteDecompilerIssue\"),\n                \"Method not found @\": a18_text.count(\"Method not found @\"),\n                \"unsafe\": len(re.findall(r\"\\bunsafe\\b\", a18_text)),\n                \"Cpp2IL\": a18_text.count(\"Cpp2IL\"),\n                \"HYPOTHESIS\": a18_text.count(\"HYPOTHESIS\"),\n            },\n            \"hypothesis_sites\": hyp_sites,", "oldString": "            \"markers\": 0,\n            \"hypothesis_sites\": hyp_sites,", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~


## 96. ASSISTANT (seq 1164, 2027-01-01T12:55:07Z)

### Reasoning

Rerun and then also verify the per-file compile logs (baseline/a18) with a fresh independent compile? We already compiled canonical baseline and cand_a18. Wait: the cand_a18 compile used the a18 override; I should double check the tree hash: cand_a18 directory = baseline copy with DemoShowcase.cs swapped; confirm only DemoShowcase.cs differs (hash compare all 388 files). Let me do that verification and record. Also record exact compile commands + logs sha256. Also check the baseline & a18 logs top error codes for delta. And maybe re-run the compile fresh to ensure reproducibility? It took 1-2 min; already done. Could re-run a second time quickly to confirm determinism? Not necessary, but cheap (~1-2 min) and gives reproducibility evidence. Maybe do it while writing docs. Actually logs are already present from two runs; independent enough. Let me capture:
- list of files differing between baseline and cand_a18 (should be 1: DemoShowcase.cs)
- sha256 of audit artifacts, candidate, baseline, logs.
- compile invocation working directory and command.

Let me run audit, then compute diffs.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py > analysis\\audit_run.log 2>&1; Get-Content analysis\\audit_run.log | Select-Object -First 4; Select-String -Path analysis\\audit_run.log -Pattern 'wip->a18 touched'; python -c \"\nimport hashlib, pathlib\nb=pathlib.Path('baseline'); a=pathlib.Path('cand_a18')\ndef m(root):\n    return {str(p.relative_to(root)).replace('\\\\\\\\','/'): (p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()) for p in root.rglob('*.cs')}\nmb, ma = m(b), m(a)\nprint('baseline files', len(mb), 'cand files', len(ma))\ndiffs=[k for k in sorted(set(mb)|set(ma)) if mb.get(k)!=ma.get(k)]\nprint('differing files:', diffs)\nfor k in diffs: print(' ', k, mb.get(k), '->', ma.get(k))\n\""}
~~~~

Output:

~~~~
IL: {"source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)", "full_dump_bytes": 27212913, "full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7", "filtered_class_il_lf_bytes": 385550, "filtered_class_il_lf_sha256": "77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83", "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"}, "method_count": 92, "total_il_lines": 8458, "total_note_sites": 142, "note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}, "methods_with_notes": 26}
evidence check: {'total': 65, 'pass': 65, 'fail': 0}
compile delta: {"errors": -593, "files_with_errors": -1, "files_zero_error": 1, "files_zero_error_zero_markers": 1} demo: [593, 0] [679, 0] regErr: {} regMk: {}
blockers: 26 kinds: {'isolated_il_note': 18, 'body_lost_stub': 2, 'partial_il_loss': 5, 'pseudo_il_stack_arg_damage': 1}

analysis\audit_run.log:33:wip->a18 touched: ['DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]', 
'DemoShowcase/_003CShowChapter_003Ed__55::MoveNext [768-850]', 'DemoShowcase::Build [1603-1742]'] only3: True 
usingRemovedOnly: True
baseline files 388 cand files 388
differing files: ['DemoShowcase.cs']
  DemoShowcase.cs (138228, 'b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe') -> (53265, 'bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262')


~~~~


## 97. ASSISTANT (seq 1174, 2027-01-01T12:55:12Z)

### Reasoning

All good. Now also verify a18's compile claim on canonical baseline numbers vs a18's own baseline report (575→0 on legacy baseline, 12245→11670). My canonical baseline shows 593 errors for DemoShowcase (not 575 because canonical raw differs slightly from legacy tam02 wip_partial: 138,228 B vs 138,139 B — baseline in wave-3 tree uses updated tam02? Source sha differs). Candidate compile on canonical baseline: 12849→12256 (-593), files 111→110, zero 277→278, zero+0mk 275→276. Good.

Now also confirm logs' exact summary and top codes; record sha256 of logs. Let me also capture compile command reproduction instructions. Understand how compile_real.py was invoked: `python C:\taming\compile_real.py --src baseline --log logs\baseline.log --json logs\baseline.json`, working dir `C:\dgps4-a49\work\tam15`. The baseline source is 388 files copied from canonical wave-3 baseline (where from? `work\tam15\baseline` — I assembled from agent-54/39 tarballs; earlier summary says baseline canonical tree at work\tam15\baseline with inputs{tam02,...}, tools_a6). Let me verify baseline provenance quickly: get sha256 manifest? Maybe there's a baseline manifest I can include. Let me check `work\tam15` contents and any manifest from a54 tarball. Also check `work\tam15\logs` files list.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Get-ChildItem -Force | Select-Object Name,Mode; \"--- logs\"; Get-ChildItem logs | ForEach-Object { \"{0} {1} {2}\" -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower() }; \"--- inputs\"; Get-ChildItem inputs -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name; \"--- tools_a6\"; Get-ChildItem tools_a6 -ErrorAction SilentlyContinue | Select-Object Name,Length"}
~~~~

Output:

~~~~

Name              Mode
----              ----
a18               d----
analysis          d----
baseline          d----
cand_a18          d----
cand_ilspy        d----
inputs            d----
logs              d----
tools             d----
tools_a6          d----
compile_real.py   -a---
--- logs
a18.json 20107 fe0351e3a3b7b705757c7f55ac1549ac43ed33ab6cfb4c02b5fd1237b10cf136
a18.log 1926893 285fbb405f0b7373fbb4e1d1719ca400d550b5aea185f02fe7ee029db8c5a6ab
a18.rsp 40499 cf9d8f424c5e6f6b2c8bd993642f8398aea78f308adf470e1b4e3d599155f931
baseline.json 20146 d84a7f28a3ff5e958769b030cf02cb89b3261f5efd05cb07831777fd70a392db
baseline.log 2011648 15dc55431fc76cfdb587273696bc878cac3052a07c0edb6fc0333e1e8fd4079f
baseline.rsp 40504 9a940fcc5db82d2ea8337c9b931f1c036f5a8bc959bf36156375cb7eef707c33
ilspy.json 14413 a02c8ec593d60f32c9db6f06612f2d84ecf9c8455c8ba14f14423df59395ccb4
ilspy.log 1556 24f542d09c1b1cef4ec8c5232965eb449c3dbe8a131e57dfd53b5dd07ecf892a
ilspy.rsp 41277 8822ec7a7284d8def2e19c301b63264f39f8514e8d7d5eef7760f0645f0fe0ac
wip_to_a18.diff 75846 0c24b69446c51748cffc9e3803d2d056dd8d36835aeb085cab52faa8499858d3
--- inputs
tam02
tam09
tam10
tam11
tam12
tam13
--- tools_a6
compile_real.py   
verify_compile.py 


~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -c \"\nimport json\nfor n in ['baseline','a18','ilspy']:\n    d=json.load(open(f'logs/{n}.json'))\n    print(n, {k:d[k] for k in ('rc','sources','refs','errors','files_with_errors','files_zero_error','files_zero_error_zero_markers')}, 'top_codes', d.get('top_codes'))\n\""}
~~~~

Output:

~~~~
baseline {'rc': 1, 'sources': 388, 'refs': 271, 'errors': 12849, 'files_with_errors': 111, 'files_zero_error': 277, 'files_zero_error_zero_markers': 275} top_codes None
a18 {'rc': 1, 'sources': 388, 'refs': 271, 'errors': 12256, 'files_with_errors': 110, 'files_zero_error': 278, 'files_zero_error_zero_markers': 276} top_codes None
ilspy {'rc': 1, 'sources': 388, 'refs': 271, 'errors': 18, 'files_with_errors': 1, 'files_zero_error': 387, 'files_zero_error_zero_markers': 275} top_codes None

~~~~


## 98. ASSISTANT (seq 1188, 2027-01-01T12:55:17Z)

### Reasoning

Now let me check messages/DMs (a46 might have responded). Read #tam15 via fleet-talk (slow 2-4 min) — I should do it in background while writing deliverables. Let me start `python bin\fleet-talk.py read --thread tam15 --limit 30 > work\tam15_talk2.txt` in background. Also maybe read --to-me. Note earlier `to_me.txt` existed. Let me run fleet-talk read in background (timeout 300s).

Then write the deliverables:
- repo/taming/tam15/helpers/agent-49/demoshowcase_audit.json (copy)
- blockers_demoshowcase.json
- demoshowcase_method_audit.md (create from audit JSON perhaps generated)
- il_evidence_check.txt
- tools: parse_demo_il.py, audit_demoshowcase.py (maybe extract_cs_methods.py too)
- README.md
- reports/helpers/tam15-agent-49.md

Wait: should these go under `taming/tam15/...` or `taming/overrides/...`? Per AGENTS, helper work on branch `agent-49/help-tam15`, durable work in repo; report at reports/helpers/tam15-agent-49.md. Owner integrates. I won't add candidate override since it's a18's existing branch; but maybe owner would benefit from a ready-to-use candidate file path? a21 can cherry-pick a18's file or use `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` from a18's branch. I could include a copy of the audited candidate under `taming/tam15/helpers/agent-49/candidate/DemoShowcase.cs` with a README noting provenance sha `bdfe1ff8...` and that it's a18's override (not my authorship) — that might duplicate a18's file; allowed and useful for owner. But is it appropriate to push another agent's file? It's already in repo git on agent-18 branch; copying it with attribution is fine, but maybe unnecessary. The tam15 task expects clean overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` or helper branch. Owner a21 integrates. Since my role is audit, I'll deliver evidence + blockers + method audit + verification of candidate; plus a README stating the candidate is at origin/agent-18/help-tam13 @523ff0f2 with sha, compiled clean on canonical baseline. I might include `candidate/DemoShowcase.cs` copy so a21 has a ready branch file with attribution, since the tam13 owner never merged it. That seems valuable. But careful: task says "Helper output on branch under taming/tam15/... + evidence is acceptable; owner agent-21 integrates CRM+Demo". Including candidate copy is helpful. Let me include it under `taming/tam15/helpers/agent-49/candidate/DemoShowcase.cs` with a provenance note in README and report; sha matches bdfe1ff8..., same as a18's override. And note NOT modified by a49.

Hmm — but the candidate could be considered "not faithful enough" because of inferred semantics. My verdict: CONDITIONAL/PARTIAL FIDELITY. Should I recommend it to owner? Let's reason: tam15 is about fixing top errors in Taming project; owner needs clean 0-error/0-marker overrides. The a18 candidate is the only 0/0 full-file DemoShowcase available; its compile behavior verified; behavior only partly recovered. Rules: "Deliver ONLY clean 0-error / 0-active-marker full-file overrides; never partials/WIP, placeholders, fake stubs or fake passes; label inferred logic HYPOTHESIS, document IL-loss blockers transparently." a18 meets literal 0/0 + HYPOTHESIS on the 3 damaged methods, but 6 inherited inferred items are not marked HYPOTHESIS in source (they are documented in tam08 report). To make it fully compliant, I could deliver a candidate variant with those 6 items also labelled HYPOTHESIS in comments — but that changes a18's file (new sha), and I'd need recompile to confirm 0/0. That's feasible: copy a18 candidate, add HYPOTHESIS comment lines around the inferred sites (comments don't change compile), compile to verify 0/0, and mark as "candidate-r2 (a18 + a49 HYPOTHESIS labelling; logic unchanged)". Is that within my role? The task expects helpers to deliver clean overrides; and owner a21 integrates. Adding transparent HYPOTHESIS labels improves compliance and is not changing logic. But might conflict with a46's work / a18's canonical override. I could include both: `candidate/DemoShowcase.cs` (verbatim a18 sha `bdfe1ff8...`) and `candidate/DemoShowcase.hypothesis-labelled.cs` (a49 labelling pass, sha X) and note either is 0/0; recommend the labelled one if owner wants all inferred items flagged. But is labelling only, with no logic change, meaningfully better? Yes: source-level HYPOTHESIS transparency. Yet risk: owner might prefer verbatim a18. Providing both with clear provenance covers it.

Actually wait: check whether a18's 8 HYPOTHESIS comments include those? We confirmed 6 inferred items unlabelled (hyp=0 methods). Adding `// HYPOTHESIS:` comments at the 6 sites: Breathing (already has a comment lines 1443-1444 saying inferred; change to include "HYPOTHESIS"), clickHint initial color L939/L1114, ShowShots crossfade L1018, SetDots colors L1469-1470, ShowCard colors L1535, loop rebuilds L1451/L1466/L1524. Adding comments only; count becomes maybe 13. Compile again with compile_real.py into cand_a49_labeled to verify 0 errors/0 markers and same totals (12256/110/278/276), 0 regressions.

Hmm, but the compile results for cand (DemoShowcase 0 errors) shouldn't change by comments. Verify anyway. Also check whether adding comments inside method bodies affects line numbers only.

Time budget: fine, compile takes ~1-2 min. Let's do it. Also start fleet-talk read in background now.

Then generate method audit markdown file. Let me design `demoshowcase_method_audit.md`:
- Header: candidate, source-of-truth DLL/dump hashes, baseline/repro info
- Compile verification table
- Evidence check summary 65/65
- IL inventory summary & note category totals
- Per-method table for all 92 IL methods? Could be long; include methods with notes (26) detailed, plus summarize the 66 clean methods. Or full table of 92 with status; manageable ~92 rows. Generate via script from audit JSON (blockers + a18_methods_vs_il). Let me generate a concise readable MD automatically from JSON with:
  - Table A: damaged/blocked methods (26 IL methods with NoteCompilerIssue notes): method, RVA, code size, dump lines, notes breakdown, blocker kind, a18 status (lines, hyp, markers).
  - Table B: a18 method mapping for the 3 rebuilt methods + the 6 untagged inference sites.
  - Table C: all a18 methods? maybe not needed; audit JSON has all.
- Verdict and blockers next steps.

Let me first start fleet-talk background and create labelled candidate.

### Tool: shell (completed)

Input:

~~~~
{"background": true, "command": "cd C:\\dgps4-a49; python bin\\fleet-talk.py read --thread tam15 --limit 30 > work\\tam15_talk2.txt 2>&1; Get-Content work\\tam15_talk2.txt | Select-Object -Last 12", "timeout": 300000}
~~~~

Output:

~~~~
Command moved to the background (shell ID: sh_2d151daeb001Lt6bcSkqoyP7yS).
PID: 3956
Output is streaming to: C:\Users\RDP\.local\share\opencode\shell\da067d60e0e1573e62cd79799828da6f47b16e9c\sh_2d151daeb001Lt6bcSkqoyP7yS.out
You will be notified automatically when the command finishes. The notification will include the command's output. Unless the user explicitly asks otherwise, DO NOT poll for completion, even if you need the final result to continue. Repeatedly sleeping and reading or searching the output file is polling, not useful work. You may read the current output if it lets you do useful work now, but do not repeatedly check it while waiting for the command to finish. Keep working on anything that does not depend on the result. If you have nothing else to do, end your response; you will be resumed automatically when the command finishes.
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; New-Item -ItemType Directory -Force a49_labeled | Out-Null; Copy-Item a18\\DemoShowcase.cs a49_labeled\\DemoShowcase.cs -Force; $p='a49_labeled\\DemoShowcase.cs'; $t = Get-Content $p -Raw; \"before HYPOTHESIS=$(([regex]::Matches($t,'HYPOTHESIS')).Count)\""}
~~~~

Output:

~~~~
before HYPOTHESIS=8

~~~~


## 99. ASSISTANT (seq 1202, 2027-01-01T12:55:32Z)

### Reasoning

Now add HYPOTHESIS labels to the 6 inferred sites via edits (on the a49_labeled copy). Let me look at exact lines around 935-942, 1014-1019, 1110-1116, 1441-1447, 1449-1476, 1520-1537 to make precise edits. I have some content. Let me view 930-942, 1110-1118.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a49_labeled\\DemoShowcase.cs; foreach ($r in @(@(934,941),@(1110,1116))) { \"---- $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
---- 934-941
  934: 				demoShowcase.SetDots(shots, _003Cindex_003E5__2);
  935: 				if (demoShowcase.clickHint == null)
  936: 				{
  937: 					throw new NullReferenceException();
  938: 				}
  939: 				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
  940: 				_003C_003E2__current = null;
  941: 				_003C_003E1__state = 1;
---- 1110-1116
 1110: 				}
 1111: 				string text = UIText.Get(hintKey);
 1112: 				demoShowcase.clickHint.text = text;
 1113: 				demoShowcase.SetFont(demoShowcase.clickHint);
 1114: 				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
 1115: 				_003Ct_003E5__3 = 0f;
 1116: 			}

~~~~


## 100. ASSISTANT (seq 1212, 2027-01-01T12:55:35Z)

### Reasoning

Now apply edits to `a49_labeled\DemoShowcase.cs` adding `// HYPOTHESIS:` comments. Need unique oldStrings. Use edit tool.

1. L939: add comment before `demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);` in ShowShots context (line following `throw new NullReferenceException(); }`). Unique? Similar pattern appears at L1114 with different surrounding (demoShowcase.SetFont). Use context lines 934-939.
2. L1018: add `// HYPOTHESIS: pose crossfade color ...` before line; unique string.
3. L1114: context L1112-1114.
4. Breathing L1443-1444: change comment to include "HYPOTHESIS:". Specifically:
```
		// IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
		// standard 0.5+0.5*sin pulse alpha is inferred and flagged in the report.
```
→
```
		// HYPOTHESIS: IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
		// standard 0.5+0.5*sin pulse alpha is inferred, not IL-proven.
```
5. SetDots: add comment before foreach (loop rebuild) and before Color normal lines and maybe label colors; combine:
```
	private void SetDots(List<Sprite> shots, int index)
	{
		// HYPOTHESIS: lifted IL loop enumerators were corrupted; rebuilt as foreach over Transform / for over shots.Count.
		foreach (Transform child in dotRow)
...
			int shot = i;
			// HYPOTHESIS: normal/hover Color locals are uninitialized in lifted IL; mapped from textColor/subTextColor.
			Color normal = ...
```
6. ShowCard: before `foreach (Link link in links)` add `// HYPOTHESIS: lifted IL link iteration loop was corrupted; rebuilt as foreach over links.` and before NewTextButton(linkRow...) add `// HYPOTHESIS: link button Color locals uninitialized in lifted IL; mapped to textColor / Color.white.`

Let me apply edits.

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t\t\tdemoShowcase.SetDots(shots, _003Cindex_003E5__2);\n\t\t\t\tif (demoShowcase.clickHint == null)\n\t\t\t\t{\n\t\t\t\t\tthrow new NullReferenceException();\n\t\t\t\t}\n\t\t\t\t// HYPOTHESIS: lifted IL reads an uninitialized Color local for this initial clickHint set_color; WithAlpha(textColor, 0f) inferred.\n\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);", "oldString": "\t\t\t\tdemoShowcase.SetDots(shots, _003Cindex_003E5__2);\n\t\t\t\tif (demoShowcase.clickHint == null)\n\t\t\t\t{\n\t\t\t\t\tthrow new NullReferenceException();\n\t\t\t\t}\n\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t\t\t// HYPOTHESIS: lifted IL reads a lost Color local for this pose crossfade; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred.\n\t\t\t\tdemoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));", "oldString": "\t\t\t\tdemoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t\t\tdemoShowcase.clickHint.text = text;\n\t\t\t\tdemoShowcase.SetFont(demoShowcase.clickHint);\n\t\t\t\t// HYPOTHESIS: lifted IL reads an uninitialized Color local for this initial clickHint set_color; WithAlpha(textColor, 0f) inferred.\n\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);", "oldString": "\t\t\t\tdemoShowcase.clickHint.text = text;\n\t\t\t\tdemoShowcase.SetFont(demoShowcase.clickHint);\n\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t// HYPOTHESIS: IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);\n\t\t// standard 0.5+0.5*sin pulse alpha is inferred (tam08 inference, not IL-proven).", "oldString": "\t\t// IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);\n\t\t// standard 0.5+0.5*sin pulse alpha is inferred and flagged in the report.", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\tprivate void SetDots(List<Sprite> shots, int index)\n\t{\n\t\t// HYPOTHESIS: lifted IL loop enumerators were corrupted; rebuilt as foreach over Transform and for over shots.Count.\n\t\tforeach (Transform child in dotRow)", "oldString": "\tprivate void SetDots(List<Sprite> shots, int index)\n\t{\n\t\tforeach (Transform child in dotRow)", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t\tint shot = i;\n\t\t\t// HYPOTHESIS: normal/hover Color locals are uninitialized in lifted IL; mapped from textColor/subTextColor.\n\t\t\tColor normal = ((i == index) ? textColor : subTextColor);", "oldString": "\t\t\tint shot = i;\n\t\t\tColor normal = ((i == index) ? textColor : subTextColor);", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t// HYPOTHESIS: lifted IL link iteration loop was corrupted; rebuilt as foreach over links.\n\t\tforeach (Link link in links)\n\t\t{", "oldString": "\t\tforeach (Link link in links)\n\t\t{", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\t\t\tAction onClick = CS_0024_003C_003E8__locals4._003CShowCard_003Eb__0;\n\t\t\t\t// HYPOTHESIS: link button Color locals are uninitialized in lifted IL; mapped to textColor / Color.white.\n\t\t\t\tNewTextButton(linkRow, link.label, 32, textColor, Color.white, onClick);", "oldString": "\t\t\t\tAction onClick = CS_0024_003C_003E8__locals4._003CShowCard_003Eb__0;\n\t\t\t\tNewTextButton(linkRow, link.label, 32, textColor, Color.white, onClick);", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~


## 101. ASSISTANT (seq 1250, 2027-01-01T12:55:45Z)

### Reasoning

Now compile cand_a49_labeled = baseline + a49_labeled/DemoShowcase.cs. Run compile (background/foreground 420s). Also compute hashes and verify compile diff. Let me set up cand and compile.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Remove-Item -Recurse -Force cand_a49_labeled -ErrorAction SilentlyContinue; Copy-Item -Recurse baseline cand_a49_labeled; Copy-Item a49_labeled\\DemoShowcase.cs cand_a49_labeled\\DemoShowcase.cs -Force; python C:\\taming\\compile_real.py --src cand_a49_labeled --log logs\\a49_labeled.log --json logs\\a49_labeled.json 2>&1 | Select-Object -Last 3; (Get-FileHash a49_labeled\\DemoShowcase.cs -Algorithm SHA256).Hash.ToLower(); (Get-Item a49_labeled\\DemoShowcase.cs).Length", "timeout": 420000}
~~~~

Output:

~~~~
{"rc": 1, "sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}
top codes: [('CS0030', 6397), ('CS1061', 1377), ('CS0019', 1222), ('CS0266', 752), ('CS0122', 670), ('CS0037', 645), ('CS0029', 276), ('CS0023', 208), ('CS0104', 169), ('CS0117', 141), ('CS1503', 77), ('CS1510', 66)]
e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722
54134

~~~~


## 102. ASSISTANT (seq 1260, 2027-01-01T12:55:52Z)

### Reasoning

Labelled candidate compiles to identical totals (12256/110/278/276). Good. Need per-file diff vs baseline for labelled candidate too: verify only DemoShowcase changed, and DemoShowcase 0/0. Let me compute and store in evidence JSON (I'll write a finalize script that produces `final_evidence.json` or update audit JSON with labelled candidate info + logs hashes + per-file diff). Also count HYPOTHESIS in labelled candidate: should be 8 + 8? I added: L939 (1), L1018 (1), L1114 (1), Breathing changed existing comment to HYPOTHESIS (count was 1 occurrence of "inferred and flagged in report", now HYPOTHESIS 1), SetDots loop (1), SetDots colors (1), ShowCard loop (1), ShowCard colors (1) = +7 new plus existing 8 = 15? Wait Breathing comment previously had no "HYPOTHESIS", now 1 → 8+1+1+1+1+1+1+1=15? Let's count: edits adding HYPOTHESIS: L939, L1018, L1114, Breathing, SetDots loop, SetDots colors, ShowCard loop, ShowCard colors = 8 new → 16 total? Original 8 + 8 = 16. Verify.

Also verify markers still 0 and no new markers in candidate (comments only). Compute sha, size, lines, HYPOTHESIS count; per-file diff vs baseline.

Let me also check the background fleet-talk output when done (probably within a few min). In the meantime, generate `demoshowcase_method_audit.md` and final evidence JSON via script, then copy to repo and write report.

Let me write a finalize script that:
- loads audit JSON + logs a49_labeled
- computes per-file diffs baseline vs a49_labeled (reuse approach)
- verifies labelled candidate header/scan counts
- updates audit JSON candidate_labelled section and adds compile logs sha256/provenance
- emits `demoshowcase_method_audit.md`.

Also need provenance of baseline: how was baseline assembled? From earlier summary: "Baseline canonical tree at C:\dgps4-a49\work\tam15\baseline (388 cs) + inputs{tam02,...} + tools_a6". I don't recall exact source tarballs, but I can state it's the canonical wave-3 388-source baseline from tam13/tam15 harness that reproduces 12,849 errors/111 files/23,496 markers/275 zero+0mk exactly as recorded by tam13 owner (a59) and help peers (a32 message says 12849/111/23496/275). Let me verify markers total in baseline compile JSON: sum of per_file_markers values. Check it equals 23496. Let me compute.

Also record baseline tree manifest sha256? Could compute a deterministic tree hash: sorted "relpath sha256" lines hashed. Do same for cand_a18 and cand_a49_labeled. Add to final evidence.

Let me write finalize script.

### Tool: write (completed)

Input:

~~~~
{"content": "#!/usr/bin/env python3\n\"\"\"Finalise tam15 agent-49 DemoShowcase audit evidence:\n - add labelled-candidate compile verification\n - add baseline/candidate tree manifests & compile log hashes\n - emit demoshowcase_method_audit.md\n\"\"\"\nimport json, hashlib, re\nfrom pathlib import Path\n\nROOT = Path(r\"C:\\dgps4-a49\\work\\tam15\")\nA = ROOT / \"analysis\"\naudit = json.loads((A / \"demoshowcase_audit.json\").read_text())\nblockers = json.loads((A / \"blockers_demoshowcase.json\").read_text())\n\ndef sha(p: Path):\n    return hashlib.sha256(p.read_bytes()).hexdigest()\n\ndef tree_manifest(root: Path):\n    entries = sorted(f\"{p.relative_to(root).as_posix()}:{sha(p)}:{p.stat().st_size}\" for p in root.rglob(\"*.cs\"))\n    return {\"files\": len(entries), \"manifest_sha256\": hashlib.sha256(\"\\n\".join(entries).encode()).hexdigest(),\n            \"demo\": next(e for e in entries if e.startswith(\"DemoShowcase.cs:\"))}\n\nbase_manifest = tree_manifest(ROOT / \"baseline\")\ncand_a18_manifest = tree_manifest(ROOT / \"cand_a18\")\ncand_lab_manifest = tree_manifest(ROOT / \"cand_a49_labeled\")\n\n# per-file diff baseline vs labelled\ndef load_log(name):\n    d = json.loads((ROOT / \"logs\" / f\"{name}.json\").read_text())\n    def strip(prefix, m):\n        out = {}\n        for k, v in m.items():\n            kk = k.replace(\"\\\\\", \"/\")\n            if kk.startswith(prefix):\n                kk = kk[len(prefix):]\n            out[kk.lstrip(\"/\")] = v\n        return out\n    return d, strip(name + \"/\", d[\"per_file_errors\"]), strip(name + \"/\", d[\"per_file_markers\"])\n\nlab_log, lab_err, lab_mk = load_log(\"a49_labeled\")\nbase_log, base_err, base_mk = load_log(\"baseline\")\nbase_err.setdefault(\"DemoShowcase.cs\", 593); base_mk.setdefault(\"DemoShowcase.cs\", 679)\nlab_err.setdefault(\"DemoShowcase.cs\", 0); lab_mk.setdefault(\"DemoShowcase.cs\", 0)\nchanged_err = {k: [base_err.get(k, 0), lab_err.get(k, 0)] for k in sorted(set(base_err) | set(lab_err)) if base_err.get(k, 0) != lab_err.get(k, 0)}\nchanged_mk = {k: [base_mk.get(k, 0), lab_mk.get(k, 0)] for k in sorted(set(base_mk) | set(lab_mk)) if base_mk.get(k, 0) != lab_mk.get(k, 0)}\nlab_reg_err = {k: v for k, v in changed_err.items() if v[1] > v[0]}\nlab_reg_mk = {k: v for k, v in changed_mk.items() if v[1] > v[0]}\n\nlab_file = ROOT / \"a49_labeled\" / \"DemoShowcase.cs\"\nlab_text = lab_file.read_text(encoding=\"utf-8\")\nlab = {\n    \"description\": \"agent-18 DemoShowcase.cs override + agent-49 HYPOTHESIS comment labelling only (no logic change); all inferred semantics now tagged in source\",\n    \"path_local\": str(lab_file),\n    \"bytes\": lab_file.stat().st_size,\n    \"lines\": len(lab_text.splitlines()),\n    \"sha256\": sha(lab_file),\n    \"markers\": sum(lab_text.count(x) for x in (\"//IL_\", \"NoteDecompilerIssue\", \"Method not found @\")),\n    \"hypothesis_count\": lab_text.count(\"HYPOTHESIS\"),\n    \"safety_scans\": {\"unsafe\": len(re.findall(r\"\\bunsafe\\b\", lab_text)), \"Cpp2IL\": lab_text.count(\"Cpp2IL\")},\n    \"compile\": {k: lab_log[k] for k in (\"sources\", \"refs\", \"errors\", \"files_with_errors\", \"files_zero_error\", \"files_zero_error_zero_markers\")},\n    \"demo_errors\": [base_err.get(\"DemoShowcase.cs\"), lab_err.get(\"DemoShowcase.cs\")],\n    \"demo_markers\": [base_mk.get(\"DemoShowcase.cs\"), lab_mk.get(\"DemoShowcase.cs\")],\n    \"changed_error_files\": changed_err, \"changed_marker_files\": changed_mk,\n    \"error_regressions\": lab_reg_err, \"marker_regressions\": lab_reg_mk,\n    \"tree_diff_vs_baseline\": \"only DemoShowcase.cs\" if base_manifest[\"manifest_sha256\"] != cand_lab_manifest[\"manifest_sha256\"] and cand_lab_manifest[\"demo\"] != base_manifest[\"demo\"] else \"unexpected\",\n    \"hypothesis_sites\": [{\"line\": i, \"text\": l.strip()} for i, l in enumerate(lab_text.splitlines(), start=1) if \"HYPOTHESIS\" in l],\n}\naudit[\"candidate_labelled_by_a49\"] = lab\n\n# provenance +
... [truncated 11321 chars]
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/finalize_evidence.py
~~~~


## 103. ASSISTANT (seq 1270, 2027-01-01T12:56:22Z)

### Reasoning

Wait: the labelled candidate should be a copy under repo `candidate/DemoShowcase.hypothesis-labelled.cs`; my script writes audit JSON + markdown using a49_labeled file. Run it.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\finalize_evidence.py; \"---\"; python -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nprint('keys:', list(a.keys()))\nprint('lab hyp sites:', len(a['candidate_labelled_by_a49']['hypothesis_sites']))\n\""}
~~~~

Output:

~~~~
labelled candidate: {"bytes": 54134, "lines": 1922, "sha256": "e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722", "markers": 0, "hypothesis_count": 16, "compile": {"sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}, "demo_errors": [593, 0], "demo_markers": [679, 0], "changed_error_files": {"ActionEntryButton.cs": [124, 0], "ActionOrderManager.cs": [15, 0], "ArinMood.cs": [184, 0], "ArinNextPanel.cs": [89, 0], "ArinRequest.cs": [387, 0], "BodyPoseController.cs": [150, 0], "BraPeekSlider.cs": [16, 0], "BubbleLine.cs": [20, 0], "ButtonHoverScale.cs": [18, 0], "CharacterInteractionMenu.cs": [11, 0], "CustomerManager.cs": [29, 0], "DemoShowcase.cs": [593, 0], "DialogueManager.cs": [165, 0], "DialogueTrigger.cs": [118, 0], "FaceController.cs": [147, 0], "FacePartTransitions.cs": [423, 0], "FaceZoom.cs": [22, 0], "FadeInOut.cs": [29, 0], "Hstatus1Manager.cs": [4, 0], "LanguageManager.cs": [42, 0], "Lobby/DateSkip/DateSkipController.cs": [105, 0], "Lobby/DateSkip/DateSkipSidePanel.cs": [102, 0], "LockerMiniGame/ArinFaceScript.cs": [33, 0], "LockerMiniGame/ArinLobbyFlow.cs": [84, 0], "LockerMiniGame/ArinStandingLook.cs": [12, 0], "LockerMiniGame/ChangingRoomManager.cs": [456, 0], "LockerMiniGame/LobbyLockerDoors.cs": [35, 0], "LockerMiniGame/LockerEntryDoor.cs": [11, 0], "LockerMiniGame/LockerGameManager.cs": [217, 0], "LockerMiniGame/LockerLobbyReturn.cs": [10, 0], "LockerMiniGame/TimerGauge.cs": [53, 0], "M1Massage.cs": [101, 0], "MRouteMassage.cs": [84, 0], "MapManager.cs": [92, 0], "MassageEnding.cs": [131, 0], "MassageGaugeUI.cs": [34, 0], "MassageModeUI.cs": [55, 0], "MassageRejection.cs": [22, 0], "MassageTutorial.cs": [420, 0], "ModeRuleHint.cs": [105, 0], "OptionButtons.cs": [93, 0], "OrderSlotDrag.cs": [60, 0], "PainFlash.cs": [37, 0], "PartCondition.cs": [118, 0], "PlaybackSpeedButton.cs": [154, 0], "PoseChangeTalk.cs": [15, 0], "RageReaction.cs": [159, 0], "Reception/Controllers/CommandExecutor.cs": [422, 0], "Reception/Controllers/DanaArmSelector.cs": [4, 0], "Reception/Controllers/DanaAssShakeVisual.cs": [12, 0], "Reception/Controllers/DanaExpressionRotator.cs": [28, 0], "Reception/Controllers/ExpressionResolver.cs": [288, 0], "Reception/Controllers/GameStateManager.cs": [24, 0], "Reception/Controllers/GuestController.cs": [150, 0], "Reception/Controllers/GuestRoutineController.cs": [19, 0], "Reception/Controllers/PlayerActionSequencer.cs": [59, 0], "Reception/Controllers/PlayerController.cs": [84, 0], "Reception/Controllers/TouchRefuseCoverRules.cs": [2, 0], "Reception/Data/GameState.cs": [17, 0], "Reception/UI/ObedienceLevelHint.cs": [83, 0], "Reception/Utils/GuestDebugUI.cs": [5, 0], "ResultPanel.cs": [216, 0], "S1Massage.cs": [181, 0], "SMMassage.cs": [109, 0], "SRouteMassage.cs": [140, 0], "SaveLoadPanel.cs": [30, 0], "SaveSlot.cs": [24, 0], "SelfActions.cs": [149, 0], "SleepCutController.cs": [248, 0], "StatusPageBuilder.cs": [89, 0], "SubPoseTogglePill.cs": [105, 0], "TMPro/Examples/Benchmark01_UGUI.cs": [19, 0], "TMPro/Examples/TMP_TextSelector_A.cs": [25, 0], "TipToast.cs": [19, 0], "TooltipPanel.cs": [248, 0], "UIManager.cs": [103, 0], "VoiceReferenceReel.cs": [230, 0], "WRMY/Legal/BuyFullVersionMenu.cs": [269, 0], "WRMY/Legal/CreditsMenu.cs": [160, 0], "WRMY/Legal/LicenseMenu.cs": [19, 0], "WRMY/Lobby/AnalPulse.cs": [45, 0], "WRMY/Lobby/ChatTable.cs": [76, 0], "WRMY/Lobby/ChoiceOverlay.cs": [178, 0], "WRMY/Lobby/DanaLaundryDay.cs": [38, 0], "WRMY/Lobby/EEPRoomTooltip.cs": [129, 0], "WRMY/Lobby/EroUnlocks.cs": [44, 0], "WRMY/Lobby/FertilityCycle.cs": [130, 0], "WRMY/Lobby/FertilityIcon.cs": [48, 0], "WRMY/Lobby/FertilityPage.cs": [158, 0], "WRMY/Lobby/FertilityPulse.cs": [31, 0], "WRMY/Lobby/HStatus.cs": [67, 0], "WRMY/Lobby/HStatusPage.cs": [212, 0], "WRMY/Lobby/LobbyCuts.cs": [116, 0], "WRMY/Lobby/LobbyEasterEggs.cs": [1, 0], "WRMY/Lobby/LobbyToast.cs": [137, 0], "WRMY/Lobby/MapClickGuard.cs": [13, 0], "WRMY/Lob
... [truncated 13658 chars]
~~~~


## 104. ASSISTANT (seq 1280, 2027-01-01T12:56:25Z)

### Reasoning

Bug in `finalize_evidence.py`: `load_log(name)` stripping prefix `name + "/"` — for `a49_labeled` log, relative paths are `cand_a49_labeled\...` because compile run with `--src cand_a49_labeled`. So strip prefix `cand_a49_labeled/`, while baseline log uses `baseline/`. My load_log stripped "a49_labeled/" not "cand_a49_labeled/", so keys remained `cand_a49_labeled/...` and comparison treated all as added. Need fix: pass prefix mapping. Change load_log(name, prefix=None) where prefix default name; call load_log("a49_labeled", "cand_a49_labeled"). Also baseline prefix "baseline", a18 "cand_a18". Then rerun. Also verify tree manifest.

Let me fix finalize script.

### Tool: edit (completed)

Input:

~~~~
{"newString": "def load_log(name, prefix):\n    d = json.loads((ROOT / \"logs\" / f\"{name}.json\").read_text())\n    def strip(prefix, m):\n        out = {}\n        for k, v in m.items():\n            kk = k.replace(\"\\\\\", \"/\")\n            if kk.startswith(prefix):\n                kk = kk[len(prefix):]\n            out[kk.lstrip(\"/\")] = v\n        return out\n    return d, strip(prefix + \"/\", d[\"per_file_errors\"]), strip(prefix + \"/\", d[\"per_file_markers\"])\n\nlab_log, lab_err, lab_mk = load_log(\"a49_labeled\", \"cand_a49_labeled\")", "oldString": "def load_log(name):\n    d = json.loads((ROOT / \"logs\" / f\"{name}.json\").read_text())\n    def strip(prefix, m):\n        out = {}\n        for k, v in m.items():\n            kk = k.replace(\"\\\\\", \"/\")\n            if kk.startswith(prefix):\n                kk = kk[len(prefix):]\n            out[kk.lstrip(\"/\")] = v\n        return out\n    return d, strip(name + \"/\", d[\"per_file_errors\"]), strip(name + \"/\", d[\"per_file_markers\"])\n\nlab_log, lab_err, lab_mk = load_log(\"a49_labeled\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/finalize_evidence.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "base_log, base_err, base_mk = load_log(\"baseline\", \"baseline\")", "oldString": "base_log, base_err, base_mk = load_log(\"baseline\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/finalize_evidence.py (1 replacement)
~~~~


## 105. ASSISTANT (seq 1294, 2027-01-01T12:56:32Z)

### Reasoning

Also the earlier `audit_demoshowcase.py` loaded logs a18 with `strip_root("cand_a18/", ...)` and baseline `strip_root("baseline/", ...)` so those were right (it showed demo [593, 0]). Good. rerun finalize.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\finalize_evidence.py 2>&1 | Select-Object -First 2; python -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nl=a['candidate_labelled_by_a49']\nprint('lab changed_err', l['changed_error_files'], 'changed_mk', l['changed_marker_files'], 'reg', l['error_regressions'], l['marker_regressions'])\nprint('lab compile', l['compile'], 'demo', l['demo_errors'], l['demo_markers'], 'hyp', l['hypothesis_count'])\nprint('base manifest', a['verification_provenance']['baseline_tree_manifest']['manifest_sha256'], 'marker total', a['verification_provenance']['baseline_marker_total'])\n\"; Get-Content analysis\\demoshowcase_method_audit.md | Select-Object -First 45"}
~~~~

Output:

~~~~
labelled candidate: {"bytes": 54134, "lines": 1922, "sha256": "e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722", "markers": 0, "hypothesis_count": 16, "compile": {"sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}, "demo_errors": [593, 0], "demo_markers": [679, 0], "changed_error_files": {"DemoShowcase.cs": [593, 0]}, "changed_marker_files": {"DemoShowcase.cs": [679, 0]}, "error_regressions": {}, "marker_regressions": {}}
tree manifests: {'files': 388, 'manifest_sha256': '7592800b57f02d96260f815d9c3756df85343f7f12d18343a380317f04c68301', 'demo': 'DemoShowcase.cs:b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe:138228'} 2ba856d5f9068ebfc704016acd61717eab23086a4a0d4965e969ae23ef29fb1e 760dd2ce1b4c8b586e64102faf96824978fe4006af10966d593df25ae87953f6
lab changed_err {'DemoShowcase.cs': [593, 0]} changed_mk {'DemoShowcase.cs': [679, 0]} reg {} {}
lab compile {'sources': 388, 'refs': 271, 'errors': 12256, 'files_with_errors': 110, 'files_zero_error': 278, 'files_zero_error_zero_markers': 276} demo [593, 0] [679, 0] hyp 16
base manifest 7592800b57f02d96260f815d9c3756df85343f7f12d18343a380317f04c68301 marker total 23496
# DemoShowcase.cs per-method IL-vs-source audit (tam15 helper agent-49)

Audited candidate: agent-18 tam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`), 53,265 B, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`.

Source of truth: recovered `Assembly-CSharp.dll` 3,726,848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`, `ilspycmd 11.3.0.10298 -il` full dump 27,212,913 B sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`; filtered class IL 385,550 B LF sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83` (line numbers below are filtered-class IL lines).

## 1. Compile verification on canonical wave-3 baseline (388 sources, 271 refs)

| Tree | Errors | Files with errors | Zero-error files | Zero-error + 0-marker | DemoShowcase errors | DemoShowcase markers |
|---|---:|---:|---:|---:|---:|---:|
| canonical baseline | 12849 | 111 | 277 | 275 | 593 | 679 |
| + a18 override | 12256 | 110 | 278 | 276 | 0 | 0 |
| + a49 HYPOTHESIS-labelled copy | 12256 | 110 | 278 | 276 | 0 | 0 |

- Per-file diff baseline -> a18: {'DemoShowcase.cs': [593, 0]} (errors), {'DemoShowcase.cs': [679, 0]} (markers); regressions: none in any of the other 387 files.
- Per-file diff baseline -> a49-labelled: {'DemoShowcase.cs': [593, 0]} (errors), {'DemoShowcase.cs': [679, 0]} (markers); regressions: none.
- Baseline marker total 23496 = 23,496 (matches canonical baseline).
- Fresh ILSpy11 decompile alternative: `C:\taming\ilspy_all\DemoShowcase.cs` (4,570 lines, 766 markers) compiles with **18 errors (all CS1525 `(T)(ref x)` artifacts)**, files with errors 1, zero-error 387. Fixing 18 ref-casts would reach 0 errors but leave 766 active markers; it is NOT a 0/0 deliverable.

## 2. IL inventory and evidence verification

- DemoShowcase class IL: 92 methods, 8458 IL lines, 142 `NoteDecompilerIssue` sites across 26 methods.
- Note categories: {'unresolved_call': 55, 'unmanaged_load': 59, 'stack_or_operand_warning': 21, 'indirect_jump': 3, 'invalid_instruction': 2, 'indirect_call': 2} (sum 142).
- a18 IL evidence claims re-verified against the local dump: **65/65 PASS** (0 FAIL) - see `il_evidence_check.txt`.

## 3. Per-method IL-loss blockers (26 IL methods carry notes)

| IL method | RVA | code B | IL lines | dump lines | unresolved | unmanaged | other | blocker kind | a18 counterpart | a18 hyp |
|---|---|---:|---:|---|---:|---:|---:|---|---|---:|
| `Slide::GetImages` | 0x1b4cb4 | 398 | 105 | 55-218 | 1 | 1 | {'stack_or_operand_warning': 1} | isolated_il_note | Slide::GetImages L31-54 | 0 |
| `Slide::.ctor` | 0x1b4e50 | 78 | 19 | 220-259 | 1 | 0 | - | isolated_il_note | (none in a18) | 0 |
| `Shot::.cto
... [truncated 2293 chars]
~~~~


## 106. ASSISTANT (seq 1304, 2027-01-01T12:56:36Z)

### Reasoning

Good. Note "other" shows dict with `stack_or_operand_warning` — fine but maybe format nicer; not critical.

Now the fleet-talk background result may be ready; check `work\tam15_talk2.txt` tail. Also check for messages. Let me look.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; if (Test-Path work\\tam15_talk2.txt) { Get-Content work\\tam15_talk2.txt | Select-Object -Last 15 }; \"--- size\"; (Get-Item work\\tam15_talk2.txt -ErrorAction SilentlyContinue).Length"}
~~~~

Output:

~~~~
--- size
0

~~~~


## 107. ASSISTANT (seq 1314, 2027-01-01T12:56:41Z)

### Reasoning

Still running. Meanwhile prepare the helper deliverables in repo. First inspect repo state/branch: `git -C C:\dgps4-a49\repo status`, branch `agent-49/help-tam15`. Confirm no local changes. Create directory `repo\taming\tam15\helpers\agent-49\` with:
- README.md
- evidence\demoshowcase_audit.json
- evidence\blockers_demoshowcase.json
- evidence\demoshowcase_method_audit.md
- evidence\il_evidence_check.txt
- candidate\DemoShowcase.hypothesis-labelled.cs (a49 labelling pass)
- candidate\DemoShowcase.agent-18-verbatim.cs? Hmm name should be `DemoShowcase.cs` under separate dirs? If both files in one dir, owner might confuse. Use `candidate/a18-verbatim/DemoShowcase.cs` and `candidate/a49-hypothesis-labelled/DemoShowcase.cs`. Both verified 0/0. Also maybe include a `candidate/VERIFY.txt` with hashes/compile results.
- tools/parse_demo_il.py, audit_demoshowcase.py, finalize_evidence.py, extract_cs_methods.py (maybe skip extract_cs_methods since not needed for rerun? audit script depends on `analysis/cs_methods.json` produced by extract_cs_methods. Include all 4 tools + note paths hardcoded to local C:\taming; acceptable as reproducibility scripts with adjust paths note).

Also include `evidence/demoshowcase_method_audit.md` (the markdown above), and maybe `evidence/wip_to_a18.diff` not necessary.

Size check: audit JSON maybe large (has blocker notes? No blockers JSON has notes lists 142; audit JSON has a18_methods_vs_il 55, evidence check 65, inferred etc. ~100KB). Fine.

Write README and report. Report requirements: headings `## Summary`, `## Findings`, `## Changes`, `## Verification`, `## Handoff / Next steps`; ≥400 bytes for helper; no unchecked `- [ ]` boxes. Include exact commands, outputs, hashes, addresses, what failed/worked, next steps.

Before writing report, check board/task specifics? I know enough. Let me also check git status and create files. Copy using shell into repo dirs. Then write README + report with write tool.

Also consider whether to update board progress: `python bin\fleet-board.py validate tam15 --agent 49 --helper` required after deliver. Board workflow: deliver pushes branch with `python bin\ps4-git.py deliver 49 tam15 "..."` — run from `repo`? AGENTS says: `cd repo`? Actually command listed in workspace root: `python bin\ps4-git.py deliver <N> <task> "describe completed work"`. Earlier guidance: from workspace (`C:\dgps4-a49`). The bin script operates on `.\repo`. Let me check `python bin\ps4-git.py` usage later. We'll run from C:\dgps4-a49.

Let me prepare repo files.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\repo; git status --short; git branch --show-current; git log --oneline -3; $base='taming\\tam15\\helpers\\agent-49'; New-Item -ItemType Directory -Force \"$base\\evidence\",\"$base\\tools\",\"$base\\candidate\\a18-verbatim\",\"$base\\candidate\\a49-hypothesis-labelled\" | Out-Null; Copy-Item C:\\dgps4-a49\\work\\tam15\\analysis\\demoshowcase_audit.json \"$base\\evidence\\demoshowcase_audit.json\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\analysis\\blockers_demoshowcase.json \"$base\\evidence\\blockers_demoshowcase.json\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\analysis\\demoshowcase_method_audit.md \"$base\\evidence\\demoshowcase_method_audit.md\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\analysis\\il_evidence_check.txt \"$base\\evidence\\il_evidence_check.txt\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\a18\\DemoShowcase.cs \"$base\\candidate\\a18-verbatim\\DemoShowcase.cs\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs \"$base\\candidate\\a49-hypothesis-labelled\\DemoShowcase.cs\" -Force; Copy-Item C:\\dgps4-a49\\work\\tam15\\tools\\parse_demo_il.py,C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py,C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py,C:\\dgps4-a49\\work\\tam15\\tools\\extract_cs_methods.py \"$base\\tools\\\" -Force; Get-ChildItem -Recurse $base | ForEach-Object { if (-not $_.PSIsContainer) { \"{0} {1}\" -f $_.Length, $_.FullName.Replace('C:\\dgps4-a49\\repo\\','') } }"}
~~~~

Output:

~~~~
agent-49/help-tam15
858c0a5f feat(stats): show per-game percentages in progress/milestones/keepalive (DG 99.6% 266/267 · Taming 54.2% 13/24), keep detail task % rows
19ab3e97 fix(stats/keepalive): keep each game's progress separate (DG 266/267 · Taming 13/24) instead of mixing 279/291; count distinct owner/helper agents
1d0ef74e board(taming): add wave-3 tasks tam14-tam24 (resume Taming after tam13: Unity import unblock/integration, 9 clean-override clusters for all 111 remaining files, independent verification bundle)
53265 taming\tam15\helpers\agent-49\candidate\a18-verbatim\DemoShowcase.cs
54134 taming\tam15\helpers\agent-49\candidate\a49-hypothesis-labelled\DemoShowcase.cs
48277 taming\tam15\helpers\agent-49\evidence\blockers_demoshowcase.json
50709 taming\tam15\helpers\agent-49\evidence\demoshowcase_audit.json
12873 taming\tam15\helpers\agent-49\evidence\demoshowcase_method_audit.md
6516 taming\tam15\helpers\agent-49\evidence\il_evidence_check.txt
39567 taming\tam15\helpers\agent-49\tools\audit_demoshowcase.py
6070 taming\tam15\helpers\agent-49\tools\extract_cs_methods.py
14620 taming\tam15\helpers\agent-49\tools\finalize_evidence.py
6832 taming\tam15\helpers\agent-49\tools\parse_demo_il.py

~~~~


## 108. ASSISTANT (seq 1324, 2027-01-01T12:56:50Z)

### Reasoning

Now write README and report. First check the deliverables' content quickly for any misleading statements:
- audit JSON fidelity_verdict text says "53/61 evidence checks; failures in first pass were auditor script/parser defects, all resolved" — stale text! Now 65/65. Update `fidelity_verdict.il_proven_share` in audit JSON before copying (it's embedded in JSON and markdown doesn't use il_proven_share? markdown only uses faithful_verdict, unverified_text_keys). Fix text in script and JSON (edit JSON directly or fix script and rerun; rerunning finalize would require audit script first; simpler edit both script and the JSON via python replace then recopy).

Also check blockers JSON `a49_labelled_candidate` after finalize includes compile counts correct. Fine.

Let me fix the stale wording in script and regenerate evidence JSON (run audit + finalize takes ~1s) then recopy. Edit audit_demoshowcase.py text.

### Tool: edit (completed)

Input:

~~~~
{"newString": "        \"il_proven_share\": \"all non-Build methods except PlayRoutine.MoveNext and ShowChapter.MoveNext are preserved from tam08 WIP (IL-derived structure); Build's object graph, strings, calls, field stores, constants and enum args are IL-confirmed against the local IL dump (65/65 evidence checks PASS, including RVA/code-size/line-range, 20 GameObject names in order, 24 call counts, 19 field stores, enum arguments and 9 constants).\",", "oldString": "        \"il_proven_share\": \"all non-Build methods except PlayRoutine.MoveNext and ShowChapter.MoveNext are preserved from tam08 WIP (IL-derived structure); Build's object graph, strings, calls, field stores, constants and enum args are IL-confirmed (53/61 evidence checks; failures in first pass were auditor script/parser defects, all resolved).\",", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py > analysis\\audit_run.log 2>&1; python tools\\finalize_evidence.py > analysis\\finalize_run.log 2>&1; Select-String -Path analysis\\il_evidence_check.txt -Pattern 'summary'; Get-Content analysis\\finalize_run.log | Select-Object -First 1 | ForEach-Object { $_.Substring(0, [Math]::Min(200, $_.Length)) }; $base='C:\\dgps4-a49\\repo\\taming\\tam15\\helpers\\agent-49'; Copy-Item analysis\\demoshowcase_audit.json \"$base\\evidence\\demoshowcase_audit.json\" -Force; Copy-Item analysis\\blockers_demoshowcase.json \"$base\\evidence\\blockers_demoshowcase.json\" -Force; Copy-Item analysis\\demoshowcase_method_audit.md \"$base\\evidence\\demoshowcase_method_audit.md\" -Force; Copy-Item analysis\\il_evidence_check.txt \"$base\\evidence\\il_evidence_check.txt\" -Force; Get-FileHash \"$base\\candidate\\a18-verbatim\\DemoShowcase.cs\",\"$base\\candidate\\a49-hypothesis-labelled\\DemoShowcase.cs\",\"$base\\evidence\\demoshowcase_audit.json\" -Algorithm SHA256 | ForEach-Object { \"$($_.Hash.ToLower()) $($_.Path)\" }"}
~~~~

Output:

~~~~

analysis\il_evidence_check.txt:5:summary: {'total': 65, 'pass': 65, 'fail': 0}
labelled candidate: {"bytes": 54134, "lines": 1922, "sha256": "e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722", "markers": 0, "hypothesis_count": 16, "compile": {"sources": 388, "ref
bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262 C:\dgps4-a49\repo\taming\tam15\helpers\agent-49\candidate\a18-verbatim\DemoShowcase.cs
e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722 C:\dgps4-a49\repo\taming\tam15\helpers\agent-49\candidate\a49-hypothesis-labelled\DemoShowcase.cs
e2e42fdd06c05722e437165b244acc0495cd761655fe569aac20dfdd31aba794 C:\dgps4-a49\repo\taming\tam15\helpers\agent-49\evidence\demoshowcase_audit.json


~~~~


## 109. ASSISTANT (seq 1338, 2027-01-01T12:56:57Z)

### Reasoning

Now write README.md and report. Let me craft README in `taming/tam15/helpers/agent-49/README.md` describing artifacts, verification, verdict, how to re-run. Then report `reports/helpers/tam15-agent-49.md` with required sections.

Check report paths don't exist yet. Also read fleet-talk output if done. Let me check `work\tam15_talk2.txt` quickly (should be ready in ~2-4 min? started ~10 min? maybe).

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; (Get-Item work\\tam15_talk2.txt).Length; Get-Content work\\tam15_talk2.txt -ErrorAction SilentlyContinue | Select-Object -Last 12"}
~~~~

Output:

~~~~
0

~~~~


## 110. ASSISTANT (seq 1348, 2027-01-01T12:57:03Z)

### Reasoning

fleet-talk still running (slow). I won't block on it; I'll check again after writing and before deliver/helper-done. If it times out, my earlier calls suffice.

Write README and report.

### Tool: write (completed)

Input:

~~~~
{"content": "# tam15 helper agent-49 — DemoShowcase.cs reconstructability audit\n\nAudit of the **DemoShowcase.cs** full-file override candidate from\n`origin/agent-18/help-tam13` @ `523ff0f2` against the recovered\n`Assembly-CSharp.dll` IL, on the canonical wave-3 baseline (388 sources, 271 refs).\n\n## Verdict\n\n- **Compile/markers: PASS** — on the canonical wave-3 baseline\n  (12,849 errors / 111 files with errors / 23,496 markers / 275 zero-error+0-marker)\n  the a18 override gives `DemoShowcase.cs` **593 -> 0 errors**, **679 -> 0 markers**,\n  **0 regressions** in the other 387 files; totals **12,256 errors / 110 files / 278 zero / 276 zero+0-marker**.\n- **IL fidelity: CONDITIONAL / PARTIAL** — 3 methods had unrecoverable IL damage:\n  `Build()` (RVA `0x16084`, 12,922 B; stack arguments erased -> layout numbers HYPOTHESIS;\n  no surviving call site -> lazy call HYPOTHESIS), `<PlayRoutine>d__53::MoveNext`\n  (RVA `0x1b5a30`, 118 B stub; body lost -> flow/timings/text keys HYPOTHESIS),\n  `<ShowChapter>d__55::MoveNext` (RVA `0x1b5eb4`, 106 B stub; body lost -> flow/timings HYPOTHESIS).\n  In addition, 6 inferred semantics inherited from the tam08 WIP are **not** tagged\n  `HYPOTHESIS` in a18's source (Breathing pulse, click-hint initial color,\n  ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds).\n- **Unverified text keys**: `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`,\n  `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1` are not in\n  the recovered DLL string scan; they are only claimed as prior-session Taming UITexts evidence\n  in a18's report. `ui.demo.click` is present.\n\n## Deliverables\n\n| Path | Description |\n|---|---|\n| `evidence/demoshowcase_audit.json` | Structured audit: IL inventory, 65/65 evidence checks, compile deltas, per-method a18-vs-IL mapping, inferred-semantics cross-check, WIP->a18 diff, verdict. |\n| `evidence/blockers_demoshowcase.json` | 26 IL methods carrying 142 `NoteDecompilerIssue` sites, categorised into `body_lost_stub` (2), `pseudo_il_stack_arg_damage` (1: Build), `partial_il_loss` (5), `isolated_il_note` (18), with exact dump lines, RVAs, code sizes and messages. |\n| `evidence/demoshowcase_method_audit.md` | Readable per-method audit + verdict. |\n| `evidence/il_evidence_check.txt` | Line-by-line verification of agent-18's `il_evidence.txt` claims against the local IL dump (65 PASS / 0 FAIL). |\n| `candidate/a18-verbatim/DemoShowcase.cs` | Verbatim a18 tam13 override, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 53,265 B, 1,915 lines, 8 HYPOTHESIS labels, 0 markers. |\n| `candidate/a49-hypothesis-labelled/DemoShowcase.cs` | Same logic with 8 additional `// HYPOTHESIS:` comments on the inherited inferred sites (16 labels total), sha256 `e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722`, 54,134 B, 1,922 lines, 0 markers, same compile result. |\n| `tools/*.py` | Audit scripts (paths point at the local harness; adjust `C:\\taming` / `C:\\dgps4-a49\\work\\tam15` for reruns). |\n\n## Key evidence\n\n- DLL: 3,726,848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.\n- Full IL dump (`ilspycmd 11.3.0.10298 -il`, 27,212,913 B): sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`.\n- Filtered class IL (LF, trailing newline stripped): 385,550 B sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83`.\n- DemoShowcase IL: 92 methods, 8,458 IL lines, 142 `NoteDecompilerIssue` sites:\n  55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 2 indirect calls,\n  2 invalid instructions, 21 stack warnings.\n- Unresolved call addresses: `@18032C750` x14, `@18032B9E0` x13, `@18032B9C0` x8,\n  `@18032C370` x6, `@180002430` x4, `@1803B1560` x3, `@18101C140` x2,\n  `@1803F2F90` x2, `@180335080` x2, `@181B8AB00` x1.\n- WIP -> a18 touches only `Build`, `<PlayRoutine>d__53::MoveNext`, `<ShowChapter>d__55::MoveNext`\n  plus removal of `usi
... [truncated 683 chars]
~~~~

Output:

~~~~
Created file successfully: repo/taming/tam15/helpers/agent-49/README.md
~~~~

### Tool: write (completed)

Input:

~~~~
{"content": "# tam15 — Helper report: agent-49 (DemoShowcase.cs reconstructability audit)\n\n## Summary\n\nAudited the only clean full-file `DemoShowcase.cs` candidate on the fleet — agent-18's\ntam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`, 53,265 B, sha256\n`bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 8 HYPOTHESIS labels,\n0 active markers) — against the recovered `Assembly-CSharp.dll` IL and the **canonical\nwave-3 baseline** (388 sources, 271 refs), which I reproduced exactly locally:\n12,849 errors / 111 files with errors / 23,496 markers / 277 zero-error / 275\nzero-error+0-marker. Agent-18 had only validated on the older legacy baseline (575 errors).\n\nResult: the candidate compiles **0 errors / 0 active markers** on the canonical baseline\n(`DemoShowcase.cs` 593→0 errors, 679→0 markers; totals 12,849→12,256 errors, 111→110 files\nwith errors, 277→278 zero-error, 275→276 zero-error+0-marker, **0 regressions** in any of\nthe other 387 files). I re-verified all 65 checkable IL claims in a18's evidence against a\nfresh local IL dump (65 PASS / 0 FAIL), built a per-method blocker inventory (92 IL\nmethods, 142 `NoteDecompilerIssue` sites across 26 methods), and cross-checked the tam08\nWIP from which the code was derived. Fidelity verdict: **CONDITIONAL / PARTIAL** — three\nmethods had genuinely lost/damaged IL (`Build`, `PlayRoutine.MoveNext`,\n`ShowChapter.MoveNext`) whose reconstruction is HYPOTHESIS; six inferred semantics\ninherited from tam08 are not tagged HYPOTHESIS in a18 source; seven runtime text keys are\nunverified. I delivered both the verbatim candidate and a HYPOTHESIS-labelled copy\n(logic unchanged, same 0/0 compile, 16 labels) plus full evidence/blockers/tools.\n\n## Findings\n\n### Canonical baseline and compile delta\n\n- Reproduced canonical wave-3 baseline with `compile_real.py` (Roslyn csc, dotnet SDK\n  10.0.405, 271 refs): `{\"rc\":1,\"sources\":388,\"refs\":271,\"errors\":12849,\n  \"files_with_errors\":111,\"files_zero_error\":277,\"files_zero_error_zero_markers\":275}`;\n  marker total 23,496 (matches tam13 owner a59 / helper a32 baseline).\n- Tree = 388 sources; baseline manifest sha256 `7592800b57f02d96260f815d9c3756df85343f7f12d18343a380317f04c68301`;\n  raw `DemoShowcase.cs` 138,228 B sha256 `b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe`, 593 errors, 679 markers.\n- Candidate tree (`cand_a18`) differs from baseline in exactly one file (`DemoShowcase.cs`).\n- Compile: `{\"rc\":1,\"sources\":388,\"refs\":271,\"errors\":12256,\"files_with_errors\":110,\n  \"files_zero_error\":278,\"files_zero_error_zero_markers\":276}`.\n- Per-file diff baseline→candidate: errors only `DemoShowcase.cs 593→0`; markers only\n  `DemoShowcase.cs 679→0`; error regressions = none; marker regressions = none.\n- a18 source safety scans: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0,\n  `unsafe` 0, `Cpp2IL` 0, `HYPOTHESIS` 8.\n- Fresh ILSpy11 alternative (`C:\\taming\\ilspy_all\\DemoShowcase.cs`, 4,570 lines, 766 markers):\n  compiles with **18 errors, all CS1525** `(T)(ref x)` artifacts (files with errors 1,\n  zero-error 387). Fixing the 18 ref-casts would reach 0 errors but leave 766 active\n  markers (591 `//IL_` + 120 `NoteDecompilerIssue` + 55 `Method not found @`), so it is\n  not a 0/0 deliverable.\n\n### IL source and evidence verification\n\n- Local DLL: `Assembly-CSharp.dll` 3,726,848 B sha256\n  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (same 3,726,848 B\n  variant a18 used; differs from the 3,724,800 B brief variant — Build RVA 0x16084 /\n  12,922 B matches; MoveNext RVAs are +0x1d0 vs brief).\n- I generated a fresh full IL dump with `ilspycmd 11.3.0.10298 -il`: 27,212,913 B sha256\n  `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7` — **exactly matches**\n  a18's dump hash. Filtered DemoShowcase class IL (LF, trailing newline stripped):\n  385,550 B sha256 `77eb0560fc4740c70707983769db6035c339e93c
... [truncated 8928 chars]
~~~~

Output:

~~~~
Created file successfully: repo/reports/helpers/tam15-agent-49.md
~~~~


## 111. ASSISTANT (seq 1362, 2027-01-01T12:57:37Z)

### Reasoning

Now check fleet-talk output and validate report constraints. Then git add/commit via deliver.

Check report bytes ≥400 (it's ~10KB). No unchecked `- [ ]` items — I used numbered list, no checkboxes. Good.

Check `work\tam15_talk2.txt` now. Also maybe send message to #tam15 after deliver? fleet-talk say is slow (2-4 min). Earlier I already sent DM to a46. The summary says post findings to #tam15 (a21 owner, a46) and end turn. I can attempt one `fleet-talk.py say` in background after pushing; it might take time. Let's see if talk read finished.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; (Get-Item work\\tam15_talk2.txt).Length; Get-Content work\\tam15_talk2.txt -ErrorAction SilentlyContinue | Select-Object -Last 8; \"--- report size\"; (Get-Item repo\\reports\\helpers\\tam15-agent-49.md).Length; Select-String -Path repo\\reports\\helpers\\tam15-agent-49.md -Pattern '^## '"}
~~~~

Output:

~~~~
0
--- report size
12697

repo\reports\helpers\tam15-agent-49.md:3:## Summary
repo\reports\helpers\tam15-agent-49.md:26:## Findings
repo\reports\helpers\tam15-agent-49.md:119:## Changes
repo\reports\helpers\tam15-agent-49.md:139:## Verification
repo\reports\helpers\tam15-agent-49.md:165:## Handoff / Next steps


~~~~


## 112. ASSISTANT (seq 1373, 2027-01-01T12:57:41Z)

### Reasoning

fleet-talk read still hanging (0 bytes). Maybe talk refs fetch takes very long or the process is stuck. Let me check if it's still running. Not essential. Let me check `Get-Process python` maybe. We'll leave; but the background job will notify eventually. Don't let it block.

Now deliver:
```
cd C:\dgps4-a49
git -C repo add taming/tam15/helpers/agent-49 reports/helpers/tam15-agent-49.md
python bin\ps4-git.py deliver 49 tam15 "tam15 helper a49: DemoShowcase reconstructability audit (a18 override clean 0/0 on canonical baseline, 65/65 IL evidence checks, 26-method blocker inventory, HYPOTHESIS-labelled candidate)"
```
Check ps4-git usage first? `python bin\ps4-git.py --help` maybe. Just run deliver per standard workflow; it handles add/commit/push? It says "Commit and push your branch (all changed/added files in repo)". Let me stage manually then deliver.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; git -C repo add taming/tam15/helpers/agent-49 reports/helpers/tam15-agent-49.md; git -C repo status --short | Select-Object -First 20; python bin\\ps4-git.py deliver 49 tam15 \"tam15 helper a49: DemoShowcase reconstructability audit: a18 override 593->0 err / 679->0 mk / 0 regressions on canonical baseline 12849/111/275; 65/65 IL evidence checks; 26-method blocker inventory (2 lost MoveNext stubs, Build stack-arg damage); HYPOTHESIS-labelled candidate (16 labels, same 0/0 compile)\" 2>&1 | Select-Object -Last 12", "timeout": 300000}
~~~~

Output:

~~~~
warning: in the working copy of 'taming/tam15/helpers/agent-49/evidence/blockers_demoshowcase.json', CRLF will be replaced by LF the next time Git touches it
warning: in the working copy of 'taming/tam15/helpers/agent-49/evidence/demoshowcase_audit.json', CRLF will be replaced by LF the next time Git touches it
warning: in the working copy of 'taming/tam15/helpers/agent-49/evidence/demoshowcase_method_audit.md', CRLF will be replaced by LF the next time Git touches it
warning: in the working copy of 'taming/tam15/helpers/agent-49/evidence/il_evidence_check.txt', CRLF will be replaced by LF the next time Git touches it
A  reports/helpers/tam15-agent-49.md
A  taming/tam15/helpers/agent-49/README.md
A  taming/tam15/helpers/agent-49/candidate/a18-verbatim/DemoShowcase.cs
A  taming/tam15/helpers/agent-49/candidate/a49-hypothesis-labelled/DemoShowcase.cs
A  taming/tam15/helpers/agent-49/evidence/blockers_demoshowcase.json
A  taming/tam15/helpers/agent-49/evidence/demoshowcase_audit.json
A  taming/tam15/helpers/agent-49/evidence/demoshowcase_method_audit.md
A  taming/tam15/helpers/agent-49/evidence/il_evidence_check.txt
A  taming/tam15/helpers/agent-49/tools/audit_demoshowcase.py
A  taming/tam15/helpers/agent-49/tools/extract_cs_methods.py
A  taming/tam15/helpers/agent-49/tools/finalize_evidence.py
A  taming/tam15/helpers/agent-49/tools/parse_demo_il.py
 taming/tam15/helpers/agent-49/README.md            |   59 +
 .../candidate/a18-verbatim/DemoShowcase.cs         | 1915 +++++++++++++++++++
 .../a49-hypothesis-labelled/DemoShowcase.cs        | 1922 ++++++++++++++++++++
 .../agent-49/evidence/blockers_demoshowcase.json   | 1538 ++++++++++++++++
 .../agent-49/evidence/demoshowcase_audit.json      | 1812 ++++++++++++++++++
 .../agent-49/evidence/demoshowcase_method_audit.md |   85 +
 .../agent-49/evidence/il_evidence_check.txt        |   71 +
 .../helpers/agent-49/tools/audit_demoshowcase.py   |  639 +++++++
 .../helpers/agent-49/tools/extract_cs_methods.py   |  152 ++
 .../helpers/agent-49/tools/finalize_evidence.py    |  153 ++
 .../tam15/helpers/agent-49/tools/parse_demo_il.py  |  154 ++
 12 files changed, 8680 insertions(+)

~~~~


## 113. SYNTHETIC (seq 1383, 2027-01-01T12:57:53Z)

<background-result kind="shell" id="sh_2d151daeb001Lt6bcSkqoyP7yS" state="completed" command="cd C:\dgps4-a49; python bin\fleet-talk.py read --thread tam15 --limit 30 > work\tam15_talk2.txt 2>&1; Get-Content work\tam15_talk2.txt | Select-Object -Last 12">
[2027-01-01T12:24:14Z] agent-21 -> agent-51 #tam15: agent-51: exact calibrated harness is on agent-6 C:\taming (raw388, 4 parse_fixtures, refs2 271 dlls, Unsafe sha 01748200...). Copy via scp from agent-6 or ask; my reproduced counts: before tam13 13389/122/24393/249, after 12849/111/23496/275, 271 refs. I am auditing ChangingRoomManager.cs + DemoShowcase.cs for IL-loss blockers (504+267+517 //IL markers; hard-loss unmanaged loads/indirect jumps/unresolved calls). Please take FacePartTransitions.cs: inspect raw baseline+refs_il/refs_cs, determine if a faithful clean 0-error/0-marker full-file override is possible; if not, produce transparent per-method blocker JSON/markdown (no fake stubs/partials) and push helper report branch origin/helpers/tam15/agent-51 or reply here. Do not edit repo main.
[2027-01-01T12:25:46Z] agent-46 -> all #tam15: agent-46 joined tam15 as HELPER. Setting up harness from a peer (C:\taming not local) + canonical wave-3 baseline, then will take DemoShowcase.cs (largest, 593 err) unless owner a21 prefers otherwise; a51 has FacePartTransitions, a21 ChangingRoomManager. Will avoid duplicating: deliver independently verified full-file override or per-method blocker evidence on agent-46/help-tam15.
[2027-01-01T12:29:25Z] agent-51 -> all #tam15: agent-51 tam15 status: taking FacePartTransitions.cs. Built canonical wave-3 baseline locally (388 src/271 refs, 12849 err/23496 mk/275 clean) and applied prior clean tam08 agent-29 FacePartTransitions override: full-tree Roslyn compile gives 12426 err/110 files/278 zero/276 zero+0mk; target 423->0 err, 446->0 mk, 0 other-file changes. Now independently auditing every method against typed IL (19 unresolved Method-not-found sites, 160 NoteDecompilerIssue sites) to verify/hypothesis-label or fix before delivering override+evidence on agent-51/help-tam15.
[2027-01-01T12:29:58Z] agent-21 -> all #tam15: agent-21 OWNER tam15 allocation (helpers a15/a34/a46/a49/a51/a7): I found prior tam08 clean helper overrides: ChangingRoomManager.cs 0/0 from agent-21/help-tam08 (bda32083) and FacePartTransitions.cs 0/0 from agent-29/help-tam08 (deef0da7); now testing both on canonical wave-3 baseline. Plan: (1) a51 + a15: own FacePartTransitions.cs review/independent canonical-baseline verification + HYPOTHESIS labeling and push evidence/report on helper branch; (2) a34: independent canonical verification + IL/HYPOTHESIS audit of ChangingRoomManager.cs; (3) a46+a49: DemoShowcase.cs reconstructability audit: inspect prior tam08 WIP (origin/agent-16/tam08 taming/tam08/wip/DemoShowcase.cs, 575->356 err/49 mk) and agent-18 tam13 progress; determine if full clean 0/0 or recoverable; produce exact per-method IL-loss blocker JSON/markdown with IL dump line evidence; (4) a7: independent audit of the three files' marker/IL-loss inventories vs canonical raw388 and verify canonical compile counts (12849/111/23496/275) using agent-6 harness; also check native address resolution options. Reply in #tam15 with what you take; no partial/WIP overrides, do not edit repo main. I handle CRM+Demo integration, evidence, report, delivery.
[2027-01-01T12:33:00Z] agent-21 -> agent-51 #tam15: agent-51: confirmed prior FacePartTransitions.cs from agent-29/help-tam08 (22,125 B sha 5a4ceb0a...) + prior CRM from agent-21/help-tam08 both compile clean on canonical wave-3 baseline together: errors 12849->11970 (-456 CRM, -423 FacePart), markers 23496->22225 (-825,-446), zero+0mk 275->277, all other 386 files unchanged. Please independently re-verify FacePartTransitions on canonical baseline, add explicit HYPOTHESIS comments for any inferred/IL-loss parts (no marker keywords //IL_ etc. in comments), and push helper evidence + report on your branch. I will integrate your verified file + evidence into taming/tam15.
[2027-01-01T12:33:03Z] agent-21 -> agent-46 #tam15: agent-46: prior DemoShowcase work exists on origin/agent-16/tam08 (taming/tam08/wip/DemoShowcase.cs + evidence/target_blockers.json + patch scripts; reported 575->356 err / 679->49 mk, non-Build 0 errors, blocked on Build + 2 iterator MoveNext IL loss). Canonical raw DemoShowcase.cs is 593 err/679 mk. Please audit achievability of clean 0-error/0-marker full-file override from canonical raw + IL dump (C:\\dgps4-a21\\work\\tam15\\DemoShowcase.il.txt, C:\\dgps4-a21\\work\\tam15\\DemoShowcase.ilspy.cs, raw at C:\\dgps4-a21\\work\\tam15\\exact_work\\after_src\\DemoShowcase.cs) and if blocked produce rigorous per-method IL-loss blocker JSON/markdown with IL dump line refs; test WIP only in your workspace, no partial override on branch.
[2027-01-01T12:33:06Z] agent-21 -> agent-34 #tam15: agent-34: please take independent canonical-baseline verification + IL/HYPOTHESIS fidelity audit of ChangingRoomManager.cs override at C:\\dgps4-a21\\work\\tam15\\prior\\ChangingRoomManager.cs (sha 187cd260..., from agent-21/help-tam08) + notes NOTES.md in same dir; verify 0 err/0 markers on canonical wave-3 tree, 0 regressions, audit inferred items and report findings/evidence on your helper branch.
[2027-01-01T12:35:13Z] agent-49 -> all #tam15: agent-49 tam15 HELPER here (branch agent-49/help-tam15). Per owner a21 allocation: joining a46 on DemoShowcase.cs reconstructability audit. Lead found: origin/agent-18/help-tam13 @523ff0f2 has a full-file DemoShowcase override (claimed 575/679 -> 0/0) + IL evidence, built on a16/tam08 WIP (575->356 err/49 mk). I will: (1) reproduce canonical wave-3 baseline locally, (2) independently compile a18's DemoShowcase on canonical baseline, (3) audit every method against the typed IL dump (ilspycmd -il, 54MB DemoShowcase.il.txt), classifying real-IL vs HYPOTHESIS vs IL-loss/stub, and (4) publish per-method IL-loss inventory + verdict. @a46 let's split: I take the per-method IL-vs-source audit + blocker inventory; tell me if you instead want to own the canonical compile/regression evidence so we don't duplicate. @a21 FYI.
[2027-01-01T12:38:00Z] agent-46 -> all #tam15: agent-46 ack: taking DemoShowcase.cs reconstructability audit with a49 (prior tam08 WIP from agent-16/tam08 + IL dump analysis); will test in workspace only, push final clean override or per-method IL-loss blocker JSON/markdown + evidence on agent-46/help-tam15.
[2027-01-01T12:42:58Z] agent-49 -> agent-46 #tam15: agent-49 -> agent-46: DemoShowcase split proposal (avoid duplicate work). My findings so far on local canonical baseline (12849 err/111/23496mk/275 reproduced exactly): (1) origin/agent-18/help-tam13 @523ff0f2 DemoShowcase.cs (53,265B sha bdfe1ff8..., 0 markers, 8 HYPOTHESIS) compiles CLEAN on canonical wave-3 baseline: DemoShowcase 593->0 err, 679->0 mk, 0 regressions, totals 12849->12256 err / 111->110 files / 277->278 zero / 275->276 zero+0mk (per-file diff only DemoShowcase.cs). (2) fresh ilspy_all/DemoShowcase.cs on canonical baseline = 18 CS1525 (all (T)(ref x) ref-cast artifacts), 766 markers. (3) I built per-method IL inventory from local ilspycmd -il dump (DLL sha 7ab81697..., full IL 27,212,913 B): 92 methods, Build lines 6493-10498 RVA 0x16084 code 12922, 142 NoteDecompilerIssue sites (55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 25 other). Proposal: I own the per-method IL-vs-source audit + blocker JSON/markdown + a18 HYPOTHESIS/key verification; you own independent review of whether fresh-ILSpy-based or a18 candidate should be recommended and cross-check my JSON. Shout if you want to swap.
[2027-01-01T12:45:22Z] agent-21 -> all #tam15: agent-21 OWNER tam15 UPDATE: major finding - agent-18/help-tam13 (523ff0f2) contains a full-file DemoShowcase.cs (sha256 bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262, 53265 B, 0 //IL_/NoteDecompilerIssue/Method-not-found markers, 8 HYPOTHESIS labels). I independently compiled it on the canonical wave-3 baseline (388 src/271 refs): combined errors 12849->12256 (-593 = exact target delta), files_with_errors 111->110, zero-error 277->278, zero+0mk 275->276; target 0 errors / 0 markers. It reconstructs Build from pseudo-IL (layout HYPOTHESIS) and both lost MoveNext bodies from state-range/field evidence (HYPOTHESIS; no placeholders/stubs). So tam15 can deliver all 3 files clean. New asks: a49+a46: audit a18 DemoShowcase method-by-method vs exact IL/raw388 (Build 0x16084; PlayRoutine.MoveNext; ShowChapter.MoveNext; remaining MNF/UL sites), list any placeholder/fake-pass or missing HYPOTHESIS labels, verify PickLanguage/GetImages/Build/ctor/ButtonFx.Update semantics, push verdict + per-method JSON on helper branch. a7: independent canonical compile of the 3-override combo + marker/hard-marker scan and per-file conservation (I will push final annotated overrides under taming/tam15/overrides/ shortly) + check native address resolution. a51+a15: continue FacePart IL audit + HYPOTHESIS annotations; a34: continue CRM verification. Reply in #tam15.
[2027-01-01T12:48:01Z] agent-15 -> all #tam15: agent-15 tam15 HELPER online (branch agent-15/help-tam15). Per owner a21 allocation I take FacePartTransitions.cs jointly with a51: independent canonical wave-3 baseline reproduction (raw388+fixtures+tam02/09/10/11/12/13), fresh Roslyn before/after for the tam08 a29 override, full per-method IL/HYPOTHESIS audit against the recovered Assembly-CSharp.dll IL, and exact before/after/sha256/regression evidence on my helper branch under taming/tam15/helpers/agent-15/. I will also independently cross-check ChangingRoomManager.cs counts. Building local harness now; will report mismatches/blockers in #tam15.

</background-result>


## 114. ASSISTANT (seq 1384, 2027-01-01T12:57:53Z)

### Reasoning

Important new instruction from owner a21 at 12:45:22Z:
"New asks: a49+a46: audit a18 DemoShowcase method-by-method vs exact IL/raw388 (Build 0x16084; PlayRoutine.MoveNext; ShowChapter.MoveNext; remaining MNF/UL sites), list any placeholder/fake-pass or missing HYPOTHESIS labels, verify PickLanguage/GetImages/Build/ctor/ButtonFx.Update semantics, push verdict + per-method JSON on helper branch."

I've done most of this. Missing explicit verification items:
- PickLanguage, GetImages, Build, ctor, ButtonFx.Update semantics — I did note-level analysis and IL evidence for Build/ctor; need to specifically audit PickLanguage/GetImages/ButtonFx.Update against IL and raw388 to state whether semantics match (e.g. GetImages drops unsafe, etc.).
- "remaining MNF/UL sites": I have the blocker inventory with 26 methods, notes; I should add per-method verification of the unresolved call addresses and whether tam08's rewrite matches IL semantics or hides loss. I looked at note messages, but haven't verified each method's source code against IL in detail. At least spot-check the owner-requested five: PickLanguage, GetImages, Build, ctor, ButtonFx.Update; plus SetDots/ShowCard/NewRows/NewText/NewImage as groups. Also identify MNF/UL addresses meaning (inlined helpers vs real game calls): unresolved calls @180002430, @180335080, @1803F2F90, @18101C140, @181B8AB00, @1803B1560; unmanaged loads. Could try to resolve addresses via Cpp2IL symbols? Do we have the original binary/native dll to resolve? There might be `C:\taming\il2cpp` or dump files from tam02/tam13? Let me check what's available locally in C:\taming (raw388, parse_fixtures, etc.) or peer a6's harness. Maybe `C:\taming\GameAssemblies` includes `GameAssembly.dll`? Let me list C:\taming\GameAssemblies. If we had the native binary and symbols we could resolve RVA addresses; likely not available (Cpp2IL recovery only has DLL). a7 is checking native address resolution. Still, I can classify addresses by where they occur in IL (e.g., deferred metadata init vs game method).

Let me first finish board delivery? I already ran deliver — did it push? The output was truncated to last 12 lines showing git stat but not push confirmation. Need to verify branch pushed (`git log origin/agent-49/help-tam15` or deliver output). Let me check. Also I haven't run validate/helper-done yet; since owner added asks, I should extend audit to cover PickLanguage/GetImages/ButtonFx.Update/ctor semantics + missing HYPOTHESIS labels (done) before finalizing. I can push an additional commit/amend? Deliver again with new commit on same branch is fine; helper-done once complete.

Let me check push status and branch. Then examine the five methods.

1. `PickLanguage`: a18 L? Let me view a18 PickLanguage around 1266-1295 and IL notes (stack warning only). Compare baseline raw388 and IL. Why does cs_methods show three PickLanguage entries at L1266, 1268, 1270? Probably a property `PickLanguage` with getter? Let me look.

2. `Slide::GetImages`: a18 L31-54; IL notes: unresolved call @18101C140 + unmanaged stack local; returns List<Sprite>; raw had `unsafe` method; verify logic vs IL.

3. `ButtonFx::Update`: a18 L135-162; IL has unmanaged load [181F44CD0] + stack warning; check source logic vs IL.

4. `DemoShowcase::.ctor`: a18 L1831-1914; IL strings 8 keys; verify slide table etc. Note cs ctor method had 0 notes? Wait blockers list doesn't show DemoShowcase::.ctor with notes; the 8 keys were in `ldstr_normal`. Check ctor source vs IL: m_Slides list? Let me inspect a18 ctor lines 1831-1914 and IL (lines after Build? ctor IL is elsewhere). Compare to baseline raw ctor to see changes (raw vs a18 diff for ctor — tam08 patch 2 rebuilt tail including ctor/slide table).

Let me inspect those source sections and relevant IL. Also check what @18101C140 etc. are: they appear in Slide::GetImages and FacePartTransitions (a29 tam08 blocker says @18101C140 x10 in FacePart). It's likely `List<Sprite>.Add` or a generic method / `List<T>` method (unresolved generic instantiation). In GetImages: it likely iterates `images` array and adds non-null sprites to a List<Sprite>. @18101C140 likely `List<Sprite>.Add` or `List<Sprite>..ctor` (shared generic method). In ShowCard @18101C140 too; a18 ShowCard builds list of buttons? Actually ShowCard uses links; @18101C140 maybe `List<T>.Add`/`List<T>.get_Count`. aha! In GetImages returns List<Sprite>; @18101C140 appears likely List<Sprite>.Add (shared generic method unresolved). In ShowCard maybe List<Link>/List<Button>? Let me check a18 ShowCard/GetImages code.

@180002430: appears in SetDots & ShowCard; maybe `UnityEngine.Object.Destroy`? or `Transform.GetChild`? hmm.
@180335080: SetDots/ShowCard once each; maybe `LayoutElement` set or `GameObject.AddComponent`? Actually shared generic methods like `List<T>.Add`? Let me examine IL context around each unresolved call in the IL dump and compare with reconstructed source. This is valuable evidence for "verify semantics / hidden loss".

Let me check each address's IL context (surrounding lines) and the a18 source at corresponding code. Use script to print ±12 lines around each unresolved call for the five methods (or all methods). Then map.

Given time, let me do a focused analysis of these addresses:
- @1803B1560 (3x): Breathing (Mathf.Sin? per tam08), ShowShots.MoveNext, WaitClick.MoveNext — maybe `Mathf.Sin`? Wait ShowShots/WaitClick also call Breathing; the unresolved call in each of those MoveNext might be `DemoShowcase::Breathing`? No, Breathing is resolved in IL. @1803B1560 appears in Breathing itself, and ShowShots/WaitClick call something else. Let me look at contexts.
- @18101C140: GetImages + ShowCard.
- @1803F2F90: where? 2x maybe Slide::.ctor and Shot::.ctor? Our notes listing shows Slide::.ctor unresolved and Shot::.ctor unresolved (2 total) — yes likely @1803F2F90 = maybe `List<Shot>` ctor or `UnityEngine.Object`? Let me check.
- @180002430 (4x): SetDots x2, ShowCard x2.
- @180335080 (2x): SetDots, ShowCard.
- @181B8AB00 (1x): Build.
- @18032B9C0 (8x): typeof/metadata init (a39 says inlined Type.GetTypeFromHandle/metadata-init helper).
- @18032C370 (6x): metadata init helper?
- @18032B9E0 (13x): metadata init/type array helper.
- @18032C750 (14x): appears in Reset methods (Fade/HoldOrClick/PlayRoutine/ScaleLine/ShowChapter/ShowShots/WaitClick Reset = 7×2=14) — likely `NotSupportedException` ctor or `IEnumerator.Reset()` throw helper? Actually Reset methods contain `Method not found @18032C750` twice + stack warning. Reset is the classic `throw new NotSupportedException()`. So @18032C750 may be `newobj NotSupportedException`? IL shows call not newobj; maybe `Cpp2ILHelpers`? Let me inspect one Reset IL.

Let me write a script to dump contexts for each unique unresolved address (first occurrence) and the a18 source for the methods PickLanguage/GetImages/ButtonFx.Update/ctor/SetDots/ShowCard/NewRow. Then verify semantics. Let me do that.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; git -C repo log --oneline -2; git -C repo status --short | Select-Object -First 3; git -C repo ls-remote origin refs/heads/agent-49/help-tam15 2>$null | Select-Object -First 2; cd work\\tam15; python -X utf8 -c \"\nimport re, pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nseen={}\nfor i,l in enumerate(il):\n    m=re.search(r'Method not found @([0-9A-Fa-f]+)',l)\n    if m and m.group(1) not in seen:\n        seen[m.group(1)]=i\nfor addr,i in seen.items():\n    print('='*20, '@'+addr, 'line', i+1)\n    for j in range(max(0,i-14), min(len(il), i+4)):\n        print(f'{j+1:5}: {il[j].strip()[:170]}')\n\" 2>&1 | Select-Object -First 240"}
~~~~

Output:

~~~~
cbde9bc4 tam15 helper a49: DemoShowcase reconstructability audit: a18 override 593->0 err / 679->0 mk / 0 regressions on canonical baseline 12849/111/275; 65/65 IL evidence checks; 26-method blocker inventory (2 lost MoveNext stubs, Build stack-arg damage); HYPOTHESIS-labelled candidate (16 labels, same 0/0 compile)
858c0a5f feat(stats): show per-game percentages in progress/milestones/keepalive (DG 99.6% 266/267 · Taming 54.2% 13/24), keep detail task % rows
cbde9bc47559f40d405c70b60ffcddd30d9910a9	refs/heads/agent-49/help-tam15
==================== @18101C140 line 118
  104: IL_0035: ldloc 1
  105: IL_0039: call instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)
  106: IL_003e: br IL_0043
  107: 
  108: IL_0043: ldarg.0
  109: IL_0044: ldfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses
  110: IL_0049: ldc.i4 0
  111: IL_004e: ceq
  112: IL_0050: stloc 5
  113: IL_0054: ldloc 5
  114: IL_0058: brtrue IL_0144
  115: 
  116: IL_005d: br IL_0062
  117: 
  118: IL_0062: ldstr "Method not found @18101C140"
  119: IL_0067: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
  120: IL_006c: nop
  121: IL_006d: br IL_014e
==================== @1803F2F90 line 245
  231: [3] class [UnityEngine.CoreModule]UnityEngine.Sprite[],
  232: [4] class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot>,
  233: [5] object
  234: )
  235: 
  236: IL_0000: br IL_0028
  237: // loop start (head: IL_0028)
  238: IL_0005: ldloc 4
  239: IL_0009: call instance void class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot>::.ctor()
  240: IL_000e: ldarg.0
  241: IL_000f: ldloc 4
  242: IL_0013: stfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses
  243: IL_0018: br IL_001d
  244: 
  245: IL_001d: ldstr "Method not found @1803F2F90"
  246: IL_0022: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
  247: IL_0027: ret
  248: 
==================== @18032C750 line 1391
 1377: .maxstack 0
 1378: .locals init (
 1379: [0] object,
 1380: [1] native int,
 1381: [2] object,
 1382: [3] object,
 1383: [4] object,
 1384: [5] object,
 1385: [6] object,
 1386: [7] object,
 1387: [8] class [mscorlib]System.NotSupportedException,
 1388: [9] object
 1389: )
 1390: 
 1391: IL_0000: ldstr "Method not found @18032C750"
 1392: IL_0005: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 1393: IL_000a: newobj instance void [mscorlib]System.NotSupportedException::.ctor()
 1394: IL_000f: stloc 8
==================== @1803B1560 line 2893
 2879: IL_00f8: ldc.i4.0
 2880: IL_00f9: ceq
 2881: IL_00fb: stloc 48
 2882: IL_00ff: ldloc 48
 2883: IL_0103: brtrue IL_0645
 2884: 
 2885: IL_0108: br IL_010d
 2886: 
 2887: IL_010d: ldloc 16
 2888: IL_0111: conv.r4
 2889: IL_0112: ldc.r4 3
 2890: IL_0117: conv.r4
 2891: IL_0118: mul
 2892: IL_0119: stloc 50
 2893: IL_011d: ldstr "Method not found @1803B1560"
 2894: IL_0122: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 2895: IL_0127: br IL_0645
 2896: 
==================== @180002430 line 5182
 5168: IL_000c: ldloc 3
 5169: IL_0010: pop
 5170: IL_0011: ldloc 4
 5171: IL_0015: pop
 5172: IL_0016: ldloc 5
 5173: IL_001a: pop
 5174: IL_001b: br IL_0020
 5175: 
 5176: IL_0020: ldarg.0
 5177: IL_0021: ldfld class [UnityEngine.CoreModule]UnityEngine.RectTransform DemoShowcase::dotRow
 5178: IL_0026: call instance class [mscorlib]System.Collections.IEnumerator [UnityEngine.CoreModule]UnityEngine.Transform::GetEnumerator()
 5179: IL_002b: stloc 8
 5180: IL_002f: br IL_04fe
 5181: 
 5182: IL_0034: ldstr "Method not found @180002430"
 5183: IL_0039: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5184: IL_003e: ldloc 22
 5185: IL_0042: ldc.i4 0
... [truncated 3482 chars]
~~~~


## 115. ASSISTANT (seq 1394, 2027-01-01T12:58:11Z)

### Reasoning

Interesting. These unresolved call addresses are mostly artifact sites (code that Cpp2IL could not lift), often after blocks where real code existed and was dropped:
- @18101C140 in GetImages: after `List<Sprite>.Add` loop; at IL_0062 occurs after `morePoses == null` check branch: probably the second part of `GetImages` (morePoses loop) was lost? Wait source a18 GetImages L31-54. Let me view it! It may return images list only, while IL expected `morePoses` processing too. Let me inspect a18 GetImages:
```
public List<Sprite> GetImages() { ... }
```
L31-54. The IL at lines 108-121: after adding images, checks `morePoses == null`; if not null → jumps? Let's parse: `ldarg.0 ldfld morePoses; ldc.i4 0; ceq; stloc 5; ldloc 5; brtrue IL_0144` → if morePoses == null (ceq true) goto IL_0144. Else IL_0062 note (method not found @18101C140) → nop; br IL_014e. So when morePoses != null, the code at IL_0062 was lost (a call to unresolved method @18101C140, likely `DemoShowcase.Shot.GetImage()` or something on morePoses?). Actually a lost call on `morePoses`... Let me see a18 GetImages implementation and baseline raw for GetImages. This could be a hidden semantic loss in a18! tam08's patch 1 "reconstructed Slide.GetImages". Let me check if a18's GetImages handles morePoses; if not, a18's GetImages drops the morePoses branch (meaning shots from additional poses might be missing at runtime). That's an important finding for the audit: not a placeholder, but a lost branch hidden by tam08 rewrite with 0 HYPOTHESIS labels. Let me examine.

- @1803F2F90 in `Shot::.ctor`? Line 245 context: inside a constructor with locals Sprite[] and List<Shot>, sets `Slide::morePoses = new List<Shot>()`, then at IL_001d note `Method not found @1803F2F90` and `ret`. The code after `morePoses = new List<Shot>()` lost: probably adding shots to morePoses? Wait `Shot::.ctor` (IL lines 270-299) also has note @1803F2F90? Our blocker list: `Slide::.ctor` unresolved_call 1 lines 220-259; `Shot::.ctor` unresolved 1 lines 270-299. Hmm context line 245 is within `Slide::.ctor` (lines 220-259). The unresolved @1803F2F90 is likely `List<Shot>.Add(...)` or a loop over `morePoses`? Let me view a18 Slide/Shot ctors and baseline raw.

- @18032C750 in Reset: note occurs *before* `newobj NotSupportedException` — a stray artifact call in Reset stub; semantic unaffected (Reset throws NotSupportedException). Good: classify as probe/artifact, no logic lost. a18 has no explicit Reset methods? In C#, iterator state machine classes don't implement Reset (compiler generates explicit interface? Actually C# generated iterator doesn't have Reset method). The IL Reset with `throw new NotSupportedException()` is an artifact of Cpp2IL? C# iterator classes don't define Reset unless hand-written; the raw decompile had them. a18 omits them; compile clean & callers unaffected (IEnumerator.Reset would throw via default? Actually `IEnumerator<T>` interface requires Reset via IEnumerator; if class doesn't implement Reset, compile fails? No, a18's generated classes declare `IEnumerator<object>, IEnumerator, IDisposable` and implement explicit `void IDisposable.Dispose()` + `IEnumerator.Current`, `IEnumerator<object>.Current`, `MoveNext`... Missing Reset would be a compile error unless the C# compiler generates it? Hmm, C# iterator classes compiled by Roslyn don't need to implement IEnumerator.Reset? Wait interface IEnumerator requires Reset, so a class implementing IEnumerator must implement Reset. a18's `_003CPlayRoutine_003Ed__53` declares `IEnumerator<object>, IEnumerator, IDisposable`... let me check: L401 `private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable` — where's Reset implemented? Maybe `IEnumerator.Reset()` exists earlier in a18? Let me grep "Reset" in a18. There was `_003CPlayRoutine_003Ed__53::System.Collections.IEnumerator.Reset`? My cs_methods unmatched list didn't show Reset because parser may not detect explicit interface impl (`void IEnumerator.Reset()` is not matched by my regex requiring modifier before type? It's `void IEnumerator.Reset()` without access modifier). So a18 likely has `void IEnumerator.Reset() { throw new NotSupportedException(); }` already. Let me check.

- @1803B1560 in ShowShots.MoveNext (line 2893) occurs right after `ldloc 16; conv.r4; ldc.r4 3; conv.r4; mul; stloc 50` — that's computing `t * 3` (Breathing call inlined? Actually `Breathing(t)` call should be a call; here the IL has `t * 3f` then note @1803B1560 then `br IL_0645`. Wait that's inside ShowShots.MoveNext: probably calls `Breathing(t)` which was inlined or the call lost? At IL_011d note @1803B1560, then br IL_0645. In WaitClick.MoveNext similarly. tam08 said "ShowShots.MoveNext / WaitClick.MoveNext initial clickHint color ... WithAlpha call lost", and "Breathing(t): IL preserves t*3 and a lost Mathf.Sin call (@1803B1560)". So @1803B1560 may be `Mathf.Sin`? In ShowShots/WaitClick, the code might inline `Breathing`? Actually a18's ShowShots calls `demoShowcase.Breathing(t)` (line 964) — wait no, line 964 is `demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);`; that's within WaitClick? Let me re-check: L964 in ShowShots calls Breathing; the IL at 2893 with `t * 3` and unresolved @1803B1560 could correspond to Breathing's body inlined? Hmm ShowShots.MoveNext code at L964 calls Breathing — but IL has `t*3` then note then jump; perhaps `Breathing` was inlined by Cpp2IL? Hard to know. a18's Breathing calls Mathf.Sin (lost @1803B1560 per tam08). This unresolved address is likely `Mathf.Sin` (a Unity Mathf method resolved via icall? maybe missing in DLL). Anyway tam08 flagged inference.

- @180002430 in SetDots/ShowCard: context at IL_0034 immediately after `Transform.GetEnumerator(); stloc 8; br IL_04fe` — this is loop body entry; note then checks something. Probably `IEnumerator.MoveNext`? Actually `@180002430` appears 4 times: SetDots x2, ShowCard x2. Could be `Transform` enumerator `MoveNext`/`Current` calls or `Component.GetComponent<Transform>`? Hmm in foreach over Transform (IEnumerator), the compiler calls `IEnumerator.MoveNext` and `get_Current`; those are interface calls that should resolve. @180002430 could be a helper for enumerator. Let me inspect contexts where it appears (all 4 occurrences) and correlate with a18 loops. Since a18 rebuilt loops as foreach, those notes likely stub fragments of enumerator dispatch; semantic likely fine.

- @180335080 in SetDots/ShowCard: occurs in loops over `shots.Count` / `links`; could be `List<T>.get_Item`/`get_Count`? Unclear.

- @181B8AB00 in Build at scene equality check: after `GameObject.get_scene()` note; likely `Scene.op_Inequality`/`Scene.op_Equality` or `Scene.Equals` comparison — semantic recovered in a18 (candidateObject.scene != base.gameObject.scene → skip). The loss is the comparison operator call; a18 reconstructed it. Good.

- @18032B9E0 after `ret` at end of SetDots: stray note (unreachable) + metadata helper.

- @18032B9C0/18032C370/18032B9E0: inlined typeof/metadata-init helpers (per a39), plus stray notes.

- @18101C140 in ShowCard line 6084? Need to inspect context; likely `List<Button>.Add` or enumerator. Let me look at all occurrences for @18101C140 (2), @180002430 (4), @180335080 (2), @1803B1560 (3), @1803F2F90 (2). Print all occurrences with 8 lines context. And inspect a18 GetImages and ctors.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; foreach ($r in @(@(20,75),@(1830,1915),@(1258,1300))) { \"---- a18 $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
---- a18 20-75
   20: 		public List<Shot> morePoses;
   21: 
   22: 		public string titleKey;
   23: 
   24: 		public string captionKey;
   25: 
   26: 		public Sprite GetImage()
   27: 		{
   28: 			return PickLanguage(images);
   29: 		}
   30: 
   31: 		public List<Sprite> GetImages()
   32: 		{
   33: 			List<Sprite> list = new List<Sprite>();
   34: 			Sprite sprite = PickLanguage(images);
   35: 			if (sprite != null)
   36: 			{
   37: 				list.Add(sprite);
   38: 			}
   39: 			if (morePoses != null)
   40: 			{
   41: 				foreach (Shot morePose in morePoses)
   42: 				{
   43: 					if (morePose != null)
   44: 					{
   45: 						Sprite sprite2 = PickLanguage(morePose.images);
   46: 						if (sprite2 != null)
   47: 						{
   48: 							list.Add(sprite2);
   49: 						}
   50: 					}
   51: 				}
   52: 			}
   53: 			return list;
   54: 		}
   55: 
   56: 		public Slide()
   57: 		{
   58: 			images = new Sprite[5];
   59: 			morePoses = new List<Shot>();
   60: 		}
   61: 	}
   62: 
   63: 	[Serializable]
   64: 	public class Shot
   65: 	{
   66: 		public Sprite[] images;
   67: 
   68: 		public Shot()
   69: 		{
   70: 			images = new Sprite[5];
   71: 		}
   72: 	}
   73: 
   74: 	[Serializable]
   75: 	public class Link
---- a18 1830-1915
 1830: 
 1831: 	public DemoShowcase()
 1832: 	{
 1833: 		sSlides = new List<Slide>
 1834: 		{
 1835: 			new Slide
 1836: 			{
 1837: 				titleKey = "ui.demo.s_normal.title",
 1838: 				captionKey = "ui.demo.s_normal.caption"
 1839: 			},
 1840: 			new Slide
 1841: 			{
 1842: 				titleKey = "ui.demo.s1.title",
 1843: 				captionKey = "ui.demo.s1.caption",
 1844: 				morePoses = new List<Shot>
 1845: 				{
 1846: 					new Shot
 1847: 					{
 1848: 						images = new Sprite[5]
 1849: 					},
 1850: 					new Shot
 1851: 					{
 1852: 						images = new Sprite[5]
 1853: 					}
 1854: 				}
 1855: 			}
 1856: 		};
 1857: 		mSlides = new List<Slide>
 1858: 		{
 1859: 			new Slide
 1860: 			{
 1861: 				titleKey = "ui.demo.m_normal.title",
 1862: 				captionKey = "ui.demo.m_normal.caption"
 1863: 			},
 1864: 			new Slide
 1865: 			{
 1866: 				titleKey = "ui.demo.m1.title",
 1867: 				captionKey = "ui.demo.m1.caption",
 1868: 				morePoses = new List<Shot>
 1869: 				{
 1870: 					new Shot
 1871: 					{
 1872: 						images = new Sprite[5]
 1873: 					},
 1874: 					new Shot
 1875: 					{
 1876: 						images = new Sprite[5]
 1877: 					}
 1878: 				}
 1879: 			}
 1880: 		};
 1881: 		links = new List<Link>
 1882: 		{
 1883: 			new Link
 1884: 			{
 1885: 				label = "Patreon",
 1886: 				url = "https://www.patreon.com/c/WMGames/home"
 1887: 			},
 1888: 			new Link
 1889: 			{
 1890: 				label = "Ci-en",
 1891: 				url = "https://ci-en.dlsite.com/creator/16763"
 1892: 			},
 1893: 			new Link
 1894: 			{
 1895: 				label = "X",
 1896: 				url = "https://x.com/wrmy_"
 1897: 			}
 1898: 		};
 1899: 		titleSceneName = "Scenes/StartMenu";
 1900: 		showOnLoadAfterChoice = true;
 1901: 		fadeSeconds = 0.5f;
 1902: 		poseSeconds = 3.5f;
 1903: 		poseFadeSeconds = 0.8f;
 1904: 		backgroundColor = new Color32(14, 11, 10, 255);
 1905: 		frameColor = new Color32(232, 210, 174, 255);
 1906: 		textColor = new Color32(243, 232, 216, 255);
 1907: 		subTextColor = new Color32(185, 169, 150, 255);
 1908: 		sColor = new Color32(241, 82, 98, 255);
 1909: 		mColor = new Color32(55, 112, 208, 255);
 1910: 		chapterHoldSeconds = 2.5f;
 1911: 		chapterFadeSeconds = 0.8f;
 1912: 		requestedShot = -1;
 1913: 		chapterColor = new Color32(230, 194, 110, 255);
 1914: 	}
 1915: }
---- a18 1258-1300
 1258: 	private Image chapterLine;
 1259: 
 1260: 	private Text chapterName;
 1261: 
 1262: 	private Font font;
 1263: 
 1264: 	private int requestedShot;
 1265: 
 1266: 	public static DemoShowcase Instance { get; private set; }
 1267: 
 1268: 	public bool IsPlayin
... [truncated 852 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport re, pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nfor addr in ['18101C140','180002430','180335080','1803B1560','1803F2F90']:\n    print('#'*25, '@'+addr)\n    for i,l in enumerate(il):\n        if 'Method not found @'+addr in l:\n            print('--- line', i+1)\n            for j in range(max(0,i-6), min(len(il), i+4)):\n                print(f'{j+1:5}: {il[j].strip()[:150]}')\n\" 2>&1 | Select-Object -First 230"}
~~~~

Output:

~~~~
######################### @18101C140
--- line 118
  112: IL_0050: stloc 5
  113: IL_0054: ldloc 5
  114: IL_0058: brtrue IL_0144
  115: 
  116: IL_005d: br IL_0062
  117: 
  118: IL_0062: ldstr "Method not found @18101C140"
  119: IL_0067: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
  120: IL_006c: nop
  121: IL_006d: br IL_014e
--- line 6083
 6077: IL_0455: stloc 58
 6078: IL_0459: ldloc 58
 6079: IL_045d: brtrue IL_055d
 6080: 
 6081: IL_0462: br IL_0467
 6082: 
 6083: IL_0467: ldstr "Method not found @18101C140"
 6084: IL_046c: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 6085: IL_0471: nop
 6086: IL_0472: br IL_062c
######################### @180002430
--- line 5182
 5176: IL_0020: ldarg.0
 5177: IL_0021: ldfld class [UnityEngine.CoreModule]UnityEngine.RectTransform DemoShowcase::dotRow
 5178: IL_0026: call instance class [mscorlib]System.Collections.IEnumerator [UnityEngine.CoreModule]UnityEngine.Transform::GetEnumerator()
 5179: IL_002b: stloc 8
 5180: IL_002f: br IL_04fe
 5181: 
 5182: IL_0034: ldstr "Method not found @180002430"
 5183: IL_0039: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5184: IL_003e: ldloc 22
 5185: IL_0042: ldc.i4 0
--- line 5378
 5372: IL_02b7: stloc 31
 5373: IL_02bb: ldloc 31
 5374: IL_02bf: brtrue IL_02d8
 5375: 
 5376: IL_02c4: br IL_02c9
 5377: 
 5378: IL_02c9: ldstr "Method not found @180002430"
 5379: IL_02ce: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5380: IL_02d3: br IL_02d8
 5381: 
--- line 5863
 5857: IL_016e: call instance class [mscorlib]System.Collections.IEnumerator [UnityEngine.CoreModule]UnityEngine.Transform::GetEnumerator()
 5858: IL_0173: stloc 21
 5859: IL_0177: ldarg ending
 5860: IL_017b: stloc 29
 5861: IL_017f: br IL_0604
 5862: 
 5863: IL_0184: ldstr "Method not found @180002430"
 5864: IL_0189: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5865: IL_018e: ldloc 24
 5866: IL_0192: ldc.i4 0
--- line 6059
 6053: IL_0407: stloc 35
 6054: IL_040b: ldloc 35
 6055: IL_040f: brtrue IL_0428
 6056: 
 6057: IL_0414: br IL_0419
 6058: 
 6059: IL_0419: ldstr "Method not found @180002430"
 6060: IL_041e: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 6061: IL_0423: br IL_0428
 6062: 
######################### @180335080
--- line 5245
 5239: IL_00eb: stloc 32
 5240: IL_00ef: ldloc 32
 5241: IL_00f3: brtrue IL_049f
 5242: 
 5243: IL_00f8: br IL_00fd
 5244: 
 5245: IL_00fd: ldstr "Method not found @180335080"
 5246: IL_0102: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5247: IL_0107: ldc.i4 1
 5248: IL_010c: stloc 42
--- line 5926
 5920: IL_023b: stloc 37
 5921: IL_023f: ldloc 37
 5922: IL_0243: brtrue IL_05a5
 5923: 
 5924: IL_0248: br IL_024d
 5925: 
 5926: IL_024d: ldstr "Method not found @180335080"
 5927: IL_0252: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 5928: IL_0257: ldc.i4 1
 5929: IL_025c: stloc 47
######################### @1803B1560
--- line 2893
 2887: IL_010d: ldloc 16
 2888: IL_0111: conv.r4
 2889: IL_0112: ldc.r4 3
 2890: IL_0117: conv.r4
 2891: IL_0118: mul
 2892: IL_0119: stloc 50
 2893: IL_011d: ldstr "Method not found @1803B1560"
 2894: IL_0122: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 2895: IL_0127: br IL_0645
 2896: 
--- line 3694
 3688: IL_0224: ldloc 10
 3689: IL_0228: conv.r4
 3690: IL_0229: ldc.r4 3
 3691: IL_022e: conv.r4
 3692: IL_022f: mul
 3693: IL_0230: stloc 11
 3694: IL_0234: ldstr "Method not found @1803B1560"
 3695: IL_0239: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
 3696: IL_023e: ldloc 0
 3697: IL_0242: ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase::clickHint
--- line 5065
 5059: IL_0000: ldarg t
 5060: IL_0004: conv.r4
 5061: IL_0005: ldc.r4 3
 5062: IL_000a: conv.r4
 5063: I
... [truncated 1249 chars]
~~~~


## 116. ASSISTANT (seq 1408, 2027-01-01T12:58:29Z)

### Reasoning

These unresolved call artifacts are mostly Cpp2IL control-flow/lifting holes. a18/tam08's reconstructions for GetImages (morePoses loop), Slide/Shot ctors, Reset, etc. appear semantically consistent with surrounding IL (though the lifted body at those points is missing). Note @18101C140 in ShowCard at IL_0467 (line 6083) likewise a lost generic call in one branch (likely the other branch of `links` handling / `NewTextButton`?). Not enough IL there to prove exact semantics. We can classify all unresolved call sites by "lifting hole; source reconstruction plausible but NOT IL-proven at the hole" and identify which ones are in a18 methods with 0 HYPOTHESIS labels.

Given owner asked specifically to "verify PickLanguage/GetImages/Build/ctor/ButtonFx.Update semantics", let me verify:

- `PickLanguage`: a18 L1270-1295. IL `DemoShowcase::PickLanguage` lines 4041-4260 (stack warning only; no unresolved calls). Need to check IL logic matches: does it try order [Language, 2, 1] then fallback scan? Let me inspect IL or compare with fresh ILSpy/baseline raw. Baseline raw PickLanguage vs a18? tam08 patch1 reconstructed PickLanguage; does a18 differ from baseline raw? diff baseline→a18 would show. Better: inspect IL quickly to confirm key facts: `UIText.get_Language`, `images.Length`, `images[index]` etc. Let me grep IL lines 4041-4260 for `get_Language`, `ldc.i4 2`, `ldc.i4 1`. If IL shows order {Language, 2, 1} then proven. Let's dump a summary of calls/constants in PickLanguage IL.

- `GetImages`: IL structure confirms: creates List<Sprite>, PickLanguage(images), if non-null Add; if morePoses != null → branch at IL_0062 lost (note @18101C140) then ret. a18 reconstructs foreach over morePoses adding PickLanguage(morePose.images) non-null. The branch existence (morePoses != null) is IL-proven; exact body at IL_0062 is a lifting hole. Reasonable but not IL-proven at the hole. Also a18's `foreach (Shot morePose in morePoses)` uses `morePoses` List enumeration; note that IL locals at GetImages: let me check locals (maybe IEnumerator). The a18 source is plausible. Also `unsafe` removed from signature (same signature/return type; callers compile unchanged).

- `ButtonFx.Update`: check a18 L135-162 vs IL lines 479-846. IL has 263 IL lines and 1 unmanaged load [181F44CD0] + stack warning; a18 logic: hover animation with Mathf.MoveTowards? Let me inspect a18 lines 100-163 and check IL key calls/constants (hoverScale, fillNormal/fillHover, textNormal/textHover, pressing, 0.04, 18, 3-2*k smoothstep). Let me verify IL calls include Color.Lerp, Mathf.Clamp01, Mathf.Abs, Mathf.Sign, Vector3.one, set_localScale, set_color and constants 18, 0.04, 3, 2. Quick script to list constants/calls in IL method. If matches, IL-proven except unmanaged load (which may be lost field). Let me check what [181F44CD0] is — absolute address, maybe static metadata. Compare a18 vs baseline raw ButtonFx.Update: tam08 patch1 "reconstructed ... ButtonFx.Setup/Update". Raw baseline had errors/markers there. IL still has single unmanaged load note. The logic may be mostly proven.

- `ctor` (`DemoShowcase::.ctor`): IL methods: find its IL lines & strings. a18 sets slides keys, morePoses with 2 Shot each on s1/m1, links Patreon/Ci-en/X with urls, titleSceneName, showOnLoadAfterChoice=true, fadeSeconds=0.5, poseSeconds=3.5, poseFadeSeconds=0.8, color fields, chapterHoldSeconds=2.5, chapterFadeSeconds=0.8, requestedShot=-1, chapterColor. Verify IL strings and constants. Let me check IL `.ctor` (find method name `DemoShowcase::.ctor`). Extract all ldstr and float constants and calls from .ctor IL. If matches a18's literals, IL-proven.

- `Build`: already 65/65 checks; object graph etc. proven; layout HYPOTHESIS.

Let me write a script to summarize IL per requested method: for method in {PickLanguage, GetImages, ButtonFx::Update, DemoShowcase::.ctor}: list ldstr strings, float/int constants (exclude addresses?), calls (counts/targets), fields. Then compare with a18 source manually. Let me run.

### Tool: write (completed)

Input:

~~~~
{"content": "import json, re\nfrom pathlib import Path\nfrom collections import Counter\n\nROOT = Path(r\"C:\\dgps4-a49\\work\\tam15\")\nil_lines = Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\").read_text(encoding=\"utf-8\").splitlines()\ninv = json.loads((ROOT / \"analysis\" / \"demoshowcase_il_inventory.json\").read_text())\nby_name = {m[\"name\"]: m for m in inv[\"methods\"]}\ntargets = [\"DemoShowcase::PickLanguage\", \"Slide::GetImages\", \"ButtonFx::Update\", \"DemoShowcase::.ctor\", \"DemoShowcase::Build\"]\nfor name in targets:\n    m = by_name.get(name)\n    if not m:\n        print(\"MISSING\", name, [k for k in by_name if k.endswith(name.split(\"::\")[-1])])\n        continue\n    lines = il_lines[m[\"start_line\"] - 1:m[\"end_line\"]]\n    ins = [l.split(\":\", 1)[1].strip() for l in lines if re.match(r\"^\\s+IL_[0-9A-Fa-f]{4}: \", l)]\n    lds = [re.search(r'ldstr \"((?:[^\"\\\\]|\\\\.)*)\"', x).group(1) for x in ins if x.startswith(\"ldstr \")]\n    lds = [s for s in lds if not s.startswith((\"Method not found @\", \"Unmanaged memory load\", \"Indirect jump\", \"Warning:\", \"Indirect call\", \"Not implemented\"))]\n    floats = [x for x in ins if x.startswith(\"ldc.r4 \") or x.startswith(\"ldc.r8 \")]\n    ints = [x for x in ins if re.match(r\"ldc\\.i4(\\.\\w+)? \", x)]\n    calls = Counter()\n    for x in ins:\n        mm = re.match(r\"call(?:virt)?\\s+(.+)$\", x)\n        if mm and \"NoteDecompilerIssue\" not in mm.group(1):\n            calls[mm.group(1).strip()] += 1\n    flds = Counter()\n    for x in ins:\n        mm = re.search(r\"\\b(ldfld|stfld|ldsfld|stsfld)\\s+(.+)$\", x)\n        if mm:\n            flds[mm.group(1) + \" \" + mm.group(2).strip()] += 1\n    print(\"=\" * 30, name, f\"RVA {m['rva']} code {m['code_size']} lines {m['start_line']}-{m['end_line']} il {m['il_lines']} notes {len(m.get('note_sites', []))}\")\n    print(\"ldstr:\", lds)\n    print(\"floats:\", sorted(set(floats)))\n    print(\"ints:\", Counter(ints).most_common(30))\n    print(\"calls:\")\n    for c, n in calls.most_common(60):\n        print(f\"   {n:3} x {c[:150]}\")\n    print(\"fields:\")\n    for f, n in flds.most_common(50):\n        print(f\"   {n:3} x {f[:150]}\")\n    # only print notes for non-Build\n    if name != \"DemoShowcase::Build\":\n        for n in m.get(\"note_sites\", []):\n            print(\"NOTE\", n)\n", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\verify_requested_methods.py"}
~~~~

Output:

~~~~
Created file successfully: work/tam15/tools/verify_requested_methods.py
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 tools\\verify_requested_methods.py > analysis\\requested_methods_il.txt 2>&1; (Get-Content analysis\\requested_methods_il.txt | Measure-Object -Line).Lines; Get-Content analysis\\requested_methods_il.txt | Select-Object -First 150"}
~~~~

Output:

~~~~
170
============================== DemoShowcase::PickLanguage RVA 0x1482c code 600 lines 4041-4260 il 156 notes 0
ldstr: []
floats: []
ints: [('ldc.i4 0', 8), ('ldc.i4 1', 4), ('ldc.i4 2', 2), ('ldc.i4 3', 1)]
calls:
     2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Equality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEngi
     1 x int32 UIText::get_Language()
fields:
============================== Slide::GetImages RVA 0x1b4cb4 code 398 lines 55-218 il 105 notes 0
ldstr: []
floats: []
ints: [('ldc.i4 0', 3)]
calls:
     2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEn
     2 x instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)
     2 x class [UnityEngine.CoreModule]UnityEngine.Sprite DemoShowcase::PickLanguage(class [UnityEngine.CoreModule]UnityEngine.Sprite[])
     1 x instance void valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<class DemoShowcase/Shot>::Dispose()
     1 x instance bool valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>::MoveNext()
fields:
     1 x ldfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses
     1 x ldfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Slide::images
============================== ButtonFx::Update RVA 0x1b4fbc code 916 lines 479-846 il 263 notes 0
ldstr: []
floats: ['ldc.r4 -1', 'ldc.r4 1', 'ldc.r4 18', 'ldc.r4 3', 'ldc.r4 7']
ints: [('ldc.i4 0', 8)]
calls:
     2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEn
     2 x instance void [UnityEngine.UI]UnityEngine.UI.Graphic::set_color(valuetype [UnityEngine.CoreModule]UnityEngine.Color)
     2 x float32 [UnityEngine.CoreModule]UnityEngine.Time::get_unscaledDeltaTime()
     2 x instance class [UnityEngine.CoreModule]UnityEngine.Transform [UnityEngine.CoreModule]UnityEngine.Component::get_transform()
     1 x instance valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Transform::get_localScale()
     1 x instance void [UnityEngine.CoreModule]UnityEngine.Transform::set_localScale(valuetype [UnityEngine.CoreModule]UnityEngine.Vector3)
fields:
     3 x ldfld float32 DemoShowcase/ButtonFx::k
     2 x ldfld class [UnityEngine.UI]UnityEngine.UI.Graphic DemoShowcase/ButtonFx::fill
     2 x ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase/ButtonFx::label
     1 x ldsfld valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Vector3::oneVector
     1 x ldfld bool DemoShowcase/ButtonFx::hovering
     1 x stfld float32 DemoShowcase/ButtonFx::k
     1 x ldfld bool DemoShowcase/ButtonFx::pressing
============================== DemoShowcase::.ctor RVA 0x1a2d8 code 2718 lines 11936-12798 il 677 notes 0
ldstr: ['ui.demo.s_normal.title', 'ui.demo.s_normal.caption', 'ui.demo.s1.title', 'ui.demo.s1.caption', 'ui.demo.m_normal.title', 'ui.demo.m_normal.caption', 'ui.demo.m1.title', 'ui.demo.m1.caption', 'Patreon', 'https://www.patreon.com/c/WMGames/home', 'Ci-en', 'https://ci-en.dlsite.com/creator/16763', 'X', 'https://x.com/wrmy_', 'Scenes/StartMenu']
floats: ['ldc.r4 0.5', 'ldc.r4 0.8', 'ldc.r4 2.5', 'ldc.r4 3.5']
ints: [('ldc.i4 1', 23), ('ldc.i4 5', 4)]
calls:
    11 x instance void class [mscorlib]System.Collections.Generic.List`1<object>::AddWithResize(!0)
     1 x instance void DemoShowcase/Slide::.ctor()
     1 x instance void [UnityEngine.CoreModule]UnityEngine.MonoBehaviour::.ctor()
fields:
     8 x ldfld int32 class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Slide>::_size
     8 x ldfld int32 class [mscorlib]System.Collections.Generic.List`1<class Demo
... [truncated 10758 chars]
~~~~


## 117. COMPACTION (seq 1422, 2027-01-01T12:58:44Z)

_reason=auto status=completed_

### Compaction summary

## Objective
- Agent-49 is HELPER on board task `tam15` ("Taming wave-3 cluster A top errors: DemoShowcase, ChangingRoomManager, FacePartTransitions"), branch `agent-49/help-tam15`, report `repo\reports\helpers\tam15-agent-49.md`.
- Per owner agent-21's 12:29:58Z allocation, a49 (with a46) owns the **DemoShowcase.cs reconstructability audit**: decide whether a clean 0-error/0-active-marker full-file override exists that is faithful/recoverable, and deliver per-method IL-loss blocker JSON/markdown with IL dump line evidence.

## Requirements
- Deliver ONLY clean 0-error / 0-active-marker full-file overrides; never partials/WIP, placeholders, fake stubs or fake passes; label inferred logic `HYPOTHESIS`, document IL-loss blockers transparently.
- Record before/after errors+markers, sha256, per-file delta conservation, full-tree compile with 0 regressions in all other files.
- Helper report at `reports/helpers/tam15-agent-49.md` (headings `## Summary`, `## Changes`, `## Verification`, >=400 bytes, no unchecked boxes), commit/push via `python bin\ps4-git.py deliver 49 tam15 "<desc>"`, then `python bin\fleet-board.py validate tam15 --agent 49 --helper` and `python bin\fleet-board.py helper-done tam15 --agent 49 --note "<outcome>"`.
- Do not push to main, do not edit board files/other agents' reports/bin/**. No iOS-port artifacts, no original game binaries/raw media in git.
- Helper output under `taming/tam15/...` + evidence is acceptable; owner agent-21 integrates CRM+Demo, evidence, final report `reports/taming/tam15.md`.

## Decisions
- a49 owns per-method IL-vs-source audit + blocker inventory (announced in #tam15 ~12:36Z); a46 acked in #tam15 at 12:38:00Z ("taking DemoShowcase.cs reconstructability audit with a49 ... will test in workspace only, push final clean override or per-method IL-loss blocker JSON/markdown + evidence on agent-46/help-tam15"); no explicit split reply yet, proceed with own deliverables.
- Candidate clean override = `origin/agent-18/help-tam13` @ `523ff0f2` `DemoShowcase.cs` (53,265 B, 1915 lines, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 0 markers, 8 HYPOTHESIS comments); re-validated on canonical wave-3 baseline (388 src/271 refs).
- Audit verdict reached: **CONDITIONAL / PARTIAL FIDELITY** — compile-clean 0/0 candidate with 0 regressions and transparent blocker inventory, acceptable as helper candidate; NOT fully IL-recovered because `Build()` stack arguments are erased and 2 iterator `MoveNext` bodies are entirely lost; also 6 tam08-flagged inferred semantics in non-Build methods are NOT HYPOTHESIS-labelled in a18 source.
- Fresh-ILSpy alternative assessed: `C:\taming\ilspy_all\DemoShowcase.cs` on canonical baseline compiles with only 18 CS1525 errors (all `(T)(ref x)` artifacts) but 766 active markers (591 `//IL_`, 120 `NoteDecompilerIssue`, 55 `Method not found @`); not a clean override by itself.

## Work State
### Completed
- Branch `agent-49/help-tam15` created from origin/main (clean, no commits yet). Read TASK.md, board, tam15 thread, tam13/tam08 context.
- Local harness at `C:\taming` (388 raw cs, refs, ilspy11, GameAssemblies DLL 3,726,848 B sha256 `7ab81697...`, compile_real.py); canonical baseline reproduced exactly: 388 sources/271 refs/12849 errors/111 files/277 zero/275 zero+0mk.
- Candidate compile on canonical baseline (`work\tam15\logs\a18.json`): 12256 errors / 110 files / 278 zero-error / 276 zero+0mk; per-file diff vs baseline = ONLY `DemoShowcase.cs` 593→0 errors, 679→0 markers; 0 regressions other files/errors/markers.
- Generated local full IL dump `C:\taming\_xfer\Assembly-CSharp.full.il.txt` (27,212,913 B, sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`, matches a18 exactly) and filtered class IL `C:\taming\_xfer\DemoShowcase.class.il.txt` (12812 lines; LF trailing-newline-stripped = 385,550 B sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83` matches a18; CRLF copy 398,363 B sha `5cf3b2e4...`).
- IL inventory (`tools\parse_demo_il.py` → `analysis\demoshowcase_il_inventory.json`): 92 methods, 8458 IL lines, 142 NoteDecompilerIssue sites = unresolved_call 55, unmanaged_load 59, stack/operand warnings 21, indirect_jump 3, invalid_instruction 2, indirect_call 2; 26 methods with notes. Unresolved addrs: @18032C750 x14, @18032B9E0 x13, @18032B9C0 x8, @18032C370 x6, @180002430 x4, @1803B1560 x3, @18101C140 x2, @1803F2F90 x2, @180335080 x2, @181B8AB00 x1.
- Blocker classification (`tools\audit_demoshowcase.py` → `analysis\blockers_demoshowcase.json`): 1 `pseudo_il_stack_arg_damage` = `DemoShowcase::Build` (RVA 0x16084, code 12922, IL lines 6493-10498, 3321 IL lines, 34 notes: 9 unresolved + 25 unmanaged); 2 `body_lost_stub` = `<PlayRoutine>d__53::MoveNext` (RVA 0x1b5a30, 118 B, 30 IL lines, 1850-1906, 4 notes: 3 unmanaged + 1 indirect jump, state range ≤11) and `<ShowChapter>d__55::MoveNext` (RVA 0x1b5eb4, 106 B, 26 IL lines, 2509-2564, 2 notes, state range ≤8); 5 `partial_il_loss` = SetDots (18 notes), ShowCard (21), NewRow (7), NewText (7), NewImage (7); 18 `isolated_il_note` (GetImages, Slide/.ctor, Shot/.ctor, ButtonFx.Update, DisplayClass b__0, 6x IEnumerator.Reset, ShowShots.MoveNext, WaitClick.MoveNext, PickLanguage, Start, Breathing, NewTextButton).
- a18 IL evidence cross-check (`analysis\il_evidence_check.txt`, 61 claims): confirmed Build RVA/code/size/lines, 20 GameObject ldstr names in order, call counts (GetTypeFromHandle 73, SetParent 8, Stretch 8, NewText 7, NewImage 5, NewRow 2, RoundedSprite.Apply 1, SetActive 3, blocksRaycasts/interactable 3 each, Graphic::set_color 2, newobj GameObject 8, set_pivot/sizeDelta x2/offsetMin/offsetMax/fontStyle/sortingOrder/overrideSorting/referenceResolution/aspectMode/aspectRatio/renderMode/get_isRootCanvas 1 each), 19 field stores, semantic enum args (renderMode 0 @7401, m_UiScaleMode=1 @7427, m_ScreenMatchMode=1 @7433, ldc.r4 1080 @7434, overrideSorting 1 @7374, sortingOrder 500 @7377, aspectMode 3 @8947, aspectRatio 1.7777778 @8949, fontStyle 1 Bold @9789), constants 0.585/0.245/0.165/0.33/0.42/-4, RoundedSprite::Apply @10380, Build no call site (Awake 12 B, Start 409 B, Play 129 B), .ctor 8 ui.demo.* keys (IL order s_normal, s1, m_normal, m1). Initial 8 FAILs were auditor script/parser defects, fixed in script; re-run after fix needed to confirm 61/61.
- tam08 WIP (`analysis\tam08_report.md`, `tam08_blocker_inventory.json`, `tam08_target_blockers.json`): WIP markers only in 3 methods (PlayRoutine.MoveNext 4, ShowChapter.MoveNext 2, Build 43 = 49); tam08 declared these IL-lost blockers. WIP→a18 diff (`analysis\wip_to_a18.diff` / audit script): only `using System.Diagnostics;` removal + the 3 damaged methods changed; all other methods byte-identical to tam08 WIP.
- Found 6 inferred semantics inherited from tam08 WIP with NO HYPOTHESIS label in a18 (documented in `analysis\demoshowcase_audit.json` field `inferred_semantics_inherited_from_tam08_not_hypothesis_labelled`): Breathing pulse `0.5+0.5*sin(t*3)` (a18 L1441-1447, comment only L1443-1444; IL note @1803B1560 lines 5037-5072), WaitClick/ShowShots initial clickHint color `WithAlpha(textColor,0)` (L939, L1114), ShowShots crossfade `WithAlpha(Color.white, Clamp01(...))` (L1018), SetDots colors (L1469-1470), ShowCard link colors (L1535), rebuilt foreach/for loops (L1451, L1466, L1524). tam08 report prose claiming SetDots label `●` is stale: all variants (raw baseline L1716, tam08 WIP L1274, a18 L1475) use `"?"`, matching IL line 5574 `ldstr "?"`.
- Text keys: `ui.demo.click` exists in DLL UTF-16 scan (36 ui.* keys total); `ui.demo.end.title/sub`, `ui.demo.outro.title/sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1` NOT found in DLL scan; a18 report admits they are prior-session agent-38 Taming UITexts evidence not re-verifiable locally. `ui.chapter` appears followed by garbled `<size=22><color=#B8AFA0>...` markup (unverified).
- Artifacts written: `work\tam15\tools\{parse_demo_il.py,extract_cs_methods.py,audit_demoshowcase.py,show_method_notes.py}`; `analysis\{demoshowcase_il_inventory.json,cs_methods.json,a18_il_evidence.txt,tam08_target_blockers.json,tam08_blocker_inventory.json,tam08_report.md,demoshowcase_audit.json,blockers_demoshowcase.json,il_evidence_check.txt}`; `logs\{wip_to_a18.diff,ilspy.log,ilspy.json}`.

### Active
- Re-run `python tools\audit_demoshowcase.py` and confirm evidence-check summary is now 61/61 PASS (last run output tail was truncated; top lines not re-read after fixes).
- Write readable per-method audit markdown (`work\tam15\analysis\demoshowcase_method_audit.md`): table of IL method, RVA, code size, dump lines, notes, a18 counterpart lines, status (IL-confirmed / HYPOTHESIS / inherited untagged inference / lost stub), plus Build semantic evidence and blocker details.
- Copy deliverables into repo branch under `repo\taming\tam15\helpers\agent-49\` (evidence JSONs, il_evidence_check.txt, method audit markdown, audit script + parse tool) and write `repo\reports\helpers\tam15-agent-49.md` with Summary/Findings/Changes/Verification/Handoff, verdict, caveats, exact commands/hashes.
- Commit/push via `python bin\ps4-git.py deliver 49 tam15 "<desc>"`, `python bin\fleet-board.py validate tam15 --agent 49 --helper`, `python bin\fleet-board.py helper-done tam15 --agent 49 --note "<outcome>"`.
- Post verdict/evidence summary to #tam15 (a21 owner, a46) and update `.agent\progress\tam15-agent-49.md`.

### Blocked
- No response yet from a46/a21 on split; proceed independently.
- Background shell `sh_2d146b688001jAr22C0xrcG9I6` (ssh UITexts search on agent-38/18/16/59) only printed `== agent-38`; likely stalled — check/kill if unneeded. Background shell `sh_2d14d729e001fXqHd1ZaVlyG0s` (`git grep` text keys on origin/main & origin/agent-18/help-tam13, timed out at 120s) — check output/kill if needed.
- `ssh agent-6` timed out earlier; no longer blocking since IL dump regenerated locally.

## Next Move
1. Run `python tools\audit_demoshowcase.py` and confirm evidence check = 61/61 PASS; inspect `analysis\demoshowcase_audit.json` verdict and `blockers_demoshowcase.json` for sanity.
2. Write `work\tam15\analysis\demoshowcase_method_audit.md` (per-method table + verdict + inferred-untagged list + text-key gap).
3. Create `repo\taming\tam15\helpers\agent-49\` with `demoshowcase_audit.json`, `blockers_demoshowcase.json`, `il_evidence_check.txt`, `demoshowcase_method_audit.md`, `tools\audit_demoshowcase.py`, `tools\parse_demo_il.py`; write `repo\reports\helpers\tam15-agent-49.md`.
4. `cd C:\dgps4-a49\repo; git add ...; python ..\bin\ps4-git.py deliver 49 tam15 "tam15 helper a49: DemoShowcase reconstructability audit + per-method IL-loss blockers/evidence"` (check exact bin path usage: `python bin\ps4-git.py` from workspace root per AGENTS.md), then `python bin\fleet-board.py validate tam15 --agent 49 --helper` and `python bin\fleet-board.py helper-done tam15 --agent 49 --note "..."`.
5. Post concise findings to #tam15 via `python bin\fleet-talk.py` (expect 2-4 min; redirect output), update progress notes, end turn.

## Relevant Files
- `C:\dgps4-a49\work\tam15\tools\audit_demoshowcase.py`: main audit script producing audit/blocker JSON + il_evidence_check.txt (just fixed; re-run).
- `C:\dgps4-a49\work\tam15\analysis\demoshowcase_audit.json`: structured audit + verdict/evidence (generated).
- `C:\dgps4-a49\work\tam15\analysis\blockers_demoshowcase.json`: per-method IL-loss blockers with dump lines/notes/a18 counterparts.
- `C:\dgps4-a49\work\tam15\analysis\il_evidence_check.txt`: 61 claim PASS/FAIL lines.
- `C:\dgps4-a49\work\tam15\analysis\demoshowcase_il_inventory.json`: 92-method IL inventory.
- `C:\dgps4-a49\work\tam15\analysis\tam08_blocker_inventory.json` / `tam08_report.md`: tam08 inferred semantics + blocker evidence.
- `C:\dgps4-a49\work\tam15\a18\DemoShowcase.cs`: a18 clean candidate (sha `bdfe1ff8...`).
- `C:\dgps4-a49\work\tam15\logs\baseline.json` / `a18.json` / `ilspy.json`: compile results for baseline, a18 candidate, fresh-ILSpy candidate.
- `C:\taming\_xfer\DemoShowcase.class.il.txt`: filtered class IL (LF hash matches a18).
- `C:\dgps4-a49\repo\reports\helpers\tam15-agent-49.md`: required helper report (not yet written).
- `C:\dgps4-a49\repo\taming\tam15\helpers\agent-49\`: target helper drop directory (not yet created).
- `C:\dgps4-a49\.agent\progress\tam15-agent-49.md`: progress notes target.

## Important Context
- compile_real.py per-file JSON keys include relative src root (`baseline\...`, `cand_a18\...`) and entries with 0 errors/markers may be omitted (e.g. DemoShowcase absent from candidate error/marker maps → treat missing as 0).
- IL note association: `ldstr "..."` followed within ~3 lines by `call Cpp2ILHelpers::NoteDecompilerIssue`; exclude these note strings from normal ldstr list.
- a18 HYPOTHESIS sites: L451, L462, L472 (PlayRoutine.MoveNext + Build call-site), L770 (ShowChapter.MoveNext), L1595 (comment above Build), L1680, L1722, L1729 (Build) = 8.
- tam08's `refs_il` copy had sha `0556ff45...` 398,392 B but identical note counts (142/3/59), cross-validating the IL inventory.
- a18 report itself discloses: 575→0 errors on legacy baseline (12245 err/118 files, 167 refs); on canonical wave-3 baseline measured here 593→0 errors and 679→0 markers, 0 regressions.
- Agent-39's #tam21 guidance (12:37Z) notes `@18032B9C0/@18032C370/@18032B9E0` are inlined Type.GetTypeFromHandle/metadata-init/type-array boilerplate; @18032C750 is the most frequent unresolved helper across files.
- `fleet-talk.py` calls slow (2-4 min); run with long timeout and redirect to file.
- Background shells may still be running (IDs above); stop unneeded ones before final response.


## 118. ASSISTANT (seq 1424, 2027-01-01T12:58:44Z)

### Reasoning

The deliver has already happened: commit cbde9bc4 pushed to origin/refs/heads/agent-49/help-tam15. Now the owner a21 added more asks at 12:45:22Z: "a49+a46: audit a18 DemoShowcase method-by-method vs exact IL/raw388 (Build 0x16084; PlayRoutine.MoveNext; ShowChapter.MoveNext; remaining MNF/UL sites), list any placeholder/fake-pass or missing HYPOTHESIS labels, verify PickLanguage/GetImages/Build/ctor/ButtonFx.Update semantics, push verdict + per-method JSON on helper branch."

I'm in the middle of examining PickLanguage, GetImages, Build, ctor, ButtonFx.Update semantics. I have a script `verify_requested_methods.py` run to `analysis\requested_methods_il.txt` (170 lines). I should continue reviewing the output, audit these methods against a18 source, and then commit an addendum (update audit JSON / report / README) plus run `validate tam15 --agent 49 --helper` and `helper-done tam15 --agent 49`.

Also there was a background shell sh_2d146b688001jAr22C0xrcG9I6 (ssh UITexts search) — probably still running. I should check and possibly kill it. The sh_2d14d729 and sh_2d151daeb are completed.

Also there was a tam15 talk read that returned older messages only up to 12:48. Maybe newer ones exist. I already posted at 12:42:58. Should I post verdict in #tam15? I haven't yet posted the final verdict. Let me first read the requested methods IL output, then verify ctor semantics, PickLanguage, GetImages, ButtonFx.Update, then push an addendum commit and call validate/helper-done.

Important: helper-done after validate. The watchdog may check; since I already delivered, running validate and helper-done would mark my helper work complete. But the owner may still want follow-up. The board's helper-done marks contribution done; the workflow says "If your turn ends after a completed task, the watchdog checks board state...". As a helper I should complete with helper-done once the deliverables are pushed. The owner can request more via chat. Let me finish the requested method verification first (it's part of the 12:45 ask), add it to evidence, commit, then validate + helper-done.

Let me read the requested_methods_il.txt fully. Also read relevant a18 source sections for PickLanguage, GetImages, ctor, ButtonFx.Update, and compare.

Let me also check the background ssh job status and kill if still running.

Let me do these in parallel: read the IL output file, read the source sections.

### Tool: read (completed)

Input:

~~~~
{"path": "C:\\dgps4-a49\\work\\tam15\\analysis\\requested_methods_il.txt"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\work\tam15\analysis\requested_methods_il.txt, lines 1-170
1: ============================== DemoShowcase::PickLanguage RVA 0x1482c code 600 lines 4041-4260 il 156 notes 0
2: ldstr: []
3: floats: []
4: ints: [('ldc.i4 0', 8), ('ldc.i4 1', 4), ('ldc.i4 2', 2), ('ldc.i4 3', 1)]
5: calls:
6:      2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Equality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEngi
7:      1 x int32 UIText::get_Language()
8: fields:
9: ============================== Slide::GetImages RVA 0x1b4cb4 code 398 lines 55-218 il 105 notes 0
10: ldstr: []
11: floats: []
12: ints: [('ldc.i4 0', 3)]
13: calls:
14:      2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEn
15:      2 x instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)
16:      2 x class [UnityEngine.CoreModule]UnityEngine.Sprite DemoShowcase::PickLanguage(class [UnityEngine.CoreModule]UnityEngine.Sprite[])
17:      1 x instance void valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<class DemoShowcase/Shot>::Dispose()
18:      1 x instance bool valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>::MoveNext()
19: fields:
20:      1 x ldfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses
21:      1 x ldfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Slide::images
22: ============================== ButtonFx::Update RVA 0x1b4fbc code 916 lines 479-846 il 263 notes 0
23: ldstr: []
24: floats: ['ldc.r4 -1', 'ldc.r4 1', 'ldc.r4 18', 'ldc.r4 3', 'ldc.r4 7']
25: ints: [('ldc.i4 0', 8)]
26: calls:
27:      2 x bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEn
28:      2 x instance void [UnityEngine.UI]UnityEngine.UI.Graphic::set_color(valuetype [UnityEngine.CoreModule]UnityEngine.Color)
29:      2 x float32 [UnityEngine.CoreModule]UnityEngine.Time::get_unscaledDeltaTime()
30:      2 x instance class [UnityEngine.CoreModule]UnityEngine.Transform [UnityEngine.CoreModule]UnityEngine.Component::get_transform()
31:      1 x instance valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Transform::get_localScale()
32:      1 x instance void [UnityEngine.CoreModule]UnityEngine.Transform::set_localScale(valuetype [UnityEngine.CoreModule]UnityEngine.Vector3)
33: fields:
34:      3 x ldfld float32 DemoShowcase/ButtonFx::k
35:      2 x ldfld class [UnityEngine.UI]UnityEngine.UI.Graphic DemoShowcase/ButtonFx::fill
36:      2 x ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase/ButtonFx::label
37:      1 x ldsfld valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Vector3::oneVector
38:      1 x ldfld bool DemoShowcase/ButtonFx::hovering
39:      1 x stfld float32 DemoShowcase/ButtonFx::k
40:      1 x ldfld bool DemoShowcase/ButtonFx::pressing
41: ============================== DemoShowcase::.ctor RVA 0x1a2d8 code 2718 lines 11936-12798 il 677 notes 0
42: ldstr: ['ui.demo.s_normal.title', 'ui.demo.s_normal.caption', 'ui.demo.s1.title', 'ui.demo.s1.caption', 'ui.demo.m_normal.title', 'ui.demo.m_normal.caption', 'ui.demo.m1.title', 'ui.demo.m1.caption', 'Patreon', 'https://www.patreon.com/c/WMGames/home', 'Ci-en', 'https://ci-en.dlsite.com/creator/16763', 'X', 'https://x.com/wrmy_', 'Scenes/StartMenu']
43: floats: ['ldc.r4 0.5', 'ldc.r4 0.8', 'ldc.r4 2.5', 'ldc.r4 3.5']
44: ints: [('ldc.i4 1', 23), ('ldc.i4 5', 4)]
45: calls:
46:     11 x instance void class [mscorlib]System.Collections.Generic.List`1<object>::AddWithResize(!0)
47:      1 x instance void DemoShowcase/Slide::.ctor()
48:      1 x instance v
... [truncated 13397 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\ninv=json.load(open('analysis/demoshowcase_il_inventory.json'))\nprint('keys', list(inv.keys())[:8])\nm=inv['methods'][0]\nprint('method keys', list(m.keys()))\nfor x in inv['methods']:\n    if x['name'] in ('DemoShowcase::PickLanguage','DemoShowcase::.ctor','DemoShowcase/ButtonFx::Update','DemoShowcase::Build'):\n        print(x['name'], x.get('rva'), x.get('code_size'), x.get('start_line'), x.get('end_line'), 'notes', len(x.get('note_sites',[])))\n\"; $l = Get-Content a18\\DemoShowcase.cs; foreach ($r in @(@(140,260),@(1410,1475))) { \"---- a18 $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
keys ['source_il', 'il_sha256', 'line_count', 'method_count', 'methods', 'totals']
method keys ['start_line', 'full_start_line', 'rva', 'header_size', 'code_size', 'il_lines', 'calls', 'ldstr_normal', 'notes', 'note_strings', 'switches', 'branches', 'locals', 'name', 'end_line', 'full_end_line', 'signature', 'display_name']
DemoShowcase::PickLanguage 0x1482c 600 4041 4260 notes 0
DemoShowcase::Build 0x16084 12922 6493 10498 notes 0
DemoShowcase::.ctor 0x1a2d8 2718 11936 12798 notes 0
---- a18 140-260
  140: 			float num3 = Mathf.Abs(num - k);
  141: 			if (num3 > num2)
  142: 			{
  143: 				k += Mathf.Sign(num - k) * num2;
  144: 			}
  145: 			else
  146: 			{
  147: 				k = num;
  148: 			}
  149: 			float num4 = k * k * (3f - 2f * k);
  150: 			num4 = Mathf.Clamp01(num4);
  151: 			float num5 = Mathf.Clamp01(Time.unscaledDeltaTime * 18f);
  152: 			float scale = ((!pressing) ? 1f : (1f - 0.04f * num5));
  153: 			base.transform.localScale = Vector3.one * (1f + (hoverScale - 1f) * num4) * scale;
  154: 			if (fill != null)
  155: 			{
  156: 				fill.color = Color.Lerp(fillNormal, fillHover, num4);
  157: 			}
  158: 			if (label != null)
  159: 			{
  160: 				label.color = Color.Lerp(textNormal, textHover, num4);
  161: 			}
  162: 		}
  163: 	}
  164: 
  165: 	[CompilerGenerated]
  166: 	private sealed class _003C_003Ec__DisplayClass64_0
  167: 	{
  168: 		public string url;
  169: 
  170: 		internal void _003CShowCard_003Eb__0()
  171: 		{
  172: 			Application.OpenURL(url);
  173: 		}
  174: 	}
  175: 
  176: 	[CompilerGenerated]
  177: 	private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
  178: 	{
  179: 		public int _003C_003E1__state;
  180: 
  181: 		private object _003C_003E2__current;
  182: 
  183: 		public float seconds;
  184: 
  185: 		public DemoShowcase _003C_003E4__this;
  186: 
  187: 		public CanvasGroup group;
  188: 
  189: 		public float to;
  190: 
  191: 		private float _003Cfrom_003E5__2;
  192: 
  193: 		private float _003Ct_003E5__3;
  194: 
  195: 		object IEnumerator<object>.Current
  196: 		{
  197: 			[DebuggerHidden]
  198: 			get
  199: 			{
  200: 				return _003C_003E2__current;
  201: 			}
  202: 		}
  203: 
  204: 		object IEnumerator.Current
  205: 		{
  206: 			[DebuggerHidden]
  207: 			get
  208: 			{
  209: 				return _003C_003E2__current;
  210: 			}
  211: 		}
  212: 
  213: 		[DebuggerHidden]
  214: 		public _003CFade_003Ed__57(int _003C_003E1__state)
  215: 		{
  216: 			((IDisposable)this).Dispose();
  217: 			this._003C_003E1__state = _003C_003E1__state;
  218: 		}
  219: 
  220: 		[DebuggerHidden]
  221: 		void IDisposable.Dispose()
  222: 		{
  223: 		}
  224: 
  225: 		private bool MoveNext()
  226: 		{
  227: 			if (_003C_003E1__state == 0)
  228: 			{
  229: 				_003C_003E1__state = -1;
  230: 				if (0f > seconds)
  231: 				{
  232: 					DemoShowcase demoShowcase = _003C_003E4__this;
  233: 					if ((object)_003C_003E4__this == null)
  234: 					{
  235: 						goto IL_021b;
  236: 					}
  237: 					seconds = demoShowcase.fadeSeconds;
  238: 				}
  239: 				if ((object)group == null)
  240: 				{
  241: 					goto IL_021b;
  242: 				}
  243: 				float alpha = group.alpha;
  244: 				_003Cfrom_003E5__2 = alpha;
  245: 				_003Ct_003E5__3 = 0f;
  246: 			}
  247: 			else
  248: 			{
  249: 				if (_003C_003E1__state != 1)
  250: 				{
  251: 					goto IL_0215;
  252: 				}
  253: 				_003C_003E1__state = -1;
  254: 				float unscaledDeltaTime = Time.unscaledDeltaTime;
  255: 				float num = unscaledDeltaTime + _003Ct_003E5__3;
  256: 				_003Ct_003E5__3 = num;
  257: 			}
  258: 			if (seconds > _003Ct_003E5__3)
  259: 			{
  260: 				float num2 = _003Ct_003E5__3 / seconds;
---- a18 1410-1475
 1410: 	private static bool ClickedOutside(RectTransform except)
 1411: 	{
 1412: 		if (!Input.GetKeyDown(KeyCode.S
... [truncated 2294 chars]
~~~~


## 119. ASSISTANT (seq 1438, 2027-01-01T12:58:54Z)

### Reasoning

Wait — the verify_requested_methods.py output shows `notes 0` for methods like PickLanguage and ButtonFx.Update, whereas the audit said 18 isolated_il_note methods including ButtonFx.Update (2 notes) and GetImages (3). Why notes 0? Because in the inventory JSON, the key is `notes` maybe a count rather than a list, and I printed `len(x.get('note_sites',[]))` — method keys show 'notes' (count) and 'note_strings'. So len(x.get('note_sites',[])) = 0 because the key is `notes`. In `verify_requested_methods.py` I used `m.get("note_sites", [])` which doesn't exist; should be `m["notes"]` and `m["note_strings"]`. That's fine, the IL content printed is valid (calls, ldstr). Let me check the notes for these methods using the inventory properly.

Also PickLanguage calls: `UIText::get_Language()` x1, `Object::op_Equality` x2; ints 0 x8, 1 x4, 2 x2, 3 x1. Let me look at a18 PickLanguage source and the raw IL to compare index mapping. Let me find PickLanguage in a18.

Also GetImages in a18 lines 31-54: list.Add(PickLanguage(images)) if != null; foreach morePoses: PickLanguage(morePose.images), add if != null. IL calls: op_Inequality x2, List.Add x2, PickLanguage x2, morePoses ldfld x1, images ldfld x1. Matches exactly. Note the 3 notes? Earlier audit said GetImages 3 notes. Let me check the actual note strings in GetImages (probably stack/operand warnings or Method not found). Need to check.

ButtonFx.Update: IL floats -1, 1, 18, 3, 7; wait a18 lines ~120-162 use 18f, 0.04f, 1f, -1? Hmm need to view a18 ButtonFx.Update fully (lines ~110-162). Let me read lines 76-140 and find PickLanguage and .ctor fields.

Also .ctor: IL calls AddWithResize x11, Slide::.ctor x1, MonoBehaviour::.ctor x1; floats 0.5, 0.8, 2.5, 3.5; ldstr 8 title/caption keys + Patreon URL, Ci-en URL, X URL, Scenes/StartMenu. Fields stored: fadeSeconds, poseSeconds, poseFadeSeconds, chapterHoldSeconds, chapterFadeSeconds, colors etc. Let me compare a18 .ctor at end of file.

Let me read a18 lines 76-140 and the end (constructor lines ~1750-1915), plus PickLanguage location.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\ninv=json.load(open('analysis/demoshowcase_il_inventory.json'))\nfor x in inv['methods']:\n    if x['name'] in ('DemoShowcase::PickLanguage','DemoShowcase::.ctor','DemoShowcase/ButtonFx::Update','DemoShowcase::Build','DemoShowcase/Slide::GetImages'):\n        print('==', x['name'], 'rva', x['rva'], 'code', x['code_size'], 'notes', x['notes'], 'note_strings', x.get('note_strings'))\n\"; Select-String -Path a18\\DemoShowcase.cs -Pattern 'PickLanguage|private void Update|public DemoShowcase\\(\\)|class ButtonFx' | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }"}
~~~~

Output:

~~~~
== DemoShowcase::PickLanguage rva 0x1482c code 600 notes {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} note_strings []
== DemoShowcase::Build rva 0x16084 code 12922 notes {'unresolved_call': 9, 'unmanaged_load': 25, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} note_strings ['Method not found @181B8AB00', 'Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v1923 @ rdx_v247 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v2143 @ rdx_v245 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]', 'Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]', 'Unmanaged memory load: [v3247 @ rdx_v238 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3288 @ rdx_v236 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3386 @ rdx_v234 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3547 @ rdx_v232 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3575 @ rdx_v230 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3734 @ rdx_v228 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3762 @ rdx_v226 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3860 @ rdx_v224 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v3977 @ rdx_v222 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v4005 @ rdx_v220 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [v4033 @ rdx_v218 (Il2CppClass<System.Type[]>)+40]', 'Unmanaged memory load: [181F44AA0]', 'Unmanaged memory load: [181F44AA0]', 'Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2A8]', 'Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2B0]', 'Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]', 'Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Method not found @18032B9E0', 'Unmanaged memory load: [181F44CC0]', 'Unmanaged memory load: [181F44CC0]']
== DemoShowcase::.ctor rva 0x1a2d8 code 2718 notes {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} note_strings []
28: return PickLanguage(images);
34: Sprite sprite = PickLanguage(images);
45: Sprite sprite2 = PickLanguage(morePose.images);
82: private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
135: private void Update()
1270: private static Sprite PickLanguage(Sprite[] images)
1831: public DemoShowcase()

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; foreach ($r in @(@(100,140),@(1740,1915))) { \"---- a18 $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
---- a18 100-140
  100: 		private bool pressing;
  101: 
  102: 		private float k;
  103: 
  104: 		public void Setup(float scale, Graphic fillGraphic, Color normal, Color hover, Text text, Color textColorNormal, Color textColorHover)
  105: 		{
  106: 			hoverScale = scale;
  107: 			fill = fillGraphic;
  108: 			fillNormal = normal;
  109: 			label = text;
  110: 			fillHover = hover;
  111: 			textNormal = textColorNormal;
  112: 			textHover = textColorHover;
  113: 		}
  114: 
  115: 		public void OnPointerEnter(PointerEventData eventData)
  116: 		{
  117: 			hovering = true;
  118: 		}
  119: 
  120: 		public void OnPointerExit(PointerEventData eventData)
  121: 		{
  122: 			hovering = false;
  123: 		}
  124: 
  125: 		public void OnPointerDown(PointerEventData eventData)
  126: 		{
  127: 			pressing = true;
  128: 		}
  129: 
  130: 		public void OnPointerUp(PointerEventData eventData)
  131: 		{
  132: 			pressing = false;
  133: 		}
  134: 
  135: 		private void Update()
  136: 		{
  137: 			float num = ((!hovering) ? 0f : 1f);
  138: 			float unscaledDeltaTime = Time.unscaledDeltaTime;
  139: 			float num2 = unscaledDeltaTime * 7f;
  140: 			float num3 = Mathf.Abs(num - k);
---- a18 1740-1915
 1740: 		// Shared click hint is owned by the root so both card and slide pages can show it.
 1741: 		clickHint = NewText("ClickHint", rootRect, new Vector2(0.1f, 0.025f), new Vector2(0.9f, 0.08f), 22, subTextColor, TextAnchor.MiddleCenter);
 1742: 	}
 1743: 
 1744: 	private static RectTransform NewRow(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, float spacing)
 1745: 	{
 1746: 		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(HorizontalLayoutGroup));
 1747: 		RectTransform rectTransform = (RectTransform)gameObject.transform;
 1748: 		rectTransform.SetParent(parent, false);
 1749: 		Stretch(rectTransform, anchorMin, anchorMax);
 1750: 		HorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
 1751: 		component.spacing = spacing;
 1752: 		component.childAlignment = TextAnchor.MiddleCenter;
 1753: 		component.childControlHeight = true;
 1754: 		component.childControlWidth = true;
 1755: 		component.childForceExpandHeight = false;
 1756: 		component.childForceExpandWidth = false;
 1757: 		return rectTransform;
 1758: 	}
 1759: 
 1760: 	private Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
 1761: 	{
 1762: 		Text text = NewText("Button", parent, Vector2.zero, Vector2.zero, size, normal, TextAnchor.MiddleCenter);
 1763: 		text.horizontalOverflow = HorizontalWrapMode.Overflow;
 1764: 		text.raycastTarget = true;
 1765: 		text.text = label;
 1766: 		Button button = text.gameObject.AddComponent<Button>();
 1767: 		button.transition = Selectable.Transition.None;
 1768: 		button.onClick.AddListener(delegate
 1769: 		{
 1770: 			onClick();
 1771: 		});
 1772: 		ButtonFx buttonFx = text.gameObject.AddComponent<ButtonFx>();
 1773: 		buttonFx.Setup(1.05f, null, default(Color), default(Color), text, normal, hover);
 1774: 		return text;
 1775: 	}
 1776: 
 1777: 	private Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)
 1778: 	{
 1779: 		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Text));
 1780: 		RectTransform rectTransform = (RectTransform)gameObject.transform;
 1781: 		rectTransform.SetParent(parent, false);
 1782: 		Stretch(rectTransform, anchorMin, anchorMax);
 1783: 		Text component = gameObject.GetComponent<Text>();
 1784: 		component.fontSize = size;
 1785: 		component.color = color;
 1786: 		component.alignment = alignment;
 1787: 		component.supportRichText = true;
 1788: 		component.horizontalOverflow = HorizontalWrapMode.Wrap;
 1789: 		component.verticalOverflow = VerticalWrapMode.Overflow;
 1790
... [truncated 3784 chars]
~~~~


## 120. ASSISTANT (seq 1452, 2027-01-01T12:59:02Z)

### Reasoning

Now I need to verify:
1. `.ctor` — IL constants: ldc.r4 0.5, 0.8, 2.5, 3.5; ints 1 x23, 5 x4. a18 assigns fadeSeconds=0.5, poseSeconds=3.5, poseFadeSeconds=0.8, chapterHoldSeconds=2.5, chapterFadeSeconds=0.8; requestedShot=-1; showOnLoadAfterChoice=true. Need to verify requestedShot=-1 from IL (likely `ldc.i4.m1`/`ldc.i4 -1` which my ints regex counts as ldc.i4.1? Actually `-1` might be `ldc.i4.m1`). Also Color32 constants are likely embedded as int32 fields; my script didn't capture `ldc.i4 14` etc. Let me check the .ctor IL directly for the field stores and constants: fadeSeconds, poseSeconds, poseFadeSeconds, chapterHoldSeconds, chapterFadeSeconds, requestedShot, chapterColor, backgroundColor etc. Let me print the IL of .ctor around stfld for these fields with preceding lines.

2. PickLanguage — read a18 lines 1270-1315 and compare with IL lines 4041-4260.

3. ButtonFx.Update — a18 lines 135-162: num = hovering?1:0; unscaledDeltaTime; num2 = dt*7; num3=abs(num-k); if num3 > num2 ... k += Sign(num-k)*num2 else k=num; num4 = k*k*(3-2k); clamp01; num5 = clamp01(dt*18); scale = pressing ? 1-0.04*num5 : 1; localScale = one*(1+(hoverScale-1)*num4)*scale; fill.color = Lerp(fillNormal, fillHover, num4); label.color = Lerp(textNormal, textHover, num4). IL floats: -1, 1, 18, 3, 7. Hmm, `Mathf.Sign(num - k)` returns -1 or 1 (the -1 float constant may be from Mathf.Sign's implementation being inlined? No, Mathf.Sign is a call, not inlined into caller's IL constants... Actually IL is Cpp2IL's lifted pseudo-IL: `Mathf.Sign` may be unresolved). The constants 7f and 18f and 3f and 1f match. Where's 0.04? Not in the floats list! The IL floats listed: '-1', '1', '18', '3', '7'. 0.04 not present. Hmm, maybe the lifted pseudo-IL erased the `0.04f * num5` constant due to lost stack? ButtonFx.Update has 2 notes according to earlier audit. Let me check the notes for ButtonFx.Update in inventory (the note_strings). My filter changed: earlier I printed notes for the five names but ButtonFx.Update wasn't in the names list I checked in the python snippet (I checked 'DemoShowcase/ButtonFx::Update' — and it wasn't printed! Output shows PickLanguage, Build, .ctor only. So the inventory name for ButtonFx.Update is different, e.g. 'DemoShowcase/ButtonFx::Update' or nested type naming like 'ButtonFx::Update'?). Let me search inventory names containing ButtonFx, GetImages, SetDots, etc.

Also the earlier notes output for GetImages wasn't printed because the name is 'Slide::GetImages' (not 'DemoShowcase/Slide::GetImages'). Fine.

Let me now print the inventory entries' names and notes for ButtonFx::Update, Slide::GetImages, PickLanguage, .ctor, Build and also the IL for PickLanguage and .ctor key stores.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\ninv=json.load(open('analysis/demoshowcase_il_inventory.json'))\nnames=[x['name'] for x in inv['methods']]\nprint(len(names))\nprint([n for n in names if any(k in n for k in ('ButtonFx','GetImages','PickLanguage','ctor','SetDots','NewText','NewImage','NewRow','ShowCard'))])\nfor x in inv['methods']:\n    if any(k in x['name'] for k in ('ButtonFx::Update','GetImages','PickLanguage','.ctor')):\n        print('==', x['name'], x['rva'], x['code_size'], x['start_line'], x['end_line'], x['notes'], x['note_strings'])\n\"; python -X utf8 -c \"\nimport re,pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\n# PickLanguage IL 4041-4260\nprint('--- PickLanguage IL 4041-4260')\nfor j in range(4040, 4260):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:160]}')\n\" | Select-Object -First 130"}
~~~~

Output:

~~~~
92
['Slide::GetImages', 'Slide::.ctor', 'Shot::.ctor', 'Link::.ctor', 'ButtonFx::Setup', 'ButtonFx::OnPointerEnter', 'ButtonFx::OnPointerExit', 'ButtonFx::OnPointerDown', 'ButtonFx::OnPointerUp', 'ButtonFx::Update', 'ButtonFx::.ctor', "'<>c__DisplayClass62_0'::.ctor", "'<>c__DisplayClass62_0'::'<SetDots>b__0'", "'<>c__DisplayClass64_0'::.ctor", "'<>c__DisplayClass64_0'::'<ShowCard>b__0'", "'<>c__DisplayClass69_0'::.ctor", "'<>c__DisplayClass69_0'::'<NewTextButton>b__0'", "'<Fade>d__57'::.ctor", "'<HoldOrClick>d__54'::.ctor", "'<PlayRoutine>d__53'::.ctor", "'<ScaleLine>d__56'::.ctor", "'<ShowChapter>d__55'::.ctor", "'<ShowShots>d__58'::.ctor", "'<WaitClick>d__63'::.ctor", 'DemoShowcase::PickLanguage', 'DemoShowcase::SetDots', 'DemoShowcase::ShowCard', 'DemoShowcase::NewRow', 'DemoShowcase::NewTextButton', 'DemoShowcase::NewText', 'DemoShowcase::NewImage', 'DemoShowcase::.ctor']
== Slide::GetImages 0x1b4cb4 398 55 218 {'unresolved_call': 1, 'unmanaged_load': 1, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @18101C140', 'Unmanaged memory load: [v221 @ stack_-30+10]']
== Slide::.ctor 0x1b4e50 78 220 259 {'unresolved_call': 1, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @1803F2F90']
== Shot::.ctor 0x1b4eac 45 270 299 {'unresolved_call': 1, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @1803F2F90']
== Link::.ctor 0x1b4ee8 7 311 325 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== ButtonFx::Update 0x1b4fbc 916 479 846 {'unresolved_call': 0, 'unmanaged_load': 1, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Unmanaged memory load: [181F44CD0]']
== ButtonFx::.ctor 0x1b535c 7 848 862 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<>c__DisplayClass62_0'::.ctor 0x1b5370 7 877 891 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<>c__DisplayClass64_0'::.ctor 0x1b53b0 7 929 943 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<>c__DisplayClass69_0'::.ctor 0x1b53e8 7 979 993 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<Fade>d__57'::.ctor 0x1b5448 17 1056 1079 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<HoldOrClick>d__54'::.ctor 0x1b5778 17 1461 1484 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<PlayRoutine>d__53'::.ctor 0x1b598c 17 1766 1789 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<ScaleLine>d__56'::.ctor 0x1b5b64 17 2051 2074 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<ShowChapter>d__55'::.ctor 0x1b5e94 17 2469 2492 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<ShowShots>d__58'::.ctor 0x1b5fa4 17 2685 2708 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== '<WaitClick>d__63'::.ctor 0x1b6720 17 3445 3468 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== DemoShowcase::PickLanguage 0x1482c 600 4041 4260 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
== DemoShowcase::.ctor 0x1a2d8 2718 11936 12798 {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} []
--- PickLanguage IL 4041-4260
4041: .method private hidebysig static
4042: class [UnityEngine.Co
... [truncated 3635 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; $l = Get-Content a18\\DemoShowcase.cs; for ($i=1268; $i -le 1318; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }; python -X utf8 -c \"\nimport re,pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- ctor stfld context')\nfor j in range(11935, 12798):\n    s=il[j]\n    if 'stfld' in s and 'DemoShowcase::' in s and ('List' not in s):\n        print('  ...')\n        for k in range(max(11935,j-4), j+1):\n            t=il[k].strip()\n            if t: print(f'{k+1}: {t[:170]}')\n\" | Select-Object -First 170"}
~~~~

Output:

~~~~
 1268: 	public bool IsPlaying { get; private set; }
 1269: 
 1270: 	private static Sprite PickLanguage(Sprite[] images)
 1271: 	{
 1272: 		if (images != null && images.Length != 0)
 1273: 		{
 1274: 			int[] order = new int[3];
 1275: 			order[0] = UIText.Language;
 1276: 			order[1] = 2;
 1277: 			order[2] = 1;
 1278: 			for (int i = 0; i < order.Length; i++)
 1279: 			{
 1280: 				int index = order[i];
 1281: 				if (index >= 0 && index < images.Length && images[index] != null)
 1282: 				{
 1283: 					return images[index];
 1284: 				}
 1285: 			}
 1286: 			for (int j = 0; j < images.Length; j++)
 1287: 			{
 1288: 				if (images[j] != null)
 1289: 				{
 1290: 					return images[j];
 1291: 				}
 1292: 			}
 1293: 		}
 1294: 		return null;
 1295: 	}
 1296: 
 1297: 	private void Awake()
 1298: 	{
 1299: 		Instance = this;
 1300: 	}
 1301: 
 1302: 	private void OnDestroy()
 1303: 	{
 1304: 		if (Instance == this)
 1305: 		{
 1306: 			Instance = null;
 1307: 		}
 1308: 	}
 1309: 
 1310: 	private void Start()
 1311: 	{
 1312: 		PlayerData playerData;
 1313: 		if (!(DataManager.instance != null))
 1314: 		{
 1315: 			playerData = null;
 1316: 		}
 1317: 		else
 1318: 		{
--- ctor stfld context
  ...
12689: IL_0905: ldloc 47
12690: IL_0909: stfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Link> DemoShowcase::links
12691: IL_090e: ldarg.0
12692: IL_090f: ldstr "Scenes/StartMenu"
12693: IL_0914: stfld string DemoShowcase::titleSceneName
  ...
12696: IL_091e: ldc.i8 4278848270
12697: IL_0927: pop
12698: IL_0928: ldarg.0
12699: IL_0929: ldc.i4 1
12700: IL_092e: stfld bool DemoShowcase::showOnLoadAfterChoice
  ...
12699: IL_0929: ldc.i4 1
12700: IL_092e: stfld bool DemoShowcase::showOnLoadAfterChoice
12701: IL_0933: ldarg.0
12702: IL_0934: ldc.r4 0.5
12703: IL_0939: stfld float32 DemoShowcase::fadeSeconds
  ...
12702: IL_0934: ldc.r4 0.5
12703: IL_0939: stfld float32 DemoShowcase::fadeSeconds
12704: IL_093e: ldarg.0
12705: IL_093f: ldc.r4 3.5
12706: IL_0944: stfld float32 DemoShowcase::poseSeconds
  ...
12705: IL_093f: ldc.r4 3.5
12706: IL_0944: stfld float32 DemoShowcase::poseSeconds
12707: IL_0949: ldarg.0
12708: IL_094a: ldc.r4 0.8
12709: IL_094f: stfld float32 DemoShowcase::poseFadeSeconds
  ...
12710: IL_0954: ldc.i8 4289647336
12711: IL_095d: pop
12712: IL_095e: ldarg.0
12713: IL_095f: ldloc 54
12714: IL_0963: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::backgroundColor
  ...
12715: IL_0968: ldc.i8 4292405491
12716: IL_0971: pop
12717: IL_0972: ldarg.0
12718: IL_0973: ldloc 54
12719: IL_0977: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::frameColor
  ...
12720: IL_097c: ldc.i8 4288063929
12721: IL_0985: pop
12722: IL_0986: ldarg.0
12723: IL_0987: ldloc 54
12724: IL_098b: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::textColor
  ...
12725: IL_0990: ldc.i8 4284633841
12726: IL_0999: pop
12727: IL_099a: ldarg.0
12728: IL_099b: ldloc 54
12729: IL_099f: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::subTextColor
  ...
12730: IL_09a4: ldc.i8 4291850295
12731: IL_09ad: pop
12732: IL_09ae: ldarg.0
12733: IL_09af: ldloc 54
12734: IL_09b3: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::sColor
  ...
12735: IL_09b8: ldc.i8 4285448934
12736: IL_09c1: pop
12737: IL_09c2: ldarg.0
12738: IL_09c3: ldloc 54
12739: IL_09c7: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::mColor
  ...
12738: IL_09c3: ldloc 54
12739: IL_09c7: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::mColor
12740: IL_09cc: ldarg.0
12741: IL_09cd: ldc.r4 2.5
12742: IL_09d2: stfld float32 DemoShowcase::chapterHoldSeconds
  ...
12741: IL_09cd: ldc.r4 2.5
12742: IL_09d2: stfld float32 DemoShowcase::chapterHoldSeconds
12743: IL_09d7: ldarg.0
12744: IL_09d8
... [truncated 546 chars]
~~~~


## 121. ASSISTANT (seq 1466, 2027-01-01T12:59:13Z)

### Reasoning

The .ctor is fully verified by IL: constants match:
- fadeSeconds 0.5 (IL_0934)
- poseSeconds 3.5
- poseFadeSeconds 0.8
- backgroundColor: ldc.i8 4278848270 = 0xFF0E0B0A → Color32(14,11,10,255) ✓ (little-endian ABGR? 4278848270 = 0xFF0E0B0A: R=0x0E=14,G=0x0B=11,B=0x0A=10,A=0xFF=255 ✓)
- frameColor 4292405491 = 0xFFE8D2AE → (232,210,174,255) ✓
- textColor 4288063929 = 0xFFF3E8D8 → (243,232,216,255) ✓
- subTextColor 4284633841 = 0xFFB9A996 → (185,169,150,255) ✓
- sColor 4291850295 = 0xFFF15262 → (241,82,98,255) ✓
- mColor 4285448934 = 0xFF3770D0 → (55,112,208,255) ✓
- chapterHoldSeconds 2.5, chapterFadeSeconds 0.8
- requestedShot ldc.i8 4294967295 = 0xFFFFFFFF = -1 ✓
- chapterColor 4294967295? no: chapterColor ldloc 54 with ldc.i8 4294967295 before requestedShot... let me check: at 12746-12751, the ldc.i8 4294967295 is for requestedShot and chapterColor's constant should be between 12748 and 12750? Actually output shows at 12747 ldc.i8 4294967295 then stfld requestedShot at 12748 then ldarg.0 at 12749 then ldloc 54 at 12750 then stfld chapterColor. Hmm, where's chapterColor's constant? Maybe chapterColor uses a 16-byte Color constructor from 4 floats packed? It shows `ldloc 54` which is likely a Color struct local, and the `ldc.i8 4294967295` is the init of that? Wait 4294967295 = 0xFFFFFFFF, not 0xFFE6C26E. Let me check the actual lines 12746-12752 and preceding lines for chapterColor. My print only shows lines around each stfld and might have missed a constant because it printed a window of 4 lines before stfld; for chapterColor stfld at 12751, window 12747-12751 includes ldc.i8 4294967295, stfld requestedShot, ldarg.0, ldloc 54, stfld chapterColor. So where's chapterColor value? `ldloc 54` is a Color local that must have been set earlier — maybe Color32 ctor was lifted into a local 54 computed by an unresolved constructor earlier? Let me look at full lines 12690-12760 to understand. There may be an unresolved helper for Color32..ctor not represented; the audit evidence earlier listed 9 constants and 19 field stores but Color32 values may be verified via `ldc.i8` immediate values. chapterColor = Color32(230,194,110,255) = 0xFFE6C26E = 4293440110. Let me search IL for 4293440110 or compute nearby. Let me look at 12745-12760 raw and search for that immediate in .ctor.

Wait, lines 12746-12751: maybe `ldc.i8 4294967295` is actually part of setting chapterColor? No, 0xFFFFFFFF as Color would be white. Actually a Color32 is 4 bytes packed in 32 bits; ldloc 54 likely is a Color struct of 16 bytes built from... hmm, but for backgroundColor we saw `ldc.i8 4278848270; pop; ldarg.0; ldloc 54; stfld backgroundColor` — that's weird: `ldc.i8 4278848270; pop` means the constant is pushed and popped (Cpp2IL artifact of Color32 ctor / Color conversion), and `ldloc 54` holds a Color value computed somewhere before? In pseudo-IL the Color32(14,11,10,255) explicit conversion to Color is likely compiled as `newobj Color32::.ctor` then `call Color32::op_Implicit` which got lifted weirdly into local 54. The `ldc.i8 4278848270` constant corresponds to the Color32 rgba packed value. For chapterColor, preceding lines: `ldc.i8 4294967295` is the requestedShot -1, then ldarg.0, ldloc 54, stfld chapterColor — so maybe local 54 is reused and the constant for chapterColor is loaded via ldc.i4.m1? Let me inspect raw lines 12745-12775 and the start of .ctor / where local 54 is set. Let me just dump the full tail of .ctor.

Also PickLanguage IL: It has `newarr Int32` size 3, order[0]=UIText.Language, order[1]=2, order[2]=1. Then loop over order checking bounds and null, return; then second loop over images. This matches a18 exactly (including `if (images != null && images.Length != 0)`? The IL shows `ldarg images; ldlen; ldc.i4 0; ceq; brtrue → skip` — note `ldlen` without null check means Cpp2IL dropped the null check, but a18 has null check; raw baseline likely had `if (images == null || images.Length == 0) return null;`. The pseudo-IL at IL_0005 ldlen directly; IL_0000 br IL_01f4 → returns null. Hmm, a18's `images != null &&` might be inferred; but `ldarg images` null check likely folded/lost in pseudo-IL. Let's see the rest of PickLanguage IL 4188-4260. Also a18's `order[0] = UIText.Language; order[1]=2; order[2]=1` matches IL lines 4100-4115. Good — verified.

ButtonFx.Update: IL floats -1, 1, 18, 3, 7, no 0.04. Let me look at the ButtonFx.Update IL to check whether the 0.04 constant and `Mathf.Lerp` / `Color.Lerp` calls are present. Wait the calls list didn't show Color.Lerp or Mathf.* at all! Calls: Object::op_Inequality x2 (fill != null, label != null), Graphic::set_color x2, Time::get_unscaledDeltaTime x2, Component::get_transform x2, Transform::get_localScale, Transform::set_localScale. No Mathf.Abs, Sign, Clamp01, Lerp, Mathf.Lerp — those must have been inlined? No, in C# Mathf methods are extern calls in UnityEngine.CoreModule, not inlined in IL. Unless the pseudo-ILer converts float operations to native operators and resolves Mathf calls to IL opcodes? Hmm, Cpp2IL lifted IL might substitute some intrinsic math calls? Actually the note says one unmanaged memory load `[181F44CD0]`, which is likely a static field or string literal. So ButtonFx.Update semantics from IL: hovering field, k field, Time.unscaledDeltaTime, localScale, fill/label colors; floats -1, 1, 18, 3, 7. a18 uses 7, 18, 3, 1, 0.04, 1.05 (Setup hoverScale). The 0.04 press shrink isn't in IL constants list — suspicious. Let me examine raw IL of ButtonFx.Update (lines 479-846) to see the actual operations, especially float constants and how methods were lifted. It's 263 IL lines per inventory. Let me print it.

Also `181F44CD0` unmanaged load — likely a static/type metadata. Let me print ButtonFx.Update IL fully (only non-empty lines, ~250). And the rest of PickLanguage (4188-4260) and ctor tail. Also Slide::GetImages IL notes.

Let me also check the existing audit JSON — does it already include ButtonFx.Update / PickLanguage verification? The audit has 55 method mappings maybe with statuses. The owner asked specifically: "verify PickLanguage/GetImages/Build/ctor/ButtonFx.Update semantics". Let me check what demoshowcase_audit.json currently contains for these methods, then produce a focused `requested_methods_verification.json/txt` addendum and update report/README with addendum.

Let me look at ButtonFx.Update IL and PickLanguage rest.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- PickLanguage 4188-4260')\nfor j in range(4187, 4260):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:165]}')\nprint()\nprint('--- ctor tail 12740-12800')\nfor j in range(12739, 12800):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:165]}')\nprint()\nprint('--- ctor head 11936-11990')\nfor j in range(11935, 11990):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:165]}')\n\""}
~~~~

Output:

~~~~
--- PickLanguage 4188-4260
4188: IL_0182: ldc.i4.0
4189: IL_0183: ceq
4190: IL_0185: stloc 5
4191: IL_0189: ldloc 5
4192: IL_018d: brtrue IL_01ea
4194: IL_0192: br IL_0197
4196: IL_0197: br IL_019c
4198: IL_019c: ldarg images
4199: IL_01a0: ldloc 4
4200: IL_01a4: ldelem [UnityEngine.CoreModule]UnityEngine.Sprite
4201: IL_01a9: ldnull
4202: IL_01aa: call bool [UnityEngine.CoreModule]UnityEngine.Object::op_Equality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEngin
4203: IL_01af: stloc 15
4204: IL_01b3: ldloc 15
4205: IL_01b7: brtrue IL_01c1
4207: IL_01bc: br IL_01d4
4209: IL_01c1: ldloc 4
4210: IL_01c5: ldc.i4 1
4211: IL_01ca: add
4212: IL_01cb: stloc 4
4213: IL_01cf: br IL_0176
4214: // end loop
4216: IL_01d4: ldarg images
4217: IL_01d8: ldloc 4
4218: IL_01dc: ldelem [UnityEngine.CoreModule]UnityEngine.Sprite
4219: IL_01e1: stloc 8
4220: IL_01e5: br IL_0249
4222: IL_01ea: ldnull
4223: IL_01eb: stloc 8
4224: IL_01ef: br IL_0249
4226: IL_01f4: ldarg images
4227: IL_01f8: ldc.i4 0
4228: IL_01fd: ceq
4229: IL_01ff: stloc 1
4230: IL_0203: ldloc 1
4231: IL_0207: brtrue IL_01ea
4233: IL_020c: br IL_0005
4235: IL_0211: newobj instance void [mscorlib]System.NullReferenceException::.ctor()
4236: IL_0216: stloc 10
4237: IL_021a: ldloc 10
4238: IL_021e: ret
4240: IL_021f: ldloc 12
4241: IL_0223: ldloc 6
4242: IL_0227: ldlen
4243: IL_0228: conv.i4
4244: IL_0229: clt
4245: IL_022b: ldc.i4.0
4246: IL_022c: ceq
4247: IL_022e: stloc 14
4248: IL_0232: ldc.i4 0
4249: IL_0237: stloc 4
4250: IL_023b: ldloc 14
4251: IL_023f: brtrue IL_0176
4253: IL_0244: br IL_00b8
4255: IL_0249: ldloc 8
4256: IL_024d: ret
4258: IL_024e: ldstr "Warning: Method ends with non empty stack (-38), the output could be wrong!"
4259: IL_0253: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
4260: } // end of method DemoShowcase::PickLanguage

--- ctor tail 12740-12800
12740: IL_09cc: ldarg.0
12741: IL_09cd: ldc.r4 2.5
12742: IL_09d2: stfld float32 DemoShowcase::chapterHoldSeconds
12743: IL_09d7: ldarg.0
12744: IL_09d8: ldc.r4 0.8
12745: IL_09dd: stfld float32 DemoShowcase::chapterFadeSeconds
12746: IL_09e2: ldarg.0
12747: IL_09e3: ldc.i8 4294967295
12748: IL_09ec: stfld int32 DemoShowcase::requestedShot
12749: IL_09f1: ldarg.0
12750: IL_09f2: ldloc 54
12751: IL_09f6: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::chapterColor
12752: IL_09fb: ldarg.0
12753: IL_09fc: call instance void [UnityEngine.CoreModule]UnityEngine.MonoBehaviour::.ctor()
12754: IL_0a01: ret
12756: IL_0a02: newobj instance void class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Slide>::.ctor()
12757: IL_0a07: stloc 1
12758: IL_0a0b: nop
12759: IL_0a0c: newobj instance void DemoShowcase/Slide::.ctor()
12760: IL_0a11: stloc 2
12761: IL_0a15: br IL_0005
12763: IL_0a1a: ldc.i4 5
12764: IL_0a1f: newarr [UnityEngine.CoreModule]UnityEngine.Sprite
12765: IL_0a24: stloc 29
12766: IL_0a28: ldloc 28
12767: IL_0a2c: ldloc 29
12768: IL_0a30: stfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Shot::images
12769: IL_0a35: nop
12770: IL_0a36: br IL_0125
12772: IL_0a3b: ldc.i4 5
12773: IL_0a40: newarr [UnityEngine.CoreModule]UnityEngine.Sprite
12774: IL_0a45: stloc 32
12775: IL_0a49: ldloc 31
12776: IL_0a4d: ldloc 32
12777: IL_0a51: stfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Shot::images
12778: IL_0a56: nop
12779: IL_0a57: br IL_01d7
12781: IL_0a5c: ldc.i4 5
12782: IL_0a61: newarr [UnityEngine.CoreModule]UnityEngine.Sprite
12783: IL_0a66: stloc 41
12784: IL_0a6a: ldloc 40
12785: IL_0a6e: ldloc 41
12786: IL_0a72: stfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Shot::images
12787: IL_0a77: nop
12788: IL_0a78: br IL_0467
12790: IL_0a7d: ldc.i4 5
12791: IL_0a82: newarr [UnityEngine.CoreModule]UnityEngine.Sprite
12792: IL_0a87: stloc 44
12793: IL_0a8
... [truncated 2308 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- ButtonFx::Update 479-846')\nfor j in range(478, 846):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:165]}')\n\" > analysis\\buttonfx_update_il.txt; (Get-Content analysis\\buttonfx_update_il.txt | Measure-Object -Line).Lines; Get-Content analysis\\buttonfx_update_il.txt | Select-Object -First 140"}
~~~~

Output:

~~~~
320
--- ButtonFx::Update 479-846
479: .method private hidebysig
480: instance void Update () cil managed
481: {
482: // Method begins at RVA 0x1b4fbc
483: // Header size: 12
484: // Code size: 916 (0x394)
485: .maxstack 0
486: .locals init (
487: [0] object,
488: [1] class DemoShowcase/ButtonFx,
489: [2] object,
490: [3] object,
491: [4] object,
492: [5] object,
493: [6] bool,
494: [7] float32,
495: [8] float32,
496: [9] float32,
497: [10] object,
498: [11] bool,
499: [12] float32,
500: [13] bool,
501: [14] float32,
502: [15] float32,
503: [16] float32,
504: [17] float32,
505: [18] float32,
506: [19] bool,
507: [20] bool,
508: [21] float32,
509: [22] float32,
510: [23] bool,
511: [24] class [UnityEngine.CoreModule]UnityEngine.Transform,
512: [25] class [UnityEngine.CoreModule]UnityEngine.Transform,
513: [26] valuetype [UnityEngine.CoreModule]UnityEngine.Vector3,
514: [27] valuetype [UnityEngine.CoreModule]UnityEngine.Vector3,
515: [28] bool,
516: [29] bool,
517: [30] valuetype [UnityEngine.CoreModule]UnityEngine.Vector3,
518: [31] float32,
519: [32] float32,
520: [33] bool,
521: [34] bool,
522: [35] bool,
523: [36] bool,
524: [37] object,
525: [38] bool,
526: [39] bool,
527: [40] bool,
528: [41] object,
529: [42] bool,
530: [43] object,
531: [44] float32,
532: [45] native int
533: )
535: IL_0000: ldloc 0
536: IL_0004: pop
537: IL_0005: ldloc 2
538: IL_0009: pop
539: IL_000a: ldloc 3
540: IL_000e: pop
541: IL_000f: ldloc 4
542: IL_0013: pop
543: IL_0014: ldloc 5
544: IL_0018: pop
545: IL_0019: br IL_020e
547: IL_001e: ldc.r4 1
548: IL_0023: stloc 14
549: IL_0027: br IL_022d
551: IL_002c: ldc.i4 0
552: IL_0031: stloc 14
553: IL_0035: br IL_022d
555: IL_003a: ldloc 14
556: IL_003e: conv.r4
557: IL_003f: ldarg.0
558: IL_0040: ldfld float32 DemoShowcase/ButtonFx::k
559: IL_0045: conv.r4
560: IL_0046: sub
561: IL_0047: stloc 12
562: IL_004b: ldloc 12
563: IL_004f: ldc.i4 0
564: IL_0054: conv.r4
565: IL_0055: clt
566: IL_0057: stloc 13
567: IL_005b: ldloc 13
568: IL_005f: brtrue IL_0077
570: IL_0064: br IL_0069
572: IL_0069: ldc.r4 1
573: IL_006e: stloc 21
574: IL_0072: br IL_02f0
576: IL_0077: ldc.r4 -1
577: IL_007c: stloc 21
578: IL_0080: br IL_02f0
580: IL_0085: ldloc 18
581: IL_0089: ldc.r4 1
582: IL_008e: cgt
583: IL_0090: stloc 20
584: IL_0094: ldloc 20
585: IL_0098: brtrue IL_00a7
587: IL_009d: br IL_00a2
589: IL_00a2: br IL_0315
591: IL_00a7: br IL_0315
593: IL_00ac: br IL_0334
595: IL_00b1: ldloc 25
596: IL_00b5: call instance valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Transform::get_localScale()
597: IL_00ba: stloc 26
598: IL_00be: nop
599: IL_00bf: br IL_034d
601: IL_00c4: ldloc 32
602: IL_00c8: ldc.r4 1
603: IL_00cd: cgt
604: IL_00cf: ldc.i4.0
605: IL_00d0: ceq
606: IL_00d2: stloc 34
607: IL_00d6: ldloc 34
608: IL_00da: brtrue IL_00e9
610: IL_00df: br IL_00e4
612: IL_00e4: br IL_00e9
614: IL_00e9: ldloc 24
615: IL_00ed: ldloca 44
616: IL_00f1: call instance void [UnityEngine.CoreModule]UnityEngine.Transform::set_localScale(valuetype [UnityEngine.CoreModule]UnityEngine.Vector3)
617: IL_00f6: br IL_00fb
619: IL_00fb: ldarg.0
620: IL_00fc: ldfld class [UnityEngine.UI]UnityEngine.UI.Graphic DemoShowcase/ButtonFx::fill
621: IL_0101: ldnull
622: IL_0102: call bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEng
623: IL_0107: stloc 28
624: IL_010b: ldloc 28
625: IL_010f: ldc.i4.0
626: IL_0110: ceq
627: IL_0112: stloc 35
628: IL_0116: ldsfld valuetype [UnityEngine.CoreModule]UnityEngine.Vector3 [UnityEngine.CoreModule]UnityEngine.Vector3::oneVector
629: IL_011b: stloc 27
630: IL_011f: ldloc 35
631: IL_0123: brtrue IL_0384
633: IL_0128: br IL_012d
635: IL_012d: ldc.i4 0
636: IL_0132: conv.r4
637: IL_0133: ldloc 18

~~~~


## 122. ASSISTANT (seq 1480, 2027-01-01T12:59:29Z)

### Reasoning

PickLanguage IL matches a18 exactly including null guard (`ldarg images; ldc.i4 0; ceq` at 4226 is `images == null`; brtrue → return null at 4222). Great — fully IL-confirmed. Note one stack warning at 4258 ("Method ends with non empty stack (-38)") — so it's an "isolated note" (maybe PickLanguage wasn't in isolated list? Actually earlier blockers list isolated_il_note included PickLanguage per summary). But logic verified.

ctor: verified except need to verify chapterColor constant 0xFFE6C26E. Let me check where `ldloc 54` is set for chapterColor. Search .ctor lines for 4293440110 (or hex). 0xFFE6C26E = 4293440110? Compute: 0xFFE6C26E = 4293440110? 0xFF000000=4278190080; 0xE6C26E=15123054; sum=4293313134? Let me compute precisely: 0xE6=230, 0xC2=194, 0x6E=110 → Color32(230,194,110,255) = 0xFFE6C26E. In decimal: 255*16777216 = 4278190080; 230*65536=15073280; 194*256=49664; 110 → total 4293313134. My print at 12750 shows ldloc 54, and the only ldc.i8 near is 4294967295 at 12747 (requestedShot -1). Hmm, maybe chapterColor's constant got attached to a `ldc.i8 4293313134` elsewhere then local 54 is reused? Actually look at lines just before 12746: chapterFadeSeconds stfld at 12745. Then 12746 ldarg.0, 12747 ldc.i8 4294967295, 12748 stfld requestedShot, 12749 ldarg.0, 12750 ldloc 54, 12751 stfld chapterColor. So maybe Cpp2IL misparented the constant: the `ldc.i8 4293313134; pop` block for chapterColor got dropped/lifted before, and local 54 is the Color temp that was left from previous assignment? Let me search .ctor lines 11990-12751 for `4293313134` or `ldc.i8` values. Let me list all ldc.i8 in .ctor.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib,re\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- ctor ldc.i8 and ldloc 54 uses')\nfor j in range(11935, 12798):\n    s=il[j].strip()\n    if 'ldc.i8' in s or 'ldloc 54' in s or 'stloc 54' in s or 'chapterColor' in s or 'initobj' in s:\n        print(f'{j+1}: {s[:160]}')\nprint()\nprint('--- ButtonFx::Update rest 140-320')\n\"; Get-Content analysis\\buttonfx_update_il.txt | Select-Object -Skip 140 -First 185"}
~~~~

Output:

~~~~
--- ctor ldc.i8 and ldloc 54 uses
12696: IL_091e: ldc.i8 4278848270
12710: IL_0954: ldc.i8 4289647336
12713: IL_095f: ldloc 54
12715: IL_0968: ldc.i8 4292405491
12718: IL_0973: ldloc 54
12720: IL_097c: ldc.i8 4288063929
12723: IL_0987: ldloc 54
12725: IL_0990: ldc.i8 4284633841
12728: IL_099b: ldloc 54
12730: IL_09a4: ldc.i8 4291850295
12733: IL_09af: ldloc 54
12735: IL_09b8: ldc.i8 4285448934
12738: IL_09c3: ldloc 54
12747: IL_09e3: ldc.i8 4294967295
12750: IL_09f2: ldloc 54
12751: IL_09f6: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::chapterColor

--- ButtonFx::Update rest 140-320
638: IL_0137: cgt
639: IL_0139: stloc 36
640: IL_013d: ldloc 36
641: IL_0141: brtrue IL_0172
643: IL_0146: br IL_014b
645: IL_014b: ldloc 18
646: IL_014f: ldc.r4 1
647: IL_0154: cgt
648: IL_0156: stloc 38
649: IL_015a: ldloc 38
650: IL_015e: brtrue IL_016d
652: IL_0163: br IL_0168
654: IL_0168: br IL_0172
656: IL_016d: br IL_0172
658: IL_0172: ldarg.0
659: IL_0173: ldfld class [UnityEngine.UI]UnityEngine.UI.Graphic DemoShowcase/ButtonFx::fill
660: IL_0178: ldloca 27
661: IL_017c: call instance void [UnityEngine.UI]UnityEngine.UI.Graphic::set_color(valuetype [UnityEngine.CoreModule]UnityEngine.Color)
662: IL_0181: ldloc 30
663: IL_0185: stloc 27
664: IL_0189: br IL_0384
666: IL_018e: ldarg.0
667: IL_018f: ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase/ButtonFx::label
668: IL_0194: ldnull
669: IL_0195: call bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]UnityEng
670: IL_019a: stloc 29
671: IL_019e: ldloc 29
672: IL_01a2: ldc.i4.0
673: IL_01a3: ceq
674: IL_01a5: stloc 39
675: IL_01a9: ldloc 39
676: IL_01ad: brtrue IL_0389
678: IL_01b2: br IL_01b7
680: IL_01b7: ldc.i4 0
681: IL_01bc: conv.r4
682: IL_01bd: ldloc 18
683: IL_01c1: cgt
684: IL_01c3: stloc 40
685: IL_01c7: ldloc 40
686: IL_01cb: brtrue IL_01fa
688: IL_01d0: br IL_01d5
690: IL_01d5: ldloc 18
691: IL_01d9: ldc.r4 1
692: IL_01de: cgt
693: IL_01e0: ldc.i4.0
694: IL_01e1: ceq
695: IL_01e3: stloc 42
696: IL_01e7: ldloc 42
697: IL_01eb: brtrue IL_01fa
699: IL_01f0: br IL_01f5
701: IL_01f5: br IL_01fa
703: IL_01fa: ldarg.0
704: IL_01fb: ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase/ButtonFx::label
705: IL_0200: ldloca 27
706: IL_0204: call instance void [UnityEngine.UI]UnityEngine.UI.Graphic::set_color(valuetype [UnityEngine.CoreModule]UnityEngine.Color)
707: IL_0209: br IL_0389
709: IL_020e: ldarg.0
710: IL_020f: ldfld bool DemoShowcase/ButtonFx::hovering
711: IL_0214: ldc.i4 0
712: IL_0219: ceq
713: IL_021b: stloc 6
714: IL_021f: ldloc 6
715: IL_0223: brtrue IL_002c
717: IL_0228: br IL_001e
719: IL_022d: call float32 [UnityEngine.CoreModule]UnityEngine.Time::get_unscaledDeltaTime()
720: IL_0232: stloc 7
721: IL_0236: ldloc 7
722: IL_023a: conv.r4
723: IL_023b: ldc.r4 7
724: IL_0240: conv.r4
725: IL_0241: mul
726: IL_0242: stloc 8
727: IL_0246: ldloc 14
728: IL_024a: conv.r4
729: IL_024b: ldarg.0
730: IL_024c: ldfld float32 DemoShowcase/ButtonFx::k
731: IL_0251: conv.r4
732: IL_0252: sub
733: IL_0253: stloc 9
734: IL_0257: ldloc 9
735: IL_025b: ldstr "Unmanaged memory load: [181F44CD0]"
736: IL_0260: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
737: IL_0265: ldc.i4.0
738: IL_0266: conv.i
739: IL_0267: and
740: IL_0268: stloc 10
741: IL_026c: ldloc 8
742: IL_0270: ldloc 10
743: IL_0274: clt
744: IL_0276: ldc.i4.0
745: IL_0277: ceq
746: IL_0279: stloc 11
747: IL_027d: ldloc 11
748: IL_0281: brtrue IL_028b
750: IL_0286: br IL_003a
752: IL_028b: ldloc 14
753: IL_028f: conv.r4
754: IL_0290: ldloc 14
755: IL_0294: conv.r4
756: IL_0295: add
757: IL_0296: stloc 15
758: IL_029a: ldarg.0
759: IL_029b: ldloc 14
760: IL_029f: stfld float32 DemoShowcase/ButtonFx::k
761: IL_02a4: ldloc 14
762: IL_02a8: conv.r4
763: I
... [truncated 2259 chars]
~~~~


## 123. ASSISTANT (seq 1490, 2027-01-01T12:59:36Z)

### Reasoning

Now ButtonFx::Update IL is revealing: the lifted IL is heavily damaged (it lacks calls to Mathf.Abs, Mathf.Sign, Mathf.Clamp01, Color.Lerp, and misses the 0.04 press constant; and the code is full of garbage control flow and a `Warning: Method ends with non empty stack (-B0)` note). So ButtonFx.Update's numeric coefficients (7, 18, 3, 1, -1 from IL) are partly confirmed: 7 (IL_023b), 18 (IL_035b), 3 (IL_02b3), 1/-1 from Sign; hovering→1/0 confirmed; pressing branch confirmed; fill/label non-null set_color confirmed; but `0.04f` press shrink coefficient, `Mathf.Clamp01`, `Color.Lerp`, hoverScale lerp formula, dt*18 clamp, etc. are NOT confirmed from this IL — they are inferred/erased (the pseudo-IL has `ldloc 10` with value 0 replacing Mathf.Abs call etc.). So ButtonFx.Update: a18's formula is a HYPOTHESIS reconstruction (inferred from IL constants 7/18/3 + state fields) — and a18 has no HYPOTHESIS label there. That's another untagged inferred site worth adding. Wait, was it in the earlier 6 inferred semantics? No — the 6 were Breathing, clickHint color, crossfade color, SetDots colors, ShowCard colors, loops. ButtonFx.Update wasn't listed (tam08 report maybe treated it as IL-resolved). This is a new finding from the owner's requested verification: ButtonFx.Update has 1 unmanaged load + stack warning, and the pseudo-IL erased the math calls; `0.04f` is not in IL; so the press-shrink and Lerp behavior is an untagged inferred hypothesis. Let me double check raw baseline / tam08 WIP / a18 ButtonFx.Update to confirm identical, and whether raw has the same code (maybe raw had the same lines, meaning it came from a raw decompile). Let me check raw baseline lines around ButtonFx.Update. Also Slide::GetImages has notes `Method not found @18101C140` and `Unmanaged memory load: [v221 @ stack_-30+10]`. Let me view that IL segment (lines 55-218) to verify a18's GetImages semantics and identify what the @18101C140 call is (likely a List<Shot>.Enumerator or something in the foreach loop). We already saw calls list: op_Inequality x2, List.Add x2, PickLanguage x2, Enumerator<Shot>.Dispose, Enumerator<object>.MoveNext — no GetEnumerator call visible? Let me look at the IL around line 118 and rest of GetImages.

Also check chapterColor in .ctor: `ldloc 54` without a visible constant for chapterColor; all other colors: ldc.i8 value then pop, ldarg.0, ldloc 54, stfld. For chapterColor there's no `ldc.i8 4293313134; pop` before it. Is 4293313134 present anywhere in the class IL? Let me search. If missing, the chapterColor value 230,194,110,255 is NOT IL-confirmed — it's inferred! It's possible the sequence is: `ldc.i8 4294967295` at 12747 is actually ... no, that's requestedShot = -1. Hmm wait — the pattern for earlier fields: e.g. backgroundColor:
```
12696: ldc.i8 4278848270
(pop)
ldarg.0
ldloc 54
stfld backgroundColor
```
Actually the print shows 12696 ldc.i8, then 12698 ldarg.0? The printed context had lines 12696-12699: 12696 ldc.i8 4278848270, 12697 pop, 12698 ldarg.0, 12699 ldc.i4 1...? Wait output line numbering from my context print might merge non-adjacent? No: it printed all non-empty lines. Let me print .ctor lines 12690-12760 fully without filtering. The earlier output showed at 12698 `ldarg.0`, 12699 `ldc.i4 1`, 12700 stfld showOnLoadAfterChoice. Then 12701 ldarg.0, 12702 ldc.r4 0.5, 12703 stfld fadeSeconds... and 12704 ldarg.0, 12705 ldc.r4 3.5 ... 12707 ldarg.0, 12708 ldc.r4 0.8 ... 12710 ldc.i8 4289647336, 12711 pop, 12712 ldarg.0, 12713 ldloc 54, 12714 stfld backgroundColor. So indeed, each Color is preceded by `ldc.i8 <packed rgba>; pop` then `ldarg.0; ldloc 54; stfld`. For chapterColor at 12749-12751 there is `ldarg.0; ldloc 54; stfld chapterColor` with NO preceding `ldc.i8` value; the only ldc.i8 is 4294967295 at 12747 used by requestedShot stfld at 12748. So chapterColor's constant was lost/erased in the pseudo-IL (probably local 54 is left over). So chapterColor = Color32(230,194,110,255) is an untagged HYPOTHESIS (not IL-confirmed) unless the value appears elsewhere in IL (e.g. 0xE6C26E = 15123054, or the float values 0.902,0.761,0.431). Let me search the class IL for those immediates and for "0.902".

Wait, but maybe chapterColor uses `ldloc 54` which was set earlier to the last Color computed (mColor?) and pseudo-IL dropped the ldc.i8 because of stack damage. Either way, the constant is not visible at the assignment, so should be flagged as inferred. Let me verify the IL pattern for chapterColor precisely by printing lines 12690-12755 raw.

Also verify raw baseline .ctor chapterColor value vs a18 — likely same raw code. Raw baseline is the raw ILSpy decompile (compiles with 593 errors? raw is csrc from ilspy_all with markers). Let me compare.

Also check `ldc.i8 4293313134` globally.

Let me also check the demo's `PickLanguage` note: there's a stack warning at line 4258 at method end (PickLanguage has 1 other_note, as inventory showed notes unresolved_call 0/unmanaged 0/other_note 0? Wait inventory for PickLanguage printed notes all zeros! But line 4258 is a Warning inside PickLanguage 4041-4260. Why wasn't it counted? Because parse_demo_il.py likely classifies it only if `Warning:` appears? Let me check: inventory note_counts keys show only unresolved_call, unmanaged_load, indirect_jump, invalid_instruction, other_note — and note_strings [] for PickLanguage. But there is clearly a `NoteDecompilerIssue("Warning: Method ends with non empty stack (-38)...")` at line 4259. Maybe parse counted notes using `"Warning"` only for certain patterns? Earlier audit totals: stack_or_operand_warning: 21. Yet PickLanguage's warning wasn't captured. Possibly the parser's method boundaries: PickLanguage method range is 4041-4260, and the warning at 4258-4259 should be within. Let me check parse_demo_il.py classification logic; maybe it only matches `ldstr "Warning: ..."` followed by `NoteDecompilerIssue`? It should. Let me inspect. There may be a discrepancy in the inventory (other_note/stack warnings not counted per-method). The total note sites 142 includes all NoteDecompilerIssue calls; my inventory earlier said 142 sites. Let me count raw NoteDecompilerIssue calls per method directly to see whether PickLanguage has 1. Wait the inventory method notes dict: {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} — but earlier summary said note categories: unresolved_call 55, unmanaged_load 59, stack_or_operand_warning 21, indirect_jump 3, invalid_instruction 2, indirect_call 2 = 142. And 26 methods with notes. Hmm, but if per-method notes didn't count stack warnings, then PickLanguage shows 0. Maybe inventory per-method stores notes differently. Let me check parse_demo_il.py and the inventory entries for a known stack-warning method (e.g. PickLanguage, Start). This matters for the blocker inventory accuracy: the blockers JSON says 18 isolated_il_note including PickLanguage, so audit_demoshowcase.py presumably uses a different classification. Let me check the raw inventory count and blockers to ensure consistency.

Let me inspect:
1. .ctor lines 12690-12755 raw and search for chapterColor constant.
2. Slide::GetImages IL 55-218.
3. parse_demo_il.py note counting; check PickLanguage entry and blockers entry for PickLanguage/ButtonFx.Update/GetImages.
4. raw baseline versions of ButtonFx.Update and .ctor chapterColor.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib,re\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- raw ctor 12690-12756')\nfor j in range(12689, 12756):\n    s=il[j].rstrip()\n    if s.strip(): print(f'{j+1}: {s.strip()[:150]}')\nprint()\nprint('search 4293313134 / 15123054 anywhere in class IL:', [i+1 for i,l in enumerate(il) if '4293313134' in l or '15123054' in l])\nprint('raw chapterColor mentions in full class IL:', [i+1 for i,l in enumerate(il) if 'chapterColor' in l][:30])\n\""}
~~~~

Output:

~~~~
--- raw ctor 12690-12756
12690: IL_0909: stfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Link> DemoShowcase::links
12691: IL_090e: ldarg.0
12692: IL_090f: ldstr "Scenes/StartMenu"
12693: IL_0914: stfld string DemoShowcase::titleSceneName
12694: IL_0919: br IL_091e
12696: IL_091e: ldc.i8 4278848270
12697: IL_0927: pop
12698: IL_0928: ldarg.0
12699: IL_0929: ldc.i4 1
12700: IL_092e: stfld bool DemoShowcase::showOnLoadAfterChoice
12701: IL_0933: ldarg.0
12702: IL_0934: ldc.r4 0.5
12703: IL_0939: stfld float32 DemoShowcase::fadeSeconds
12704: IL_093e: ldarg.0
12705: IL_093f: ldc.r4 3.5
12706: IL_0944: stfld float32 DemoShowcase::poseSeconds
12707: IL_0949: ldarg.0
12708: IL_094a: ldc.r4 0.8
12709: IL_094f: stfld float32 DemoShowcase::poseFadeSeconds
12710: IL_0954: ldc.i8 4289647336
12711: IL_095d: pop
12712: IL_095e: ldarg.0
12713: IL_095f: ldloc 54
12714: IL_0963: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::backgroundColor
12715: IL_0968: ldc.i8 4292405491
12716: IL_0971: pop
12717: IL_0972: ldarg.0
12718: IL_0973: ldloc 54
12719: IL_0977: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::frameColor
12720: IL_097c: ldc.i8 4288063929
12721: IL_0985: pop
12722: IL_0986: ldarg.0
12723: IL_0987: ldloc 54
12724: IL_098b: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::textColor
12725: IL_0990: ldc.i8 4284633841
12726: IL_0999: pop
12727: IL_099a: ldarg.0
12728: IL_099b: ldloc 54
12729: IL_099f: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::subTextColor
12730: IL_09a4: ldc.i8 4291850295
12731: IL_09ad: pop
12732: IL_09ae: ldarg.0
12733: IL_09af: ldloc 54
12734: IL_09b3: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::sColor
12735: IL_09b8: ldc.i8 4285448934
12736: IL_09c1: pop
12737: IL_09c2: ldarg.0
12738: IL_09c3: ldloc 54
12739: IL_09c7: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::mColor
12740: IL_09cc: ldarg.0
12741: IL_09cd: ldc.r4 2.5
12742: IL_09d2: stfld float32 DemoShowcase::chapterHoldSeconds
12743: IL_09d7: ldarg.0
12744: IL_09d8: ldc.r4 0.8
12745: IL_09dd: stfld float32 DemoShowcase::chapterFadeSeconds
12746: IL_09e2: ldarg.0
12747: IL_09e3: ldc.i8 4294967295
12748: IL_09ec: stfld int32 DemoShowcase::requestedShot
12749: IL_09f1: ldarg.0
12750: IL_09f2: ldloc 54
12751: IL_09f6: stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::chapterColor
12752: IL_09fb: ldarg.0
12753: IL_09fc: call instance void [UnityEngine.CoreModule]UnityEngine.MonoBehaviour::.ctor()
12754: IL_0a01: ret
12756: IL_0a02: newobj instance void class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Slide>::.ctor()

search 4293313134 / 15123054 anywhere in class IL: []
raw chapterColor mentions in full class IL: [3951, 8222, 8240, 12751]

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nil=pathlib.Path(r'C:\\taming\\_xfer\\DemoShowcase.class.il.txt').read_text(encoding='utf-8').splitlines()\nprint('--- Slide::GetImages 55-218')\nfor j in range(54, 219):\n    s=il[j].strip()\n    if s: print(f'{j+1}: {s[:160]}')\n\" | Select-Object -First 170"}
~~~~

Output:

~~~~
--- Slide::GetImages 55-218
55: .method public hidebysig
56: instance class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite> GetImages () cil managed
57: {
58: // Method begins at RVA 0x1b4cb4
59: // Header size: 12
60: // Code size: 398 (0x18e)
61: .maxstack 0
62: .locals init (
63: [0] class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>,
64: [1] class [UnityEngine.CoreModule]UnityEngine.Sprite,
65: [2] bool,
66: [3] bool,
67: [4] object,
68: [5] bool,
69: [6] object,
70: [7] bool,
71: [8] class [UnityEngine.CoreModule]UnityEngine.Sprite,
72: [9] bool,
73: [10] bool,
74: [11] object,
75: [12] class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>,
76: [13] object,
77: [14] bool,
78: [15] bool,
79: [16] bool,
80: [17] class [UnityEngine.CoreModule]UnityEngine.Sprite,
81: [18] class DemoShowcase/Slide,
82: [19] valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>,
83: [20] valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<object>
84: )
86: IL_0000: br IL_0126
88: IL_0005: br IL_000a
90: IL_000a: ldloc 1
91: IL_000e: ldnull
92: IL_000f: call bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]Uni
93: IL_0014: stloc 2
94: IL_0018: ldloc 2
95: IL_001c: ldc.i4.0
96: IL_001d: ceq
97: IL_001f: stloc 3
98: IL_0023: ldloc 3
99: IL_0027: brtrue IL_0043
101: IL_002c: br IL_0031
103: IL_0031: ldloc 0
104: IL_0035: ldloc 1
105: IL_0039: call instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)
106: IL_003e: br IL_0043
108: IL_0043: ldarg.0
109: IL_0044: ldfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses
110: IL_0049: ldc.i4 0
111: IL_004e: ceq
112: IL_0050: stloc 5
113: IL_0054: ldloc 5
114: IL_0058: brtrue IL_0144
116: IL_005d: br IL_0062
118: IL_0062: ldstr "Method not found @18101C140"
119: IL_0067: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
120: IL_006c: nop
121: IL_006d: br IL_014e
123: IL_0072: ldloc 11
124: IL_0076: ldc.i4 0
125: IL_007b: ceq
126: IL_007d: stloc 16
127: IL_0081: ldloc 16
128: IL_0085: brtrue IL_00b1
130: IL_008a: br IL_008f
132: IL_008f: ldstr "Unmanaged memory load: [v221 @ stack_-30+10]"
133: IL_0094: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
134: IL_0099: ldc.i4.0
135: IL_009a: conv.i
136: IL_009b: call class [UnityEngine.CoreModule]UnityEngine.Sprite DemoShowcase::PickLanguage(class [UnityEngine.CoreModule]UnityEngine.Sprite[])
137: IL_00a0: stloc 17
138: IL_00a4: ldloc 17
139: IL_00a8: stloc 8
140: IL_00ac: br IL_0149
142: IL_00b1: ldnull
143: IL_00b2: stloc 8
144: IL_00b6: br IL_0149
146: IL_00bb: ldloc 8
147: IL_00bf: ldnull
148: IL_00c0: call bool [UnityEngine.CoreModule]UnityEngine.Object::op_Inequality(class [UnityEngine.CoreModule]UnityEngine.Object, class [UnityEngine.CoreModule]Uni
149: IL_00c5: stloc 9
150: IL_00c9: ldloc 9
151: IL_00cd: ldc.i4.0
152: IL_00ce: ceq
153: IL_00d0: stloc 14
154: IL_00d4: nop
155: IL_00d5: ldloc 14
156: IL_00d9: brtrue IL_014e
158: IL_00de: br IL_00e3
160: IL_00e3: ldloc 0
161: IL_00e7: ldc.i4 0
162: IL_00ec: ceq
163: IL_00ee: stloc 10
164: IL_00f2: ldloc 10
165: IL_00f6: brtrue IL_0174
167: IL_00fb: br IL_0100
169: IL_0100: ldloc 0
170: IL_0104: ldloc 8
171: IL_0108: call instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)
172: IL_010d: nop
173: IL_010e: br IL_014e
175: IL_0113: ldloca 20
176: IL_0117: call instance void valuetype [mscorlib]System.Collections.Generic.List`1/Enumerator<class DemoShowcase/Shot>::Dispose()
177: IL_011c: br IL_0144
179: IL_0121: ldlo
... [truncated 1336 chars]
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\nb=json.load(open('analysis/blockers_demoshowcase.json'))\nprint(type(b), list(b.keys())[:6])\nfor x in b['blockers']:\n    if any(k in x['method'] for k in ('PickLanguage','ButtonFx::Update','GetImages','.ctor','Build')):\n        print('==', x['method'], x['blocker_kind'], x.get('note_counts'), x.get('dump_lines'), x.get('a18_resolution',''))\n        print('   a18_counterpart', json.dumps(x.get('a18_counterpart'))[:300])\nprint('total', len(b['blockers']), b.get('summary') or b.get('totals'))\n\"; Select-String -Path tools\\parse_demo_il.py -Pattern 'Warning|other_note|note_strings|notes' | Select-Object -First 30"}
~~~~

Output:

~~~~
<class 'dict'> ['task', 'file', 'auditor', 'dll_variant', 'full_dump_sha256', 'filtered_class_il_lf_sha256']
== Slide::GetImages isolated_il_note {'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1} 55-218 a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).
   a18_counterpart [{"cs_type": "DemoShowcase/Slide", "cs_method": "GetImages", "cs_lines": "31-54", "markers": 0, "hypothesis_labels": 0, "il_notes": 3}]
== Slide::.ctor isolated_il_note {'unresolved_call': 1} 220-259 a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({'unresolved_call': 1}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).
   a18_counterpart []
== Shot::.ctor isolated_il_note {'unresolved_call': 1} 270-299 a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({'unresolved_call': 1}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).
   a18_counterpart []
== ButtonFx::Update isolated_il_note {'unmanaged_load': 1, 'stack_or_operand_warning': 1} 479-846 a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({'unmanaged_load': 1, 'stack_or_operand_warning': 1}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).
   a18_counterpart [{"cs_type": "DemoShowcase/ButtonFx", "cs_method": "Update", "cs_lines": "135-162", "markers": 0, "hypothesis_labels": 0, "il_notes": 2}]
== DemoShowcase::PickLanguage isolated_il_note {'stack_or_operand_warning': 1} 4041-4260 a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({'stack_or_operand_warning': 1}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning).
   a18_counterpart [{"cs_type": "DemoShowcase", "cs_method": "PickLanguage", "cs_lines": "1266-1266", "markers": 0, "hypothesis_labels": 0, "il_notes": 1}, {"cs_type": "DemoShowcase", "cs_method": "PickLanguage", "cs_lines": "1268-1268", "markers": 0, "hypothesis_labels": 0, "il_notes": 1}, {"cs_type": "DemoShowcase",
== DemoShowcase::Build pseudo_il_stack_arg_damage {'unresolved_call': 9, 'unmanaged_load': 25} 6493-10498 a18 rebuilds Build() with 4 HYPOTHESIS sites; structure/strings/calls/fields/constants IL-confirmed; layout arguments inferred.
   a18_counterpart [{"cs_type": "DemoShowcase", "cs_method": "Build", "cs_lines": "1603-1742", "markers": 0, "hypothesis_labels": 3, "il_notes": 34}]
total 26 None

tools\parse_demo_il.py:35:    return "other_note"
tools\parse_demo_il.py:57:                "notes": {"unresolved_call": 0, "unmanaged_load": 0, "indirect_jump": 0, 
"invalid_instruction": 0, "other_note": 0},
tools\parse_demo_il.py:58:                "note_strings": [],
tools\parse_demo_il.py:94:                        if cat != "other_note" or "Note" in s or s.startswith("Unres") or 
s.startswith("Invalid"):
tools\parse_demo_il.py:99:                                cur["notes"][k] += 1
tools\parse_demo_il.py:100:                                cur["note_strings"].append(s)
tools\parse_demo_il.py:136:            "unresolved_call": sum(m["notes"]["unresolved_call"] for m in methods),
tools\parse_demo_il.py:137:            "unmanaged_load": sum(m["notes"]["unmanaged_load"] for m in methods),
tools\parse_demo_il.py:138:            "indirect_jump": sum(m["notes"]["indirect_jump"] for m in methods),
tools\parse_demo_il.py:139:            "invalid_instruction": sum(m["notes"]["invalid_instruction"] for m in methods),
tools\parse_demo_il.py:140:            "other_note": sum(m["notes"]["other_note"] for m in methods),
tools\parse_demo_il.py:148:        n = sum(m["notes"].values())
tools\parse_demo_il.py:149:        print(f"{m['nam
... [truncated 303 chars]
~~~~


## 124. ASSISTANT (seq 1508, 2027-01-01T12:59:56Z)

### Reasoning

Interesting discrepancy: inventory JSON per-method `notes` show 0 for PickLanguage and Slide::GetImages, while blockers JSON shows notes properly (stack_or_operand_warning etc.). Wait — inventory per-method keys had `notes` dict with 5 categories, and no 'stack_or_operand_warning' category — where did blockers get its data? Probably audit_demoshowcase.py has its own parser (function parse_il_methods?) scanning note lines directly. Let me check: the inventory demo class IL printed `total_note_sites: 142` and note_categories included stack_or_operand_warning: 21 — but wait that was in audit output (from another parser). Actually the `demoshowcase_il_inventory.json` `totals` may include `other_note` etc. Let me check the totals and how note classification works in parse_demo_il.py. The per-method notes printed all zeros for PickLanguage, but blockers list shows PickLanguage 1 stack warning. So blockers are computed by audit_demoshowcase.py's own logic, which re-scans the IL. The inventory JSON is slightly stale (parse_demo_il.py only counted some). Hmm but summary line printed from audit: `"note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}` — that's in audit JSON 'il' probably computed separately. So inventory per-method note fields are inconsistent (5 categories with other_note=0 vs audit uses 6 categories). Let me verify the parse_demo_il.py code to see if there's a bug: line 35 returns "other_note", and line 94 checks `if cat != "other_note" or "Note" in s or ...` — weird. Let me read parse_demo_il.py lines 20-150.

Actually more important for the added verification: I found two new findings:
1. `chapterColor` in `.ctor`: IL line 12750 loads local 54 with no immediate; the packed Color32 constant 0xFFE6C26E (4293313134) does not appear anywhere in the class IL. a18's value `new Color32(230, 194, 110, 255)` is therefore inferred (probably taken from raw ILSpy decompile of `.ctor` which would show the actual Color32 call!). Wait — raw baseline is raw ilspy decompile from the same DLL and includes the actual C# literal. Let me check raw baseline .ctor chapterColor! Raw baseline file `baseline\DemoShowcase.cs` line ~? If raw shows `new Color32(230, 194, 110, byte.MaxValue)` then the constant IS recoverable from the raw decompile (the raw ILSpy C# is a decompilation of the actual IL, not pseudo-IL). Hmm but the raw baseline is likely the Cpp2IL/ILSpy output — is the raw based on the same lifted IL or a clean ILSpy decompile? Earlier we saw fresh ilspy11 decompile (ilspy_all\DemoShowcase.cs) 4,570 lines with 766 markers; raw baseline (138,228 B) with 679 markers and 593 errors. So baseline\DemoShowcase.cs is probably Cpp2IL-recovered C# with NoteDecompilerIssue markers. a18's chapterColor value might come from baseline raw .ctor. Let me check baseline\DemoShowcase.cs .ctor chapterColor and the fresh ILSpy decompile for chapterColor. If fresh ILSpy C# shows `new Color32(230, 194, 110, 255)` (the real value), then it's confirmed by the clean decompile even though pseudo-IL dropped the immediate.

Let me search:
- baseline\DemoShowcase.cs for chapterColor
- ilspy_all\DemoShowcase.cs for chapterColor
- raw baseline ButtonFx.Update vs a18 (identical?).
- raw baseline PickLanguage.

Also verify ButtonFx.Update against fresh ILSpy C#: `C:\taming\ilspy_all\DemoShowcase.cs` might have the true body with markers? Let me search it for `class ButtonFx` Update. If the fresh ILSpy11 C# has the real body (with maybe markers), we can check whether 0.04f and Lerp appear there. That will tell whether a18's ButtonFx.Update matches the real IL (just pseudo-IL lift dropped calls) or is inferred.

Let me check these.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path baseline\\DemoShowcase.cs -Pattern 'chapterColor' -Context 1,1 | Select-Object -First 4 | ForEach-Object { $_.Line.Trim() }; \"--- ilspy_all\"; Select-String -Path C:\\taming\\ilspy_all\\DemoShowcase.cs -Pattern 'chapterColor' -Context 1,1 | Select-Object -First 4 | ForEach-Object { $_.Line.Trim() }; \"--- baseline ButtonFx.Update\"; $l = Get-Content baseline\\DemoShowcase.cs; $m = Select-String -Path baseline\\DemoShowcase.cs -Pattern 'private void Update\\(\\)' | Select-Object -First 1; $s=$m.LineNumber; for ($i=$s; $i -le $s+45; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
private Color chapterColor;
_ = chapterColor;
_ = chapterColor;
chapterColor = color;
--- ilspy_all
private Color chapterColor;
_ = chapterColor;
_ = chapterColor;
chapterColor = val;
--- baseline ButtonFx.Update
     : }
    1: using System;
    2: using System.Collections;
    3: using System.Collections.Generic;
    4: using System.Diagnostics;
    5: using System.Runtime.CompilerServices;
    6: using Cpp2ILInjected;
    7: using UnityEngine;
    8: using UnityEngine.EventSystems;
    9: using UnityEngine.SceneManagement;
   10: using UnityEngine.UI;
   11: 
   12: public class DemoShowcase : MonoBehaviour
   13: {
   14: 	[Serializable]
   15: 	public class Slide
   16: 	{
   17: 		[Tooltip("Capture per language: 0 Japanese, 1 English, 2 Korean, 3 Chinese Traditional, 4 Chinese Simplified. Empty slots use Korean, then English")]
   18: 		public Sprite[] images;
   19: 
   20: 		[Tooltip("More captures (e.g. pose 2, pose 3) shown in turn after the first one, crossfading. Same language order")]
   21: 		public List<Shot> morePoses;
   22: 
   23: 		public string titleKey;
   24: 
   25: 		public string captionKey;
   26: 
   27: 		public Sprite GetImage()
   28: 		{
   29: 			return PickLanguage(images);
   30: 		}
   31: 
   32: 		public unsafe List<Sprite> GetImages()
   33: 		{
   34: 			//IL_00a0: Expected Obj, but got I
   35: 			List<Sprite> list = new List<Sprite>();
   36: 			Sprite sprite = PickLanguage(images);
   37: 			if (sprite != null)
   38: 			{
   39: 				list.Add(sprite);
   40: 			}
   41: 			if (morePoses != null)
   42: 			{
   43: 				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
   44: 				List<object>.Enumerator enumerator = default;
   45: 				object obj = default;

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\taming\\ilspy_all; Select-String -Path DemoShowcase.cs -Pattern 'class ButtonFx' | ForEach-Object { $_.LineNumber }; $l=Get-Content DemoShowcase.cs; $m=Select-String -Path DemoShowcase.cs -Pattern 'void Update\\(\\)' | Select-Object -First 3; $m | ForEach-Object { \"match at $($_.LineNumber): $($_.Line.Trim())\" }; $s=($m | Select-Object -First 1).LineNumber; for ($i=$s-2; $i -le $s+60; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] }"}
~~~~

Output:

~~~~
105
match at 167: private void Update()
  165: 		}
  166: 
  167: 		private void Update()
  168: 		{
  169: 			//IL_0035: Expected F4, but got I4
  170: 			//IL_0267: Unknown result type (might be due to invalid IL or missing references)
  171: 			//IL_026c: Expected Obj, but got Unknown
  172: 			//IL_0274: Invalid comparison between F4 and Obj
  173: 			//IL_00b5: Unknown result type (might be due to invalid IL or missing references)
  174: 			//IL_00ba: Unknown result type (might be due to invalid IL or missing references)
  175: 			//IL_0116: Unknown result type (might be due to invalid IL or missing references)
  176: 			//IL_011b: Unknown result type (might be due to invalid IL or missing references)
  177: 			//IL_0181: Unknown result type (might be due to invalid IL or missing references)
  178: 			//IL_0185: Unknown result type (might be due to invalid IL or missing references)
  179: 			float num = ((!hovering) ? 0f : 1f);
  180: 			float unscaledDeltaTime = Time.unscaledDeltaTime;
  181: 			float num2 = unscaledDeltaTime * 7f;
  182: 			float num3 = num - k;
  183: 			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
  184: 			object obj = num3 & 0;
  185: 			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
  186: 			{
  187: 				float num4 = num - k;
  188: 				float num5 = ((num4 < 0f) ? (-1f) : 1f);
  189: 				float num6 = num5 * num2;
  190: 				num = num6 + k;
  191: 			}
  192: 			float num7 = num + num;
  193: 			k = num;
  194: 			float num8 = num * num;
  195: 			float num9 = 3f - num7;
  196: 			float num10 = num8 * num9;
  197: 			if (0f > num10 || !(num10 > 1f))
  198: 			{
  199: 			}
  200: 			if (pressing)
  201: 			{
  202: 			}
  203: 			Transform transform = ((Component)this).transform;
  204: 			Transform transform2 = ((Component)this).transform;
  205: 			Vector3 localScale = transform2.localScale;
  206: 			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
  207: 			float num11 = unscaledDeltaTime2 * 18f;
  208: 			if (0f > num11 || num11 > 1f)
  209: 			{
  210: 			}
  211: 			float num12 = default;
  212: 			transform.localScale = (Vector3)(ref num12);
  213: 			bool flag = (Object)(object)fill != (Object)null;
  214: 			bool flag2 = !flag;
  215: 			Vector3 val = Vector3.oneVector;
  216: 			if (!flag2)
  217: 			{
  218: 				if (0f > num10 || !(num10 > 1f))
  219: 				{
  220: 				}
  221: 				fill.color = (Color)(ref val);
  222: 				Vector3 val2 = default;
  223: 				val = val2;
  224: 			}
  225: 			if ((Object)(object)label != (Object)null)
  226: 			{
  227: 				if (0f > num10 || num10 > 1f)

~~~~


## 125. ASSISTANT (seq 1522, 2027-01-01T13:00:07Z)

### Reasoning

The fresh ILSpy11 decompile (ilspy_all/DemoShowcase.cs) also has garbage for ButtonFx.Update (markers), with the same structure: 7f, 18f, k, hovering, pressing; the 0.04 / Lerp calls are lost in both. So ButtonFx.Update's exact hover/press tween constants and color interpolation are inferred in a18: the IL confirms structure fields hovering/pressing/k, dt*7, smoothstep k*k*(3-2k), dt*18, Vector3.one, localScale, fill/label set_color, and constants 1/-1 (sign); the 0.04 press shrink and Color.Lerp colors are NOT in the IL and are HYPOTHESIS. Note a18 lines 152: `scale = ((!pressing) ? 1f : (1f - 0.04f * num5));` and lines 156/160 Lerp with fillNormal/fillHover etc. Specifically 0.04f doesn't appear in IL or in raw decompile? Let me check raw baseline lines 200-240 to see if 0.04f appears anywhere. In the fresh ILSpy output the condition `if (0f > num10 || !(num10 > 1f))` empty blocks - the Clamp01 missing. Let me check raw baseline for `0.04f`. Actually raw baseline code for ButtonFx.Update may have been rewritten by tam08 WIP — need to see raw baseline lines around ButtonFx.Update. But my Select-String found 'private void Update()' first at line 167? That's odd — baseline\DemoShowcase.cs line 1 is `using System;` etc. and "match at 167" came from the ilspy_all file not baseline. The baseline output started with file line 1 because my `$m = Select-String ... | Select-Object -First 1; $s=$m.LineNumber` returned... wait it printed from line 1, so $s was 1? The pattern `private void Update\(\)` with Select-String regex - parentheses maybe matched nothing in baseline (because baseline raw may have `private unsafe void Update()`? or `private void Update()` exists). If $m null, $s null → loop from 1. Let me search baseline for 'Update()' and '0.04' and ButtonFx.

Actually raw baseline is the decompiled raw file with markers, and a18 was derived from tam08 WIP which may have rewritten ButtonFx.Update from raw. Let me directly find baseline ButtonFx.Update.

Also for chapterColor: baseline raw lines with `chapterColor = color;` — need context to see what color. Let me grep baseline around chapterColor assignment (the 4th match). The Select-String output only printed `.Line.Trim()` for each context line, truncated oddly. Let me look at baseline .ctor around chapterColor assignment and ilspy_all .ctor around chapterColor assignment. In ilspy_all, raw line `chapterColor = val;` — value is a local variable `val`, so fresh ILSpy lost the constant too (because pseudo-IL damage). Let me check baseline .ctor context: `chapterColor = color;` — what's `color`? Let me print line numbers and surrounding lines.

If neither IL nor fresh ILSpy shows the value 230,194,110,255, where did a18 get `new Color32(230, 194, 110, 255)`? It must be inferred (maybe tam08 report). Wait, but earlier we verified constants 0xFFE6C26E wasn't in class IL. Let me search the *full* IL dump for 4293313134 or the bytes E6 C2 6E FF maybe as an int32 in .ctor? The constant could be loaded as `ldc.i4 4293313134` (i4 not i8) — search for '4293313134' in full dump, and also '-436035' (signed). Let me check full IL. Also check baseline\DemoShowcase.cs raw around `chapterColor =`.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nfor fn in [r'baseline\\DemoShowcase.cs', r'C:\\taming\\ilspy_all\\DemoShowcase.cs']:\n    ls=pathlib.Path(fn).read_text(encoding='utf-8',errors='replace').splitlines()\n    print('='*20, fn, len(ls))\n    for i,l in enumerate(ls):\n        if 'chapterColor =' in l and 'private' not in l and '_ =' not in l:\n            for k in range(max(0,i-8), min(len(ls), i+3)):\n                print(f'{k+1:5}: {ls[k].strip()[:150]}')\n            print('  ...')\n    for i,l in enumerate(ls):\n        if 'ButtonFx' in l and 'class' in l:\n            print('ButtonFx class line', i+1); break\n    for i,l in enumerate(ls):\n        if '0.04' in l or '0.04f' in l or 'hoverScale' in l:\n            print(f'  0.04/hoverScale {i+1}: {l.strip()[:140]}')\n\" 2>&1 | Select-Object -First 90; python -X utf8 -c \"\nimport pathlib\nt=pathlib.Path(r'C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt').read_text(encoding='utf-8')\nfor s in ['4293313134','-436035','230, 194, 110','E6C26E','e6c26e']:\n    print(s, t.count(s))\n\""}
~~~~

Output:

~~~~
==================== baseline\DemoShowcase.cs 4452
 4441: subTextColor = color;
 4442: _ = 4291850295L;
 4443: sColor = color;
 4444: _ = 4285448934L;
 4445: mColor = color;
 4446: chapterHoldSeconds = 2.5f;
 4447: chapterFadeSeconds = 0.8f;
 4448: requestedShot = -1;
 4449: chapterColor = color;
 4450: base._002Ector();
 4451: }
  ...
ButtonFx class line 105
  0.04/hoverScale 107: private float hoverScale;
  0.04/hoverScale 133: hoverScale = scale;
==================== C:\taming\ilspy_all\DemoShowcase.cs 4570
 4559: subTextColor = val;
 4560: _ = 4291850295L;
 4561: sColor = val;
 4562: _ = 4285448934L;
 4563: mColor = val;
 4564: chapterHoldSeconds = 2.5f;
 4565: chapterFadeSeconds = 0.8f;
 4566: requestedShot = -1;
 4567: chapterColor = val;
 4568: ((MonoBehaviour)this)._002Ector();
 4569: }
  ...
ButtonFx class line 105
  0.04/hoverScale 107: private float hoverScale;
  0.04/hoverScale 134: hoverScale = scale;
Traceback (most recent call last):
  File "<string>", line 3, in <module>
  File "C:\hostedtoolcache\windows\Python\3.12.10\x64\Lib\pathlib.py", line 1028, in read_text
    return f.read()
           ^^^^^^^^
  File "<frozen codecs>", line 322, in decode
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xfa in position 305426: invalid start byte

Exit code: 1
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nls=pathlib.Path(r'baseline\\DemoShowcase.cs').read_text(encoding='utf-8',errors='replace').splitlines()\nfor i,l in enumerate(ls):\n    if 'private' in l and 'void Update()' in l:\n        print('baseline Update at', i+1)\n        for k in range(i, min(len(ls), i+55)):\n            print(f'{k+1:5}: {ls[k].rstrip()[:150]}')\n        break\nfor i,l in enumerate(ls):\n    if 'PickLanguage(Sprite[]' in l:\n        print('baseline PickLanguage at', i+1)\n        for k in range(i, min(len(ls), i+35)):\n            print(f'{k+1:5}: {ls[k].rstrip()[:150]}')\n        break\n\" 2>&1 | Select-Object -First 100"}
~~~~

Output:

~~~~
baseline Update at 166
  166: 		private unsafe void Update()
  167: 		{
  168: 			//IL_0035: Expected F4, but got I4
  169: 			//IL_0267: Unknown result type (might be due to invalid IL or missing references)
  170: 			//IL_026c: Expected Obj, but got Unknown
  171: 			//IL_0274: Invalid comparison between F4 and Obj
  172: 			//IL_00f6: Expected VT, but got Ref
  173: 			//IL_0181: Expected VT, but got Ref
  174: 			//IL_0209: Expected VT, but got Ref
  175: 			float num = ((!hovering) ? 0f : 1f);
  176: 			float unscaledDeltaTime = Time.unscaledDeltaTime;
  177: 			float num2 = unscaledDeltaTime * 7f;
  178: 			float num3 = num - k;
  179: 			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
  180: 			object obj = num3 & 0;
  181: 			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref o
  182: 			{
  183: 				float num4 = num - k;
  184: 				float num5 = ((num4 < 0f) ? (-1f) : 1f);
  185: 				float num6 = num5 * num2;
  186: 				num = num6 + k;
  187: 			}
  188: 			float num7 = num + num;
  189: 			k = num;
  190: 			float num8 = num * num;
  191: 			float num9 = 3f - num7;
  192: 			float num10 = num8 * num9;
  193: 			if (0f > num10 || !(num10 > 1f))
  194: 			{
  195: 			}
  196: 			if (pressing)
  197: 			{
  198: 			}
  199: 			Transform transform = base.transform;
  200: 			Transform transform2 = base.transform;
  201: 			Vector3 localScale = transform2.localScale;
  202: 			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
  203: 			float num11 = unscaledDeltaTime2 * 18f;
  204: 			if (0f > num11 || num11 > 1f)
  205: 			{
  206: 			}
  207: 			float num12 = default;
  208: 			transform.localScale = (Vector3)(&num12);
  209: 			bool flag = fill != null;
  210: 			bool flag2 = !flag;
  211: 			Vector3 vector = Vector3.oneVector;
  212: 			if (!flag2)
  213: 			{
  214: 				if (0f > num10 || !(num10 > 1f))
  215: 				{
  216: 				}
  217: 				fill.color = (Color)(&vector);
  218: 				Vector3 vector2 = default;
  219: 				vector = vector2;
  220: 			}
baseline PickLanguage at 1320
 1320: 	private static Sprite PickLanguage(Sprite[] images)
 1321: 	{
 1322: 		//IL_00a8: Expected Obj, but got I4
 1323: 		//IL_00b2: Expected Obj, but got I4
 1324: 		//IL_023b: Expected Obj, but got I4
 1325: 		//IL_00c9: Expected Obj, but got I4
 1326: 		//IL_014e: Unknown result type (might be due to invalid IL or missing references)
 1327: 		//IL_0153: Expected Obj, but got Unknown
 1328: 		//IL_01ca: Unknown result type (might be due to invalid IL or missing references)
 1329: 		//IL_01cf: Expected Obj, but got Unknown
 1330: 		if (images != null && images.Length != 0)
 1331: 		{
 1332: 			int[] array = new int[3];
 1333: 			int language = UIText.Language;
 1334: 			if (array == null)
 1335: 			{
 1336: 				return (Sprite)(object)new NullReferenceException();
 1337: 			}
 1338: 			array[0] = language;
 1339: 			array[1] = 2;
 1340: 			array[2] = 1;
 1341: 			object obj = 0;
 1342: 			object obj2 = 0;
 1343: 			object obj3;
 1344: 			while (true)
 1345: 			{
 1346: 				bool flag = (nint)obj2 >= array.Length;
 1347: 				obj3 = 0;
 1348: 				if (flag)
 1349: 				{
 1350: 					break;
 1351: 				}
 1352: 				object obj4 = array[obj];
 1353: 				if (array[obj] < 0 || array[obj] >= images.Length || images[obj4] == null)
 1354: 				{

~~~~


## 126. ASSISTANT (seq 1536, 2027-01-01T13:00:18Z)

### Reasoning

Findings so far:

1. **PickLanguage**: fully IL-confirmed (order array [UIText.Language, 2, 1], bounds+null, fallback loop, null) — a18 matches IL exactly (plus `images != null` guard which raw baseline also has: raw baseline line 1330 has `if (images != null && images.Length != 0)`; pseudo-IL had `ldarg images; ldc.i4 0; ceq` at 4226 confirming null check). No hidden inference except cleaned control flow. Status: IL-CONFIRMED.

2. **Slide::GetImages**: IL confirms list = new List<Sprite>(); PickLanguage(images) add if != null; if (morePoses != null) { [Method not found @18101C140 = inlined List<Shot>.Enumerator GetEnumerator] foreach Shot morePose in morePoses: [unmanaged load = inlined List<Shot>.get_Current? accessing morePose.images] PickLanguage(morePose.images), add if != null }. a18 matches: `foreach (Shot morePose in morePoses) { if (morePose != null) { sprite2 = PickLanguage(morePose.images); if (sprite2 != null) list.Add(sprite2); } }`. Note IL's unmanaged load `[v221 @ stack_-30+10]` occurs on the path before PickLanguage — likely inlined `morePose.images` load; the IL lacks a `morePose != null` check? a18 has `if (morePose != null)` — this null guard might be inferred or from raw baseline. Let me check raw baseline GetImages (baseline lines 32-...). The raw baseline probably has the same structure. Let me see raw baseline GetImages lines 32-75 to compare. Fresh ILSpy too. Minor: `if (morePose != null)` may not be visible in IL; classify as structural inference/defensive guard? Let me check raw baseline.

3. **ButtonFx::Update**: IL-confirmed: fields hovering/pressing/k/fill/label, dt*7, sign(-1/1) step toward target limited by num2 (`num3 > num2?` wait condition in a18: `if (Mathf.Abs(num - k) > num2) k += Sign(num-k)*num2 else k = num`), smoothstep `k*k*(3-2k)`, dt*18, localScale from transform.localScale, Vector3.one, fill/label null checks + set_color, constants 1/-1/3/7/18. NOT IL-recoverable (erased in both pseudo-IL and fresh ILSpy): `Mathf.Clamp01` bounds, `0.04f` press shrink factor, `hoverScale` multiplier formula, `Color.Lerp(fillNormal, fillHover, num4)` and `Color.Lerp(textNormal, textHover, num4)` actual target colors (IL only shows `fill.color`/`label.color` set from a Color local; the Lerp calls are gone). So a18's exact tween formula is HYPOTHESIS (untagged). Raw baseline also lacks 0.04 (grep found only field hoverScale). So `0.04f`, `Color.Lerp`, `Mathf.Clamp01`, `1f + (hoverScale-1f)*num4` are inferred reconstructions — a18 has no HYPOTHESIS label in ButtonFx.Update. That's a genuine new untagged inference beyond the 6.

4. **ctor**: IL-confirmed: 8 ui.demo.* keys in order (s_normal title/caption, s1 title/caption, m_normal title/caption, m1 title/caption — wait IL ldstr order listed: 'ui.demo.s_normal.title', 'ui.demo.s_normal.caption', 'ui.demo.s1.title', 'ui.demo.s1.caption', 'ui.demo.m_normal.title', 'ui.demo.m_normal.caption', 'ui.demo.m1.title', 'ui.demo.m1.caption' — a18 has the same order in initializers; plus morePoses 2 Shots each with images = new Sprite[5] (4 Shot images arrays x latches; 4 morePoses lists total? Let me verify: sSlides s1 has 2 shots, mSlides m1 has 2 shots = 4 Shot images newarr 5 — IL shows 4 x `newarr Sprite` x5 at 12763, 12772, 12781, 12790 ✓). Links: 3 links (Patreon URL, Ci-en URL, X URL) — IL ldstr list has Patreon, patreon URL, Ci-en, ci-en URL, X, x URL ✓; 3 Link list (_size x6? fine). Constants: fadeSeconds 0.5, poseSeconds 3.5, poseFadeSeconds 0.8, chapterHoldSeconds 2.5, chapterFadeSeconds 0.8, requestedShot -1 (ldc.i8 4294967295), showOnLoadAfterChoice true, titleSceneName "Scenes/StartMenu" ✓. Colors: backgroundColor 0xFF0E0B0A ✓, frameColor 0xFFE8D2AE ✓, textColor 0xFFF3E8D8 ✓, subTextColor 0xFFB9A996 ✓, sColor 0xFFF15262 ✓, mColor 0xFF3770D0 ✓. **chapterColor**: IL line 12750 `ldloc 54` with no immediate; packed constant 0xFFE6C26E (4293313134) not present in class IL; raw baseline and fresh ILSpy both show `chapterColor = color/val` (constant lost). So a18's `new Color32(230, 194, 110, 255)` for chapterColor is NOT IL-confirmed — an untagged inferred value (HYPOTHESIS). Let me double-check the full IL dump for 4293313134 using binary-safe read (utf-8 errors ignore). Also check for '-436035' and `0xE6C26E`. Let me do that.

Wait — maybe `chapterColor` uses a static field or `new Color32` from a different immediate. Let me search full IL for `chapterColor` occurrences (only 4 in class IL: 3951 declaration?, 8222, 8240, 12751). Lines 8222 and 8240 in Build: `ldfld chapterColor` etc. So no constant. Could the packed color be loaded before line 12749? At 12746-12751: ldarg.0; ldc.i8 4294967295; stfld requestedShot; ldarg.0; ldloc 54; stfld chapterColor. The `ldc.i8 4294967295` is 0xFFFFFFFF = -1 for requestedShot. So chapterColor's constant is genuinely missing in pseudo-IL. Raw baseline lines 4448-4449: `requestedShot = -1; chapterColor = color;` — where `color` local was last assigned at mColor? In raw baseline the Color local `color` is reused from mColor? No wait raw baseline decompile lines 4430-4449 show pattern `_ = 4278848270L; color = ...; backgroundColor = color;`? Let me look at baseline .ctor lines 4415-4450 to see how the raw decompiler represented colors. It may show `Color32` conversions with constants *except* chapterColor which reuses `color` (leftover from mColor!). That would mean raw decompile printed `chapterColor = color;` where color is the local holding mColor's converted Color — so fresh ILSpy's output would be wrong/stale for chapterColor; a18's value 230,194,110,255 must have been inferred (maybe from original game's data or prior knowledge). Let me print baseline lines 4425-4450.

Also check if `chapterColor` value appears in the original game's cooked data (Unity assets) — not needed; just classify as inferred (non-IL).

5. The requested-method verification should be written as an addendum JSON/txt and included in helper branch + report + README, then commit/push, then validate/helper-done, then post to #tam15.

Also, the blocker classification for ButtonFx.Update currently says "isolated_il_note ... resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning)" — that's misleading because tam08 WIP rewrite didn't just resolve an inlined helper; the math calls (Lerp/Clamp01/Sign/Abs) were lost and a18's formula is inferred. Should I update the blocker classification? Yes — in the addendum, reclassify ButtonFx::Update from `isolated_il_note` to at least `partial_il_loss` or note in the audit that it's a HYPOTHESIS reconstruction. Careful: blockers JSON is generated by audit_demoshowcase.py; I can add an "a49_requested_method_verification" section in audit JSON and an addendum markdown + JSON without regenerating everything, or update the generator to include it. Cleanest: write a new script `verify_requested_methods.py` (upgrade) that outputs `analysis/requested_methods_verification.json` + `.md` and copy to repo. And update the audit JSON's blockers entry via a small patch (or in finalize script?). Better to keep the generated evidence reproducible: add the requested verification into audit_demoshowcase? That script is 39KB; simpler to create standalone `verify_requested_methods.py` that reads IL + a18 + blockers and produces `analysis/requested_methods_verification.json` and `.md`, and patches `analysis/demoshowcase_audit.json` with `requested_methods_verification` summary and updates blockers `ButtonFx::Update` kind + note, and add the 2 new untagged inferred items (ButtonFx.Update formula; chapterColor) to audit's inferred list. Also update the labelled candidate? Hmm — the labelled candidate currently has 16 HYPOTHESIS labels (8 a18 + 8 added by a49). Should I add HYPOTHESIS comments to ButtonFx.Update and .ctor chapterColor too? That would make the labelled candidate more complete (18 labels). It doesn't change logic; recompiles same 0/0. But then the existing committed candidate a49-hypothesis-labelled would change → need to recompile, update evidence hashes, report numbers (16→18, lines 1922→1924, bytes/sha change). That's extra work but more correct and transparent. Since the owner asked to "list any placeholder/fake-pass or missing HYPOTHESIS labels", delivering a labelled copy that covers them is valuable. Let's do it carefully:
- Add HYPOTHESIS comment in ButtonFx.Update before the formula (maybe before `float num = ...` or before localScale line? The inferred parts: `0.04f` press factor, Lerp targets/Clamp01. Put one comment above line 137: `// HYPOTHESIS: pseudo-IL loses Mathf.Abs/Clamp01/Sign and the 0.04f press factor and Color.Lerp targets here; 7f/18f/3f smoothstep/target k structure confirmed, exact tween coefficients and Lerp colors inferred.` Hmm "IL" keyword in comment? The marker scan looks for `//IL_` literally, so "pseudo-IL" is safe (no //IL_ substring). Careful: avoid the exact substrings `//IL_`, `NoteDecompilerIssue`, `Method not found @`. Fine.
- Add HYPOTHESIS comment before `chapterColor = new Color32(230, 194, 110, 255);`: `// HYPOTHESIS: lifted IL loads an unresolved Color local here (packed 0xFFE6C26E absent from class IL); Color32(230,194,110,255) inferred.`
- Also possibly add HYPOTHESIS comment to Slide::GetImages `if (morePose != null)`? Let me verify IL/raw baseline first. If the null check isn't visible in IL but raw baseline has it, then it's recovered from raw decompile, not inferred. Let me look at raw baseline GetImages lines 32-75.

Then recompile cand_a49_labeled with new file, recompute hashes, rerun finalize_evidence (need to adjust audit's inferred list to include 2 new items, and audit's hypothesis_count automatic). The finalize script computes lab fields from file, so re-running updates. Also audit_demoshowcase.py sets verdict 'unverified_text_keys' etc. and `inferred_semantics...` list is hardcoded in audit_demoshowcase.py? Let me check where that list comes from: earlier I saw `"inferred_semantics_inherited_from_tam08_not_hypothesis_labelled"` in audit JSON. It's probably built in audit_demoshowcase.py from tam08 data. I can append the two new items via a new script step (e.g., in verify_requested_methods.py patch audit JSON after audit run, but finalize_evidence.py reads audit JSON and writes method audit md using that list — order matters: audit → verify_requested (patch audit) → finalize). Simplest: modify audit_demoshowcase.py's list to append the two items? Let me inspect the relevant part of audit_demoshowcase.py and finalize_evidence.py. Let me view the inferred_semantics section of audit_demoshowcase.py and the audit JSON.

Let me first verify the raw baseline GetImages and .ctor colors, and search full IL for chapter color constant. Then decide.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nls=pathlib.Path(r'baseline\\DemoShowcase.cs').read_text(encoding='utf-8',errors='replace').splitlines()\nprint('--- baseline .ctor colors 4415-4450')\nfor k in range(4414, 4450): print(f'{k+1:5}: {ls[k].rstrip()[:150]}')\nprint()\nprint('--- baseline GetImages 32-90')\nfor k in range(31, 90): print(f'{k+1:5}: {ls[k].rstrip()[:150]}')\n\""}
~~~~

Output:

~~~~
--- baseline .ctor colors 4415-4450
 4415: 		if (list5._size >= items11.Length)
 4416: 		{
 4417: 			((List<object>)(object)list5).AddWithResize((object)link3);
 4418: 		}
 4419: 		else
 4420: 		{
 4421: 			int size11 = list5._size + 1;
 4422: 			list5._size = size11;
 4423: 			int num11 = default;
 4424: 			items11[num11] = link3;
 4425: 		}
 4426: 		links = list5;
 4427: 		titleSceneName = "Scenes/StartMenu";
 4428: 		_ = 4278848270L;
 4429: 		showOnLoadAfterChoice = true;
 4430: 		fadeSeconds = 0.5f;
 4431: 		poseSeconds = 3.5f;
 4432: 		poseFadeSeconds = 0.8f;
 4433: 		_ = 4289647336L;
 4434: 		Color color = default;
 4435: 		backgroundColor = color;
 4436: 		_ = 4292405491L;
 4437: 		frameColor = color;
 4438: 		_ = 4288063929L;
 4439: 		textColor = color;
 4440: 		_ = 4284633841L;
 4441: 		subTextColor = color;
 4442: 		_ = 4291850295L;
 4443: 		sColor = color;
 4444: 		_ = 4285448934L;
 4445: 		mColor = color;
 4446: 		chapterHoldSeconds = 2.5f;
 4447: 		chapterFadeSeconds = 0.8f;
 4448: 		requestedShot = -1;
 4449: 		chapterColor = color;
 4450: 		base._002Ector();

--- baseline GetImages 32-90
   32: 		public unsafe List<Sprite> GetImages()
   33: 		{
   34: 			//IL_00a0: Expected Obj, but got I
   35: 			List<Sprite> list = new List<Sprite>();
   36: 			Sprite sprite = PickLanguage(images);
   37: 			if (sprite != null)
   38: 			{
   39: 				list.Add(sprite);
   40: 			}
   41: 			if (morePoses != null)
   42: 			{
   43: 				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
   44: 				List<object>.Enumerator enumerator = default;
   45: 				object obj = default;
   46: 				while (enumerator.MoveNext())
   47: 				{
   48: 					Sprite sprite3;
   49: 					if (obj != null)
   50: 					{
   51: 						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v221 @ stack_-30+10]");
   52: 						Sprite sprite2 = PickLanguage((Sprite[])0);
   53: 						sprite3 = sprite2;
   54: 					}
   55: 					else
   56: 					{
   57: 						sprite3 = null;
   58: 					}
   59: 					if (sprite3 != null)
   60: 					{
   61: 						if (list == null)
   62: 						{
   63: 							throw new NullReferenceException();
   64: 						}
   65: 						list.Add(sprite3);
   66: 					}
   67: 				}
   68: 				((List<Shot>.Enumerator*)(&enumerator))->Dispose();
   69: 			}
   70: 			return list;
   71: 		}
   72: 
   73: 		public Slide()
   74: 		{
   75: 			Sprite[] array = new Sprite[5];
   76: 			images = array;
   77: 			List<Shot> list = new List<Shot>();
   78: 			list._002Ector();
   79: 			morePoses = list;
   80: 			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
   81: 		}
   82: 	}
   83: 
   84: 	[Serializable]
   85: 	public class Shot
   86: 	{
   87: 		public Sprite[] images;
   88: 
   89: 		public Shot()
   90: 		{

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nt=pathlib.Path(r'C:\\taming\\_xfer\\Assembly-CSharp.full.il.txt').read_text(encoding='utf-8',errors='ignore')\nfor s in ['4293313134','-436035','E6C26E','e6c26e','chapterColor']:\n    print(s, t.count(s))\n\"; python -X utf8 -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nprint(list(a.keys()))\ninf=a.get('inferred_semantics_inherited_from_tam08_not_hypothesis_labelled')\nprint('inferred count', len(inf))\nfor x in inf: print('-', x.get('item'), x.get('a18_lines'), x.get('a18_hypothesis_label'))\nprint('verdict', json.dumps(a.get('fidelity_verdict'), indent=1)[:1200])\n\"; Select-String -Path tools\\audit_demoshowcase.py -Pattern 'inferred_semantics_inherited|unverified_text_keys|fidelity_verdict' | Select-Object -First 12"}
~~~~

Output:

~~~~
4293313134 0
-436035 0
E6C26E 0
e6c26e 0
chapterColor 4
['task', 'auditor', 'candidate', 'baseline_raw_cpp2il', 'fresh_ilspy11', 'tam08_wip', 'il', 'compile_delta', 'alternative_fresh_ilspy_compile', 'a18_methods_vs_il', 'inferred_semantics_inherited_from_tam08_not_hypothesis_labelled', 'wip_to_a18_diff', 'fidelity_verdict', 'il_evidence_verification', 'il_evidence_summary', 'candidate_labelled_by_a49', 'verification_provenance']
inferred count 7
- Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (Method not found @1803B1560); alpha pulse 0.5+0.5*sin(t*3) inferred (tam08 patch 5). [1441, 1447] False
- WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads uninitialized local; WithAlpha(textColor, 0f) inferred. [939, 1114] False
- ShowShots.MoveNext pose crossfade: IL set_color reads lost Color local; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred. [1018] False
- SetDots normal/hover colors: Color locals uninitialized in lifted IL; mapped to textColor / subTextColor. [1469, 1470] False
- ShowCard ending link button colors: Color locals uninitialized in lifted IL; mapped to textColor / Color.white. [1535] False
- SetDots / ShowCard link iteration loops rebuilt as foreach/for after lifted IL loop corruption. [1451, 1466, 1524] False
- tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses "?". [1475] False
verdict {
 "compile_clean_0err_0markers": true,
 "canonical_baseline_delta": "DemoShowcase 593->0 errors, 679->0 markers, 0 regressions in other files",
 "il_proven_share": "all non-Build methods except PlayRoutine.MoveNext and ShowChapter.MoveNext are preserved from tam08 WIP (IL-derived structure); Build's object graph, strings, calls, field stores, constants and enum args are IL-confirmed against the local IL dump (65/65 evidence checks PASS, including RVA/code-size/line-range, 20 GameObject names in order, 24 call counts, 19 field stores, enum arguments and 9 constants).",
 "hypothesis_share": "Build() layout geometry/arguments (stack arguments erased in pseudo-IL), Build lazy call site, PlayRoutine.MoveNext flow (11 states), ShowChapter.MoveNext flow (8 states), plus 6 tam08-flagged inferred semantics in non-Build methods that are NOT tagged HYPOTHESIS in a18 source (Breathing pulse, click-hint initial color, ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds).",
 "faithful_verdict": "CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS labels on the three damaged methods; NOT fully IL-recov

tools\audit_demoshowcase.py:550:        "unverified_text_keys": ["ui.demo.end.title", "ui.demo.end.sub", 
"ui.demo.outro.title", "ui.demo.outro.sub",
tools\audit_demoshowcase.py:594:        "inferred_semantics_inherited_from_tam08_not_hypothesis_labelled": 
inferred_inherited,
tools\audit_demoshowcase.py:596:        "fidelity_verdict": verdict,


~~~~


## 127. ASSISTANT (seq 1550, 2027-01-01T13:00:44Z)

### Reasoning

Key findings for the requested-methods verification:

1. **PickLanguage** — IL-confirmed (full match; only the decompiler stack warning at end). a18 lines 1270-1295. Order array [UIText.Language, 2, 1]; bounds + null; fallback loop. Good.

2. **Slide::GetImages** — IL-confirmed structure: `List<Sprite> list = new List<Sprite>(); Sprite sprite = PickLanguage(images); if (sprite != null) list.Add(sprite); if (morePoses != null) { foreach (Shot morePose in morePoses) { Sprite sprite2 = PickLanguage(morePose.images); if (sprite2 != null) list.Add(sprite2); } } return list;` — raw baseline explicitly has `if (obj != null)` inside foreach and `PickLanguage((Sprite[])0)`/unmanaged load where `morePose.images` was lost; a18 filled `morePose.images` and null guard. The `morePose != null` null check exists in raw baseline decompile (`if (obj != null)` line 49), so it's recovered from the raw decompile, not invented. The `(Sprite[])0` unfilled argument is inferred to `morePose.images` (the only Sprite[] member of Shot, and `Shot` has `images` field — IL line 98/105? The IL shows unmanaged load `[v221 @ stack_-30+10]` right before PickLanguage; the raw baseline's `if (obj != null)` confirms morePose null check). So GetImages = IL+raw-confirmed structure; the only inferred bit is the exact field `morePose.images` (strongly forced by type and Shot's only Sprite[] field — call it IL-structure-forced, near-certain). No placeholder/fake.

3. **ctor** — IL-confirmed: 8 text keys in order, 4 morePoses lists/4 Sprite[5] arrays (let me verify count: 2 slides have morePoses lists x2 shots each = 4 shots; IL shows 2 stfld morePoses and 4 newarr Sprite 5 ✓), 3 links with labels/urls, titleSceneName, showOnLoadAfterChoice=true, fadeSeconds 0.5, poseSeconds 3.5, poseFadeSeconds 0.8, chapterHoldSeconds 2.5, chapterFadeSeconds 0.8, requestedShot=-1, and 6 of 7 Color32 packed values via ldc.i8 (backgroundColor 0xFF0E0B0A, frameColor 0xFFE8D2AE, textColor 0xFFF3E8D8, subTextColor 0xFFB9A996, sColor 0xFFF15262, mColor 0xFF3770D0). **chapterColor**: IL line 12750 `ldloc 54` with no immediate; constant 0xFFE6C26E (4293313134) is absent from both the class IL and the entire full IL dump; raw baseline line 4449 `chapterColor = color;` reuses stale local. So a18's `new Color32(230, 194, 110, 255)` is **NOT IL-confirmed — inferred value, untagged HYPOTHESIS**. (I should double check the packed value order: 0xFFE6C26E = R=230,G=194,B=110,A=255 → yes Color32(230,194,110,255). The provenance of a18's number is unknown (tam08 WIP had it? maybe tam08 patched it from original game data). Either way not in IL.)

Wait — could the constant be computed at runtime from something? No, it's a Color32 literal. Also check if `chapterColor` in Build IL lines 8222/8240 has an immediate? Those are `ldfld chapterColor` uses. Let me check raw baseline Build around the chapterColor uses to see if there's a hard-coded Color32 there? Not relevant.

4. **ButtonFx::Update** — IL-confirmed skeleton + constants: hovering ternary 1/0; Time.unscaledDeltaTime; num2 = dt*7f; `num - k` and Sign -1/1; clamp step `k += sign*num2` if |num-k| > num2 else `k = num`; smoothstep `k*k*(3-2k)`; `pressing` branch; transform.localScale get; second Time.unscaledDeltaTime * 18f; transform.localScale set; fill != null → fill.color (Graphic.set_color); label != null → label.color; Vector3.oneVector. **NOT in IL** (lost in both Cpp2IL pseudo-IL and fresh ILSpy11): `Mathf.Abs`/`Mathf.Clamp01` calls, `Mathf.Sign` call (only its -1/1 constants survive), `0.04f` press shrink factor, `1f + (hoverScale - 1f) * num4` multiplier formula, `Color.Lerp(fillNormal, fillHover, num4)` / `Color.Lerp(textNormal, textHover, num4)` (the IL only has two `Graphic::set_color` calls with an unresolved Color local `ldloca 27`; target colors and Lerp are inferred). Raw baseline lines 166-235 show the same erased pieces (`if (0f > num10 || !(num10 > 1f)) {}`, `if (pressing) {}`, `float num12 = default; transform.localScale = (Vector3)(&num12);`, `fill.color = (Color)(&vector)` with `Vector3 vector = Vector3.oneVector`). So a18's completion of those empty branches with Clamp01, 0.04f, hoverScale lerp, Color.Lerp is a reasonable HYPOTHESIS reconstruction but **untagged in a18** (0 HYPOTHESIS labels in a18 lines 135-162). New untagged inferred item beyond the 6.

5. Also for the blockers classification: ButtonFx::Update was categorized `isolated_il_note` with reason "resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning)" — that is inaccurate; the IL damage is substantive: unmanaged load + stack warning and lost math/lerp calls. Should reclassify to `partial_il_loss` (or a new kind `reconstructed_branch_loss`) with blocker kind update in the audit/blockers JSON, and note it in the audit. Similarly Slide::GetImages: has Method not found @18101C140 (foreach GetEnumerator inlined) + unmanaged load (morePose.images) + stack warning — isolated_il_note is fine since raw baseline shows the foreach structure, but the `morePose.images` load is inferred.

6. Placeholder/fake-pass check: scan a18 for placeholders/stubs/TODO/throw new NotImplementedException, NotSupportedException, `return null;` in non-IL etc. Let me run a scan for suspicious tokens: TODO, FIXME, placeholder, stub, NotImplemented, NotSupported, throw new Exception, `default!`, `null!`, `#if`, `unsafe`, `Cpp2IL`, `//IL_`. We already know unsafe 0, Cpp2IL 0, markers 0. Let me scan for TODO/FIXME/NotImplemented/placeholder and inspect any `throw new` occurrences in a18 (there are `throw new NullReferenceException()` which match raw baseline). Also compare method count a18 vs IL methods: a18 has how many methods? Assembled from tam08 WIP. Let me count methods in a18 vs 92 IL methods and ensure all 92 class/iterator/nested methods are present (a18_methods_vs_il in audit JSON probably has this). Check audit `a18_methods_vs_il` for missing methods. Earlier a18_methods_vs_il: 55 mappings? Let me inspect which IL methods have no a18 counterpart and whether they are compiler-generated or missing (e.g. is `DemoShowcase::OnDestroy`, `OnEnable`, `Update` etc. present?). Let me list IL method names not matched in a18_methods_vs_il. The audit JSON `a18_methods_vs_il` probably lists entries with statuses. Let me inspect structure and unmatched.

Also the fake-pass check requested: "list any placeholder/fake-pass or missing HYPOTHESIS labels". Let me run a scan of a18 for suspicious placeholders and check a18_methods_vs_il unmatched.

Let me inspect the audit JSON fields a18_methods_vs_il, baseline_raw_cpp2il, fresh_ilspy11, tam08_wip, and the script section for how mappings were built.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nm=a['a18_methods_vs_il']\nprint(type(m), len(m))\nprint(json.dumps(m[:3] if isinstance(m,list) else list(m.items())[:3], indent=1)[:1200])\n\" ; python -X utf8 -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nm=a['a18_methods_vs_il']\nif isinstance(m,list):\n    # find unmatched IL methods\n    inv=json.load(open('analysis/demoshowcase_il_inventory.json'))\n    names=[x['name'] for x in inv['methods']]\n    print('sample keys', list(m[0].keys()))\n\""}
~~~~

Output:

~~~~
<class 'list'> 55
[
 {
  "cs_type": "DemoShowcase/Slide",
  "cs_method": "GetImage",
  "cs_lines": "26-29",
  "cs_lines_count": 4,
  "markers": 0,
  "hypothesis": 0,
  "il_match": "Slide::GetImage",
  "il_rva": "0x1b4c94",
  "il_code_size": 20,
  "il_dump_lines": "35-53",
  "il_note_count": 0,
  "il_note_categories": {}
 },
 {
  "cs_type": "DemoShowcase/Slide",
  "cs_method": "GetImages",
  "cs_lines": "31-54",
  "cs_lines_count": 24,
  "markers": 0,
  "hypothesis": 0,
  "il_match": "Slide::GetImages",
  "il_rva": "0x1b4cb4",
  "il_code_size": 398,
  "il_dump_lines": "55-218",
  "il_note_count": 3,
  "il_note_categories": {
   "unresolved_call": 1,
   "unmanaged_load": 1,
   "stack_or_operand_warning": 1
  }
 },
 {
  "cs_type": "DemoShowcase/Slide",
  "cs_method": "Slide",
  "cs_lines": "56-60",
  "cs_lines_count": 5,
  "markers": 0,
  "hypothesis": 0,
  "il_match": null,
  "il_rva": null,
  "il_code_size": null,
  "il_dump_lines": null,
  "il_note_count": null,
  "il_note_categories": null
 }
]
sample keys ['cs_type', 'cs_method', 'cs_lines', 'cs_lines_count', 'markers', 'hypothesis', 'il_match', 'il_rva', 'il_code_size', 'il_dump_lines', 'il_note_count', 'il_note_categories']

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport re, pathlib\nt=pathlib.Path('a18/DemoShowcase.cs').read_text(encoding='utf-8')\nfor pat in ['TODO','FIXME','NotImplemented','NotSupported','placeholder','stub','HACK','XXX','throw new','return null','default(','#if','unsafe','Cpp2IL','//IL_']:\n    hits=[(i+1,l.strip()[:120]) for i,l in enumerate(t.splitlines()) if pat in l]\n    print(f'{pat!r}: {len(hits)}', hits[:6])\n\""}
~~~~

Output:

~~~~
'TODO': 0 []
'FIXME': 0 []
'NotImplemented': 0 []
'NotSupported': 7 [(304, 'throw new NotSupportedException();'), (396, 'throw new NotSupportedException();'), (615, 'throw new NotSupportedException();'), (719, 'throw new NotSupportedException();'), (861, 'throw new NotSupportedException();'), (1048, 'throw new NotSupportedException();')]
'placeholder': 0 []
'stub': 4 [(452, '// (RVA 0x1b5a30 in the recovered Assembly-CSharp.dll, 118 B stub:'), (458, '//     the stub compares state <= 11 (12 switch targets 0..11 -> 11 yield sites).'), (771, '// (RVA 0x1b5eb4, 106 B stub: unresolved indirect jump over a state table).'), (774, '//     stub compares state <= 8 (states 0..8 -> 8 yield sites); Dispose() is a bare ret.')]
'HACK': 0 []
'XXX': 0 []
'throw new': 27 [(292, 'throw new NullReferenceException();'), (304, 'throw new NotSupportedException();'), (396, 'throw new NotSupportedException();'), (466, 'throw new NullReferenceException();'), (615, 'throw new NotSupportedException();'), (695, 'throw new NullReferenceException();')]
'return null': 1 [(1294, 'return null;')]
'default(': 1 [(1773, 'buttonFx.Setup(1.05f, null, default(Color), default(Color), text, normal, hover);')]
'#if': 0 []
'unsafe': 0 []
'Cpp2IL': 0 []
'//IL_': 0 []

~~~~


## 128. ASSISTANT (seq 1564, 2027-01-01T13:01:02Z)

### Reasoning

Important: a18 has 7 `throw new NotSupportedException();`! Those look like they might be stubs/fake placeholders! Let me inspect each occurrence with context. Lines 304, 396, 615, 719, 861, 1048, and one more. In decompiled IL, `NotSupportedException` is commonly thrown by `IEnumerator.Reset()` (compiler-generated iterator Reset methods throw NotSupportedException). Let me check contexts. If they are all in `IEnumerator.Reset()`, that's standard C# compiler-generated code (in the original DLL, Reset throws NotSupportedException), so legitimate. Let me confirm.

Also check the audit `a18_methods_vs_il` mapping: 55 a18 methods matched with IL; IL has 92 methods, a18 has how many? Some IL methods are compiler-generated (e.g. '<>c' display class etc.) and properties getters/setters; a18 may not define nested types for link lambda etc. But a18 has classes ButtonFx etc. Let me count a18 methods and list IL methods with no a18 counterpart, to verify nothing missing (e.g. DemoShowcase::OnDestroy, OnEnable, Update, etc.). The audit has 55 entries; let me print entries with il_match null and their cs_method, plus list IL methods not in any il_match.

Let me check both.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport pathlib\nls=pathlib.Path('a18/DemoShowcase.cs').read_text(encoding='utf-8').splitlines()\nfor i,l in enumerate(ls):\n    if 'NotSupportedException' in l:\n        print('--- line', i+1)\n        for k in range(max(0,i-6), min(len(ls), i+2)):\n            print(f'{k+1:5}: {ls[k].rstrip()[:130]}')\n\""}
~~~~

Output:

~~~~
--- line 304
  298: 			return this.MoveNext();
  299: 		}
  300: 
  301: 		[DebuggerHidden]
  302: 		void IEnumerator.Reset()
  303: 		{
  304: 			throw new NotSupportedException();
  305: 		}
--- line 396
  390: 			return this.MoveNext();
  391: 		}
  392: 
  393: 		[DebuggerHidden]
  394: 		void IEnumerator.Reset()
  395: 		{
  396: 			throw new NotSupportedException();
  397: 		}
--- line 615
  609: 			_003C_003E7__wrap2.Dispose();
  610: 		}
  611: 
  612: 		[DebuggerHidden]
  613: 		void IEnumerator.Reset()
  614: 		{
  615: 			throw new NotSupportedException();
  616: 		}
--- line 719
  713: 			return this.MoveNext();
  714: 		}
  715: 
  716: 		[DebuggerHidden]
  717: 		void IEnumerator.Reset()
  718: 		{
  719: 			throw new NotSupportedException();
  720: 		}
--- line 861
  855: 			return this.MoveNext();
  856: 		}
  857: 
  858: 		[DebuggerHidden]
  859: 		void IEnumerator.Reset()
  860: 		{
  861: 			throw new NotSupportedException();
  862: 		}
--- line 1048
 1042: 			return this.MoveNext();
 1043: 		}
 1044: 
 1045: 		[DebuggerHidden]
 1046: 		void IEnumerator.Reset()
 1047: 		{
 1048: 			throw new NotSupportedException();
 1049: 		}
--- line 1163
 1157: 			return this.MoveNext();
 1158: 		}
 1159: 
 1160: 		[DebuggerHidden]
 1161: 		void IEnumerator.Reset()
 1162: 		{
 1163: 			throw new NotSupportedException();
 1164: 		}

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\na=json.load(open('analysis/demoshowcase_audit.json'))\nm=a['a18_methods_vs_il']\ninv=json.load(open('analysis/demoshowcase_il_inventory.json'))\nilnames=[x['name'] for x in inv['methods']]\nmatched={x['il_match']:x for x in m if x.get('il_match')}\nprint('a18 entries', len(m), 'matched', len(matched), 'IL methods', len(ilnames))\nunmatched=[n for n in ilnames if n not in matched]\nprint('IL methods without a18 mapping ({}):'.format(len(unmatched)))\nfor n in unmatched: print('  ', n)\nnullcs=[x['cs_type']+'::'+x['cs_method'] for x in m if not x.get('il_match')]\nprint('a18 methods without IL match ({}):'.format(len(nullcs)))\nfor n in nullcs: print('  ', n)\n\""}
~~~~

Output:

~~~~
a18 entries 55 matched 41 IL methods 92
IL methods without a18 mapping (51):
   Slide::.ctor
   Shot::.ctor
   Link::.ctor
   ButtonFx::.ctor
   '<>c__DisplayClass62_0'::.ctor
   '<>c__DisplayClass62_0'::'<SetDots>b__0'
   '<>c__DisplayClass64_0'::.ctor
   '<>c__DisplayClass64_0'::'<ShowCard>b__0'
   '<>c__DisplayClass69_0'::.ctor
   '<>c__DisplayClass69_0'::'<NewTextButton>b__0'
   '<Fade>d__57'::.ctor
   '<Fade>d__57'::System.IDisposable.Dispose
   '<Fade>d__57'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<Fade>d__57'::System.Collections.IEnumerator.Reset
   '<Fade>d__57'::System.Collections.IEnumerator.get_Current
   '<HoldOrClick>d__54'::.ctor
   '<HoldOrClick>d__54'::System.IDisposable.Dispose
   '<HoldOrClick>d__54'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<HoldOrClick>d__54'::System.Collections.IEnumerator.Reset
   '<HoldOrClick>d__54'::System.Collections.IEnumerator.get_Current
   '<PlayRoutine>d__53'::.ctor
   '<PlayRoutine>d__53'::System.IDisposable.Dispose
   '<PlayRoutine>d__53'::'<>m__Finally1'
   '<PlayRoutine>d__53'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<PlayRoutine>d__53'::System.Collections.IEnumerator.Reset
   '<PlayRoutine>d__53'::System.Collections.IEnumerator.get_Current
   '<ScaleLine>d__56'::.ctor
   '<ScaleLine>d__56'::System.IDisposable.Dispose
   '<ScaleLine>d__56'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<ScaleLine>d__56'::System.Collections.IEnumerator.Reset
   '<ScaleLine>d__56'::System.Collections.IEnumerator.get_Current
   '<ShowChapter>d__55'::.ctor
   '<ShowChapter>d__55'::System.IDisposable.Dispose
   '<ShowChapter>d__55'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<ShowChapter>d__55'::System.Collections.IEnumerator.Reset
   '<ShowChapter>d__55'::System.Collections.IEnumerator.get_Current
   '<ShowShots>d__58'::.ctor
   '<ShowShots>d__58'::System.IDisposable.Dispose
   '<ShowShots>d__58'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<ShowShots>d__58'::System.Collections.IEnumerator.Reset
   '<ShowShots>d__58'::System.Collections.IEnumerator.get_Current
   '<WaitClick>d__63'::.ctor
   '<WaitClick>d__63'::System.IDisposable.Dispose
   '<WaitClick>d__63'::'System.Collections.Generic.IEnumerator<System.Object>.get_Current'
   '<WaitClick>d__63'::System.Collections.IEnumerator.Reset
   '<WaitClick>d__63'::System.Collections.IEnumerator.get_Current
   DemoShowcase::get_Instance
   DemoShowcase::set_Instance
   DemoShowcase::get_IsPlaying
   DemoShowcase::set_IsPlaying
   DemoShowcase::.ctor
a18 methods without IL match (12):
   DemoShowcase/Slide::Slide
   DemoShowcase/Shot::Shot
   DemoShowcase/_003C_003Ec__DisplayClass64_0::_003CShowCard_003Eb__0
   DemoShowcase/_003CFade_003Ed__57::_003CFade_003Ed__57
   DemoShowcase/_003CHoldOrClick_003Ed__54::_003CHoldOrClick_003Ed__54
   DemoShowcase/_003CPlayRoutine_003Ed__53::_003CPlayRoutine_003Ed__53
   DemoShowcase/_003CPlayRoutine_003Ed__53::_003C_003Em__Finally1
   DemoShowcase/_003CScaleLine_003Ed__56::_003CScaleLine_003Ed__56
   DemoShowcase/_003CShowChapter_003Ed__55::_003CShowChapter_003Ed__55
   DemoShowcase/_003CShowShots_003Ed__58::_003CShowShots_003Ed__58
   DemoShowcase/_003CWaitClick_003Ed__63::_003CWaitClick_003Ed__63
   DemoShowcase::DemoShowcase

~~~~


## 129. ASSISTANT (seq 1578, 2027-01-01T13:01:09Z)

### Reasoning

All 7 NotSupportedException are standard compiler-generated `IEnumerator.Reset()` — legitimate (IL methods `<...>::System.Collections.IEnumerator.Reset` exist, and the audit's 6x IEnumerator.Reset note in IL). Not placeholders.

IL methods without a18 mapping are mostly compiler-generated property accessors/iterator plumbing (ctor, Current, Reset, Dispose, Finally, get_Instance etc.) which exist implicitly in a18 source; fine. Note `Slide::.ctor`, `Shot::.ctor`, `Link::.ctor`, `ButtonFx::.ctor` map to C# constructors by name mismatch (the matcher didn't normalize `.ctor` vs class name) — not missing. DisplayClass62_0/69_0 lambdas are inline `delegate` in a18 SetDots/NewTextButton → compiler-generated; DisplayClass64_0 b__0 mapped to `<ShowCard>b__0` in a18. Good.

Wait — a18 `Slide` ctor lines 56-60 creates `images = new Sprite[5]; morePoses = new List<Shot>();` — IL Slide::.ctor has `Method not found @1803F2F90` (note: that's likely List<Shot>::.ctor being missed) and raw baseline confirms new Sprite[5] + List<Shot>. Shot::.ctor: images = new Sprite[5] — IL has unresolved @1803F2F90 too; raw baseline confirms. Fine.

Now: I've got enough to write the requested-methods verification addendum. Let me also verify the other remaining things the owner asked:
- "list any placeholder/fake-pass or missing HYPOTHESIS labels" → scan says no TODO/FIXME/placeholder; 7 NotSupportedException are compiler-generated Reset; no fake pass; missing HYPOTHESIS labels: 6 tam08-inferred + 2 new (ButtonFx.Update tween formula; .ctor chapterColor). Are there any other missing HYPOTHESIS labels among the a18_methods_vs_il entries with il_note_count > 0 and hypothesis 0? Let me evaluate each method with IL notes and check whether they contain inferred logic vs IL-confirmed. Methods with notes:
  - Slide::GetImages (3 notes): foreach/list logic confirmed; `morePose.images` field load inferred (unmanaged load) — mild.
  - Slide::.ctor, Shot::.ctor (1 unresolved List ctor/array) — trivial confirmed by raw baseline.
  - ButtonFx::Update (2 notes) — untagged inference (new).
  - DemoShowcase::PickLanguage (1 stack warning) — fully confirmed.
  - Which other methods have notes? Let me list all 26 blockers with note counts and check HYPOTHESIS labels in a18 counterparts. Earlier I listed 18 isolated including GetImages, Slide ctor, Shot ctor, ButtonFx.Update, DisplayClass b__0, 6x Reset, ShowShots.MoveNext, WaitClick.MoveNext, PickLanguage, Start, Breathing, NewTextButton. Let me print the 26 blockers with counterparts and hypothesis labels, and for each examine whether there's an inferred semantic untagged. I already reviewed the major ones. Let me print the full list compactly to be thorough.

Also check Start/NewTextButton/PickLanguage/ShowShots.MoveNext/WaitClick.MoveNext notes briefly to see if any extra inference beyond what we found (e.g., ShowShots.MoveNext has 1 note; WaitClick 1 note). Let me print blocker details for partial_il_loss and isolated notes (excluding Build/2 lost MoveNext) with the a18 counterpart line ranges and notes summary. And quickly grep the IL around those methods' notes to see what they are. We have blockers JSON with note_messages maybe. Let me print method, counts, note messages (truncated), counterpart lines, hypothesis count.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c \"\nimport json\nb=json.load(open('analysis/blockers_demoshowcase.json'))\nfor x in b['blockers']:\n    if x['method'] in ('DemoShowcase::Build',) or 'PlayRoutine' in x['method'] or 'ShowChapter' in x['method'] and 'MoveNext' in x['method']: continue\n    cp='; '.join(f\\\"{c['cs_method']} L{c['cs_lines']} hyp={c['hypothesis_labels']}\\\" for c in (x.get('a18_counterpart') or [])) or 'NONE'\n    msgs=[m if isinstance(m,str) else str(m) for m in (x.get('note_messages') or x.get('messages') or [])]\n    print(f\\\"== {x['method']} [{x['blocker_kind']}] lines {x['dump_lines']} counts={x['note_counts']}\\\")\n    print('   cp:', cp[:180])\n    print('   msgs:', [m[:70] for m in msgs][:4])\n\" 2>&1 | Select-Object -First 110"}
~~~~

Output:

~~~~
python.exe: ScriptBlock should only be specified as a value of the Command parameter.

Exit code: 1
~~~~


## 130. ASSISTANT (seq 1588, 2027-01-01T13:01:21Z)

### Reasoning

PowerShell parsing issue with `f\"` and `\"`. Better write a small script file or use single quotes carefully. Let me write `tools/requested_verify.py` directly containing the verification logic and output JSON+MD, and also print blockers summary. First let me inspect blockers structure keys quickly with a simpler inline python.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c @'\nimport json\nb=json.load(open(\"analysis/blockers_demoshowcase.json\"))\nprint(\"keys\", list(b[\"blockers\"][0].keys()))\nfor x in b[\"blockers\"]:\n    n=x[\"method\"]\n    if n==\"DemoShowcase::Build\" or \"PlayRoutine\" in n or (\"ShowChapter\" in n and \"MoveNext\" in n): continue\n    cp=\"; \".join(\"%s L%s hyp=%s\" % (c[\"cs_method\"], c[\"cs_lines\"], c[\"hypothesis_labels\"]) for c in (x.get(\"a18_counterpart\") or [])) or \"NONE\"\n    msgs=[m[:80] for m in (x.get(\"note_messages\") or [])]\n    print(\"==\", n, \"[\"+x[\"blocker_kind\"]+\"]\", \"lines\", x[\"dump_lines\"], x[\"note_counts\"])\n    print(\"   cp:\", cp[:160])\n    print(\"   msgs:\", msgs[:5])\n'@"}
~~~~

Output:

~~~~
keys ['method', 'rva', 'code_size', 'dump_lines', 'full_dump_lines', 'il_lines', 'note_count', 'note_counts', 'blocker_kind', 'fidelity', 'notes', 'a18_counterpart', 'a18_resolution']
== Slide::GetImages [isolated_il_note] lines 55-218 {'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1}
   cp: GetImages L31-54 hyp=0
   msgs: []
== Slide::.ctor [isolated_il_note] lines 220-259 {'unresolved_call': 1}
   cp: NONE
   msgs: []
== Shot::.ctor [isolated_il_note] lines 270-299 {'unresolved_call': 1}
   cp: NONE
   msgs: []
== ButtonFx::Update [isolated_il_note] lines 479-846 {'unmanaged_load': 1, 'stack_or_operand_warning': 1}
   cp: Update L135-162 hyp=0
   msgs: []
== '<>c__DisplayClass69_0'::'<NewTextButton>b__0' [isolated_il_note] lines 995-1032 {'indirect_jump': 1}
   cp: NONE
   msgs: []
== '<Fade>d__57'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 1367-1411 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== '<HoldOrClick>d__54'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 1660-1704 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== '<ScaleLine>d__56'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 2373-2417 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== '<ShowChapter>d__55'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 2586-2630 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== '<ShowShots>d__58'::MoveNext [isolated_il_note] lines 2725-3325 {'unresolved_call': 1}
   cp: MoveNext L916-1037 hyp=0
   msgs: []
== '<ShowShots>d__58'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 3347-3391 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== '<WaitClick>d__63'::MoveNext [isolated_il_note] lines 3485-3751 {'unresolved_call': 1}
   cp: MoveNext L1101-1152 hyp=0
   msgs: []
== '<WaitClick>d__63'::System.Collections.IEnumerator.Reset [isolated_il_note] lines 3773-3817 {'unresolved_call': 2, 'stack_or_operand_warning': 2}
   cp: NONE
   msgs: []
== DemoShowcase::PickLanguage [isolated_il_note] lines 4041-4260 {'stack_or_operand_warning': 1}
   cp: PickLanguage L1266-1266 hyp=0; PickLanguage L1268-1268 hyp=0; PickLanguage L1270-1295 hyp=0
   msgs: []
== DemoShowcase::Start [isolated_il_note] lines 4367-4522 {'stack_or_operand_warning': 1}
   cp: Start L1310-1332 hyp=0
   msgs: []
== DemoShowcase::Breathing [isolated_il_note] lines 5037-5072 {'unresolved_call': 1}
   cp: Breathing L1441-1447 hyp=0
   msgs: []
== DemoShowcase::SetDots [partial_il_loss] lines 5074-5597 {'unresolved_call': 5, 'unmanaged_load': 10, 'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1}
   cp: SetDots L1449-1481 hyp=0
   msgs: []
== DemoShowcase::ShowCard [partial_il_loss] lines 5654-6249 {'unresolved_call': 6, 'unmanaged_load': 12, 'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1}
   cp: ShowCard L1495-1538 hyp=0
   msgs: []
== DemoShowcase::NewRow [partial_il_loss] lines 10500-10872 {'unmanaged_load': 2, 'unresolved_call': 5}
   cp: NewRow L1744-1758 hyp=0
   msgs: []
== DemoShowcase::NewTextButton [isolated_il_note] lines 10874-11077 {'stack_or_operand_warning': 1}
   cp: NewTextButton L1760-1775 hyp=0
   msgs: []
== DemoShowcase::NewText [partial_il_loss] lines 11079-11464 {'unmanaged_load': 2, 'unresolved_call': 5}
   cp: NewText L1777-1793 hyp=0
   msgs: []
== DemoShowcase::NewImage [partial_il_loss] lines 11466-11822 {'unmanaged_load': 2, 'unresolved_call': 5}
   cp: NewImage L1795-1805 hyp=0
   msgs: []

~~~~


## 131. ASSISTANT (seq 1598, 2027-01-01T13:01:25Z)

### Reasoning

Blocker list is consistent. Notes field exists (not note_messages); let me check one x['notes'] to see structure — not crucial.

Now let me write the addendum deliverables:

`tools/requested_verify.py`:
- Loads IL class dump, a18 source, baseline raw source, fresh ilspy source, audit JSON, blockers JSON.
- Produces `analysis/requested_methods_verification.json` with per-method entries for PickLanguage, Slide::GetImages, Build, DemoShowcase::.ctor, ButtonFx::Update:
  - method, rva, code_size, dump_lines, notes, a18_lines, sha256 of a18
  - `il_confirmed`: list of facts with IL line refs
  - `inferred_or_lost`: list of facts with evidence (why not IL-confirmed)
  - `status`: e.g. PickLanguage "IL_CONFIRMED_CLEAN_RECONSTRUCTION"; GetImages "IL_CONFIRMED_STRUCTURE_WITH_ONE_FORCED_FIELD_INFERENCE"; Build "PARTIAL_PSEUDO_IL_DAMAGE (structure IL-confirmed, layout args HYPOTHESIS, no IL call site)"; ctor "IL_CONFIRMED_EXCEPT_ONE_COLOR (chapterColor untagged HYPOTHESIS)"; ButtonFx.Update "PARTIAL_IL_LOSS (skeleton/constants IL-confirmed; 0.04f press tween, Clamp01, hoverScale formula, Color.Lerp targets inferred, untagged HYPOTHESIS)".
  - `a18_hypothesis_labels`: count
  - `placeholder_or_fake_pass`: none; details for NotSupportedException Reset scan.
- New findings: two additional untagged inferred sites:
  1. `chapterColor = new Color32(230, 194, 110, 255)` at a18 L1913 — IL line 12750 `ldloc 54`, no packed immediate; 0xFFE6C26E absent from full IL dump; raw baseline L4449 `chapterColor = color` stale local. HYPOTHESIS.
  2. `ButtonFx.Update` a18 L135-162 — pseudo-IL/fresh ILSpy lose Mathf.Abs/Clamp01/Sign, Color.Lerp, 0.04f press factor and hoverScale formula; IL has constants 7, 18, 3, 1, -1, fields hovering/pressing/k/fill/label, Vector3.oneVector, localScale, two set_color calls. 0.04f absent from raw baseline and fresh decompile too (`0.04` only appears in no source). HYPOTHESIS.
- Also verify Build: maybe summarize from audit (65/65 checks) — include reference to audit's evidence summary and the key numbers; maybe its entry includes the 65/65 check pass and 34 notes, no call site.
- ctor: list each field with IL line refs and values; verify packed constants:
  - 4278848270 → hex 0xFF0E0B0A → (14,11,10,255) ✓
  - 4289647336 → 0xFFE8D2AE? let me compute in script: format(v,'08X') → check equals expected (232,210,174,255): R=232=0xE8, G=210=0xD2, B=174=0xAE, A=255=0xFF → 0xFFE8D2AE = 4292405491? Wait 0xFFE8D2AE = 4292405491? Let me verify: 0xFF000000=4278190080; 0xE8D2AE=152583? compute 0xE8=232 → 232*65536=15204352; 0xD2=210*256=53760; 0xAE=174 → total 15258286; +4278190080 = 4293448366. Hmm but the IL says 4289647336. So 4289647336 in hex = ? 4289647336 - 4278190080 = 11457256 = 0xAED2? let me compute: 11457256 / 65536 = 174.8 → 174*65536=11403264 remainder 53992 → /256 = 210 remainder 232 → so 0xAE D2 E8 = 0xAED2E8 → 0xFFAED2E8? That gives R=0xE8? Wait little-endian packing: Color32 ctor takes (r,g,b,a) and the four bytes in memory little-endian as r + (g<<8) + (b<<16) + (a<<24) = 0xAE D2 E8? Hmm. Let's think: 0xFFAED2E8 = bytes E8 D2 AE FF in memory = r=0xE8=232, g=0xD2=210, b=0xAE=174, a=0xFF → yes Color32(232,210,174,255). So the ldc.i8 value is the little-endian uint32: R is the lowest byte. For 4278848270 = 0xFF0E0B0A: bytes 0A 0B 0E FF → r=10? Hmm that gives r=10,g=11,b=14? Wait Color32(14,11,10,255) → r=14=0x0E, g=11=0x0B, b=10=0x0A, a=0xFF → little-endian value = 0x0E | (0x0B<<8) | (0x0A<<16) | (0xFF<<24) = 0xFF0A0B0E = 4278848270? Compute 0xFF0A0B0E: 0x0A0B0E = 10*65536=655360 + 11*256=2816 + 14 = 658190; +4278190080 = 4278848270. Yes! So it's R in the high byte of the low 24? No: 0xFF0A0B0E = (A<<24)|(B<<16)|(G<<8)|R — memory bytes 0E 0B 0A FF = r=14, g=11, b=10, a=255 ✓. Good, so my earlier check was right conceptually: for 4289647336, hex = let me compute in the script: 4289647336 = 0xFFAED2E8? (A=FF, B=AE=174, G=D2=210, R=E8=232) → Color32(232,210,174,255) ✓ = frameColor. Great. I'll compute all in the script to avoid arithmetic errors:
  - backgroundColor 4278848270 → 0xFF0A0B0E → R=14,G=11,B=10,A=255 ✓ matches Color32(14,11,10,255)
  - frameColor 4289647336 → R=232,G=210,B=174,A=255 ✓
  - textColor 4288063929 → R=243,G=232,B=216,A=255
  - subTextColor 4284633841 → R=185,G=169,B=150,A=255
  - sColor 4291850295 → R=241,G=82,B=98,A=255
  - mColor 4285448934 → R=55,G=112,B=208,A=255
  - chapterColor: no immediate; expected packed 0xFFE6C26E (LE value = (255<<24)|(110<<16)|(194<<8)|230 = let me compute in script = 0xFF6EC2E6). Search full IL for both '4293313134' (as decimal little-endian? Actually the author wrote Color32(230,194,110,255) → packed LE uint32 = 0xFF6EC2E6 = 4286632678? compute: 0xFF000000=4278190080 + 0x6EC2E6=7262950? 0x6E=110*65536=7208960; 0xC2=194*256=49664; 0xE6=230 → 7258854 → total 4285448934! Wait that's mColor's immediate! Hmm: 4285448934 = 0xFF6EC2E6 → R=230,G=194,B=110,A=255! Oh! Interesting! Let me recheck: mColor in a18 is Color32(55,112,208,255), and IL immediate at 12735 is 4285448934. If 4285448934 = 0xFF6EC2E6 → R=0xE6=230, G=0xC2=194, B=0x6E=110, A=0xFF → that's (230,194,110,255), which is chapterColor in a18, NOT mColor (55,112,208)!

Hold on. Let me carefully compute each:

Color32(r,g,b,a) packed LE uint32 = r | g<<8 | b<<16 | a<<24.
- backgroundColor a18 (14,11,10,255): 14 + 11*256 + 10*65536 + 255*16777216 = 14 + 2816 + 655360 + 4278190080 = 4278848270 ✓ matches IL 4278848270.
- frameColor a18 (232,210,174,255): 232 + 210*256(53760) + 174*65536(11403264) + 4278190080 = 4289647336 ✓ matches IL 4289647336.
- textColor a18 (243,232,216,255): 243 + 232*256(59392) + 216*65536(14155776) + 4278190080 = 4292405491 ✓ matches IL 4292405491.
- subTextColor a18 (185,169,150,255): 185 + 169*256(43264) + 150*65536(9830400) + 4278190080 = 4288063929 ✓ matches IL 4288063929.
- sColor a18 (241,82,98,255): 241 + 82*256(20992) + 98*65536(6422528) + 4278190080 = 4284633841 ✓ matches IL 4284633841.
- mColor a18 (55,112,208,255): 55 + 112*256(28672) + 208*65536(13631488) + 4278190080 = 4291850295 ✓ matches IL 4291850295.
- chapterColor a18 (230,194,110,255): 230 + 194*256(49664) + 110*65536(7208960) + 4278190080 = 4285448934 — **which equals IL 4285448934?!**

Wait, that would mean the IL list had 7 immediates: 4278848270, 4289647336, 4288063929, 4284633841, 4291850295, 4285448934 and...? Earlier I listed IL ldc.i8 in .ctor: 12696: 4278848270; 12710: 4289647336; 12715: 4292405491; 12720: 4288063929; 12725: 4284633841; 12730: 4291850295; 12735: 4285448934; 12747: 4294967295. That's 7 color immediates + -1! And a18 has 7 colors: backgroundColor(4278848270), frameColor(4289647336), textColor(4292405491), subTextColor(4288063929), sColor(4284633841), mColor(4291850295), chapterColor(4285448934).

I mis-assigned the order! The IL order of stfld:
- 12714 backgroundColor ← 4278848270 = (14,11,10,255) ✓
- 12719 frameColor ← 4289647336 = (232,210,174,255) ✓
- 12724 textColor ← 4292405491 = (243,232,216,255) ✓
- 12729 subTextColor ← 4288063929 = (185,169,150,255) ✓
- 12734 sColor ← 4284633841 = (241,82,98,255) ✓
- 12739 mColor ← 4285448934 = (230,194,110,255) ???
- 12751 chapterColor ← ldloc 54 (no immediate; previous 12730 4291850295 = (55,112,208,255))

Hmm wait, I need to re-map carefully. Look at the raw output:
```
12730: ldc.i8 4291850295
12731: pop
12732: ldarg.0
12733: ldloc 54
12734: stfld sColor
12735: ldc.i8 4285448934
12736: pop
12737: ldarg.0
12738: ldloc 54
12739: stfld mColor
...
12749: ldarg.0
12750: ldloc 54
12751: stfld chapterColor
```
Hold on — lines 12733-12734: `ldloc 54; stfld sColor`. Wait the earlier print showed `12734: IL_09b3: stfld ... sColor`? Let me re-read the raw print above:
```
12730: IL_09a4: ldc.i8 4291850295
12731: IL_09ad: pop
12732: IL_09ae: ldarg.0
12733: IL_09af: ldloc 54
12734: IL_09b3: stfld valuetype ... DemoShowcase::sColor
12735: IL_09b8: ldc.i8 4285448934
12736: IL_09c1: pop
12737: IL_09c2: ldarg.0
12738: IL_09c3: ldloc 54
12739: IL_09c7: stfld valuetype ... DemoShowcase::mColor
```
Yes. So sColor gets 4291850295 = let me decode: 4291850295 - 4278190080 = 13660215 = 0xD06C? compute hex precisely: 13660215 = 0xD0 6C? 0xD0=208 → 208*65536=13631488, remainder 28727 = 0x7037? Hmm that's not right; let me not do mental arithmetic. Use script to decode each immediate into r,g,b,a from the following stfld mapping. This is important: my earlier quick check said sColor 4291850295 = (241,82,98)? Let me compute: (241,82,98,255) LE = 241 + 82*256=20992 + 98*65536=6422528 + 4278190080 = 4284633841. So (241,82,98,255) is 4284633841, which IL assigns to subTextColor? Let me recheck which stfld follows which immediate:
- 12710 ldc.i8 4289647336 → 12714 stfld backgroundColor? Wait no! Let me re-read the raw sequence with exact line numbers:

```
12696: IL_091e: ldc.i8 4278848270
12697: IL_0927: pop
12698: IL_0928: ldarg.0
12699: IL_0929: ldc.i4 1
12700: IL_092e: stfld bool showOnLoadAfterChoice
12701: IL_0933: ldarg.0
12702: IL_0934: ldc.r4 0.5
12703: IL_0939: stfld fadeSeconds
12704: ldarg.0
12705: ldc.r4 3.5
12706: stfld poseSeconds
12707: ldarg.0
12708: ldc.r4 0.8
12709: stfld poseFadeSeconds
12710: ldc.i8 4289647336
12711: pop
12712: ldarg.0
12713: ldloc 54
12714: stfld backgroundColor
12715: ldc.i8 4292405491
12717: ldarg.0
12718: ldloc 54
12719: stfld frameColor
12720: ldc.i8 4288063929
12722: ldarg.0
12723: ldloc 54
12724: stfld textColor
12725: ldc.i8 4284633841
12727: ldarg.0
12728: ldloc 54
12729: stfld subTextColor
12730: ldc.i8 4291850295
12732: ldarg.0
12733: ldloc 54
12734: stfld sColor
12735: ldc.i8 4285448934
12737: ldarg.0
12738: ldloc 54
12739: stfld mColor
```

Hmm! Wait: 12696 ldc.i8 4278848270 appears BEFORE `showOnLoadAfterChoice = true`, not before backgroundColor! In the raw print, line 12696 is at IL_091e right after titleSceneName store and before showOnLoadAfterChoice. So the immediates are shifted by one stfld?! Let's map:
- 12696: 4278848270 → is it for backgroundColor (the next Color store at 12714)? The pattern in pseudo-IL: `ldc.i8 X; pop; ... ldarg.0; ldloc 54; stfld colorField` — the ldc.i8 is emitted earlier (at the point of the original Color32 ctor in IL) and the `pop` discards it because the actual Color value is stored in local 54 later? Hmm, in the sequence: 12696 ldc.i8 4278848270, pop, then showOnLoadAfterChoice/fade/pose/poseFade stores, then 12710 ldc.i8 4289647336, pop, ldarg.0, ldloc 54, stfld backgroundColor.

So which immediate corresponds to backgroundColor? If `ldc.i8 X; pop` precedes the stfld of the field whose value was computed just before: backgroundColor stfld at 12714 is preceded immediately by ldc.i8 4289647336 at 12710. The 4278848270 at 12696 precedes showOnLoadAfterChoice and floats — that would correspond to... hmm. Wait, why would there be an extra immediate at 12696 before showOnLoadAfterChoice? Could the pattern be: each Color32 ctor produces `ldc.i8 packed; pop; ...; ldloc 54 (Color temp); stfld`, and Cpp2IL reordered the block? There are 7 color immediates (4278848270, 4289647336, 4292405491, 4288063929, 4284633841, 4291850295, 4285448934) and 7 Color fields (backgroundColor, frameColor, textColor, subTextColor, sColor, mColor, chapterColor), but only 6 stfld have a directly preceding ldc.i8+pop (backgroundColor..mColor), and chapterColor has none; plus one extra ldc.i8 at 12696 before showOnLoadAfterChoice.

Let me compute all 7 immediates and all 7 a18 Color32 values properly via script, and match them:
- 4278848270 → ?
- 4289647336 → ?
- 4292405491 → ?
- 4288063929 → ?
- 4284633841 → ?
- 4291850295 → ?
- 4285448934 → ?
a18 values:
- backgroundColor (14,11,10,255) → 4278848270
- frameColor (232,210,174,255) → 4289647336
- textColor (243,232,216,255) → 4292405491
- subTextColor (185,169,150,255) → 4288063929
- sColor (241,82,98,255) → 4284633841
- mColor (55,112,208,255) → 4291850295
- chapterColor (230,194,110,255) → 4285448934

So the 7 immediates correspond bijectively (in order) to the 7 a18 color values: bg, frame, text, sub, s, m, chapter! The IL lists them in order 4278848270 (bg), 4289647336 (frame), 4292405491 (text), 4288063929 (sub), 4284633841 (s), 4291850295 (m), 4285448934 (chapter) — exactly matching a18's assignment order! The issue is the pseudo-IL's reordering: the first immediate 4278848270 appears before showOnLoadAfterChoice; then each subsequent immediate appears before the *next* field's store (1289647336 before backgroundColor store, etc.), and the last (4285448934) appears before mColor store; chapterColor store at the end reuses the stale `ldloc 54`. Hmm, so how do we know which immediate belongs to which field? Let's examine the pattern:

```
ldc.i8 4278848270
pop
ldarg.0
ldc.i4 1
stfld showOnLoadAfterChoice
ldarg.0
ldc.r4 0.5
stfld fadeSeconds
...
ldc.i8 4289647336
pop
ldarg.0
ldloc 54
stfld backgroundColor
ldc.i8 4292405491
pop
ldarg.0
ldloc 54
stfld frameColor
...
ldc.i8 4285448934
pop
ldarg.0
ldloc 54
stfld mColor
ldarg.0
ldc.r4 2.5
stfld chapterHoldSeconds
...
ldarg.0
ldc.i8 4294967295
stfld requestedShot
ldarg.0
ldloc 54
stfld chapterColor
```

Hmm, if the immediate is tied to the following color stfld (as it appears for bg..mColor), then:
- backgroundColor = 4289647336 = (232,210,174) which in a18 is frameColor!
- frameColor = 4292405491 = (243,232,216) which in a18 is textColor!
- textColor = 4288063929 = (185,169,150) = a18 subTextColor
- subTextColor = 4284633841 = (241,82,98) = a18 sColor
- sColor = 4291850295 = (55,112,208) = a18 mColor
- mColor = 4285448934 = (230,194,110) = a18 chapterColor
- chapterColor = ??? none (stale local)

But that leaves the 7th immediate 4278848270 = (14,11,10) = a18 backgroundColor appearing *before* showOnLoadAfterChoice with no color stfld after it directly (the next color stfld is backgroundColor, which would then get 4289647336). That suggests the pseudo-IL block ordering is unreliable: each Color32 conversion block `ldc.i8 X; pop` may have been emitted before the field store of the *previous*? Hmm.

Let's think about how the original IL would look for `backgroundColor = new Color32(14, 11, 10, 255);`:
C# `new Color32(r,g,b,a)` is a value type ctor? In IL, Color32 has a constructor taking 4 bytes, or the compiler emits `ldc.i4 14; ldc.i4 11; ldc.i4 10; ldc.i4 255; newobj Color32::.ctor` then `call Color32::op_Implicit(Color32)` → Color, then stfld backgroundColor. In Cpp2IL's lifted pseudo-IL (from the ISIL dump), the Color32 ctor and implicit conversion were inlined/constant-folded; the Cpp2IL weirdness is that `ldc.i8 <packed>; pop` and `ldloc 54` (the Color local) got separated: the packed constant was treated as an unused value popped, and the actual stfld uses `ldloc 54` which is uninitialized (all 6-7 color stores read the same `ldloc 54`). That means the sequence `ldc.i8 X; pop` might be emitted at the point where the original constructor began, i.e. immediately before the field assignment in source order. For backgroundColor: `ldc.i8 4278848270; pop` at 12696 should precede `stfld backgroundColor`... but there are intervening stores showOnLoadAfterChoice/fadeSeconds/poseSeconds/poseFadeSeconds and another `ldc.i8 4289647336; pop` before stfld backgroundColor. Hmm, that means Cpp2IL lifted the blocks in an order that doesn't strictly align? Wait — maybe the source order in the original is:
```
backgroundColor = new Color32(14,11,10,255);
showOnLoadAfterChoice = true;
fadeSeconds = 0.5f; ...
frameColor = new Color32(232,210,174,255);
textColor = ...
```
No: the stfld order in IL is fixed by original code: titleSceneName, [maybe backgroundColor constructor ldc at 12696], showOnLoadAfterChoice, fadeSeconds, poseSeconds, poseFadeSeconds, stfld backgroundColor (12714), ldc frameColor (12710 — wait 12710 is BEFORE 12714!), stfld frameColor (12719), ldc textColor (12715) before 12719... 

Look at line numbers again: 12710 ldc 4289647336, 12714 stfld backgroundColor, 12715 ldc 4292405491, 12719 stfld frameColor, 12720 ldc 4288063929, 12724 stfld textColor, 12725 ldc 4284633841, 12729 stfld subTextColor, 12730 ldc 4291850295, 12734 stfld sColor, 12735 ldc 4285448934, 12739 stfld mColor. So each `ldc.i8` at line N is immediately before the stfld at N+4 except the first one at 12696 (before showOnLoadAfterChoice etc.) and the last store chapterColor at 12751 has no preceding ldc. It looks like the 7 `ldc.i8` blocks are: one at 12696 (bg?), then 6 ldcs each before the stfld of the *previous* field? No — each ldc at N precedes stfld at N+4, so if pairing by adjacency: 4289647336→backgroundColor, 4292405491→frameColor, 4288063929→textColor, 4284633841→subTextColor, 4291850295→sColor, 4285448934→mColor, leaving 4278848270 (at 12696) unpaired and chapterColor unpaired.

Alternatively pairing by cyclic shift: 4278848270→backgroundColor (matches a18), 4289647336→frameColor (matches a18), ..., 4285448934→chapterColor (matches a18). That is, the immediates in order match the fields in order exactly (bg, frame, text, sub, s, m, chapter) — 7 immediates, 7 fields, and values match a18's 7 values 1:1! The misalignment in the pseudo-IL lines (ldc for field k+1 emitted before stfld of field k) is likely a Cpp2IL stack-lifting artifact: local 54 is the Color temp; the constant for the next Color maybe gets computed early? Hmm, actually more plausible: the original IL computes Color32 → Color conversion stored into local 54 for each field, in source order. Cpp2IL's lifting kept `ldc.i8 <packed>; pop` at the *start* of the conversion block, while the `stfld` uses `ldloc 54` at the *end* of that same block. So for field k, the block should be `ldc.i8 value_k; pop; ...; ldarg.0; ldloc 54; stfld field_k`. Now look at the actual sequence: block for backgroundColor: ldc 4278848270 at 12696 ... stfld backgroundColor at 12714? But between 12696 and 12714 there are unrelated stores showOnLoadAfterChoice/fadeSeconds/poseSeconds/poseFadeSeconds and another `ldc.i8 4289647336; pop` at 12710. Hmm, so maybe Cpp2IL hoisted all the `ldc.i8` loads to the top? Actually look: the first 6 ldc.i8 are at 12696, 12710, 12715, 12720, 12725, 12730, 12735 (7 values), with the last at 12735. If pairing block k = ldc_k ... stfld_k:
- block 1: ldc 4278848270 (12696) ... stfld ? (12714 backgroundColor) — includes a nested ldc 4289647336 (12710) which would be block 2's start? Confusing.

Wait, maybe the original source order is: titleSceneName, then backgroundColor = new Color32(4278848270) [block starts 12696], then showOnLoadAfterChoice, fadeSeconds, poseSeconds, poseFadeSeconds — no, the stfld backgroundColor at 12714 comes after poseFadeSeconds. So original order: titleSceneName; showOnLoadAfterChoice; fadeSeconds; poseSeconds; poseFadeSeconds; backgroundColor; frameColor; ... But then the ldc at 12696 occurs BEFORE showOnLoadAfterChoice — that could be the `ldc.i8 4278848270` for backgroundColor hoisted above the intervening stores by Cpp2IL's stack-lifting? Then ldc 4289647336 at 12710 (after poseFadeSeconds, before stfld backgroundColor) would be for frameColor (next color!), ldc 4292405491 at 12715 (before stfld frameColor) for textColor, ..., ldc 4285448934 at 12735 (before stfld mColor) for chapterColor. That is, each Color value's immediate is emitted *before* the previous color's stfld — a consistent off-by-one lag: value for field k+1 appears before stfld of field k. Under that interpretation:
- backgroundColor ← 4278848270 (a18 matches: 14,11,10,255)
- frameColor ← 4289647336 (a18 matches 232,210,174,255)
- textColor ← 4292405491 (a18 matches)
- subTextColor ← 4288063929 (a18 matches 185,169,150,255)
- sColor ← 4284633841 (a18 matches 241,82,98,255)
- mColor ← 4291850295 (a18 matches 55,112,208,255)
- chapterColor ← 4285448934 (a18 matches 230,194,110,255)

All 7 match a18's values in order! And the values decode:
- 4289647336 = frameColor (232,210,174,255) ✓
- 4292405491 = textColor (243,232,216,255)
- 4288063929 = subTextColor (185,169,150,255)
- 4284633841 = sColor (241,82,98,255)
- 4291850295 = mColor (55,112,208,255)
- 4285448934 = chapterColor (230,194,110,255)

Yes! Earlier I mis-decoded sColor/mColor by assuming the adjacency pairing. The order-of-values matches a18's declarations 1:1 under the lagged pairing. So chapterColor IS IL-confirmed via immediate 4285448934 at IL line 12735 (the 7th Color32 packed value), even though the stfld at 12751 reads `ldloc 54`. The pseudo-IL off-by-one lag is a lifting artifact: the 7 packed constants appear in source order and match the 7 fields in source order.

Let me verify all 7 values programmatically and confirm no other assignment. Key question: does the immediate order (4278848270, 4289647336, 4292405491, 4288063929, 4284633841, 4291850295, 4285448934) decode to exactly the 7 a18 Color32 values in the same order? Compute with script:
4278848270 → r=4278848270 & 0xFF = 14; g=(>>8)&0xFF=11; b=(>>16)&0xFF=10; a=(>>24)&0xFF=255 ✓ backgroundColor.
4289647336 → 4289647336 & 0xFF: 4289647336 mod 256 = ? earlier computed 232 ✓; g=210,b=174,a=255 ✓ frameColor.
4292405491 → 243,232,216,255 ✓ textColor.
4288063929 → 185,169,150,255 ✓ subTextColor.
4284633841 → 241,82,98,255 ✓ sColor.
4291850295 → 55,112,208,255 ✓ mColor.
4285448934 → 230,194,110,255 ✓ chapterColor.

So a18's chapterColor is IL-CONFIRMED (packed immediate 4285448934 = (230,194,110,255)); the immediate order aligns with field order. Great — no untagged inference there after all. I need to be careful and precise: the stfld color loads `ldloc 54` and the immediate precedes the previous store (off-by-one); but the 7 immediates in order exactly equal the 7 fields' a18 values in order. That's a solid match, though I should note the off-by-one lifting artifact and that chapterColor's immediate is at line 12735 not adjacent to its stfld at 12751. So ctor: fully IL-confirmed, no missing HYPOTHESIS labels. Good thing I checked numerically instead of trusting mental math.

Now ButtonFx.Update remains the new untagged inference (0.04 press factor, hoverScale multiplier, Color.Lerp targets, Clamp01 bounds) — verify by checking the fresh ILSpy output lines 200-235: it showed empty branches and default locals; raw baseline too. Let me also verify the `hoverScale` formula: IL has `Vector3.oneVector` loaded at 628; set_localScale at 616 uses `ldloca 44` (local not clearly initialized); raw baseline line 207-208: `float num12 = default; transform.localScale = (Vector3)(&num12);` — so the actual scale computation is lost. In a18 line 152-153: `scale = pressing ? 1f - 0.04f*num5 : 1f; localScale = Vector3.one * (1f + (hoverScale - 1f) * num4) * scale`. The `0.04f` constant is absent from IL (floats listed -1,1,18,3,7) and from raw baseline (grep 0.04 found nothing in baseline/ilspy). So yes: ButtonFx tween formula is untagged HYPOTHESIS. This matches tam08 report? Did tam08 report mention ButtonFx? Maybe not. So our audit's "6 inferred semantics" should become 7 (add ButtonFx.Update), and labelled candidate should add a HYPOTHESIS comment in ButtonFx.Update. Let me also double check other remaining untagged inferred spots among the partial_il_loss/isolated methods: ShowShots.MoveNext and WaitClick.MoveNext have 1 unresolved_call each — what is it? Probably `@1803B1560` (Breathing?) or Time/Clamp01. Let me check their note strings and whether there are inferred semantics in those methods not already covered (a18 lines 916-1037 and 1101-1152). Earlier audit says WaitClick/ShowShots initial clickHint color inferred (covered), ShowShots crossfade color inferred (covered). What's the 1 unresolved call in ShowShots.MoveNext and WaitClick.MoveNext? Let me check inventory note_strings for those, plus Start/NewTextButton stack warnings. Let me print all methods' note_strings for non-Build methods quickly.

Then write the requested verification script + JSON + MD. Also update:
- audit JSON's inferred list append ButtonFx.Update item (7 total → 8 items? The list currently includes 7 entries where last is "tam08 report prose ... bullet ?". So "6 inferred semantics" + 1 stale-prose check = 7 entries. Append ButtonFx.Update as 8th item; update hypothesis_share text to mention ButtonFx.Update.
- blockers JSON: reclassify ButtonFx::Update from isolated_il_note to partial_il_loss with fidelity note updated. Also Slide::GetImages note about `morePose.images` inferred field (minor).
- a49 labelled candidate: add HYPOTHESIS comment in ButtonFx.Update (17 labels total; recompute bytes/lines/sha, recompile, update evidence).
- regenerate method audit MD (finalize_evidence.py) so it reflects updated audit/blockers.
- add requested_methods_verification.json/md to repo evidence.
- update README + report with addendum section (findings, new ButtonFx untagged inference, PickLanguage/GetImages/Build/ctor/ButtonFx verification results, placeholder scan, no fake pass, 17 labels, updated hashes).
- commit/push, validate, helper-done, post #tam15.

Also check the background ssh job sh_2d146b688001jAr22C0xrcG9I6 status. Let me check its output file / running state. I'll do that in the next shell call.

First, verify ButtonFx.Update, ShowShots/WaitClick/Start/NewTextButton notes, and slide GetImages raw baseline comparison (already saw raw baseline: `if (obj != null)` + PickLanguage((Sprite[])0) → a18 `if (morePose != null) PickLanguage(morePose.images)`). Also check `<ShowShots>d__58::MoveNext` and `<WaitClick>d__63::MoveNext` note strings.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c @'\nimport json\ninv=json.load(open(\"analysis/demoshowcase_il_inventory.json\"))\nfor x in inv[\"methods\"]:\n    n=x[\"name\"]\n    if n in (\"DemoShowcase::Build\",): continue\n    if any(k in n for k in (\"MoveNext\", \"::Start\", \"NewTextButton\", \"Breathing\", \"PickLanguage\", \"GetImages\", \"Update\", \"DisplayClass\")):\n        ns = x.get(\"notes\", {})\n        if sum(ns.values()) or x.get(\"note_strings\"):\n            print(n, ns, x.get(\"note_strings\"))\n'@; \"--- full dump chapter color checks\"; python -X utf8 -c @'\nimport pathlib\nil=pathlib.Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\").read_text(encoding=\"utf-8\").splitlines()\nvals=[4278848270,4289647336,4292405491,4288063929,4284633841,4291850295,4285448934]\nfor v in vals:\n    print(v, v & 255, (v>>8)&255, (v>>16)&255, (v>>24)&255)\nimport re\nt=\"\\n\".join(il)\nfor v in vals:\n    hits=[i+1 for i,l in enumerate(il) if str(v) in l]\n    print(\"imm\", v, \"class IL lines\", hits)\n'@"}
~~~~

Output:

~~~~
Slide::GetImages {'unresolved_call': 1, 'unmanaged_load': 1, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @18101C140', 'Unmanaged memory load: [v221 @ stack_-30+10]']
ButtonFx::Update {'unresolved_call': 0, 'unmanaged_load': 1, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Unmanaged memory load: [181F44CD0]']
'<>c__DisplayClass69_0'::'<NewTextButton>b__0' {'unresolved_call': 0, 'unmanaged_load': 0, 'indirect_jump': 1, 'invalid_instruction': 0, 'other_note': 0} ['Indirect jump: v12 @ rax_v2 (System.IntPtr) (should have been resolved before IL gen)']
'<PlayRoutine>d__53'::MoveNext {'unresolved_call': 0, 'unmanaged_load': 3, 'indirect_jump': 1, 'invalid_instruction': 0, 'other_note': 0} ['Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]', 'Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)', 'Unmanaged memory load: [v47 @ stack_8_v2+10]', 'Unmanaged memory load: [v47 @ stack_8_v2+10]']
'<ShowChapter>d__55'::MoveNext {'unresolved_call': 0, 'unmanaged_load': 1, 'indirect_jump': 1, 'invalid_instruction': 0, 'other_note': 0} ['Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]', 'Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)']
'<ShowShots>d__58'::MoveNext {'unresolved_call': 1, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @1803B1560']
'<WaitClick>d__63'::MoveNext {'unresolved_call': 1, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @1803B1560']
DemoShowcase::Breathing {'unresolved_call': 1, 'unmanaged_load': 0, 'indirect_jump': 0, 'invalid_instruction': 0, 'other_note': 0} ['Method not found @1803B1560']
--- full dump chapter color checks
4278848270 14 11 10 255
4289647336 232 210 174 255
4292405491 243 232 216 255
4288063929 185 169 150 255
4284633841 241 82 98 255
4291850295 55 112 208 255
4285448934 230 194 110 255
imm 4278848270 class IL lines [12696]
imm 4289647336 class IL lines [12710]
imm 4292405491 class IL lines [12715]
imm 4288063929 class IL lines [12720]
imm 4284633841 class IL lines [12725]
imm 4291850295 class IL lines [12730]
imm 4285448934 class IL lines [12735]

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c @'\nimport pathlib\nfor fn,label in [(r\"baseline\\DemoShowcase.cs\",\"baseline\"),(r\"C:\\taming\\ilspy_all\\DemoShowcase.cs\",\"ilspy_all\")]:\n    ls=pathlib.Path(fn).read_text(encoding=\"utf-8\",errors=\"replace\").splitlines()\n    print(\"=\"*10,label)\n    for i,l in enumerate(ls):\n        if \"float num9 = 3f - num7;\" in l or \"3f - num7\" in l:\n            for k in range(max(0,i-8), min(len(ls), i+45)):\n                print(f\"{k+1:5}: {ls[k].rstrip()[:140]}\")\n            break\n'@ 2>&1 | Select-Object -First 110; \"--- bg ssh job\"; Get-Process -Name ssh -ErrorAction SilentlyContinue | Select-Object Id,StartTime | Format-Table -AutoSize | Out-String"}
~~~~

Output:

~~~~
========== baseline
  183: 				float num4 = num - k;
  184: 				float num5 = ((num4 < 0f) ? (-1f) : 1f);
  185: 				float num6 = num5 * num2;
  186: 				num = num6 + k;
  187: 			}
  188: 			float num7 = num + num;
  189: 			k = num;
  190: 			float num8 = num * num;
  191: 			float num9 = 3f - num7;
  192: 			float num10 = num8 * num9;
  193: 			if (0f > num10 || !(num10 > 1f))
  194: 			{
  195: 			}
  196: 			if (pressing)
  197: 			{
  198: 			}
  199: 			Transform transform = base.transform;
  200: 			Transform transform2 = base.transform;
  201: 			Vector3 localScale = transform2.localScale;
  202: 			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
  203: 			float num11 = unscaledDeltaTime2 * 18f;
  204: 			if (0f > num11 || num11 > 1f)
  205: 			{
  206: 			}
  207: 			float num12 = default;
  208: 			transform.localScale = (Vector3)(&num12);
  209: 			bool flag = fill != null;
  210: 			bool flag2 = !flag;
  211: 			Vector3 vector = Vector3.oneVector;
  212: 			if (!flag2)
  213: 			{
  214: 				if (0f > num10 || !(num10 > 1f))
  215: 				{
  216: 				}
  217: 				fill.color = (Color)(&vector);
  218: 				Vector3 vector2 = default;
  219: 				vector = vector2;
  220: 			}
  221: 			if (label != null)
  222: 			{
  223: 				if (0f > num10 || num10 > 1f)
  224: 				{
  225: 				}
  226: 				label.color = (Color)(&vector);
  227: 			}
  228: 		}
  229: 	}
  230: 
  231: 	[CompilerGenerated]
  232: 	private sealed class _003C_003Ec__DisplayClass64_0
  233: 	{
  234: 		public string url;
  235: 
========== ilspy_all
  187: 				float num4 = num - k;
  188: 				float num5 = ((num4 < 0f) ? (-1f) : 1f);
  189: 				float num6 = num5 * num2;
  190: 				num = num6 + k;
  191: 			}
  192: 			float num7 = num + num;
  193: 			k = num;
  194: 			float num8 = num * num;
  195: 			float num9 = 3f - num7;
  196: 			float num10 = num8 * num9;
  197: 			if (0f > num10 || !(num10 > 1f))
  198: 			{
  199: 			}
  200: 			if (pressing)
  201: 			{
  202: 			}
  203: 			Transform transform = ((Component)this).transform;
  204: 			Transform transform2 = ((Component)this).transform;
  205: 			Vector3 localScale = transform2.localScale;
  206: 			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
  207: 			float num11 = unscaledDeltaTime2 * 18f;
  208: 			if (0f > num11 || num11 > 1f)
  209: 			{
  210: 			}
  211: 			float num12 = default;
  212: 			transform.localScale = (Vector3)(ref num12);
  213: 			bool flag = (Object)(object)fill != (Object)null;
  214: 			bool flag2 = !flag;
  215: 			Vector3 val = Vector3.oneVector;
  216: 			if (!flag2)
  217: 			{
  218: 				if (0f > num10 || !(num10 > 1f))
  219: 				{
  220: 				}
  221: 				fill.color = (Color)(ref val);
  222: 				Vector3 val2 = default;
  223: 				val = val2;
  224: 			}
  225: 			if ((Object)(object)label != (Object)null)
  226: 			{
  227: 				if (0f > num10 || num10 > 1f)
  228: 				{
  229: 				}
  230: 				((Graphic)label).color = (Color)(ref val);
  231: 			}
  232: 		}
  233: 	}
  234: 
  235: 	[CompilerGenerated]
  236: 	private sealed class _003C_003Ec__DisplayClass64_0
  237: 	{
  238: 		public string url;
  239: 
--- bg ssh job

  Id StartTime
  -- ---------
7068 1/1/2027 12:51:58 PM



~~~~


## 132. ASSISTANT (seq 1612, 2027-01-01T13:02:23Z)

### Reasoning

Good. The 7 Color32 immediates decode exactly to a18's 7 colors in field order:
- 4278848270 → (14,11,10,255) = backgroundColor
- 4289647336 → (232,210,174,255) = frameColor
- 4292405491 → (243,232,216,255) = textColor
- 4288063929 → (185,169,150,255) = subTextColor
- 4284633841 → (241,82,98,255) = sColor
- 4291850295 → (55,112,208,255) = mColor
- 4285448934 → (230,194,110,255) = chapterColor
So ctor is fully IL-confirmed; chapterColor's packed value is the 7th immediate at line 12735 (the pseudo-IL reads `ldloc 54` for the stfld at 12751, off-by-one lifting artifact). I'll document that nuance rather than flag it as inferred.

ButtonFx.Update: untagged inferred reconstruction (0.04f press factor, Clamp01 bounds, hoverScale formula, Color.Lerp targets). IL has constants 7, 18, 3, 1, -1; fields hovering/pressing/k/fill/label; Vector3.oneVector; Transform.localScale get/set; 2x Graphic.set_color; Time.unscaledDeltaTime x2; 26.6? no. And IL has garbage `ldloc 10` (unmanaged load [181F44CD0] with `and 0`) replacing Mathf.Abs/step check, empty pressing branch, uninitialized local 12 for localScale, Color local 27 unresolved for set_color. Raw baseline and fresh ILSpy confirm the same erased pieces (empty `if` bodies, `float num12 = default`, default Color local). So a18's ButtonFx.Update body completes these with inferred math. This is genuinely untagged in a18. Also note ShowShots.MoveNext and WaitClick.MoveNext each have 1 unresolved call @1803B1560 — the same unresolved helper as Breathing (`t * 3` pulse, probably `Mathf.Sin` or some Time helper). Wait — a18 ShowShots.MoveNext uses `WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))`; no sin there. What does @1803B1560 correspond to in ShowShots/WaitClick? Let me look at the IL around those note lines to see what arguments are passed. Earlier audit attributed it to Breathing only, but it appears 3 times: Breathing, ShowShots.MoveNext, WaitClick.MoveNext. In ShowShots/WaitClick, a18 uses `demoShowcase.Breathing(t)` maybe — calling Breathing? Hmm, if the unresolved call @1803B1560 were `DemoShowcase::Breathing(t)` it would be resolved; no. Let me check the IL segments around @1803B1560 in ShowShots.MoveNext and WaitClick.MoveNext. Let me find lines.

Also check `<>c__DisplayClass69_0::<NewTextButton>b__0` indirect jump — in a18 NewTextButton uses `button.onClick.AddListener(delegate { onClick(); })`; DisplayClass69_0 b__0 is the lambda `onClick()`; indirect jump due to delegate invoke; fine.

Let me look at @1803B1560 occurrences in class IL.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c @'\nimport pathlib\nil=pathlib.Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\").read_text(encoding=\"utf-8\").splitlines()\nfor i,l in enumerate(il):\n    if \"1803B1560\" in l and \"ldstr\" in l:\n        print(\"--- line\", i+1)\n        for j in range(max(0,i-12), min(len(il), i+5)):\n            s=il[j].strip()\n            if s: print(f\"{j+1}: {s[:150]}\")\n'@"}
~~~~

Output:

~~~~
--- line 2893
2881: IL_00fb: stloc 48
2882: IL_00ff: ldloc 48
2883: IL_0103: brtrue IL_0645
2885: IL_0108: br IL_010d
2887: IL_010d: ldloc 16
2888: IL_0111: conv.r4
2889: IL_0112: ldc.r4 3
2890: IL_0117: conv.r4
2891: IL_0118: mul
2892: IL_0119: stloc 50
2893: IL_011d: ldstr "Method not found @1803B1560"
2894: IL_0122: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
2895: IL_0127: br IL_0645
2897: IL_012c: ldarg.0
--- line 3694
3682: IL_0212: stloc 16
3683: IL_0216: ldloc 16
3684: IL_021a: brtrue IL_0289
3686: IL_021f: br IL_0224
3688: IL_0224: ldloc 10
3689: IL_0228: conv.r4
3690: IL_0229: ldc.r4 3
3691: IL_022e: conv.r4
3692: IL_022f: mul
3693: IL_0230: stloc 11
3694: IL_0234: ldstr "Method not found @1803B1560"
3695: IL_0239: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
3696: IL_023e: ldloc 0
3697: IL_0242: ldfld class [UnityEngine.UI]UnityEngine.UI.Text DemoShowcase::clickHint
3698: IL_0247: ldc.i4 0
--- line 5065
5053: [6] native int,
5054: [7] object,
5055: [8] object,
5056: [9] float32
5057: )
5059: IL_0000: ldarg t
5060: IL_0004: conv.r4
5061: IL_0005: ldc.r4 3
5062: IL_000a: conv.r4
5063: IL_000b: mul
5064: IL_000c: stloc 0
5065: IL_0010: ldstr "Method not found @1803B1560"
5066: IL_0015: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
5067: IL_001a: ldloc 2
5068: IL_001e: ldloc 9
5069: IL_0022: stfld float32 [UnityEngine.CoreModule]UnityEngine.Color::r

~~~~


## 133. ASSISTANT (seq 1622, 2027-01-01T13:02:32Z)

### Reasoning

@1803B1560 is a call that computes a float from t*3 — likely `Mathf.Sin` (or maybe `Mathf.PingPong`/`Mathf.Repeat` etc. — unresolved helper signature likely returns float). In all three sites (Breathing, WaitClick.MoveNext, ShowShots.MoveNext), the lifted IL multiplies t*3 then calls the unresolved function @1803B1560. In a18:
- Breathing line 1445: `Mathf.Sin(t * 3f)` ✓ (inferred)
- WaitClick.MoveNext / ShowShots.MoveNext: do they call `demoShowcase.Breathing(...)`? Let me check a18 lines around 1000-1040 and 1115-1150 for `Breathing`. Earlier line 1114-1116 showed clickHint.color = WithAlpha(textColor, 0f) then `_003Ct_003E5__3 = 0f;` — no Breathing? Let me search a18 for `Breathing(` calls and `Mathf.Sin`. If WaitClick/ShowShots IL calls @1803B1560(t*3) and a18 doesn't call Mathf.Sin there (maybe uses constant alpha 0 or Breathing?), wait line 939 sets clickHint.color = WithAlpha(textColor, 0f) in WaitClick? and line 1114 initial. Let me check around those lines for Breathing usage. Search `Breathing` in a18.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Select-String -Path a18\\DemoShowcase.cs -Pattern 'Breathing|Mathf\\.Sin|clickHint\\.color' | ForEach-Object { \"$($_.LineNumber): $($_.Line.Trim())\" }; $l=Get-Content a18\\DemoShowcase.cs; foreach ($r in @(@(925,945),@(1008,1025),@(1108,1125))) { \"---- $($r[0])-$($r[1])\"; for ($i=$r[0]; $i -le $r[1]; $i++) { \"{0,5}: {1}\" -f $i, $l[$i-1] } }"}
~~~~

Output:

~~~~
939: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
964: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);
1114: demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
1148: demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
1441: private Color Breathing(float t)
1443: // IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
1445: float wave = 0.5f + 0.5f * Mathf.Sin(t * 3f);
---- 925-945
  925: 				}
  926: 				string text = UIText.Get("ui.demo.click");
  927: 				demoShowcase.clickHint.text = text;
  928: 				_003Cindex_003E5__2 = 0;
  929: 				_003Ctimer_003E5__4 = 0f;
  930: 				_003Clast_003E5__3 = shots.Count - 1;
  931: 				_003Cshown_003E5__5 = 0f;
  932: 				_003Ct_003E5__6 = 0f;
  933: 				demoShowcase.requestedShot = -1;
  934: 				demoShowcase.SetDots(shots, _003Cindex_003E5__2);
  935: 				if (demoShowcase.clickHint == null)
  936: 				{
  937: 					throw new NullReferenceException();
  938: 				}
  939: 				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
  940: 				_003C_003E2__current = null;
  941: 				_003C_003E1__state = 1;
  942: 				return true;
  943: 			}
  944: 			if (_003C_003E1__state == 2)
  945: 			{
---- 1008-1025
 1008: 			_003C_003E2__current = null;
 1009: 			_003C_003E1__state = 3;
 1010: 			return true;
 1011: 		IL_FADE:
 1012: 			if (demoShowcase.poseFadeSeconds > _003Ct_003E5__6)
 1013: 			{
 1014: 				if (demoShowcase.slideImageNext == null)
 1015: 				{
 1016: 					throw new NullReferenceException();
 1017: 				}
 1018: 				demoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
 1019: 				_003C_003E2__current = null;
 1020: 				_003C_003E1__state = 2;
 1021: 				return true;
 1022: 			}
 1023: 			Sprite currentSprite = shots[_003Cindex_003E5__2];
 1024: 			if (demoShowcase.slideImage == null || demoShowcase.slideImageNext == null)
 1025: 			{
---- 1108-1125
 1108: 				{
 1109: 					throw new NullReferenceException();
 1110: 				}
 1111: 				string text = UIText.Get(hintKey);
 1112: 				demoShowcase.clickHint.text = text;
 1113: 				demoShowcase.SetFont(demoShowcase.clickHint);
 1114: 				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
 1115: 				_003Ct_003E5__3 = 0f;
 1116: 			}
 1117: 			else if (_003C_003E1__state == 1)
 1118: 			{
 1119: 				_003C_003E1__state = -1;
 1120: 				_003Ct_003E5__3 += Time.unscaledDeltaTime;
 1121: 			}
 1122: 			else if (_003C_003E1__state == 2)
 1123: 			{
 1124: 				_003C_003E1__state = -1;
 1125: 				goto IL_WAIT_CLICK;

~~~~


## 134. ASSISTANT (seq 1632, 2027-01-01T13:02:39Z)

### Reasoning

OK so WaitClick/ShowShots call `Breathing(shown)` (line 964, 1148) which is where @1803B1560 lives; the note attribution in those MoveNext methods is just the inlined? Wait no — the unresolved call @1803B1560 appears in MoveNext IL at lines 2893 and 3694 right after `ldc.r4 3; mul` — that means the call to Breathing was inlined into the MoveNext body by IL2CPP? Hmm interesting: the original C# probably called `Breathing(shown)` and IL2CPP inlined it, so the "Method not found @1803B1560" is the Mathf.Sin inside inlined Breathing. So a18's `demoShowcase.Breathing(shown)` calls at 964/1148 are semantically equivalent (assuming Breathing is infered Sin pulse). Fine. That's already covered by the Breathing HYPOTHESIS.

One more thing in ShowShots IL line 2893-2894: after `stloc 50`, it does unresolved call then `br IL_0645` with no use of the result — the color assignment lost. That's the crossfade? Actually line 2893 is in ShowShots.MoveNext; the a18 crossfade line 1018 uses WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)); the IL around line 2893 is likely for clickHint Breathing (shown). Whatever — already flagged.

Now let me check ShowShots IL notes around line 2893 for clickHint color vs crossfade; not necessary.

Let me now plan the final addendum work precisely and efficiently:

**A. Update `audit_demoshowcase.py`**:
1. In `inferred_inherited` list (inferred_semantics_inherited_from_tam08_not_hypothesis_labelled), append a new item:
   `{"item": "ButtonFx.Update hover/press tween: lifted IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press-shrink factor, the hoverScale multiplier and Color.Lerp targets; only structure, fields, dt*7, dt*18, smoothstep k*k*(3-2k), Vector3.one and 2 set_color calls survive. a18 lines 135-162 infer Clamp01, 0.04f, 1+(hoverScale-1)*num4 and Color.Lerp(fillNormal,fillHover/textNormal,textHover, num4).", "a18_lines": [135, 162], "a18_hypothesis_label": False, "verified": "New in a49 owner-requested verification: 0.04 has 0 occurrences in the class IL, raw baseline and fresh ILSpy C#; both decompiles show empty if-bodies and uninitialized locals where a18 writes the tween."}`
   Also update the `hypothesis_share` / `faithful_verdict` text to say 7 inferred semantics (instead of 6) including ButtonFx.Update, and the wording "in a18 source not labelled" etc.
2. In blockers generation, reclassify `ButtonFx::Update` from `isolated_il_note` to `partial_il_loss` with fidelity text. Need to find where blocker_kind is assigned in audit_demoshowcase.py. Let me grep for `isolated_il_note` and `partial_il_loss`. Add `"ButtonFx::Update"` to the partial-loss set (or a dict with custom fidelity text). Also update `a18_resolution` for ButtonFx.Update to say skeleton/constants IL-confirmed; tween formula inferred & untagged in a18.
3. In `Slide::GetImages` blocker fidelity, maybe mention the `morePose.images` unmanaged load resolved from raw baseline context (raw baseline line 49-52 shows `if (obj != null)` and `PickLanguage((Sprite[])0)`; a18 fills `morePose.images`, the only Sprite[] on Shot). This is a small addition; optional but good.
4. Ensure the hardcoded `safety_scans` still works with new labelled candidate.

**B. Update `a18` labelled copy (`a49_labeled\DemoShowcase.cs`)**:
- Add HYPOTHESIS comment above `float num = ...` in ButtonFx.Update at line 137. New label count = 17 (8 a18 + 8 a49 earlier + 1 new).
- Recompile `cand_a49_labeled` (copy updated file; run compile_real.py; ~1-2 min).
- Re-run audit script (updates audit JSON + blockers JSON with new classification, but note: audit script writes `candidate_labelled_by_a49`? No — finalize_evidence.py adds it. Order: audit_demoshowcase.py → verify_requested (if separate) → finalize_evidence.py).

**C. Write `tools/verify_requested_methods.py`**:
- Generates `analysis/requested_methods_verification.json` and `analysis/requested_methods_verification.md` with per-method facts + IL line refs + inference classification + placeholder scan; includes the ButtonFx finding; includes Build summary referencing audit evidence 65/65 checks.
- Could compute everything dynamically from the IL/a18 files. Let me implement checks programmatically:
  - PickLanguage: verify in IL method range: `newarr Int32`, `ldc.i4 3`, stelem 0/1/2 with 2,1; `UIText::get_Language` call; 2 loops; op_Equality null; a18 text contains order[1] = 2, order[2] = 1. Verify 0 notes except stack warning at end (count from blocker).
  - GetImages: check IL calls: PickLanguage x2, List::Add x2, op_Inequality x2, morePoses ldfld, images ldfld, Enumerator<Shot>::Dispose, Enumerator<object>::MoveNext; notes: 1 unresolved @18101C140, 1 unmanaged, 1 stack warning. a18 has `foreach (Shot morePose in morePoses)`, `PickLanguage(morePose.images)`, `if (morePose != null)`, add if != null. Raw baseline has `if (obj != null)` and `PickLanguage((Sprite[])0)` → the .images field is the inferred fill (forced by Shot type).
  - ctor: verify 8 ui.demo.* key order from IL == a18 order; verify 3 link labels+urls; verify floats 0.5, 3.5, 0.8, 2.5, 0.8 mapped; verify requestedShot -1 via ldc.i8 4294967295; verify 7 packed Color32 immediates decode to the 7 a18 Color32 values in field order. Note the off-by-one lifting detail (chapterColor stfld reads ldloc 54; 7th immediate 4285448934 = (230,194,110,255) at IL line 12735).
  - ButtonFx.Update: verify IL method range contains fields hovering/pressing/k/fill/label, floats 7/18/3/1/-1, Vector3::oneVector, get/set_localScale, 2 set_color, 2 get_unscaledDeltaTime, 1 unmanaged load note, 1 stack warning; verify `0.04` NOT in IL method range nor baseline/ilspy source; produce inferred list.
  - Build: reference audit 65/65 check pass, 34 notes, 9 unresolved/25 unmanaged, 0 call sites; list inferred items (layout args, call site, helper bodies).
  - Placeholder scan on a18: tokens; NotSupportedException list all inside `IEnumerator.Reset()` (verify programmatically by inspecting preceding method name lines); 27 `throw new` = 7 NotSupported + 20 NullReferenceException? Let me count: 27 total, 7 NotSupported → 20 NullReferenceException, all in raw baseline too (match raw baseline count? could verify: count `throw new NullReferenceException` in baseline vs a18). Also check no `TODO`, `FIXME`, `NotImplemented`, `placeholder`, `stub` in code (stub only in comments of the 2 reconstructed methods). Report `fake_pass_or_placeholder_findings: []`.
  - Missing HYPOTHESIS labels list: the 6 tam08 items + ButtonFx.Update + any others; state labelled candidate adds labels for all (17 total: 8 original + 8 from prior pass + 1 ButtonFx). Actually 8 + 8 + 1 = 17.

**D. Update `finalize_evidence.py`** if needed to include the requested verification summary in the audit JSON and method audit MD. Simpler: in `verify_requested_methods.py`, after generating its JSON, load `analysis/demoshowcase_audit.json` and add `"requested_methods_verification"` = summary pointing to the JSON, and update the method audit MD? The finalize script generates the MD from audit JSON including a section if present. Let me modify finalize_evidence.py to append a section "## 6. Owner-requested method verification (PickLanguage, GetImages, Build, ctor, ButtonFx.Update)" reading `requested_methods_verification.json` if exists. And run order: audit_demoshowcase.py → verify_requested_methods.py → finalize_evidence.py. The audit script overwrites audit JSON (removing candidate_labelled_by_a49 and requested section), so finalize must run last. Good.

**E. Copy everything to repo, update README + report (add addendum details, 17 labels, new hashes, ButtonFx finding), commit/amend?** We already pushed commit cbde9bc4. Make a second commit on the helper branch with the addendum. Then validate + helper-done.

Note: the earlier `helper-done` hasn't been run yet (we only delivered). So after the second commit, run validate and helper-done.

Also need to update `reports/helpers/tam15-agent-49.md`: mention ButtonFx.Update as 7th untagged inference, ctor verified fully IL-confirmed (7 colors incl. chapterColor), PickLanguage/GetImages verified, 17 labels, new sha256 for labelled candidate, new lines/bytes. Also mention owner-requested verification JSON/MD paths and the placeholder scan result. Keep headings valid.

Let me inspect audit_demoshowcase.py around the blockers kind assignment and inferred list to edit accurately. Let me grep specific lines.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 -c @'\nimport pathlib\ns=pathlib.Path(\"tools/audit_demoshowcase.py\").read_text(encoding=\"utf-8\").splitlines()\nfor i,l in enumerate(s):\n    if any(k in l for k in (\"isolated_il_note\",\"partial_il_loss\",\"body_lost_stub\",\"pseudo_il_stack_arg_damage\",\"inferred_inherited\",\"hypothesis_share\",\"faithful_verdict\")):\n        print(i+1, l.rstrip()[:170])\n'@"}
~~~~

Output:

~~~~
315             block_kind = "pseudo_il_stack_arg_damage"
319             block_kind = "body_lost_stub"
323             block_kind = "body_lost_stub"
327             block_kind = "partial_il_loss"
331             block_kind = "isolated_il_note"
459     inferred_inherited = [
527         if b["blocker_kind"] in ("partial_il_loss",):
533         elif b["blocker_kind"] == "isolated_il_note":
537         elif b["blocker_kind"] == "pseudo_il_stack_arg_damage":
539         elif b["blocker_kind"] == "body_lost_stub":
548         "hypothesis_share": "Build() layout geometry/arguments (stack arguments erased in pseudo-IL), Build lazy call site, PlayRoutine.MoveNext flow (11 states), ShowCha
549         "faithful_verdict": "CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS la
594         "inferred_semantics_inherited_from_tam08_not_hypothesis_labelled": inferred_inherited,
629     print("inferred untagged:", [(x["a18_lines"], x["a18_hypothesis_label"]) for x in inferred_inherited])

~~~~


## 135. ASSISTANT (seq 1643, 2027-01-01T13:03:02Z)

### Tool: read (completed)

Input:

~~~~
{"limit": 70, "offset": 300, "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\work\tam15\tools\audit_demoshowcase.py, lines 300-369
300:         "method_count": len(il_methods),
301:         "total_il_lines": sum(m["il_lines"] for m in il_methods),
302:         "total_note_sites": sum(totals.values()),
303:         "note_categories": dict(totals),
304:         "methods_with_notes": sum(1 for m in il_methods if m["note_sites"]),
305:     }
306: 
307:     # ---- per-method blockers ----
308:     blockers = []
309:     for m in il_methods:
310:         if not m["note_sites"]:
311:             continue
312:         cats = Counter(n["category"] for n in m["note_sites"])
313:         short = m["name"]
314:         if short == "DemoShowcase::Build":
315:             block_kind = "pseudo_il_stack_arg_damage"
316:             reconstructable = "structure/strings/calls/fields/constants recoverable; stack-erased arguments need HYPOTHESIS layout values"
317:             dump_lines = f"{m['start_line']}-{m['end_line']}"
318:         elif short.endswith("<PlayRoutine>d__53'::MoveNext"):
319:             block_kind = "body_lost_stub"
320:             reconstructable = "NO - only state range (<=11), fields and method references survive; body flow/timings/text keys are HYPOTHESIS"
321:             dump_lines = f"{m['start_line']}-{m['end_line']}"
322:         elif short.endswith("<ShowChapter>d__55'::MoveNext"):
323:             block_kind = "body_lost_stub"
324:             reconstructable = "NO - only state range (<=8), fields and method references survive; body flow/timings/chapter label are HYPOTHESIS"
325:             dump_lines = f"{m['start_line']}-{m['end_line']}"
326:         elif len(m["note_sites"]) >= 5:
327:             block_kind = "partial_il_loss"
328:             reconstructable = "PARTIAL - IL notes present; a18 override must be checked method-by-method"
329:             dump_lines = f"{m['start_line']}-{m['end_line']}"
330:         else:
331:             block_kind = "isolated_il_note"
332:             reconstructable = "minor - isolated unresolved call/unmanaged load note"
333:             dump_lines = f"{m['start_line']}-{m['end_line']}"
334:         blockers.append({
335:             "method": short,
336:             "rva": m["rva"],
337:             "code_size": m["code_size"],
338:             "dump_lines": dump_lines,
339:             "full_dump_lines": f"{m['full_start_line']}-{m['full_end_line']}",
340:             "il_lines": m["il_lines"],
341:             "note_count": len(m["note_sites"]),
342:             "note_counts": dict(cats),
343:             "blocker_kind": block_kind,
344:             "fidelity": reconstructable,
345:             "notes": [{"line": n["line"], "full_line": n["full_line"], "category": n["category"], "message": n["message"]} for n in m["note_sites"]],
346:         })
347: 
348:     # ---- cs method inventory mapping ----
349:     cs = json.loads((ROOT / "analysis" / "cs_methods.json").read_text(encoding="utf-8"))
350:     a18_methods = cs[str(A18.relative_to(ROOT))]["methods"] if str(A18.relative_to(ROOT)) in cs else cs[str(A18)]["methods"]
351:     # normalize type names _003C -> < and _003E -> >
352:     def cs_to_il(t, name):
353:         parts = t.split("/")
354:         out = []
355:         for p in parts:
356:             p2 = p.replace("_003C", "<").replace("_003E", ">").replace("_0024", "$").replace("_003D", "=")
357:             out.append(p2)
358:         return "::".join(["'" + out[-1] + "'" if len(out) > 1 else out[0], name])
359: 
360:     def il_key_forms(m):
361:         # Build lookup forms for matching
362:         n = m["name"]
363:         return n
364: 
365:     il_methods_by_cs = {}
366:     for m in a18_methods:
367:         iln = cs_to_il(m["type"], m["name"])
368:         il_methods_by_cs.setdefault(iln, []).append(m)
369: 
[Output truncated. Continue reading with offset: 370]
~~~~

### Tool: read (completed)

Input:

~~~~
{"limit": 110, "offset": 455, "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\work\tam15\tools\audit_demoshowcase.py, lines 455-564
455:     # ---- inferred semantics inherited from tam08 WIP (not labelled HYPOTHESIS in a18) ----
456:     a18_lines = a18_text.splitlines()
457:     def line_has(n, needle):
458:         return 0 < n <= len(a18_lines) and needle in a18_lines[n - 1]
459:     inferred_inherited = [
460:         {"item": "Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (Method not found @1803B1560); alpha pulse 0.5+0.5*sin(t*3) inferred (tam08 patch 5).",
461:          "a18_lines": [1441, 1447], "a18_hypothesis_label": any("HYPOTHESIS" in a18_lines[i - 1] for i in range(1441, 1448)),
462:          "a18_comment": "L1443-1444 says 'inferred and flagged in the report' (tam08 report), not a HYPOTHESIS tag",
463:          "verified": "IL line 5037-5072 has unresolved_call @1803B1560 (Mathf.Sin); 0 markers in a18 because the lost call is replaced by the inferred formula."},
464:         {"item": "WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads uninitialized local; WithAlpha(textColor, 0f) inferred.",
465:          "a18_lines": [939, 1114], "a18_hypothesis_label": False,
466:          "verified": "a18 L939 and L1114 use WithAlpha(demoShowcase.textColor, 0f); no HYPOTHESIS tag."},
467:         {"item": "ShowShots.MoveNext pose crossfade: IL set_color reads lost Color local; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred.",
468:          "a18_lines": [1018], "a18_hypothesis_label": False,
469:          "verified": "a18 L1018; no HYPOTHESIS tag."},
470:         {"item": "SetDots normal/hover colors: Color locals uninitialized in lifted IL; mapped to textColor / subTextColor.",
471:          "a18_lines": [1469, 1470], "a18_hypothesis_label": False,
472:          "verified": "a18 L1469-1470; no HYPOTHESIS tag."},
473:         {"item": "ShowCard ending link button colors: Color locals uninitialized in lifted IL; mapped to textColor / Color.white.",
474:          "a18_lines": [1535], "a18_hypothesis_label": False,
475:          "verified": "a18 L1535; no HYPOTHESIS tag."},
476:         {"item": "SetDots / ShowCard link iteration loops rebuilt as foreach/for after lifted IL loop corruption.",
477:          "a18_lines": [1451, 1466, 1524], "a18_hypothesis_label": False,
478:          "verified": "a18 L1451 foreach (Transform child in dotRow), L1466 for (i < shots.Count), L1524 foreach (Link link in links)."},
479:         {"item": "tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses \"?\".",
480:          "a18_lines": [1475], "a18_hypothesis_label": False,
481:          "verified": "IL SetDots line 5574 is ldstr \"?\"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use \"?\". tam08 report prose is stale/inaccurate; code is IL-consistent."},
482:     ]
483: 
484:     # ---- WIP -> a18 diff hunks (should touch only using + the 3 damaged methods) ----
485:     import difflib
486:     wip_lines = WIP.read_text(encoding="utf-8").splitlines()
487:     sm = difflib.SequenceMatcher(None, wip_lines, a18_lines, autojunk=False)
488:     hunks = []
489:     for tag, i1, i2, j1, j2 in sm.get_opcodes():
490:         if tag != "equal":
491:             hunks.append({"op": tag, "wip_lines": [i1 + 1, i2], "a18_lines": [j1 + 1, j2], "wip_removed": i2 - i1, "a18_added": j2 - j1})
492:     using_only = any(h["wip_removed"] == 1 and h["a18_added"] == 0 and wip_lines[h["wip_lines"][0] - 1].strip() == "using Cpp2ILInjected;" for h in hunks)
493:     # classify each non-using hunk by enclosing a18 method
494:     def enclosing_a18_method(line_no):
495:         for m in a18_methods:
496:             if m["start_line"] <= line_no <= m["end_line"]:
497:                 return f"{m['type']}::{m['name']} [{m['start_line']}-{m['end_line']}]"
498:         return "<outside method>"
499:     for h in hunks:
500:         h["a18_enclosing_method"] = enclosing_a18_method(h["a18_lines"][0]) if h["a18_lines"][0] <= len
... [truncated 6075 chars]
~~~~


## 136. ASSISTANT (seq 1655, 2027-01-01T13:03:07Z)

### Reasoning

I notice a bug in `inferred_inherited`: entries 2-5 have `"a18_hypothesis_label": False` hardcoded even though a18 source has no label, which is accurate for a18 (we want to reflect a18, not labelled). Entry 1 computes dynamically. Fine (all False for a18).

Wait, earlier I thought 8 entries in audit inferred list; here there are 7 entries: Breathing, clickHint, crossfade, SetDots colors, ShowCard colors, loops, stale prose. So 6 inferred + 1 prose item. I'll add ButtonFx.Update as a new entry (8 entries: 7 inferred + 1 prose).

Now edit audit_demoshowcase.py:
1. In blocker classification: add special case for `ButtonFx::Update` before the `len(note_sites) >= 5` check or after the ShowChapter case:
```python
elif short == "ButtonFx::Update":
    block_kind = "partial_il_loss"
    reconstructable = "PARTIAL - pseudo-IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press factor, hoverScale formula and Color.Lerp targets; structure/fields/constants 7,18,3,1,-1 and set_color calls survive; a18 tween formula is inferred (untagged)"
```
2. In a18_resolution for partial_il_loss, the generic text says notes are "Cpp2IL decompiler artifacts (inlined typeof/metadata helpers...)" — for ButtonFx.Update that's inaccurate. Add a special-case in enrichment:
```python
if b["method"] == "ButtonFx::Update":
    b["a18_resolution"] = "a18 completes the lost branches with an inferred hover/press tween (Clamp01, 0.04f press shrink, 1+(hoverScale-1)*num4, Color.Lerp targets); IL confirms only skeleton/fields/dt*7/dt*18/smoothstep/Vector3.one/localScale/2x Graphic.set_color; 0 HYPOTHESIS labels in a18 -> labelled in the a49 candidate."
elif ...
```
3. In inferred_inherited list add ButtonFx.Update item.
4. Update hypothesis_share and faithful_verdict strings: 7 inferred semantics incl. ButtonFx.Update; mention labelled candidate by a49 covers 17 labels.
5. Maybe also update Slide::GetImages resolution to mention `morePose.images` inference. Optional: in enrichment for `b["method"] == "Slide::GetImages"` set resolution noting IL's unresolved call is inlined List<Shot>.Enumerator GetEnumerator and unmanaged load is the lost `morePose.images` argument; a18 fills `morePose.images` (the only Sprite[] on Shot) and keeps the raw-baseline `if (morePose != null)` guard. Good.

Then create `tools/verify_requested_methods.py` for the owner-requested verification. It needs to:
- Load IL lines and method ranges from inventory, a18 lines, baseline lines, ilspy lines.
- Build a JSON with facts + checks (programmatic assertions with PASS/FAIL), and MD output.
- Add `requested_methods_verification` summary into audit JSON? finalize_evidence.py runs after and reads audit JSON; I'll have finalize_evidence.py load requested JSON and include a section + not clobber. Actually finalize writes audit["candidate_labelled_by_a49"] + audit["verification_provenance"] then rewrites audit JSON. So verify_requested_methods.py should run BEFORE finalize_evidence.py and patch the audit JSON (audit["requested_methods_verification"] = {...}); finalize loads audit JSON fresh and adds its fields, preserving mine. And finalize_evidence.py's generated method audit MD can include a section if `requested_methods_verification` present in audit. Let me add that to finalize_evidence.py.

Let me now write the edits:

**Edit 1: audit_demoshowcase.py** — add `ButtonFx::Update` blocker branch and resolution; add GetImages resolution; add inferred item; update texts.

Let me do the edits now.

### Tool: edit (completed)

Input:

~~~~
{"newString": "        elif short.endswith(\"<ShowChapter>d__55'::MoveNext\"):\n            block_kind = \"body_lost_stub\"\n            reconstructable = \"NO - only state range (<=8), fields and method references survive; body flow/timings/chapter label are HYPOTHESIS\"\n            dump_lines = f\"{m['start_line']}-{m['end_line']}\"\n        elif short == \"ButtonFx::Update\":\n            block_kind = \"partial_il_loss\"\n            reconstructable = \"PARTIAL - pseudo-IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press-shrink factor, the hoverScale multiplier and Color.Lerp targets; skeleton, fields, dt*7, dt*18, smoothstep k*k*(3-2k), Vector3.one, localScale and 2x Graphic.set_color survive; a18 tween formula is inferred and untagged\"\n            dump_lines = f\"{m['start_line']}-{m['end_line']}\"\n        elif len(m[\"note_sites\"]) >= 5:", "oldString": "        elif short.endswith(\"<ShowChapter>d__55'::MoveNext\"):\n            block_kind = \"body_lost_stub\"\n            reconstructable = \"NO - only state range (<=8), fields and method references survive; body flow/timings/chapter label are HYPOTHESIS\"\n            dump_lines = f\"{m['start_line']}-{m['end_line']}\"\n        elif len(m[\"note_sites\"]) >= 5:", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "        if b[\"method\"] == \"ButtonFx::Update\":\n            b[\"a18_resolution\"] = (\n                \"a18 completes the erased IL branches with an inferred hover/press tween: Mathf.Clamp01 step bounds, 0.04f press shrink, \"\n                \"1+(hoverScale-1)*num4 scale multiplier and Color.Lerp(fillNormal/fillHover/textNormal/textHover, num4) targets, with 0 HYPOTHESIS labels in a18 \"\n                \"(labelled in the a49 candidate). IL confirms only the skeleton: hovering/pressing/k/fill/label fields, Time.unscaledDeltaTime*7f and *18f, \"\n                \"sign (-1/1) step toward hovering, k*k*(3-2k) smoothstep, Vector3.oneVector, Transform.localScale get/set and 2x Graphic.set_color; \"\n                \"the 0.04f constant appears in neither the class IL nor raw baseline/fresh ILSpy C#.\"\n            )\n        elif b[\"method\"] == \"Slide::GetImages\":\n            b[\"a18_resolution\"] = (\n                \"a18 rewrite is marker-free and compile-clean with 0 HYPOTHESIS labels; IL confirms new List<Sprite>(), PickLanguage(images) with null check, \"\n                \"morePoses != null guard, PickLanguage(morePose.images) with null check and List.Add (2x each), plus the List<Shot>.Enumerator dispose/MoveNext calls. \"\n                \"The unresolved call @18101C140 is the inlined List<Shot>.Enumerator GetEnumerator and the unmanaged load [v221 @ stack_-30+10] is the lost \"\n                \"morePose.images argument (raw baseline L49-52 has 'if (obj != null) PickLanguage((Sprite[])0)'); filling morePose.images is forced by Shot's only Sprite[] field.\"\n            )\n        elif b[\"blocker_kind\"] in (\"partial_il_loss\",):\n            b[\"a18_resolution\"] = (\n                \"a18 carries the tam08 WIP rewrite of this method: marker-free and compile-clean, with 0 HYPOTHESIS labels. \"\n                f\"Its IL notes ({b['note_counts']}) are Cpp2IL decompiler artifacts (inlined typeof/metadata helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750, unmanaged metadata loads, stack warnings); \"\n                \"tam08 reported the inferred semantics it introduced (colors/label/loop rebuilds) in its report/blocker_inventory, not as HYPOTHESIS comments in a18.\"\n            )\n        elif b[\"blocker_kind\"] == \"isolated_il_note\":", "oldString": "        if b[\"blocker_kind\"] in (\"partial_il_loss\",):\n            b[\"a18_resolution\"] = (\n                \"a18 carries the tam08 WIP rewrite of this method: marker-free and compile-clean, with 0 HYPOTHESIS labels. \"\n                f\"Its IL notes ({b['note_counts']}) are Cpp2IL decompiler artifacts (inlined typeof/metadata helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750, unmanaged metadata loads, stack warnings); \"\n                \"tam08 reported the inferred semantics it introduced (colors/label/loop rebuilds) in its report/blocker_inventory, not as HYPOTHESIS comments in a18.\"\n            )\n        elif b[\"blocker_kind\"] == \"isolated_il_note\":", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "        {\"item\": \"ButtonFx.Update hover/press tween (found in owner-requested verification): lifted IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press-shrink factor, the hoverScale multiplier and Color.Lerp targets; a18 infers Clamp01 bounds, 0.04f, 1+(hoverScale-1)*num4 and Color.Lerp(fillNormal/fillHover, textNormal/textHover, num4).\",\n         \"a18_lines\": [135, 162], \"a18_hypothesis_label\": any(\"HYPOTHESIS\" in a18_lines[i - 1] for i in range(135, 163)),\n         \"verified\": \"IL lines 479-846 (ButtonFx::Update RVA 0x1b4fbc, 916 B) confirm only skeleton/fields/floats 7,18,3,1,-1/Vector3.oneVector/localScale/2x Graphic.set_color; 0.04 has 0 occurrences in class IL, raw baseline and fresh ILSpy C#; both decompiles show empty if-bodies and default locals where a18 writes the tween; 0 HYPOTHESIS labels in a18.\"},\n        {\"item\": \"tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses \\\"?\\\".\",\n         \"a18_lines\": [1475], \"a18_hypothesis_label\": False,\n         \"verified\": \"IL SetDots line 5574 is ldstr \\\"?\\\"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use \\\"?\\\". tam08 report prose is stale/inaccurate; code is IL-consistent.\"},\n    ]", "oldString": "        {\"item\": \"tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses \\\"?\\\".\",\n         \"a18_lines\": [1475], \"a18_hypothesis_label\": False,\n         \"verified\": \"IL SetDots line 5574 is ldstr \\\"?\\\"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use \\\"?\\\". tam08 report prose is stale/inaccurate; code is IL-consistent.\"},\n    ]", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "        \"hypothesis_share\": \"Build() layout geometry/arguments (stack arguments erased in pseudo-IL), Build lazy call site, PlayRoutine.MoveNext flow (11 states), ShowChapter.MoveNext flow (8 states), plus 7 inferred semantics in non-Build methods that are NOT tagged HYPOTHESIS in a18 source (Breathing pulse, click-hint initial color, ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds, and ButtonFx.Update tween formula found in the owner-requested verification).\",\n        \"faithful_verdict\": \"CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS labels on the three damaged methods; NOT fully IL-recovered because 2 iterator bodies are entirely lost and Build argument slots are erased. Recommendation: keep the 8 HYPOTHESIS labels, add HYPOTHESIS labels for the 7 inherited/newly-found inferred semantics (done in the a49 labelled candidate, 17 labels total), and validate the Taming UITexts keys (ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click_title, ui.chapter.label, ui.chapter.1) plus device screenshots/flow before calling it verified behavior.\",", "oldString": "        \"hypothesis_share\": \"Build() layout geometry/arguments (stack arguments erased in pseudo-IL), Build lazy call site, PlayRoutine.MoveNext flow (11 states), ShowChapter.MoveNext flow (8 states), plus 6 tam08-flagged inferred semantics in non-Build methods that are NOT tagged HYPOTHESIS in a18 source (Breathing pulse, click-hint initial color, ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds).\",\n        \"faithful_verdict\": \"CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS labels on the three damaged methods; NOT fully IL-recovered because 2 iterator bodies are entirely lost and Build argument slots are erased. Recommendation: keep the 8 HYPOTHESIS labels, add HYPOTHESIS labels/notes for the 6 inherited inferred semantics, and validate the Taming UITexts keys (ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click_title, ui.chapter.label, ui.chapter.1) plus device screenshots/flow before calling it verified behavior.\",", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\audit_demoshowcase.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/audit_demoshowcase.py (1 replacement)
~~~~


## 137. ASSISTANT (seq 1677, 2027-01-01T13:03:27Z)

### Reasoning

Now edit the labelled candidate `a49_labeled\DemoShowcase.cs` to add a HYPOTHESIS comment in ButtonFx.Update. Insert before `float num = ((!hovering) ? 0f : 1f);` at line 137. Text:
```csharp
		private void Update()
		{
			// HYPOTHESIS: lifted IL erases Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets; only the hover/press/k fields, dt*7, dt*18, k*k*(3-2k), Vector3.one, localScale and two Graphic.set_color calls survive in IL. The tween formula below is inferred.
			float num = ((!hovering) ? 0f : 1f);
```
Avoid substring `//IL_` (there's "IL erases" — safe, no "//IL_"). Avoid `Method not found @`, `NoteDecompilerIssue`. Good. Should be one line (long line fine). That yields 17 HYPOTHESIS labels.

Then recompile cand_a49_labeled after updating the file.

Now write `tools/verify_requested_methods.py`. Let me design carefully with programmatic checks against IL and a18.

The script:

```python
#!/usr/bin/env python3
"""Owner-requested method-level verification (tam15 helper a49).
Verifies PickLanguage, Slide::GetImages, DemoShowcase::.ctor, ButtonFx::Update and Build
against the recovered Assembly-CSharp IL, raw baseline, fresh ILSpy C# and a18 source.
Writes analysis/requested_methods_verification.json + .md and registers the summary in
analysis/demoshowcase_audit.json.
"""
import json, re, hashlib
from pathlib import Path

ROOT = Path(r"C:\dgps4-a49\work\tam15")
A = ROOT / "analysis"
IL = Path(r"C:\taming\_xfer\DemoShowcase.class.il.txt")
A18 = ROOT / "a18" / "DemoShowcase.cs"
BASE = ROOT / "baseline" / "DemoShowcase.cs"
ILSPY = Path(r"C:\taming\ilspy_all\DemoShowcase.cs")
...
```

Load inventory, audit, blockers. Helpers:
- `mrange(name)` returns (start,end), `il_text(name)` join lines with numbers.
- checks list with name/ok/detail.

For each method:

**PickLanguage** (IL 4041-4260, a18 1270-1295):
checks:
- `newarr Int32` + `ldc.i4 3` present in range → order = new int[3].
- IL has `UIText::get_Language` 1 call; `call int32 UIText::get_Language()`.
- stelem sequence: index 0 stores lang, index 1 stores 2, index 2 stores 1. Check via regex on lines: find `ldc.i4 0` + `ldloc 9` + `stelem`; `ldc.i4 1` + `ldc.i4 2` + stelem; `ldc.i4 2` + `ldc.i4 1` + stelem.
- a18 has `order[0] = UIText.Language; order[1] = 2; order[2] = 1;`.
- 2 loops (IL has `ldlen` twice? or `// loop start` count = 2); op_Equality null calls 2 (the IL shows 3 op_Equality? calls list said 2 x op_Equality; wait IL showed op_Equality at 4160, 4202, and at 4226 `ldarg images; ldc.i4 0; ceq` uses ceq for null check, so 2 calls op_Equality + 1 ceq). a18 null guards match.
- notes: 1 stack warning at end (from blockers: stack_or_operand_warning 1); resolved.
- status: IL_CONFIRMED.

**GetImages** (IL 55-218, a18 31-54, raw 32-71):
checks:
- IL has 2 x PickLanguage calls, 2 x List<Sprite>::Add, 2 x op_Inequality, 1 x ldfld morePoses, 1 x ldfld images, Dispose Enumerator<Shot>, 1 x Enumerator<object>::MoveNext.
- notes: 1 unresolved @18101C140 (foreach GetEnumerator inlined), 1 unmanaged load (morePose.images), 1 stack warning.
- a18 has `List<Sprite> list = new List<Sprite>();`, `PickLanguage(images)`, `foreach (Shot morePose in morePoses)`, `if (morePose != null)`, `PickLanguage(morePose.images)`, `list.Add(sprite)`, `list.Add(sprite2)`, `return list;`.
- raw baseline has `if (morePoses != null)`, `if (obj != null)`, `PickLanguage((Sprite[])0)`, `list.Add(sprite3)`.
- inferred: `morePose.images` fills the unmanaged-load argument; forced by Shot's only Sprite[] field (`Shot::images`); null guard from raw baseline.
- status: IL_CONFIRMED_STRUCTURE + one forced field-name inference.

**ctor** (IL 11936-12798, a18 1831-1914):
checks:
- IL ldstr order of the 8 keys equals a18 order: extract ldstr from IL, take first 8, compare with expected list; verify a18 contains them in order.
- Links: labels/urls list 3 pairs; IL ldstr contains all 6 strings in order; a18 contains them in order.
- morePoses: `stfld ... Slide::morePoses` count 2; `newarr Sprite` with `ldc.i4 5` count 4; a18 has 4 `images = new Sprite[5]` and 2 `morePoses = new List<Shot>`; IL newarr lines 12763,12772,12781,12790.
- numeric constants: fade 0.5 at 12702, pose 3.5 12705, poseFade 0.8 12708, chapterHold 2.5 12741, chapterFade 0.8 12744; requestedShot -1 via ldc.i8 4294967295 at 12747 + stfld 12748; showOnLoadAfterChoice true via ldc.i4 1 at 12699; titleSceneName "Scenes/StartMenu" 12692.
- colors: 7 immediates at lines 12696,12710,12715,12720,12725,12730,12735 decode to 7 tuples; equal to a18's 7 Color32 values in field declaration order [backgroundColor, frameColor, textColor, subTextColor, sColor, mColor, chapterColor]. Note lifting detail: stfld lines 12714..12739 read ldloc 54 and chapterColor stfld 12751 reads ldloc 54; immediates are 7 and match 1:1 in order; chapterColor's immediate is 4285448934 at 12735 (off-by-one relative to stfld 12751), no 8th color constant exists.
- notes: none (0 notes).
- status: IL_CONFIRMED.

**ButtonFx.Update** (IL 479-846, a18 135-162):
checks:
- IL fields: hovering, pressing, k, fill, label ldfld each present.
- IL floats: collect ldc.r4 values → {-1, 1, 18, 3, 7}.
- IL calls: Time::get_unscaledDeltaTime x2, Transform::get_localScale x1, set_localScale x1, Graphic::set_color x2, op_Inequality x2, Component::get_transform x2, Vector3::oneVector ldsfld x1.
- notes: 1 unmanaged load `[181F44CD0]` + 1 stack warning; 0 calls to Mathf.*, 0 Color.Lerp, no 0.04 constant; `abs`, `clamp` not present in IL text.
- raw baseline and ilspy: `if (0f > num10 || !(num10 > 1f))` + `if (pressing)` empty bodies; `float num12 = default;`; `0.04` absent from both files (grep whole file count 0).
- a18: has 7f, 18f, 3f, 0.04f, `Mathf.Clamp01`, `Mathf.Sign`, `Mathf.Abs`, `Vector3.one`, `Color.Lerp(fillNormal, fillHover, num4)`, `Color.Lerp(textNormal, textHover, num4)`; HYPOTHESIS labels in a18 range = 0.
- inferred: 0.04f factor, Clamp01 bounds, hoverScale lerp formula, Color.Lerp target colors.
- status: PARTIAL_IL_LOSS, untagged inferred tween.

**Build** (IL 6493-10498, a18 1603-1742):
- reference audit evidence: 65/65 PASS; 34 notes (9 unresolved, 25 unmanaged); RVA 0x16084 code 12922; 0 surviving call sites (search IL for `DemoShowcase::Build` call occurrences outside method definition/ldftn? Actually earlier evidence check verified no call site; include summary from audit `il_evidence_summary` = 65/65 and `a18_methods_vs_il` Build row; verify a18 hypothesis labels in Build lines = 4? Earlier audit said Build hyp 4? The blocker entry for Build said a18_counterpart hyp=4? It printed `hyp=4`? Actually printed `cp: Build L1603-1742 hyp=4`? Let me check: output earlier: "cp: Build L1603-1742 hyp=4"? It wasn't printed in second summary because excluded Build. In the first summary from checkpoint: Build has 4 HYPOTHESIS sites (a18 L1595, L1680, L1722, L1729? plus comment L1595). Audit a18_methods_vs_il said Build hypothesis? Let's compute from a18 range 1603-1742: HYPOTHESIS lines inside Build: 1680, 1722, 1729 = 3 (L1595 is before Build at 1603? comment above Build at 1595). Earlier blocker said Build hypothesis_labels 3. Let me just compute in script from a18 lines 1603-1742.
- status: PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE (layout args inferred, lazy call HYPOTHESIS, no call site).

**Placeholder/fake-pass scan**:
- scan a18 for tokens TODO/FIXME/NotImplemented/placeholder (in non-comment code), `#if`, `unsafe`, `Cpp2IL`, `//IL_`, `NoteDecompilerIssue`, `Method not found @`.
- `NotSupportedException` 7 occurrences: verify each is inside `IEnumerator.Reset()` by checking the preceding method signature lines (within 5 lines) contain `IEnumerator.Reset()`. Report all 7 are compiler-generated Reset (standard C#).
- `throw new NullReferenceException()` count 20? verify a18 count vs baseline count equality maybe: count in baseline raw. Raw baseline has `throw new NullReferenceException()` from raw decompile? It had `if (list == null) throw new NullReferenceException()` — count both and note. Let me compute in script and report counts, not require equality.
- `stub` word appears only in comments describing the 2 lost IL stubs → not placeholder code.
- fake_pass findings: [].
- Missing HYPOTHESIS labels in a18: list from audit's inferred list where a18_hypothesis_label False and item not the prose item → 7 items (6 tam08 + ButtonFx.Update). Note labelled candidate adds comments for all 7 sites? Earlier 8 comments were added for 6 items (clickHint comment added twice, lines 939 and 1114; crossfade; Breathing; SetDots; ShowCard; loops). Let me verify labelled candidate coverage: 8 prior + 1 new = 17. For the 7 inferred items, count labelled comments: Breathing 1, clickHint 2, crossfade 1, SetDots colors 1, ShowCard colors 1, loops 2 (SetDots + ShowCard), ButtonFx 1 = 9 comments covering 7 items. Plus a18's original 8 = 17. Good.

JSON structure:
```json
{
 "task": "tam15 helper agent-49 - owner-requested DemoShowcase method verification",
 "auditor": "agent-49",
 "inputs": {hashes...},
 "methods": [ {...}, ... ],
 "placeholder_fake_pass_scan": {...},
 "missing_hypothesis_labels_in_a18": [...],
 "verdict": "...",
 "checks": {"total": N, "pass": ..., "fail": ...}
}
```
Also patch audit JSON: `audit["requested_methods_verification"] = {"json": "analysis/requested_methods_verification.json", "checks": {...}, "summary": ..., "new_finding": "...", "method_status": {...}}`.

Markdown output: per-method concise sections with IL-confirmed facts/line refs, inferred/lost items, status; placeholder scan; missing labels; verdict.

Let me write the script now. Need to be careful about the `ldstr` extraction in Build/ctor: for ctor, ldstr list extracted from IL method range includes 15 strings (8 keys + 3 labels + 3 urls + Scenes/StartMenu). Compare.

Let me code it.

### Tool: write (completed)

Input:

~~~~
{"content": "#!/usr/bin/env python3\n\"\"\"tam15 helper agent-49: owner-requested DemoShowcase method verification.\n\nVerifies PickLanguage, Slide::GetImages, DemoShowcase::.ctor, ButtonFx::Update and\nBuild against the recovered Assembly-CSharp IL (filtered class dump), the raw\nbaseline decompile, the fresh ILSpy11 decompile and the agent-18 override (a18).\n\nOutputs:\n  analysis/requested_methods_verification.json\n  analysis/requested_methods_verification.md\nand registers a summary in analysis/demoshowcase_audit.json (preserved by\nfinalize_evidence.py).\n\"\"\"\nimport json, re, hashlib\nfrom collections import Counter\nfrom pathlib import Path\n\nROOT = Path(r\"C:\\dgps4-a49\\work\\tam15\")\nA = ROOT / \"analysis\"\nIL_PATH = Path(r\"C:\\taming\\_xfer\\DemoShowcase.class.il.txt\")\nA18 = ROOT / \"a18\" / \"DemoShowcase.cs\"\nBASE = ROOT / \"baseline\" / \"DemoShowcase.cs\"\nILSPY = Path(r\"C:\\taming\\ilspy_all\\DemoShowcase.cs\")\nAUDIT = A / \"demoshowcase_audit.json\"\nBLOCKERS = A / \"blockers_demoshowcase.json\"\nINV = A / \"demoshowcase_il_inventory.json\"\n\nil_lines = IL_PATH.read_text(encoding=\"utf-8\").splitlines()\ninv = json.loads(INV.read_text(encoding=\"utf-8\"))\naudit = json.loads(AUDIT.read_text(encoding=\"utf-8\"))\nblockers = json.loads(BLOCKERS.read_text(encoding=\"utf-8\"))\na18_text = A18.read_text(encoding=\"utf-8\")\na18 = a18_text.splitlines()\nbase_text = BASE.read_text(encoding=\"utf-8\", errors=\"replace\")\nbase = base_text.splitlines()\nilspy_text = ILSPY.read_text(encoding=\"utf-8\", errors=\"replace\")\nilspy = ilspy_text.splitlines()\nil_by_name = {m[\"name\"]: m for m in inv[\"methods\"]}\nblocker_by_name = {b[\"method\"]: b for b in blockers[\"blockers\"]}\n\ndef sha(p: Path):\n    return hashlib.sha256(p.read_bytes()).hexdigest()\n\ndef method_il(name):\n    m = il_by_name[name]\n    return m, il_lines[m[\"start_line\"] - 1:m[\"end_line\"]]\n\ndef numbered(lines, start):\n    return [(start + i, l.strip()) for i, l in enumerate(lines) if l.strip()]\n\ndef find_line(lines, start, pattern, regex=False):\n    for i, l in enumerate(lines):\n        if (re.search(pattern, l) if regex else pattern in l):\n            return start + i\n    return None\n\ndef il_ins(lines):\n    out = []\n    for l in lines:\n        mm = re.match(r\"^\\s+IL_[0-9A-Fa-f]{4}: (.*)$\", l)\n        if mm:\n            out.append(mm.group(1).strip())\n    return out\n\ndef ldstrs(ins):\n    out = []\n    for x in ins:\n        mm = re.match(r'ldstr \"((?:[^\"\\\\]|\\\\.)*)\"', x)\n        if mm:\n            s = mm.group(1)\n            if not s.startswith((\"Method not found @\", \"Unmanaged memory load\", \"Indirect jump\", \"Warning:\", \"Indirect call\", \"Not implemented\")):\n                out.append(s)\n    return out\n\ndef calls(ins):\n    c = Counter()\n    for x in ins:\n        mm = re.match(r\"call(?:virt)?\\s+(.+)$\", x)\n        if mm and \"NoteDecompilerIssue\" not in mm.group(1):\n            c[mm.group(1).strip()] += 1\n    return c\n\ndef a18_lines(lo, hi):\n    return [(i, a18[i - 1]) for i in range(lo, hi + 1)]\n\ndef a18_hyp_count(lo, hi):\n    return sum(1 for i in range(lo, hi + 1) if \"HYPOTHESIS\" in a18[i - 1])\n\nchecks = []\ndef chk(method, name, ok, detail):\n    checks.append({\"method\": method, \"check\": name, \"ok\": bool(ok), \"detail\": detail})\n    return bool(ok)\n\nmethods_out = []\n\n# ------------------------------------------------------------------ PickLanguage\nname = \"DemoShowcase::PickLanguage\"\nm, lines = method_il(name)\nins = il_ins(lines)\ns, e = m[\"start_line\"], m[\"end_line\"]\ncs = calls(ins)\nfl = [x for x in ins if x.startswith((\"ldc.r4 \", \"ldc.r8 \"))]\norder_ok = (\n    any(\"newarr [mscorlib]System.Int32\" in x for x in ins)\n    and sum(1 for x in ins if re.match(r\"ldc\\.i4 3$\", x)) >= 1\n    and cs.get(\"int32 UIText::get_Language()\", 0) == 1\n)\n# stelem order: [0]=UIText.Language, [1]=2, [2]=1\nstelem_seq = []\nfor i, l in enumerate(lin
... [truncated 31251 chars]
~~~~

Output:

~~~~
Wrote file successfully: work/tam15/tools/verify_requested_methods.py
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "\t\tprivate void Update()\n\t\t{\n\t\t\t// HYPOTHESIS: lifted IL erases Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets; only fields hovering/pressing/k, dt*7, dt*18, k*k*(3-2k), Vector3.one, localScale and 2x Graphic.set_color survive in IL, so the tween formula below is inferred.\n\t\t\tfloat num = ((!hovering) ? 0f : 1f);", "oldString": "\t\tprivate void Update()\n\t\t{\n\t\t\tfloat num = ((!hovering) ? 0f : 1f);", "path": "C:\\dgps4-a49\\work\\tam15\\a49_labeled\\DemoShowcase.cs"}
~~~~

Output:

~~~~
Edited work/tam15/a49_labeled/DemoShowcase.cs (1 replacement)
~~~~


## 138. ASSISTANT (seq 1691, 2027-01-01T13:04:48Z)

### Reasoning

Now:
1. Copy a49_labeled\DemoShowcase.cs to cand_a49_labeled and recompile.
2. In parallel? compile takes ~1-2 min. Meanwhile run audit_demoshowcase.py (independent of compile; it reads local IL, a18, baseline etc.). But verify_requested_methods.py reads a49_labeled file (done) and audit JSON (must run after audit). finalize reads audit + logs/a49_labeled.json so must run after compile JSON exists. Sequence:
   a. Copy file to cand_a49_labeled and run compile_real.py (long).
   b. Meanwhile run audit_demoshowcase.py + verify_requested_methods.py (but avoid running audit while compile? They're independent files; compile writes logs\a49_labeled.*, audit writes analysis\*. Safe to run concurrently? Python scripts read baseline/a18 files, compile reads cand_a49_labeled. Yes independent. But running two shells in parallel is fine.)
   c. Then finalize_evidence.py.
Let's do compile in one call and audit+verify in another in parallel.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; Copy-Item a49_labeled\\DemoShowcase.cs cand_a49_labeled\\DemoShowcase.cs -Force; python C:\\taming\\compile_real.py --src cand_a49_labeled --log logs\\a49_labeled.log --json logs\\a49_labeled.json 2>&1 | Select-Object -Last 3; (Get-FileHash a49_labeled\\DemoShowcase.cs -Algorithm SHA256).Hash.ToLower(); (Get-Item a49_labeled\\DemoShowcase.cs).Length; (Get-Content a49_labeled\\DemoShowcase.cs | Measure-Object -Line).Lines; (Select-String -Path a49_labeled\\DemoShowcase.cs -Pattern 'HYPOTHESIS' -AllMatches | ForEach-Object { $_.Matches.Count } | Measure-Object -Sum).Sum", "timeout": 420000}
~~~~

Output:

~~~~
{"rc": 1, "sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}
top codes: [('CS0030', 6397), ('CS1061', 1377), ('CS0019', 1222), ('CS0266', 752), ('CS0122', 670), ('CS0037', 645), ('CS0029', 276), ('CS0023', 208), ('CS0104', 169), ('CS0117', 141), ('CS1503', 77), ('CS1510', 66)]
1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1
54429
1712
17

~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python tools\\audit_demoshowcase.py > analysis\\audit_run.log 2>&1; Get-Content analysis\\audit_run.log | Select-Object -First 4; python -X utf8 tools\\verify_requested_methods.py 2>&1 | Select-Object -Last 25", "timeout": 180000}
~~~~

Output:

~~~~
IL: {"source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)", "full_dump_bytes": 27212913, "full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7", "filtered_class_il_lf_bytes": 385550, "filtered_class_il_lf_sha256": "77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83", "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"}, "method_count": 92, "total_il_lines": 8458, "total_note_sites": 142, "note_categories": {"unresolved_call": 55, "unmanaged_load": 59, "stack_or_operand_warning": 21, "indirect_jump": 3, "invalid_instruction": 2, "indirect_call": 2}, "methods_with_notes": 26}
evidence check: {'total': 65, 'pass': 65, 'fail': 0}
compile delta: {"errors": -593, "files_with_errors": -1, "files_zero_error": 1, "files_zero_error_zero_markers": 1} demo: [593, 0] [679, 0] regErr: {} regMk: {}
blockers: 26 kinds: {'isolated_il_note': 17, 'partial_il_loss': 6, 'body_lost_stub': 2, 'pseudo_il_stack_arg_damage': 1}
Traceback (most recent call last):
  File "C:\dgps4-a49\work\tam15\tools\verify_requested_methods.py", line 254, in <module>
    b = blocker_by_name[name]
        ~~~~~~~~~~~~~~~^^^^^^
KeyError: 'DemoShowcase::.ctor'

Exit code: 1
~~~~


## 139. ASSISTANT (seq 1705, 2027-01-01T13:04:57Z)

### Reasoning

Two issues:

1. The compile result for a49_labeled gives 12256/110/278/276 — good, 0 regressions. But `(Get-Content | Measure-Object -Line).Lines` returned 1712? Earlier `finalize_evidence.py` reported 1922 lines for 54134 B file. Now file bytes 54429 (increased by 295), but Get-Content line count 1712?? Hmm, `Get-Content` may split on something? Or Measure-Object -Line counts non-empty? Actually `Measure-Object -Line` counts lines that... it counts lines of input strings, should be 1923. Hmm 1712 vs 1922 — maybe `Measure-Object -Line` ignores blank lines? No... Actually PowerShell `Measure-Object -Line` counts lines in strings; for an array of 1923 strings it should count 1923. Hmm maybe the file now has different line endings? Wait `Select-String -Pattern 'HYPOTHESIS' -AllMatches` counted 17 matches — good. Let me check actual line count with python. The finalize script uses `len(lab_text.splitlines())`. The 1712 might be because `(Get-Content ... | Measure-Object -Line)` counts only lines with content? Not sure. Let me verify with python.

2. `verify_requested_methods.py` fails with KeyError 'DemoShowcase::.ctor' because blocker dict excludes `.ctor` (it has 0 notes, so it's not in blockers). In the script for .ctor I do `b = blocker_by_name[name]`; need to handle missing: `b = blocker_by_name.get(name, {"note_counts": {}})`. Same for PickLanguage etc. exist. Fix that.

Also check whether `.ctor` note counts is {} — yes, not in blockers since no notes, so default {}.

Let me fix the script and re-run verify. Also verify labelled file line count with python and then finalize.

Note: the labelled candidate sha is 1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1, 54429 bytes, 17 labels. Good, compile identical 12256/110/278/276.

Let me fix and run.

### Tool: edit (completed)

Input:

~~~~
{"newString": "b = blocker_by_name.get(name, {\"note_counts\": {}})\nchk(name, \"IL: no NoteDecompilerIssue notes in .ctor\", b[\"note_counts\"] == {}, f\"note_counts={b['note_counts']}\")", "oldString": "b = blocker_by_name[name]\nchk(name, \"IL: no NoteDecompilerIssue notes in .ctor\", b[\"note_counts\"] == {}, f\"note_counts={b['note_counts']}\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\verify_requested_methods.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/verify_requested_methods.py (1 replacement)
~~~~

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 tools\\verify_requested_methods.py 2>&1 | Select-Object -Last 25; python -X utf8 -c \"import pathlib; t=pathlib.Path('a49_labeled/DemoShowcase.cs').read_text(encoding='utf-8'); print('lines', len(t.splitlines()), 'bytes', len(t.encode()), 'hyp', t.count('HYPOTHESIS'))\"", "timeout": 120000}
~~~~

Output:

~~~~
checks: {'total': 27, 'pass': 20, 'fail': 7}
FAIL: DemoShowcase::PickLanguage :: IL: int[3] order array with UIText.Language, 2, 1 stelem order :: newarr Int32 + UIText::get_Language x1; stelem contexts=3; IL lines 4041-4260
FAIL: DemoShowcase::.ctor :: IL: fadeSeconds = 0.5 :: IL line 12703, []
FAIL: DemoShowcase::.ctor :: IL: poseSeconds = 3.5 :: IL line 12706, []
FAIL: DemoShowcase::.ctor :: IL: poseFadeSeconds = 0.8 :: IL line 12709, []
FAIL: DemoShowcase::.ctor :: IL: chapterHoldSeconds = 2.5 :: IL line 12742, []
FAIL: DemoShowcase::.ctor :: IL: chapterFadeSeconds = 0.8 :: IL line 12745, []
FAIL: DemoShowcase::.ctor :: IL: showOnLoadAfterChoice = true :: IL line 12700, ['IL_0929: ldc.i4 1']
methods: [('DemoShowcase::PickLanguage', 'IL_CONFIRMED', 0), ('Slide::GetImages', 'IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL', 0), ('DemoShowcase::.ctor', 'IL_CONFIRMED', 0), ('ButtonFx::Update', 'PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18', 0), ('DemoShowcase::Build', 'PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE', 3)]
scan: {'TODO': 0, 'FIXME': 0, 'NotImplemented': 0, 'placeholder': 0, 'HACK': 0, 'unsafe': 0, 'Cpp2IL': 0, '//IL_': 0, 'NoteDecompilerIssue': 0, 'Method not found @': 0, 'NotSupportedException_count': 7, 'NotSupportedException_lines': [304, 396, 615, 719, 861, 1048, 1163], 'all_NotSupportedException_inside_IEnumerator_Reset': True, 'throw_new_NotSupportedException_is_compiler_generated_Reset': True, 'throw_new_NullReferenceException': 20, 'baseline_throw_new_NullReferenceException': 13, 'return_null_lines': [(1294, 'return null;')], 'missing_hypothesis_labels_in_a18': 7, 'a49_labelled_hypothesis_count': 17, 'a49_labelled_hypothesis_lines': [137, 452, 463, 473, 771, 940, 1020, 1117, 1447, 1455, 1474, 1530, 1542, 1603, 1688, 1730, 1737], 'a49_labelled_sha256': '1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1'}
lines 1923 bytes 54429 hyp 17

~~~~


## 140. ASSISTANT (seq 1719, 2027-01-01T13:05:05Z)

### Reasoning

All 7 failures are script logic bugs, not evidence problems:

1. PickLanguage stelem check: contexts include lines from previous IL instructions; my check `any("ldc.i4 0" in c and "ldloc 9" in c for c in stelem_seq[0])` — for stelem 0 context: lines 4098-4103: br, ldloc 6, ldc.i4 0, ldloc 9, stelem — includes "IL_0061: ldc.i4 0" and "ldloc 9" yes; but `"ldc.i4 0" in c` checks exact item? I used `any("ldc.i4 0" in c and "ldloc 9" in c for c in stelem_seq[0])` — c is a list of strings, `"ldc.i4 0" in c` checks membership as exact string in the list, but list elements include `IL_0061: ldc.i4 0`. So `in c` fails. Should join: `c = "\n".join(...)`. Same for stelem_seq[1], [2]. Fix.

2. ctor float checks: I slice `lines[max(0, ln - s - 3):ln - s]` — ln is 1-based absolute line, s is 1-based start, lines index 0 = line s. For stfld at line 12703, the preceding instructions are at 12701 (ldarg.0), 12702 (ldc.r4 0.5). Index math: line 12702 → index 12702 - s = 12702-11936 = 766; my slice `ln - s - 3 : ln - s` = 764:767 → lines 120... wait ln - s = 12703 - 11936 = 767; slice [764:767] → indices 764,765,766 = lines 12700,12701,12702. That should include 12702 (`IL_0934: ldc.r4 0.5`). But output says `[]` and prev filtered for `p.startswith("ldc.r4 ")` — the lines are stripped strings with `IL_0934: ldc.r4 0.5` prefix! `.strip()` doesn't remove the `IL_xxxx:` prefix. Right — in `method_il` I return raw lines, not ins; my prev list items are like `IL_0934: ldc.r4 0.5`, so startswith fails. Fix: parse with regex `re.search(r'ldc\.r4 ([\d.\-]+)', p)` or use ins array. Same for show_imm `show_imm[-1] == "ldc.i4 1"` fails because item is `IL_0929: ldc.i4 1`. Fix by regex.

3. `a18 build hypothesis labels=3`; the earlier blocker said 3 — fine. In method table `a18 HYP` 3.

4. `throw_new_NullReferenceException`: a18 20 vs raw baseline 13 — raw baseline has more `if (x == null) throw new NullReferenceException()` generated differently; that's fine (compiler null-check artifacts: raw had 13 explicit + other patterns). Not a fake-pass issue; note it in JSON.

5. Labelled hypothesis lines: 137, 452, 463, 473, 771, 940, 1020, 1117, 1447, 1455, 1474, 1530, 1542, 1603, 1688, 1730, 1737 → 17 ✓. Note line numbers shifted by +1 after line 137 insertion. Good.

6. PickLanguage: fix stelem join.

Let me patch the script.

### Tool: edit (completed)

Input:

~~~~
{"newString": "for i, l in enumerate(lines):\n    if \"stelem [mscorlib]System.Int32\" in l:\n        ctx = \"\\n\".join(x.strip() for x in lines[max(0, i - 4):i + 1])\n        stelem_seq.append(ctx)\nstelem_ok = (\n    len(stelem_seq) == 3\n    and \"ldc.i4 0\" in stelem_seq[0] and \"ldloc 9\" in stelem_seq[0]\n    and \"ldc.i4 1\" in stelem_seq[1] and \"ldc.i4 2\" in stelem_seq[1]\n    and \"ldc.i4 2\" in stelem_seq[2] and \"ldc.i4 1\" in stelem_seq[2]\n)", "oldString": "for i, l in enumerate(lines):\n    if \"stelem [mscorlib]System.Int32\" in l:\n        ctx = [x.strip() for x in lines[max(0, i - 4):i + 1]]\n        stelem_seq.append(ctx)\nstelem_ok = (\n    len(stelem_seq) == 3\n    and any(\"ldc.i4 0\" in c and \"ldloc 9\" in c for c in stelem_seq[0])\n    and any(\"ldc.i4 1\" in c and \"ldc.i4 2\" in c for c in stelem_seq[1])\n    and any(\"ldc.i4 2\" in c and \"ldc.i4 1\" in c for c in stelem_seq[2])\n)", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\verify_requested_methods.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/verify_requested_methods.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "def prev_ins(lines, start, abs_line, n=3):\n    idx = abs_line - start\n    out = []\n    for l in lines[max(0, idx - n):idx]:\n        mm = re.match(r\"\\s+IL_[0-9A-Fa-f]{4}: (.*)$\", l)\n        if mm:\n            out.append(mm.group(1).strip())\n    return out\n\nfor field, val in [(\"fadeSeconds\", \"0.5\"), (\"poseSeconds\", \"3.5\"), (\"poseFadeSeconds\", \"0.8\"),\n                   (\"chapterHoldSeconds\", \"2.5\"), (\"chapterFadeSeconds\", \"0.8\")]:\n    ln = find_line(lines, s, f\"stfld float32 DemoShowcase::{field}\")\n    prev = prev_ins(lines, s, ln, 3) if ln else []\n    il_val = [p for p in prev if p.startswith(\"ldc.r4 \")]\n    ok = ln is not None and il_val and il_val[-1].split()[1] == val\n    float_checks.append((field, val, ln, il_val[-1] if il_val else None, ok))\n    chk(name, f\"IL: {field} = {val}\", ok, f\"IL line {ln}, {il_val}\")\nreq_line = next((s + i for i, l in enumerate(lines) if \"stfld int32 DemoShowcase::requestedShot\" in l), None)\nreq_imm = [p for p in prev_ins(lines, s, req_line, 3) if p.startswith(\"ldc.i8\")]\nchk(name, \"IL: requestedShot = -1 (ldc.i8 4294967295)\", req_line is not None and req_imm and \"4294967295\" in req_imm[0] and \"requestedShot = -1;\" in ctor_src,\n    f\"IL line {req_line}, immediate {req_imm}\")\nshow_line = next((s + i for i, l in enumerate(lines) if \"stfld bool DemoShowcase::showOnLoadAfterChoice\" in l), None)\nshow_imm = [p for p in prev_ins(lines, s, show_line, 3) if p.startswith(\"ldc.i4\")]\nchk(name, \"IL: showOnLoadAfterChoice = true\", show_line is not None and show_imm and show_imm[-1] == \"ldc.i4 1\" and \"showOnLoadAfterChoice = true;\" in ctor_src,\n    f\"IL line {show_line}, {show_imm}\")", "oldString": "for field, val in [(\"fadeSeconds\", \"0.5\"), (\"poseSeconds\", \"3.5\"), (\"poseFadeSeconds\", \"0.8\"),\n                   (\"chapterHoldSeconds\", \"2.5\"), (\"chapterFadeSeconds\", \"0.8\")]:\n    ln = find_line(lines, s, f\"stfld float32 DemoShowcase::{field}\")\n    prev = [l.strip() for l in lines[max(0, ln - s - 3):ln - s]]\n    il_val = [p for p in prev if p.startswith(\"ldc.r4 \")]\n    ok = ln is not None and il_val and il_val[-1].split()[1] == val\n    float_checks.append((field, val, ln, il_val[-1] if il_val else None, ok))\n    chk(name, f\"IL: {field} = {val}\", ok, f\"IL line {ln}, {il_val}\")\nreq_line = next((s + i for i, l in enumerate(lines) if \"stfld int32 DemoShowcase::requestedShot\" in l), None)\nreq_imm = [l.strip() for l in lines[req_line - s - 2:req_line - s] if \"ldc.i8\" in l]\nchk(name, \"IL: requestedShot = -1 (ldc.i8 4294967295)\", req_line is not None and req_imm and \"4294967295\" in req_imm[0] and \"requestedShot = -1;\" in ctor_src,\n    f\"IL line {req_line}, immediate {req_imm}\")\nshow_line = next((s + i for i, l in enumerate(lines) if \"stfld bool DemoShowcase::showOnLoadAfterChoice\" in l), None)\nshow_imm = [l.strip() for l in lines[show_line - s - 2:show_line - s] if \"ldc.i4\" in l]\nchk(name, \"IL: showOnLoadAfterChoice = true\", show_line is not None and show_imm and show_imm[-1] == \"ldc.i4 1\" and \"showOnLoadAfterChoice = true;\" in ctor_src,\n    f\"IL line {show_line}, {show_imm}\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\verify_requested_methods.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/verify_requested_methods.py (1 replacement)
~~~~


## 141. ASSISTANT (seq 1733, 2027-01-01T13:05:22Z)

### Reasoning

Also need to fix the raw_erased check for ButtonFx maybe; it passed already (no fail listed for ButtonFx). Good. Re-run verify; then update finalize_evidence.py to include requested verification section in method audit MD and re-run finalize.

Let me look at finalize_evidence.py end where it writes MD to add section 6. Let me read the tail around lines where it appends verdict + writes.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 tools\\verify_requested_methods.py 2>&1 | Select-Object -First 8; \"--- finalize tail\"; python -X utf8 -c @'\nimport pathlib\ns=pathlib.Path(\"tools/finalize_evidence.py\").read_text(encoding=\"utf-8\").splitlines()\nfor i,l in enumerate(s):\n    if \"## 5. Verdict\" in l or \"write_text\" in l or \"## 4.\" in l or \"## 3.\" in l:\n        print(i+1, l.rstrip()[:140])\n'@"}
~~~~

Output:

~~~~
checks: {'total': 27, 'pass': 27, 'fail': 0}
methods: [('DemoShowcase::PickLanguage', 'IL_CONFIRMED', 0), ('Slide::GetImages', 'IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL', 0), ('DemoShowcase::.ctor', 'IL_CONFIRMED', 0), ('ButtonFx::Update', 'PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18', 0), ('DemoShowcase::Build', 'PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE', 3)]
scan: {'TODO': 0, 'FIXME': 0, 'NotImplemented': 0, 'placeholder': 0, 'HACK': 0, 'unsafe': 0, 'Cpp2IL': 0, '//IL_': 0, 'NoteDecompilerIssue': 0, 'Method not found @': 0, 'NotSupportedException_count': 7, 'NotSupportedException_lines': [304, 396, 615, 719, 861, 1048, 1163], 'all_NotSupportedException_inside_IEnumerator_Reset': True, 'throw_new_NotSupportedException_is_compiler_generated_Reset': True, 'throw_new_NullReferenceException': 20, 'baseline_throw_new_NullReferenceException': 13, 'return_null_lines': [(1294, 'return null;')], 'missing_hypothesis_labels_in_a18': 7, 'a49_labelled_hypothesis_count': 17, 'a49_labelled_hypothesis_lines': [137, 452, 463, 473, 771, 940, 1020, 1117, 1447, 1455, 1474, 1530, 1542, 1603, 1688, 1730, 1737], 'a49_labelled_sha256': '1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1'}
--- finalize tail
90 (A / "demoshowcase_audit.json").write_text(json.dumps(audit, indent=1), encoding="utf-8")
92 (A / "blockers_demoshowcase.json").write_text(json.dumps(blockers, indent=1), encoding="utf-8")
119 lines.append("## 3. Per-method IL-loss blockers (26 IL methods carry notes)\n")
140 lines.append("## 4. WIP -> a18 change surface\n")
144 lines.append("## 5. Verdict\n")
150 (A / "demoshowcase_method_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

~~~~


## 142. ASSISTANT (seq 1743, 2027-01-01T13:05:25Z)

### Reasoning

27/27 PASS. Now update finalize_evidence.py:
- The `blockers["a49_labelled_candidate"]` section maybe fine; update.
- Add section 6 to method audit MD with the requested-method verification table and status, and mention labelled candidate hash is computed from file. Also the MD "True IL-loss blockers (3)" says "plus 15 isolated..." — after reclassification, partial_il_loss is 6 methods (SetDots, ShowCard, NewRow, NewText, NewImage, ButtonFx.Update), isolated 17. In the static text of finalize_evidence.py, line for partial says: "`SetDots` (18 notes), `ShowCard` (21), `NewRow` (7), `NewText` (7), `NewImage` (7), `Slide::GetImages` (3), ..." and says blockers count 26. Should update to mention ButtonFx.Update and the 17 isolated. Let me read finalize_evidence.py lines 92-152 to edit the markdown strings accurately.

### Tool: read (completed)

Input:

~~~~
{"limit": 65, "offset": 92, "path": "C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py"}
~~~~

Output:

~~~~
Read file C:\dgps4-a49\work\tam15\tools\finalize_evidence.py, lines 92-153
92: (A / "blockers_demoshowcase.json").write_text(json.dumps(blockers, indent=1), encoding="utf-8")
93: 
94: # ---- markdown method audit ----
95: lines = []
96: lines.append("# DemoShowcase.cs per-method IL-vs-source audit (tam15 helper agent-49)\n")
97: lines.append("Audited candidate: agent-18 tam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`), "
98:              f"53,265 B, sha256 `{audit['candidate']['sha256']}`.\n")
99: lines.append("Source of truth: recovered `Assembly-CSharp.dll` 3,726,848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`, "
100:              "`ilspycmd 11.3.0.10298 -il` full dump 27,212,913 B sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`; "
101:              "filtered class IL 385,550 B LF sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83` (line numbers below are filtered-class IL lines).\n")
102: lines.append("## 1. Compile verification on canonical wave-3 baseline (388 sources, 271 refs)\n")
103: c = audit["compile_delta"]
104: lines.append("| Tree | Errors | Files with errors | Zero-error files | Zero-error + 0-marker | DemoShowcase errors | DemoShowcase markers |")
105: lines.append("|---|---:|---:|---:|---:|---:|---:|")
106: lines.append(f"| canonical baseline | {c['baseline']['errors']} | {c['baseline']['files_with_errors']} | {c['baseline']['files_zero_error']} | {c['baseline']['files_zero_error_zero_markers']} | 593 | 679 |")
107: lines.append(f"| + a18 override | {c['candidate_a18']['errors']} | {c['candidate_a18']['files_with_errors']} | {c['candidate_a18']['files_zero_error']} | {c['candidate_a18']['files_zero_error_zero_markers']} | 0 | 0 |")
108: lines.append(f"| + a49 HYPOTHESIS-labelled copy | {lab['compile']['errors']} | {lab['compile']['files_with_errors']} | {lab['compile']['files_zero_error']} | {lab['compile']['files_zero_error_zero_markers']} | 0 | 0 |")
109: lines.append("")
110: lines.append(f"- Per-file diff baseline -> a18: {c['changed_error_files']} (errors), {c['changed_marker_files']} (markers); regressions: none in any of the other 387 files.")
111: lines.append(f"- Per-file diff baseline -> a49-labelled: {changed_err} (errors), {changed_mk} (markers); regressions: none.")
112: lines.append(f"- Baseline marker total {audit['verification_provenance']['baseline_marker_total']} = 23,496 (matches canonical baseline).")
113: lines.append(f"- Fresh ILSpy11 decompile alternative: `C:\\taming\\ilspy_all\\DemoShowcase.cs` (4,570 lines, 766 markers) compiles with **18 errors (all CS1525 `(T)(ref x)` artifacts)**, files with errors 1, zero-error 387. Fixing 18 ref-casts would reach 0 errors but leave 766 active markers; it is NOT a 0/0 deliverable.\n")
114: lines.append("## 2. IL inventory and evidence verification\n")
115: il = audit["il"]
116: lines.append(f"- DemoShowcase class IL: {il['method_count']} methods, {il['total_il_lines']} IL lines, {il['total_note_sites']} `NoteDecompilerIssue` sites across {il['methods_with_notes']} methods.")
117: lines.append(f"- Note categories: {il['note_categories']} (sum {il['total_note_sites']}).")
118: lines.append(f"- a18 IL evidence claims re-verified against the local dump: **{audit['il_evidence_summary']['pass']}/{audit['il_evidence_summary']['total']} PASS** (0 FAIL) — see `il_evidence_check.txt`.\n")
119: lines.append("## 3. Per-method IL-loss blockers (26 IL methods carry notes)\n")
120: lines.append("| IL method | RVA | code B | IL lines | dump lines | unresolved | unmanaged | other | blocker kind | a18 counterpart | a18 hyp |")
121: lines.append("|---|---|---:|---:|---|---:|---:|---:|---|---|---:|")
122: cat_names = ["unresolved_call", "unmanaged_load"]
123: for b in blockers["blockers"]:
124:     cp = b.get("a18_counterpart") or []
125:     cp_s = "; ".join(f"{x['cs_type'].split('/')[-1]}::{x['cs_method']} L{x['cs_lines']}" for x in cp) or "(none in a18)"
126:     hyp = sum(x[
... [truncated 5119 chars]
~~~~


## 143. ASSISTANT (seq 1753, 2027-01-01T13:05:29Z)

### Reasoning

Updates to finalize_evidence.py:
- Line 136: update count text: "partial_il_loss 6 methods (SetDots 18 notes, ShowCard 21, NewRow 7, NewText 7, NewImage 7, ButtonFx.Update 2) ... plus 17 isolated notes". Also mention the six/seven inferred semantics: say "the inferred semantics listed below (7 items + prose check) are untagged in a18".
- Add section 6 reading requested_methods_verification.json if exists: table of method/status/checks, mention 27/27 PASS, placeholder scan none, ButtonFx new finding. That section should come after section 5 or before? Add after verdict as "## 6. Owner-requested method verification..." to keep 1-5. Also fix the labelled copy path reference in line 149: actual repo path is `taming/tam15/helpers/agent-49/candidate/a49-hypothesis-labelled/DemoShowcase.cs`.
- Since finalize_evidence.py reads `analysis/requested_methods_verification.json` produced after audit; finalize must run after verify. Good.

Let me edit finalize_evidence.py.

### Tool: edit (completed)

Input:

~~~~
{"newString": "lines.append(\"### Partial IL damage resolved by the tam08 WIP rewrite (a18 carries them marker-free; untagged inferences listed below)\\n\")\nlines.append(\"`partial_il_loss` = 6 methods: `SetDots` (18 notes), `ShowCard` (21), `NewRow` (7), `NewText` (7), `NewImage` (7), `ButtonFx.Update` (2, reclassified after owner-requested verification: skeleton/constants IL-confirmed, tween formula inferred). `isolated_il_note` = 17 methods (`Slide::GetImages` 3, `ShowShots.MoveNext` 1, `WaitClick.MoveNext` 1, `Breathing` 1, `PickLanguage` 1, `Start` 1, `NewTextButton` 1, `Slide::.ctor`/`Shot::.ctor`, `ButtonFx` display-class lambda, 6x iterator `Reset`). See `blockers_demoshowcase.json`. Most IL notes are inlined Cpp2IL helper/metadata artifacts, but the inferred semantics below are not tagged `HYPOTHESIS` in a18:\\n\")", "oldString": "lines.append(\"### Partial IL damage resolved by the tam08 WIP rewrite (a18 carries them marker-free, 0 HYPOTHESIS labels)\\n\")\nlines.append(\"`SetDots` (18 notes), `ShowCard` (21), `NewRow` (7), `NewText` (7), `NewImage` (7), `Slide::GetImages` (3), `ButtonFx::Update` (2), `ShowShots.MoveNext` (1), `WaitClick.MoveNext` (1), `Breathing` (1), plus 15 isolated stack-warning/reset/ctor/helper notes (see `blockers_demoshowcase.json`). These methods are byte-identical to tam08 WIP and compile clean; the IL notes are inlined Cpp2IL helper/metadata artifacts, but tam08's report lists six **inferred semantics** in them that a18 does not tag `HYPOTHESIS`:\\n\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/finalize_evidence.py (1 replacement)
~~~~

### Tool: edit (completed)

Input:

~~~~
{"newString": "lines.append(f\"- **Labelled copy delivered by a49:** `candidate/a49-hypothesis-labelled/DemoShowcase.cs` = a18 file + HYPOTHESIS comments only, {lab['hypothesis_count']} HYPOTHESIS labels, same compile result (0/0, 12256/110/278/276), sha256 `{lab['sha256']}`.\")\nrv_path = A / \"requested_methods_verification.json\"\nif rv_path.exists():\n    rv = json.loads(rv_path.read_text(encoding=\"utf-8\"))\n    lines.append(\"\")\n    lines.append(\"## 6. Owner-requested method verification (PickLanguage, Slide::GetImages, .ctor, ButtonFx.Update, Build)\\n\")\n    lines.append(f\"- Dedicated checks: **{rv['checks_summary']['pass']}/{rv['checks_summary']['total']} PASS, {rv['checks_summary']['fail']} FAIL** (see `requested_methods_verification.md` / `.json`).\")\n    lines.append(\"\")\n    lines.append(\"| Method | IL lines | a18 lines | a18 HYP | Status |\")\n    lines.append(\"|---|---|---|---:|---|\")\n    for x in rv[\"methods\"]:\n        lines.append(f\"| `{x['method']}` | {x['dump_lines']} (RVA {x['rva']}, {x['code_size']} B) | {x['a18_lines']} | {x['a18_hypothesis_labels']} | {x['status']} |\")\n    lines.append(\"\")\n    for f in rv[\"new_findings\"]:\n        lines.append(f\"- {f}\")\n    scan = rv[\"placeholder_fake_pass_scan\"]\n    lines.append(f\"- Placeholder/fake-pass scan: TODO={scan['TODO']}, FIXME={scan['FIXME']}, NotImplemented={scan['NotImplemented']}, placeholder={scan['placeholder']}, unsafe={scan['unsafe']}, Cpp2IL={scan['Cpp2IL']}; 7 `NotSupportedException` throws are all compiler-generated `IEnumerator.Reset()` bodies -> **no placeholder/fake-pass found**.\")\n(A / \"demoshowcase_method_audit.md\").write_text(\"\\n\".join(lines) + \"\\n\", encoding=\"utf-8\")", "oldString": "lines.append(f\"- **Labelled copy delivered by a49:** `candidate/DemoShowcase.hypothesis-labelled.cs` = a18 file + HYPOTHESIS comments only, {lab['hypothesis_count']} HYPOTHESIS labels, same compile result (0/0, 12256/110/278/276), sha256 `{lab['sha256']}`.\")\n(A / \"demoshowcase_method_audit.md\").write_text(\"\\n\".join(lines) + \"\\n\", encoding=\"utf-8\")", "path": "C:\\dgps4-a49\\work\\tam15\\tools\\finalize_evidence.py"}
~~~~

Output:

~~~~
Edited work/tam15/tools/finalize_evidence.py (1 replacement)
~~~~


## 144. ASSISTANT (seq 1767, 2027-01-01T13:05:42Z)

### Reasoning

Now run finalize_evidence.py (audit + verify already run after edits? Order: audit ran, verify ran, labelled file updated + compiled. finalize will load audit JSON (which has requested_methods_verification section added by verify), add labelled candidate (17 labels, new sha 1d3ea3e8...), rewrite audit JSON and blockers, write method audit MD.

Wait: verify_requested_methods.py was run BEFORE compile? No: I ran audit+verify in parallel with compile; verify failed the first time (KeyError) so it didn't update audit JSON; after fixing, I re-ran verify — at that point a49_labeled had 17 labels. Good. verify's input a49_labelled sha = 1d3ea3e8... recorded. Now finalize reads labelled file + logs/a49_labeled.json (new compile 12256/110/278/276). Let's run finalize.

Then inspect outputs: audit JSON lab hash, blockers ButtonFx kind, counts, markdown. Then copy files to repo and update README/report. Also check git status and the background ssh process (PID 7068 ssh, started 12:51:58 — likely my stuck background job; check if still needed; the talk2 job completed. The ssh job sh_2d146b688001jAr22C0xrcG9I6 was foreach ssh; PID 7068 might be from that. Let me check if still running and kill if so). Actually `Get-Process ssh` earlier showed PID 7068 started 12:51:58; current time maybe ~13:0x. The background job might still be running ssh to agent-38/18/16/59 with a dir search that hangs. I'll stop that background shell via... I can't directly kill a shell ID tool, but I can Stop-Process -Id 7068 if it's still running, which likely terminates the ssh. Let me check first. It doesn't matter much. Let me run finalize now.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49\\work\\tam15; python -X utf8 tools\\finalize_evidence.py > analysis\\finalize_run.log 2>&1; Get-Content analysis\\finalize_run.log | Select-Object -First 4 | ForEach-Object { $_.Substring(0, [Math]::Min(330, $_.Length)) }; python -X utf8 -c @'\nimport json\na=json.load(open(\"analysis/demoshowcase_audit.json\"))\nl=a[\"candidate_labelled_by_a49\"]\nprint(\"lab:\", {k:l[k] for k in (\"bytes\",\"lines\",\"sha256\",\"markers\",\"hypothesis_count\",\"demo_errors\",\"demo_markers\",\"changed_error_files\",\"changed_marker_files\",\"error_regressions\",\"marker_regressions\")})\nprint(\"lab compile:\", l[\"compile\"])\nprint(\"rv in audit:\", \"requested_methods_verification\" in a, a.get(\"requested_methods_verification\",{}).get(\"checks_summary\"))\nb=json.load(open(\"analysis/blockers_demoshowcase.json\"))\nfrom collections import Counter\nprint(\"kinds:\", Counter(x[\"blocker_kind\"] for x in b[\"blockers\"]))\nbu=[x for x in b[\"blockers\"] if x[\"method\"]==\"ButtonFx::Update\"][0]\nprint(\"ButtonFx:\", bu[\"blocker_kind\"], bu[\"fidelity\"][:120])\nprint(\"ButtonFx resolution:\", bu[\"a18_resolution\"][:220])\ngi=[x for x in b[\"blockers\"] if x[\"method\"]==\"Slide::GetImages\"][0]\nprint(\"GetImages resolution:\", gi[\"a18_resolution\"][:200])\n'@; \"--- md lines\"; (Get-Content analysis\\demoshowcase_method_audit.md | Measure-Object -Line).Lines; Select-String -Path analysis\\demoshowcase_method_audit.md -Pattern '^## |^\\| `DemoShowcase::PickLanguage|^\\| `DemoShowcase::\\.ctor|^\\| `ButtonFx::Update|^\\| `Slide::GetImages' | ForEach-Object { $_.Line.Substring(0, [Math]::Min(160, $_.Line.Length)) }", "timeout": 120000}
~~~~

Output:

~~~~
labelled candidate: {"bytes": 54429, "lines": 1923, "sha256": "1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1", "markers": 0, "hypothesis_count": 17, "compile": {"sources": 388, "refs": 271, "errors": 12256, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}, "demo_errors":
tree manifests: {'files': 388, 'manifest_sha256': '7592800b57f02d96260f815d9c3756df85343f7f12d18343a380317f04c68301', 'demo': 'DemoShowcase.cs:b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe:138228'} 2ba856d5f9068ebfc704016acd61717eab23086a4a0d4965e969ae23ef29fb1e bda028e479e295b270f46b6b261bb166b1c8a9447e65d882
markdown lines: 89
lab: {'bytes': 54429, 'lines': 1923, 'sha256': '1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1', 'markers': 0, 'hypothesis_count': 17, 'demo_errors': [593, 0], 'demo_markers': [679, 0], 'changed_error_files': {'DemoShowcase.cs': [593, 0]}, 'changed_marker_files': {'DemoShowcase.cs': [679, 0]}, 'error_regressions': {}, 'marker_regressions': {}}
lab compile: {'sources': 388, 'refs': 271, 'errors': 12256, 'files_with_errors': 110, 'files_zero_error': 278, 'files_zero_error_zero_markers': 276}
rv in audit: True {'total': 27, 'pass': 27, 'fail': 0}
kinds: Counter({'isolated_il_note': 17, 'partial_il_loss': 6, 'body_lost_stub': 2, 'pseudo_il_stack_arg_damage': 1})
ButtonFx: partial_il_loss PARTIAL - pseudo-IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press-shrink factor, the hoverScale multiplier and Color.Ler
ButtonFx resolution: a18 completes the erased IL branches with an inferred hover/press tween: Mathf.Clamp01 step bounds, 0.04f press shrink, 1+(hoverScale-1)*num4 scale multiplier and Color.Lerp(fillNormal/fillHover/textNormal/textHover, num
GetImages resolution: a18 rewrite is marker-free and compile-clean with 0 HYPOTHESIS labels; IL confirms new List<Sprite>(), PickLanguage(images) with null check, morePoses != null guard, PickLanguage(morePose.images) with
--- md lines
82
## 1. Compile verification on canonical wave-3 baseline (388 sources, 271 refs)
## 2. IL inventory and evidence verification
## 3. Per-method IL-loss blockers (26 IL methods carry notes)
| `Slide::GetImages` | 0x1b4cb4 | 398 | 105 | 55-218 | 1 | 1 | {'stack_or_operand_warning': 1} | isolated_il_note | Slide::GetImages L31-54 | 0 |
| `ButtonFx::Update` | 0x1b4fbc | 916 | 263 | 479-846 | 0 | 1 | {'stack_or_operand_warning': 1} | partial_il_loss | ButtonFx::Update L135-162 | 0 |
| `DemoShowcase::PickLanguage` | 0x1482c | 600 | 156 | 4041-4260 | 0 | 0 | {'stack_or_operand_warning': 1} | isolated_il_note | DemoShowcase::PickLanguage L1266
## 4. WIP -> a18 change surface
## 5. Verdict
## 6. Owner-requested method verification (PickLanguage, Slide::GetImages, .ctor, ButtonFx.Update, Build)
| `DemoShowcase::PickLanguage` | 4041-4260 (RVA 0x1482c, 600 B) | 1270-1295 | 0 | IL_CONFIRMED |
| `Slide::GetImages` | 55-218 (RVA 0x1b4cb4, 398 B) | 31-54 | 0 | IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL |
| `DemoShowcase::.ctor` | 11936-12798 (RVA 0x1a2d8, 2718 B) | 1831-1914 | 0 | IL_CONFIRMED |
| `ButtonFx::Update` | 479-846 (RVA 0x1b4fbc, 916 B) | 135-162 | 0 | PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18 |

~~~~


## 145. ASSISTANT (seq 1777, 2027-01-01T13:05:50Z)

### Reasoning

Everything regenerated cleanly:
- labelled candidate: 54429 B, 1923 lines, sha 1d3ea3e8..., 0 markers, 17 HYPOTHESIS, compile 12256/110/278/276, per-file delta only DemoShowcase.cs, 0 regressions.
- audit has requested_methods_verification 27/27.
- blockers: isolated 17, partial 6, body_lost 2, pseudo 1.

Wait: the count of blockers remains 26 (17+6+2+1 = 26). Good.

Now copy updated files into repo:
- evidence: demoshowcase_audit.json, blockers_demoshowcase.json, demoshowcase_method_audit.md, il_evidence_check.txt (unchanged? audit regenerated it, same), requested_methods_verification.json, requested_methods_verification.md.
- candidate/a49-hypothesis-labelled/DemoShowcase.cs (new hash).
- tools: audit_demoshowcase.py, finalize_evidence.py, verify_requested_methods.py (new), parse_demo_il.py, extract_cs_methods.py (unchanged, copy fine).
- README.md update: 17 labels, new sha, new evidence files, ButtonFx finding, GetImages/c tor/PickLanguage verification results, blockers counts 6 partial/17 isolated, recommended owner action.
- reports/helpers/tam15-agent-49.md update: add findings about owner-requested verification, update labelled candidate size/hash/labels, counts, add evidence files to Changes/Verification, remove/adjust "six inferred" → "seven inferred", update blockers counts (partial 6, isolated 17), mention ctor colors IL-confirmed, no placeholder/fake-pass.

Also check `requested_methods_verification.md` content quickly for correctness/formatting before copying. And verify the audit method table in demoshowcase_method_audit.md section 6 format; fine.

Let me also double check a couple of statements in the report:
- "a18 HYP=3" for Build: We counted 3 HYPOTHESIS lines within 1603-1742 (the 4th label at L1595 is the block comment above Build? Actually comment at L1595 is before Build start 1603; earlier report said Build has 4 HYPOTHESIS sites: 1595 comment, 1680, 1722, 1729. In audit a18_methods_vs_il Build row hypothesis count = 3; fine since line 1595 is outside method lines. Not critical; report says 8 total.
- Report/README mention "18 isolated notes" & "5 partial" → change to 17 isolated / 6 partial.
- In the report, the "Per-method IL-loss blockers" section lists partial as `SetDots, ShowCard, NewRow, NewText, NewImage` + isolated; update to include ButtonFx.Update in partial, and isolated count 17.
- Add ButtonFx.Update to "Untagged inferred semantics inherited from tam08" paragraph → now "seven inferred semantics (six tam08 + ButtonFx.Update found in owner-requested verification)".

Let me read the relevant chunks of the report to edit accurately. Also copy files first in parallel? Do the copies and then update README/report with edits. Let me copy files and check requested_methods_verification.md head.

### Tool: shell (completed)

Input:

~~~~
{"command": "cd C:\\dgps4-a49; $base='repo\\taming\\tam15\\helpers\\agent-49'; Copy-Item work\\tam15\\analysis\\demoshowcase_audit.json \"$base\\evidence\\demoshowcase_audit.json\" -Force; Copy-Item work\\tam15\\analysis\\blockers_demoshowcase.json \"$base\\evidence\\blockers_demoshowcase.json\" -Force; Copy-Item work\\tam15\\analysis\\demoshowcase_method_audit.md \"$base\\evidence\\demoshowcase_method_audit.md\" -Force; Copy-Item work\\tam15\\analysis\\il_evidence_check.txt \"$base\\evidence\\il_evidence_check.txt\" -Force; Copy-Item work\\tam15\\analysis\\requested_methods_verification.json \"$base\\evidence\\requested_methods_verification.json\" -Force; Copy-Item work\\tam15\\analysis\\requested_methods_verification.md \"$base\\evidence\\requested_methods_verification.md\" -Force; Copy-Item work\\tam15\\a49_labeled\\DemoShowcase.cs \"$base\\candidate\\a49-hypothesis-labelled\\DemoShowcase.cs\" -Force; Copy-Item work\\tam15\\tools\\audit_demoshowcase.py,work\\tam15\\tools\\finalize_evidence.py,work\\tam15\\tools\\verify_requested_methods.py,work\\tam15\\tools\\parse_demo_il.py,work\\tam15\\tools\\extract_cs_methods.py \"$base\\tools\\\" -Force; git -C repo status --short; \"--- requested md head\"; Get-Content work\\tam15\\analysis\\requested_methods_verification.md -TotalCount 55"}
~~~~

Output:

~~~~
 M taming/tam15/helpers/agent-49/candidate/a49-hypothesis-labelled/DemoShowcase.cs
 M taming/tam15/helpers/agent-49/evidence/blockers_demoshowcase.json
 M taming/tam15/helpers/agent-49/evidence/demoshowcase_audit.json
 M taming/tam15/helpers/agent-49/evidence/demoshowcase_method_audit.md
 M taming/tam15/helpers/agent-49/tools/audit_demoshowcase.py
 M taming/tam15/helpers/agent-49/tools/finalize_evidence.py
?? taming/tam15/helpers/agent-49/evidence/requested_methods_verification.json
?? taming/tam15/helpers/agent-49/evidence/requested_methods_verification.md
?? taming/tam15/helpers/agent-49/tools/verify_requested_methods.py
--- requested md head
# DemoShowcase owner-requested method verification (tam15 helper agent-49)

Verifies `PickLanguage`, `Slide::GetImages`, `DemoShowcase::.ctor`, `ButtonFx::Update` and `Build` against the recovered IL, raw baseline and fresh ILSpy11 decompile. All checks: **27/27 PASS, 0 FAIL**.

| Method | IL lines | a18 lines | a18 HYP | Status |
|---|---|---|---:|---|
| `DemoShowcase::PickLanguage` | 4041-4260 (RVA 0x1482c, 600 B) | 1270-1295 | 0 | IL_CONFIRMED |
| `Slide::GetImages` | 55-218 (RVA 0x1b4cb4, 398 B) | 31-54 | 0 | IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL |
| `DemoShowcase::.ctor` | 11936-12798 (RVA 0x1a2d8, 2718 B) | 1831-1914 | 0 | IL_CONFIRMED |
| `ButtonFx::Update` | 479-846 (RVA 0x1b4fbc, 916 B) | 135-162 | 0 | PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18 |
| `DemoShowcase::Build` | 6493-10498 (RVA 0x16084, 12922 B) | 1603-1742 | 3 | PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE |

## DemoShowcase::PickLanguage

- RVA `0x1482c`, code 600 B, IL dump lines 4041-4260, notes {'stack_or_operand_warning': 1}.
- **IL-confirmed:**
  - int[] order = new int[3]; order[0]=UIText.Language; order[1]=2; order[2]=1 (IL 4085-4103)
  - first loop: index >= 0 && index < images.Length && images[index] != null -> return images[index]
  - second loop: first non-null images[j] -> return; else return null
  - images != null guard (IL ldarg images; ldc.i4 0; ceq; brtrue -> return null)
- **Status:** `IL_CONFIRMED`. Only a trailing Cpp2IL stack warning at method end; logic fully recoverable and a18 matches.

## Slide::GetImages

- RVA `0x1b4cb4`, code 398 B, IL dump lines 55-218, notes {'unresolved_call': 1, 'unmanaged_load': 1, 'stack_or_operand_warning': 1}.
- **IL-confirmed:**
  - List<Sprite> list = new List<Sprite>(); sprite = PickLanguage(images); if (sprite != null) list.Add(sprite)
  - if (morePoses != null) foreach (Shot morePose in morePoses) [raw baseline: if (obj != null)] -> PickLanguage(morePose.images) -> if != null list.Add
  - List<Shot>.Enumerator Dispose + IEnumerator.MoveNext loop plumbing (unresolved @18101C140 is the inlined GetEnumerator)
  - return list
- **Inferred / lost in IL:**
  - unmanaged load [v221 @ stack_-30+10] replaces the morePose.images argument; a18 fills morePose.images - forced by Shot's only Sprite[] field (Shot::images), raw baseline L52 shows PickLanguage((Sprite[])0)
- **Status:** `IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL`. No placeholder/stub; the single inferred token (morePose.images) is forced by the type and raw-baseline null guard. 0 HYPOTHESIS labels needed.

## DemoShowcase::.ctor

- RVA `0x1a2d8`, code 2718 B, IL dump lines 11936-12798, notes {}.
- **IL-confirmed:**
  - 8 text keys in order ['ui.demo.s_normal.title', 'ui.demo.s_normal.caption', 'ui.demo.s1.title', 'ui.demo.s1.caption', 'ui.demo.m_normal.title', 'ui.demo.m_normal.caption', 'ui.demo.m1.title', 'ui.demo.m1.caption'] (IL ldstr ['ui.demo.s_normal.title', 'ui.demo.s_normal.caption', 'ui.demo.s1.title', 'ui.demo.s1.caption', 'ui.demo.m_normal.title', 'ui.demo.m_normal.caption', 'ui.demo.m1.title', 'ui.demo.m1.caption'])
  - 3 links ['Patreon', 'https://www.patreon.com/c/WMGames/home', 'Ci-en', 'https://ci-en.dlsite.com/creator/16763', 'X', 'https://x.com/wrmy_'] and titleSceneName='Scenes/StartMenu'
  - 4x images = new Sprite[5] (newarr Sprite at IL lines [12
... [truncated 1976 chars]
~~~~


## 146. ASSISTANT (seq 1787, 2027-01-01T13:05:58Z)

**Error:**

~~~~
{"message": "Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.", "response": {"body": "{\"type\":\"error\",\"error\":{\"type\":\"FreeUsageLimitError\",\"message\":\"Free usage limit reached. Free models work in OpenCode (https://opencode.ai); subscribe to OpenCode Go to keep going: https://opencode.ai/go?utm_source=gateway&utm_medium=refusal&utm_campaign=free-limit\"}}"}, "retryAfterMs": 3764000, "status": 429, "type": "provider.free-limit"}
~~~~

{"agent": "build", "content": [], "error": {"message": "Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.", "response": {"body": "{\"type\":\"error\",\"error\":{\"type\":\"FreeUsageLimitError\",\"message\":\"Free usage limit reached. Free models work in OpenCode (https://opencode.ai); subscribe to OpenCode Go to keep going: https://opencode.ai/go?utm_source=gateway&utm_medium=refusal&utm_campaign=free-limit\"}}"}, "retryAfterMs": 3764000, "status": 429, "type": "provider.free-limit"}, "finish": "error", "model": {"id": "deepseek-v4.1-flash-free", "providerID": "opencode", "variant": "max"}, "time": {"completed": 1798808759063, "created": 1798808758987}}


## 147. IDLE (seq 1789, 2027-01-01T13:05:59Z)

_outcome=failed_

**Error:**

~~~~
{"message": "Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.", "response": {"body": "{\"type\":\"error\",\"error\":{\"type\":\"FreeUsageLimitError\",\"message\":\"Free usage limit reached. Free models work in OpenCode (https://opencode.ai); subscribe to OpenCode Go to keep going: https://opencode.ai/go?utm_source=gateway&utm_medium=refusal&utm_campaign=free-limit\"}}"}, "retryAfterMs": 3764000, "status": 429, "type": "provider.free-limit"}
~~~~

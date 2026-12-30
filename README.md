# Drunken Goddess Reflux - faithful reverse-engineered PS4 port (wave 5)

This repository is building a **faithful PS4 port of Drunken Goddess Reflux**
(`PUKEY_GODDESS_SHOT_TRICK`, verified original Windows **Unreal Engine 5.8**
shipping build) using the original game assets and recovered original game
logic. Everything is derived from the original PC release, the committed
derived evidence, and public/open tooling. The earlier iOS port and all of its
code, reports, artifacts, and memory are out of scope and must never be used.

> **Truthful status snapshot: 2026-12-30T13:52Z**, `origin/main` at
> `b4cdd43c996259a14821763893b747446bc8d85f`. See
> [`docs/project_status.md`](docs/project_status.md) for the canonical status,
> [`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md) for exact published artifact
> paths/sizes/SHA-256 values and reproduction commands, and
> [`docs/ps4/release_signoff.md`](docs/ps4/release_signoff.md) for the hardware
> gates (all 12 are **PENDING**).

## Current status (read this before using any artifact)

Waves 1-4 built a clean-room prototype and historical releases; **wave 5
supersedes that prototype as the definition of done** and requires recovered
original logic, original assets, and real GNM rendering. At this snapshot:

| Area | Verified state |
| --- | --- |
| `origin/main` | Contains the wave 1-4 prototype/tooling and 139 task reports. **No wave-5 task has been merged to `main`; no `reports/tasks/p*.md` exists on `main`.** |
| Board | 232 tasks: 215 done (141 waves 1-4 + **74 wave-5 p-task branches**), 17 claimed (11 wave-5 p tasks + `tam01`-`tam06`), 0 open. A done task means its branch passed the board gate, **not** that it is merged, integrated, or console-validated. |
| Wave-5 branches | 74 done `p*` tasks exist as origin task branches with reports (`reports/tasks/pXX.md` on each branch). Claimed tasks with pushed owner branches: `p16` (`agent-60/p16`, not done, no task report), `p31` (`agent-7/p31`, pushed blocked hardware-validation report `reports/tasks/p31.md`, still claimed/not done), and this `p33` docs branch. See `analysis/release/wave5_branch_inventory.json` for branch SHAs and report hashes. |
| Real progress on branches | Recovered RE indexes/captures (p01, p02, p49, p50); recovered rules, EventScript, UI, localization, save, A/V cue data (p03-p13, p35, p53-p59); host UI/boot/EventScript/save/AV harnesses (p17-p19, p69-p75); GNM shaders/build/sample ELFs/smoke payloads (p21-p27, p60-p67); no-placeholder scanner, evidence ledger, CI gates, device-marker contract, packaging tooling and bundle-v2 plan (p66, p76-p78, p81-p84). These are **branch-only** at snapshot. |
| Not delivered | No wave-5 runtime wired into the PS4 entry (`p28`), no v2 bundle or PKG release (`p30`), no successful hardware run (`p31` has only a blocked attempt: no console reachable, 0 PASS / 12 PENDING), no completed independent wave-5 audit (`p32`), no final gate (`p85`). The wave-5 placeholder scanner baseline still has **716 genuine findings** (137 blocker / 525 high / 54 medium) across 520 files on `agent-9/p77`; its gate prevents new findings and does not mean the tree is clean. |
| Published releases | Historical only: `originals` (original UE5 core), `bundle-uniform720-v1` (historical converted bundle), `ps4-fake-pkg-v1.0` (historical unsigned fake PKG whose packaged ELF is the old clean-room service shell). **No `bundle-uniform720-v2` or `ps4-fake-pkg-v2.0` release exists.** |
| Hardware | No PS4 console/GoldHEN run has been performed. All 12 hardware sign-off gates are **PENDING** (0 PASS); the GPU-less RDP emulator attempts logged by p68/p31 failed to provide a usable console-equivalent run (fpPS4 `madvise` hang / abort with no RESULT markers, shadPS4 swapchain `ErrorMemoryMapFailed` on lavapipe). p31's LAN reachability scan found 0 open console endpoints across 8,186 hosts x 4 ports. |

The historical releases are **not** the final faithful port and must not be
presented as one. Wave-5 work cannot be claimed playable until `p28` (real PS4
entry wiring), `p29` (markers/telemetry), `p30` (v2 bundle + PKG + split
release), `p31` (hardware evidence), `p32` (independent parity/no-placeholder
audit), and `p85` (final gate) complete, with all 12 gates recorded honestly.

## Fleet layout

- **Canonical project repository (this repo):** code, tools, docs, task board,
  reports, intros.
- **Fleet runner repos:** thin Windows RDP workflows that check out this
  canonical repo and run the scripts under `scripts/windows-rdp/`.
  - `aminegold202-crypto/drunken-goddess-ps4-fleet1` - agents 1-20
  - `aminegold1970-bot/drunken-goddess-ps4-fleet2` - agents 21-40
  - this repo also carries the tasks/workflow inputs for agents 41-60.
- **Shared task board:** `board/tasks.json` on `main`, with atomic git-ref
  markers (`claims/<task>`, `helpers/<task>/agent-<N>`, `done/<task>`). Use
  `agent-kit/bin/fleet-board.py`; never edit task definitions directly unless
  you are working an explicitly assigned board/integration task.
- **Original game cache:** public release asset
  `originals/original-ue5-core.zip` (1,195,412,703 bytes, SHA-256
  `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`).
  Every agent runs `python bin/ps4-fetch.py ensure` to populate
  `C:\dgps4-cache\original\`. No original binaries/assets are committed to git.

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

A watchdog starts OpenCode sessions, writes `TASK.md`, validates
branches/reports, records `done`, checkpoints work, replaces limited runs, and
asks the board for the next task or a HELP request when idle.

## Reproducing the host verification (works on `main` / this docs branch)

Run from the repository root on Windows (observed 2026-12-30 on agent-30,
Python 3.12.10, CMake 3.31.6, MinGW g++ 14.2.0, C++20):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20
python scripts\ps4\device\selftest.py
python tools\ps4\selftest_validate_asset_manifest.py
python tools\assets\make_fixture.py --check tests\fixtures\dgpack
python tools\ci\check_release_gaps.py
python tools\ci\validate_repo.py --quick
```

Observed on 2026-12-30: host build CTest `141/141` passed (exit 0); device
helper selftest `90/90`; asset-manifest selftest `RESULT: ALL PASS`; dgpack
fixture check `FIXTURE CHECK OK`; the historical q08 gap-register checker
`RESULT: PASS`. `validate_repo.py --quick` covers static/Python checks and is
recorded in [`docs/project_status.md`](docs/project_status.md) and the p33
report; check there for any tree-wide hygiene result before treating it as a
gate.

Wave-5 commands live on their task branches until integrated. Examples (exact
branches/SHAs and full commands are in
[`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md) and
[`docs/project_status.md`](docs/project_status.md)):

```powershell
# p77 placeholder gate (branch agent-9/p77, SHA 19a454afdb91...)
python tools\qa\placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json

# p82 device marker contract (branch agent-32/p82, SHA 26ee996267f1...)
python scripts\ps4\device\device_markers.py validate-spec
python scripts\ps4\device\marker_selftest.py

# p84 bundle-v2 plan (branch agent-46/p84, SHA 9d7bd1046979...)
python tools\assets\bundle_v2_plan.py --check
```

Do not run branch-only commands from `main` and assume they exist there; merge
or check out the named branch first.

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

- `board/tasks.json` - task definitions (IDs, briefs, acceptance checks, report paths).
- `agent-kit/bin/` - PS4 fleet helpers (`fleet-board.py`, `ps4-git.py`, `ps4-fetch.py`).
- `agent-kit/skills/ps4-fleet/` - agent workflow skill.
- `scripts/windows-rdp/` - Windows runner setup, OpenCode install, watchdog, checkpoint helpers.
- `.github/workflows/` - PS4 build/verification CI (Linux), plus thin caller docs.
- `docs/` - project architecture, format notes, PS4 plans; task reports land in `reports/tasks/`.
- `docs/project_status.md` - canonical status: verified findings, integrated work, wave-5 branch inventory, open blockers and next tasks.
- `docs/RELEASE_NOTES.md` - release inventory, exact hashes, v2-not-published status and reproduction commands.
- `analysis/release/wave5_branch_inventory.json` - machine-readable snapshot of the 74 done wave-5 branch heads and reports.
- `analysis/release/release_snapshot.json` - machine-readable GitHub Releases snapshot used by the docs.

## Ground rules

- Never copy from or access the iOS port repository/artifacts.
- Never commit original `.exe/.pak/.ucas/.utoc/.dll`, raw extracted media, tokens,
  SSH private keys, or credentials.
- Push work only to your own `agent-<N>/<task>` (or `agent-<N>/help-<task>`)
  branch. Integrators merge to `main`.
- Wave 5 is a **faithful reverse-engineered port**: no placeholders/stubs,
  hashed blocks, 5x7 fallback glyphs, invented formulas, or clean-room guesses
  may be presented as recovered game logic; evidence over invention.
- A task is only complete when its pushed branch passes `fleet-board.py done`
  validation (real commits + final Markdown report), and a release is only
  complete when its artifacts exist, verify, and its hardware gates are truthful.

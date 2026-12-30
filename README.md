# Drunken Goddess Reflux - faithful reverse-engineered PS4 port (wave 5)

This repository is building a **faithful PS4 port of Drunken Goddess Reflux**
(`PUKEY_GODDESS_SHOT_TRICK`, verified original Windows **Unreal Engine 5.8**
shipping build) using the original game assets and recovered original game
logic. Everything is derived from the original PC release, the committed
derived evidence, and public/open tooling. The earlier mobile port and all of
its code, reports, artifacts, and memory are out of scope and must never be
used. The separate Taming workstream (`tam01`-`tam11`) is a sanctioned Unity
recompile tracked on the same board outside the Drunken Goddess release gate.

> **Truthful status snapshot: 2026-12-30T17:15Z**, `origin/main` at
> `1297c60f10b3fec65565cb0f0a762b38254ef6d9`. See
> [`docs/project_status.md`](docs/project_status.md) for the canonical status,
> [`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md) for published artifact
> paths/sizes/SHA-256 values and reproduction commands,
> [`docs/ps4/release_signoff.md`](docs/ps4/release_signoff.md) for the hardware
> gates (all 12 are **PENDING**), and
> [`docs/ps4/real_port_plan.md`](docs/ps4/real_port_plan.md) for the wave-5
> definition of done.

## Current status (read this before using any artifact)

Waves 1-4 built a clean-room prototype and historical releases; **wave 5
supersedes that prototype as the definition of done** and requires recovered
original logic, original assets, and real GNM rendering. At the p94
reconciliation snapshot:

| Area | Verified state |
| --- | --- |
| `origin/main` | Contains the wave 1-4 prototype/tooling and **139 task reports**. **No wave-5 task branch is merged to `main`; no `reports/tasks/p*.md` exists on `main`.** This p94 branch carries reconciled docs, frozen p85 evidence and audit tooling only (no wave-5 runtime code). |
| Board | **247 tasks: 229 done, 18 claimed, 0 open** (141 wave 1-4 + 82 wave-5 `p*` + 6 `tam*` done; 13 wave-5 `p*` + 5 `tam*` claimed). A done task means its branch passed the board gate, **not** that it is merged, integrated, or console-validated. |
| Wave-5 `p*` tasks | 82 done as origin task branches with reports (`p01`-`p85` except `p16`, `p20`, `p28`). 13 claimed: `p16`, `p20`, `p28` and the p28 split follow-ups `p86`-`p95` (`p94` is this docs/evidence audit; `p95` is the final release-gate rerun). |
| Final gate `p85` | **Delivered on branch `agent-2/p85` @ `f32138b4f01e1ce838db38ff289ba395c95d1103`, verdict BLOCKED (exit 2, NOT release-ready)**: candidate tree `df88f5dd0d5d06f03e421d0278679261cf76d727`, 14 components (8 PASS / 5 BLOCKED / 1 FAIL), **15 explicit blockers**, **12/12 console gates PENDING** (0 PASS / 0 FAIL), `evidence_integrity PASS`. Full verdict: [`analysis/release_gate/final_verdict.json`](analysis/release_gate/final_verdict.json); independent audit: [`analysis/release_gate/p94_p85_blocker_audit.json`](analysis/release_gate/p94_p85_blocker_audit.json). |
| Published releases | Six GitHub releases exist: `originals`, historical `bundle-uniform720-v1` and `ps4-fake-pkg-v1.0`, internal `agent-state`, and the new wave-5 prereleases **`ps4-fake-pkg-v2.0`** (7 assets, 2,574,936,406 B) and **`bundle-uniform720-v2`** (102 assets, 2,564,463,802 B). Both v2.0 prereleases were independently re-downloaded and verified (109/109 live assets, 5,139,400,208 B). **v2.0 is not the final runtime:** the published PKG embeds the p21 ELF `796913c1...` with no p29 markers and no p28 runtime, so a **v2.1 repack is required** (`p93`). |
| No-placeholder gate | **FAIL.** p85 `check_wave5_no_placeholders.py --strict` on the candidate tree: 44 blockers + 41 warnings = **85 findings**, 10/10 rules triggered, 213 files scanned. Branch baseline `p77`: 716 genuine findings in 520 files. |
| Hardware | **0/12 gates PASS; 12/12 PENDING.** No PS4 console/GoldHEN run exists. `p31`'s done branch records a blocked attempt: 32,744 connect attempts, 0 open endpoints, 0 PASS / 12 PENDING / 0 FAIL. Emulator attempts are not hardware evidence. |

**Bottom line:** the wave-5 faithful port is **NOT release-ready**. `p85`
returned BLOCKED; 15 blockers remain OPEN (`OPEN_BLOCKED` at p85). The truthful
disposition is: v2.0 prereleases published and verified as artifacts, v2.1
repack pending, 85 strict no-placeholder findings open, 0 original goldens,
p28 runtime integration still in progress, and 12/12 hardware gates PENDING.
Never present v1/v2.0 artifacts as hardware-validated or final.

## What p94 reconciled

- Refreshed [`docs/project_status.md`](docs/project_status.md),
  [`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md),
  [`docs/ps4/release_signoff.md`](docs/ps4/release_signoff.md),
  [`docs/ps4/real_port_plan.md`](docs/ps4/real_port_plan.md) and
  [`docs/ps4/packaging.md`](docs/ps4/packaging.md) to the p85/p94 evidence.
- Kept [`docs/RELEASE_GAPS.md`](docs/RELEASE_GAPS.md) as the historical wave-4
  q08 register (delimited archive, 15 subsystems / 66 placeholder/unknown
  items / 12 PENDING gates) so `tools/ci/check_release_gaps.py` remains a valid
  provenance check; it is **not** a wave-5 audit.
- Preserved the frozen p85 candidate context under
  [`analysis/release_gate/p94_p85_snapshot/`](analysis/release_gate/p94_p85_snapshot/README.md)
  (p85 signoff, p30/p85 reports, device markers source, wave-5 gap register)
  and copied the p85 evidence bundle byte-for-byte to its canonical
  `analysis/release_gate/final/` paths.
- Extended `tools/ps4/release_gate/audit_p85_blockers_agent25.py` with
  `--signoff-snapshot` / `--p85-snapshot-root` so the frozen p85 audit
  reproduces on the reconciled tree, and extended `tools/ci/audit_repo.py`
  with Taming workstream schema/scope support (no `board/tasks.json` edit).

## Reporting and task board

- **Canonical project repository (this repo):** code, tools, docs, task board,
  reports.
- **Shared task board:** `board/tasks.json` on `main`, with atomic git-ref
  markers (`claims/<task>`, `helpers/<task>/agent-<N>`, `done/<task>`). Use
  `python bin/fleet-board.py`; never edit task definitions directly unless on
  an explicitly assigned integration task.
- **Original game cache:** public release asset
  `originals/original-ue5-core.zip` (1,195,412,703 bytes, SHA-256
  `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`). Run
  `python bin/ps4-fetch.py ensure` to populate `C:\dgps4-cache\original\`. No
  original binaries/assets are committed to git.

## Reproduce the verification

Run from the repository root on Windows (Python 3.12.10 observed; use
`python -X utf8`):

```powershell
# Documentation / register consistency (historical q08 register, 6/6 checks)
python -X utf8 tools\ci\check_release_gaps.py

# Agent-8 archive-aware doc claim audit (stale claims, hashes, links)
python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --out analysis\release_gate\p94_doc_audit_agent8.json

# Agent-25 p85 15-blocker audit reproduced on the reconciled tree
python -X utf8 tools\ps4\release_gate\audit_p85_blockers_agent25.py `
  --p85-snapshot-root analysis/release_gate/p94_p85_snapshot --require-p85-tree --quiet

# Repository hygiene (Taming schema/scope support included)
python -X utf8 tools\ci\audit_repo.py --skip-history --json
python -X utf8 tools\ci\validate_repo.py --quick
```

Observed results are recorded in
[`docs/project_status.md`](docs/project_status.md) section 6 and
`reports/tasks/p94.md` (on the `agent-35/p94` branch). Historical host
verification (wave 1-4 modules on `main`, p33): host build CTest 141/141;
`scripts\ps4\device\selftest.py` 90/90; `tools\ps4\selftest_validate_asset_manifest.py`
ALL PASS; `tools\assets\make_fixture.py --check tests\fixtures\dgpack` OK. The
p85 candidate tree reported clean host Release build + CTest **144/144** and
device selftest 116/116 in its evidence bundle (not rerun by p94).

## Layout

- `board/tasks.json` - task definitions (IDs, briefs, acceptance checks, report paths).
- `agent-kit/bin/` - PS4 fleet helpers (`fleet-board.py`, `ps4-git.py`, `ps4-fetch.py`).
- `scripts/windows-rdp/` - Windows runner setup, OpenCode install, watchdog, checkpoints.
- `.github/workflows/` - PS4 build/verification CI (Linux).
- `docs/` - architecture, format notes, PS4 plans, canonical status and release docs.
- `docs/project_status.md` - canonical status: verified findings, board/branch state, releases, blockers, verification.
- `docs/RELEASE_NOTES.md` - published v1/v2.0 releases, exact hashes, verification evidence, v2.1 repack handoff.
- `docs/ps4/release_signoff.md` - 12 hardware sign-off gates (all PENDING) and prerequisite status.
- `analysis/release_gate/` - p85 verdict + evidence bundle, frozen p85 snapshot, p94 blocker audit and doc audit.
- `reports/tasks/` - task reports (wave 1-4 on `main`; wave-5 `p*` reports live on their task branches unless merged/copied as evidence).

## Ground rules

- Never copy from or access the forbidden prior mobile-port repository/artifacts.
- Never commit original `.exe/.pak/.ucas/.utoc/.dll`, raw extracted media, tokens,
  SSH private keys, or credentials.
- Push work only to your own `agent-<N>/<task>` (or `agent-<N>/help-<task>`)
  branch. Integrators merge to `main`.
- Wave 5 is a **faithful reverse-engineered port**: no placeholders/stubs,
  hashed blocks, 5x7 fallback glyphs, invented formulas, or clean-room guesses
  may be presented as recovered game logic; evidence over invention.
- A task is only complete when its pushed branch passes `fleet-board.py` done
  validation; a release is only complete when its artifacts exist, verify, and
  its hardware gates are truthful.

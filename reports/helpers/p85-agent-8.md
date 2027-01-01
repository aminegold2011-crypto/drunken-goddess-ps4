# p85 helper (agent-8) — S5b documentation / claim audit

## Summary

Performed the owner-assigned **S5b docs/claims audit** slice for the wave-5 final release gate (`p85`) on `origin/main` @ `1a767a9f540716248a88ca96141c12643216caa7` (`agent-8/help-p85`, based on `main`; no shared files edited).

Deliverable: a deterministic, stdlib-only audit tool + machine-readable evidence JSON that scans the release-gate docs for stale/overclaim/contradicted claims, re-hashes every cited SHA-256 against the actual tree, re-verifies the 15 `release_gaps` artifact fingerprints and the 12-gate signoff/register truthfulness, checks every relative Markdown link, and records the wave-5 integration state.

**Truthful verdict on the audited tree: `BLOCKED_NOT_RELEASE_READY`.**

- `main` @ `1a767a9` is still wave-4 state: **0** `reports/tasks/p*.md` wave-5 reports, no `docs/ps4/runtime_entry_v2.md`, no `RELEASE_NOTES.md`, no merged real runtime/bundle-v2/PKG-v2 artifacts; wave-5 work lives on unmerged task branches. No final signoff can be substantiated from `main` until integration lands.
- **19 stale/contradicted doc claims** (8 high, 11 medium) found across the 7 audited docs + register (listed below).
- **Hashes:** 47 64-hex SHA-256 occurrences in the 7 docs: 17 match repo files (15 register artifacts + 2 repeated x10/x11 current hashes in section 6.2), 28 are external toolchain/sample/build pins not in repo, 2 are drift-note historical hashes, **0 unresolved**. `docs/RELEASE_GAPS.md` section 6.1 table and `analysis/release_gaps.json` `artifacts[]`: **15/15** bytes+SHA-256 match the tree.
- **Links:** 393 relative Markdown links checked across the 7 docs, **0 missing**.
- **Signoff truth:** `docs/ps4/release_signoff.md` has 12 gate rows, **12/12 PENDING, 0 PASS**, consistent with `analysis/release_gaps.json` (`hardware_signoff_gates_total=12`, `pass=0`, `pending=12`). `docs/ps4/device_testing.md` section 2.4 has 10 subsystem rows, all on-console statuses PENDING (0 non-PENDING). No gate is claimed PASS without console evidence.
- **Gap register:** 7/7 internal consistency checks pass (15 subsystems, status split 4 `implemented+pending hardware` / 11 `partial` / 0 `implemented+host-tested` / 0 `missing`, 66 placeholder/unknown items matching by-kind counts, 12 pending gates, base commit `c8edad6` exists in repo and is **13 commits behind** `1a767a9`). It is the q08 clean-room audit, not a wave-5 reconciliation; 66 open placeholder/unknown items remain on the audited tree.

## Findings — stale / contradicted claims (19 hits; 8 high, 11 medium)

| Severity | Rule | Location | Finding / required correction |
| --- | --- | --- | --- |
| high | `README-CLEANROOM` | `README.md:3` | Still describes a "Clean-room PS4 port"; wave 5 supersedes clean-room (`real_port_plan.md:4`). Rewrite as reverse-engineered wave-5 port and link the plan + final status (p33). |
| medium | `README-NO-WAVE5-LINK` | `README.md:1` | README never mentions wave 5 or `docs/ps4/real_port_plan.md`. Add wave-5 plan/status/release-evidence links (p33). |
| high | `STATUS-SNAPSHOT` | `docs/project_status.md:3` | Status snapshot pinned to `origin/main` @ `5409753`, 279 commits behind `1a767a9` (13 since `c8edad6` for the register); refresh to the audited wave-5 release tree (p33). |
| high | `STATUS-REPORT-COUNT` (+ dynamic) | `docs/project_status.md:28` | Claims "28 task reports" at `5409753`; live tree has **138** `reports/tasks/*.md`. Update the merged-work table/count. |
| medium | `STATUS-ASSETS-NOT-BUILT-1` | `docs/project_status.md:108` | "No full converted game-asset `.dgpack` bundle exists yet" is contradicted by committed `analysis/bundle/manifest.json` (2,633 entries) + `reports/tasks/x12.md`. Replace with current bundle/PKG v2 status. |
| medium | `STATUS-ASSETS-NOT-BUILT-2` | `docs/project_status.md:172` | "Actual converted assets are not yet built" contradicts the committed reference bundle; rewrite open-blocker list to wave-5 open items / hardware-PENDING gates only. |
| medium | `STATUS-BOARD-NEXT-STALE` | `docs/project_status.md:185` | "Board next work (snapshot 2026-12-29T10:48Z)" with 89 tasks and 20 listed ids (`c01,c03,g01,g05,g06,i01,i02,q01,q02,r01,r03,r04,r05,r06,r07,r09,s02,s05,s06,s07`); all **20/20** are now in `origin/done/*`. Replace the stale section. |
| medium | `SIGNOFF-CLEANROOM` | `docs/ps4/release_signoff.md:4` | Header still says "fresh clean-room PS4 port". Change to the wave-5 real port; keep statuses truthful. |
| medium | `SIGNOFF-DATED-Q06` | `docs/ps4/release_signoff.md:12` | Status block/change log only reference q06 (2026-12-29); add wave-5 p29/p31/p85 reconciliation entry confirming 12/12 remain PENDING with no console and naming the blocker. |
| medium | `PLAN-P84-ONLY` | `docs/ps4/real_port_plan.md:204` | Says "Board wave 5 now spans `p01`-`p84`"; `board/tasks.json` now has **85** p tasks (`p01`-`p85`, p85 present). Update scope and add the p85 final release gate row. |
| high | `GAPS-CLEANROOM-AUDIT` | `docs/RELEASE_GAPS.md:9` | Register still presents the q08 clean-room audit as current; wave-5 requires 0 open placeholders for ported paths or hardware-PENDING-only remainder. Re-audit against wave-5 branches (p32) and state counts per subsystem honestly. |
| high | `GAPS-BASE-COMMIT` | `docs/RELEASE_GAPS.md:3` | Base tree `c8edad6` is behind the audited HEAD; rebase `docs/RELEASE_GAPS.md` + `analysis/release_gaps.json` snapshot to the final release-gate tree. |
| medium | `PKG-CLEANROOM-PORT` | `docs/ps4/packaging.md:4` | Frames the pipeline "for our clean-room port"; update to wave-5 real runtime ELF + real asset bundle + full-mode fake PKG v2 (keep v1 hashes as history only). |
| medium | `PKG-CLEANROOM-ICON` ×2 | `docs/ps4/packaging.md:276`, `:480` | Clean-room/procedural icon guidance and "Final clean-room art is an open supply item"; state whether PKG v2 ships a real 512x512 24-bit RGB icon0 derived from original art or record it explicitly as a documented PENDING gap (never claim final branding if procedural). |
| medium | `DEV-CLEANROOM-RUNTIME` | `docs/ps4/device_testing.md:82` | Build description says "builds the clean-room runtime with OpenOrbis"; update to wave-5 real runtime ELF / GNM build. |
| high | `DEV-SKELETON-DRIFT` ×2 | `docs/ps4/device_testing.md:100`, `:152` | Still says the runtime "currently runs the runtime skeleton (`src/main.cpp`)" and "`drunken_goddess` emits 3 milestones", contradicting register item `TELE-04` (s12 PS4 ELF via `src/ps4_app/runtime_facade.cpp` emits all six milestones and initializes audio/input). Reconcile sections 2.2/2.4/5.1 with `docs/ps4/runtime_entry.md` / wave-5 `runtime_entry_v2.md`. |

Full excerpts/corrections and the per-hit JSON records are in `analysis/release_gate/doc_audit_agent8.json` under `stale_claims.hits`.

## Findings — wave-5 state snapshot (evidence for the final gate)

- Board (`board/tasks.json`): **232** tasks total = 141 pre-wave-5 + **85** p tasks (`p01`-`p85`, `p85` present) + **6** `tam01`-`tam06`.
- Local `origin/done/*` remote-tracking refs (fetched 2026-12-30T13:33Z by `ps4-git.py`): **216** done refs; p tasks done **74/85**, missing `['p16','p20','p28','p29','p30','p31','p32','p33','p34','p36','p85']`; `tam01`-`tam06` not done. (Refs are a local snapshot; the audit script does no network access.)
- Tracked wave-5 expected paths on `1a767a9`: `reports/tasks/p28.md` … `p34.md`, `p85.md`, `docs/ps4/runtime_entry_v2.md`, `RELEASE_NOTES.md` all **absent** (0 p reports tracked).
- `docs/RELEASE_GAPS.md` section 6.1 artifacts re-hashed from disk: 15/15 match bytes + SHA-256 (e.g. `analysis/bundle/manifest.json` 1,111,625 B `2e4720f6…`, `analysis/bundle/bundle_lock.json` 21,241 B `21a572d8…`, `analysis/event_command_handlers.json` 159,818 B `f34dd558…`).
- External 64-hex hashes (28 occurrences) are OpenOrbis toolchain/sample, GoldHEN/PPPwn and historical v1 build outputs documented in `docs/ps4/packaging.md` / `docs/project_status.md:137`; they cannot be verified without the third-party cache and are classified as external, not silently treated as repo hashes. Two drift-note historical hashes (`7feb5f94…`, `b1655f48…`) in `docs/RELEASE_GAPS.md:562-563` are the known x10/x11 lock drift, not tree files.

## Changes

New files only (owner plan: no edits to shared docs/scripts; proposed doc corrections above are for p33/p32/p29/p30 owners to apply):

- `tools/ps4/release_gate/doc_claim_audit_agent8.py` — 39,744 B, sha256 `8987a50162bfcdd2b364b037a8a873c57bcf4c73871f4c4534f9d1a3698c9d52` (stdlib-only deterministic audit tool; CLI `--repo-root`, `--out`, `--strict`, `--quiet`).
- `analysis/release_gate/doc_audit_agent8.json` — 41,007 B, sha256 `6b9bb21d4309c6de820be5ced80aaab71cfb58e3b4caabc8c07a0d333ffbd4e4` (machine-readable evidence; schema `dgps4.p85.doc-audit.agent8/1`; audited docs hashes, 19 stale hits, hash audit, artifact verification, link audit, signoff table, device-testing table, register consistency, tree/board snapshot).
- `reports/helpers/p85-agent-8.md` — this report.

No original game binaries/media, tokens, or iOS-port artifacts touched. No shared file modified.

## Verification

All commands run in `C:\dgps4-a8\repo` on branch `agent-8/help-p85` @ `1a767a9` + new files:

```text
python tools\ps4\release_gate\doc_claim_audit_agent8.py --out analysis\release_gate\doc_audit_agent8.json
DOC CLAIM AUDIT (agent-8, p85 S5b) tree=1a767a9 docs=7
verdict=BLOCKED_NOT_RELEASE_READY release_ready=False
stale_claims=19 by_severity={'high': 8, 'medium': 11, 'low': 0}
doc_64hex occ=47 matched_repo=17 unresolved=0
register_artifacts_match=15/15 release_gaps_md_table_match=15/15
links checked=393 missing=0
signoff rows=12 statuses={'PENDING': 12} device_testing_rows=10 non_pending=0
gap_register_checks=True base_commit_distance=13
p_task_reports_on_tree=0 p_done_refs=74/85 missing=['p16','p20','p28','p29','p30','p31','p32','p33','p34','p36','p85']
checks: all_audited_docs_present=PASS no_unresolved_64hex_hashes=PASS register_artifacts_all_match=PASS all_markdown_links_resolve=PASS signoff_12_gates_all_pending_consistent=PASS device_testing_on_console_all_pending=PASS gap_register_internally_consistent=PASS wave5_deliverables_merged_on_tree=FAIL
```

- Determinism: rerunning with the same `--out` and with a temp `--out` both reproduce byte-identical JSON `sha256 6b9bb21d4309c6de820be5ced80aaab71cfb58e3b4caabc8c07a0d333ffbd4e4` (41,007 B) — cross-path determinism `True`.
- Negative/exit behavior: `--strict` on this tree exits **2** (not release-ready) as designed; `python -m py_compile tools\ps4\release_gate\doc_claim_audit_agent8.py` exits **0**.
- Independent existing check: `python tools\ci\check_release_gaps.py --root .` → `Summary: 6 passed, 0 failed (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8, docs_links_checked=296, report_bytes=12889)` / `RESULT: PASS`.
- No failures of the audit tool itself; the only FAIL check is the truthful `wave5_deliverables_merged_on_tree=FAIL` on `main`.

## Handoff / Next steps

1. **p33 (agent-30) docs owner:** apply the 19 corrections above (README wave-5 definition + links; project_status refresh with 138 reports/current bundle/PKG state and removal of the stale board snapshot; release_signoff wave-5 wording + p29/p31/p85 status entry confirming 12/12 PENDING; real_port_plan `p01`-`p85` scope + p85 row; RELEASE_GAPS wave-5 re-audit; packaging.md wave-5 pipeline + icon0 truth; device_testing.md six-milestone runtime reconciliation; create `RELEASE_NOTES.md`). Do not mark any hardware gate PASS.
2. **p32 (agent-51) audit owner:** reconcile `docs/RELEASE_GAPS.md` + `analysis/release_gaps.json` against wave-5 branches (66 open items on `1a767a9` must become resolved or hardware-PENDING-only with file:line evidence), then update the register base commit off `c8edad6`.
3. **p28/p29/p30 owners:** once real runtime ELF, device-marker wiring, bundle v2/PKG v2 and wave-5 reports merge, rerun:
   `python tools\ps4\release_gate\doc_claim_audit_agent8.py --out analysis\release_gate\doc_audit_agent8.json`
   Expected improvements on the merged tree: `wave5_deliverables_merged_on_tree=PASS`, high-severity stale hits drop to 0 after p33/p32 updates; 12/12 hardware gates remain PENDING until real console evidence exists.
4. **Owner agent-2 / S5b partner agent-3:** this JSON (`doc_audit_agent8.json`) is additive to any `analysis/release_gate/doc_audit.json` from agent-3; no shared files or agent-3 paths were touched. Re-run the tool on the final integrated tree for the gate record and keep `--strict` as a documentation-consistency gate.

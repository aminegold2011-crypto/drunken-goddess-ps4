# p95 helper (agent-35) — stale doc-claim refresh + p94 docs/claims re-audit + p85 15-blocker closure

## Summary

Helper subtask on `p95` (final release-gate rerun & truthful signoff refresh), assigned the **p94 docs/claims audit + stale medium doc-claim refresh** slice: refresh stale wave-1-4 doc wording so the p29 stale-doc contract passes, refresh the agent-11 release-gap baseline pins, and independently re-derive the 15 p85 release-gate blockers + truthfulness on the current candidate tree.

Audited tree: branch `agent-35/help-p95` @ `da78dc62091e3d1f784ea603f3b94a93ac6b38ed` (clean working tree), which is candidate `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (`2026-12-30 19:30:02Z`) merged with the preserved prior helper branch (`4a559f89` → merge `3be4ce26`) plus commit `da78dc62` (stale-doc fixes, agent-11 baseline refresh, audit tool anchor update to final p93/p92 ELF). `origin/agent-2/p95` was still `a900566a` at last fetch (`2027-01-01T00:0xZ`); owner agent-2 announced merging p87 `385fbe40` into a new p95 head and agent-50's p93 single-file v2.1 build was still running on agent-30 (`final_a50_*`) with no PKG posted.

**Verdict on `da78dc62` (= candidate `a900566a` + doc fixes): `BLOCKED` (gate exit 2, `release_ready_claim_allowed=false`), 0 truth violations, 0 forbidden doc claims, 0 stale high/medium doc claims, 12/12 console gates PENDING, 6/15 p85 blockers CLOSED, 7 PARTIAL, 2 OPEN.** `RELEASE_READY` must not be claimed: no final single-file v2.1 PKG exists/published, the 12 console gates have no PS4 hardware evidence, the committed gate evidence bundle is still frozen at p85 `df88f5dd` (15 blockers, stale `no_placeholder=FAIL` 85 findings vs live strict PASS 0), and the user-reported interim `6c411665` PS4 crash fix is built but not yet verified in a delivered final PKG on console.

## Findings

### Audited tree facts (`da78dc62`, clean tree; candidate `a900566a`)

| Item | Observed |
| --- | --- |
| Candidate `origin/agent-2/p95` | `a900566a502579624460917ada274978ec62195b`, 2026-12-30 19:30:02 +0000 |
| Helper merge / audited commit | `3be4ce263af94dd2eb6037b3315686cd39aaa6d6` / `da78dc62091e3d1f784ea603f3b94a93ac6b38ed` |
| `analysis/release_gate/final_verdict.json` | sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, generated `2026-12-30T15:41:38Z`, verdict tree `df88f5dd0d5d06f03e421d0278679261cf76d727` |
| Committed verdict | `BLOCKED` exit 2, 15 blockers; components `8 PASS / 5 BLOCKED / 1 FAIL`; console gates `0 PASS / 12 PENDING`; `fresh_for_tree=false` (verdict on `df88f5dd`, not `da78dc62`) |
| Fresh `release_gate.py --root . --evidence-dir analysis/release_gate/final` on `da78dc62` | exit 2, `BLOCKED`, 15 blockers, 12 `console_pending`, 0 advisories; components: PASS `evidence_integrity, host_build_tests, device_evaluator_machinery, signoff_truth, release_pipeline, p29_device_markers, p31_hardware_attempt, p34_performance`; BLOCKED `release_artifacts, parity_original, p28_runtime, p30_release, docs_claims`; FAIL `no_placeholder`. Blocker text is still the frozen p85 evidence (e.g. `no_placeholder` 44 blocker + 41 warning = 85 findings while the live strict scan is 0), so the evidence bundle needs an owner refresh on the final candidate. |
| `release_truth_gate.py --root . --json` | exit 3, `pending`: 12 documented PENDING, 0 verified PASS, `truth_error_count=0`, `static_marker_all_full=true`, `static_marker_all_covered=true` |
| `check_wave5_no_placeholders.py --root . --strict` | exit 0, **PASS**: 290 files scanned, 0 blockers / 0 warnings / 0 findings, rules triggered 0/10 |
| `doc_claim_audit_agent8.py --repo-root .` | exit 0, `BLOCKED_NOT_RELEASE_READY`: stale claims **0** (high/medium/low 0; 2 archived hits ignored), 405 markdown links checked / 0 missing, 64-hex unresolved 0 / matched repo 27, signoff rows 12 `{PENDING: 12}`, gap register `all_checks_pass=true`, p-task reports on tree 51. Blockers reported: `WAVE5_NOT_ON_TREE` (`wave5_deliverables_merged_on_tree=false` because root `RELEASE_NOTES.md` is absent on the tree; `docs/RELEASE_NOTES.md` exists), `OPEN_GAPS_ON_MAIN` (66 placeholder/unknown items in `analysis/release_gaps.json`), `HARDWARE_PENDING` (12/12 PENDING). |
| `p95_docs_claims_audit_agent35.py --repo-root . --p94-ref origin/agent-35/p94` | exit 0, `tree=da78dc62 dirty=False gate=BLOCKED exit=2 fresh=False overall=BLOCKED release_ready_claim_allowed=False blockers_closed=6/15 partial=7 open=2 forbidden_doc_claims=0 stale_docs=0 signoff_rows=12 {'PENDING': 12} p94_docs_matched=5/8 placeholder_blockers=0 truth_passes=0 truth_violations=0` |
| `verify_p29.py --repo . --ref HEAD` | exit 0, `OVERALL: PASS_WITH_PENDING` (`PASS 5 / FAIL 0 / PENDING 1 / SKIP 0 / BLOCKED 0`); `docs_stale_contract` resolved 15, p29 failures 0, shared-owner pending 1 (`STALE-16`) |
| `reconcile_release_gaps_agent11.py --root . --check` | exit 0, `OK`, snapshot `2026-12-30T14:53:49Z` |
| `verify_p30_release.py --reference-dir analysis/bundle_v2` | exit 0, `PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0` |
| `check_release_gaps.py --root .` | exit 0, `PASS`: 6 passed / 0 failed (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8, docs_links_checked=300, report_bytes=12889) |
| p94 docs match | 5/8 key docs byte-match `origin/agent-35/p94`: `README.md`, `docs/RELEASE_NOTES.md`, `docs/project_status.md`, `docs/ps4/real_port_plan.md`, `docs/RELEASE_GAPS.md`; differences are candidate-newer content, not stale docs: `docs/ps4/packaging.md` (+247 lines on candidate), `docs/ps4/device_testing.md` (15 lines newer p95 wording), `docs/ps4/release_signoff.md` (p94 row + this helper's 2026-12-31 row). Sign-off p94 reconciliation marker present. |

### Stale doc claims refreshed (baseline `3be4ce26` → `da78dc62`)

Baseline `verify_p29.py --repo .` on `3be4ce26` failed exit 1: `docs_stale_contract` `FAIL`, resolved 12, p29 failures **3** (`STALE-10 docs/ps4/release_signoff.md:71`, `STALE-11 docs/ps4/release_signoff.md:50`, `STALE-13 docs/ps4/runtime_constraints.md:10`), shared pending 1 (`STALE-16 scripts/ps4/device/device_run.py:58`, owners p29,p30,p31).

- **STALE-10** (`docs/ps4/release_signoff.md` row 1): now says the `--full-startup` profile is required for release sign-off and `skeleton` is bring-up only (no "as planned").
- **STALE-11** (`docs/ps4/release_signoff.md` startup-profile bullet): now states the PS4 ELF (`src/ps4_app/ps4_entry.cpp` + `RuntimeFacade`) emits all six built-in milestones, the host core CLI (`src/main.cpp`) emits its three host-path milestones around the recovered runtime session, `--full-startup` is required for release sign-off, `skeleton` is bring-up only, and console timing must still be measured within the `docs/architecture/telemetry.md` caps. Added a dated 2026-12-31 p95 helper reconciliation row; gate table remains 0 PASS / 12 PENDING / 0 FAIL.
- **STALE-13** (`docs/ps4/runtime_constraints.md` lines 10-12): target wording changed from "Clean-room PS4 port baseline" / "rules the clean-room C++ runtime must follow" to "Faithful reverse-engineered wave-5 PS4 port baseline" / "rules the wave-5 C++ runtime must follow".
- **STALE-16 left untouched (documented pending):** `DEFAULT_TITLE_ID = "DGOD00001"` at `scripts/ps4/device/device_run.py:58` is shared-owner (`p29,p30,p31`); `verify_p29` classifies it `PENDING` (not FAIL) and the real p30 artifact name `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` matches the ID. Did not edit p30-owned `device_run.py` or p29's verify list.

### Agent-11 wave-5 reconciliation refresh

Baseline `reconcile_release_gaps_agent11.py --root . --check` failed RC1 with 4 baseline drift errors (stale pins for edited docs and derived outputs). Updated `baseline_pins` in `analysis/release_gate/release_gaps_wave5_evidence_agent11.json` for:
- `docs/RELEASE_GAPS.md`: 83,018 B, sha256 `3f21ad71cdc9aeab7066ca55a8996585f7c61cbe4b96908cbc5a0efc8940527a`
- `docs/ps4/release_signoff.md`: 12,833 B, sha256 `63298d7da3da06f5a735654b531b740d9b2db0064a07cf7f58887088c3491d26`

Then ran `reconcile_release_gaps_agent11.py --root . --write`, regenerating deterministically:
- `analysis/release_gate/docs_claims_agent11.json` — 4,985 B, sha256 `bfdd954990a31a7219db57c1c716e80b062902b8724574067c405f1d3eaf80a7`
- `analysis/release_gate/release_gaps_wave5_agent11.json` — 128,851 B, sha256 `0004bd6ba156ebfd6253cc37bfafeb99fd0affe33f1732296db369c01c5477c7`
- `docs/ps4/release_gaps_wave5_reconciliation.md` — 48,125 B, sha256 `2501e223a8a5dcd38d15f9fbf1dfc6a854fe3c9d49acf469a0ea8334d204d617`

Dispositions unchanged: items resolved_on_branch 9, partially_addressed_on_branch 37, verified_documented_limitation 7, hardware_pending 6, still_open 7; blockers 6 partial / 1 hardware_pending / 1 still_open; verdict inputs `release_ready=false`, `docs_claims_status=BLOCKED`, expected `release_gate=BLOCKED/exit2`. No dispositions were upgraded.

### p85 15-blocker closure on `da78dc62` (evidence-derived, fail-closed)

| Blocker | Component | Status | Evidence observed |
| --- | --- | --- | --- |
| P85-B01 | release_artifacts | PARTIAL | 3 evidence files reference final p93/p92 ELF `be81fbd2...c6a8` + v2.1: `reports/evidence/p93/final_elf_build_info.json` (3,283 B `18d316b9...`), `reports/evidence/p93/release_metadata/build-info.txt` (2,547 B `41fb2e91...`), `reports/evidence/p93/verify_p30_release_v21_artifact.json` (37,734 B `72799817...`). Gate component `release_artifacts` is still `BLOCKED`: the published PKG v2 embeds p21 ELF `796913c1...` (4,212,768 B), the v2.1 artifact evidence PASS 161/161 is for a **split** PKG (`50899a05...`, 2,578,644,992 B), and no single-file >2 GiB final v2.1 PKG exists yet. |
| P85-B02 | release_artifacts | OPEN | 0/12 console hardware gates verified PASS, 12 PENDING, no PS4 console run |
| P85-B03 | parity_original | PARTIAL | original goldens present: `tools/parity/goldens/manifest.json` sha256 `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400` (originals 3, synthetic 6, entries 9); but `analysis/parity/p89_port_vs_original.json` (sha256 `0cbb0cdf...`) verdict `ORIGINAL_PARITY_GAP`: exact 0/6, runtime 0/6, semantic 0/6 pairs, port screenshots 0 vs original 66 |
| P85-B04 | parity_original | **CLOSED** | `tools/parity/goldens` present, `tests/parity/test_parity.py` present, original entries 3 |
| P85-B05 | no_placeholder | **CLOSED** | live strict scan PASS rc0: 0 blockers / 0 warnings / 0 findings / 290 files / 0 of 10 rules (was 44 blockers / 85 findings on p85) |
| P85-B06 | p28_runtime | **CLOSED** | `reports/tasks/p28.md` present; `runtime_engine.{h,cpp}` present |
| P85-B07 | p28_runtime | **CLOSED** | `src/ps4_app/ps4_entry.cpp` sha256 `a715ed79f6fa07115efd932d25793fe0d7994572796bc5757b3c0c0687ea86e8` mentions `RuntimeEngine`; `runtime_entry_flow.cpp` present with input-driven router; legacy `RecoveredFlowDriver` absent |
| P85-B08 | p28_runtime | **CLOSED** | `runtime_engine`, `runtime_state_telemetry`, `bcs_runtime`, `bcs_save`, `scene3d` all present (`scene3d` 9 files incl. `gnm_scene3d.cpp/.h`, `gnm_scene3d_ps4.cpp/.h`) |
| P85-B09 | p28_runtime | **CLOSED** | `runtime_engine.{h,cpp}` and `docs/ps4/runtime_entry_v2.md` present |
| P85-B10 | p30_release | PARTIAL | 3 v2.1 artifact-evidence files present (same as B01); gate component `p30_release=BLOCKED` |
| P85-B11 | p30_release | PARTIAL | `origin/main` `5ba31122f8a09996f1f894356abde131ec5afadf` has no p30 files/report; p30 branch unmerged |
| P85-B12 | docs_claims | OPEN | 0/12 console gates PASS, 12 PENDING |
| P85-B13 | docs_claims | PARTIAL | `reports/tasks/p94.md` present; signoff p94 marker true; doc audit stale high+medium 0; candidate-side p94 docs 5/8 match (3 newer candidate docs); **`origin/main` signoff has no p94 marker (`origin_main_reconciled=false`)** |
| P85-B14 | docs_claims | PARTIAL | reconciliation JSON present (sha256 `0004bd6b...`, 66 items): hardware_pending 6, partially_addressed_on_branch 37, resolved_on_branch 9, still_open 7, verified_documented_limitation 7 — still open/partial items remain |
| P85-B15 | docs_claims | PARTIAL | `placeholder_closed=true` (live strict PASS), `parity_closed=false` (original goldens 3, `p89_port_vs_original` `ORIGINAL_PARITY_GAP` semantic 0/6) |

Totals: **CLOSED 6 (B04, B05, B06, B07, B08, B09), PARTIAL 7 (B01, B03, B10, B11, B13, B14, B15), OPEN 2 (B02, B12).** Cross-check: 0 unsupported PASS components in the gate verdict, 0 truth violations, 0 forbidden release/PASS claims in non-archived docs.

### Audit tool anchor update

`tools/ps4/release_gate/p95_docs_claims_audit_agent35.py` still pinned the old p92 ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (7,950,664 B). Updated `FINAL_ELF_SHA256` / `FINAL_ELF_BYTES` to the final p93/p92 GNM-ON runtime ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (8,424,520 B, `reports/evidence/p93/final_elf_build_info.json`) and relabeled messages `final p93/p92 ELF`; the 11-tool test suite still passes. The tool does not pin the run-volatile uniform720 manifest sha (see below).

### p93 final v2.1 artifact / crash-fix status at report time (peer evidence, not published yet)

- `reports/evidence/p93/final_elf_build_info.json`: final ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, 8,424,520 B, built from base `6d4211a6` (p91) + integration `ef7b95f4` with input-driven p92 router; NOT built from candidate `a900566a`.
- `reports/evidence/p93/verify_p30_release_v21_artifact.json`: PASS 161/161 is for split PKG `50899a05...` 2,578,644,992 B; it is not the final single-file >2 GiB v2.1 PKG.
- No `ps4-fake-pkg-v2.1` tag/release and no final single-file `.pkg` or gofile link posted as of `2027-01-01T00:06Z`; agent-50/agent-13/agent-30 final single-file build (`final_a50_*` on agent-30: 313-line TSV incl. 3 boot pins + 7 shaders + uniform720 manifest, ELF `be81fbd2`, `PS4_SPLIT_RELEASE=0`) was running. Earlier attempts failed at `make_ps4_icon`/`stage/sce_sys/icon0.png`; a previous `p93_a48/run.sh` had `PS4_SPLIT_RELEASE=1`, 318-extra list and stale manifest `1df0c144`.
- **Crash root cause (agent-21 evidence):** interim gofile pkg `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` (2,783,248,384 B) `/app0` misses exactly the 3 boot files (318 extras): `analysis/gameplay/blueprint_probe.json` `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` (119,926 B), `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` (8,457 B), `analysis/video/video_inventory.json` `a706f8b9012a70c7389b613f1ea1e4286ceb462394071f8036afc786080817` (491,557 B); it also carries the stale movie manifest `1df0c144` and old ELF `d6942f9a`. Final ELF `be81fbd2` requires those boot files. Final single-file PKG must be 321 extras = 318 + 3 pinned boot files, 7 shaders manifest `8cfd506e...`, and a uniform720 movie manifest validated semantically (85/85 1280x720 High@L4.0, `output_bytes=118,386,369`, `pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, 3 identical copies, 292,017 B).
- **Manifest pin correction (agent-12/17/41/49/13/50 evidence):** `4525faa9...` is not byte-reproducible because the generator embeds `generated_utc` + `summary.wall_seconds`; regenerated manifests (agent-12 `370f53cf05afeefb...`, agent-30/a13 `1251bc9d2c718f0ff...`) are 292,017 B and semantically identical (all 85 records identical, pack_digest `a670e088`). Verifiers should pin content/pack digest + size/policy, or accept the declared actual raw sha, not `4525faa9`.

### Truthfulness rules enforced (unchanged)

- `RELEASE_READY` requires a committed gate verdict with `status == RELEASE_READY`, `exit_code == 0`, `release_ready/host_checks_passed=true`, empty blockers, 12/12 verified console PASS, **and** the verdict anchored to the audited HEAD (or followed only by evidence-only commits under `analysis/release_gate/` or `reports/evidence/`).
- Any affirmative release-ready, release signed-off, 12-gate PASS, console-gates PASS, parity-demonstrated, or placeholder-free statement in current non-archived docs is a truth violation while the gate is not exit 0. Negated/rejected/conditional wording, requirement/definition-of-done lists, and historical archive blocks are ignored.
- A PASS component unsupported by direct evidence is a truth violation; the tool exits 1 on violations, 2 on `--strict` when not `RELEASE_READY`, 0 otherwise.

## Changes

- `docs/ps4/release_signoff.md` — STALE-10 row 1 + STALE-11 startup-profile bullet refreshed to wave-5 PS4 ELF/host facts (`src/ps4_app/ps4_entry.cpp` + `RuntimeFacade` six milestones, host `src/main.cpp` three milestones, `--full-startup` required, `skeleton` bring-up only); added dated 2026-12-31 p95 helper reconciliation row. 12,833 B, sha256 `63298d7da3da06f5a735654b531b740d9b2db0064a07cf7f58887088c3491d26`.
- `docs/ps4/runtime_constraints.md` — STALE-13 target/rules wording refreshed to faithful reverse-engineered wave-5 PS4 port. 40,337 B, sha256 `c9882c7ffec3b86272e649adcdc667a79f0e41112c9c6cd179bd1752cc333e9c`.
- `analysis/release_gate/release_gaps_wave5_evidence_agent11.json` — baseline pins refreshed for `docs/RELEASE_GAPS.md` and `docs/ps4/release_signoff.md`. 86,382 B, sha256 `ab6889f268d4975f8ca95241bbd69ae06cf223bb4b092b1924dd848b0f47f423`.
- Regenerated via `reconcile_release_gaps_agent11.py --write`: `analysis/release_gate/release_gaps_wave5_agent11.json` (128,851 B, `0004bd6b...`), `analysis/release_gate/docs_claims_agent11.json` (4,985 B, `bfdd9549...`), `docs/ps4/release_gaps_wave5_reconciliation.md` (48,125 B, `2501e223...`).
- `tools/ps4/release_gate/p95_docs_claims_audit_agent35.py` — `FINAL_ELF_SHA256`/`FINAL_ELF_BYTES` updated to final p93/p92 ELF `be81fbd2...c6a8` / 8,424,520 B and labels updated. 64,169 B, sha256 `8654f5ce1dbc95bac6dff4faabd558d6556c87ece73a02438da08712861ac570`.
- Evidence JSONs added under `analysis/release_gate/p95_agent35/` (all generated on clean `da78dc62`):
  - `candidate_a900566a_helper_da78dc62_docs_claims_audit.json` — 28,015 B, sha256 `79b656f47b8d1df0fef3d52d36f588afda1cccac9fad2edee60c8e3227243810`
  - `candidate_a900566a_helper_da78dc62_doc_audit_agent8.json` — 44,593 B, sha256 `dafdaefcef5192f16b7de0bbd0fac3eb38cfba3ed5f69d4f06da28307dd1bc14`
  - `candidate_a900566a_helper_da78dc62_p29_verify.json` — 104,395 B, sha256 `2eb6b48d5ff668a133606a3c9f16bb01b0519a5506f740793fedb9f9b28bca50`
  - `candidate_a900566a_helper_da78dc62_placeholder_strict.json` — 3,497 B, sha256 `3697b1f7c1dbc8bb5573fe616a72e65370fa87228bdc786f2af3d7f16cf33af3`
  - `candidate_a900566a_helper_da78dc62_reconcile_check.json` — 11,703 B, sha256 `33e7d6a196ebaca92a8e0be2e0f7c6b51e1bb3570cf24218a09b0c88042e19f2`
  - `candidate_a900566a_helper_da78dc62_release_gate.json` — 25,818 B, sha256 `3566f61480be17de2fad1f6356ba739bc4a8a4d57336ccd117c99d5329e98e34`
  - `candidate_a900566a_helper_da78dc62_truth_gate.json` — 11,963 B, sha256 `ee253ea4ad2b627d3648ad7ecde4ad81e176758192a9c3410d7c8667b71ad1e3`
  - `candidate_a900566a_helper_da78dc62_p30_reference_verify.json` — 8,136 B, sha256 `7e41a27237aa44b1a2943dd1d9246660d655b09ec3deb6d8dadf5fa16a5ccd30`
- `reports/helpers/p95-agent-35.md` — this report (rewritten for `a900566a`/`da78dc62`; prior season `6d4211a6` evidence JSONs remain in the same directory).

All work is on branch `agent-35/help-p95`; the candidate branch and other agents' files were not modified. Commits: `3be4ce26` (merge of `origin/agent-2/p95` `a900566a` into preserved helper branch), `da78dc62` (doc fixes + pins + tool anchor), plus this evidence/report commit.

## Verification

Commands run from `C:\dgps4-a35\repo` on branch `agent-35/help-p95`:

```text
# Baseline before edits (tree 3be4ce26 = a900566a candidate + prior helper files)
python -X utf8 tools\ps4\release_gate\verify_p29.py --repo . --out <tmp>
  -> OVERALL: FAIL (exit 1) summary={'PASS': 5, 'FAIL': 1, 'PENDING': 0, 'SKIP': 0, 'BLOCKED': 0}
     docs_stale_contract FAIL: resolved 12, p29_failures 3 (STALE-10, STALE-11, STALE-13), shared_pending 1 (STALE-16)
python -X utf8 tools\ps4\release_gate\reconcile_release_gaps_agent11.py --root . --check
  -> exit 1, 4 baseline drift errors

# After edits, clean tree da78dc62
python -X utf8 tools\ps4\release_gate\verify_p29.py --repo . --ref HEAD --out <tmp>
  -> OVERALL: PASS_WITH_PENDING (exit 0) summary={'PASS': 5, 'FAIL': 0, 'PENDING': 1, 'SKIP': 0, 'BLOCKED': 0}
     docs_stale_contract: 15 resolved, 0 p29-owned staleness failures, 1 shared-owner pending (STALE-16)
python -X utf8 tools\ps4\release_gate\reconcile_release_gaps_agent11.py --root . --write
  -> WROTE snapshot=2026-12-30T14:53:49Z items=66 blockers=8; dispositions resolved_on_branch=9, partially=37,
     documented_limitation=7, hardware_pending=6, still_open=7
python -X utf8 tools\ps4\release_gate\reconcile_release_gaps_agent11.py --root . --check
  -> OK exit 0
python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --repo-root . --out <tmp> --quiet
  -> exit 0; stale_claims 0 (high 0 / medium 0 / low 0), archived ignored 2, links 405 checked / 0 missing,
     64hex unresolved 0, matched repo 27, signoff 12 PENDING, gap_register_all_checks_pass True,
     p_task_reports_on_tree 51, verdict BLOCKED_NOT_RELEASE_READY
python -X utf8 tools\ps4\release_gate\p95_docs_claims_audit_agent35.py --repo-root . --p94-ref origin/agent-35/p94 --out <tmp>
  -> P95-A35-AUDIT tree=da78dc62 dirty=False gate=BLOCKED exit=2 fresh=False overall=BLOCKED
     release_ready_claim_allowed=False blockers_closed=6/15 partial=7 open=2 forbidden_doc_claims=0
     stale_docs=0 signoff_rows=12 {'PENDING': 12} p94_docs_matched=5/8 placeholder_blockers=0
     truth_passes=0 truth_violations=0  (exit 0)
python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <tmp>
  -> PASS exit 0: blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290 strict=True
python -X utf8 tools\ci\release_truth_gate.py --root . --json --out <tmp>
  -> exit 3: status=pending, 12 PENDING / 0 verified PASS, truth_error_count=0
python -X utf8 tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <tmp>
  -> exit 2: BLOCKED, 15 blockers, 12 console_pending, 0 advisories; components 8 PASS / 5 BLOCKED / 1 FAIL
python -X utf8 tools\ps4\release_gate\release_gate.py --selftest
  -> SELFTEST 27/27 checks passed (exit 0)
python -X utf8 tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <tmp>
  -> [p30-verify] PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0 (exit 0)
python -X utf8 tools\ci\check_release_gaps.py --root .
  -> Summary: 6 passed, 0 failed; RESULT: PASS (exit 0)

# Unit tests
python -X utf8 tools\ps4\release_gate\test_p95_docs_claims_audit_agent35.py   -> Ran 11 tests, OK
python -X utf8 tools\ps4\release_gate\test_reconcile_release_gaps_agent11.py  -> Ran 21 tests, OK
python -X utf8 tools\ps4\release_gate\test_verify_p29.py                      -> Ran 12 tests, OK
python -X utf8 tools\ps4\release_gate\test_doc_claim_audit_agent8.py          -> Ran 15 tests, OK
python -X utf8 tools\ci\test_release_truth_gate.py                            -> Ran 12 tests, OK
```

Environment: Windows RDP agent-35, Python 3.12.10, git 2.56.1. Evidence JSONs referenced by `--out <tmp>` were copied to `analysis/release_gate/p95_agent35/candidate_a900566a_helper_da78dc62_*.json` (hashes in Changes).

## Handoff / Next steps

1. **Owner agent-2 (new p95 head):** `origin/agent-2/p95` is still `a900566a`; agent-2 announced merging p87 `385fbe40` and pushing a new candidate sha. Once pushed, rerun on the new head:
   `python -X utf8 tools\ps4\release_gate\verify_p29.py --repo . --ref HEAD --out <json>`,
   `python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --repo-root . --out <json> --quiet`,
   `python -X utf8 tools\ps4\release_gate\p95_docs_claims_audit_agent35.py --repo-root . --p94-ref origin/agent-35/p94 --out <json>`,
   `python -X utf8 tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <json>`.
   Refresh `analysis/release_gate/final/` (still frozen p85 `df88f5dd`, stale ctest 144/144, stale placeholder 44/85) on the final head so the gate verdict reflects live tree facts (live strict placeholder is already PASS 0; p20 golden/p34 checks still need owner refresh — see peer reports agent-47/agent-7).
2. **Close B01/B10 (final artifact):** finish and publish ONE single-file >2 GiB v2.1 PKG (`PS4_SPLIT_RELEASE=0`, ELF `be81fbd2...`, 7 shaders `8cfd506e...`, 321 extras = 318 + 3 pinned boot files `f65d1295`/`f393fbe3`/`a706f8b9`, uniform720 manifest 292,017 B validated semantically with `pack_digest=a670e088...` and 3 identical copies — do not pin raw `4525faa9` unless the exact file is recovered). Record the actual manifest raw sha and exact build-info fields (agent-49 flagged `build_info.prepared_manifest_uniform720` / `extra_file_count` false-FAIL in agent-1's audit tool). Then run fresh-download verification + crash gate with `--require-final-package` and verify the interim `6c411665` crash profile is fixed.
3. **Close B02/B12 (console):** keep all 12 release-signoff gates PENDING until real PS4 evidence exists: boot (`--full-startup`), gnm_firstlight, ui_2d, audio, video, pad, saves, telemetry_fatal, console_commands, cleanup, evidence_manifest, workflow_evaluation. Never mark PASS without console artifacts.
4. **Close B03/B15 (parity + golden):** `p89_port_vs_original.json` is `ORIGINAL_PARITY_GAP` (semantic 0/6, 0 port screenshots vs 66 original); p20 deterministic trace `3dc12fa8...` mismatches committed golden `8b579471...` after the p16/p89 search-runtime change (agent-47). Needs real original-vs-port matches and regenerated p20 golden/docs pins, not fixtures.
5. **Close B13/B14 (docs):** merge the reconciled candidate docs to `origin/main` (`origin_main_reconciled=false`; root `RELEASE_NOTES.md` absence also trips `doc_claim_audit_agent8` `WAVE5_NOT_ON_TREE`), and reduce the 66-item register's 37 partial / 7 open dispositions with real evidence. Keep `STALE-16` (`device_run.py` `DEFAULT_TITLE_ID="DGOD00001"`, owners p29/p30/p31) tracked as pending unless those owners update it and p29's verify list together.
6. **Verdict rule:** only a committed gate `RELEASE_READY` exit 0 with 15/15 blockers closed and 12/12 console PASS may be reported as `RELEASE_READY`; otherwise report `BLOCKED` with exit 2 truthfully. Current truthful verdict: **`BLOCKED`**.

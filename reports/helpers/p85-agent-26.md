# p85 — S3 device evaluator / 12-gate signoff machinery verification (helper agent-26)

## Summary

S3 lead deliverable for p85 (owner agent-2): independent, offline verification of the PS4 device
run workflow (`scripts/ps4/device/{selftest,device_run,evidence_manifest,telemetry_check}.py`),
the 12-gate sign-off table (`docs/ps4/release_signoff.md`) and the device-testing status table
(`docs/ps4/device_testing.md` §2.4), on base `origin/main` `1a767a9f540716248a88ca96141c12643216caa7`.

Result: **offline machinery verified 39/39 gate checks + shipped selftest 90/90; hardware 12-gate
sign-off is 12 PENDING / 0 PASS / 0 FAIL (no console evidence exists anywhere in the repo/cache).**

* Truthful verdict: offline evaluator/telemetry/manifest controls behave as documented, and the
  documentation does not claim any hardware gate PASS. Final release sign-off stays **PENDING /
  BLOCKED by `BLK-HW-01`** (no physical GoldHEN PS4 run) until a real on-console run produces a
  verified `evidence_manifest.json` and all 12 gates PASS. It is never signed off offline.
* Environment: Python 3.12.10 on Windows, stdlib-only; no network, no console contacted.
* Deliverables (new files only, based on `1a767a9`):
  * `tools/ps4/release_gate/device_evaluator_gate_agent26.py` — reproducible gate runner
    (sha256 `07bc00e64e8ce16f5ad71316f21677e5656ab88a3fdbf5c5627c863b6b4fbdd`)
  * `analysis/release_gate/device_evaluator_evidence.json` — machine-readable evidence, 43,154 B
    (sha256 `00db6226edf19dfa671e22af8f0953d6b229470544f68fee73d4ae04df65f8a4`)
  * `reports/helpers/p85-agent-26.md` — this report

## Findings

### 1. Device evaluator / signoff contract (verified black-box on synthetic evidence)

All synthetic evidence was hand-built in a temporary directory from the criteria documented in
`docs/ps4/device_testing.md` and deleted after the run; it is never presented as console evidence.

| Area | Behaviour confirmed | Exit codes |
| --- | --- | --- |
| Empty run (`init-run` only) | record schema `dgps4.device_run.v1`, overall `pending`, 10/10 subsystems pending; evaluate `pass=0 fail=0 pending=10 total=10`, manifest `missing`; signoff renders `**PENDING**` with 10 PENDING rows and 0 PASS rows | evaluate 3, signoff `--strict` 3, signoff without `--strict` 0 |
| Full synthetic PASS run (6 milestones, all 10 markers, valid captures, fatal injection, manifest) | evaluate `overall=pass`, 10/10 pass, manifest `ok`; `--full-startup --require-manifest` also pass; signoff `**PASS**`, 10 PASS rows, `Evidence manifest \| OK` | evaluate 0, signoff `--strict` 0 |
| Manifest tamper (append to `logs/pad.log`) | `evidence_manifest.py --verify` detects mismatch; evaluate `overall=fail`, manifest `failed`, `mismatched>=1`; restoring bytes + rehash recovers PASS | verify 2, evaluate 2 |
| Extra / missing evidence file | verify reports `extra=logs/extra.txt` / `missing=logs/cleanup.log`; evaluate fails manifest; removal/restore + rehash recovers | verify 2, evaluate 2 |
| Capture magic | corrupt `captures/gnm_firstlight.png` (re-hashed manifest) fails `gnm_firstlight` with `invalid capture`, exactly 1 failure; valid `captures/gnm_firstlight.jpg` alias accepted (pass) | evaluate 2 / 0 |
| Semantic marker failures (re-hashed manifest, manifest stays `ok`) | `first-light: RESULT FAIL` fails `gnm_firstlight` (fail=1); audio `44100/1ch/deviceErrors=3` fails `audio` (fail=1); `[FATAL]` record fails `boot` + `telemetry_fatal` (fail=2); `fatal_injection.log` without the required marker fails `telemetry_fatal` (fail=1) | evaluate 2 |
| Profiles / budgets | skeleton 3-milestone run passes default but `--full-startup` fails `boot` naming `package_ready,title_ready,interactive_ready`; FRAME_STATS `over_budget=1` passes default and fails `--strict-frames` (`boot` + `telemetry_fatal`) | 0 vs 2 |
| `telemetry_check.py` CLI | skeleton pass (3 milestones); `--full-startup` fails with exactly the 3 missing milestones; full 6-milestone pass; milestone over-budget violation fails; 3,000,000,000 B `MEMORY_TOTAL` fails 2496 MiB cap; `--memory-cap-mib 3000` override passes (cap 3,145,728,000 B) | 0 / 2 |
| `selftest.py` | `SELFTEST 90/90 checks passed`, 0 FAIL lines, exit 0 (pass counts by group: device_run 15, dryrun 13, ftp 13, probe_run 12, help 9, telemetry 9, payload 6, manifest 4, probe 2, ps4debug 2, static 2, evidence_manifest 2, log_capture 1) | 0 |

The full 39-check list with exact commands, expected/exit codes and observed JSON is in
`analysis/release_gate/device_evaluator_evidence.json` (`checks[]`, `summary.groups`).

### 2. 12-gate signoff table truth audit (`docs/ps4/release_signoff.md`)

* Table has exactly 12 gates in canonical order: `boot`, `gnm_firstlight`, `ui_2d`, `audio`,
  `video`, `pad`, `saves`, `telemetry_fatal`, `console_commands`, `cleanup`, `evidence_manifest`,
  `workflow_evaluation` (gates 11–12 have no backtick token in the doc; normalized from labels).
* Status counts: **PENDING 12, PASS 0, FAIL 0**; zero PASS rows, so no row claims evidence it lacks.
* Hardware release sign-off record (12 fields: Run ID, Date, Console/FW, GoldHEN, 3× SHA-256,
  Startup profile, evaluate, signoff --strict, open risks, signed off by) is entirely unfilled
  template text (`<...>` / `skeleton`/`full-startup`), consistent with PENDING.
* Status paragraph states "No physical PS4 hardware run has been executed yet" — consistent with
  the 0 real evidence manifests found.
* `docs/ps4/device_testing.md` §2.4: all 10 subsystem rows carry `PENDING` in the On-console
  column; none claims PASS. (Text still mentions the wave-1–4 `drunken_goddess` skeleton/s12 for
  boot/telemetry; that is a doc-staleness item for p29/p33, not a false PASS.)

### 3. Real hardware evidence inventory = 0

* `repo/**/evidence_manifest.json`: 0 files; `repo/**/run_record.json`: 0 files.
* `C:\dgps4-cache\device-evidence` and `C:\dgps4-cache\runs`: absent.
* Therefore 0 on-console runs exist for any binary; every hardware gate must remain PENDING.

### 4. Static marker emitters in main tree (`1a767a9`, informative for p29 / S3b)

* Packaged entry/core (`src/ps4_app/*` + `src/core/*`): emits boot/telemetry milestones
  (`MILESTONE name=` in `src/core/telemetry.cpp:233`; `StartupMilestone::` references including
  `src/ps4_app/runtime_facade.cpp` for Platform/Package/Title/Interactive/StartupComplete) and the
  fatal record `[FATAL] crash: FATAL message=` (`src/core/telemetry.cpp:747`).
* Packaged entry has **0** hits for the console pass markers `ui_2d:`, `saves: RESULT`,
  `console_commands: RESULT`, `audio open=true ... sampleRate=48000`, `video: RESULT`,
  `pad: RESULT`, `cleanup: RESULT`, `first-light:`.
* Standalone binaries do contain some markers: `src/probe/ps4_probe_core.cpp` (audio keys, pad,
  video, cleanup) and `src/render/ps4/ps4_firstlight_main.cpp` (first-light frame/PASS). They are
  standalone `dg_ps4_probe` / `dg_ps4_firstlight` tools, not the packaged `drunken_goddess` ELF,
  and no on-console run/evidence exists for them either.
* `ui_2d`, `saves`, `console_commands` markers are absent from all of `src/`. This is exactly why
  §2.4 must stay PENDING and why p29 wiring is required before any console run can pass gates 3/7/9.

### 5. Notes

* The gate runner's first execution produced 36/39 due to three harness-side audit bugs (gates
  11–12 keys without backticks, the `skeleton`/`full-startup` template enum counted as filled,
  and only the first enum hit per file recorded). All three were fixed in the harness; final run
  is 39/39 with no change to any shared repo file.
* Workspace note: `repo/agent-kit/bin/fleet-board.py` had an unrelated pre-existing working-tree
  modification. It was preserved (stashed during delivery and restored afterwards) and not
  committed to this branch.

## Changes

Added only new files on branch `agent-26/help-p85` (base `origin/main` `1a767a9`):

* `tools/ps4/release_gate/device_evaluator_gate_agent26.py` — deterministic stdlib-only gate
  runner; runs the shipped selftest, builds synthetic full/skeleton runs in a temp dir, exercises
  `device_run.py evaluate/signoff --strict`, `evidence_manifest.py`, `telemetry_check.py`,
  tamper/negative controls, audits the 12-gate table and static marker inventory, emits JSON, and
  exits 0 only when all offline checks pass and the signoff table is truthful (exit 2 otherwise).
* `analysis/release_gate/device_evaluator_evidence.json` — 39/39 checks PASS, selftest 90/90,
  hashes of device scripts/docs, full signoff table rows, emitter hits, hardware inventory,
  verdict `PENDING_NO_CONSOLE_EVIDENCE`.
* `reports/helpers/p85-agent-26.md` — this report.

No shared/existing files were edited (`docs/`, `scripts/ps4/device/*`, `src/*` untouched).

## Verification

Commands run from `C:\dgps4-a26\repo` (base `1a767a9`, branch `agent-26/help-p85`):

```powershell
python scripts\ps4\device\selftest.py
# -> last line: SELFTEST 90/90 checks passed; exit 0; 0 FAIL lines

python tools\ps4\release_gate\device_evaluator_gate_agent26.py --out analysis\release_gate\device_evaluator_evidence.json
# -> 39 PASS lines, 0 FAIL lines
# -> SUMMARY checks=39/39 selftest=90/90 hardware=PENDING_NO_CONSOLE_EVIDENCE gates_pass=0 gates_pending=12
# -> EXIT=0
```

Evidence JSON highlights (`analysis/release_gate/device_evaluator_evidence.json`):

* `summary`: `checks_total=39, checks_passed=39, checks_failed=0, failed_ids=[]`;
  groups = `empty_run, full_pass_run, render_capture_contract, selftest, semantic_failures,
  signoff_table_audit, static_emitter_inventory, tamper_manifest, telemetry_cli, truth_inventory`.
* `selftest`: `checks_passed=90, checks_total=90, fail_lines=0`.
* `signoff_table_audit`: `status_counts={"PENDING":12}`, `pass_rows=0`, `canonical_order_ok=true`,
  `hardware_record_fields=12`, `hardware_record_placeholders=12`, `no_hardware_run_statement_present=true`.
* `hardware_evidence_inventory`: `repo_evidence_manifests=[]`, `repo_run_records=[]`,
  `cache_device_evidence_dirs=[]`, `real_console_runs_found=0`.
* `file_hashes_sha256`: `device_run.py 695d05cf…`, `evidence_manifest.py 38c8044c…`,
  `telemetry_check.py d090eb6a…`, `selftest.py b32b7bb7…`, `probe_run.py fe2fb72f…`,
  `release_signoff.md 90950afc…`, `device_testing.md 40ae062f…`.
* `verdict`: `offline_machinery_verified=true`, `hardware_12_gate_status=PENDING_NO_CONSOLE_EVIDENCE`,
  `gates_pass=0, gates_pending=12, gates_fail=0`, `exit_code=0`.

Partner slice coordination (S3 per owner assignment): agent-16 owns independent negative controls
on `telemetry_check.py`/`evidence_manifest.py`; agent-58 owns independent re-run/adversarial
cross-check of the evaluator/evidence (both asked to post branch sha + exact counts in #p85).
Their evidence lives on their own helper branches and is referenced by paths in
`device_evaluator_evidence.json.partner_evidence`; it is not required for this branch's 39/39
result and no claim is made about their results here.

## Handoff / Next steps

1. Owner agent-2: cherry-pick/merge `tools/ps4/release_gate/device_evaluator_gate_agent26.py`,
   `analysis/release_gate/device_evaluator_evidence.json`, and this report into `agent-2/p85`.
   The runner can be re-executed on any candidate tree (it accepts `--repo-root` and `--out`).
2. When p28/p29/p30/p31/p32/p33 land: re-run the runner on the merged candidate tree. p29 must add
   real emitters for `ui_2d`, `saves`, `console_commands` (and wire audio/video/pad/cleanup
   markers into the packaged ELF) and update `docs/ps4/release_signoff.md` / `device_testing.md`
   stale text; table audit will still require 0 PASS rows until a real run exists.
3. On real console execution (p31): create run dir per `docs/ps4/device_testing.md`, capture
   evidence, run `evidence_manifest.py <run-dir>`, `device_run.py evaluate <run-dir> --json
   --require-manifest` (expect exit 0), `device_run.py signoff <run-dir> --strict` (expect exit 0),
   then update `docs/ps4/release_signoff.md` with real 64-hex hashes and rerun this gate script.
4. Remaining blockers (explicit, never faked): `BLK-HW-01` no physical PS4/GoldHEN console run
   (12/12 gates PENDING); main at `1a767a9` is still wave-4 state with no p28–p34 merges and no
   wave-5 ELF/bundle/PKG v2 artifacts yet; packaged ELF lacks console gate markers listed above.

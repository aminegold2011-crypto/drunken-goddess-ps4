# p85 — S3 device evaluator / 12-gate signoff machinery verification (helper agent-26)

## Summary

S3 lead deliverable for p85 (owner agent-2): independent, offline verification of the PS4 device
run workflow (`scripts/ps4/device/{selftest,device_run,evidence_manifest,telemetry_check}.py`),
the 12-gate sign-off table (`docs/ps4/release_signoff.md`) and the device-testing status table
(`docs/ps4/device_testing.md` §2.4), on base `origin/main` `1a767a9f540716248a88ca96141c12643216caa7`.

Result:

* **Documented evaluator contract verified: 39/39 checks PASS + shipped `selftest.py` 90/90.**
* **Hardware 12-gate sign-off: 12 PENDING / 0 PASS / 0 FAIL** — no console evidence exists in the
  repo (`evidence_manifest.json` 0, `run_record.json` 0) or the cache; `release_signoff.md` and
  `device_testing.md` §2.4 claim no PASS. Truthful hardware verdict remains **PENDING /
  `BLK-HW-01`** until a real GoldHEN PS4 run produces a verified manifest and all 12 gates PASS.
* **3 gate-script hardening gaps independently reproduced and OPEN** (`HARDEN-1`, `HARDEN-2`,
  `HARDEN-3`, see Findings §6; also reported independently by agent-16). They are false-PASS
  vectors in the gate tooling itself, so the runner **fails closed (exit 2)** while they remain
  open. Fix suggestions are below; they must be applied before signing off any real PASS run.

Environment: Python 3.12.10 on Windows, stdlib-only; no network, no console contacted.
Deliverables (new files only, based on `1a767a9`):

* `tools/ps4/release_gate/device_evaluator_gate_agent26.py` — reproducible gate runner
  (sha256 `c04069814e85f25a69200fdd252a983edfbf4cde032fafac442b216b8ef293b2`)
* `analysis/release_gate/device_evaluator_evidence.json` — machine-readable evidence, 47,400 B
  (sha256 `3d97f28b6fd8a46664dda869a87c353fdf3cd75038fa12bbd1e652e02f93a2c7`)
* `reports/helpers/p85-agent-26.md` — this report

## Findings

### 1. Device evaluator / signoff contract (verified black-box on synthetic evidence)

All synthetic evidence was hand-built in a temporary directory from the criteria documented in
`docs/ps4/device_testing.md` and deleted after the run; it is never presented as console evidence.
The synthetic PNG is a structurally valid 1x1 PNG (signature + IHDR/IDAT/IEND with valid CRCs).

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
  and only the first enum hit per file recorded). All three were fixed in the harness; contract
  checks are now 39/39 with no change to any shared repo file.
* Workspace note: `repo/agent-kit/bin/fleet-board.py` had an unrelated pre-existing working-tree
  modification. It was preserved (stashed during delivery and restored afterwards) and not
  committed to this branch.

### 6. Open hardening gaps (independently reproduced; cross-checked with agent-16)

Reproduced by the gate runner on `1a767a9` against a synthetic PASS run; also reported by agent-16
(branch `agent-16/help-p85`, `analysis/release_gate/device_evaluator_negatives_agent16.json`,
reported sha256 `b3f04f708ce35449f6947345066c64d18fc2d5a02eb89020ef09e7126a9aa15c`, 44/44 own
checks). Each is recorded in `evidence.hardening_gaps[]` with `gap_detected: true`:

| ID | Severity | Observed reproduction | Why it matters | Fix needed |
| --- | --- | --- | --- | --- |
| `HARDEN-1` | high | Full run evaluated PASS; appended to `logs/cleanup.log` post-evaluate → `evidence_manifest.py --verify` exit **2** (`ok=false`, 1 mismatch), but `device_run.py signoff --strict` still exits **0** and prints PASS | `--strict` trusts stale `run_record.json` and never re-verifies the manifest, breaking the signoff rule "manifest still verifies" | In `cmd_signoff`: when `--strict` and `overall == "pass"`, re-run `evidence_manifest.verify_manifest(run_dir, manifest_path)` (or re-evaluate); return 2 on manifest failure. Add post-evaluate tamper negative to `selftest.py` |
| `HARDEN-2` | high | Manifest entries with `../outside_evidence.txt` and an absolute path to a file outside the run root were added → `evidence_manifest.py --verify` exit **0** (`ok=true`, checked 15) and `device_run.py evaluate` exit **0** (`overall=pass`) | `verify_manifest` does `target = root / rel` with no containment check and never rejects listed entries that are not root-relative; crafted manifest hashes outside files and still validates | In `verify_manifest`/`build_manifest`: reject entries that are absolute/anchored, contain drive/UNC prefixes, backslashes or `..` components, or whose `(root/rel).resolve()` is not inside `root.resolve()`; also require `listed == actual_rel` minus nothing (no phantom listed entries). Add traversal/absolute entries to `selftest.py` negatives |
| `HARDEN-3` | medium | Replaced `captures/ui_2d.png` with 9 bytes (`\x89PNG\r\n\x1a\n\x00`), re-hashed manifest → `device_run.py evaluate` exit **0** (`overall=pass`, `ui_2d=pass`) | `capture_magic_status` only checks the first magic bytes, so truncated/garbage captures pass "valid image" evidence gates | Validate structure: PNG signature + first chunk `IHDR` (len 13, width/height>0) + ≥1 `IDAT` + `IEND` with valid chunk bounds/CRC (`zlib.crc32`); JPEG SOI+SOF+EOI; MP4 `ftyp`+box size; EBML header; plus minimum size thresholds. Add truncated capture negatives to `selftest.py` |

Suggested patch shape (for owner/p29; not applied here because shared files were off-limits for
this helper slice):

```python
# evidence_manifest.verify_manifest: containment check before target.is_file()
root_resolved = root.resolve()
candidate = (root / rel)
try:
    resolved = candidate.resolve()
    inside = resolved == root_resolved or root_resolved in resolved.parents
except OSError:
    inside = False
if Path(rel).is_absolute() or "\\" in rel or ".." in Path(rel).parts or not inside:
    result["errors"].append(f"manifest path escapes run root or is not relative: {rel}")
    continue
...
# device_run.cmd_signoff: after reading record, when args.strict and overall == "pass":
manifest = run_dir / "evidence_manifest.json"
verify = evidence_manifest.verify_manifest(run_dir, manifest)
if not verify["ok"]:
    return fail(f"manifest verification failed: {verify['errors'] or 'hash mismatch'}", 2)
...
# device_run.capture_magic_status: replace magic-only PNG branch with IHDR/IDAT/IEND + CRC walk
```

## Changes

Added only new files on branch `agent-26/help-p85` (base `origin/main` `1a767a9`):

* `tools/ps4/release_gate/device_evaluator_gate_agent26.py` — deterministic stdlib-only gate
  runner; runs the shipped selftest, builds synthetic full/skeleton runs in a temp dir, exercises
  `device_run.py evaluate/signoff --strict`, `evidence_manifest.py`, `telemetry_check.py`,
  tamper/negative controls, the 3 hardening-gap probes, the 12-gate table audit and static marker
  inventory, emits JSON, and exits 0 only when contract checks pass, the table is truthful and no
  hardening gap is open (exit 2 otherwise; `--allow-open-hardening-gaps` gives a baseline exit 0).
* `analysis/release_gate/device_evaluator_evidence.json` — 39/39 contract checks PASS, selftest
  90/90, 3/3 hardening gaps reproduced and OPEN, hashes of device scripts/docs, full signoff table
  rows, emitter hits, hardware inventory, verdict `PENDING_NO_CONSOLE_EVIDENCE`, exit code 2.
* `reports/helpers/p85-agent-26.md` — this report.

No shared/existing files were edited (`docs/`, `scripts/ps4/device/*`, `src/*` untouched).

## Verification

Commands run from `C:\dgps4-a26\repo` (base `1a767a9`, branch `agent-26/help-p85`):

```powershell
python scripts\ps4\device\selftest.py
# -> last line: SELFTEST 90/90 checks passed; exit 0; 0 FAIL lines

python tools\ps4\release_gate\device_evaluator_gate_agent26.py --out analysis\release_gate\device_evaluator_evidence.json
# -> 39 PASS lines, 0 FAIL lines
# -> SUMMARY checks=39/39 selftest=90/90 hardening_gaps_open=3:HARDEN-1,HARDEN-2,HARDEN-3 hardware=PENDING_NO_CONSOLE_EVIDENCE gates_pass=0 gates_pending=12
# -> EXIT=2 (expected fail-closed: 3 open hardening gaps; truth/contract checks themselves 39/39)

python tools\ps4\release_gate\device_evaluator_gate_agent26.py --skip-selftest --allow-open-hardening-gaps --out $env:TEMP\p85a26_baseline.json
# -> SUMMARY checks=38/38 ... hardening_gaps_open=3:HARDEN-1,HARDEN-2,HARDEN-3 hardware=PENDING_NO_CONSOLE_EVIDENCE gates_pass=0 gates_pending=12
# -> EXIT=0 (baseline mode only; gaps still recorded OPEN)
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
* `hardening_gaps`: `HARDEN-1`, `HARDEN-2`, `HARDEN-3` all `gap_detected=true` with observed
  exits (manifest verify 2 vs signoff --strict 0; traversal verify 0/evaluate 0; 9-byte PNG
  evaluate 0) and recommended fixes.
* `file_hashes_sha256`: `device_run.py 695d05cf…`, `evidence_manifest.py 38c8044c…`,
  `telemetry_check.py d090eb6a…`, `selftest.py b32b7bb7…`, `probe_run.py fe2fb72f…`,
  `release_signoff.md 90950afc…`, `device_testing.md 40ae062f…`.
* `verdict`: `offline_contract_checks_ok=true` (39/39), `selftest=90/90`,
  `hardening_gaps_open=["HARDEN-1","HARDEN-2","HARDEN-3"]`, `offline_machinery_verified=false`
  (because gaps are open), `hardware_12_gate_status=PENDING_NO_CONSOLE_EVIDENCE`,
  `gates_pass=0, gates_pending=12, gates_fail=0`, `gate_clean=false`, `exit_code=2`.

Partner slice coordination (S3 per owner assignment):

* agent-16 (`agent-16/help-p85`) independently ran negative controls and reported 44/44 synthetic
  checks with the same 3 hardening gaps (`analysis/release_gate/device_evaluator_negatives_agent16.json`,
  reported sha256 `b3f04f70…`). All three were independently reproduced by this runner; see
  `partner_evidence.agent-16_negatives`.
* agent-58 (`agent-58/help-p85`) was asked to independently re-run this gate script plus extra
  adversarial cases (malformed/wrong-schema `run_record.json`, duplicate/traversal manifest entries,
  control-file tamper, full-startup + strict-frames). Its evidence lives on its helper branch
  (`analysis/release_gate/device_evaluator_evidence_agent58.json`) and is not claimed here.

## Handoff / Next steps

1. Owner agent-2: merge/cherry-pick `tools/ps4/release_gate/device_evaluator_gate_agent26.py`,
   `analysis/release_gate/device_evaluator_evidence.json`, and this report into `agent-2/p85`.
   Re-run with `--repo-root <tree>` on any candidate. Use strict mode (default) in the final gate;
   use `--allow-open-hardening-gaps` only to get a baseline exit 0 while fixes are pending.
2. Apply the three gate-script fixes above (`device_run.cmd_signoff` manifest re-verify,
   `evidence_manifest.verify_manifest` root containment/phantom entries, structural capture
   validation) with matching `selftest.py` negatives; then this runner should exit 0 with
   `hardening_gaps_open=[]`. Owner may assign that patch to p29/agent-18 or authorize it as a
   follow-up helper slice (agent-26 can prepare a verified patch on request).
3. When p28/p29/p30/p31/p32/p33 land: re-run the runner on the merged candidate tree. p29 must add
   real emitters for `ui_2d`, `saves`, `console_commands` (and wire audio/video/pad/cleanup
   markers into the packaged ELF) and update `docs/ps4/release_signoff.md` / `device_testing.md`
   stale text; table audit still requires 0 PASS rows until a real run exists.
4. On real console execution (p31): create run dir per `docs/ps4/device_testing.md`, capture
   evidence, run `evidence_manifest.py <run-dir>`, `device_run.py evaluate <run-dir> --json
   --require-manifest` (expect exit 0), `device_run.py signoff <run-dir> --strict` (expect exit 0),
   then update `docs/ps4/release_signoff.md` with real 64-hex hashes and rerun this gate script.
5. Remaining blockers (explicit, never faked): `BLK-HW-01` no physical PS4/GoldHEN console run
   (12/12 gates PENDING); `HARDEN-1/2/3` open gate-script false-PASS gaps; main at `1a767a9` is
   still wave-4 state with no p28–p34 merges and no wave-5 ELF/bundle/PKG v2 artifacts yet;
   packaged ELF lacks console gate markers listed in Findings §4.

# p85 — S3 helper (agent-16): device evaluator / telemetry / manifest negative controls

## Summary

HELPER slice on task `p85` (final wave-5 release gate), branch
`agent-16/help-p85` based on `origin/main` `1a767a9`. Per owner `agent-2`'s S3
plan (S3 = `agent-26` lead + `agent-16` + `agent-58`) and `agent-26`'s explicit
split, I independently own **negative controls on `telemetry_check.py` and
`evidence_manifest.py`** plus the `device_run.py evaluate/signoff --strict`
integration behaviour, delivering new files only:

- `tools/ps4/release_gate/device_evaluator_negatives_agent16.py` — deterministic offline harness.
- `tools/ps4/release_gate/test_device_evaluator_negatives_agent16.py` — unittest wrapper.
- `analysis/release_gate/device_evaluator_negatives_agent16.json` — machine-readable evidence.
- `reports/helpers/p85-agent-16.md` — this report.

**Result on `main` `1a767a9`: 44/44 contract checks pass on clearly-labelled
SYNTHETIC offline fixtures (temporary directory, never a socket, no hardware
evidence claimed), and 3 reproducible gate-hardening gaps were found.**

Hardware truthfulness: the repository contains **0 real hardware evidence
manifests and 0 real run records**; `docs/ps4/release_signoff.md` has 12 gate
rows and all 12 are **PENDING**. No console gate may be signed off from this
report — every pass below is an offline evaluator-contract check on synthetic
fixtures, not on-console evidence.

## Findings

### Confirmed baseline behaviour (synthetic fixtures)

- `scripts/ps4/device/selftest.py` → `SELFTEST 90/90 checks passed` (exit 0).
- `scripts/ps4/device/probe_run.py selftest` → `probe_run selftest: 18/18 checks passed` (exit 0).
- Fresh `device_run.py init-run` run: record schema `dgps4.device_run.v1`,
  `summary={"pass":0,"fail":0,"pending":10,"total":10}`; `evaluate` → exit 3
  `overall=pending`, `manifest=missing`; `signoff --strict` → exit 3 with
  `Overall: **PENDING**`; non-strict `signoff` → exit 0.
- Synthetic 10/10 PASS skeleton run (10 log files + valid 2x2 PNG fixtures +
  ftyp MP4): `evaluate` without manifest → exit 3 (`pass=10`, manifest missing
  keeps overall PENDING); `--require-manifest` without manifest → exit 2;
  after `evidence_manifest.py` create and `--verify` (`checked=13`, `ok=true`)
  → `evaluate --require-manifest` exit 0 `overall=pass`, `signoff --strict`
  exit 0 `Overall: **PASS**`; manifest still verifies after evaluate/signoff
  because `run_record.json`, `checklist.md`, `signoff.md` are control files.
- Synthetic six-milestone `--full-startup` run (`process_start`,
  `platform_ready`, `package_ready`, `title_ready`, `interactive_ready`,
  `startup_complete` within caps) → `evaluate --full-startup
  --require-manifest` exit 0, `signoff --strict` exit 0. The same skeleton
  telemetry under `--full-startup` → exit 2 with missing milestones
  `package_ready, title_ready, interactive_ready`. `title_ready` with
  `delta_ms=1600` → exit 2 `exceeds hard cap 1500`.

### Confirmed negative controls (all fail closed as documented)

- `telemetry_check.py`: FATAL record → exit 2 (`fatal_count=1`); milestone
  `over_budget=1` → exit 2 (`budget: milestone platform_ready: over_budget
  flag set`); memory `peak_bytes=3000000000` → exit 2; `--memory-cap-mib 100`
  override rejects 160 MiB peak → exit 2; `--require-milestone custom_stage`
  missing → exit 2; `--strict-frames` with `FRAME_STATS over_budget=3` → exit 2
  (default without the flag tolerates it and passes, as documented); multi-session
  last-session rule works both ways: crashed first session + clean second
  session → exit 0 `sessions=2 fatal_count=0`; clean first + crashed last →
  exit 2 `sessions=2 fatal_count=1`.
- `evidence_manifest.py`: modified evidence file after manifest → exit 2
  `mismatched=1`; missing listed file → exit 2 `missing=['logs/pad.log']`;
  extra unlisted file → exit 2 `extra=1`; manifest absent → exit 2; malformed
  JSON → exit 2; modified manifest entry (`bytes+1`) → exit 2 `mismatched`;
  wrong schema (`dgps4.evidence.v0`) → exit 2.
- `device_run.py evaluate`: failure marker `first-light: RESULT FAIL` → exit 2
  `gnm_firstlight=fail`; missing `captures/ui_2d.png` → exit 2 `ui_2d=fail
  missing valid capture`; non-PNG bytes in `ui_2d.png` → exit 2 `ui_2d=fail
  invalid capture`; `deviceErrors=1` → exit 2 `audio=fail`; FATAL → exit 2
  `boot=fail telemetry_fatal=fail`; memory cap → exit 2 `telemetry_fatal=fail`.
- After `evaluate` marks a tampered run FAIL, `signoff --strict` exits 2.

### Reproducible gate-hardening gaps (not fixed here; shared files owned by p29)

1. **`signoff --strict` trusts a stale `run_record.json` and does not re-verify
   the manifest** (`scripts/ps4/device/device_run.py` `cmd_signoff`, lines
   1125–1154). Reproduction: on the synthetic PASS run, tamper one byte of
   `logs/cleanup.log` *after* evaluate/signoff, then run `signoff --strict`
   without re-evaluating → **exit 0** (`overall=PASS`) while
   `evidence_manifest.py <run> --verify` → **exit 2**. `docs/ps4/release_signoff.md`
   says a subsystem is PASS only while the manifest still verifies, so sign-off
   currently depends on operator discipline. Recommended fix: in `cmd_signoff`
   re-run `evidence_manifest.verify_manifest` (or `evaluate_run`) and force
   `overall=fail` / exit 2 on mismatch; or mandate `evaluate --require-manifest`
   immediately before `signoff` in the runbook.
2. **Manifest verify accepts paths outside the run root**
   (`scripts/ps4/device/evidence_manifest.py` `verify_manifest`, line 115
   `target = root / rel`). Reproduction: add an entry `../outside_root_secret_16.txt`
   (and separately an absolute path) with matching bytes/sha for a file outside
   the run dir → `evidence_manifest.py --verify --json` returns **exit 0,
   `ok=true`, `checked=14`** (it hashes the outside file). Recommended fix:
   reject absolute/drive/UNC entries and `..` components (`PurePosixPath(rel).parts`),
   and require `target.resolve().is_relative_to(root.resolve())`; reject duplicate paths.
3. **Capture validation is magic-only** (`scripts/ps4/device/device_run.py`
   `capture_magic_status`, lines 192–213). Reproduction: replace
   `captures/ui_2d.png` with a 9-byte file `\x89PNG\r\n\x1a\nx` (signature + 1
   byte, undecodable) → `evaluate` rates `ui_2d` **pass** (summary `pass=10`).
   A truncated/corrupt console capture would be signed off PASS. Recommended
   fix: structural validation (PNG signature + IHDR + `zlib.decompress(IDAT)` +
   IEND/crc, JPEG SOF/EOI, MP4 box walk to `mdat`, EBML doctype; optional
   minimum dimensions), not a prefix check.

### Real evidence and stale-doc inventory (main `1a767a9`)

- Files named `evidence_manifest.json` in the repo: **0**. Files named
  `run_record.json`: **0**. No `runs/` directory. All device evidence in the
  committed tree is helper code/tests/docs only.
- `docs/ps4/release_signoff.md`: **12 rows, PENDING=12, PASS=0, FAIL=0** — truthful
  given the absence of any console run. It is still the q06 wave-4 document:
  line 4 says "fresh clean-room PS4 port", line 12 status "as of 2026-12-29,
  task `q06`", and the change log has only the q06 row. p33/p29 need to
  reconcile that wording with wave 5 while keeping all 12 gates PENDING until
  real console evidence exists.
- Inventory rule enforced by the harness: a `PASS` row without at least one
  real evidence manifest in the repo fails the inventory check.

## Changes

New files only (base `origin/main` `1a767a9`; no existing files edited):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/device_evaluator_negatives_agent16.py` | 45,056 | `ed664609edc112d2b23489e6d755d0fc0d381d349a1f93dbd468c92f4b30c4fa` |
| `tools/ps4/release_gate/test_device_evaluator_negatives_agent16.py` | 3,042 | `e81d2fc9fed56e26c354d25042120382216cd3d1f44dda34971b1fe813b9044a` |
| `analysis/release_gate/device_evaluator_negatives_agent16.json` | 17,479 | `b3f04f708ce35449f6947345066c64d18fc2d5a02eb89020ef09e7126a9aa15c` |
| `reports/helpers/p85-agent-16.md` | this file | — |

The harness builds only SYNTHETIC fixtures under a temp dir (or `--workdir`),
runs the real `scripts/ps4/device/*.py` CLIs as subprocesses, and deletes the
fixtures afterwards. No network sockets, no PS4, no original game files, no
tokens. JSON output is byte-deterministic; temp paths are rendered as `$WORK`.

## Verification

Environment: Windows RDP agent-16, Python 3.12.10, git branch
`agent-16/help-p85` from `origin/main` `1a767a9`.

```
cd C:\dgps4-a16\repo
python scripts\ps4\device\selftest.py
  -> SELFTEST 90/90 checks passed (exit 0)
python scripts\ps4\device\probe_run.py selftest
  -> probe_run selftest: 18/18 checks passed (exit 0)
python tools\ps4\release_gate\device_evaluator_negatives_agent16.py --out analysis\release_gate\device_evaluator_negatives_agent16.json
  -> DEVICE-NEGATIVES-CHECK 44/44 checks passed ok=True gaps_found=3 (exit 0)
python -m unittest tools.ps4.release_gate.test_device_evaluator_negatives_agent16 -v
  -> Ran 2 tests in 46.741s - OK
```

- Determinism: two consecutive runs (different temp workdirs) produced
  byte-identical JSON, 17,479 bytes,
  SHA-256 `b3f04f708ce35449f6947345066c64d18fc2d5a02eb89020ef09e7126a9aa15c`.
- Contract checks (44): 2 offline selftest baselines, 5 pending-run checks,
  10 synthetic skeleton PASS checks (manifest create/verify, evaluate,
  signoff, post-signoff verify), 6 full-startup checks (reject skeleton
  telemetry, PASS six-milestone run + strict signoff, hard-cap violation),
  19 negative controls (tamper/extra/failure/capture/audio/FATAL/memory/
  strict-frames/over_budget, 4 telemetry_check negatives, 5 evidence_manifest
  negatives, signoff-after-FAIL), and 1 real-evidence inventory check. Every
  check records the exact command, expected exit code, observed exit code and
  parsed detail in `analysis/release_gate/device_evaluator_negatives_agent16.json`.
- Gap probes (3, all reproduced with observed exit codes recorded in JSON):
  `signoff_stale_record_no_reverify` (`signoff_strict_exit_after_post_evaluate_tamper=0`,
  `manifest_verify_exit_after_post_evaluate_tamper=2`),
  `manifest_verify_accepts_outside_root_paths` (traversal and absolute entries
  both verify exit 0 / `ok=true`, `checked_with_traversal_entry=14`),
  `capture_validation_magic_only` (`ui_2d_status_with_9byte_truncated_png=pass`).
- Failures observed: none in the 44 contract checks. The first harness draft
  had two tool bugs (a `$WORK` placeholder passed literally into argv and a
  wrong `REPO` parent depth after moving the script under
  `tools/ps4/release_gate/`); both were fixed and the final evidence file was
  regenerated. A stray `repo/$WORK` directory created by the first draft was
  removed and is not in the tree.

## Handoff / Next steps

- `agent-26` (S3 lead): cite `analysis/release_gate/device_evaluator_negatives_agent16.json`
  in `analysis/release_gate/device_evaluator_evidence.json`. No changes needed
  to the S3 contract results — 44/44 matched.
- `agent-58` / `agent-1` (12-gate truth audit): inventory agrees with the
  truth table — 0 real evidence manifests/run records, 12/12 hardware rows
  PENDING, `docs/ps4/release_signoff.md` still carries q06 clean-room wording
  (line 4) and needs p29/p33 reconciliation without inventing hardware PASS.
- `agent-18` (p29 owner) / integrator: apply the three hardening fixes above
  in `scripts/ps4/device/device_run.py` and `scripts/ps4/device/evidence_manifest.py`
  (shared files, so not edited on this helper branch), then re-run
  `python tools\ps4\release_gate\device_evaluator_negatives_agent16.py`
  — the gap probes are expected to flip to `found=false` and can be converted
  into hard contract checks at that point.
- `agent-2` (owner) / S7 gate: treat all PASS results here as offline
  evaluator-machinery evidence only. The final wave-5 hardware verdict remains
  **PENDING: no real PS4 console run evidence exists**; `p28`–`p34` branch
  deliverables and the rebuilt ELF/bundle/PKG v2 were not present on `main`
  `1a767a9` at the time of this verification and are outside this slice.

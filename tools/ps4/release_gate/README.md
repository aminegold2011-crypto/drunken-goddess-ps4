# p85 final release gate (`tools/ps4/release_gate/`)

This directory holds the final wave-5 release-gate orchestrator, independent
verifier helpers and their evidence. The gate is **fail-closed**: missing,
unhashed, tampered or unsupported evidence can only produce `BLOCKED`, never a
pass. Offline/synthetic fixtures verify machinery only and are never PS4
hardware evidence.

## Orchestrator: `release_gate.py`

```powershell
python tools/ps4/release_gate/release_gate.py `
  --root <repo> `
  --evidence-dir <repo>\analysis\release_gate\final `
  --json-out <out.json> `
  [--artifact-dir <p30 release dir>] [--bundle-dir <bundle_v2 metadata dir>] `
  [--run-dir <device evidence run dir>] [--tree-label <label>]
python tools/ps4/release_gate/release_gate.py --selftest
```

| Exit | Verdict | Meaning |
| ---: | --- | --- |
| `0` | `RELEASE_READY` | every required host/artifact/compliance component is `PASS`, evidence hashes verify, all 12 sign-off gates are `PASS` backed by a verified `--run-dir` (`evidence_manifest.json` + `run_record.json` overall pass, 10/10 subsystems, `full_startup: true`) and the hardware sign-off record is complete (no `<...>` placeholders). |
| `3` | `PENDING_CONSOLE` | every required host-side component is `PASS`, evidence hashes verify, and console gates are truthful `PENDING` (12/12) or a verified subset (`PARTIAL`) with the rest pending. **Not release-ready.** |
| `2` | `BLOCKED` | anything else: missing evidence dir/`components.json`/hash anchor, hash mismatch or traversal, any non-`PASS` host component, a `PASS` row without a verified run dir, a `FAIL` row, incomplete sign-off record while claiming PASS. |

Verdict JSON schema: `dgps4.p85.release-gate-verdict.v1` with top-level keys
`schema`, `generated_utc`, `tree {head, branch, dirty}`, `evidence_dir`,
`inputs`, `components [{id, status, summary, blockers, evidence_paths, details}]`,
`console_gates {status, gates_pass, gates_pending, gates_fail, rows,
record_complete, run_dir_verified, run_dir, truth_errors, ...}` and
`verdict {status, exit_code, release_ready, host_checks_passed, blockers[],
console_pending[], advisories[]}`.

### Evidence bundle format (`--evidence-dir`, default `analysis/release_gate/final`)

* `components.json` (`schema: dgps4.p85.release-gate-components.v1`):

  ```json
  {
    "schema": "dgps4.p85.release-gate-components.v1",
    "generated_utc": "2026-12-30T00:00:00Z",
    "components": [
      {"id": "host_build_tests", "status": "PASS", "summary": "...",
       "blockers": [], "evidence": [{"path": "host_gates.json", "sha256": "<64 hex>"}],
       "details": {}}
    ],
    "evidence_files": [{"path": "host_gates.json", "bytes": 123, "sha256": "<64 hex>"}]
  }
  ```

  Component `status` must be one of `PASS|FAIL|BLOCKED|PENDING|MISSING`;
  only `PASS` counts as passing. Required component ids (missing -> `MISSING`
  -> `BLOCKED`):

  `host_build_tests`, `release_artifacts`, `parity_original`, `no_placeholder`,
  `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`,
  `p28_runtime`, `p29_device_markers`, `p30_release`, `p31_hardware_attempt`,
  `p34_performance`, `docs_claims`.

* Hash anchoring is **mandatory** and must cover at least one real file for
  any verdict above `BLOCKED`: `evidence_manifest.json`
  (`schema: dgps4.p85.evidence-manifest.v1`, `files: [{path, bytes, sha256}]`)
  and/or `components.json.evidence_files` (non-empty list/mapping). Paths must
  be relative, contain no `..`/drive prefix and resolve inside the evidence
  directory; every listed file must exist with the exact bytes/SHA-256.
  Every per-component `evidence` path (string or `{path, sha256}` object) and
  `evidence_sha256` map key must exist inside the evidence directory and be
  covered by the verified hash anchor; optional pinned hashes must match.
  Empty anchors, missing/unsafe paths, uncovered component evidence, wrong
  manifest schema or hash mismatches -> `evidence_integrity` `BLOCKED`.
* The orchestrator also parses `docs/ps4/release_signoff.md` directly (12
  canonical gates + record) and, for any `PASS` row, verifies `--run-dir` with a
  hardened manifest check: the manifest schema must be `dgps4.evidence.v1`,
  `run_id` must be present and equal `run_record.run_id`, at least one evidence
  file must be hashed (`file_count > 0`), `../`/absolute entries, missing,
  mismatched and unlisted extra files are rejected. `run_record.json` must have
  `overall: pass`, `summary {pass: 10, fail: 0, pending: 0, total: 10}` with
  exactly the 10 canonical subsystems all `pass` (unknown extra subsystems are
  rejected), `full_startup: true`, manifest status `ok`, and a 64-hex
  `manifest.sha256` matching the on-disk `evidence_manifest.json` SHA-256.
* When any gate row is `PASS`, every `PASS` row's
  `Verified run / manifest SHA-256` column must contain the verified run
  manifest SHA-256 (placeholder/`-` is rejected), and where filled the
  sign-off record's `Evidence manifest SHA-256` and `Run ID` must equal the
  verified run's manifest SHA-256 and `run_record.run_id`.
* Record completeness requires all 12 canonical fields from
  `docs/ps4/release_signoff.md`: the PKG SHA-256 (and ELF SHA-256 unless
  `n/a`/`not used`) must be 64-hex, `Startup profile` must be `full-startup`,
  `device_run.py evaluate overall` must state PASS and
  `device_run.py signoff --strict` must state exit 0.

### Independent evidence / verifier helpers in this directory

| File | Purpose |
| --- | --- |
| `verify_p30_release.py` (+ `tests/ps4/test_p30_release_verifier.py`) | independent fail-closed p30 split-release / PKG v2 / bundle-v2 reference verifier |
| `verify_p29.py` (+ `test_verify_p29.py`) | independent p29 device-marker/telemetry wiring verifier |
| `verify_p31.py` (+ `test_verify_p31.py`) | independent p31 hardware-attempt truth verifier |
| `device_evaluator_gate_agent26.py` | S3 device evaluator / 12-gate machinery gate (selftest, synthetic pass/pending/tamper, hardening gap probes) |
| `device_signoff_agent58.py` | independent device evaluator + 12-gate sign-off truth audit |
| `device_evaluator_negatives_agent16.py` (+ test) | telemetry/manifest/capture negative controls |
| `doc_claim_audit_agent8.py` | S5b documentation/claim/hash/link/register audit |
| `../ci/release_truth_gate.py` (+ test) | S3c static release-truth gate (12-gate table + run-dir + marker scan) |
| `../ci/check_wave5_no_placeholders.py` (+ test) | S4 wave-5 placeholder/stub compliance gate |
| `../../analysis/release_gate/` | helper evidence JSONs (S1-S7) and `final/` gate evidence bundle |

## Determinism / honesty rules

* `generated_utc` and `tree.head` are recorded; run the gate from a clean tree
  (write `--json-out` outside the repo, then commit) so `tree.dirty` is false.
* `RELEASE_READY` requires real on-console evidence for all 12 gates plus the
  final p30 artifacts; synthetic/offline fixtures, emulator attempts and
  `PENDING is not a pass` semantics are enforced by the orchestrator.

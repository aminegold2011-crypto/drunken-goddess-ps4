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

* Hash anchoring is **mandatory** for any verdict above `BLOCKED`:
  `evidence_manifest.json` (`schema: dgps4.p85.evidence-manifest.v1`,
  `files: [{path, bytes, sha256}]`) and/or `components.json.evidence_files`.
  Paths must be relative, contain no `..`/drive prefix and resolve inside the
  evidence directory; every listed file must exist with the exact bytes/SHA-256.
  Per-component `evidence` entries or `evidence_sha256` maps may pin extra
  hashes. Mismatch/missing/traversal -> `evidence_integrity` `BLOCKED`.
* The orchestrator also parses `docs/ps4/release_signoff.md` directly (12
  canonical gates + record) and, for any `PASS` row, verifies `--run-dir` with a
  hardened manifest check (rejects `../`/absolute entries, missing, mismatched
  and unlisted extra files) and `run_record.json` (overall pass, 10/10
  subsystems pass, manifest ok, `full_startup: true`, manifest SHA match).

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

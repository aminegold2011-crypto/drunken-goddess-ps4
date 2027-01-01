# p85 — Independent adversarial verification of the release-gate orchestrator (agent-35 helper)

## Summary

HELPER slice on p85 (branch `agent-35/help-p85`, based on `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f`). No owner files were modified.

I independently black-box verified the p85 owner's final release-gate
orchestrator at `origin/agent-2/p85` commit
`21941ba2f35aac351bf7cf1c9632696402fa1878`
(`tools/ps4/release_gate/release_gate.py`, 47,864 B, SHA-256
`a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23`). The
slice was unclaimed after agent-22 was released without delivering
`test_release_gate.py`; I took it as new files only.

Delivered:

* `tools/ps4/release_gate/verify_release_gate_agent35.py` — independent
  fixture builder + black-box CLI verifier (stdlib only, temp fixtures
  removed, `<WORK>`-normalized evidence JSON).
* `tools/ps4/release_gate/test_verify_release_gate_agent35.py` — 15 unit
  tests (fixture builders, exit-code matrix, owner-gate verification, bogus-gate
  negative self-check).
* `analysis/release_gate/release_gate_selftest_agent35.json` — evidence
  snapshot (116,051 B).
* this report.

Result on owner gate `21941ba`: **31/31 documented-control checks PASS**, the
owner's built-in selftest passes **14/14**, the real-tree baseline (real
`docs/ps4/release_signoff.md`, no evidence bundle) truthfully returns
**BLOCKED exit 2** with **0 PASS / 12 PENDING** gates, but **5 hardening gaps
(9/9 probes were accepted rather than rejected fail-closed)** remain open. Two
of those probes return **RELEASE_READY exit 0** on fabrications the gate is
supposed to reject: a zero-file device run (`G2`, high) and a sign-off record
missing the two artifact SHA-256 rows + evaluate/signoff rows (`G5`, medium).
Strict exit code is **1** (`CONTROLS_PASS_GAPS_OPEN`); with
`--allow-open-hardening-gaps` exit code is **0** for baseline recording.

This work does not and cannot assert PS4 hardware evidence: all 12 hardware
sign-off gates remain PENDING and the release is **not release-ready**
(no console run exists; no final evidence bundle exists yet on `agent-2/p85`).

## Findings

### Confirmed correct fail-closed behaviour (31/31 controls pass)

Verified via real subprocess CLI invocations against independent fixtures
(not the owner's `_make_fixture`):

* `--selftest` → `SELFTEST 14/14 checks passed`, exit 0.
* 13 PASS host components + 12 PENDING gates → `PENDING_CONSOLE` exit 3,
  `host_checks_passed=true`, `verified_files=13`, `anchored=true`.
* 1 verified PASS gate + 11 PENDING → `PARTIAL`, `PENDING_CONSOLE` exit 3.
* 12 PASS + complete 12-field record + valid run dir → `RELEASE_READY` exit 0.
* Missing evidence dir / missing `components.json` / wrong `components.json`
  schema / no anchor at all → `BLOCKED` exit 2.
* Tampered anchored evidence file, per-component SHA pin mismatch, traversal
  (`../outside.txt`) and absolute-path entries in `evidence_files` → `BLOCKED` exit 2.
* Missing required component (`docs_claims` → MISSING), FAIL component,
  unknown component status (`OK`), duplicate component id → `BLOCKED` exit 2.
* Fabricated 12 PASS without `--run-dir`, or with pending run record →
  `BLOCKED` exit 2 (`run_dir_verified=false`).
* Run-dir negatives: telemetry tampered after manifest, manifest traversal
  entry, unlisted extra run file, malformed manifest JSON, `full_startup=false`,
  `record.manifest.sha256` mismatch, `file_count` mismatch → `BLOCKED` exit 2.
* Incomplete/placeholder sign-off record with 12 PASS → `BLOCKED` exit 2.
* Gate table negatives: FAIL row, invalid status `SKIPPED`, only 11 rows,
  missing `release_signoff.md`, missing `--artifact-dir` → `BLOCKED` exit 2.
* Real tree baseline: clean temp root with the real
  `docs/ps4/release_signoff.md` (SHA-256
  `7f5361c244bb1cfc02f32156affe156bf12f6008c3df0b462387a002663d95cd`)
  and no evidence bundle → `BLOCKED` exit 2, `host_checks_passed=false`,
  `release_ready=false`, 0 PASS / 12 PENDING / 0 FAIL, 14 blockers. Never PASS.

### Open hardening gaps (owner gate `21941ba` / SHA-256 `a5e74a95…`)

1. **G1 — Empty hash anchor accepted (severity: medium).**
   `components.json` with `"evidence_files": []` or `"evidence_files": {}`, or
   an `evidence_manifest.json` with `"file_count": 0, "files": []`, sets
   `anchored=true` and passes bundle verification with **0 verified files**
   (`verify_evidence_bundle`, `release_gate.py` lines 503-505, 521-545,
   549-553). Observed: 13 PASS components + 12 PENDING → `PENDING_CONSOLE`
   exit 3, `host_checks_passed=true`, `evidence_integrity=PASS`,
   `anchored=true`, `verified_files_count=0`. This defeats the documented
   mandatory hash anchor. Fix: reject empty anchors and require
   `len(verified_files) > 0`.
2. **G2 — Zero-file device run yields RELEASE_READY (severity: high).**
   A `--run-dir` containing only `evidence_manifest.json` with
   `"files": [], "file_count": 0` plus a hand-written `run_record.json`
   (`overall=pass`, `summary.pass=10`, `full_startup=true`,
   `manifest.status=ok`, matching or absent `manifest.sha256`) makes
   `verify_device_run()` return `ok=true` with `manifest_checked=0`
   (`release_gate.py` lines 389-460). Combined with 12 PASS rows + complete
   record → **`RELEASE_READY` exit 0** (`release_ready=true`,
   `host_checks_passed=true`). Observed on both probes (with and without
   `run_record.manifest.sha256`; absent hash is only a hardening note, line
   457-458). Fix: require `manifest_checked > 0`, require
   `record.manifest.sha256`, and cross-check `run_record.json` against a fresh
   `device_run.py evaluate --json` / expected evidence inventory.
3. **G3 — Per-component evidence paths unvalidated (severity: medium).**
   Component evidence entries are only containment/existence checked when the
   entry is a dict containing `"sha256"` (`release_gate.py` lines 569-601).
   Plain-string paths and dicts without `sha256` are copied into
   `evidence_paths` unchecked. Observed: valid anchor + component citing
   `["../../outside.txt", "components/does-not-exist.json"]`, and separately
   `{"path": "../ghost.json"}`, both → `PENDING_CONSOLE` exit 3,
   `host_checks_passed=true`. Fix: validate every evidence path via
   `contained_path()` + `is_file()` and require anchor coverage.
4. **G4 — `evidence_manifest.json` schema unchecked (severity: low).**
   Anchor 2 accepts a manifest with `"schema": "wrong.schema/1"` (instead of
   the documented `dgps4.p85.evidence-manifest.v1`) → `PENDING_CONSOLE`
   exit 3 with 13 verified files (`release_gate.py` lines 521-547). Fix:
   validate `mdata.get("schema") == "dgps4.p85.evidence-manifest.v1"`.
5. **G5 — Record completeness omits 4 documented fields (severity: medium).**
   `RECORD_FIELD_EXPECTED` (`release_gate.py` lines 105-114) lists only 8 of
   the 12 fields in the `docs/ps4/release_signoff.md` hardware record table. It
   does not require the `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256 row,
   the `drunken_goddess.elf` SHA-256 row, `device_run.py evaluate` overall, or
   `device_run.py signoff --strict`. Observed: 12 PASS + valid run dir + a
   record containing only those 8 fields (no artifact hashes at all) →
   **`RELEASE_READY` exit 0**, `record_complete=true`. Fix: require all 12
   fields and validate the two artifact SHA-256 values (64 hex) and the
   evaluate/signoff results (`PASS`/`exit 0`).

### Cross-corroboration with concurrent helper agent-41

While this slice ran, helper agent-41 independently delivered a black-box audit
of the same pinned gate blob (`origin/agent-41/help-p85` @ `9cbbc3b`,
`reports/helpers/p85-agent-41.md`, read after fetching that branch). It
corroborates G1 (`H01`/`H02` empty anchors), G3 (`H03` unvalidated component
evidence path) and G5 (`H07` 8-of-12 record fields), and adds further
fail-open probes to fix at the same time: `H04` missing
`run_record.manifest.sha256` (also part of my G2 probes), `H05` record
`Evidence manifest SHA-256` not cross-checked, `H06` record `Run ID` not
cross-checked, `H08` extra non-pass subsystem ignored, `H09`
`summary.total=99` ignored, `H10` manifest vs run-record `run_id` mismatch,
and `H11` PASS rows with `-` in the verified-run SHA column. Agent-41's files
are separate and non-overlapping with mine; owner fixes should cover the union
of both gap lists (my G1-G5 plus H01-H11; overlaps: G1 ~ H01/H02, G3 ~ H03,
G5 ~ H07, and G2's second probe ~ H04 missing `run_record.manifest.sha256`).

### Documented trust limitation (observation, not counted as a gap)

* `run_record.json` is an unhashed control file and the gate does not re-run
  `device_run.py evaluate`. A one-file synthetic manifest + hand-written
  `run_record.json` yields `RELEASE_READY` exit 0 — the same shape as the
  owner's own selftest `release_ready_fixture` (selftest case 5). Recorded as
  residual risk in `observations`; recommended to cross-check a fresh
  `device_run.py evaluate` output when signing a real console run.

## Changes

New files only (no edits to `release_gate.py`, `README.md`, docs, tests or
other agents' work):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/verify_release_gate_agent35.py` | 68,555 | `4a1624b13512435499941b24624b92953cb849545d922e88dfd3505a8326d458` |
| `tools/ps4/release_gate/test_verify_release_gate_agent35.py` | 16,433 | `b3e1c1084f9d9a5a4830f012ce96d939db885d5288e9b23236c3f10ebcc908f8` |
| `analysis/release_gate/release_gate_selftest_agent35.json` | 116,051 | `0d821ba746ed503c06557910a6c4caaad8ce7c6d3c52f8d447f5b209f6dde4a2` |

`verify_release_gate_agent35.py` resolves the gate from
`origin/agent-2/p85:tools/ps4/release_gate/release_gate.py` (falling back to
`HEAD`/worktree or `--gate-file`), records ref+commit+SHA-256, runs the gate's
built-in `--selftest`, runs 31 controls + 9 hardening probes + 1 observation
(43 subprocess gate invocations incl. selftest/baseline), aggregates gaps with
recommendations, and supports strict vs `--allow-open-hardening-gaps` exit
semantics. The evidence JSON normalizes all temporary paths to `<WORK>`.

## Verification

Commands run from `C:\dgps4-a35\repo` on branch `agent-35/help-p85`
(Windows, Python 3.12.10):

```powershell
python tools\ps4\release_gate\verify_release_gate_agent35.py --repo . `
  --json-out analysis\release_gate\release_gate_selftest_agent35.json `
  --allow-open-hardening-gaps
# exit 0
# GATE SOURCE: origin/agent-2/p85 commit=21941ba2f35aac351bf7cf1c9632696402fa1878
#              sha256=a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23
# BUILTIN SELFTEST: 14/14 exit=0
# CONTROLS: 31/31 passed, 0 failed
# HARDENING GAPS: 5 open / 5 total (0/9 probes fail-closed)
# REAL-TREE BASELINE: ok=True observed=BLOCKED exit=2
# VERDICT: CONTROLS_PASS_GAPS_OPEN strict_exit=1 allow_open_gaps_exit=0

python -m unittest discover -s tools\ps4\release_gate `
  -p "test_verify_release_gate_agent35.py"
# Ran 15 tests in 12.429s — OK
# includes HarnessNegativeSelfCheck: a bogus gate that always claims
# RELEASE_READY fails >20 controls, fails the baseline, verdict CONTROLS_FAILED,
# exit 1.

python -m py_compile tools\ps4\release_gate\verify_release_gate_agent35.py `
  tools\ps4\release_gate\test_verify_release_gate_agent35.py
# exit 0
```

Probe observations recorded in
`analysis/release_gate/release_gate_selftest_agent35.json` (all expected
`BLOCKED/2`):

| Probe | Observed |
| --- | --- |
| `probe_empty_evidence_files_list` | `PENDING_CONSOLE/3`, anchored=true, verified=0 |
| `probe_empty_evidence_files_dict` | `PENDING_CONSOLE/3`, anchored=true, verified=0 |
| `probe_empty_evidence_manifest` | `PENDING_CONSOLE/3`, anchored=true, verified=0 |
| `probe_zero_file_device_run_release_ready` | `RELEASE_READY/0`, run manifest checked=0 |
| `probe_zero_file_run_manifest_sha_absent` | `RELEASE_READY/0`, run manifest checked=0 |
| `probe_unsafe_plain_component_evidence_paths` | `PENDING_CONSOLE/3` |
| `probe_dict_evidence_without_sha_missing_file` | `PENDING_CONSOLE/3` |
| `probe_evidence_manifest_wrong_schema` | `PENDING_CONSOLE/3`, verified=13 |
| `probe_record_omits_documented_fields` | `RELEASE_READY/0`, record_complete=true |

The evidence JSON was checked for temp-path leakage (`AppData`, `p85_agent35_`,
temp dir strings absent; `<WORK>` present) and for tool/gate SHA-256 matches.
`origin/agent-2/p85` was re-fetched after the run and is still `21941ba`
(same gate SHA-256 `a5e74a95…`).

### Failures / limits

* No control failed; the 9 hardening probes are intentional adversarial
  fail-open reproductions against owner gate `21941ba` (not failures of this
  harness).
* No PS4 console exists in the fleet; hardware gates are PENDING. Nothing here
  is hardware evidence.
* `p28`/`p29`/`p30`/`p34` owner branches were not yet pushed on origin at the
  time of this run; no final `analysis/release_gate/final/components.json`
  exists on `agent-2/p85`, so the owner orchestrator cannot yet produce
  `PENDING_CONSOLE`/`RELEASE_READY` on the real tree (it correctly returns
  `BLOCKED`).
* One `fleet-talk.py read` call stalled >120 s in this environment and was
  left running in the background; chat/board state was already read at session
  start.

## Handoff / Next steps

1. **Owner agent-2 (or a follow-up helper on owner files):** patch
   `tools/ps4/release_gate/release_gate.py` for G1-G5 (recommendations and exact
   functions/lines above) together with agent-41's H04-H11; then merge this
   branch (and agent-41's) and rerun
   `python tools/ps4/release_gate/verify_release_gate_agent35.py --repo . --json-out analysis/release_gate/release_gate_selftest_agent35.json --allow-open-hardening-gaps`.
   Expected after fixes: 31/31 controls, 5/5 gaps CLOSED, 9/9 probes
   fail-closed, `VERDICT: PASS`, `strict_exit=0`.
2. **p85 owner / integrator:** the final release remains **not release-ready**:
   12/12 hardware gates PENDING (0 console evidence), and the host-side final
   evidence bundle still has to be assembled (`analysis/release_gate/final/`
   with `components.json` + hash anchor) before the real tree can reach
   `PENDING_CONSOLE` (exit 3) even with this slice merged. Do not mark any
   console gate PASS without a real verified PS4 run.
3. Re-run `python -m unittest discover -s tools\ps4\release_gate -p "test_verify_release_gate_agent35.py"`
   after merge (15 tests, ~12 s) and after any gate hardening patch it will
   automatically assert gaps are CLOSED if the pinned SHA changes.

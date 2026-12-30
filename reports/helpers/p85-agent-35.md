# p85 — Independent release-gate verification and final-candidate recheck (agent-35 helper)

## Summary

HELPER slices on p85 (branch `agent-35/help-p85`, based on `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f`; first pushed at `8dc679f`). No owner
files were modified in either slice.

**Slice 1 (14:32Z, original baseline):** I independently black-box verified the
p85 owner's release-gate orchestrator at `origin/agent-2/p85` commit
`21941ba2f35aac351bf7cf1c9632696402fa1878`
(`tools/ps4/release_gate/release_gate.py`, 47,864 B, SHA-256
`a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23`). The
slice was unclaimed after agent-22 was released without delivering
`test_release_gate.py`; I took it as new files only. Delivered:
`verify_release_gate_agent35.py` (independent fixture builder + black-box CLI
verifier), `test_verify_release_gate_agent35.py` (15 unit tests) and
`analysis/release_gate/release_gate_selftest_agent35.json` (116,051 B).

Result on owner gate `21941ba`: **31/31 documented-control checks PASS**, the
owner's built-in selftest passed **14/14**, the real-tree baseline (real
`docs/ps4/release_signoff.md`, no evidence bundle) truthfully returned
**BLOCKED exit 2** with **0 PASS / 12 PENDING** gates, but **5 hardening gaps
(9/9 probes were accepted rather than rejected fail-closed)** remained open.
Two probes returned **RELEASE_READY exit 0** on fabrications: a zero-file
device run (`G2`, high) and a sign-off record missing 4 documented fields
(`G5`, medium). Cross-corroborated agent-41's H01-H11.

**Slice 2 (15:44Z resume, final candidate):** The owner hardened the gate and
delivered the final wave-5 release gate at `origin/agent-2/p85` commit
`f32138b4f01e1ce838db38ff289ba395c95d1103` (parent `df88f5dd`, where the final
gate ran; `f32138b4` adds `analysis/release_gate/final_verdict.json` +
`reports/tasks/p85.md`). I independently rechecked the final candidate from a
clean detached worktree with new deterministic tool
`tools/ps4/release_gate/final_gate_recheck_agent35.py` + 9 unit tests +
evidence `analysis/release_gate/final_gate_recheck_agent35.json` (23,602 B,
SHA-256 `ec9f21a32d0960850767635b045d09e87d12f9d4a40ce06b23af7d5b4818c12f`):
**91/91 checks PASS, verdict `TRUTHFUL_BLOCKED`, exit 0**. The owner's final
verdict is independently confirmed truthful: **BLOCKED (exit 2), NOT
release-ready, 15 blockers, 14 components = 8 PASS / 5 BLOCKED / 1 FAIL,
12/12 console gates PENDING (0 PASS / 0 FAIL)**, all 36 evidence hashes +
bytes and 37-file final-dir arithmetic verified, all owner report claim
values cross-checked against the evidence JSONs, hardened gate re-run
deterministically matches the committed verdict except
`generated_utc`/`tree.head`/`tree.branch`, and all agent-35/41 hardening gaps
are CLOSED on final gate blob `d965c945...` / file SHA-256
`ed806a66...`.

This work does not and cannot assert PS4 hardware evidence: all 12 hardware
sign-off gates remain PENDING and the release is **not release-ready** (no
console run exists; published PKG v2.0 embeds the p21 ELF and needs a v2.1
repack; p28 runtime is WIP; original parity goldens = 0; strict
no-placeholder scan = 85 findings).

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
| `tools/ps4/release_gate/final_gate_recheck_agent35.py` (slice 2) | 57,355 | `d01fc30bdc2326bcbf2af56b75c08dd4cf03695b72067471e3d3ddba94fa48a6` |
| `tools/ps4/release_gate/test_final_gate_recheck_agent35.py` (slice 2) | 8,079 | `159eaae8882f6cf0e7cf196a1465b0a51be0b9446bf071c3a48c7414b2796592` |
| `analysis/release_gate/final_gate_recheck_agent35.json` (slice 2) | 23,602 | `ec9f21a32d0960850767635b045d09e87d12f9d4a40ce06b23af7d5b4818c12f` |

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

## Follow-up: final-candidate evidence recheck (slice 2, `f32138b4`)

### What was independently reproduced

- Clean detached worktree of `origin/agent-2/p85` @
  `f32138b4f01e1ce838db38ff289ba395c95d1103`.
- Pinned hashes verified on disk:
  - `release_gate.py` 63,255 B, git blob
    `d965c945c85f1ff7c23aa379c4c22e51c6ded999`, file SHA-256
    `ed806a66007abdd20c0c13560d137b9e1782371e8110bc5c3e500d6370d4adcc`.
  - `analysis/release_gate/final_verdict.json` 25,856 B, SHA-256
    `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`.
  - `analysis/release_gate/final/components.json` SHA-256
    `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`;
    `evidence_manifest.json` SHA-256
    `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`;
    `docs/ps4/release_signoff.md` SHA-256
    `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`.
- Final evidence bundle: 37 files / 1,085,944 B = 36 manifest files
  (1,080,011 B, all 36 SHA-256 + byte sizes match, includes `components.json`)
  + `evidence_manifest.json` (5,933 B). `final_verdict.json` is at
  `analysis/release_gate/final_verdict.json` outside `final/`. No missing,
  extra, duplicate, traversal or mismatched entry.
- `components.json`: 13 components, expected statuses (6 PASS / 5 BLOCKED /
  1 FAIL), 35 `evidence_files` exactly match manifest hashes; every component
  evidence path exists and matches its pinned SHA-256; `components.json`
  omits no required component and `evidence_integrity` is added by the gate as
  the 14th component.
- `final_verdict.json`: `verdict.status=BLOCKED`, `exit_code=2`,
  `release_ready=false`, `host_checks_passed=false`, 15 blockers, 12
  `console_pending` keys, `console_gates` 0 PASS / 12 PENDING / 0 FAIL, all 12
  rows PENDING. All 14 component statuses = 8 PASS / 5 BLOCKED / 1 FAIL;
  `evidence_integrity=PASS` with `anchored=true` and all 36 verified hashes
  matching disk. `docs/ps4/release_signoff.md` has 12 numbered gate rows all
  PENDING.
- Live gate re-run on the candidate tree: `release_gate.py --root .
  --evidence-dir analysis/release_gate/final --tree-label "agent-2/p85 final
  candidate" --json-out <tmp> --quiet` → **exit 2**, `BLOCKED`, 15 blockers;
  normalized JSON (ignoring `generated_utc`, `tree.head`, `tree.branch`) is
  **byte-for-byte equal** to the committed `final_verdict.json` (diff paths =
  exactly `['/generated_utc', '/tree/branch', '/tree/head']`).
- Owner selftest: `python tools\ps4\release_gate\release_gate.py --selftest` →
  `SELFTEST 27/27 checks passed`, exit 0.
- Agent-41 independent suite on the final gate (strict-hardened):
  `selftest=3/3 contract=51/51 hardening_gaps=0/11`, `CONTRACT_OK`,
  `HARDENED_OK`, exit 0, gate SHA `ed806a66...` (the committed
  `release_gate_audit_agent41.json` is the pre-hardening baseline on
  `a5e74a95...` with 11 gaps, correctly superseded).
- Agent-35 verifier on the final gate: `31/31` controls, `9/9` probes
  fail-closed, `5/5` previously-open G1-G5 gaps CLOSED, `gaps_open=0`,
  `baseline=BLOCKED/2`, `verdict=PASS strict_exit=0`, exit 0, gate SHA
  `ed806a66...` (the committed `release_gate_selftest_agent35.json` is the
  pre-hardening baseline on `a5e74a95...` with 5 gaps, correctly superseded).
- Agent-35 unit tests in candidate tree: `Ran 15 tests`, `OK (skipped=1)`
  (the skipped test is the stale pinned-baseline gap assertion keyed to old
  gate SHA `a5e74a95...`); exit 0.
- Cited repo suites independently re-run in candidate tree: p34 `Ran 47 tests
  OK`, agent-51 live-release `Ran 17 tests OK`, agent-56 bundle `Ran 11 tests
  OK`.

### Owner claim values cross-checked against committed evidence JSONs
(all 91 audit checks passed; key extracted values):

| Evidence / claim | Verified value |
| --- | --- |
| Clean host build / ctest / tests | build exit 0, 467 steps; ctest 144/144 passed, 0 failed (log contains `100% tests passed, 0 tests failed out of 144`); p34 47 tests OK; agent-51 17 tests OK; agent-56 11 tests OK; `validate_repo --quick` 22 pass / 2 FAIL / 13 skip (both fails are pre-existing `repo-hygiene-audit` + `repo-hygiene-tests`) |
| Live 109 release assets (agent-51) | 88/88 checks OK, exit 3 `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`; 109 assets / 5,139,400,208 B; joined PKG v2 SHA-256 `9fa31ab5...4866`, 2,574,843,904 B, magic `7f434e54`, `match=true`; PkgTool 28 OK / 0 FAIL; extract staging 106/106 matched, mismatches `[]`; eboot SHA-256 `b4efa12f...353f`, 3,142,016 B |
| Embedded runtime blocker | Published PKG embeds ELF `796913c1...a92c` (4,212,768 B, p21 GNM-ON, no p29 markers, no p28 runtime) → `repack_required=true`, `published_pkg_contains_final_p29_p28_runtime=false`; p28 tip `20ad5406`, p29 tip `719e5cba`, p21 tip `b86008d6` |
| Bundle v2 (agent-56) | 24/24 checks PASS, exit 0; 102 assets / 2,564,463,802 B; payload 2,563,189,791 B / 2,681 entries; payload validator OK; 47 font-atlas pages; 5 config entries |
| p30 reference verify | 37/37 PASS, 0 errors, entries 2681, loose 85, packs 10, `SHA256SUMS` `294a0307...c9c8` |
| Parity vs original | p14 manifest sources `original=0, synthetic=6`; p52 only synthetic fixtures, truth string explicitly says no real original-vs-port frame pairs; truth verdict `BASELINE_COMPLETE_BLOCKED_NOT_RELEASE_READY`, parity `NOT_DEMONSTRATED` |
| Strict no-placeholder | summary strict `FAIL`: rules 10/10, blockers 44, warnings 41, findings 85, files scanned 213; independent recount of findings confirms 44/41/85 |
| Signoff truth gate | `truth_gate.json` verdict `pending` exit 3, doc_counts pass 0 / pending 12 / fail 0, `verified_passes=0`, truth errors 0, static markers full+covered, device selftest 116/116; 12 rows PENDING |
| Device evaluator evidence | agent-26 evidence 39/39, selftest 116/116, gaps_open `[]`, hardware 0 PASS / 12 PENDING / 0 FAIL; agent-58 46/46; agent-16 negatives 44/44, gaps_found 0, synthetic=true, hardware_evidence_claimed=false; `device_selftest.txt` contains `SELFTEST 116/116 checks passed` |
| `device_evaluator_gate_final.json` nuance | Fresh gate runner is 37/39 with 2 failed truth-state assertions (`hardware_evidence_inventory_zero_real_runs`, `packaged_entry_missing_console_gate_markers`), selftest 116/116, gaps_open `[]`, hardware 0/12/0. These two failures are disclosed in the owner report and are consistent with the BLOCKED verdict — the PASS label covers offline machinery, NOT console acceptance; no PASS is fabricated |
| p29 / p31 / p34 / p36 / pipeline | p29 `PASS_WITH_PENDING` exit 0 (5 PASS / 0 FAIL / 1 PENDING); p31 `VERIFIED_TRUTHFUL` errors 0, warning list length 1 (formatting), 12/12 gates PENDING; p34 recheck SHA-256 `c36220d8...59e` byte-identical to committed `analysis/perf/p34_optimization.json`; p36 selftest 116/116, probe self-test 18/18; pipeline preflight `PREFLIGHT_PASS_REAL_V2_RELEASE_PENDING` 8/8 checks (fixture scale only, real repack not done) |
| p28 / docs claims / gap register | p28 audit `BLOCKED` (tip `20ad5406`, no report, modules absent from candidate tree, 4 blockers); docs_claims `BLOCKED` (66 items: 37 partial, 9 resolved_on_branch, 7 limitation, 6 hardware_pending, 7 still_open; console 0/12); gaps reconciliation 15/15 subsystems, 66/66 items, 8/8 blockers, dispositions 6/37/9/7/7 = 66 |

### Final release-readiness verdict from this recheck

**TRUTHFUL_BLOCKED — NOT release-ready.** The owner's final gate verdict is
accurate and fail-closed; no PASS is inflated and no console gate is claimed.
The 15 blockers stand: (1) PKG v2.0 embeds p21 ELF → v2.1 repack required;
(2) 0/12 console gates PENDING; (3-4) parity has 0 original goldens and p14 is
unmerged; (5) 85 strict no-placeholder findings (44 blockers + 41 warnings);
(6-9) p28 runtime WIP/unwired and absent from candidate tree; (10-11) p30
v2.1 repack + branch unmerged; (12-15) docs/register reconciliation
branch-local, 0/12 console gates, parity/no-placeholder unmet.

### Slice 2 commands run (from `C:\dgps4-a35\repo`, Python 3.12.10)

```powershell
# detached clean worktree of owner final candidate (never touches branches)
git worktree add --detach C:\Users\RDP\AppData\Local\Temp\opencode\p85final origin/agent-2/p85

python tools\ps4\release_gate\final_gate_recheck_agent35.py `
  --root C:\Users\RDP\AppData\Local\Temp\opencode\p85final `
  --json-out analysis\release_gate\final_gate_recheck_agent35.json --quiet
# RECHECK 91/91 checks passed, 0 failed; verdict=TRUTHFUL_BLOCKED release_ready=False console=0/12 PENDING
# exit 0; evidence sha256 ec9f21a32d0960850767635b045d09e87d12f9d4a40ce06b23af7d5b4818c12f (23,602 B)

python -m unittest tools.ps4.release_gate.test_final_gate_recheck_agent35 -v
# Ran 9 tests — OK (with DG_P85_CANDIDATE_ROOT set the optional candidate-tree test also ran and passed)

# direct gate reproduction
python tools\ps4\release_gate\release_gate.py --selftest                  # SELFTEST 27/27, exit 0
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final `
  --tree-label "agent-2/p85 final candidate" --json-out <tmp>\repro.json --quiet  # exit 2 BLOCKED
# normalized verdict equal to committed final_verdict.json; only /generated_utc,/tree/branch,/tree/head differ
```

## Handoff / Next steps

1. **p85 owner / integrator:** slice 1 follow-up is complete — the owner's
   hardened gate at `f32138b4` (blob `d965c945...`) closes G1-G5 and agent-41
   H01-H11 (agent-35 5/5 + agent-41 0/11 verified live in this recheck). Merge
   this helper branch (additive files only); the final release gate remains
   **truthful BLOCKED**, no re-run can reach `PENDING_CONSOLE`/`RELEASE_READY`
   until the 15 blockers close and a real PS4 console run exists.
2. **Next work for blockers (owner/coordinator):** v2.1 repack with final
   p29+p28 runtime ELF (p28 owner branch currently WIP `20ad5406`, no report;
   p29 `719e5cba` has markers); ingest real original capture goldens into p14
   (`--require-original`); reduce strict no-placeholder findings to 0 or an
   approved allowlist; reconcile canonical docs/register on main; then rerun
   `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir
   analysis\release_gate\final --json-out <new>` and re-run
   `final_gate_recheck_agent35.py --root <new tree> --allow-other-head` (update
   pinned hashes for a new candidate).
3. **PS4 hardware:** all 12 console gates require a real GoldHEN run with a
   verified evidence manifest + complete 12-field sign-off record; never mark
   any console gate PASS without console evidence. No hardware evidence exists
   in this workspace or candidate tree.
4. **Re-verification commands after merge:** `python -m unittest
   tools.ps4.release_gate.test_verify_release_gate_agent35` (15 tests) and
   `python -m unittest tools.ps4.release_gate.test_final_gate_recheck_agent35`
   (9 tests); re-run the full recheck tool only against a detached worktree of
   the exact candidate commit.

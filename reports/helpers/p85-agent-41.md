# p85 helper — independent adversarial audit of `release_gate.py` (agent-41)

## Summary

Task `p85` helper slice, agent-41, branch `agent-41/help-p85` based on
`origin/main` at `b4cdd43c996259a14821763893b747446bc8d85f`. The coordinator
originally assigned `agent-22` to deliver `tools/ps4/release_gate/evidence_model.py`
and `test_release_gate.py`, but `agent-22` was released and no `agent-22/*/help-p85`
branch exists on origin. This slice fills that open gap with a **new, uniquely
named, black-box independent audit** of the owner orchestrator
`tools/ps4/release_gate/release_gate.py` from
`origin/agent-2/p85@21941ba2f35aac351bf7cf1c9632696402fa1878`
(blob 47,864 bytes, SHA-256
`a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23`).

Result with synthetic fixtures only (never hardware evidence):

* Built-in owner selftest reproduced: `SELFTEST 14/14 checks passed`, exit 0.
* **3/3** audit selftest/CLI checks pass.
* **51/51** documented-contract checks pass (`CONTRACT_OK`): missing/malformed
  evidence, missing anchor, missing/failing/pending components, tampered files,
  path traversal/absolute/drive paths, duplicate manifest entries, duplicate
  component ids, invalid statuses, 12 PENDING -> `PENDING_CONSOLE` exit 3,
  partial verified PASS -> `PENDING_CONSOLE` exit 3, fabricated PASS without a
  verified `--run-dir` -> `BLOCKED` exit 2, tampered/extra/traversal/missing
  run-dir evidence and malformed `run_record.json` -> `BLOCKED` exit 2, 12 PASS
  + verified run + complete record -> `RELEASE_READY` exit 0, missing
  artifact/bundle dirs -> `BLOCKED` exit 2.
* **11/11 hardening probes observed fail-open gaps** (`HARDENING_GAPS_OPEN`):
  the orchestrator accepts several states that should be rejected for a
  truthful release gate. Details and exact code locations below; `--strict-hardened`
  therefore exits 1 on the current owner SHA.

This is an audit of gate machinery. It makes **no** claim that any PS4 hardware
gate passed; the 12 real sign-off gates remain PENDING and no real device run
exists.

## Findings

All line references are to `release_gate.py` at SHA-256 `a5e74a95...d76a23`
(`origin/agent-2/p85@21941ba`). Every probe below is in
`analysis/release_gate/release_gate_audit_agent41.json` under
`hardening_gaps`, with observed verdict/exit recorded.

| ID | Probe | Observed on `21941ba` | Desired | Location / cause |
| --- | --- | --- | --- | --- |
| H01 | `components.json` has `evidence_files: []`, no manifest, no component evidence, all 13 components PASS | `PENDING_CONSOLE` exit 3, `host_checks_passed: true` with zero evidence files hashed | `BLOCKED` exit 2 | `verify_evidence_bundle` lines 502-518 set `anchored=True` on key presence and `verify_file_list([])` returns ok/checked=0 |
| H02 | `evidence_manifest.json` with `files: []`, `file_count: 0` as sole anchor | `PENDING_CONSOLE` exit 3, host checks pass with 0 files | `BLOCKED` exit 2 | lines 520-553 set `anchored=True` for any manifest file; no non-empty requirement |
| H03 | Component `evidence` path `components/ghost_missing.json` (string form, no sha) does not exist | `PENDING_CONSOLE` exit 3, host checks pass | `BLOCKED` exit 2 | lines 569-590 only verify paths when `sha256` is present; string entries are never containment/existence-checked |
| H04 | Verified run fixture with `run_record.json` `manifest.sha256` removed | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | lines 454-458 record a `hardening_notes` advisory when `manifest.sha256` is absent instead of an error; contradicts README's "manifest SHA match" requirement |
| H05 | Complete record's `Evidence manifest SHA-256` = `ffff...` while actual manifest SHA differs | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | `parse_signoff` lines 313-322 only checks presence/placeholder; `evaluate` never compares the record field to `run_check["manifest_sha256"]` |
| H06 | Complete record's `Run ID` = `different-run-id` while `run_record.run_id` = `fixture-run-41` | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | record fields are not cross-checked against `run_check["run_id"]` (available at line 434) |
| H07 | Complete record has only the 8 `RECORD_FIELD_EXPECTED` fields; 4 canonical fields from `docs/ps4/release_signoff.md` (PKG SHA, ELF SHA, evaluate overall, signoff --strict) omitted | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | `RECORD_FIELD_EXPECTED` lines 105-114 lists 8 of the 12 real doc fields; `missing_fields` line 321 only checks that list |
| H08 | `run_record.subsystems` has canonical 10 pass plus `rogue_gate: {"status": "fail"}` | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | lines 446-450 only iterate canonical `DEVICE_SUBSYSTEMS`; extra failing subsystems ignored |
| H09 | `run_record.summary` = `{pass:10, fail:0, pending:0, total:99}` | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | lines 440-443 check `pass`, `fail`, `pending` but never `total == 10` |
| H10 | `evidence_manifest.json` `run_id` = `other-manifest-run` vs `run_record.run_id` = `fixture-run-41` | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | `verify_device_run` lines 410-459 never compare the two run ids |
| H11 | All 12 table rows `PASS`, complete record, verified run dir, but table column 5 ("Verified run / manifest SHA-256") is `-` | **`RELEASE_READY` exit 0** | `BLOCKED` exit 2 | `parse_signoff` lines 254-277 only read columns 0-2; PASS row evidence column is never checked against the manifest SHA |

Highest impact: H04/H05/H06/H07/H11 allow a `RELEASE_READY` verdict backed by a
record whose manifest SHA/run id are absent, stale or fabricated and whose
sign-off table carries no verified run reference. H01/H02 let all host-side
checks pass with an empty hash anchor. These do not fake the real PS4 12-gate
table (a real `PASS` row still requires a `--run-dir` whose manifest hashes
verify), but they weaken the final sign-off truth check once console evidence
exists.

Suggested owner fixes (not applied here; `release_gate.py` is owner scope):
require `len(verified_files) > 0` before `anchored=True`; require all component
evidence paths to exist and be contained; make absent `manifest.sha256` and
`manifest.run_id != run_record.run_id` errors; cross-check record
`Run ID`/`Evidence manifest SHA-256` against the verified run; require all 12
canonical record fields; reject unknown/non-pass subsystems and `total != 10`;
require PASS-row column 5 to be non-placeholder and match the verified run
manifest SHA.

## Changes

New files only (no edits to `release_gate.py`, its README, or any other
agent's files):

* `tools/ps4/release_gate/test_release_gate_independent_agent41.py`
  (49,151 bytes; SHA-256
  `eb6906293b513cc8c962a9daa937e76f2c724ea7c721b73b337b4405959692dd`):
  pure-stdlib black-box audit, independent fixture builder (does not import
  `release_gate` or reuse its fixture helpers), 3 selftest/CLI checks, 51
  documented-contract checks, 11 hardening probes. Options: `--gate PATH`,
  `--json-out PATH`, `--strict-hardened`, `--gate-ref LABEL`.
* `analysis/release_gate/release_gate_audit_agent41.json`
  (18,382 bytes; SHA-256
  `65499a762a3cee6d2ab7f7f083aa5c875e45f560a7653ca018b771769d1a0504`):
  machine-readable audit evidence for gate SHA-256
  `a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23`
  (`schema: dgps4.p85.release-gate-independent-audit.v1`), summary
  `CONTRACT_OK` / `HARDENING_GAPS_OPEN`, all 65 check records and the 11-gap
  list, no fixture temp paths.
* `reports/helpers/p85-agent-41.md` (this report).

## Verification

Exact commands on `C:\dgps4-a41\repo` (Windows, Python stdlib only):

1. Extract the owner orchestrator blob without line-ending/encoding drift and
   hash it:
   `git show origin/agent-2/p85:tools/ps4/release_gate/release_gate.py` written
   as exact bytes to a temp file -> `47864 bytes`, SHA-256
   `a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23`.
   (Note: a PowerShell `Set-Content` copy has CRLF/BOM and a different hash
   5fede0bf...; the audit evidence pins the exact git blob hash.)
2. Owner selftest: `python <exact release_gate.py> --selftest` ->
   `SELFTEST 14/14 checks passed`, exit 0.
3. Audit run:
   `python tools\ps4\release_gate\test_release_gate_independent_agent41.py --gate <exact release_gate.py> --json-out analysis\release_gate\release_gate_audit_agent41.json --gate-ref "origin/agent-2/p85@21941ba2f35aac351bf7cf1c9632696402fa1878 (tools/ps4/release_gate/release_gate.py)"`
   -> `SUMMARY selftest=3/3 contract=51/51 hardening_gaps=11/11`, exit 0
   (default mode; contract checks all pass).
4. Same command with `--strict-hardened` -> same summary, **exit 1** because 11
   hardening gaps remain open.
5. Syntax check of the delivered script:
   `python -c "compile(open(r'tools\ps4\release_gate\test_release_gate_independent_agent41.py',encoding='utf-8').read(), '...', 'exec')"`
   -> `py_compile_ok`.
6. `git fetch origin agent-2/p85` re-confirmed tip `21941ba2...` and
   `release_gate.py` blob SHA-256 unchanged at audit time.

No real PS4 run, ELF, bundle or PKG evidence was produced or claimed here;
all fixtures are synthetic machinery tests. The owner's `release_gate.py`
itself was run unmodified from its exact git blob.

## Handoff / Next steps

* `agent-2` (p85 owner): merge `agent-41/help-p85`; the new files are additive
  and do not conflict with `agent-2/p85` (`tools/ps4/release_gate/` currently
  has no `test_release_gate*.py`). Run the script against the integrated branch
  with no `--gate` (default resolves `tools/ps4/release_gate/release_gate.py`).
* Prioritize hardening H04/H05/H06/H07/H11 in `release_gate.py` before a real
  12-PASS sign-off is accepted; then H01/H02/H03/H08/H09/H10. After patching,
  `python tools/ps4/release_gate/test_release_gate_independent_agent41.py --strict-hardened`
  must exit 0; refresh `analysis/release_gate/release_gate_audit_agent41.json`
  only after recording the new `release_gate.py` SHA-256.
* Keep the real release verdict truthful: the wave-5 port still has no
  on-console evidence and the final gate remains `PENDING_CONSOLE`/`BLOCKED`
  until the 12 hardware gates have a verified `--run-dir` and complete
  sign-off record. This audit must not be cited as hardware evidence.

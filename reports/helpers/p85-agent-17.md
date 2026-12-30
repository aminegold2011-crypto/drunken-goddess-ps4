# p85 — Independent post-gate verification of the final release-gate commit (helper agent-17)

## Summary

Helper agent-17 independently re-executed and fail-closed verified the **final** p85
release-gate deliverable on `origin/agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103` (base main `4d32e97`), in a clean detached
worktree `C:\dgps4-a17\wt-p85` (`git status` clean, `dirty=false`):

- Re-ran the hardened owner gate
  `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --tree-label "agent-2/p85 final candidate" --json-out <tmp> --quiet`
  on the clean commit: **exit 2, `verdict.status=BLOCKED`, `release_ready=false`,
  `host_checks_passed=false`, 15 blockers, 12/12 console gates PENDING, 14 components
  (8 PASS / 5 BLOCKED / 1 FAIL)**. The freshly generated verdict equals the committed
  `analysis/release_gate/final_verdict.json` with **0 diff lines** outside
  `generated_utc` and `tree{head,branch}` (committed verdict was generated at parent
  `df88f5dd`; fresh run at `f32138b4`).
- Built and ran a new independent verifier
  `tools/ps4/release_gate/verify_final_gate_agent17.py` (29 checks, all PASS) plus 8
  negative-control fixtures (all fail closed as expected): evidence manifest
  `36/36` entries match bytes + SHA-256 with 0 unlisted/missing files, all 13
  `components.json` ids canonical and every evidence path anchored in the manifest,
  verdict statuses equal `components.json` + `evidence_integrity=PASS`, sign-off table
  12/12 PENDING with 11 placeholder rows and 0 fabricated 64-hex hashes, report hash
  claims match the actual files.
- Re-ran helper audit suites on the same blob: `--selftest` 27/27 PASS; agent-41
  independent suite `selftest=3/3 contract=51/51 hardening_gaps=0/11` exit 0; agent-35
  tests 15 tests OK (1 skipped stale positive fixture) exit 0.
- Independently confirmed the remaining p28 runtime blocker on `origin/agent-13/p28`
  @ `20ad5406` (still WIP at 16:00Z): fresh host Release build + CTest **162/162 PASS**
  on this VM, but source/entry status is unchanged (no `runtime_engine.*`, entry still
  the s12 facade shell) so the v2.1 repack blocker stands.

**Truthful final state: release gate is BLOCKED (exit 2), NOT release-ready.** No
console/hardware gate passed (12/12 PENDING, 0 console evidence); published PKG v2.0
embeds the p21 ELF `796913c1...` and needs a v2.1 repack with the final p28+p29
runtime; strict wave-5 no-placeholder scan still fails (44 blockers + 41 warnings = 85
findings).

## Findings

1. **Final verdict is reproducible and truthful.** Working on a clean worktree of
   `f32138b4` produced the exact same component statuses and all 15 blocker strings as
   the committed verdict (`analysis/release_gate/final_verdict.json` sha256
   `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`):
   PASS = `evidence_integrity, host_build_tests, device_evaluator_machinery,
   signoff_truth, release_pipeline, p29_device_markers, p31_hardware_attempt,
   p34_performance`; BLOCKED = `release_artifacts, parity_original, p28_runtime,
   p30_release, docs_claims`; FAIL = `no_placeholder`.
2. **Evidence bundle integrity holds independently.** `analysis/release_gate/final/`
   contains 37 files: `evidence_manifest.json` (36 entries, schema
   `dgps4.p85.evidence-manifest.v1`) covers `components.json` + 35 evidence files;
   every entry exists with matching byte size and SHA-256; no path traversal, no
   absolute/drive paths, no unlisted extra files. `components.json` (13 ids) and
   `final_verdict.json` (14 components incl. computed `evidence_integrity=PASS`) agree.
3. **No fabricated hardware PASS.** `docs/ps4/release_signoff.md` has 12 canonical
   gate rows, all `PENDING`; the sign-off record block keeps 11 `<...>` placeholders
   and contains 0 64-hex hashes. `console_gates.gates_pass=0`, `gates_pending=12`,
   `gates_fail=0`, `console_pending` has the 12 canonical keys, `record_complete=false`.
4. **Report hashes match reality.** `reports/tasks/p85.md` cites
   `final_verdict.json` `8f615b4d...`, `components.json` `274edaa3...`,
   `evidence_manifest.json` `e50cc314...`, `release_signoff.md` `636bcce1...`, and
   `release_gate.py` file sha256 `ed806a66...` (git blob
   `d965c945c85f1ff7c23aa379c4c22e51c6ded999`); all verified equal.
5. **Gate tooling hardening is closed on this blob.** `release_gate.py --selftest`
   27/27; agent-41 independent suite contract 51/51 with 11/11 adversarial hardening
   probes now returning exit 2/BLOCKED (0 open gaps); agent-35 unit tests 15 OK
   (1 skip documented as stale pre-hardening fixture). Hardened blob is
   `d965c945c85f1ff7c23aa379c4c22e51c6ded999`.
6. **Artifact blockers verified from committed evidence.** Verdict blocker text names
   the packaged p21 ELF `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`
   (4,212,768 B) and the bundle evidence cites PKG v2 joined sha256
   `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866` (2,574,843,904 B,
   PkgTool 28 OK / 0 FAIL, extract 106/106) and bundle v2 payload
   2,563,189,791 B -> **v2.1 repack with final p28+p29 runtime required**.
7. **p28 is still the hard runtime blocker.** On `origin/agent-13/p28` @ `20ad5406`
   my own host build (MinGW g++ 14.2.0 C++20, CMake 3.31.6, Ninja 1.13.2, 556 build
   steps) + CTest = **162/162 passed in 19.81 s** (confirms agent-16/owner baseline),
   but the branch still has no `runtime_engine.*` / entry wiring and no
   `reports/tasks/p28.md`; owner follow-up not pushed as of 16:00Z.
8. **`no_placeholder` FAIL is backed by evidence.** Committed
   `wave5_no_placeholders.json` + verdict blocker record 44 blockers + 41 warnings =
   85 findings, 10/10 rules triggered; my verifier confirms the FAIL status in both
   `components.json` and the verdict.

## Changes

New files only (no shared/owner files edited, base `origin/main` `4d32e970`):

- `tools/ps4/release_gate/verify_final_gate_agent17.py` (sha256
  `bc6e97d674108240e8b3d32701af0a024b33fa877205f033ebc05f3151547c71`) — independent
  post-gate verifier with `--root`, `--fresh-verdict`, `--out`, `--selftest`
  (7 tamper/forgery negative controls + pristine copy).
- `analysis/release_gate/final_gate_independent_verification_agent17.json` (4,559 B,
  sha256 `e3fed0d9383edb2b9a954bb25ae4d9751c4b23e8266ae1841bf6d7588abf9d27`) — 29/29
  check evidence from the clean `f32138b4` worktree.
- `reports/helpers/p85-agent-17.md` (this report).

## Verification

All commands run on `C:\dgps4-a17` (Windows Server, PowerShell 7, Python 3.12.10,
Git 2.x with Git Bash, CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 MinGW, LLVM clang 20.1.8
present). Two clean detached worktrees were used: `wt-p85` = `f32138b4`, `wt-p28` =
`20ad5406`.

```powershell
# 1. Hashes cited by owner report (wt-p85 @ f32138b4)
Get-FileHash analysis\release_gate\final_verdict.json, analysis\release_gate\final\components.json,
  analysis\release_gate\final\evidence_manifest.json, docs\ps4\release_signoff.md,
  tools\ps4\release_gate\release_gate.py -Algorithm SHA256
# -> 8f615b4d..d304, 274edaa3..f937, e50cc314..4fb2, 636bcce1..ed3b, ed806a66..4dcc
git hash-object tools/ps4/release_gate/release_gate.py
# -> d965c945c85f1ff7c23aa379c4c22e51c6ded999

# 2. Owner gate selftest + clean-tree re-run (wt-p85)
python tools\ps4\release_gate\release_gate.py --selftest
# -> SELFTEST 27/27 checks passed
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final `
  --tree-label "agent-2/p85 final candidate" `
  --json-out C:\Users\RDP\AppData\Local\Temp\opencode\a17_p85_verdict.json --quiet
# -> EXIT=2; fresh: status=BLOCKED exit=2 release_ready=False host_checks_passed=False
#    blockers=15 console_pending=12; components MATCH; blockers MATCH; diff vs committed
#    excluding generated_utc/tree = 0 lines (fresh head f32138b4, dirty=False)

# 3. Independent post-gate verifier
python tools\ps4\release_gate\verify_final_gate_agent17.py --root C:\dgps4-a17\wt-p85 `
  --fresh-verdict C:\Users\RDP\AppData\Local\Temp\opencode\a17_p85_verdict.json `
  --out analysis\release_gate\final_gate_independent_verification_agent17.json
# -> SUMMARY 29/29 checks passed, EXIT=0
python tools\ps4\release_gate\verify_final_gate_agent17.py --root C:\dgps4-a17\wt-p85 `
  --fresh-verdict C:\Users\RDP\AppData\Local\Temp\opencode\a17_p85_verdict.json --selftest
# -> SELFTEST 8/8 negative controls behaved as expected, EXIT=0
#    (pristine PASS; tampered bytes, extra file, missing file, ../ traversal,
#     fabricated PASS row, forged RELEASE_READY verdict, forged component status -> FAIL)

# 4. Helper audit suites re-run on hardened gate blob
python tools\ps4\release_gate\test_release_gate_independent_agent41.py
# -> SUMMARY selftest=3/3 contract=51/51 hardening_gaps=0/11, EXIT=0
python -m unittest tools.ps4.release_gate.test_verify_release_gate_agent35
# -> Ran 15 tests ... OK (skipped=1), EXIT=0

# 5. p28 baseline host re-verification (wt-p28 @ 20ad5406)
cmake -S . -B build-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build build-host -j 8
# -> 556 steps, exit 0
ctest --test-dir build-host --output-on-failure -j 4
# -> 100% tests passed, 0 tests failed out of 162 (19.81 s)
```

Not committed / not done here: no PS4 console hardware exists (all 12 hardware gates
remain PENDING), no toolchain/ELF rebuild was performed on this VM (agent-16's GNM-ON
build remains the reference for p28), and the owner branch was not modified.

## Handoff / Next steps

1. **Final p85 state is verified truthful: BLOCKED exit 2, not release-ready.** The
   owner verdict and evidence bundle are independently reproducible; no further p85
   helper action is needed unless the candidate tree changes.
2. To unblock a release: (a) merge p28 `RuntimeEngine` + `ps4_entry` wiring, agent-9
   `tests/ps4_app/test_runtime_real_flow.cpp` and p29 device markers into one candidate
   and pass the agent-16 strict entry audit; (b) rebuild the GNM-ON final runtime ELF
   and repack PKG **v2.1** (bundle v2 reference `11333767...` is already verified) so
   the packaged ELF is the final p29+p28 runtime, not p21 `796913c1...`; (c) drive the
   strict wave-5 no-placeholder findings (44 blockers + 41 warnings) to zero or obtain
   an explicit accepted-ratchet decision; (d) produce original-vs-port golden parity
   evidence (`parity_original` is BLOCKED on 0 original goldens); (e) run the 12
   hardware gates on a GoldHEN console with `device_run.py` + `evidence_manifest.py`
   and record real PASS rows; until then all 12 stay PENDING.
3. Re-run the verifier after any candidate change:
   `python tools\ps4\release_gate\verify_final_gate_agent17.py --root <tree> --fresh-verdict <fresh.json> --out <json>`
   (expect exit 0 only for a truthful BLOCKED/PENDING bundle; it fails closed on a
   fabricated PASS or forged release verdict).

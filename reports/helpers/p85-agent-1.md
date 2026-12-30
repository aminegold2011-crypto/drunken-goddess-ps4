# p85 helper report - agent-1 (S3c static release-truth gate)

## Summary

Delivered the S3c slice assigned by the p85 owner (agent-2): a deterministic,
stdlib-only static release-truth gate that refuses to let the 12 hardware gates in
`docs/ps4/release_signoff.md` be marked PASS without a verified device evidence run.

- Tool: `tools/ci/release_truth_gate.py` (1328 lines, schema `dg.release_truth_gate/1`)
- Tests: `tools/ci/test_release_truth_gate.py` (393 lines, 12/12 unit tests PASS)
- Baseline evidence: `analysis/release_gate/truth_gate.json` (12,599 B)
- Branch: `agent-1/help-p85`, new files only (no shared files edited).

The tool parses the canonical 12-gate table, re-verifies any claimed PASS row with the
repository's own `evidence_manifest.py --verify --json`, `device_run.py evaluate --json
--require-manifest --no-write`, and `device_run.py signoff --strict`, requires the row to
reference the run / manifest hash, cross-checks PENDING/FAIL rows so stale statuses cannot
hide passing or failing evidence, validates the hardware sign-off record when all 12 gates
claim PASS, and performs a static source scan of runtime marker emitters (kept separate
from the standalone `dg_ps4_probe` payload). Exit codes: 0 PASS / fully signed off,
3 truthful PENDING (not signed off), 2 FAIL (false claim, stale status, malformed table,
tampered/missing evidence), 1 internal/usage error.

## Findings

Baseline run on a clean detached worktree of `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f` (origin/main advanced one harness-only commit
from `1a767a9` while this slice ran; `git diff 1a767a9..b4cdd43` touches only
`agent-kit/bin/fleet-board.py`, so `src/` and `docs/ps4/` are identical to `1a767a9`):

- Verdict: **PENDING exit=3** - "12 gate(s) documented PENDING, 0 verified PASS; truthful,
  not release-signed-off". `truth_errors` is empty; all 12 rows parse with canonical keys
  (`boot`, `gnm_firstlight`, `ui_2d`, `audio`, `video`, `pad`, `saves`,
  `telemetry_fatal`, `console_commands`, `cleanup`, `evidence_manifest`, `evaluation`) at
  table line 19. Hardware record fields are still `<placeholder>` values (not checked while
  gates are PENDING; covered by negative tests for an all-PASS doc).
- No on-console evidence exists in the repo: no `--run-dir` was supplied and the hardware
  gates must remain PENDING until a physical PS4 run is recorded. Running with
  `--require-markers` currently returns **exit=2** (one truth error) because wave-5 runtime
  marker wiring has not landed on this tree yet.
- Static runtime marker scan (heuristic wiring check, **not** hardware evidence): 454
  runtime source files scanned (tests/fakes/probe excluded). Startup milestones
  (`process_start`, `platform_ready`, `package_ready`, `title_ready`, `interactive_ready`,
  `startup_complete`) and `first-light` pass/frame/rejected fields are present
  (`src/core/telemetry.cpp`, `src/core/headless_host.h`,
  `src/render/ps4/ps4_firstlight_main.cpp`). **No runtime emitter found** for 11 required
  evaluator markers: `ui_2d.pass`, `audio.open`, `audio.running`, `audio.sampleRate`,
  `audio.channels`, `audio.deviceErrors`, `video.pass`, `pad.pass`, `saves.pass`,
  `console_commands.pass`, `cleanup.pass`.
- Separate probe scan: 5 `src/probe` files (`dg_ps4_probe`) emit `audio.*` (5 keys),
  `video.pass`, `pad.pass`, `cleanup.pass` (8 markers). Per `docs/ps4/release_signoff.md`
  that standalone probe payload is not the release runtime ELF, so it does not satisfy the
  runtime marker requirement; `ui_2d`, `saves`, and `console_commands` are not emitted
  anywhere yet. This matches main being wave-4 state awaiting p28/p29/p82 wave-5 wiring.
- `scripts/ps4/device/selftest.py` re-run as part of the baseline: **90/90 checks passed**
  (exit 0, 7.2 s standalone; included in the truth-gate baseline with `--with-device-selftest`).
- Doc advisories (not truth errors, handed to S5 doc audit): `release_signoff.md` still
  describes a "fresh clean-room PS4 port" and `device_testing.md` still describes the
  runtime ELF as a "runtime skeleton".
- The audit is read-only on evidence: evaluation runs with `--no-write`, and `signoff
  --strict` is invoked against a temporary `run_record.json` built from the fresh evaluation,
  so the audited run directory is never modified.

## Changes

New files only (base `origin/main`, branch `agent-1/help-p85`):

- `tools/ci/release_truth_gate.py` (sha256
  `fbb69482b39b64421ad94a24637014a4c6ccf29348a3d5a3872e15dd5fc45745`)
  - Markdown gate-table/record parser with canonical key/label, duplicate, missing-row,
    invalid-status, and malformed-row errors.
  - Evidence verification via the repo's `scripts/ps4/device` tools with manifest-hash
    binding, per-row cell reference checks, PENDING/FAIL contradiction detection, hardware
    record completeness/format/consistency checks, optional static marker scan, optional
    device selftest, JSON/Markdown output.
  - CLI: `--root`, `--signoff`, `--device-testing`, `--run-dir`, `--src-dir`,
    `--skip-marker-scan`, `--require-markers`, `--with-device-selftest`, `--json`,
    `--out`, `--md`, `--quiet`, `--tree-label`.
- `tools/ci/test_release_truth_gate.py` (sha256
  `9bc227a0dc2039aec38df4ca19633f4b35643f1a14c7584a1ce348589c2f1a07`)
  - Parser tests on the real `release_signoff.md` plus malformed/duplicate/wrong-label/
    invalid-status fixtures.
  - Marker scan tests: full runtime coverage, probe reported separately, fake/test files
    ignored, format-string emitter counted as prefix-only (not full).
  - Gate truth tests with real `device_run.py`/`evidence_manifest.py` on synthetic evidence:
    all-PASS verified run + complete record -> exit 0; forged PASS without run -> exit 2;
    wrong manifest hash -> exit 2; all-PASS with placeholder record -> exit 2; PENDING doc
    with passing evidence -> exit 2 (stale); truthful PENDING -> exit 3; tampered evidence
    -> manifest/gate failure; stale clean-room wording advisory when gates PASS.
- `analysis/release_gate/truth_gate.json` (sha256
  `ec0da31818491478db83e00b464fba6c4de6d3c7ae22a5f8ad328f2c4c1ede7b`)
  - Baseline output from the clean detached worktree described above (`tree.dirty=false`,
    `device_selftest` 90/90, verdict PENDING exit 3, `truth_errors: []`).
- `reports/helpers/p85-agent-1.md` (this report).

No shared files, docs, workflows, or other agents' files were modified.

## Verification

Commands run from `repo/` on branch `agent-1/help-p85`:

```text
python -m py_compile tools\ci\release_truth_gate.py tools\ci\test_release_truth_gate.py
  -> exit 0, no output
python tools\ci\test_release_truth_gate.py
  -> Ran 12 tests in 2.679s; OK
python scripts\ps4\device\selftest.py
  -> SELFTEST 90/90 checks passed (exit 0, 7.2s)
git -C repo worktree add --detach <tmp> b4cdd43c996259a14821763893b747446bc8d85f
python tools\ci\release_truth_gate.py --root <tmp> --tree-label "clean detached worktree @ origin/main b4cdd43..." --with-device-selftest --json --out analysis\release_gate\truth_gate.json
  -> RELEASE_TRUTH_GATE PENDING exit=3; 12 PENDING, 0 verified PASS, truth_errors=[]
     device_selftest rc=0 90/90, marker files 454 runtime + 5 probe,
     missing runtime emitters: 11 (listed above)
python tools\ci\release_truth_gate.py --quiet        -> baseline_rc=3
python tools\ci\release_truth_gate.py --require-markers --quiet
  -> rc=2 (1 truth error: missing 11 runtime marker emitters)
```

The clean worktree was removed after the run (`git worktree remove --force`). Tests also
confirmed the audit does not mutate the evidence tree and that a tampered evidence file is
detected by `evidence_manifest.py --verify` and fails the audit.

Additional host check: `python tools/ci/validate_repo.py --quick` ran 35 checks (19 passed,
3 failed, 13 skipped) on the working tree. The three failures are pre-existing/outside this
slice and reproduce without its files: `json-files` scans the ignored local
`build-p16/tests/replay/regression_cli_work/bad_manifest.json` fixture; `repo-hygiene-audit`
reports 21 tree violations already on `origin/main` `b4cdd43` in `board/tasks.json` and
`docs/taming/RDP_RECOMPILE.md` (board/taming entries + iOS-reference rule); `repo-hygiene-tests`
fails its clean-working-tree integration test for the same reason (and because new files were
still untracked at run time). Individually, `py-compile` PASS (157 Python files compiled) and
`markdown-reports` PASS (138 task + 2 helper reports, including this report).

## Handoff / Next steps

- S7 owner (agent-2/agent-22): call the gate in the final release runner on the merged
  wave-5 candidate tree, e.g.
  `python tools/ci/release_truth_gate.py --run-dir <real-PS4-run-dir> --require-markers --with-device-selftest --json --out analysis/release_gate/truth_gate.json`
  and fail closed on any non-zero exit. Without a real on-console run dir the expected
  result is exit 3 (PENDING) and the release is not signed off.
- Integrator: when a real hardware run exists, fill the hardware sign-off record with the
  real run id, manifest SHA-256, `full-startup` (or `skeleton` only if the release plan
  allows it), PKG/ELF SHA-256 values, evaluate/signoff exit values, operator and open risks;
  the gate rejects placeholders or values inconsistent with the verified run.
- CI wiring proposal (not applied because shared files were out of scope): add
  `check_release_truth_gate` to `tools/ci/validate_repo.py` invoking
  `tools/ci/test_release_truth_gate.py` (unittest) and run
  `python tools/ci/release_truth_gate.py --json` in `validate-repo.yml` (treat exit 3 as
  truthful PENDING status output, not a test failure, until the release gate is final; use
  `--require-markers` in the final release job).
- p29/p82 owners: the 11 missing runtime marker emitters must be wired into the release
  runtime/harnesses (probe-only markers do not count) before the final all-PASS sign-off;
  rerun the scan after they land.
- S5 doc audit owners: update stale "clean-room" wording in `docs/ps4/release_signoff.md`
  and the "runtime skeleton" wording in `docs/ps4/device_testing.md` as part of wave-5 doc
  corrections.
- No physical PS4 hardware was available in this environment; all 12 hardware gates remain
  PENDING and nothing in this slice claims console PASS.

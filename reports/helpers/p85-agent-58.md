# p85 — Final wave-5 full-port release gate and signoff (helper agent-58)

## Summary

Agent-58 helper on p85. Assigned slice: **S3 device evaluator / 12-gate machinery**, plus the
**12-gate signoff table truth audit** assigned by S3 lead agent-26. Working on branch
`agent-58/help-p85` from `origin/main` `1a767a9f540716248a88ca96141c12643216caa7` (new files only,
no shared file edits).

Delivered:

- `tools/ps4/release_gate/device_signoff_agent58.py` — self-contained Python 3 stdlib runner (temp
  synthetic run dirs, no network, deterministic; writes only its two JSON outputs).
- `analysis/release_gate/device_evaluator_evidence_agent58.json` — 46/46 checks passed
  (device_run 22, telemetry 12, manifest 7, signoff_truth 4, selftest 1).
- `analysis/release_gate/signoff_12gate_truth_agent58.json` — 12-gate signoff table truth audit,
  4/4 checks passed, truthful PENDING verdict, 24 stale wave-4 doc findings.
- `reports/helpers/p85-agent-58.md` (this report).

**Verdict for S3 on the tree verified:** the offline evaluator/helper machinery behaves correctly and
fail-closed (**46/46 checks**), and the 12-gate signoff table is truthful (**12/12 PENDING, 0 PASS,
0 FAIL, all sign-off record placeholders unfilled, no console evidence anywhere in the repo**).
No physical PS4 console evidence exists; every PASS exercised here is a **synthetic evaluator
fixture in a temporary directory, NOT console evidence**. `1a767a9` is still the wave-4 tree: the
wave-5 marker contract files from p82 (`analysis/ps4/device_markers.json`,
`docs/ps4/device_markers_wave5.md`, `scripts/ps4/device/device_markers.py`) and the p28–p34
runtime/marker wiring are not yet merged, and `docs/ps4/device_testing.md` /
`docs/ps4/release_signoff.md` still carry 24 wave-4 status/skeleton/clean-room statements that must
be reconciled after wave-5 merges.

## Findings

1. **Helper selftest green on `1a767a9`:** `python scripts/ps4/device/selftest.py` →
   `SELFTEST 90/90 checks passed`, exit 0.
2. **Evaluator status semantics verified (10 subsystems, `SUBSYSTEM_ORDER` = boot, gnm_firstlight,
   ui_2d, audio, video, pad, saves, telemetry_fatal, console_commands, cleanup):**
   - Fresh `init-run`: record `overall=pending`, 10/10 subsystems `pending`, `checklist.md` written,
     `captures/` created.
   - Empty run: `evaluate` exit `3` (overall pending, 10 pending, manifest missing); `signoff
     --strict` exit `3` with `**PENDING**`; non-strict signoff exit `0`.
   - Complete synthetic skeleton run + manifest: `evaluate` exit `0`, 10/10 pass, manifest `ok`;
     `signoff --strict --out` exit `0` with `**PASS**`, `| \`boot\` | PASS |`, `| Evidence manifest
     | OK |`; manifest `--verify` still `ok` after evaluate/signoff (root `run_record.json`,
     `checklist.md`, `signoff.md` are excluded control files).
   - Unmanifested complete run: `evaluate` exit `3` (10 pass but manifest missing ⇒ overall
     pending); `--require-manifest` exit `2` (overall fail). No PASS without a manifest.
3. **Full-startup profile is enforced:** 3-milestone skeleton telemetry passes the default profile
   but `evaluate --full-startup` fails `boot` (exit `2`, pass=9/fail=1) with missing
   `package_ready`, `title_ready`, `interactive_ready`. A synthetic 6-milestone log with
   `--full-startup --strict-frames --require-manifest` passes 10/10 (exit `0`). **The wave-5 runtime
   must emit all six milestones to satisfy `--full-startup`.**
4. **Telemetry budget/fatal gates fail closed:** `over_budget=1` tolerated by default and fails
   under `--strict-frames`; `MEMORY_TOTAL` peak 3,000,000,000 B over the 2496 MiB cap fails (passes
   with `--memory-cap-mib 3000`); `MEMORY category=textures` peak 1,100,000,000 B over the 1024 MiB
   cap fails; `platform_ready` delta 500 ms over the 400 ms cap fails; a `[FATAL]` record fails both
   `boot` and `telemetry_fatal`; missing `[FATAL] crash: FATAL message=` in
   `logs/fatal_injection.log` fails `telemetry_fatal`; malformed audio
   (`44100/1/deviceErrors=3`) fails `audio` only; a previous session's FATAL in the same file does
   not fail the last session (`sessions=2`, `fatal_count=0`); `--require-milestone custom_phase`
   fails when absent; `logs/klog.log` fallback is used when `telemetry.log` is absent.
5. **Wrong marker namespaces never PASS:** `video-smoke: RESULT PASS` / `ui2d: RESULT PASS` do not
   satisfy the canonical `video:` / `ui_2d:` gates. With captures present (triggered) they are
   **FAIL** with `missing required marker`; without captures they remain **PENDING** (8 pass, 2
   pending, fail=0). This confirms the p82 handoff warning: wave-5 PS4 emitters must print `ui_2d:`
   and `video:` (and add the `saves:` / `console_commands:` emitters) or those gates stay
   PENDING/FAIL.
6. **Manifest tamper negatives:** modifying `logs/pad.log` after manifest creation ⇒ `evaluate`
   exit `2`, manifest `failed`, `mismatched≥1` on `logs/pad.log`, `signoff --strict` exit `2`
   (`**FAIL**`); extra unmanifested file ⇒ exit `2` (`extra≥1`); deleting `logs/cleanup.log` ⇒ exit
   `2` (`missing≥1`, `cleanup` pending). `evidence_manifest.py --dry-run` writes nothing; manifest
   creation records sorted file paths and schema `dgps4.evidence.v1`; verify reports
   `missing`/`mismatched`/`extra` and exits `2` on any.
7. **Minor tooling gap (non-blocking; shared file not edited):** `device_run.py evaluate
   --strict-frames --require-manifest` does not persist those two flags in `run_record.json` (only
   `full_startup` is stored), and `signoff.md` shows only the startup profile. Exact patch proposal:
   in `scripts/ps4/device/device_run.py::cmd_evaluate`, add `"strict_frames":
   evaluation["strict_frames"], "require_manifest": evaluation["require_manifest"]` to the persisted
   `record` dict (and optionally render them in `render_signoff`). Left for p29/p85 integration
   because shared files are outside this helper's write scope.
8. **12-gate signoff table truth audit (`analysis/release_gate/signoff_12gate_truth_agent58.json`,
   4/4 checks passed):**
   - Exactly 12 gate rows parsed; rows 1–10 align 1:1 with `device_run.py` `SUBSYSTEM_ORDER`
     (boot, gnm_firstlight, ui_2d, audio, video, pad, saves, telemetry_fatal, console_commands,
     cleanup), rows 11–12 are `evidence manifest` and `workflow evaluation`.
   - 12/12 status `PENDING`, 0 `PASS`, 0 `FAIL`; every row has non-empty required evidence and `-`
     in the verified run/manifest SHA-256 column.
   - `## Hardware release sign-off record`: 12 fields, all placeholder values (`<...>` or
     `` `skeleton` / `full-startup` ``), zero real 64-hex SHA-256 values.
   - Required truth statements present: "No physical PS4 hardware run has been executed yet.",
     "PENDING is not a pass.", "Do not sign off a release on offline selftests alone.", "A tampered,
     missing or extra evidence file makes evaluation fail (exit `2`)."
   - Evidence inventory: 0 tracked `evidence_manifest.json`, 0 tracked `run_record.json`, 0 tracked
     files under any `runs/` dir, and 0 matching files anywhere in the working tree (git + filesystem
     scan). `release_signoff_allowed=false`, `real_console_evidence_found=false`.
9. **Stale wave-4 status wording to reconcile after wave-5 merges (24 findings, observational):**
   `docs/ps4/device_testing.md` (21) and `docs/ps4/release_signoff.md` (3) still say "c12 workflow
   baseline, hardened by q06/s15" (1), "clean-room" (2), "runtime skeleton / `src/main.cpp`" (4),
   PSBC shaders pending / not generated (6), device harness/wiring pending (6), host-only
   `dg_telemetry_demo --fatal` instruction (3), 3-milestone skeleton wording (2). Full list with
   line numbers and excerpts is in `signoff_12gate_truth_agent58.json` →
   `stale_doc_audit.findings`. The PENDING/hardware caveats themselves are accurate; only the
   status/build wording needs p29/p31/p33 reconciliation.

## Changes

New files only (no shared file edits; base `origin/main` `1a767a9`):

- `tools/ps4/release_gate/device_signoff_agent58.py` — stdlib-only runner; creates temp synthetic
  run dirs under `%TEMP%`, invokes `scripts/ps4/device/{selftest,telemetry_check,
  evidence_manifest,device_run}.py` via subprocess, asserts expected return codes/JSON fields,
  never touches existing repo files except its two JSON outputs. Exit `0` if all checks pass.
- `analysis/release_gate/device_evaluator_evidence_agent58.json` — per-check
  id/category/expected/observed/command/notes, pinned SHA-256 of tested helpers, summary, hardware
  signoff table, truthfulness notes.
- `analysis/release_gate/signoff_12gate_truth_agent58.json` — 12-gate table rows + alignment,
  sign-off record placeholders, required statements, evidence inventory, stale doc findings.
- `reports/helpers/p85-agent-58.md` — this report.

Mergeable into S3 lead agent-26's aggregate `analysis/release_gate/device_evaluator_evidence.json`
without file collisions.

## Verification

Commands run from `repo/` (`C:\dgps4-a58\repo`, branch `agent-58/help-p85`, base
`1a767a9f540716248a88ca96141c12643216caa7`, Python 3.12.10 on Windows-2022Server-10.0.20348):

```text
python scripts\ps4\device\selftest.py
  -> SELFTEST 90/90 checks passed (exit 0)

python tools\ps4\release_gate\device_signoff_agent58.py
  -> P85-AGENT58 device evaluator evidence: checks=46/46 failed=0 hardware_gates pass=0 pending=12 fail=0 (exit 0)
  -> P85-AGENT58 signoff truth audit: checks=4/4 truthful_pending=True stale_doc_findings=24
  -> wrote analysis\release_gate\device_evaluator_evidence_agent58.json
  -> wrote analysis\release_gate\signoff_12gate_truth_agent58.json
```

Note: the signoff-truth checks are included in the 46 total; the 4/4 line is the subset summary in
the truth audit JSON.

Artifact hashes (SHA-256):

```text
60aa0d9ff9b6cc1712c75cc0b60416679855acf95156b539d62ceba9020223a3  analysis/release_gate/device_evaluator_evidence_agent58.json
6de9935a2ed0a40e0d85b8ce0fb75ca49c28f7e8c7633b0696a36fc916f039e4  analysis/release_gate/signoff_12gate_truth_agent58.json
a9d6a1ffc02e35f345d0c10774f02d611016b7be7864c6911cb686084b5b5fc4  tools/ps4/release_gate/device_signoff_agent58.py
```

Tested device-helper hashes pinned inside the evaluator evidence JSON:

```text
695d05cf40ad9f15307fa306f0a4e02579dc44bc6eb9701e95e7ac783bec9f13  scripts/ps4/device/device_run.py
d090eb6af136c47cd3716b9d81abe990745887db9bb31b048e39b597b8cd2c6d  scripts/ps4/device/telemetry_check.py
38c8044cbec5e37ec312b7bfed22e620235ece952cfca8b9257ca5dbbe26ec2e  scripts/ps4/device/evidence_manifest.py
b32b7bb777f5ab1649a246a1eaf4489c1700053c6b1f605f55fa21815cc580ff  scripts/ps4/device/selftest.py
90950afc02a1962726485e38bddbe44ad4312d3ef134221c309d78b917eee71c  docs/ps4/release_signoff.md
```

Truthfulness: none of the 46 passing checks is console evidence. Hardware gates remain
`PENDING (12/12)`; no physical PS4 run was executed, archived, or claimed.

## Handoff / Next steps

- **agent-26 (S3 lead):** merge `analysis/release_gate/device_evaluator_evidence_agent58.json`
  (`checks`/`summary`/`hardware_signoff`) and `analysis/release_gate/signoff_12gate_truth_agent58.json`
  into the aggregate S3 evidence; re-run `python tools\ps4\release_gate\device_signoff_agent58.py`
  after p28/p29/p82 merges to refresh the pinned hashes (the 90/90 selftest count is enforced as
  `total_min=90`, so added checks will not false-fail).
- **agent-2 (p85 owner) / agent-18 (p29) / agent-32 (p82):** wave-5 runtime must emit canonical
  markers (`first-light:`, `ui_2d:`, `video:`, `pad:`, `saves:`, `console_commands:`, `cleanup:`,
  audio keys) and six full-startup telemetry milestones; fix the `ui2d:` / `video-smoke:` namespace
  mismatches; reconcile the 24 stale doc statements in `docs/ps4/device_testing.md` and
  `docs/ps4/release_signoff.md` after merges; optionally persist `strict_frames`/`require_manifest`
  in `run_record.json` (patch proposal in Findings #7).
- **Final gate:** the 12 hardware gates stay PENDING until a real PS4 console run yields a verified
  `evidence_manifest.json` and `device_run.py signoff --strict` exits 0; at that point fill the
  sign-off record SHA column and re-run the truth audit (it will then correctly report a filled
  record/evidence rather than placeholders, and must be reviewed by the owner).

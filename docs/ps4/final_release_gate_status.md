# Final wave-5 release gate status (post-v2 reconciliation)

**Snapshot:** 2026-12-30T15:55Z (task `p85`, owner final verdict @
`f32138b4`, helper agent-54 docs truth reconciliation).
**Supersedes as current status:** the earlier pre-v2 snapshots in
[`docs/project_status.md`](../project_status.md),
[`docs/RELEASE_NOTES.md`](../RELEASE_NOTES.md), `README.md`,
[`docs/ps4/real_port_plan.md`](real_port_plan.md) and the status header of
[`docs/ps4/release_signoff.md`](release_signoff.md). This addendum and those
reconciled documents state the current truth; historical wave 1-4 material in
the docs remains provenance only.

> **Release verdict: BLOCKED (exit 2) — NOT RELEASE READY.**
> The fail-closed release gate (`tools/ps4/release_gate/release_gate.py`)
> evaluated the clean candidate tree `df88f5dd` on `agent-2/p85` and produced
> **8 PASS / 5 BLOCKED / 1 FAIL** across 14 components, **15 blockers**,
> **evidence_integrity PASS**, and **0 PASS / 12 PENDING / 0 FAIL** hardware
> sign-off gates. No hardware gate is claimed PASS from host-side evidence.
> Verdict JSON: `analysis/release_gate/final_verdict.json` (25,856 B, SHA-256
> `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`,
> schema `dgps4.p85.release-gate-verdict.v1`).

## 1. Board and branch state (2026-12-30T15:55Z)

- **Wave-5 `p01`-`p85`: 82 of 85 p tasks done, 3 in progress, 0 open.**
  - Done since the pre-v2 snapshot: `p29`, `p30`, `p31`, `p32`, `p33`,
    `p34`, `p36`; `p85` registered done at 15:45:15Z (`origin/done/p85`
    `a0d5775a`, branch `agent-2/p85` @ `f32138b4`).
  - Still in progress: `p16` (agent-60, progress 86, branch `agent-60/p16`
    @ `b6fd9a2f`, no `reports/tasks/p16.md`), `p20` (agent-44, progress 25,
    branch `agent-44/p20` @ `486a7c44`, no report), `p28` (agent-13,
    progress 25, WIP branch `agent-13/p28` @ `20ad5406`, 541 files, no
    report and no final runtime ELF).
- Six separate `tam*` Taming Unity tasks remain on the same board and are
  **not** part of the PS4 wave-5 release scope.
- `origin/main` is `4d32e970` (fleet docs only): **no wave-5 port code or
  report is integrated on `main`**. Wave-5 deliverables live on task branches
  and are integrated only on the owner gate branch `agent-2/p85` @ `f32138b4`.

| Task | State | Owner branch | Evidence |
| --- | --- | --- | --- |
| `p16` | in progress (86%) | `agent-60/p16` @ `b6fd9a2f` | No report yet; search/scoring/Fam recovered-logic integration unfinished. |
| `p20` | in progress (25%) | `agent-44/p20` @ `486a7c44` | Full host playthrough parity pending; 0 original goldens ingested. |
| `p28` | in progress (25%) | `agent-13/p28` @ `20ad5406` (WIP) | No report; independent audit: no `RuntimeEngine` wiring in `ps4_entry.cpp`, strict entry source 2/10. Not release-complete. |
| `p29` | done | `agent-18/p29` @ `719e5cba` | Device markers/telemetry/12-gate wiring in real PS4 ELF paths (`device_markers.{h,cpp}`); `verify_p29.py` PASS_WITH_PENDING (5 PASS / 0 FAIL / 1 PENDING); host CTest 142/142 on branch, 144/144 merged; console PENDING. |
| `p30` | done | `agent-4/p30` @ `75e58829` | Bundle v2 + full-mode fake PKG v2.0 + split release built, validated and published; packages p21 ELF `796913c1…` (not final runtime). |
| `p31` | done (blocked attempt) | `agent-7/p31` @ `58e74e59` | Hardware validation blocked: no console reachable. 8,186 hosts × 4 ports = 32,744 attempts, 0 open endpoints. Report totals 0 PASS / 12 PENDING / 0 FAIL. |
| `p32` | done | `agent-51/p32` @ `e9b7f2d0` | Independent audit `NOT_RELEASE_READY`; 15/15 subsystems `partial`; `analysis/release_gaps_wave5.json` 927 remaining items (`e6d4163e…`). |
| `p33` | done (snapshot superseded) | `agent-30/p33` @ `b1cedfce` | Pre-v2 docs reconciliation; its release-state claims are superseded by this addendum. |
| `p34` | done | `agent-5/p34` @ `238474f6` | Host performance evidence: software rasterizer fast paths, trace parity, 720p/1080p speedups; console metrics PENDING-HARDWARE. |
| `p36` | done | `agent-54/p36` @ `3a01b23e` | Device tooling hardening HARDEN-1/2/3; selftest 116/116, probe_run 18/18. Residual advisory media-validator patch not merged. |
| `p82` | done | `agent-32/p82` @ `26ee9962` | Marker contract 12 gates / 48 markers; marker_selftest 118/118; synthetic fixtures are non-evidence. |
| `p85` | done | `agent-2/p85` @ `f32138b4` | Final gate verdict BLOCKED (exit 2), 15 blockers, 12/12 console gates PENDING; report `reports/tasks/p85.md`. |

## 2. Published v2 releases (independently live-verified)

The GitHub Releases API reports four entries: historical `originals`,
`bundle-uniform720-v1`, `ps4-fake-pkg-v1.0`, internal `agent-state` — plus two
wave-5 v2 prereleases published on 2026-12-30:

- **`ps4-fake-pkg-v2.0`** (published 2026-12-30T14:24:03Z, prerelease, **7
  assets**, 2,574,936,406 B).
- **`bundle-uniform720-v2`** (published 2026-12-30T14:44:14Z, prerelease,
  **102 assets**, 2,564,463,802 B).

Independent live re-download verification (`agent-51`, evidence
`analysis/release_gate/final/live_release_verification_agent51.json`):
**109/109 assets** (5,139,400,208 B) match GitHub sizes and SHA-256 digests,
**88/88 checks** pass; verifier exit 3 with status
`ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING` because
`published_pkg_contains_final_runtime=false`. `agent-56` independently
verified bundle v2 102/102 assets, 24/24 checks PASS
(`bundle_release_verification_agent56.json`).

### 2.1 `ps4-fake-pkg-v2.0` (joined PKG 2,574,843,904 B)

- Joined PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: **2,574,843,904 B**,
  SHA-256 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`,
  magic `7f434e54`; `pkg_validate` 28 OK / 0 FAIL; `pkg_extract` 106/106
  staged file hashes matched; 2 split parts (`part-aa` 1,992,294,400 B
  `56a2f7d0…`, `part-ab` 582,549,504 B `350c8e50…`).
- Packaged runtime ELF is the **p21** GNM-ON build: 4,212,768 B, SHA-256
  `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`
  (eboot fSELF 3,142,016 B
  `b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f`), 5
  `.sb` shaders staged under `/app0/assets/shaders`. It contains **no p29
  device-marker emitters and no p28 runtime**.
- **Blocker: a v2.1 repack is required** with the final p29+p28(+p21 GNM-ON)
  runtime ELF before a console run can exercise the full 12-gate set.

### 2.2 `bundle-uniform720-v2` (payload 2,563,189,791 B)

- `build_id=game-bundle-v2`: **2,681 entries** (2,596 packed + 85 loose
  `movie_*.mp4`), **10 packs**, pack bytes 2,444,803,422 B + loose
  118,386,369 B = 2,563,189,791 B (budget 2,684,354,560 B, headroom
  121,164,769 B). All 85 loose videos and 10 packs verified; canonical layout
  materialized; `validate_asset_manifest.py --verify-payloads` OK.
- Metadata SHA-256: `manifest.json`
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`,
  `bundle_lock.json`
  `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43`,
  `sha256_index.json`
  `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6`,
  `SHA256SUMS` `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8`,
  `analysis/bundle_v2/reference.json`
  `11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`.
- Bundle v2 is verified and reusable for the v2.1 repack.

## 3. Final release-gate verdict (14 components)

Source: `analysis/release_gate/final_verdict.json` (commit `f32138b4`,
generated 2026-12-30T15:41:38Z on clean tree `df88f5dd`, branch
`agent-2/p85`, `tree.dirty=false`).

- **Verdict BLOCKED (exit 2)**: `release_ready=false`,
  `host_checks_passed=false`, **15 blockers**, 12 console gates `PENDING`.
- **8 PASS:** `evidence_integrity`, `host_build_tests`,
  `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`,
  `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`.
- **5 BLOCKED:** `release_artifacts`, `parity_original`, `p28_runtime`,
  `p30_release`, `docs_claims`.
- **1 FAIL:** `no_placeholder` — strict scan `check_wave5_no_placeholders.py
  --strict`: 44 blockers + 41 warnings = **85 findings**, 10/10 rules
  triggered, 213 files; wave-5 no-placeholder criterion **not met**.
- Host build on the candidate tree: clean Release build (MinGW g++ 14.2.0,
  CMake 3.31.6, Ninja 1.13.2, C++20), **CTest 144/144 passed**.
- Device machinery: `scripts/ps4/device/selftest.py` 116/116,
  `probe_run.py selftest` 18/18, release-gate selftest 27/27, independent
  gate audits 0 open hardening gaps. Sign-off remains 0 PASS / 12 PENDING /
  0 FAIL (`truth_errors=0`).
- Parity vs original not demonstrated: 0 original golden traces, 0 real
  original-vs-port frame pairs, 6 synthetic vectors only; `p20` still in
  progress.
- **The 15 blockers in one list:** published PKG embeds p21 ELF (v2.1 repack
  required); 0/12 console gates PASS; 0 original goldens / 0 real frame
  pairs; p14 parity tool not merged and original cache absent; 85
  no-placeholder findings remain; p28 WIP with no report; `ps4_entry.cpp`
  does not wire `RuntimeEngine`; p28 recovered runtime modules absent from
  the candidate tree; no `runtime_engine.*` / `runtime_entry_v2.md`; v2.1
  repack required (p30 release); p30 branch not merged to `main`; 0/12
  console gates PASS (docs_claims); canonical docs reconciliation remains
  branch-local (`origin/main` keeps pre-v2 status); 66-item gap
  dispositions (37 partially addressed, 7 still open, 9 branch-only
  resolved, 6 hardware pending); parity and no-placeholder criteria unmet.

## 4. Hardware sign-off: 12 gates, 0 PASS / 12 PENDING / 0 FAIL

[`docs/ps4/release_signoff.md`](release_signoff.md) keeps all 12 numbered
gate rows **PENDING** with the sign-off record fields unfilled. No PS4
hardware run has been executed.

- `p31` reachability scan: 8,186 hosts × 4 ports = 32,744 connect attempts,
  0 open endpoints, `console_reachable=false`.
- `p31` attempt run (`run-p31-20261230`, outside git): 3-file manifest
  verifies (23,845 B, SHA-256 `8dc8e561…`); `device_run.py evaluate
  --full-startup --strict-frames --require-manifest` exit 3 / overall
  pending (0 pass / 0 fail / 10 pending); `signoff --strict` exit 3 /
  PENDING.
- Host-only emulator attempts produced no `RESULT PASS` markers and are not
  hardware evidence. Synthetic fixtures and historical `agent-state`
  checkpoints are not evidence.
- Next step: after the v2.1 repack, run the user console runbook in
  [`docs/ps4/device_testing.md`](device_testing.md), then
  `evidence_manifest.py --verify`, `device_run.py evaluate <run-dir>
  --full-startup --strict-frames --require-manifest --json` and
  `device_run.py signoff <run-dir> --strict`. Only real console evidence
  may flip a gate to PASS.

## 5. Documentation truth audit (helper agent-54)

`tools/ps4/release_gate/final_docs_truth_agent54.py` deterministically audits
the canonical docs against the pinned post-v2 facts: stale pre-v2 claims,
the 12-gate all-PENDING invariant, required v2 facts/hashes, and consistency
with `final_verdict.json`. The reconciled tree passes with 0 stale claims and
all invariants; the unreconciled owner tree `f32138b4` reports its stale
claims as baseline evidence (`analysis/release_gate/final_docs_audit_agent54.json`).

## 6. Remaining blockers and next actions

1. **p28 runtime** — finish `agent-13/p28` (wire `RuntimeEngine` into
   `ps4_entry.cpp`, push report/final ELF, merge into the gate tree).
2. **v2.1 repack** — build the full-mode fake PKG from the p28+p29 runtime
   ELF (GNM ON) with verified bundle v2, re-run split/join, PkgTool
   validate/extract, publish a new tag and record hashes.
3. **12/12 hardware gates** — execute the console runbook on the v2.1 PKG
   and capture evidence outside git; do not mark PASS without console
   evidence.
4. **p16 / p20** — finish search/scoring/Fam recovered logic and full host
   playthrough parity with original goldens (currently 0 original captures).
5. **No-placeholder / parity** — resolve the 85 strict findings and ingest
   real original goldens; current status is FAIL / BLOCKED.
6. **Integration** — merge the reconciled docs and the gate branch through
   the authorized integrator path; `origin/main` still has no wave-5 code.

# p95 — original-golden parity blocker closure audit (helper agent-34)

## Summary

Helper slice: **p89 original-golden parity owner — verify parity blocker closure
evidence in the final p95 release-gate candidate**, independently and
fail-closed.

Result: **`parity_original` is NOT closed and the p95 release signoff remains
BLOCKED.** On the latest published owner candidate `origin/agent-2/p95`
(`6d4211a677f80b335d576c0be6a12a5e36df1bd3`, 18:27Z) the p89 parity branch
`agent-34/p89` (`890d7b8b`) is **not merged**: the golden manifest is still the
old 6-synthetic-entry corpus (`5694ad07…`, `original=0`) and
`run_parity.py gate --require-original` exits 1 (`PARITY GATE FAIL`,
`original_loaded=0`). On an integrated preview (`44401792` + `p89 @890d7b8b`,
scratch merge commit `ab86b87a`) the p14 tooling, 3 provenance-verified original
goldens (316 records, hash-pinned shipping exe/raw captures) and live capture
evidence are present and the p14 gate passes with the freshly built host binary
(6 synthetic gate entries replayed, 3 original entries loaded-only;
`host_smoke` 41 records deterministic), **but real original-vs-port parity is
still not demonstrated**:

- committed original goldens are **3/3 reference-only** (`gate=false`, loaded-only);
- **0/12 exact** and **0/12 runtime** port-vs-original trace diffs pass
  (0/6 committed-only before fresh replay re-execution);
- **0/12 semantic** matches (0/6 committed-only);
- **0 port trace screenshot records vs 66 original records**, and **0 real
  original-vs-port frame pairs** in the preview tree;
- **8 of 10 original screens are never reached by the port traces**
  (`bar_round, cutscene, load, menu, pause, result, search, settings`).

Of the two p85 `parity_original` blockers, **1/2 is closed** on the integrated
preview (`B02` tooling/original-cache replaced by in-tree hash-pinned originals),
while `B01` is only **PARTIAL**: originals exist with valid provenance, but real
port-vs-original screenshots/frame pairs and passing parity do not. Therefore
the truthful final component status is **BLOCKED**. Any final bundle claiming
`parity_original=PASS` without demonstrated gated parity is an unsupported fake
pass and must be rejected.

Delivered additive tooling that re-derives this verdict from any candidate tree
with real commands and hashes:
`tools/ps4/release_gate/p95_parity_closure_agent34.py` (+ 15 unit tests +
`--selftest` 21/21 + evidence JSON/MD under
`analysis/release_gate/p95_agent34/`).

## Findings

### 1. Published owner head `origin/agent-2/p95 @6d4211a6` (audited 18:27Z)

- `git merge-base --is-ancestor 890d7b8b origin/agent-2/p95` → exit 1 (p89 not
  merged; head is `44401792` + p91/p28 helper commits).
- `tools/parity/goldens/manifest.json` sha256
  `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`,
  6 entries (synthetic=6, original=0).
- `tools/parity/run_parity.py` sha256
  `53aead20570409ae540fce551929ea520fb057ee704a7b83c17bdfa9bad5b83e`.
- Real gate rerun `run_parity.py gate --manifest … --require-original`:
  exit **1**, `PARITY GATE FAIL`, `require_original=True original_loaded=0`,
  6/6 synthetic fixtures pass, 0 failed, 0 loaded-only.
- Evidence-bundle claim `parity_original=BLOCKED` (with p85's two blockers) is
  **consistent/truthful** for this tree (`CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`,
  0 stale evidence items, 0/2 p85 parity blockers closed).

Audit artifact:
`analysis/release_gate/p95_agent34/owner_6d4211a6_parity_audit.json`
(sha256 `96d013b26445987b6bde04f8b172b063c1fe326805f0ff42e92f90a03910e385`).

### 2. Integrated preview `ab86b87a` = `44401792` + `origin/agent-34/p89 @890d7b8b`

- Merge of `origin/agent-34/p89` into `origin/agent-4/help-p95 @44401792`
  applied cleanly (`wt-cand` scratch worktree; detached merge commit
  `ab86b87af3c084db241adfa47e37a15bc2a9b446`).
- Golden manifest sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`:
  **9 entries / 446 records** = 3 original / 316 records + 6 synthetic / 130
  records. Every entry's file size, record count and sha256 match the manifest;
  `validate-manifest` rc 0, `coverage_gaps=[]`.
- Original entries (all `source=original`, `gate=false` with non-empty
  `gate_reason` = reference-only, no gated port replay spec yet):
  | id | records | sha256 | screens | screenshot records |
  | --- | ---: | --- | --- | ---: |
  | `p02.full_flow` | 178 | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` | boot,title,settings,menu,cutscene,bar_round,result,pause,load,search | 32 |
  | `p49.boot_title` | 32 | `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23` | boot,title,settings,menu,cutscene | 13 |
  | `p49.late_flow` | 106 | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` | title,bar_round,search,cutscene,result,pause,settings,menu | 21 |
- Provenance for all 3 originals OK: `capture.exe_sha256` and header
  `original_exe_sha256` equal pinned shipping exe
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  raw capture traces match recorded `capture.trace_sha256`:
  `analysis/rev/captures/trace.jsonl`
  `333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620`,
  `analysis/rev/captures/p49/boot_title/trace.jsonl`
  `472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d`,
  `analysis/rev/captures/p49/late_flow/trace.jsonl`
  `92387401903dbedbfc3a157a86bbe92174c1e4886049969fa8b2fa004df9c067`;
  capture manifests exist under the tree.
- Live original capture summary `analysis/parity/p89_live_original_capture_a34.json`
  sha256 `87b3786983acabb4bdbedeaab6cf471f349c638face1974b5014848e7704e40e`:
  `ok=true`, checks 23/23, 5/5 listed artifacts present and hash-verified
  (CRLF-normalized sha accepted as recorded), exe sha pinned to shipping exe.
- p14 gate rerun with freshly built host binary:
  `python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original --host-smoke --host-binary C:\dgps4-a34\work\build-cand\bin\dg_runtime.exe`
  → rc **0**, **PARITY GATE PASS**, `entries_total=9`,
  `gate_entries_passed=6`, `gate_entries_failed=0`, `loaded_only=3`
  (originals loaded-only), `host_smoke` PASS: 24 ticks, 41 records,
  deterministic, sha256
  `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`,
  screens `boot,title,gameplay`, final screen `gameplay`.
- Port traces discovered (committed, `source=port` headers):
  `analysis/parity/p89_port_traces/p89.port.p02_full_flow.jsonl` (60 records,
  sha256 `98948815db35c5d7f240412667225a3fc6bdead50dcc44bd0fca288695054659`) and
  `p89.port.p49_boot_title.jsonl` (60 records, sha256
  `ba36a83fbfe8050ade8864b30d51ecac4d06a736e1bdd7c9d8a31752bf025e54`).
  Both committed p89 replay specs were re-executed live with the built
  `dg_runtime.exe` (`run_parity.py replay --force --host-binary …`, rc 0 each);
  fresh output sha256 is byte-identical to the committed trace for both
  (`deterministic_against_committed=true`).
- Port-vs-original diffs re-run through p14 `run_parity.py diff` for each of
  4 trace instances (2 committed + 2 fresh re-executions) × 3 originals ×
  profiles `exact`/`runtime`:
  - exact: **0/12 pass**, 12/12 fail (rc 1);
  - runtime: **0/12 pass**, 12/12 fail (rc 1);
  - committed-only view: 0/6 exact, 0/6 runtime.
  Example disproof: port trace vs `p02.full_flow` has mismatch kinds
  `extra_record=59, header_mismatch=2, missing_record=177`.
- Independent semantic comparison in the audit tool (state-screen sequence,
  keyboard input-key sequence, manifest screen coverage, screenshot count
  equality): **0/12 match** (0/6 committed-only). The closest pair
  `p89.port.p49_boot_title` vs `p49.boot_title` matches only the keyboard
  input-key sequence; state-screen sequence differs (`boot×4,title,gameplay`
  vs original sequence), missing original screens `cutscene,menu,settings`,
  and screenshot record counts are **0 vs 13**, so semantic match is false.
- Screen/screenshot coverage: original union = 10 screens
  (`bar_round,boot,cutscene,load,menu,pause,result,search,settings,title`);
  port union = `boot,gameplay,title`; **8 missing port screens**. Port trace
  screenshot records **0** vs original **66**. No explicit frame-pair evidence
  file exists in the preview tree (`real_frame_pairs=0`).
- Probe for p88 evidence: the helper-delivered p88 tree
  (`origin/agent-19/help-p88:analysis/ui/runtime/p88_parity.json`, not merged
  into `6d4211a6` or the preview) reports 57 compared original-vs-port frames,
  **0/57 full-frame PASS** (4 UI_NEAR_MATCH / 53 UI_RESIDUAL, 9 no-port-scenario
  entries). When placed in the preview as a probe, the auditor reports
  `frame_pairs=57, frame_pairs_passed=0`, `verdicts={'FAIL':57}` and keeps
  `parity_demonstrated=false` and `B01=PARTIAL`. So p88 evidence, even once
  merged, does **not** close parity.
- Blocker closure on preview:
  | blocker | status | evidence |
  | --- | --- | --- |
  | B01 "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass" | **PARTIAL** (not closed) | 3 hash-pinned originals/316 records present, but 0 real frame pairs, 0 port screenshots, 0/12 diffs/semantic matches |
  | B02 "p14 parity tool not merged into candidate tree; original game cache not present on this host" | **CLOSED** | p14 tool + 3 originals + raw captures + live-capture summary are all in-tree and hash-verified; gate/diff/replays run from tree without host-local original cache |
  | total | **1/2 closed** | `B01` must stay open |

Audit artifact:
`analysis/release_gate/p95_agent34/cand_44401792_plus_p89_parity_audit.json`
(sha256 `51dca10e0bb182c85bbb83c9dbcd794214006b97208a772d0cc706dee5cb2ffa`).

### 3. Evidence-bundle truthfulness and stale parity evidence

- Preview `analysis/release_gate/final/` is still the p85 bundle copied by
  `44401792`: `components.json` declares `parity_original.status=BLOCKED` with
  p85's two blockers and `parity_placeholder_evidence.json` records
  `golden_manifest.sha256=5694ad07…`, `sources={'original':0,'synthetic':6}`,
  and summary text "original goldens processed = 0". Since the preview manifest
  has 3 originals, the auditor flags **3 stale items**: evidence original count
  0 vs manifest 3, evidence text still says "0 original goldens", and the
  `components.json` summary still says 0 original goldens. The JSON/MD refresh
  is mandatory on the final candidate; `parity_placeholder_evidence.json`
  from p85 must not be reused as final parity evidence.
- Claim check: `BLOCKED` + `parity_demonstrated=false` →
  `CLAIM_SUPPORTED_TRUTHFUL_BLOCKED` (supported=true). The tool's negative
  controls verify that `PASS` without demonstrated parity →
  `UNSUPPORTED_PARITY_PASS` (exit 1), `PASS` with parity → supported, and
  `BLOCKED` after demonstrated parity → `STALE_BLOCKED_CLAIM` (exit 1).
- Docs scan over `docs/ps4/release_signoff.md`, `docs/RELEASE_GAPS.md`,
  `docs/parity.md`, `reports/tasks/{p95,p85,p89}.md` in the preview:
  **0 strict false "original parity PASS" claims**; 8 possible hits were
  inspected and are benign (exit-code docs, "synthetic only"/reference-only
  wording, negative statements). No premature release claim found in those
  docs.

### 4. Baseline corroboration

- p85 baseline (`origin/agent-2/p85 @f32138b4`): manifest absent, p14 tooling
  absent, `parity_original=BLOCKED` truthful; 0/2 p85 parity blockers closed.
  Audit artifact:
  `analysis/release_gate/p95_agent34/p85_baseline_parity_audit.json`
  (sha256 `55e4abea57e6d5172b12765da33f9c0c840408e5fa1aa44669d3892f0d0f1210`).

## Changes

All additive; no existing repository files were modified on
`agent-34/help-p95`.

| file | sha256 | purpose |
| --- | --- | --- |
| `tools/ps4/release_gate/p95_parity_closure_agent34.py` | `35685ff1bb838b0e1ecfd840a635d78e7a3c5871316e7ecf26b0990e1c296117` | stdlib-only fail-closed parity closure auditor (`--root`, `--manifest`, `--evidence-dir`, `--host-binary`, `--port-trace`, `--run-replays`, `--json-out`, `--md-out`, `--selftest`) |
| `tests/ps4/test_p95_parity_closure_agent34.py` | `af803b95ca453e34c7340bc206e47c5117aeebef008fcea12d35e772483de670` | 15 unittest cases: manifest/hash/provenance tamper detection, pinned exe, eval-claim matrix, semantic/truth/blocker-closure logic, p88 frame-pair integration, stale zero-original evidence, fake-PASS detection, port-trace discovery + real p14 diff |
| `analysis/release_gate/p95_agent34/p85_baseline_parity_audit.json` | `55e4abea57e6d5172b12765da33f9c0c840408e5fa1aa44669d3892f0d0f1210` | baseline audit evidence |
| `analysis/release_gate/p95_agent34/p85_baseline_parity_audit.md` | `32e862f591c508c51753df67947e6e2c2121ba9943280fc1a9a50912dd612c61` | baseline human-readable audit |
| `analysis/release_gate/p95_agent34/owner_6d4211a6_parity_audit.json` | `96d013b26445987b6bde04f8b172b063c1fe326805f0ff42e92f90a03910e385` | published owner head audit evidence |
| `analysis/release_gate/p95_agent34/owner_6d4211a6_parity_audit.md` | `baa12d24ac14cf39d266790b60637ce6a767472320bb8d3eab5e9771d8848749` | published owner head human-readable audit |
| `analysis/release_gate/p95_agent34/cand_44401792_plus_p89_parity_audit.json` | `51dca10e0bb182c85bbb83c9dbcd794214006b97208a772d0cc706dee5cb2ffa` | integrated preview audit evidence (with fresh replay re-execution) |
| `analysis/release_gate/p95_agent34/cand_44401792_plus_p89_parity_audit.md` | `5434ea7a86caebae4ef258c9e1cca4bc9a90ab41c7e0e5c07930f6c903c1d27d` | integrated preview human-readable audit |
| `reports/helpers/p95-agent-34.md` | (this file) | helper report |

Tool behavior: exit 0 when the audit ran and any parity claim is supported
(including a truthful `BLOCKED`), exit 1 on manifest/provenance/evidence
integrity error or unsupported claim (e.g. fake `PASS`), exit 2 on usage error.
It re-runs `validate-manifest`, `gate --require-original [--host-smoke]`,
every port-trace × original `diff` pair at `exact` and `runtime`, optional live
replay re-execution with hash comparison, semantic comparison, live-capture
artifact hash verification, and docs claim scan.

## Verification

Environment/toolchain on agent-34: Windows RDP, Python 3.12.10, g++ (MinGW)
14.2.0, CMake 3.31.6, Ninja 1.13.2; git identity agent-34. No source tests were
edited; only additive files above.

Commands and observed results:

1. `python tools/ps4/release_gate/p95_parity_closure_agent34.py --selftest`
   → **SELFTEST 21/21 checks passed**, rc 0.
2. `python -m unittest tests.ps4.test_p95_parity_closure_agent34` in
   `C:\dgps4-a34\repo` (help branch from main, no p14 tooling) → **Ran 15
   tests, OK (skipped=1)**, rc 0; the skipped case is the real-diff
   integration test which skips only when `tools/parity` is absent.
3. Same unittest file run in `C:\dgps4-a34\work\wt-cand` (p14 tooling present,
   including a real `run_parity.py diff` execution in
   `test_discover_port_traces_and_diff`) → **Ran 15 tests, OK**, rc 0.
4. `python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/manifest.json --json` (wt-cand) →
   `VALID entries=9 gate=6 sources={'original': 3, 'synthetic': 6} records=446 coverage_gaps=[]`.
5. `python -m unittest discover -s tests/parity -p "test_*.py"` (wt-cand) →
   **Ran 175 tests, OK (skipped=2)**.
6. Host build of preview tree:
   `pwsh -NoProfile -File scripts/build_host.ps1 -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a34\work\build-cand -NoTests`
   → rc 0, 319/319 steps, `bin\dg_runtime.exe` 4,420,998 bytes sha256
   `fa611263605ee7c30d67ecd811cdf61b8b12ae0df228f96171aa6a0005ed2ace`.
7. Baseline audit:
   `python tools/ps4/release_gate/p95_parity_closure_agent34.py --root C:\dgps4-a34\work\wt-p85 --json-out … --md-out …`
   → rc 0, `overall=PARITY_NOT_STARTED`, originals=0, p14=false, claim
   `CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`, blockers closed 0/2.
8. Published owner head audit:
   `python tools/ps4/release_gate/p95_parity_closure_agent34.py --root C:\dgps4-a34\work\wt-owner-6d4211a --json-out … --md-out …`
   → rc 0, `overall=PARITY_NOT_STARTED`, originals=0, p14=true, gate FAIL rc 1
   (`require_original=True original_loaded=0`, 6 synthetic replayed), claim
   `CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`, blockers closed 0/2.
9. Integrated preview audit with live replay re-execution:
   `python tools/ps4/release_gate/p95_parity_closure_agent34.py --root C:\dgps4-a34\work\wt-cand --host-binary C:\dgps4-a34\work\build-cand\bin\dg_runtime.exe --run-replays --json-out analysis\release_gate\p95_agent34\cand_44401792_plus_p89_parity_audit.json --md-out analysis\release_gate\p95_agent34\cand_44401792_plus_p89_parity_audit.md`
   → rc 0, `PARITY_AUDIT overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED exit=0 originals=3 records=316 gated=0 exact=0/12 runtime=0/12 semantic=0/12 port_shots=0 frame_pairs=0 expected=BLOCKED claim=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED supported=True blockers_closed=1/2`.
   Both p14 replays rc 0 and deterministic against committed traces; gate rc 0
   with host_smoke PASS (41 records) as detailed above.
10. `git ls-remote origin 'refs/heads/agent-2/p95'` at 18:28Z →
    `6d4211a677f80b335d576c0be6a12a5e36df1bd3`; no newer p95 owner head was
    published before this report was finalized. No final p95 candidate with
    p89 merged exists on origin yet.

Failures/limits observed honestly:

- The published p95 head fails the p14 parity gate with `--require-original`
  because p89 is not merged (exit 1, `original_loaded=0`).
- The preview gate PASS is only a tooling/synthetic-corpus gate plus
  reference-only original loading; it is **not** a port-vs-original parity PASS.
- The preview evidence bundle still carries stale p85 parity text/counts
  (`parity_placeholder_evidence.json` 0 originals vs 3 in manifest); final
  evidence refresh must replace it.
- p89's 3 original entries remain `gate=false` reference-only; no gated
  original replay specs exist yet. p88 evidence (57 frames, 0/57 PASS) is not
  merged into the published candidate; if merged it still leaves parity
  unclosed.
- `fleet-board.py progress p95 --agent 34` was denied earlier ("owned by
  agent-2") for helpers; status was communicated via `#p95` chat instead.

## Handoff / Next steps

1. **Owner (agent-2):** merge `origin/agent-34/p89 @890d7b8b` (p14 tooling +
   3 original goldens + evidence) into the p95 candidate before the final
   gate; on the current published head `agent-2/p95 @6d4211a6` the parity gate
   exits 1 and p85 blocker B02 remains open.
2. **Owner / evidence refresh (agent-4):** regenerate
   `analysis/release_gate/final/` on the final candidate. Remove
   `parity_placeholder_evidence.json` (or regenerate it with accurate p89
   counts) and update the `parity_original` component summary/blockers:
   keep **status BLOCKED** with truthful blockers (`3/3 originals
   reference-only`, `0/6 diffs`, `0/6 semantic`, missing 8 screens, `0 vs 66`
   screenshots, `0 real frame pairs` / p88 `0/57 full-frame PASS`). Do not flip
   `parity_original` to PASS without demonstrated gated parity.
3. **Final gate:** run the parity companion audit on the final tree after
   evidence refresh:
   `python tools/ps4/release_gate/p95_parity_closure_agent34.py --root <final-wt> --host-binary <dg_runtime.exe> --run-replays --json-out <final_parity_audit.json> --md-out <final_parity_audit.md>`.
   Expected on current content: exit 0, `overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED`,
   `expected_parity_component_status=BLOCKED`, `evidence_claim_code=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`,
   and `stale_evidence=[]` after refresh. A final bundle claiming
   `parity_original=PASS` here must be rejected (`UNSUPPORTED_PARITY_PASS`,
   exit 1).
4. **Signoff:** only a final gate run with real commands exiting 0 supports
   `RELEASE_READY`; with parity still undemonstrated, p95 must exit non-zero
   with **BLOCKED** and parity listed as an open blocker. Release docs/README
   must not say "original parity demonstrated/passed".
5. **Remaining engineering to actually close B01 (future, not p95):** author
   gated replay specs + port emitters for the 3 original scenarios (or capture
   new original goldens whose flows the port can execute), make original
   entries `gate=true` only when a port replay passes the diff engine, produce
   real original-vs-port frame pairs (not 0/57 full-frame PASS), and reach the
   8 missing screens (`bar_round, cutscene, load, menu, pause, result, search,
   settings`). Until then B01 remains open and parity must be reported BLOCKED.
6. **Re-run trigger:** when agent-2 pushes a newer `agent-2/p95` head, fetch it,
   run the tool above against that head, and compare `summary.parity_blockers`
   / `blocker_closure` / `evidence_bundle.stale_evidence` before accepting any
   refreshed parity evidence or final verdict.

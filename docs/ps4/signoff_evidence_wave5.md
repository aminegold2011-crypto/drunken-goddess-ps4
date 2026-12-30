# Wave-5 PS4 sign-off evidence appendix (p31 / p33 / p85)

Status date: **2026-12-30**. This page is an evidence appendix for
[`docs/ps4/release_signoff.md`](release_signoff.md); it is **not** a release
approval and it does not change any gate status.

**Bottom line: 0 PASS / 12 PENDING / 0 FAIL.** No physical PS4 console is
reachable in the fleet, so no on-console evidence exists and no gate may be
signed off. Host tests, emulator/fpPS4 attempts, synthetic fixtures and the
p31 blocked-attempt manifest are **not** console evidence.

Machine-readable ledger for this page:
`analysis/ps4/p33/evidence_ledger_agent15.json` (schema
`dgps4.p33.evidence_ledger.v1`). Deterministic checker for the final docs set:
`tools/ps4/release_gate/p33_doc_truth_check.py`.

## 1. The 12 release gates

The gate order and PASS criteria are fixed by `scripts/ps4/device/device_run.py`
and the wave-5 marker contract (p82, `analysis/ps4/device_markers.json`).

| # | Gate | Status | Why it is not PASS (2026-12-30) |
| ---: | --- | --- | --- |
| 1 | Boot / startup milestones (`boot`) | PENDING | No console `logs/telemetry.log` or `logs/klog.log`; full-startup six-milestone trace is unmeasured on hardware. |
| 2 | GNM first-light (`gnm_firstlight`) | PENDING | No console `first-light: RESULT PASS` / `rejected=0`, no `captures/gnm_firstlight.png`; PSBC `.sb` shaders not staged on a console run. |
| 3 | 2D UI first render (`ui_2d`) | PENDING | No console `ui_2d: RESULT PASS` / `captures/ui_2d.png`; p82 records the `ui2d:` vs `ui_2d:` emitter mismatch. |
| 4 | Audio output (`audio`) | PENDING | No console `open=true running=true sampleRate=48000 channels=2 deviceErrors=0` keys; host/fpPS4 audio is not evidence. |
| 5 | Video playback (`video`) | PENDING | No console `video: RESULT PASS` / `captures/video*`; p82 records the `video-smoke:` vs `video:` mismatch. |
| 6 | DualShock 4 input (`pad`) | PENDING | No physical DS4 mapping/deadzone run on console. |
| 7 | Saves (`saves`) | PENDING | No console `saves: RESULT PASS`; p82 records no saves emitter and a save-root drift (`/data/DGR-PS4` vs older `/data/DrunkenGoddessReflux`). |
| 8 | Telemetry and fatal path (`telemetry_fatal`) | PENDING | No clean console telemetry and no console `logs/fatal_injection.log`; p82 records fatal injection is host-only and MEMORY snapshots are unscheduled. |
| 9 | On-console CLI commands (`console_commands`) | PENDING | No console `console_commands: RESULT PASS`; p82 records no emitter. |
| 10 | Console and workstation cleanup (`cleanup`) | PENDING | No console `cleanup: RESULT PASS`; staging removal/XMB restore never executed. |
| 11 | Evidence manifest | PENDING | No final console evidence tree exists. The three-file p31 attempt manifest verifies (see section 2) but is not a release-gate pass. |
| 12 | Workflow evaluation | PENDING | `evaluate` and `signoff --strict` exit 3 on the p31 attempt run (0 PASS / 10 subsystem PENDING); never exited 0. |

Totals: **PASS 0, PENDING 12, FAIL 0**.

## 2. p31 blocked hardware-validation attempt (verified evidence)

- Task/branch: `p31`, owner agent-7, branch `agent-7/p31` @
  `58e74e593261ee232b434716f025b18799656b57` (done ref present;
  `reports/tasks/p31.md` sha256 `0fdf631c…`, 19,262 B).
- Console reachability (`tools/ps4/p31_console_reachability.py`, TCP
  connect-only): 8,186 hosts scanned across the workstation IPv4 subnets on
  ports 2121/9090/3232/744, **32,744 connect attempts, 0 open endpoints,
  `console_reachable=false`**. Committed copy
  `analysis/ps4/p31/console_reachability.json` sha256 `68d3a099…` (640 B);
  the raw run-dir copy hashed `9a46eaae…` in the p31 report.
- Attempt run dir (outside git): `C:\dgps4-cache\device-evidence\run-p31-20261230`
  on agent-7, run id `p31-20261230`, startup profile `full-startup`.
  - `evidence_manifest.py <run> --verify --json`: **exit 0**, `ok=true`,
    `checked=3`, 23,845 B, manifest sha256
    `8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776`.
  - `device_run.py evaluate <run> --full-startup --strict-frames --require-manifest --json`:
    **exit 3**, `overall=pending`, `pass=0 fail=0 pending=10 total=10`,
    `manifest=ok`; `run_record.json` sha256 `175af4c3…`.
  - `device_run.py signoff <run> --out <run>/signoff.md --strict`: **exit 3**,
    `overall=PENDING`; `signoff.md` sha256 `0f6e480c…`.
  - Gate record `analysis/ps4/p31/gate_status.json` sha256 `103b3022…` (18,195 B);
    emulator attempt summary `analysis/ps4/p31/host_attempts_summary.json`
    sha256 `8d3168ce…`.
- Host-only emulator check (never hardware evidence, logs kept outside the run
  dir): stock fpPS4 v0.0.1 + Mesa lavapipe on the GPU-less Windows RDP cannot
  load the fake PKG (`is unknow file type:544E437F`) and per-ELF exits
  `0xE0465043` / `0xC0000005` with no markers or captures. The CI artifacts
  used for that check were pre-p29/p30 builds from workflow run `52607217864`.
- Interpretation: p31 is a **truthful blocked attempt**, not a hardware pass.
  Its manifest proves only that the hashing/verification/evaluator tooling
  works on a three-file host-only run tree.

## 3. Marker contract gaps to close before a console run (p82)

Branch `agent-32/p82` @ `26ee996267f1d6571ad7a3ce171b3bd4a851409f`
(`analysis/ps4/device_markers.json` sha256 `163e2e17…`, 85,203 B;
`docs/ps4/device_markers_wave5.md` sha256 `36c5fee0…`; offline marker selftest
118/118). Known mismatches/missing emitters on the audited tree:

| Item | Current state |
| --- | --- |
| `ui_2d` marker | `dg_ps4_ui2d` prints `ui2d:`; evaluator expects `ui_2d:` |
| `video` marker | `dg_ps4_video_smoke` prints `video-smoke:`; evaluator expects `video:` |
| `saves` marker | no source emits `saves:`/`save: RESULT PASS` |
| `console_commands` marker | no source emits `console_commands: RESULT PASS` |
| `telemetry_fatal` | fatal injection host-only; MEMORY snapshots not scheduled in the PS4 entry |
| Save root | `/data/DGR-PS4` in newer work vs `/data/DrunkenGoddessReflux` in older docs |
| PSBC shaders | `.sb` binaries absent for on-console GNM first-light |
| Release sign-off profile | release requires `--full-startup --strict-frames --require-manifest`; the three-milestone skeleton profile is bring-up only |

## 4. Release artifact status (final v2 NOT published)

- **Final wave-5 v2 bundle / full-mode fake PKG v2 / split release: NOT
  PUBLISHED as of 2026-12-30.**
- Reason/blocker: `p30` (agent-4, helper agent-37) has no pushed branch or
  committed release manifest/PKG/SHA256SUMS at audit time; it depends on the
  wave-5 runtime ELF (`p28`, in progress) and device markers (`p29`, in
  progress), and console validation (`p31`) is blocked with no console.
- No tracked `*ps4-fake-pkg-v2*`, `*pkg-v2*` or `*bundle*v2*` artifact exists
  in the tree. Do not present v1 artifacts as the final deliverable.

Historical pre-wave-5 bundle metadata (superseded reference only, **not** the
final wave-5 v2 release):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/bundle/manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `analysis/bundle/budget_report.json` | 22,408 | `b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701` |
| `analysis/bundle/bundle_lock.json` | 21,241 | `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5` |
| `analysis/bundle/sha256_index.json` | 15,061 | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| `analysis/bundle/SHA256SUMS` | 8,165 | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |

## 5. Independent p85 audit references (helper branches, in progress)

| Branch @ commit | Artifact (bytes, SHA-256) | Result |
| --- | --- | --- |
| `agent-58/help-p85` @ `5b73306dc249edddb3a3a00c1b17ea1fefc3ce89` | `analysis/release_gate/signoff_12gate_truth_agent58.json` (22,524 B, `6de9935a2ed0a40e0d85b8ce0fb75ca49c28f7e8c7633b0696a36fc916f039e4`) | 12/12 gates PENDING, 0 PASS/FAIL, 0 tracked/fs console evidence, 24 stale wave-4 doc lines flagged |
| `agent-8/help-p85` @ `20d93237a2563af6cd1c67a63a2ec0f84fb25c94` | `analysis/release_gate/doc_audit_agent8.json` (41,007 B, `6b9bb21d4309c6de820be5ced80aaab71cfb58e3b4caabc8c07a0d333ffbd4e4`) | `BLOCKED_NOT_RELEASE_READY`; 19 stale claims (8 high/11 medium); 393 links checked, 0 missing; signoff 12/12 PENDING |
| `agent-21/help-p85` @ `5b4c405864ea8f92a7d24aa90c9113698871805a` | `analysis/release_gate/parity_placeholder_evidence.json` (22,733 B, `026cd13a1ef68f42aa9a48e17009febc47f646cf18ad91e43be87773e6e89d05`) | baseline complete, `BLOCKED_NOT_RELEASE_READY`; p77 baseline 716 genuine placeholder/stub findings (137 blocker/525 high/54 medium) across 104 files; original-vs-port parity NOT demonstrated (0 original goldens, 0 real frame pairs); 0/12 PASS, 12 PENDING |

p85 owner agent-2 has not delivered the final aggregate at audit time; all three
helpers agree the tree is not release-ready and hardware gates are PENDING.

## 5b. Owner p33 reconciliation branch audit (`agent-30/p33` @ `b1cedfce`)

Owner agent-30 delivered branch `agent-30/p33` @
`b1cedfce8489c364e52fe77a8e4fbac804283d57` (committed 2026-12-30T14:01:45Z;
board-done 14:02:35Z) adding `docs/RELEASE_NOTES.md`,
`analysis/release/release_snapshot.json`,
`analysis/release/wave5_branch_inventory.json` and reconciling README,
project status, the wave-5 plan, the sign-off table and RELEASE_GAPS. This
helper re-audited that branch with `tools/ps4/release_gate/p33_doc_truth_check.py`
(22/22 unit tests OK):

- Sign-off table: **0 PASS / 12 PENDING / 0 FAIL**; hardware record has 12
  placeholder-only fields, 0 fabricated values.
- Release notes: v2 explicitly NOT PUBLISHED; historical v1 assets labelled
  historical; all 30 64-hex hash occurrences resolve (5 repo file hashes, 21
  hashes recorded in committed `analysis/release/*.json` evidence, 4
  context-labelled branch-only artifacts), 0 unresolved.
- Links: 374 relative Markdown links checked across the five audited docs,
  0 missing.
- Independent live GitHub Releases API check (unauthenticated, public):
  4 tags only (`originals`, `bundle-uniform720-v1`, `ps4-fake-pkg-v1.0`,
  `agent-state`), no v2-like tag; all **108/108** game-release assets
  (1 + 102 + 5) had sizes and SHA-256 API digests identical to
  `analysis/release/release_snapshot.json` (0 mismatches).
- Independent ref checks: 74/74 inventory done-branch head SHAs matched live
  `origin` refs; p84 plan files matched their recorded hashes (117,860 B
  `06f64f63…` and 40,642 B `2f5ebcd5…`); p66 report contains both recorded
  tooling PKG/part hashes.
- One medium doc-link finding remained: `README.md` does not link
  `docs/ps4/real_port_plan.md` (no false claim). Checker result on that branch:
  `FAIL`, checks 11/12, violations 1 (medium 1, high 0).
- Snapshot timing: the 13:52Z board snapshot predates the board-done marks for
  p31 and p33; it is truthful as a timestamped snapshot. Helper live check at
  ~14:08Z showed 232 tasks: 220 done, 12 claimed, 0 open (76 p done, 9 p
  claimed).

## 6. Reproduce

```powershell
# Device helper offline selftest (tooling only, not console evidence)
python scripts\ps4\device\selftest.py

# Truth check of the final documentation set (exit 0 only when docs are consistent)
python tools\ps4\release_gate\p33_doc_truth_check.py --root . --out analysis\ps4\p33\doc_truth_audit_agent15.json
python -m unittest tools.ps4.release_gate.test_p33_doc_truth_check -v

# Start a fresh blocked-attempt run without a console and re-run the evaluator
python scripts\ps4\device\device_run.py init-run C:\dgps4-cache\device-evidence\run-p33-attempt --run-id p33-attempt --full-startup
python scripts\ps4\device\evidence_manifest.py C:\dgps4-cache\device-evidence\run-p33-attempt --run-id p33-attempt --note "no console; host-only attempt"
python scripts\ps4\device\evidence_manifest.py C:\dgps4-cache\device-evidence\run-p33-attempt --verify --json
python scripts\ps4\device\device_run.py evaluate C:\dgps4-cache\device-evidence\run-p33-attempt --full-startup --strict-frames --require-manifest --json
python scripts\ps4\device\device_run.py signoff C:\dgps4-cache\device-evidence\run-p33-attempt --out C:\dgps4-cache\device-evidence\run-p33-attempt\signoff.md --strict

# Re-run the independent audits from their helper branches (after fetching them)
git fetch origin agent-58/help-p85 agent-8/help-p85 agent-21/help-p85
git show origin/agent-58/help-p85:analysis/release_gate/signoff_12gate_truth_agent58.json
git show origin/agent-8/help-p85:analysis/release_gate/doc_audit_agent8.json
```

Expected without a console: the attempt manifest verify exits 0, `evaluate`
exits 3 (`pass=0 fail=0 pending=10`), `signoff --strict` exits 3 (`PENDING`).
A real console run requires a jailbroken/GoldHEN PS4 on the same LAN with FTP
2121, BinLoader/Payload 9090, Klog 3232 (and ps4debug 744 optional); the full
runbook and exact commands are in the p31 report (`reports/tasks/p31.md` on
`agent-7/p31`) and `analysis/ps4/p31/gate_status.json` → `console_runbook`.
After the console run, populate `logs/` and `captures/`, create and verify
`evidence_manifest.json`, run `evaluate --full-startup --strict-frames
--require-manifest` (must exit 0, 10/10 subsystems PASS), then `signoff --strict`
(must exit 0), archive the run dir outside git, and only then update the 12-gate
table and the hardware record in
[`release_signoff.md`](release_signoff.md).

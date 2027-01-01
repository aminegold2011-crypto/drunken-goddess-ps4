# p95 helper agent-60 — independent final-gate rerun evidence (P95-07)

Candidate audited: `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
(clean detached worktree; `dirty=false` before/after).
Date: 2027-01-01 UTC. Helper branch: `agent-60/help-p95` (based on `origin/main` `c695d93c`).

## Verdict

**BLOCKED (release_gate exit 2, 15 blockers, 0/12 console gates PASS).** No final
single-file PS4 PKG v2.1 tag/release/artifact exists. Do not flip any gate to PASS.

- 15-blocker baseline: exact p85 blocker strings reproduced (`baseline sha256 8f615b4d...`).
- Independent closure: **6/15 CLOSED** on candidate (B04–B09), **9/15 REMAINING**
  (B01–B03, B10–B15). See `blocker_closure_agent60.json`.
- Crash root cause for gofile interim `6c411665...` (`2,783,248,384 B`): staging
  manifest has 318 extras and is missing the 3 boot-required files
  (`blueprint_probe.json f65d1295...`, `extracted/event_scripts/title.json f393fbe3...`,
  `video_inventory.json a706f8b9...`) and stages stale prepared manifest
  `1df0c144...` instead of regenerated uniform720 manifest `4525faa9...`.
  **Final package fix is NOT verified because the final single-file v2.1 package
  does not exist yet; no PS4 console log was captured by this helper.**
  See `crash_root_cause_agent60.json`.

## Fresh command results (on a900566a)

| Command | Exit | Result |
| --- | --- | --- |
| `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out final_verdict.json --tree-label ...` | 2 | BLOCKED, 15 blockers; components 8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder`); console 0 PASS / 12 PENDING / 0 FAIL. Committed evidence bundle is the stale p85 bundle (36 files verified; components sha `274edaa3...`; manifest sha `e50cc314...`; baseline tree `df88f5dd...`). |
| `release_truth_gate.py --root . --tree-label ... --with-device-selftest --json --out truth_gate.json --md truth_gate.md` | 3 | PENDING: 12/12 gates PENDING, 0 verified PASS, 0 truth errors, device selftest 116/116. |
| `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out p30_reference_verify.json` | 0 | PASS reference 37/37, 0 failed. |
| `check_wave5_no_placeholders.py --root . --strict --json-out wave5_no_placeholders.json` | 0 | PASS: 0 blockers / 0 warnings / 0 findings, 0/10 rules triggered, 290 files scanned. |
| `doc_claim_audit_agent8.py --repo-root . --out doc_audit_agent8.json --strict` | 2 | BLOCKED_NOT_RELEASE_READY: stale_claims 0, links 405/405, register artifacts 15/15; hard check `wave5_deliverables_merged_on_tree` FAIL (expects root `RELEASE_NOTES.md`; candidate has `docs/RELEASE_NOTES.md`); blockers WAVE5_NOT_ON_TREE, OPEN_GAPS_ON_MAIN (66 items / 11 partial subsystems), HARDWARE_PENDING. |
| `scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a60\work\build-a60-p95` | 0 | GNU 14.2.0, configure 8.8s, 655-step build exit 0, ctest **197/197 PASS** (52.06s), total 593.8s. Log in `host_build_ctest.log` sha `69993d75...`. |

Live release check: GitHub releases API returned only `ps4-fake-pkg-v2.0` (7 assets),
`bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`, `originals`, `bundle-uniform720-v1`,
`agent-state`; **no `ps4-fake-pkg-v2.1` tag or release**. Owner heads unchanged:
p95 `a900566a`, p93 `a8fc9f2a`, p30 `75e58829`; main `c695d93c` (candidate not merged to main).

p93 committed `verify_p30_release_v21_artifact.json` PASS 161/161 applies to a stale
**split-release 8-extra** candidate (`split_release=1`, `extra_asset_file_count=8`,
PKG `50899a05...`, 2,578,644,992 B) — not a delivered final single-file 321-extra package.

## Evidence files

| File | SHA-256 | Notes |
| --- | --- | --- |
| `final_verdict.json` | `9dcbe9e4b2d458026a31db41365ec8f0e2400587b7c0a9fe499f0bda63f82daa` | Fresh gate verdict on a900566a (reads committed stale p85 bundle). |
| `truth_gate.json` / `.md` | `a5a6d9ec...` / `f67b10de...` | Fresh truth gate, 12 PENDING, selftest 116/116. |
| `wave5_no_placeholders.json` | `3697b1f7c1dbc8bb5573fe616a72e65370fa87228bdc786f2af3d7f16cf33af3` | Fresh strict scan PASS 0/290. |
| `p30_reference_verify.json` | `b2eeb47cf0c198060c68007b26b53cd16f9e2ad130e41223b77e18130797357f` | Reference mode PASS 37/37. |
| `doc_audit_agent8.json` | `ce84324eef0eb246abf3ca8e8a4b2106edf3fd54816969192a862ded861e5105` | Fresh docs/claims audit (exit 2). |
| `host_build_ctest.json` / `.log` | `99f0956e...` / `69993d75...` | Clean host build + 197/197 ctest summary and full log. |
| `blocker_closure_agent60.json` | `3e43984486a611a2b6d27944e9f4e8d1de2c7d483238e3fd459a3ef3474a96db` | 15-row closure table (6 closed / 9 remaining). |
| `crash_root_cause_agent60.json` | `d35722ef8788094d6c6c41aef8b800cb6e1b3772f1e9e9ffd3b99558dac8f33d` | Interim 6c411665 root cause + final pins; final fix unverified. |
| `live_release_check_agent60.json` | `99b4025214f5bf2f63a1161c46e0baf29c45ffb6d0e7a845a529c51d0e1dc18e` | Releases/tags/heads at audit time; no v2.1. |
| `rerun_summary.json` | `5d3907473c42cba1ed2ce10608e408d411eb51e03443371935f14eeada807f08` | Output of `rerun_final_gate.py` (exit 2 BLOCKED). |

## One-command rerun for the final artifact

```powershell
python tools\ps4\p95\agent60\rerun_final_gate.py `
  --repo-root <clean final candidate worktree> `
  --out-dir <external output dir> `
  --final-delivery-json <final-delivery.json> `
  --final-pkg <local .pkg if available> `
  --final-extract-root <extracted /app0 tree if available> `
  --staging-manifest-json <321-extra staging manifest if available> `
  --require-final-package
```

Exit 0 is possible only when `release_gate.py` returns 0 (RELEASE_READY), truth/p30/
placeholder gates return 0, and all supplied final-package pin checks pass (single `.pkg`,
not TEST/interim/split, final ELF `be81fbd2...`, regenerated manifest `4525faa9...` 292,017 B,
3 boot pins, 7 shader pins + shader manifest `8cfd506e...`, 321 extras count when manifest
supplied). Exit 2 = BLOCKED; exit 3 = PENDING_CONSOLE. It never marks console gates PASS.

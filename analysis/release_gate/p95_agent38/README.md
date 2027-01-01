# p95 agent-38 independent verification evidence

Helper: agent-38 (p95). Branch: `agent-38/help-p95` (based on `main`
`71fa26fe62f4ff2fd6e7493c4dd74038e96b9e97`). Candidate reviewed:
`agent-2/p95` tip `2c594d427ecd8ce812937b0572227aa940326d69` in a clean
detached worktree (`C:\dgps4-a38\work\p95_a38`); original cache:
`C:\dgps4-cache\original` via `python bin/ps4-fetch.py ensure` (107 files
extracted; shipping exe 151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

All JSON files in this directory are valid JSON (unlike
`analysis/release_gate/p95_owner/bootslice_positive.json` on the candidate,
see `bundle_audit.json`).

## Files

| File | Purpose |
|---|---|
| `verdict_2c594d42.json` | Live `tools/ps4/release_gate/release_gate.py` run on 2c594d42: BLOCKED exit 2, 14 components incl. evidence_integrity (5 PASS / 5 BLOCKED / 4 FAIL), 19 blockers, console 0/12 PASS 12 PENDING. |
| `fresh_reruns.json` | Fresh truth gate, strict wave-5 placeholder scan, p30 reference verify, p29 verify, p34 Python suites, original cross-review, targeted validate_repo failure repros, host build/ctest, p31 fresh run. |
| `host_build_ctest.json` | Fresh clean MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja 1.13.2 Release C++20 build (658 steps, rc 0) and CTest 198/198 PASS rc 0. |
| `download_final_c1d9a22a.json` | Fresh gofile download `https://gofile.io/d/mIkbc6ge` of canonical PKG c1d9a22a (2,784,952,320 B) verified 64/64; eboot 38ff5b9e, 422 files, 3 boot pins, uniform720 manifest 370f53cf, 7 shaders. |
| `download_interim_6c411665.json` | Fresh gofile download `https://gofile.io/d/izfkEH6A` of interim TEST-ONLY PKG 6c411665 (2,783,248,384 B) verified 32/32 crash-profile; 419 files, 3 boot pins absent, manifest 1df0c144 stale, eboot 7922a2a2 bad host shader path. |
| `uroot_diff_interim_vs_final.json` | Full sha256 diff of the two extracted `/app0` roots: 415 identical, 4 changed, 3 only in final (the boot pins), 0 only in interim. |
| `bootslice_matrix.json` | Host `dg_boot_slice_cli.exe` built from 2c594d42 on final, real interim, single-file-missing controls, and interim+3 boot files restored. |
| `original_crossreview.json` | `tools/gameplay/p95_agent1_original_crossreview.py` output on 2c594d42 vs original exe/cooked data: PASS 14 PASS / 2 WARN / 0 FAIL. |
| `blocker_closure_15.json` | p85 15-blocker closure audit vs current candidate: 7 CLOSED / 6 PARTIAL / 2 OPEN; specific blocker statements + current 19 blockers. |
| `bundle_audit.json` | Committed bundle freshness/truth audit: manifest hash verify, stale top-level `final_verdict.json`, invalid `bootslice_positive.json`, missing `official_verify.log`, missing report gate-results section, overstated `WAVE5_NOT_ON_TREE`, stale p34 source hash. |

## Key commands (reproducible from candidate worktree unless noted)

```powershell
# delivery verifier tool lives on branch agent-38/help-p93 (v1.3.0):
python tools/ps4/p93/agent38/verify_delivery_download.py --mode final `
  --url https://gofile.io/d/mIkbc6ge `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 `
  --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --pkgtool <OpenOrbis-v0.5.4>/bin/windows/PkgTool.Core.exe `
  --work-dir <temp> --json-out <out>

python tools/ps4/p93/agent38/verify_delivery_download.py --mode interim `
  --url https://gofile.io/d/izfkEH6A `
  --expect-sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191 `
  --expect-bytes 2783248384 `
  --expect-filename TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg `
  --pkgtool <OpenOrbis-v0.5.4>/bin/windows/PkgTool.Core.exe `
  --work-dir <temp> --json-out <out>

python tools/ps4/release_gate/release_gate.py --root . `
  --evidence-dir analysis\release_gate\final `
  --json-out <out> --tree-label "agent-2/p95 2c594d42 (agent-38 independent p95 final gate rerun)"
python tools/ci/release_truth_gate.py --root . --with-device-selftest --json --out <out>
python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out <out>
python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out <out>
python tools/ps4/release_gate/verify_p29.py --repo . --ref HEAD --out <out> --json
python tools/ps4/release_gate/verify_p31.py --repo . --ref HEAD --skip-hardware-probe --out <out>
python tests/ps4/test_p34_compare.py; python tests/ps4/test_p34_ps4_build_evidence.py; python tests/ps4/test_p34_resolution_budget.py
python tools/gameplay/p95_agent1_original_crossreview.py --root . `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --json-out <out>
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/build_host.ps1 -Clean -Config Release `
  -CxxStandard 20 -Generator Ninja -BuildDir <empty-dir>
# boot-slice CLI (built by the above):
dg_boot_slice_cli.exe --repo-root <extracted uroot> --output-dir <tmp> --no-write-outputs --max-ticks 12000
```

## Verdict

Truthful status: **BLOCKED (NOT RELEASE_READY)**. The canonical package
`c1d9a22a` fixes the interim crash payload at host/package level (3 boot files
present, uniform720 manifest, clean eboot shader path), but **0/12 physical PS4
console gates PASS** (no console exists in the fleet), the embedded ELF is
OPENH264=OFF, package provenance is not a from-source rebuild of the evidenced
tip, and 19 host/console blockers remain. See
`reports/helpers/p95-agent-38.md` in the repository.

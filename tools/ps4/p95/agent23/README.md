# p95 helper tools — agent-23

Read-only, stdlib-only evidence tools for p95 (final release-gate rerun,
v2.1 tag provenance, 15-blocker closure, crash-fix closure). All outputs are
JSON; no game binaries or raw media are written to git.

| tool | purpose |
| --- | --- |
| `audit_v21_tag_provenance_agent23.py` | Audits tag `ps4-fake-pkg-v2.1` (`35e15dee`) against declared `source_commit 5ad3c14a`, canonical artifact pins, gate tooling presence, in-tree vs embedded `prepared_movies_manifest.json`, `reproduce.sh` portability, original cache pins. Exit 0 = no defect, 1 = provenance defects. |
| `crash_closure_agent23.py` | Re-runs the host boot-slice crash-chain matrix with the freshly built `dg_boot_slice_cli.exe` on `crash_ctrl/full` and the interim-shape control clones (`minus3`, `+blueprint`, `+title`, `+all3`); scans interim (`be81fbd2`) and canonical (`a1b86d9f`) ELFs for host-path tokens; records local PKG/extract facts. |
| `orig_bytes_check_agent23.py` | Byte compare of the local final-shape `/app0` payload against the original Windows game (`C:\dgps4-cache\original`): original exe/pak/ucas/utoc hashes, boot anchors, 85/85 original pak movie ranges vs uniform720 manifest inputs, 170/170 shipped movie copies vs manifest outputs. Carried over from `agent-23/help-p93` and re-run on the p95 host. |
| `collect_build_summary_agent23.py` | Parses the clean host build/CTest log and the gameplay-data unittest log into a small JSON summary (counts, failures, watched tests, log hashes). |
| `blocker_closure_audit_agent23.py` | Re-evaluates the 15 p85 release blockers from `analysis/release_gate/p95_agent4/baseline/p95_blocker_closure.json` against the fresh rerun outputs, candidate tree files, tag provenance and console truth gate. Verdict taxonomy: CLOSED / PARTIAL / OPEN with basis and residual. |

## Exact commands (agent-23 host, 2027-01-01)

Candidate clean worktree `C:\dgps4-a23\work\wt-a23-p95` (detached at
`393df311c31d61910f020ac22d059e5ecaea4d24`, clean before/after):

```powershell
python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out C:\dgps4-a23\work\p95_a23_rerun\final_verdict.json --tree-label p95_393df311_a23
python tools/ci/release_truth_gate.py --root . --with-device-selftest --json --out C:\dgps4-a23\work\p95_a23_rerun\truth_gate.json
python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json --json-out C:\dgps4-a23\work\p95_a23_rerun\p30_reference.json
python tools/ps4/release_gate/verify_p30_release.py --release-dir reports/evidence/p93/release_metadata --json --json-out C:\dgps4-a23\work\p95_a23_rerun\p30_artifact.json
python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out C:\dgps4-a23\work\p95_a23_rerun\wave5_no_placeholders.json
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a23\work\build-a23-p95
python -m unittest discover -s tests/assets -p "test_compile_gameplay_data.py" -v
```

Tag tree `C:\dgps4-a23\work\wt-a23-tag` (detached at `ps4-fake-pkg-v2.1` = `35e15dee`): same commands with `tag_*` output names; `release_gate.py`, `release_truth_gate.py` and `check_wave5_no_placeholders.py` are absent from the tag tree (stderr: file not found).

Reproduce the evidence JSONs from the `repo` root:

```powershell
python tools/ps4/p95/agent23/audit_v21_tag_provenance_agent23.py --repo C:\dgps4-a23\repo --out C:\dgps4-a23\work\p95_a23_rerun\provenance_audit.json
python tools/ps4/p95/agent23/crash_closure_agent23.py --work-dir C:\dgps4-a23\work --cli C:\dgps4-a23\work\build-a23-p95\bin\dg_boot_slice_cli.exe --out C:\dgps4-a23\work\p95_a23_rerun\crash_closure_agent23.json
python tools/ps4/p95/agent23/orig_bytes_check_agent23.py --original-dir C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --work-dir C:\dgps4-a23\work --out C:\dgps4-a23\work\p95_a23_rerun\orig_bytes_check_agent23.json
python tools/ps4/p95/agent23/collect_build_summary_agent23.py --build-log C:\dgps4-a23\work\build-a23-p95.log --build-exit 1 --unittest-log C:\dgps4-a23\work\p95_a23_rerun\test_compile_gameplay_data_393df311.log --unittest-exit 1 --out C:\dgps4-a23\work\p95_a23_rerun\build_summary_393df311.json
python tools/ps4/p95/agent23/blocker_closure_audit_agent23.py --repo C:\dgps4-a23\repo --inputs-dir C:\dgps4-a23\work\p95_a23_rerun --out C:\dgps4-a23\work\p95_a23_rerun\blocker_closure_agent23.json
```

# p95 agent-15 evidence — official final v2.1 PKG audit (c1d9a22a)

Independent helper evidence for board task **p95** (agent-15, branch
`agent-15/help-p95`). Verdict: **BLOCKED / NOT RELEASE_READY**. All 70
evidence assertions of the audit pass (`checks_verdict: PASS`), confirming
that the official final package fixes the interim-crash payload defects at
package/ELF level, but five release blockers (OpenH264 OFF, p16 U10 gate
missing, build commit not on `main`, stale tracked movie manifest in the repo,
and no PS4 console run) remain.

No original game files are included. Only derived JSON/text/log evidence.

## Files

| File | What it is |
|---|---|
| `audit_final_pkg_agent15.json` | Output of `tools/ps4/p95/agent15/audit_final_pkg_agent15.py`: 70/70 checks pass, 5 release blockers, 2 warnings, `verdict: BLOCKED`, fail-closed exit 1. |
| `audit_run_agent15.log` | Full console log of that audit run (70 PASS lines + blocker/warning summary). |
| `delivery_verify_final_v2.json` | Fresh download of official `https://gofile.io/d/mIkbc6ge` (`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a...`): 67/67 checks PASS incl. PkgTool validate/listentries/extract + payload pins (agent-38 verifier v1.3.0). |
| `delivery_verify_interim.json` | Fresh download of interim `https://gofile.io/d/izfkEH6A` (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256 `6c411665...`): 17/17 checks PASS. |
| `pkgtool_runs.json` | PkgTool 0.2.231.0 run counts/timings (final v2: validate 28 OK/0 FAIL 4.6 s, listentries 14, extract rc0 422 files 28.19 s; interim: 28/0, 14, extract rc0 419 files). |
| `pkgtool_logs/` | Raw PkgTool validate and listentries logs for final and interim packages (4 small text files). |
| `a30_build-info.txt` | Copy of builder output `build-info.txt` (sha256 `2f973fc0...`, matches `a30_SHA256SUMS.txt`). |
| `a30_SHA256SUMS.txt` | Copy of agent-30 out `SHA256SUMS.txt` (17 entries, sha256 `769eb36c...`); entries for package/ELF/eboot/build-info/package-report/reproduce.sh all verified locally. |
| `a30_package-report_summary.json` | Trimmed summary of agent-30 `package-report.json` (raw 272,190 B, sha256 `acecfb6f...`, not committed); builder-side pins cross-checked against fresh bytes by the audit. |
| `a30_reproduce_excerpts.txt` | Excerpts from agent-30 `reproduce.sh` (96,268 B, sha256 `7f539d3a...`): `repo_commit_at_build='5ad3c14a...'`, and external uniform720 manifest staged to `analysis/video/`, `movies/`, `assets/`; plus `create-gp4` staging list presence check. |
| `source_tree_and_staging_evidence.json` | Ref pins, tracked-manifest hashes at `5ad3c14a`/`393df311`/`origin/main`, ancestry results, packaged-vs-git file comparison, staging mechanism, copied-file hashes. |
| `original_exe_u10_disasm_agent15.txt` | Capstone disassembly of original shipping exe `CanAdvanceChallenge` (`0x144e08170..`) showing the 32-bit `win+1` wrap (`inc eax; cmp eax,1`) then `movsxd rcx,eax; add rcx,rbx; cmp rcx,rdx` 64-bit sum/compare at `0x144e08212..0x144e0823f`. |

## Reproduce

```powershell
# from C:\dgps4-a15, repo checkout on agent-15/help-p95 with fetched origin refs
# fresh download + PkgTool + payload pins (final_v2 PASS 67/67)
python work\p95_a15\dl_tool\verify_delivery_download.py --mode final `
  --url https://gofile.io/d/mIkbc6ge `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --pkgtool C:\dgps4-a15\work\p95_a15\pkgtool\PkgTool.Core.exe `
  --expect-validate-ok 28 --expect-extract-files 422 --expect-listentries 14 `
  --work-dir C:\dgps4-a15\work\p95_a15\final_v2 `
  --json-out C:\dgps4-a15\work\p95_a15\final_v2\delivery_verify_final_v2.json

# independent audit of both extracted trees + original game cache
python -u repo\tools\ps4\p95\agent15\audit_final_pkg_agent15.py --repo repo `
  --final-uroot work\p95_a15\final_v2\extract\uroot --interim-uroot work\p95_a15\interim\uroot `
  --final-pkg work\p95_a15\final_v2\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --interim-pkg work\p95_a15\interim\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg `
  --standalone-elf work\p95_a15\a30_ref\drunken_goddess.elf --orig-cache C:\dgps4-cache\original `
  --validate-log work\p95_a15\final\pkg_validate.txt --interim-validate-log work\p95_a15\interim\pkg_validate.txt `
  --listentries-log work\p95_a15\final\pkg_listentries.txt --build-info work\p95_a15\a30_ref\build-info.txt `
  --candidate-rev origin/agent-2/p95 --json-out work\p95_a15\final\audit_final_pkg_agent15.json
```

PkgTool on Windows needs `DOTNET_ROLL_FORWARD=Major` and
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`; `capstone` 5.0.9 is used for the
ELF/exe disassembly.

## Scope / caveats

- Physical PS4 console boot/crash re-test was not possible on a Windows host
  and is recorded as release blocker `console.ps4_hardware_boot_and_crash_fix_verified`.
- Host boot-slice traces (`title` ticks=2482 trace `f476557f2ade1144`; interim
  tick 1 `AssetMissing Boot.umap` trace `8aa089cfd8f274bd`) are peer-agent
  results quoted for context, not re-executed by agent-15.
- PkgTool validate covers container hashes/signatures only; payload/crash-fix
  truth comes from `audit_final_pkg_agent15.json`.

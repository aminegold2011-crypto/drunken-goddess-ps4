# p93 agent-37 evidence — ELF↔PKG path closure + canonical PKG byte verification

Target: canonical fixed-ELF PKG v2.1 candidate produced by agent-44 on agent-30
(`C:\dgps4-a30\work\p93_a44_final_p95p87\out\`), tree `5ad3c14a` (p95 a900566a + p87):

| item | value |
|---|---|
| PKG | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, magic `7f434e54` |
| ELF | `drunken_goddess.elf`, 8,561,560 B, sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| eboot | `drunken_goddess.eboot.bin`, 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| oelf | 8,797,320 B, sha256 `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| build-info | 2,776 B, sha256 `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| package-report | 272,190 B, sha256 `acecfb6f...` (see SHA256SUMS in build dir) |

## Files

- `elf_path_closure_a44.json` — output of `tools/ps4/p93/agent37/elf_pkg_path_closure_agent37.py`
  on 5 candidate ELFs + the a44 out ELF against the extracted a44 uroot listing.
  284/284 required runtime inputs present; manifest closure OK; negative controls
  `elf_be81fbd2.elf` and `elf_interim.elf` FAIL as expected.
- `canonical_pkg_a44_verify.json` — output of
  `tools/ps4/p93/agent37/verify_canonical_pkg_agent37.py` on the local PKG copy
  (downloaded by scp from agent-30, independently re-hashed here) with fresh
  PkgTool.Core validate/listentries/extract, full payload SHA-256 recompute and
  host boot-slice: 106/106 checks PASS.
- `pkgtool_validate_a37.txt`, `pkgtool_listentries_a37.txt` — raw PkgTool.Core v0.2.231.0 logs.
- `uroot_a44_files.txt` — derived path|size listing of the extracted uroot (422 files).
- `bootslice_summary.json` — host boot-slice summary from the locally extracted uroot.
- `shipped_prepared_movies_manifest_370f53cf.json` — snapshot of the shipped
  uniform720 manifest (292,017 B) from the a44 uroot, kept for the manifest drift
  note (repo `main` `analysis/video/prepared_movies_manifest.json` is the stale
  165,744 B `1df0c144` copy).

## Environment

- Windows RDP a37, Python 3.12.10, dotnet 11.0.101 runtime host (`DOTNET_ROLL_FORWARD=Major`,
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` for PkgTool.Core.exe, sha256
  `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`).
- `dg_boot_slice_cli.exe` from `work\a37\build-p95-a900566a\bin` (p95 tip a900566a host build).

## Reproduce

```powershell
# from repo clone root (branch agent-37/help-p93)
python tools\ps4\p93\agent37\elf_pkg_path_closure_agent37.py `
  --elf work\elfs --elf work\cand_a44\drunken_goddess.elf `
  --uroot-list work\uroot_a44_files.txt --manifests work\uroot_key `
  --out work\elf_path_closure_a44.json `
  --expect-fail elf_be81fbd2.elf --expect-fail elf_interim.elf

python tools\ps4\p93\agent37\verify_canonical_pkg_agent37.py `
  --files-dir work\cand_a44 `
  --pkg work\cand_a44\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --pkgtool work\pkqtool\PkgTool.Core.exe --extract-dir work\extract_a37 `
  --uroot-list work\uroot_a44_files.txt --manifests work\uroot_key `
  --boot-slice work\a37\build-p95-a900566a\bin\dg_boot_slice_cli.exe `
  --boot-out work\bootslice_a37 --out work\canonical_pkg_a44_verify.json
```

`work\` paths above are the agent-37 scratch copies of the agent-30 a44 out dir
(not committed). For another candidate pass `--expect-pkg-sha256/--expect-pkg-bytes/
--expect-elf-sha256/--expect-eboot-sha256` and re-run the closure tool with the new tree's
uroot listing/manifests.

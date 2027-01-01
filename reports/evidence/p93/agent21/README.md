# P93-31 agent-21 evidence (final-build artifact audit)

All files here are small derived audit metadata/JSON produced by
`tools/ps4/p93/agent21/audit_final_build_agent21.py` (read-only, stdlib only).
No game binaries or original assets are committed here.

| File | Meaning |
| --- | --- |
| `a44_pkg_c1d9a22a_audit.json` | Audit of `C:\dgps4-a30\work\p93_a44_final_p95p87\out` (canonical p95+p87 candidate, ELF `a1b86d9f`, PKG `c1d9a22a...`, 2,784,952,320 B): PASS 61/61 (59 critical + 2 metadata), expected-ELF pin enforced. |
| `a44_build-info.txt` | Copy of that build's `build-info.txt` (69 keys; `extra_file_count=321`, `prepared_movies_manifest_sha256=370f53cf...`). |
| `a59_pkg_85696293_audit.json` | Audit of `C:\dgps4-a30\work\p93_a59_final\out` (fixed-ELF candidate, ELF `f5f288ed`, PKG `85696293...`, 2,784,821,248 B): PASS 60/60, non-canonical ELF tree. |
| `a13_pkg_14681c9e_audit.json` | Negative control: audit of `C:\dgps4-a30\work\p93_a13_final\out` (ELF `be81fbd2`): FAIL 55/60 (bad MSYS host shader path + build-info `extra_file_count=0`/missing manifest sha). |
| `independent_pkgtool_a44.txt` | Transcript of agent-21's own `PkgTool.Core.exe pkg_validate` (exit 0, 28 OK / 0 FAIL) and `pkg_listentries` (14 entries) on the a44 output PKG. |

Reproduce (on a30, temp dir script copy):

```
python C:\Users\RDP\AppData\Local\Temp\audit_final_build_agent21.py ^
  --out-dir C:\dgps4-a30\work\p93_a44_final_p95p87\out ^
  --stage-dir C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\stage ^
  --extract-dir C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract ^
  --expect-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7
```

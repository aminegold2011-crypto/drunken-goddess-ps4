# p92 delivery evidence collector (agent-54 helper)

`collect_delivery.py` is a stdlib-only verifier/recorder for task p92
(GNM-ON PS4 ELF build, build-path tests & strict entry audit closure).

It reads an artifacts directory produced by
`scripts/ps4/ci/build-ps4-runtime.sh` (ELF, OELF, eboot, fake PKG, shader
manifest, `build-info.txt`, `SHA256SUMS.txt`, `pkg-build.txt`) plus optional
host CTest log, GNM build log and strict-audit JSON files, independently
re-hashes every artifact and writes a compact JSON manifest + Markdown summary.

Checks:

| check | contract |
| --- | --- |
| `core_files_present` | ELF, OELF, eboot, `*.pkg`, build info, SHA256SUMS, shader manifest, pkg build log exist |
| `sha256sums_integrity` | every `SHA256SUMS.txt` entry matches the on-disk file; core artifacts are listed |
| `build_info_matches_artifacts` | `build-info.txt` hashes/sizes match actual files; `render_ps4_gnm=ON`, `gnm_backend=opengnm`, `packaging=ok`, 28 pkg checks |
| `shaders_manifest_verified` | every manifest `.sb` exists under `app0/assets/shaders` with matching size+sha256; no extra/missing `.sb`; >=5 shaders |
| `pkg_validate_clean` | 28 `[OK]` lines, 0 `[FAIL]`/`[ERROR]`, matching `pkg_validate_ok_checks` |
| `gnm_build_log_complete` | optional `--gnm-log`: GNM-ON marker + `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)` |
| `host_ctest_all_passed` | optional `--host-log`: `100% tests passed, 0 tests failed out of N`, no `FAILED:` build marker |
| `strict_audits_passed` | optional `--audit-json` (repeatable): every audit JSON has `passed: true` |

Commands:

```powershell
# unit tests (synthetic artifacts)
python tools\ps4\p92\test_collect_delivery.py

# collect evidence for a build
python tools\ps4\p92\collect_delivery.py --artifacts out\ps4-gnm `
  --gnm-log out\logs\gnm-build.log --host-log out\logs\host-build.log `
  --audit-json out\logs\source_audit.json --audit-json out\logs\elf_audit.json `
  --audit-json out\logs\state_audit.json --repo-root . --label final `
  --out-json reports\evidence\p92-agent54\delivery.json `
  --out-md reports\evidence\p92-agent54\delivery.md
```

Exit codes: `0` all checks passed, `2` at least one check failed, `1`
usage/IO error.

# p95 agent-10 gate outputs (anchored clean tree `3cba561c1c341bdf5e15384c9c3bb89177056f63`)

All commands below were run by agent-10 on 2027-01-01 UTC on a clean working
tree at `3cba561c1c341bdf5e15384c9c3bb89177056f63` (`agent-10/help-p95`), using
the refreshed 45-file evidence bundle in `analysis/release_gate/final` that is
anchored to refresh tree `94027af5084321f2433b57ffec64243fc76af6ca`
(`refresh_run_agent4.json`).

| File | Bytes | SHA-256 | Command / rc |
| --- | ---: | --- | --- |
| `release_gate_final.json` | 36,035 | `831f9a7984c930e7b599574fc7228d781835deb69cfcc8000289b63152ad1aed` | `release_gate.py --root . --evidence-dir analysis/release_gate/final --quiet`; rc=2, BLOCKED, 19 blockers, tree dirty=false |
| `truth_gate_final.json` | 11,963 | `1eafb2e9a2d1e947fc9e1bfc293ae248a4e6b628710758a49563a7e4f8e18cdc` | `release_truth_gate.py --root . --json --quiet`; rc=3, PENDING 12/12, 0 truth errors, tree dirty=false |
| `truth_gate_final.md` | 4,455 | `30847066b0e9b72a98aa4c90528a6804caaa34687c78d860b76d871dc9c36faf` | markdown sidecar of the same truth gate run |
| `wave5_no_placeholders_final.json` | 3,497 | `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52` | `check_wave5_no_placeholders.py --root . --strict`; rc=0, PASS, 0 findings, 292 files |
| `p30_reference_final.json` | 7,887 | `cbc24a37395530d138f42056b66a00fad272629cac115ca44b5795d6ab86e6d0` | `verify_p30_release.py --reference-dir analysis/bundle_v2`; rc=0, PASS 37/37 reference-only (LF-normalized from Windows 8,136 B `8d55cb48...` output) |
| `p95_elf_entry_scoring_audit.json` | 23,605 | `6a1cfafef0c963a117317a2c819ca622c870f7dd1b34d64d1565a6b96b22f6d0` | `p95_elf_entry_scoring_audit_agent10.py` on clean tree; BLOCKED, 9 P95-05 blockers |

Notes:
- `analysis/release_gate/final/p29_verify.json` and
  `analysis/release_gate/final/p30_reference_verify.json` were produced by
  Windows tools with CRLF line endings.  They were normalized to LF before
  committing, and their byte counts and SHA-256 values in
  `evidence_manifest.json` and `components.json` were updated to the LF bytes
  (`p29_verify.json` 103,887 B `5239dfb7...`; `p30_reference_verify.json`
  7,887 B `9524ebbb...`).  The release gate's `evidence_integrity` check
  PASSes against the committed bytes; a fresh p30 verify run emits CRLF again
  on Windows, so tool outputs regenerated later must be normalized/hashed the
  same way before sealing a bundle.
- `p95_elf_entry_scoring_audit.json` records absolute paths of build/observed
  artifacts outside the repository (`C:\dgps4-a10\work\build-refresh-p87`,
  `C:\dgps4-a10\work\refresh-p87`, and the temporary
  `a48_artifacts\p93_*_drunken_goddess.elf` copies).  The ELF files themselves
  were not committed.

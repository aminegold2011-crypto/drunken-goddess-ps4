# p93 release packaging / documentation consistency audit (agent-1 helper)

`audit_p93_release_consistency.py` is a fail-closed, stdlib-only auditor that
checks that the committed p93 release documentation (`reports/tasks/p93.md`),
the committed release evidence (`reports/evidence/p93/**`) and the final
single-file `ps4-fake-pkg-v2.1` delivery metadata all agree, and that the
artifact shape obeys the wave-5 plan and the 2026-12-30 19:02Z / 19:35Z user
directives (ONE single full `.pkg` hosted on a large-file host, not split
parts; runtime-complete staging; final p92 GNM-ON ELF; v2.0 superseded).

## Usage

```powershell
# Audit the final owner branch / published tree (PASS = exit 0, FAIL = exit 1,
# PENDING_FINAL = exit 5 when the final delivery/report is not committed yet):
python tools\ps4\p93\agent1\audit_p93_release_consistency.py `
  --git-ref origin/agent-51/p93 `
  --json-out analysis\release_gate\p93_agent1\audit_origin_agent-51_p93.json

# Audit the working tree with a locally downloaded full PKG (streaming sha256):
python tools\ps4\p93\agent1\audit_p93_release_consistency.py `
  --pkg C:\dgps4-a58\work_p93\final\v2.1.pkg --require-final

# Also check the live GitHub tag/release (public API, no token required):
python tools\ps4\p93\agent1\audit_p93_release_consistency.py `
  --git-ref origin/agent-51/p93 --live-github --require-final `
  --json-out analysis\release_gate\p93_agent1\audit_final.json
```

Exit codes: `0` PASS, `1` FAIL, `5` PENDING_FINAL (no blocking contradiction
found, but the final delivery/report is not committed yet; `--require-final`
turns PENDING_FINAL into exit 1).

Unit tests (16 synthetic fixtures, no network / no binaries):

```powershell
python -m unittest discover -s tests\ps4 -p "test_audit_p93_release_consistency_agent1.py" -v
```

## What the final evidence set must contain

| File | Purpose |
| --- | --- |
| `reports/tasks/p93.md` | final task report (Summary / Findings / Changes / Verification / Handoff / Next steps; no `- [ ]`) |
| `reports/evidence/p93/final_delivery.json` | single-file delivery metadata (see `final_delivery.schema.json`): `name`, `size`, `sha256`, `md5`, `downloadPage`/`url`, `label`, optional `prepared_movies_manifest_sha256` |
| `reports/evidence/p93/verify_p30_release_v21_artifact.json` | `tools/ps4/release_gate/verify_p30_release.py` artifact-mode JSON for the **final** PKG (`verdict=PASS`, `mode=release`, `summary.package.sha256` == delivery sha) |
| `reports/evidence/p93/verify_live_release_v21_final.json` | live re-download verifier JSON for the final delivered single-file PKG (contains the final sha256, `verdict=PASS`/`ok=true`, `exit_code=0`) |
| `reports/evidence/p93/release_metadata/build-info.txt` | final build-info (`packaging=ok`, `package_mode=full`, `split_release=0`, `extra_asset_file_count=321`, final `elf_sha256`/`elf_bytes`, `pkg_validate` 28/0) |
| `reports/evidence/p93/release_metadata/release-manifest.json` | **single-file** manifest — must not list `.pkg.part-aa`/`part-ab`; `files[]` hashes must match the committed metadata files |
| `reports/evidence/p93/release_metadata/SHA256SUMS.txt` | must match the committed metadata files |
| `reports/evidence/p93/release_metadata/reproduce.sh` | build provenance (`repo_commit_at_build`, `PS4_PACKAGE_MODE='full'`, `PS4_SPLIT_RELEASE='0'`) |

The audit reads evidence from the working tree or a `--git-ref`, never from
hard-coded local RDP paths. `package-report.json` may be omitted from
`release_metadata/` (its hash is pinned in `release-manifest.json`); if it is
committed, its hash/bytes must match the manifest.

## What is enforced

* Report shape, minimum size, no unchecked boxes, p30/live verifier commands
  documented, gofile link present and equal to the delivery URL, v2.0
  supersession stated, console/hardware blockers explicit.
* Final delivery: one `.pkg` (no `part-aa`/`part-ab`, not TEST-INCOMPLETE /
  interim), external large-file host (not a GitHub release asset), sha256/bytes
  not equal to any superseded/stale PKG identity (v2.0 `9fa31ab5...`, old split
  candidate `50899a05...`, interim `6c411665...`, 318-extra candidate
  `625189d9...`, rehearsal `d2711b85...`).
* `build-info.txt` ↔ delivery ↔ p30 JSON ↔ report identity agreement:
  `pkg_sha256`, `pkg_bytes`, `elf_sha256` (one of the two declared final p92
  GNM-ON ELFs `be81fbd2...` 8,424,520 B / `277b75e1...` 8,422,760 B; never
  v2.0 `796913c1...` or rejected `931aa31a`/`d6942f9a`/`abc48516`),
  `extra_asset_file_count == 321`, `split_release == 0`, validate 28/0.
* Staging: report pins 321 extras, the 7 GNM shaders shader-manifest
  `8cfd506e...`, the three boot-required `/app0` files
  (`blueprint_probe.json f65d1295...`, `extracted/event_scripts/title.json
  f393fbe3...`, `video_inventory.json a706f8b9...`) and the regenerated
  uniform720 prepared manifest `4525faa9...` (292,017 B); the stale action-policy
  manifest `1df0c144...` must not be the staged manifest or the
  `build-info.txt`/`reproduce.sh` default manifest path (if present in the
  report it must be labelled stale/action-policy/replaced).
* `reproduce.sh` replays the single-file build: `PS4_PACKAGE_MODE='full'`,
  `PS4_SPLIT_RELEASE='0'`, uniform720 prepared manifest, and recorded
  `PS4_EXTRA_FILES`/`extra_file_at_build` mappings.
* Hash-claim traceability: every 64-hex SHA-256 token in the report must exist
  in committed evidence under `reports/evidence/p93/` or in the pinned
  constant set; the final PKG and ELF hashes must appear in committed evidence.
* `--pkg PATH` hashes a locally downloaded PKG (streaming) and requires
  sha256/bytes/magic `7f434e54`/name agreement.
* `--live-github` requires the `ps4-fake-pkg-v2.1` release to exist, not be a
  draft, carry no split-part or >2 GiB assets, and mention the final sha/URL and
  single-file shape in the release body.

## Scope / limits

This tool audits release documentation, metadata and committed verifier
outputs. It does not re-download the ~2.7 GiB PKG and does not replace the
independent PKG/extraction verifiers (`verify_v21_release_agent58.py`,
`audit_v21_claims_agent25.py`, `verify_release_pkg.py` agent-40, etc.). Console
hardware boot remains PENDING — this tool never claims hardware PASS.

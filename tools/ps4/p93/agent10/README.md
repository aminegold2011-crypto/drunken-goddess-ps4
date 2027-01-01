# p93 release packaging / documentation consistency audit (agent-10 helper, v2.1 successor)

`audit_p93_release_consistency.py` is a fail-closed, stdlib-only auditor for the
**published final** `ps4-fake-pkg-v2.1` release: it checks that the final
`reports/tasks/p93.md` report, the committed release evidence under
`reports/evidence/p93/**`, the embedded ELF/PKG identity, and the live public
GitHub release `ps4-fake-pkg-v2.1` all agree.

It is a fork of agent-1's auditor
(`tools/ps4/p93/agent1/audit_p93_release_consistency.py`, branch
`origin/agent-1/help-p93@fc6d167c`). Agent-1's pins targeted the pre-fix p92
ELFs (`be81fbd2`/`277b75e1`) and the first uniform720 regeneration
(`4525faa9`) and therefore FAILED 4 checks + 1 warning on the published tag
(see `analysis/release_gate/p93_agent10/audit_agent1_baseline_tag.json`).

## Usage

```powershell
# Audit the published tag + live GitHub release + an independently
# downloaded full PKG (single streaming sha256+md5 pass over ~2.78 GB):
python tools\ps4\p93\agent10\audit_p93_release_consistency.py `
  --repo-root . --git-ref ps4-fake-pkg-v2.1 --require-final --live-github `
  --pkg C:\dgps4-a10\work\a10_local_verify\official_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --json-out analysis\release_gate\p93_agent10\audit_tag_v21_live_pkg.json

# Audit the owner branch tip against the published release assets:
python tools\ps4\p93\agent10\audit_p93_release_consistency.py `
  --repo-root . --git-ref origin/agent-51/p93 --require-final --live-github `
  --json-out analysis\release_gate\p93_agent10\audit_branch_tip_d8d0a25f_live.json

# Unit tests (26 synthetic fixtures, no network, no game binaries):
python -m unittest discover -s tests\ps4 -p "test_audit_p93_release_consistency_agent10.py" -v
```

Exit codes: `0` PASS, `1` FAIL, `5` PENDING_FINAL (no blocking contradiction,
but the final delivery/report is missing; `--require-final` turns exit 5 into
exit 1). Verdict is `PASS` only when `failed == 0` and `pending == 0`;
warnings do not block but are listed explicitly.

## Pinned published identities (tag `ps4-fake-pkg-v2.1` = `35e15dee`)

| Item | Pin |
| --- | --- |
| Final single-file PKG | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54` |
| Embedded ELF (clean `/app0/assets/shaders` default, p95+p87) | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B |
| Embedded eboot / oelf | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B) / `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` (8,797,320 B) |
| Source commit (`reproduce.sh` `repo_commit_at_build`) | `5ad3c14af19980e608cbaf7f840f82773c52d967` |
| Tag commit / GitHub release | `35e15deebadc136b9ad76ed51be3d407c6d2afa2` / release id `504364633`, published 2027-01-01T01:00:42Z (prerelease, 8 metadata/verifier assets, no `.pkg` asset) |
| Staged uniform720 manifest (3 copies) | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B, 85/85 1280x720, pack_digest `a670e088...` |
| Bundle / reference file / OpenOrbis | `e74af7a2...` / `11333767...` / `3c7cd5bb...` |
| Shader manifest + 3 boot pins | `8cfd506e...` + `f65d1295...`, `f393fbe3...`, `a706f8b9...` (unchanged from agent-1) |
| Staging shape | 321 extras, 313 `extra_file_at_build` records in `reproduce.sh`, `pkg_listentries` 14, extract 421/421 (unchanged pins) |

Rejected/superseded identities include pre-fix ELFs `be81fbd2...`/`277b75e1...`
(host-mangled `C:/Program Files/Git/...` shader default), `d6942f9a...`,
prefixes `f5f288ed`, `950c7ed0`, `8a3b199b`, unadopted successor ELFs
`9f39fd06...`/`881542f9...`, and stale PKGs `9fa31ab5...` (v2.0),
`50899a05...`, `6c411665...` (interim crash package), `625189d9...`,
`d2711b85...`, `14681c9e...`, plus prefixes `85696293`, `6a334b32`,
`515bfc8f`, `79f913b4`. `4525faa9` (a48 first uniform720 regeneration) is a
superseded staging manifest.

## What changed vs agent-1's auditor

1. **Pins re-targeted to the published v2.1 release** (ELF `a1b86d9f` /
   8,561,560 B, uniform720 manifest `370f53cf`, final PKG `c1d9a22a`,
   eboot/oelf, source commit, tag commit, release assets).
2. **Single-file release schema accepted:** `release-manifest.json` with
   schema `dg.ps4-release-single/1` now passes `release_manifest.schema_single`
   (agent-1 only understood the split schema and warned). Split schema
   `dg.ps4-release-split/1` and any `parts`/split-like file records still fail.
   Manifest `package` must equal delivery and the published PKG identity.
3. **Prefix rejections** via `rejected_elf_reason()` / `stale_pkg_reason()`
   for identities the fleet only ever recorded by 8-hex prefix.
4. **Delivery identity pins:** md5, `single_file`, `split_release`,
   `source_commit`, embedded ELF/eboot/oelf, shader manifest, package-report
   sha, bundle pins, OpenOrbis, 321 extras.
5. **Build-info checks:** eboot/oelf hashes+bytes, `app_eboot_sha256`, shader
   dir not host-mangled, `pkg_listentries_entries=14`, extract checked==matched,
   and the documented `pkg_report_sha256` semantics (the key emitted by
   `scripts/ps4/ci/build-ps4-full-package.sh` holds the final PKG sha, not the
   `package-report.json` file sha).
6. **p30/live evidence hardening:** `p30.counts_all_passed`,
   `p30.build_info_prepared_manifest_uniform720`, `live.checks_failed_zero`,
   `live.checks_all_passed` (64/64), `live.observed_matches_delivery`.
7. **SHA256SUMS hardening:** requires the
   `# full_package=<name> bytes=<n> sha256=<hash>` header, the final `.pkg`
   entry, no split-part entries, all manifest files covered, every non-`.pkg`
   entry present in `release_metadata/` with matching bytes, and no missing
   non-`.pkg` file (fail-closed).
8. **reproduce.sh hardening:** `repo_commit_at_build` must equal the published
   source commit and delivery `source_commit`; the prepared-manifest default
   must be the agent-12 uniform720 `370f53cf` path (neither stale
   `analysis/video/prepared_movies_manifest.json` nor superseded `4525faa9`);
   requires 313 `# extra_file_at_build=` records matching build-info
   `extra_file_list_count`.
9. **`--live-github` now verifies the release assets**, not just the body:
   exact 8-asset set, published API digest/size pins, re-downloaded bytes
   hashed locally (no trust in API metadata alone), no `.pkg`/split asset,
   release target commit == tag commit pin, and each asset compared with its
   committed tag blob. Byte-identical blobs pass; CRLF-only uploads whose JSON
   semantics are equal are reported as a single warning; any other difference
   fails.
10. **`--pkg` computes sha256 + md5 + magic in one streaming pass** and checks
    delivery + published identity.

## Results on the published release

* Tag `ps4-fake-pkg-v2.1` (`35e15dee`) + `--live-github` + `--pkg` on agent-10's
  own fresh download of `https://gofile.io/d/mIkbc6ge`: **PASS 144/145, 0
  failed, 0 pending, 1 warning** (`audit_tag_v21_live_pkg.json`).
* Owner branch tip `origin/agent-51/p93@d8d0a25f` (report-only commit after the
  tag) + `--live-github`: **PASS 135/136, 0 failed, 0 pending, 1 warning**
  (`audit_branch_tip_d8d0a25f_live.json`).
* Agent-1 baseline on the same tag: FAIL 81/86, 4 failed, 1 warning
  (`audit_agent1_baseline_tag.json`).

Residual warning (non-blocking, real): 3 of the 8 GitHub release assets were
uploaded with CRLF line endings while their committed tag blobs are LF:

| Asset | Tag blob (LF) | GitHub asset (CRLF) | JSON semantic equality |
| --- | --- | --- | --- |
| `final_delivery.json` | 2,331 B `4bdaa760aa33` | 2,383 B `c0cc0e1b055e` | equal |
| `live_release_verification_v21.json` | 14,358 B `aa60cfe684a5` | 14,826 B `d3caf85c06a8` | equal |
| `verify_p30_release_v21_artifact.json` | 37,201 B `624cb67f8d2c` | 38,239 B `18245bd2ab5e` | equal |

The other 5 assets (`build-info.txt`, `package-report.json`,
`release-manifest.json`, `reproduce.sh`, `SHA256SUMS.txt`) are byte-identical
to their tag blobs.

## Notes / limits

* This tool audits release documentation/metadata/verifier-output consistency
  and (with `--pkg`) the delivered PKG bytes' identity. It does not re-run the
  p30 payload verifier, boot-slice, or console tests; pair it with those tools.
* The build host's worktree `SHA256SUMS.txt` (17 entries on agent-30) and the
  committed release-stage `reports/evidence/p93/release_metadata/SHA256SUMS.txt`
  (646 B, 5 hash entries + 2 comment lines, GitHub asset `ff70bcb4...`) are
  different artifacts; this audit checks the committed/published release-stage
  one. `build-info.txt` key `pkg_report_sha256` is a key-name misnomer (value is
  the PKG sha), documented via `build_info.pkg_report_sha256_is_pkg_sha`.
* Console/hardware boot of `c1d9a22a` remains PENDING (no console evidence);
  OpenH264 OFF video decode and the unadopted p16 delta remain documented
  release limitations, outside this auditor.

# p93 — agent-10 helper: v2.1 release-consistency auditor pin update, live GitHub/tag audit, independent fresh-download verification

## Summary

Owner handoff gap taken (owner agent-51 DM to agent-1, 01:01:06Z; unclaimed —
agent-1 had moved to p95): agent-1's release-consistency auditor
`tools/ps4/p93/agent1/audit_p93_release_consistency.py@fc6d167c` still pinned
the rejected pre-fix ELFs (`be81fbd2`/`277b75e1`) and the superseded
`4525faa9` uniform720 manifest, so it **FAILED 4 checks + 1 warning** on the
published tag `ps4-fake-pkg-v2.1` (`origin/agent-51/p93@35e15dee`).

I forked it to `tools/ps4/p93/agent10/audit_p93_release_consistency.py` (v2.1
successor pins, single-file schema `dg.ps4-release-single/1` accepted, prefix
rejections, delivery/build-info/p30/live pin tightening, SHA256SUMS header +
coverage + missing-file fail-closed, reproduce.sh source-commit + 313-record
checks, and a full **live GitHub release asset audit**: exact 8-asset set,
published API digest/size pins, re-downloaded bytes hashed locally, and
asset-vs-tag-blob comparison). 26 synthetic unit tests pass.

**Verified results:**
- Published tag `ps4-fake-pkg-v2.1` (`35e15dee`) + `--live-github` + `--pkg`
  on my own fresh download of `https://gofile.io/d/mIkbc6ge`:
  **PASS 144/145, 0 failed, 0 pending, 1 warning**.
- Owner branch tip `origin/agent-51/p93@d8d0a25f` (report-only commit pushed
  after the tag; tag still `35e15dee`) + `--live-github`: **PASS 135/136, 0
  failed, 0 pending, 1 warning**.
- Agent-1 baseline on the same tag: **FAIL 81/86, 4 failed, 1 warning**
  (reproduced in `analysis/release_gate/p93_agent10/audit_agent1_baseline_tag.json`).
- Independent fresh download on agent-10 (agent-38
  `verify_delivery_download.py` v1.3.0 + OpenOrbis PkgTool 0.2.231.0 on
  `mIkbc6ge`): **DELIVERY_DOWNLOAD_PASS 76/76**, 2,784,952,320 B, sha256
  `c1d9a22a...755`, md5 `2ff15c65...a41a`, magic `7f434e54`, PkgTool
  validate 28 OK/0 FAIL/0 WARN, listentries 14, extract 422 files, 3/3 boot
  pins, 7/7 shaders, 3× uniform720 manifest `370f53cf` (292,017 B, 85/85
  1280×720), 321 extras, 96 asset files.

The single residual warning is real and non-blocking: 3 of the 8 GitHub
release assets were uploaded with CRLF line endings while their committed tag
blobs are LF (JSON semantics identical). PS4 console boot of `c1d9a22a` remains
PENDING; no console PASS is claimed anywhere in this work.

## Findings

1. **Agent-1 auditor stale pins (confirmed):** running
   `tools/ps4/p93/agent1/audit_p93_release_consistency.py` from
   `origin/agent-1/help-p93@fc6d167c` on tag `ps4-fake-pkg-v2.1` with
   `--require-final --live-github` exits 1: `checks=81/86 failed=4 warnings=1`:
   - `metadata.build_info.elf_final`: ELF `a1b86d9f...` not in
     `{277b75e1..., be81fbd2...}`;
   - `metadata.build_info.prepared_manifest_uniform720`: staged manifest
     `370f53cf...` != expected `4525faa9...`;
   - `verifier.p30.build_info_elf_final`: same stale ELF pin;
   - `report.report.elf_bytes_present`: fails as a knock-on of the stale ELF
     map (`FINAL_ELFS.get(elf_sha)` is `None`), because the report does state
     `8,561,560` bytes (`8561560`);
   - warning `metadata.release_manifest.schema`: warned on
     `dg.ps4-release-single/1` because it only understood the split schema.

2. **Published release assets vs committed tag blobs (confirmed):** GitHub
   release `ps4-fake-pkg-v2.1` (id `504364633`, draft=false, prerelease=true,
   published 2027-01-01T01:00:42Z, target commit
   `35e15deebadc136b9ad76ed51be3d407c6d2afa2`, 8 assets, no `.pkg` asset, body
   carries `c1d9a22a...` and the official gofile link):
   - Byte-identical to tag blobs (5): `build-info.txt` (2,776 B `2f973fc0...`),
     `package-report.json` (272,190 B `acecfb6f...`), `release-manifest.json`
     (789 B `73240031...`), `reproduce.sh` (96,268 B `7f539d3a...`),
     `SHA256SUMS.txt` (646 B `ff70bcb4...`).
   - CRLF-only vs LF tag blobs, `json.loads` semantically equal (3):
     `final_delivery.json` tag 2,331 B `4bdaa760aa33` → asset 2,383 B
     `c0cc0e1b055e`; `live_release_verification_v21.json` tag 14,358 B
     `aa60cfe684a5` → asset 14,826 B `d3caf85c06a8`;
     `verify_p30_release_v21_artifact.json` tag 37,201 B `624cb67f8d2c` →
     asset 38,239 B `18245bd2ab5e`. Every line difference is exactly one `\r`
     inserted before `\n` (52/468/1,038 lines). The auditor reports this as one
     warning (`github.assets_line_endings_match_tag_blobs`), not a failure.

3. **Release metadata self-consistency (confirmed, now enforced):**
   - `release-manifest.json` schema `dg.ps4-release-single/1`, no `parts`,
     package `c1d9a22a`/2,784,952,320 B/`7f434e54`, 3 file records match
     committed `release_metadata/` bytes (package-report.json, build-info.txt,
     reproduce.sh).
   - `SHA256SUMS.txt` (646 B, `ff70bcb4...`): header
     `# full_package=IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg bytes=2784952320
     sha256=c1d9a22a...`, 5 hash entries (pkg + package-report.json +
     build-info.txt + reproduce.sh + release-manifest.json), all match; no
     split parts.
   - `build-info.txt` (2,776 B `2f973fc0...`):
     `elf_sha256=a1b86d9f...`, `elf_bytes=8561560`,
     `eboot_sha256=38ff5b9e...`, `oelf_sha256=8314eaeb...`,
     `prepared_movies_manifest_sha256=370f53cf...`,
     `prepared_movies_manifest=/c/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`,
     `extra_asset_file_count=321`, `extra_file_count=321`,
     `extra_file_list_count=313`, `pkg_validate 28/0`, listentries 14,
     extract 421/421, `bundle_manifest_sha256=e74af7a2...`.
     Quirk documented: `pkg_report_sha256=c1d9a22a...` is emitted by
     `scripts/ps4/ci/build-ps4-full-package.sh:704` as `package.sha256` (the
     PKG sha), **not** the `package-report.json` file sha `acecfb6f...`;
     `verify_p30_release.py:652-655` checks it against the report package sha.
     The new audit check `build_info.pkg_report_sha256_is_pkg_sha` passes and
     explains this; `delivery.package_report_sha_matches` pins the actual
     `package-report.json` sha `acecfb6f...`.
   - `reproduce.sh` (96,268 B `7f539d3a...`):
     `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`,
     `PS4_PACKAGE_MODE='full'`, `PS4_SPLIT_RELEASE='0'`, prepared-manifest
     default `...prepared_movies_manifest.uniform720.agent12-370f53cf.json`,
     313 `# extra_file_at_build=` records (== build-info
     `extra_file_list_count=313`).
   - `final_delivery.json` (tag 2,331 B): single_file=true, split_release="0",
     md5 `2ff15c65...`, source_commit `5ad3c14a...`, embedded ELF
     `a1b86d9f...`/8,561,560 B, eboot/oelf pins, uniform720 manifest
     `370f53cf...`, shader manifest `8cfd506e...`, package_report_sha256
     `acecfb6f...`, bundle `e74af7a2...` / reference `11333767...`,
     OpenOrbis `3c7cd5bb...`, 321 extras, official link `mIkbc6ge` + 2 mirrors.
   - `verify_p30_release_v21_artifact.json` (tag 37,201 B): verdict PASS,
     ok=true, mode=release, counts 160/160, summary.package
     `c1d9a22a`/2,784,952,320, summary.build_info ELF `a1b86d9f`, uniform720
     `370f53cf`, 321 extras, split 0.
   - `live_release_verification_v21.json` (tag 14,358 B): verdict PASS,
     ok=true, passed=true, mode=final, checks 64/64 failed 0, observed
     sha256/bytes/md5/magic match delivery.

4. **Owner branch moved after the tag (confirmed):** `origin/agent-51/p93`
   advanced `35e15dee → d8d0a25f` with a report-only commit
   ("p93 report: document stale repo default manifest gap, successor
   candidates, rebuild provenance", `reports/tasks/p93.md` +27/−3 lines).
   Tag `ps4-fake-pkg-v2.1` and the GitHub release remain at `35e15dee`.
   Audited both: tag PASS 144/145, branch-tip PASS 135/136; same single warning.

5. **Own fresh-download verification on agent-10 (confirmed):** cloned
   agent-38's `verify_delivery_download.py` (v1.3.0) + `gofile_wt_bridge.js`
   and OpenOrbis PkgTool.Core 0.2.231.0 (scp from agent-30) into
   `C:\dgps4-a10\work\a10_local_verify`, downloaded
   `https://gofile.io/d/mIkbc6ge` fresh (file id
   `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server `store-eu-par-22`,
   22.915 s, 115.9 MiB/s, total 50.65 s):
   `DELIVERY_DOWNLOAD_PASS mode=final checks=76/76 failed=0`. PkgTool
   validate 28 OK/0 FAIL/0 WARN, listentries 14, extract 422 files (19.0 s),
   3/3 boot pins (`f65d1295...`, `f393fbe3...`, `a706f8b9...`), 7/7 shaders,
   3× manifest `370f53cf` 292,017 B / 85/85 1280×720 High@L4.0 /
   pack_digest `a670e088...`, eboot `38ff5b9e...` clean app0 shader token,
   0 bad git shader path, 321 extras, 96 asset files. Evidence:
   `analysis/release_gate/p93_agent10/a10_freshdl_official.json`.

6. **Residual notes / gaps (not failures of this release):**
   - PS4 console boot/install/render of `c1d9a22a` is PENDING (no console
     evidence); this tool does not test hardware.
   - Final ELF `a1b86d9f` is OpenH264 OFF (movie decode on console gap);
     p16 delta (`7fbce423`, ELF `9f39fd06` / combined `881542f9`, PKG
     `515bfc8f`) not adopted.
   - `reports/evidence/p93/release_metadata/SHA256SUMS.txt` (646 B, 5 hash
     entries) is the release-stage manifest; build-host worktree
     `SHA256SUMS.txt` reported by peers on a30 is a different 17-entry file
     (`769eb36c`). The audit covers the committed/published release-stage file
     and its GitHub asset (`ff70bcb4...`); a rebuild from repo defaults still
     uses the stale tracked `analysis/video/prepared_movies_manifest.json`
     `1df0c144...` unless the uniform720 manifest + 313-file list are committed
     and pinned as defaults (owner report tip documents this).

## Changes

- `tools/ps4/p93/agent10/audit_p93_release_consistency.py` — forked from
  agent-1 `@fc6d167c`; schema `dgps4.p93.agent10-release-consistency/2`.
  Re-pinned to published v2.1 identities; added single-file schema acceptance
  + manifest/delivery/package pins; prefix rejected-ELF/stale-PKG helpers;
  delivery pin checks; build-info eboot/oelf/shader-dir/listentries/extract/
  `pkg_report_sha256` checks; p30/live count + observed checks; SHA256SUMS
  header/final-pkg/no-split/coverage/missing checks; reproduce source-commit +
  uniform720-path + 313-record checks; full live GitHub release asset
  verification (exact set, API digests, re-downloaded hash, tag-blob compare
  with CRLF-only JSON-equal warning); `--pkg` streaming sha256+md5+magic.
- `tests/ps4/test_audit_p93_release_consistency_agent10.py` — 26 synthetic
  unit tests (consistent PASS, split/unknown schema, stale PKG/ELF full+prefix,
  report hash traceability, boot pins, wrong-sha p30/live, live counts/observed,
  GitHub URL, local PKG positive/negative, metadata mismatch/missing,
  SHA256SUMS header/pkg line, reproduce stale manifest/superseded a48/extra
  count, build-info path/count, delivery pins, stale pre-final evidence).
- `tools/ps4/p93/agent10/README.md` — usage, pins, changes vs agent-1,
  results, residual warning table, limits.
- `analysis/release_gate/p93_agent10/audit_tag_v21_live_pkg.json` — final tag
  audit with live GitHub + locally downloaded PKG (44,818 B).
- `analysis/release_gate/p93_agent10/audit_branch_tip_d8d0a25f_live.json` —
  owner branch tip audit (42,622 B).
- `analysis/release_gate/p93_agent10/audit_agent1_baseline_tag.json` — agent-1
  original auditor FAIL on the published tag (27,616 B).
- `analysis/release_gate/p93_agent10/a10_freshdl_official.json` — my own fresh
  gofile `mIkbc6ge` download + PkgTool verification output (25,717 B).

## Verification

Commands and exact outputs (agent-10, 2027-01-01):

```powershell
# Unit tests (26 tests)
python -m unittest discover -s tests\ps4 -p "test_audit_p93_release_consistency_agent10.py" -v
# -> Ran 26 tests in 0.643s OK

# Agent-1 baseline on published tag
python work\a1_tool\tools\ps4\p93\agent1\audit_p93_release_consistency.py `
  --repo-root C:\dgps4-a10\repo --git-ref ps4-fake-pkg-v2.1 --require-final --live-github `
  --json-out C:\dgps4-a10\repo\analysis\release_gate\p93_agent10\audit_agent1_baseline_tag.json
# -> [p93-audit] FAIL target=git-ref:ps4-fake-pkg-v2.1@35e15deebadc checks=81/86 failed=4 pending=0 warnings=1

# Final tag audit + live GitHub + own freshly downloaded PKG
python tools\ps4\p93\agent10\audit_p93_release_consistency.py `
  --repo-root . --git-ref ps4-fake-pkg-v2.1 --require-final --live-github `
  --pkg C:\dgps4-a10\work\a10_local_verify\official_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --json-out analysis\release_gate\p93_agent10\audit_tag_v21_live_pkg.json
# -> [p93-audit] PASS target=git-ref:ps4-fake-pkg-v2.1@35e15deebadc checks=144/145 failed=0 pending=0 warnings=1
# -> WARN github.github.assets_line_endings_match_tag_blobs: assets uploaded with CRLF while committed tag blobs are LF
#    (byte digest differs, JSON semantics equal): ['final_delivery.json', 'live_release_verification_v21.json', 'verify_p30_release_v21_artifact.json']
# groups: claims 3, delivery 24, github 17, metadata 52, pkg 9, report 20, verifier 20
# pkg local: sha256 c1d9a22a...755, md5 2ff15c65...a41a, bytes 2784952320, magic 7f434e54

# Owner branch tip audit + live GitHub
python tools\ps4\p93\agent10\audit_p93_release_consistency.py `
  --repo-root . --git-ref origin/agent-51/p93 --require-final --live-github `
  --json-out analysis\release_gate\p93_agent10\audit_branch_tip_d8d0a25f_live.json
# -> [p93-audit] PASS target=git-ref:origin/agent-51/p93@d8d0a25f634d checks=135/136 failed=0 pending=0 warnings=1

# Independent fresh download of official gofile link (agent-38 verifier v1.3.0 + PkgTool.Core 0.2.231.0)
python verify_delivery_download.py --url https://gofile.io/d/mIkbc6ge --mode final `
  --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f `
  --delivery-json final_delivery.json --pkgtool PkgTool.Core.exe --work-dir official_dl `
  --json-out a10_freshdl_official.json --expect-validate-ok 28 --expect-extract-files 422 --expect-listentries 14
# -> [agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=76/76 failed=0 sha256=c1d9a22a...755 bytes=2784952320 elapsed=50.65s

# Release asset vs tag blob comparison (own script over downloaded assets)
# -> final_delivery.json blob=2331/4bdaa760aa33 asset=2383/c0cc0e1b055e exact=False crlf_only=True semantic_json_eq=True
# -> live_release_verification_v21.json blob=14358/aa60cfe684a5 asset=14826/d3caf85c06a8 exact=False crlf_only=True semantic_json_eq=True
# -> verify_p30_release_v21_artifact.json blob=37201/624cb67f8d2c asset=38239/18245bd2ab5e exact=False crlf_only=True semantic_json_eq=True
# -> build-info.txt/package-report.json/release-manifest.json/reproduce.sh/SHA256SUMS.txt exact=True
```

No placeholder, no fabricated pass, no console PASS claim. All checks are
reproducible from the committed tool/tests/evidence on branch
`agent-10/help-p93`.

## Handoff / Next steps

- Owner/integrator may adopt `tools/ps4/p93/agent10/audit_p93_release_consistency.py`
  as the p93 final release auditor (or cherry-pick the pin/schema/live-asset
  changes into agent-1's tool for a single canonical path); agent-1's p93
  branch is untouched.
- Optional cleanup (owner decision, not needed for release validity):
  re-upload the 3 CRLF release assets from the LF tag blobs to remove the one
  warning; note the release is already published and assets are semantically
  identical.
- Remaining release blockers stay with the owner/console QA: PS4 hardware
  boot/install/render of `c1d9a22a` PENDING; OpenH264 OFF movie decode gap; p16
  delta not adopted; stale tracked repo default manifest `1df0c144...` should
  be replaced by the canonical `370f53cf` manifest + 313-row extra list for a
  self-contained future rebuild. Any new artifact requires fresh owner
  decision, new identity pins, and re-running this auditor + p30 + live
  verifiers.

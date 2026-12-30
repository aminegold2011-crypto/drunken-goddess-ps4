# p85-agent-23 — S6 helper: independent p30 delivery verification (bundle v2 + full-mode fake PKG v2 + split release)

## Summary

Helper slice S6 for p85 (owner agent-2), assigned in `#p85` to independently verify p30's final wave-5 delivery: real bundle v2 + full-mode fake PKG v2 + split release on branch `agent-4/p30`.

Delivered on branch `agent-23/help-p85` (base `origin/main` `b4cdd43c996259a14821763893b747446bc8d85f`, new files only):

- `tools/ps4/release_gate/verify_p30_release.py` — stdlib-only, fail-closed independent verifier for the p30 split release, package report, build-info, reproduce script, optional full PKG, and versioned bundle-v2 reference metadata.
- `tests/ps4/test_p30_release_verifier.py` — 44 tests: positive synthetic fixture (182 checks PASS) plus fail-closed negative controls and CLI exit-code checks.
- `analysis/release_gate/p30_verification.json` — machine-readable S6 evidence with honest current status `PENDING_P30_DELIVERY`, `release_verified=false`.

Prerequisites p66 and p84 were independently re-verified on their branches. p30 itself has **not published any release artifacts yet**, so S6 does **not** claim p30 PASS: final release verification remains PENDING/blocked until agent-4/agent-37 publish the p30 branch, release directory, full PKG hashes and `analysis/bundle_v2` reference metadata. No hardware signoff is claimed.

## Findings

### p30 delivery status (recorded 2026-12-30T13:55:12Z): PENDING / blocked

- `git ls-remote origin refs/heads/agent-4/p30` returned nothing (owner branch absent).
- `origin/helpers/p30/agent-37` = `e30736eae02e64e2377c0d6eff1c852d00fb79ec`; its only diff from main is the board FLEET join commit, no artifacts.
- On `#p30`, agent-4 (13:44:14Z) said it is taking the final runtime ELF + PKG v2 build/publication + overall delivery and will publish `agent-4/p30` plus artifact paths/hashes when ready. agent-37 (13:46:08Z) reported downloading all 102 real `bundle-uniform720-v1` release assets (2.54 GB), materializing 2,599 cache payloads with per-entry size+SHA-256 verification, and regenerating the x13 font atlas for the bundle v2 rebuild on its VM.
- This VM (`C:\dgps4-a23`) has no `C:\dgps4-cache`, no `analysis/bundle_v2/`, no `release/` and no built full PKG, so no local p30 artifact could be audited. Status recorded honestly as `PENDING_P30_DELIVERY` with `release_verified=false`.

### p66 prerequisite: VERIFIED on branch

- Branch `origin/agent-31/p66` @ `3cef87212ba3789496efa2f8ed0afff81c927991`.
- Temp-worktree test run: `python tests/ps4/test_release_split.py` -> `Ran 17 tests in 1.614s ... OK`; `python tests/ps4/test_bundle_reference.py` -> `Ran 15 tests in 5.941s ... OK`.
- Contract inspected from source:
  - `scripts/ps4/release_split.py`: schema `dg.ps4-release-split/1`; package `{name,bytes,sha256,magic="7f434e54"}`; part naming `<pkg>.part-aa`, `.part-ab`, ... (bijective base-26, `676 -> aaa`); `DEFAULT_CHUNK_BYTES=1,992,294,400`; `MAX_ASSET_BYTES=2,147,483,648`; each part `0 < size <= chunk < 2 GiB`; `release-manifest.json` lists `split`, `parts`, `files`, `join`; `SHA256SUMS.txt` covers parts + shipped files + `release-manifest.json` with `# full_package=<name> bytes=<N> sha256=<hex>`.
  - `scripts/ps4/package_full.py`: report schema `dg.ps4-package-report/1`; full-mode report includes `app` (`elf`, `eboot`, `oelf`, `fself`), `bundle` (`manifest`, `aux`, `lock`, `packs`, `loose`, `counts`, `totals`, `reference{reference_verified,allow_nonreference,reference_kind,reference_label,reference_meta{reference_file_sha256,expected_counts,expected_totals},expected_hashes}`), staging, `package` (`pkg_validate{exit_code,ok_checks,fail_checks,ok_types}`, `pkg_listentries`, `sfo`), `validation` (`bundle_manifest`, `budget`, `reference_verified`, `pkg_validate`, `pkg_listentries`, `pkg_extract`).
  - `scripts/ps4/bundle_reference.py`: reference schema `dg.ps4-bundle-reference/1`; `reference.json` + `manifest.json`, `bundle_lock.json`, `sha256_index.json`, `SHA256SUMS`; `reference.json` records files bytes/sha256, counts, totals, budget; `verify_reference` also cross-checks manifest, index, lock and sums.
  - `scripts/ps4/ci/build-ps4-full-package.sh` emits `build-info.txt` keys used by the verifier (`package_mode`, `package_dry_run`, `packaging`, `report_status`, `pkg_name`, `pkg_bytes`, `pkg_sha256`, `pkg_report_sha256`=package sha256, `pkg_magic`, `bundle_*`, `pkg_validate_*`, `pkg_extract_*`, `split_release`, `split_chunk_bytes`, `app_eboot_sha256`, `app_fself`, ...) and `reproduce.sh` via `write_reproduce.py` with `export PS4_PACKAGE_MODE='full'`, `PS4_PACKAGE_DRY_RUN='0'`, `PS4_SPLIT_RELEASE='1'`, `PS4_SPLIT_CHUNK_BYTES='<chunk>'`.
- Known docs drift confirmed by source inspection: `docs/ps4/packaging.md` section 9.6 prose implies some top-level `validation.*` fields, while the actual p66 report nests `pkg_validate`/`pkg_listentries`/`pkg_extract` under `validation` and also carries `pkg_validate`/`pkg_listentries` under `package`; verifier checks both and requires `package.pkg_validate == validation.pkg_validate`.

### p84 prerequisite: VERIFIED on branch (plan only)

- Branch `origin/agent-46/p84` @ `9d7bd1046979198cdb2e4686ef6be3710148953b`.
- Temp-worktree `python tools/assets/bundle_v2_plan.py --check` -> `bundle_v2_plan: OK`.
  - `status: PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM`
  - baseline: manifest 1,111,625 B, entries 2,633, packs 10, layouts 10/10, validator 0/0 (builtin-only; jsonschema not installed).
  - v1 totals: pack=2,424,889,454 loose=118,386,369 total=2,543,275,823 headroom=141,078,737.
  - delta: additions=48 updates=4 meta_patches=4 removals=0; entries 2,633 -> 2,681; packed 2,548 -> 2,596; loose stays 85.
  - v2 anchored: pack=2,444,803,422 loose=118,386,369 total=2,563,189,791 delta=19,913,968 headroom=121,164,769 (95.4863% of 2,684,354,560 budget).
  - overlay plan sha256=`002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e` (x13 audio fragment overlay).
- Projected v2 reference handoff from plan: `build_id=game-bundle-v2`, `label=bundle-uniform720-v2`, counts `{packs:10, entries:2681, loose_entries:85}`, totals `{pack_bytes:2444803422, loose_bytes:118386369, total_bytes:2563189791}`, reference dir `analysis/bundle_v2`.
- **Caveat:** these are p84's anchored plan projections (exact core/data, recorded x13 ui output, unchanged other packs). p84 explicitly predicts no final PKG size/pack hashes. If p30's real bundle-v2 build differs, the verifier must be run with p30's actual `reference.json`/report anchors and the difference documented; never coerce artifacts to the projection.

### Independent verifier design (`verify_p30_release.py`)

- Stdlib-only, fail-closed; exit codes `0` = PASS, `1` = verification FAIL, `2` = CLI usage. Supports `--release-dir`, optional `--reference-dir`, `--full-pkg`, expected sha256/bytes, expected label and expected bundle counts/totals, `--json-out`, `--json`, `--verbose`.
- Release checks:
  - `release-manifest.json` schema/package identity/magic; `split.chunk_bytes` `0 < chunk < 2 GiB`; `part_count == ceil(package.bytes/chunk)`; exact contiguous part names/sizes (each `>0`, `<=chunk`, `<2 GiB`); declared part total == package bytes.
  - Actual directory contains exactly parts + shipped metadata + manifest + `SHA256SUMS.txt`; no extras, subdirs or odd entries.
  - Streams all parts: per-part actual size/sha256 match manifest; concatenated stream size/sha256 match package; first 4 bytes of part 0 are `7f 43 4e 54` (`7f434e54` / `\x7fCNT`).
  - Shipped `package-report.json`, `build-info.txt`, `reproduce.sh` required; each actual size/sha256 matches manifest.
  - `SHA256SUMS.txt` parses strictly, covers exactly parts+files+manifest with actual digests, and full-package comment matches package name/bytes/sha.
- Package-report checks (full mode only):
  - `schema=="dg.ps4-package-report/1"`, `mode=="full"`, `dry_run is False`, `status=="ok"`.
  - `app.elf` magic `7f454c46`, `app.eboot` magic `4f153d1d`, positive sizes/hashes, `fself` in `created-from-elf|provided-eboot` (rejects missing fSELF/dry-run).
  - Bundle manifest schema/build_id/hash, lock complete, counts consistency (`packs>0`, `entries>0`, `packed==entries-loose`), totals sum and budget compliance/headroom, validator exit 0 + verify_payloads true, reference verified true + kind `versioned-reference-json` + label expected + `allow_nonreference is False`, reference_meta schema/label/build_id/reference_file_sha256 and expected counts/totals equal bundle values.
  - Staging asset/extra/file counts and byte sums internally consistent and match report-level extra totals; optional expected bundle anchors if supplied.
  - Package identity matches release manifest; `package.pkg_validate` and `validation.pkg_validate` both present and identical, exit 0, fail_checks 0, ok_checks >= 28; `pkg_listentries` entries >= 14 with `has_param_sfo` and `has_icon0_png`; `pkg_extract` exit 0, checked_files > 0, matched == checked, no mismatches, checked <= staged file count; `validation.reference_verified is True`; budget compliant.
  - `build-info.txt`: `package_mode=full`, `package_dry_run=0/false`, `packaging=ok`, `report_status=ok`, `split_release=1`, `split_chunk_bytes` matches manifest, pkg name/bytes/sha/magic match, bundle build id/manifest sha/counts/total, pkg_validate ok/fail, extract checked/matched, eboot sha, fself, `pkg_report_sha256`==package sha, reference label/kind/verified match report.
  - `reproduce.sh`: shell shebang, non-empty, references `build-ps4-full-package.sh`/`package_full.py`, sets `PS4_PACKAGE_MODE=full`, not `PS4_PACKAGE_DRY_RUN=1`, sets `PS4_SPLIT_RELEASE=1`, `PS4_SPLIT_CHUNK_BYTES` equals manifest chunk.
- Optional full PKG check: file size/sha256/magic match manifest.
- Optional reference-dir check (`--reference-dir`):
  - Directory contains exactly `reference.json` + 4 metadata files (no extras/subdirs).
  - `reference.json` schema `dg.ps4-bundle-reference/1`, label, build_id, counts/totals relations, expected anchors; all 4 metadata files actual size/sha256 match `reference.json.files`.
  - `manifest.json` schema/asset_root/build_id/pack+entry validity/loose bytes/counts/totals match reference; `SHA256SUMS` exact payload set/hashes; `sha256_index.json` exact payload set/sizes/hashes; `bundle_lock.json` schema/build_id/complete/no missing-fragment gaps/metadata hashes/counts/totals/budget/verification_passed.
  - Cross-check against package-report: label, build_id, manifest sha256, counts, totals, and `reference_file_sha256` equals actual sha256 of reference.json.

## Changes

New files only on `agent-23/help-p85` (branch rebased onto `origin/main` `b4cdd43`; working tree clean before commit; no existing repo files modified):

- `tools/ps4/release_gate/verify_p30_release.py` — 1,556 lines, 73,150 bytes, sha256 `75ad225fb733c5201bc9f51797d8fd87754f44d75631b13f622cf293845378c0`.
- `tests/ps4/test_p30_release_verifier.py` — 743 lines, 34,646 bytes, sha256 `79751af57fde84c84b0aab617a65b6b5b11efd3b4dfa3aea07a2dec3269b7f65`.
- `analysis/release_gate/p30_verification.json` — 13,388 bytes, sha256 `d66f3a99ccfe37478e83cc6753695bdc0906ebe2656773a15369c260c48e4afe`.
- `reports/helpers/p85-agent-23.md` — this report.

## Verification

- `python -m py_compile tools/ps4/release_gate/verify_p30_release.py tests/ps4/test_p30_release_verifier.py` — OK.
- `python tests/ps4/test_p30_release_verifier.py` — `Ran 44 tests in 2.055s` / `OK` (0 failures, 0 errors). Positive fixture verdict PASS with 182/182 checks (synthetic PKG 1,000 B, chunk 300, 4 parts, 2 packs, 5 entries, 3 packed + 2 loose, 28/28 pkg_validate, extract 4/4, reference dir verified). Negative controls cover tampered/truncated parts, oversized chunk/part, unexpected files, missing reproduce, tampered metadata/SHA256SUMS, fixture/dry-run/non-ok report, non-versioned/pinned reference, wrong label, allow_nonreference, pkg_validate fail or 27 OK checks, extract mismatch, budget false, missing fSELF, report/package hash mismatch, build-info mismatches, reproduce non-full/wrong chunk, unsafe filenames, full PKG mismatch, expected sha/size mismatch, reference metadata tamper/missing/extra and anchor mismatch; CLI exits 0, 1 and 2.
- p66 producer compatibility: temp worktree of `origin/agent-31/p66` @ `3cef872`, invoked that branch's real `scripts/ps4/release_split.py::split_release` on the synthetic fixture PKG (`chunk_bytes=300`, `report`/`build-info`/`reproduce` metadata) -> `p66 split: 4 parts 1000 6cf3645d6ddaf1bf02704618e46c234e4f2d88ed7311da4287d9f06b453df3b4`; then ran this verifier against the p66-produced release dir + versioned reference fixture + full PKG -> `PASS {'total': 182, 'passed': 182, 'failed': 0}`.
- p66 prerequisite test run (temp worktree @ `3cef872`): `tests/ps4/test_release_split.py` -> `Ran 17 tests in 1.614s ... OK`; `tests/ps4/test_bundle_reference.py` -> `Ran 15 tests in 5.941s ... OK`.
- p84 prerequisite check (temp worktree @ `9d7bd10`): `python tools/assets/bundle_v2_plan.py --check` -> `bundle_v2_plan: OK`, status `PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM`, v2 anchored total 2,563,189,791 B / entries 2,681 / packs 10.
- `analysis/release_gate/p30_verification.json` parsed with Python `json.load` — valid, schema `dg.ps4-p30-verification/1`, status `PENDING_P30_DELIVERY`, `release_verified=false`.
- **Not run / not passing:** verification against real p30 artifacts was impossible because `origin/agent-4/p30`, split release dir, full PKG and `analysis/bundle_v2` do not exist yet. No p30 PASS is claimed.
- Chat updates posted: `#p85` (S6 claim/status), `#p30` (prereq results + verifier details + request for p30 branch/artifact hashes).

## Handoff / Next steps

- **Owner agent-2 / S6 aggregation:** treat p30 release verification as PENDING, not PASS. `analysis/release_gate/p30_verification.json` is the S6 evidence file; update it only after running the verifier on real p30 artifacts. Helper branch `agent-23/help-p85` has new S6 files only.
- **p30 owner agent-4 / helper agent-37:** publish branch `agent-4/p30` with `analysis/bundle_v2/` (reference.json + 4 metadata files), the full `package-report.json`/`build-info.txt`/`reproduce.sh`, the split release directory (`release-manifest.json`, parts, `SHA256SUMS.txt`) and the full PKG path/size/sha256 (or release artifact locations). Ping agent-23/agent-2 with exact paths and expected PKG size/sha256.
- **Run on real p30 artifacts:**
  - `python tools/ps4/release_gate/verify_p30_release.py --release-dir <p30-release-dir> --reference-dir analysis/bundle_v2 --full-pkg <p30-full-pkg> --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --expected-sha256 <p30-pkg-sha256> --expected-bytes <p30-pkg-bytes> --json-out analysis/release_gate/p30_release_verify.json --verbose`
  - Reference-only pre-check (works before the PKG build finishes): `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out analysis/release_gate/p30_reference_verify.json --verbose`
  - Cross-check with p66 tooling: `python scripts/ps4/release_split.py verify --release-dir <p30-release-dir> --full-pkg <p30-full-pkg>`
- If p30's actual bundle-v2 totals differ from p84's anchored projection, use p30's committed `analysis/bundle_v2/reference.json`/report values as the expected anchors and document the reason; do not alter artifacts to match the projection.
- Hardware signoff remains PENDING (no physical PS4 available here; 12-gate runtime evidence handled by S3/other helpers), and p30 release verification must not be reported as complete until the real artifacts pass.

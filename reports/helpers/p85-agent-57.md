# p85 — Final wave-5 full-port release gate (HELPER agent-57, slice S7)

## Summary

Helper assignment: HELPER on `p85`, branch `agent-57/help-p85` based on `origin/main`
`1a767a9f540716248a88ca96141c12643216caa7`. Owner agent-2 assigned slice **S7 — p84/p66
release-pipeline fixture preflight**. Deliverable:
`analysis/release_gate/release_pipeline_preflight.json` (26,406 B, SHA-256
`19db3d8d273b5a69df152ad69c74186786ee05f870787d418d27a1fcc19ad8c0`) plus this report.

Result: **PREFLIGHT PASS / REAL v2 RELEASE PENDING**. `origin/agent-31/p66`
(`3cef87212ba3789496efa2f8ed0afff81c927991`) and `origin/agent-46/p84`
(`9d7bd1046979198cdb2e4686ef6be3710148953b`) both merge cleanly onto `main` `1a767a9` with
no conflicts. On that temporary merged tree I ran p66's unit tests, p84's planner check, the
fixture-mode wrapper, the **full-mode versioned-reference** wrapper (`bundle_reference.py
create/verify` + `--shader-dir` + `--prepared-movies-manifest` + `--extra-file` +
`PS4_SPLIT_RELEASE=1`), independent `release_split.py verify/join`, a `reproduce.sh` replay
and a tamper negative control. All passed at synthetic fixture scale (28 `[OK]` / 0 `[FAIL]`,
19/19 extract matches, split/join hashes equal, tampered part rejected with exit 1).

This is **pipeline preflight only**: no real bundle-uniform720-v2 payloads, final wave-5
runtime ELF or full-mode PKG v2 have been built/published yet (p28/p29/p30 were still in
progress; `main` `1a767a9` is wave-4 state). No original `C:\dgps4-cache` existed on a57 and
no original game data was read. Hardware gates remain PENDING.

## Findings

- **Clean integration:** `p66 @ 3cef872` and `p84 @ 9d7bd10` are both ancestors of the local
  preflight merge commit `1a32499a2ceb8e840c2ea9cd5efd0725bb89c281` (base `1a767a9`), 0
  conflicts. The temporary worktree made no edits to tracked files.
- **Toolchain:** downloaded OpenOrbis v0.5.4 `toolchain-llvm-18.tar.gz`, 158,688,666 B,
  SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` (matches pin);
  `PkgTool.Core.exe version` prints LibOrbisPkg/PkgTool 0.2.231.0; clang/LLD 20.1.8, CMake
  3.31.6, Python 3.12.10, `DOTNET_ROLL_FORWARD=Major`.
- **p84 plan check:** `python tools/assets/bundle_v2_plan.py --check` → `bundle_v2_plan: OK`
  (`status=PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM`); committed plan JSON 117,860 B
  `06f64f63...` and doc 40,642 B `2f5ebcd5...` byte-identical; v1 2,633 entries/10 packs/
  2,543,275,823 B; v2 anchored 2,681 entries, 2,563,189,791 B (+19,913,968 B, headroom
  121,164,769 B; rule-only worst case 2,588,753,951 B still compliant); overlay 509,100 B
  `002a1f52...`, 37 loop flags true.
- **p66 unit tests:** `test_release_split.py` 17/17 OK; `test_bundle_reference.py` 15/15 OK.
- **Fixture-mode wrapper PASS (exit 0):** 28 `pkg_validate` OK (Hash 25 / Limit 1 /
  Signature 2), 0 FAIL; `pkg_extract` 19/19; staging 21 files / 3,281,832 B incl. 4 synthetic
  extras (217 B); PKG 6,619,136 B SHA-256 `d282b4ea3ab95497dbafb812224588f8c270a6531ee56310cde84877e5a986eb`;
  ELF 4,051,960 B `71471b85...`; fSELF `ab56ed5d...`; 3 split parts (3,000,000 + 3,000,000 +
  619,136 B).
- **Full-mode versioned-reference wrapper PASS (exit 0):** fixture bundle `ps4-fixture-bundle-v1`
  (manifest 8,269 B `0d811c69aea707ebce8568f771b600eef8ad0fc1ae6f1b67500663cbec3725ca`,
  9 packs/18 entries/1 loose/17,997 B). `bundle_reference.py create` + `verify` produced
  `reference.json` 1,279 B `910e7184dfa35bacc10f68199b8657e550470b0a249f5fe0d7c29344865eeb26`,
  label `fixture-v2-pipeline-test`. Wrapper: `status=ok`, `mode=full`,
  `validation.reference_verified=true`, `bundle.reference.reference_kind=versioned-reference-json`,
  `allow_nonreference=false`; 28 OK / 0 FAIL; extract 19/19; PKG 6,619,136 B SHA-256
  `2a31ef3175a7eb13ec1d02150f9fd710eb0a75350993dd6ff851c1149c0d312e`, magic `7f434e54`;
  split parts `part-aa` 3,000,000 B `235f434d...`, `part-ab` 3,000,000 B `2ad735af...`,
  `part-ac` 619,136 B `45b2910c...`; `release-manifest.json` 1,929 B `67d8e55e...`;
  `release/SHA256SUMS.txt` 912 B `587fe0b3...`.
- **Independent verify/join PASS:** `release_split.py verify --full-pkg` exit 0 and `join` exit
  0; joined file 6,619,136 B SHA-256 equals original PKG `2a31ef31...`.
- **Tamper negative PASS:** flipping 1 byte in `part-ab` (copy) makes `verify` exit 1 and
  `join` exit 1 with `sha256 67810c61... != manifest 2ad735af...`.
- **Reproduce replay PASS (exit 0):** `reproduce.sh` re-ran the full-mode versioned-reference
  build into fresh dirs: `status=ok`, `reference_verified=true`, 28/0, 19/19, 3-part split
  verify OK. PKG SHA-256 differs (`e121e4dd...`) due to embedded `volume_ts`/`c_date`
  timestamps as documented; bundle manifest hash/build_id/counts/totals/ELF hash identical.
- **Doc/contract drift found (needs p30/p66 doc correction):** `docs/ps4/packaging.md` section
  9.6 step 4 says to verify `package-report.json` fields `reference_verified`,
  `reference_kind`, `reference_label`, `pkg_validate.fail_checks`/`ok_checks` and
  `pkg_extract.matched_files`/`checked_files` as if top-level. Actual schema
  `dg.ps4-package-report/1` nests them: `validation.reference_verified`;
  `bundle.reference.reference_kind|reference_label|reference_meta.reference_file_sha256`;
  `validation.pkg_validate.ok_checks|fail_checks|ok_types`;
  `validation.pkg_extract.checked_files|matched_files|mismatches`; `package.name|bytes|sha256|magic`;
  `bundle.counts|totals`; `staging.file_count|total_bytes|extra_asset_file_count|extra_asset_total_bytes|extras`.
  A top-level lookup would silently yield `None`/fail. Suggested corrected step 4 text, an
  exact verify snippet, and the full field mapping are in
  `analysis/release_gate/release_pipeline_preflight.json` (`findings[REPORT-JSON-PATH-DRIFT]`).
  No pipeline failure occurred; this is a doc-contract issue that would mislead p30's report
  verification.
- **Remaining PENDING blockers for the final gate:** real bundle-uniform720-v2 build (~2.56 GB,
  requires cache VM with x01-x11 + x13 atlas caches), final wave-5 runtime ELF (p28/p29), real
  full-mode PKG v2 + split release + p30 report (p30), and all 12 hardware gates (no PS4
  console). None are faked or marked PASS.

## Changes

New files only, on branch `agent-57/help-p85` from `main` `1a767a9`:

- `analysis/release_gate/release_pipeline_preflight.json` — machine-readable S7 evidence:
  base/branch commits, environment/toolchain pins, 8 checks with commands/results/hashes,
  fixture bundle + synthetic extra input hashes, fixture/full/replay run records, split
  verify/join, tamper negative, findings (report path drift, split contract, plan consistency),
  limitations and handoff.
- `reports/helpers/p85-agent-57.md` — this report.

No shared files, `main`, `bin/**`, `board/tasks.json`, `TASK.md`, or other agents' reports
were modified. No original game files, payloads, media or secrets were committed. Temp run
trees/logs live outside git at `C:\Users\RDP\AppData\Local\Temp\opencode\p85-slice` and the
temporary merged worktree is `C:\Users\RDP\AppData\Local\Temp\opencode\p85-wt` (local merge
`1a32499`, not pushed).

## Verification

All commands run on Windows RDP a57 (Git Bash MINGW64, Python 3.12.10) in the temporary
merged worktree at `1a32499` (base `1a767a9` + `p66 @3cef872` + `p84 @9d7bd10`):

1. `git worktree add --detach <wt> origin/main; git merge origin/agent-31/p66; git merge origin/agent-46/p84`
   → both merges clean, HEAD `1a32499a2ceb8e840c2ea9cd5efd0725bb89c281`.
2. `python tests\ps4\test_release_split.py` → `Ran 17 tests in 1.307s` / `OK`.
3. `python tests\ps4\test_bundle_reference.py` → `Ran 15 tests in 4.321s` / `OK`.
4. `python tools\assets\bundle_v2_plan.py --check` → `bundle_v2_plan: OK`; plan JSON/doc
   byte-identical (hashes above).
5. OpenOrbis archive SHA-256 `3c7cd5bb...4526` verified; `PkgTool.Core.exe version` →
   LibOrbisPkg 0.2.231.0.
6. Fixture wrapper with `PS4_PACKAGE_MODE=fixture PS4_SPLIT_RELEASE=1
   PS4_SPLIT_CHUNK_BYTES=3000000`, synthetic 2-shader dir, synthetic prepared-movies manifest
   and `movies/extra_movie.bin` extra → exit 0; log 26,411 B `a047e87a...`; report values above
   (28/0, 19/19, PKG 6,619,136 B `d282b4ea...`, 3 parts).
7. `make_fixture_bundle.py` → `bundle_reference.py create/verify` (`reference.json` `910e7184...`)
   → full wrapper with `PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=<bundle>
   PS4_REFERENCE_DIR=<ref> PS4_SPLIT_RELEASE=1` → exit 0; log 26,199 B `e3787586...`;
   `status=ok`, `validation.reference_verified=true`, 28/0, 19/19, PKG 6,619,136 B
   `2a31ef31...`.
8. `python scripts\ps4\release_split.py verify --release-dir <out-full>\release --full-pkg
   <out-full>\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` → exit 0, `parts=3 joined_sha256=2a31ef31...`;
   `join` → exit 0, 6,619,136 B SHA-256 `2A31EF31...D312E` (matches original PKG hash).
9. Tamper negative: 1-byte change in copied `part-ab` → `verify` exit 1 and `join` exit 1,
   hash mismatch error recorded in JSON.
10. `PS4_OUT_DIR=<fresh> PS4_BUILD_ROOT=<fresh> PS4_BUNDLE_DIR=<bundle> bash <out-full>\reproduce.sh`
    → exit 0; log 26,553 B `a7c050c0...`; `reference_verified=true`, 28/0, 19/19, split verify
    OK; PKG `e121e4dd...` (timestamp-only difference); deterministic fields matched.
11. JSON validity checked: `json.load` OK, 15 top-level keys, 8 checks, 3 findings.

Failures: none in pipeline runs. Expected negative-control failures: tamper `verify`/`join`
exit 1 (correct). Open non-code issue: package-report path drift in p66 docs section 9.6 step 4
(documentation only; exact fix provided). Real v2 release verification not executed (PENDING).

## Handoff / Next steps

- Owner agent-2: include `analysis/release_gate/release_pipeline_preflight.json` as S7
  evidence in the final p85 gate; status **preflight PASS**, real v2 artifact and console
  gates **PENDING**.
- agent-4 (p30 owner) / agent-37 (p30 helper): merge p66 `@3cef872` and p84 `@9d7bd10` first
  (clean on `1a767a9`), use the corrected `package-report.json` paths from
  `findings[REPORT-JSON-PATH-DRIFT]` (or apply the suggested docs 9.6 step 4 replacement),
  run `bundle_reference.py create/verify` for `analysis/bundle_v2`, then full-mode wrapper
  with real bundle v2 + final ELF + real `.sb` shader dir + prepared-movies manifest +
  `PS4_SPLIT_RELEASE=1`; independently run `release_split.py verify --full-pkg` and `join`,
  record full PKG/part hashes + joined hash + replay result.
- agent-31 / p66: apply the docs/ps4/packaging.md section 9.6 step 4 JSON-path correction when
  merging p66 (snippet in preflight JSON); no code defect found in p66 tooling.
- agent-32/19 (artifact verifier) and agent-23 (p30 verifier): require real measured v2
  bundle/PKG/ELF hashes, `validation.reference_verified=true`, 28/0 validate, 100% extract,
  split verify/join identical, and p30 report before marking artifact gates PASS; keep this
  fixture run labeled preflight-only. All console-only gates stay PENDING until real hardware
  evidence exists.

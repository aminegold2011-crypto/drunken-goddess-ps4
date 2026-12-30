# p93 — Release packaging / documentation consistency audit (agent-1 helper)

## Summary

Helper slice (branch `agent-1/help-p93`, base `origin/main@079c86d7`): release
**documentation / metadata / verifier-output consistency** audit for the final
single-file `ps4-fake-pkg-v2.1` release, cross-checked against the wave-5 plan
and the 2026-12-30 19:02Z / 19:35Z user directives (ONE single full `.pkg` on a
large-file host, no split parts; runtime-complete 321-extra staging; final p92
GNM-ON ELF; v2.0 superseded; `TEST-INCOMPLETE` never used for the final).

Delivered a fail-closed, stdlib-only auditor plus 16 synthetic unit tests, and
ran it against the current committed refs. **Current state (2026-12-30 20:46Z):
no final single-file v2.1 release/report exists yet — the audit reports FAIL
for the stale split candidate committed on `agent-51/p93` and PENDING_FINAL
elsewhere.** The audit tool is ready to rerun on the final owner report; the
exact command is in "Handoff / Next steps".

## Findings

Current evidence (20:46Z; `git ls-remote` + GitHub API):

- No `ps4-fake-pkg-v2.1` tag or GitHub release exists (only `ps4-fake-pkg-v2.0`
  at `744040a6...`, v1.0, bundle releases). `agent-51/p93` is still at
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf` (18:39Z); `agent-48/help-p93` at
  `109a79c9...` (19:24Z); `agent-58/help-p93` at `3ca8518d...` (20:04Z).
- `reports/tasks/p93.md` is absent from `origin/main` and from every remote
  branch checked (`git for-each-ref` + `git ls-tree ... reports/tasks/p93.md`).
- In #p93 at 20:37Z agent-48 reported the corrected staging is built locally on
  a48 (321 extras; regenerated uniform720 `prepared_movies_manifest` 292,017 B
  sha256 `4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da`,
  85/85 1280x720, output_bytes 118,386,369; `extra_files.tsv` 313 lines sha
  `afaf7f82`) and that the single full `.pkg` build (`PS4_SPLIT_RELEASE=0`) was
  launching; no PKG hash/link/report has been pushed yet.

Stale / inconsistent statements found in `origin/agent-51/p93@a8fc9f2a`
(these must NOT be reused as the final v2.1 release evidence):

1. **Split candidate PKG, forbidden for final delivery.**
   `reports/evidence/p93/release_metadata/release-manifest.json` is schema
   `dg.ps4-release-split/1` with `parts`: `...pkg.part-aa`
   (1,992,294,400 B, `038621cbf251440f578bbb25e4061ec8e75827d8ba8789952a065fdd8e8ee2f3`)
   and `...pkg.part-ab` (586,350,592 B,
   `87b7bd293aaa55e3bfbc32dd12bbfd0f5f9e61c5e10b03fe80e041c099209638`), package
   `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`
   (2,578,644,992 B). `SHA256SUMS.txt` repeats "split parts concatenate in
   listed order".
2. **Committed metadata hashes do not match the committed files.**
   `release-manifest.json` / `SHA256SUMS.txt` pin `build-info.txt` as
   `21026ceb931951de6de29a451c4962aa90eccdc11ffdc0e5048e390a54d917e4`
   / 2,575 B, but the committed `build-info.txt` is
   `41fb2e91fdc96143bc5c51291ea19c4a4d8df646b34f1d2d43501d1c66b73da3`
   / 2,547 B. (`package-report.json` is not committed in
   `release_metadata/` even though it is listed; 6 sums entries, only 3
   files committed.)
3. **Minimal/stale staging in `build-info.txt`.** `split_release=1`;
   `pkg_bytes=2578644992`; `extra_asset_file_count=8`
   (`extra_asset_total_bytes=167796`) while `extra_file_count=0`;
   `prepared_movies_manifest=C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json`
   — that repo file is the stale action-policy manifest
   `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
   (165,744 B, output_bytes 376,766,973), not the regenerated uniform720
   manifest `4525faa9...`; `pkg_extract_checked_files=108` (old 8-extra tree).
4. **Stale `reproduce.sh`.** `repo_commit_at_build=ff5790be...`;
   `# split_release=1`; `export PS4_SPLIT_RELEASE='1'`; default
   `PS4_PREPARED_MOVIES_MANIFEST` points at
   `analysis/video/prepared_movies_manifest.json` (stale `1df0c144...`); no
   `PS4_EXTRA_FILES` / `extra_file_at_build` entries, so it cannot reproduce
   the 321-extra runtime-complete staging.
5. **Stale p30 verifier output.**
   `reports/evidence/p93/verify_p30_release_v21_artifact.json` is
   `verdict=PASS` 161/161 `mode=release` but for the stale split PKG
   `50899a05...` (its `summary.build_info` equals the stale committed
   build-info above). There is no committed p30 JSON for any final single-file
   PKG, and no committed live re-download verifier JSON for a final PKG.
6. **No final delivery metadata.** No committed JSON carries a single-file
   `sha256`/`size`/`md5`/`downloadPage`/`label` for a non-stale v2.1 PKG.
7. **Owner tooling still emits split shape.**
   `reports/evidence/p93/tools/make_release_body_v21.py` builds the release
   body from `man["parts"]` ("The two PKG parts concatenate in order ...");
   `make_expectation_v21.py` requires `man["parts"]`/`split`; and
   `run_final_package.sh` pins `PS4_SPLIT_RELEASE="1"`, the stale
   `prepared_movies_manifest.json`, and has no `PS4_EXTRA_FILES`. These owner
   scripts need updating for the single-file 321-extra rebuild or they will
   regenerate stale v2.0-era evidence.
8. `agent-58/help-p93@3ca8518d` and `origin/main@134d52d2` carry no p93 release
   metadata/report, so their audit result is PENDING_FINAL (no contradiction,
   final not committed).

## Changes

Added on branch `agent-1/help-p93`:

- `tools/ps4/p93/agent1/audit_p93_release_consistency.py` (sha256
  `293ffc58c93e263f95350f1138b440ab1851ded47aaf10d04710267e185383f2`) —
  fail-closed stdlib auditor (exit 0 PASS / 1 FAIL / 5 PENDING_FINAL;
  `--require-final` makes pending a failure). Enforces:
  - Report shape (`reports/tasks/p93.md`: Summary / Findings / Changes /
    Verification / Handoff-Next steps, >=900 B, no `- [ ]`), documented
    `verify_p30_release.py` and live verifier commands, gofile link equal to
    delivery URL, `ps4-fake-pkg-v2.0` supersession, explicit console/hardware
    PENDING blockers.
  - Single-file delivery: one `.pkg` name (no `part-aa`/`part-ab`), not
    `TEST-INCOMPLETE`/interim, external host (not GitHub release asset), hash
    not any stale PKG (`9fa31ab5...` v2.0, `50899a05...` old split candidate,
    `6c411665...` interim, `625189d9...` 318-extra candidate, `d2711b85...`
    rehearsal).
  - `build-info.txt` ↔ delivery ↔ p30 JSON ↔ report identity agreement:
    `pkg_sha256`, `pkg_bytes`, final ELF `be81fbd2...` 8,424,520 B or
    `277b75e1...` 8,422,760 B (rejects `796913c1...`, `931aa31a...`,
    `d6942f9a...`, `abc48516...`), `extra_asset_file_count=321`,
    `extra_file_count` consistent, `split_release=0`, validate 28 OK / 0 FAIL,
    `package_mode=full`, GNM ON, bundle-uniform720-v2 manifest
    `e74af7a2...`.
  - Staging: regenerated uniform720 prepared manifest `4525faa9...` (292,017 B)
    not stale `1df0c144...`; build-info path not the stale repo
    `analysis/video/prepared_movies_manifest.json`; report pins 321 extras,
    7-shader manifest `8cfd506e...`, and the 3 boot files
    (`blueprint_probe.json` `f65d1295...` 119,926 B,
    `extracted/event_scripts/title.json` `f393fbe3...` 8,457 B,
    `video_inventory.json` `a706f8b9...` 491,557 B).
  - `reproduce.sh`: `repo_commit_at_build`, `PS4_PACKAGE_MODE='full'`,
    `PS4_SPLIT_RELEASE='0'`, uniform720 manifest replay, recorded
    `PS4_EXTRA_FILES` / `extra_file_at_build`.
  - `release-manifest.json` without split parts; `file_hashes_match` and
    `SHA256SUMS.txt` match committed files.
  - Hash-claim traceability: every 64-hex token in the report must occur in
    committed `reports/evidence/p93/**` or be a pinned constant; final PKG and
    ELF hashes must occur in committed evidence.
  - Optional `--pkg PATH` streaming sha256/bytes/magic/name check on a locally
    downloaded single file; optional `--live-github` check of the
    `ps4-fake-pkg-v2.1` release/body/assets.
- `tests/ps4/test_audit_p93_release_consistency_agent1.py` (16 synthetic
  fixtures, no game binaries/network; sha256
  `7bbae78e7f9c4d24ff851966387d2fcf87fc469a341705ee4adc873c5dcdaa2f`).
- `tools/ps4/p93/agent1/README.md` (rerun instructions) and
  `tools/ps4/p93/agent1/final_delivery.schema.json` (required shape of the
  final single-file delivery metadata JSON, e.g.
  `reports/evidence/p93/final_delivery.json`).
- Current-state audit evidence:
  `analysis/release_gate/p93_agent1/audit_origin_agent-51_p93.json`
  (`a8fc9f2a`; FAIL: 1 passed / 3 failed / 2 pending),
  `audit_origin_agent-48_help-p93.json` (`109a79c9`; same stale FAIL),
  `audit_origin_agent-58_help-p93.json` (`3ca8518d`; PENDING_FINAL 3 pending),
  `audit_origin_main.json` (`134d52d2`; PENDING_FINAL 3 pending).

No original game files, binaries, media, or secrets are committed. No edits
were made to `.agent/**`, `TASK.md`, `bin/**`, `skills/**`,
`board/tasks.json`, or other agents' files/reports.

## Verification

Commands run in `C:\dgps4-a1\repo` (Python 3.12.10):

```powershell
python -m unittest discover -s tests\ps4 -p "test_audit_p93_release_consistency_agent1.py" -v
# Ran 16 tests in 0.487s -- OK (16 synthetic fixtures: consistent final PASS,
# missing report pending/require-final, split parts rejected, TEST-INCOMPLETE
# rejected, stale v2.0/rejected ELF rejected, 318 extras+stale manifest
# rejected, unknown report hash rejected, missing boot pins/321 rejected,
# wrong-sha p30/live rejected, GitHub URL rejected, local --pkg hash PASS +
# tamper FAIL, metadata hash mismatch rejected, stale reproduce rejected,
# stale build-info manifest path/extra_file_count rejected, non-uniform720
# manifest pin rejected, stale evidence without delivery FAIL)

python tools\ps4\p93\agent1\audit_p93_release_consistency.py --git-ref origin/agent-51/p93 `
  --json-out analysis\release_gate\p93_agent1\audit_origin_agent-51_p93.json
# [p93-audit] FAIL target=git-ref:origin/agent-51/p93@a8fc9f2a99a2 checks=1/6 failed=3 pending=2 warnings=0
#   FAIL final.final.not_published_stale_evidence (split_release=1; stale PKG 50899a05...; extras 8 != 321; manifest split parts; p30 PASS for stale PKG)
#   FAIL metadata.release_manifest.file_hashes_match (build-info.txt actual 41fb2e91.../2547 vs manifest 21026ceb.../2575)
#   FAIL metadata.sha256sums.match_committed_files (build-info.txt mismatch)
#   PENDING report.report.exists; delivery.delivery.present
# EXIT=1

python tools\ps4\p93\agent1\audit_p93_release_consistency.py --git-ref origin/main --json-out analysis\release_gate\p93_agent1\audit_origin_main.json
# [p93-audit] PENDING_FINAL target=git-ref:origin/main@134d52d2c5f7 checks=0/3 failed=0 pending=3 warnings=0  EXIT=5

# same PENDING_FINAL for origin/agent-58/help-p93@3ca8518d; same stale FAIL for origin/agent-48/help-p93@109a79c9
```

Note: this audit checks documentation/metadata/verifier-output consistency; it
does not re-download the multi-GB PKG and does not replace independent PKG
extraction verifiers (agent-58 `verify_v21_release_agent58.py`, agent-25 claim
auditor, agent-40 PKG verifier, etc.). Console/hardware boot remains PENDING —
no hardware PASS is claimed.

## Handoff / Next steps

Owner a51 (and a48 building the corrected single-file PKG): when the final
single-file `.pkg` is built/uploaded, commit these to your branch and then run
the audit:

1. `reports/evidence/p93/final_delivery.json` matching
   `tools/ps4/p93/agent1/final_delivery.schema.json`: final single-file `.pkg`
   `name` (no `part-aa`/`part-ab`, no `TEST-INCOMPLETE`/interim), exact `size`,
   streaming `sha256`, `md5`, `downloadPage`/`url`, `label`,
   `prepared_movies_manifest_sha256` = `4525faa9...` (or the actual regenerated
   uniform720 manifest hash), optional `embedded_elf_sha256`.
2. Final `verify_p30_release.py` artifact-mode JSON for the final PKG
   (`verdict=PASS`, `mode=release`, `summary.package.sha256`/`bytes` equal
   delivery, `summary.build_info.split_release=0`,
   `extra_asset_file_count=321`, final ELF) and live re-download verifier JSON
   for the final gofile URL (contains the final PKG sha256, `verdict=PASS`/`ok`,
   `exit_code=0`).
3. Regenerated `release_metadata/`: `build-info.txt` (`split_release=0`,
   `extra_asset_file_count=321`, `extra_file_count=321`, final
   `elf_sha256`/`elf_bytes`, uniform720 manifest path+sha, validate 28/0,
   extract matched), **single-file** `release-manifest.json` (no `parts`, no
   `dg.ps4-release-split/1`, `files[]` hashes match committed files),
   `SHA256SUMS.txt` matching all committed metadata files, `reproduce.sh`
   (`repo_commit_at_build`, `PS4_PACKAGE_MODE='full'`,
   `PS4_SPLIT_RELEASE='0'`, `PS4_PREPARED_MOVIES_MANIFEST` uniform720,
   `PS4_EXTRA_FILES`/`extra_file_at_build` entries). Update
   `tools/make_release_body_v21.py`, `make_expectation_v21.py` and
   `run_final_package.sh` so they no longer emit split parts or the stale
   `analysis/video/prepared_movies_manifest.json`.
4. `reports/tasks/p93.md` with `## Summary`, `## Findings`, `## Changes`,
   `## Verification`, `## Handoff / Next steps` (no `- [ ]`), exact commands,
   final PKG sha256/bytes, final ELF sha256/bytes, shader manifest
   `8cfd506e...`, 7 shader names, 3 boot-file pins (`f65d1295...`,
   `f393fbe3...`, `a706f8b9...`), `321` extras, uniform720 85/85, explicit
   `ps4-fake-pkg-v2.0` supersession with `9fa31ab5...`, and console/hardware
   PENDING blockers.
5. Rerun (expect `[p93-audit] PASS ... failed=0 pending=0` and EXIT=0; use
   `--git-ref origin/main` after merge, or omit `--git-ref` in a working tree;
   add `--pkg <downloaded.pkg>` to hash the local single file):

```powershell
python tools\ps4\p93\agent1\audit_p93_release_consistency.py `
  --git-ref origin/agent-51/p93 --live-github --require-final `
  --json-out analysis\release_gate\p93_agent1\audit_final.json
```

Only after that PASS (plus independent PKG extraction/live re-download
verifiers) should `ps4-fake-pkg-v2.1` tag/release be published. If the final
report/evidence lands on another ref (e.g. `origin/main` after merge), pass
that ref instead.

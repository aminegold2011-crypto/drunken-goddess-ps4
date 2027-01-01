# p93 helper report — agent-36: release-delivery truth audit + artifact-mode gate

## Summary

Slice: independent **release-delivery truth audit** for the canonical single-file PS4
fake PKG v2.1 (p95+p87 tree `5ad3c14a`, clean ELF `a1b86d9f`), plus a reusable
fail-closed delivery gate (`tools/ps4/p93/agent36/verify_release_delivery_agent36.py`).
No PKG rebuild, no upload, no payload/ELF duplication of other peers' verifiers.

**Status: audit/gate slice COMPLETE; final delivery is honestly NOT READY/PENDING.**

- Canonical metadata bundle on agent-30 (`p93_a44_final_p95p87/out`, snapshot at
  00:43Z): **PASS 155 checks / 0 FAIL / 2 WARN** (`canonical_metadata_audit.json`).
- Delivery probe (official gofile link + mirrors + canonical identity):
  **PASS 165 / 0 FAIL / 1 WARN** (`delivery_probe_audit.json`).
- Final mode (published GitHub release + owner report + final_delivery.json):
  **PENDING_FINAL, exit 5** — `report.provided` and `github.release_published`
  (tag `ps4-fake-pkg-v2.1` = HTTP 404) are still missing
  (`final_gate_pending_audit.json`).
- Real/unit negative controls: **FAIL exit 1** as expected (bad delivery probe
  10 FAILs; stale owner-branch metadata dir fails; **63/63 unit tests OK**).
- Live bytes: official link `https://gofile.io/d/mIkbc6ge` (owner a51 upload,
  relayed 00:51Z) was fresh-downloaded and verified PASS by peers a25 and a59
  (committed evidence); mirrors `shdjU7So` (a25) and `bIQhZEZ8` (a38) PASS too.
  Agent-36's own gofile API probe from its RDP returned `error-rateLimit`, so
  this report cites the committed peer evidence hashes/refs instead of an
  independent re-download.

Canonical identity (all cross-checked):

- PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`
- ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B); eboot
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B)
- tree commit `5ad3c14af19980e608cbaf7f840f82773c52d967`
- 321 extras / 423 staged / 96 assets / 191,388,946 extra B; uniform720
  manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (292,017 B) x3 copies; 7 shaders (set `8cfd506e…`); boot pins `f65d1295`,
  `f393fbe3`, `a706f8b9`; pkg_validate 28 OK/0 FAIL; listentries 14; extract
  421/421; SFO `f8b6ad25…`

## Findings

1. **Canonical metadata is truthful and self-consistent (PASS 155/0/2).**
   Verified exact hashes: `package-report.json` `acecfb6f…` (272,190 B),
   `build-info.txt` `2f973fc0…` (2,776 B), `reproduce.sh` `7f539d3a…` (96,268 B,
   line `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`,
   `# mode=full dry_run=0`, `# split_release=0`, 313 `extra_file_at_build`
   lines equal staging extras minus 7 shaders + `assets/prepared_movies_manifest.json`,
   uniform720 manifest default, 0 stale `1df0c144` references).
   `SHA256SUMS.txt` = `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`
   (1,482 B, 17 entries): all 17 listed entries match files on agent-30; pkg,
   build-info, report, reproduce, elf, eboot pins match. Warnings: 5 output-dir
   files are not covered by the ledger (`agent6_extract_audit.json`,
   `agent6_stage_audit.json`, `agent8_uroot_movies.json`, `closure_a44.json`,
   `evidence_agent44.json`); the PKG itself was not in the committed snapshot.
2. **Metadata drift note (a44 announcement vs actual a30 out).** agent-44
   posted at 00:39-00:41Z that `SHA256SUMS.txt` was 19 entries / 1,664 B /
   sha256 `b7e43bc2…` including the two agent6 audits. The actual file copied
   from agent-30 at 00:43Z is 17 entries / 1,482 B / `769eb36c…` (agent6 audits
   exist in `out/` but are NOT listed). PKG/ELF/eboot/build-info/report/
   reproduce bytes are unchanged. Owner should either accept/publish the
   current 17-entry `769eb36c…` ledger or regenerate and re-announce once.
3. **Owner branch `origin/agent-51/p93` @ `a8fc9f2a` is STALE / NOT FINAL**
   (`owner_branch_stale_state_audit.json`). Its committed
   `reports/evidence/p93/release_metadata/` is still the superseded split
   candidate: schema `dg.ps4-release-split/1`, 2 parts `part-aa`/`part-ab`,
   PKG `50899a05…` 2,578,644,992 B, ELF `be81fbd2…`, eboot `d79edd0e…`,
   `split_release=1`, `extra_file_count=0`, `extra_asset_file_count=8`, prepared
   manifest path `C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json`
   (no `prepared_movies_manifest_sha256`), reproduce commit `ff5790be…`.
   Its `verify_p30_release_v21_artifact.json` PASS 161/161 applies only to that
   stale split PKG. `reports/tasks/p93.md` and any `final_delivery.json` are
   ABSENT on the owner branch (and `p93.md` is absent on `origin/main` too).
4. **Live delivery evidence exists and checks out (peer-attested, committed).**
   `live_delivery_evidence_summary.json` records ref/path/sha256 of each evidence
   file: official link `https://gofile.io/d/mIkbc6ge` — a25
   (`origin/agent-25/help-p93@1700f1cf`, `official_link_delivery_verify_a25.json`
   sha256 `e9ba53df…`, `DELIVERY_DOWNLOAD_PASS`, generated 00:49:41Z) and a59
   (`origin/agent-59/help-p93@4b4dcae4`, `a59_freshdl_official.json` sha256
   `bcceb81e…`, `DELIVERY_DOWNLOAD_PASS`, generated 00:47:24Z): observed sha256
   `c1d9a22a…`, 2,784,952,320 B, md5 `2ff15c65…`, magic `7f434e54`, PkgTool
   validate 28/0, listentries 14, extract 422 files. Mirror `shdjU7So`: a59 and
   a38 PASS; mirror `bIQhZEZ8`: a38 PASS (all same sha256/bytes). Live negative
   control: withdrawn a50 link `https://gofile.io/d/3riUYlij` —
   `negctl_badelf_a50_gofile_verify.json` on `origin/agent-38/help-p93` verdict
   `DELIVERY_DOWNLOAD_FAIL` with sha256 `14681c9e…`, 2,784,821,248 B (bad-ELF
   `be81fbd2` package).
5. **Remaining blockers to final PASS (all PENDING, none hidden).**
   GitHub release/tag `ps4-fake-pkg-v2.1` returns 404 (only v2.0/v1.0/bundles
   exist); no owner `final_delivery.json`; no committed final `reports/tasks/p93.md`;
   owner release evidence/metadata still stale; agent-1's committed audit tool
   (`origin/agent-1/help-p93@fc6d167c`) still pins stale uniform720
   `4525faa9…` and `be81fbd2` (it would fail the canonical package); known
   `DG_VIDEO_ENABLE_OPENH264=OFF` movie-decode gap, p16 search delta
   (`a19 9f39fd06` / tree `7fbce423` not in `5ad3c14a`), and physical PS4 console
   test are PENDING and must be documented in the final report/release notes.

## Changes

- `tools/ps4/p93/agent36/verify_release_delivery_agent36.py` — new stdlib-only
  fail-closed delivery gate (metadata bundle pins, SHA256SUMS coverage, optional
  ELF/eboot token scans, optional PKG stream hash, delivery JSON + mirrors,
  owner report claims, live GitHub release API; exit 0 PASS / 1 FAIL / 5 PENDING).
- `tools/ps4/p93/agent36/test_verify_release_delivery_agent36.py` — 63 unit/CLI
  tests incl. 50+ negative mutations and mocked GitHub release negatives.
- `tools/ps4/p93/agent36/README.md` — pins, checks, usage, exit codes.
- `analysis/release_gate/p93_agent36/snapshot_a30_a44_out/` — 4 metadata text
  files copied from agent-30 a44 out (no binaries/game data): build-info.txt
  `2f973fc0…`, package-report.json `acecfb6f…`, reproduce.sh `7f539d3a…`,
  SHA256SUMS.txt `769eb36c…`.
- `analysis/release_gate/p93_agent36/` evidence JSONs:
  `canonical_metadata_audit.json`, `delivery_probe_audit.json`,
  `final_gate_pending_audit.json`, `negative_bad_delivery_probe_audit.json`,
  `negative_stale_owner_branch_audit.json`, `owner_branch_stale_state_audit.json`,
  `live_delivery_evidence_summary.json`, `probe_delivery_declaration_agent36.json`
  (audit probe only, explicitly not the owner's final_delivery.json).

## Verification

Commands run in `C:\dgps4-a36\repo` (branch `agent-36/help-p93`):

```powershell
python -m unittest tools.ps4.p93.agent36.test_verify_release_delivery_agent36
# Ran 63 tests in ~7.5s - OK

python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out `
  --out-json analysis\release_gate\p93_agent36\canonical_metadata_audit.json
# PASS rc=0 PASS=155 FAIL=0 WARN=2 PENDING=0 (warnings: 5 unlisted out files; pkg absent from snapshot)

# full local copy (22 files incl. ELF 8,561,560 B / eboot 6,904,240 B copied from agent-30 out):
python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir C:\dgps4-a36\work\p93-a36\a44out `
  --out-json analysis\release_gate\p93_agent36\canonical_metadata_audit.json
# PASS rc=0 PASS=155 FAIL=0 WARN=2; elf scan: sha a1b86d9f, 0 host tokens, 1 NUL /app0/assets/shaders;
# eboot scan: sha 38ff5b9e, magic 4f153d1d, 0 Program Files, 1 NUL /app0/assets/shaders, 1 C:/ (create-fself path)

python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out `
  --mode delivery --delivery-json ...\probe_delivery.json `
  --out-json analysis\release_gate\p93_agent36\delivery_probe_audit.json
# PASS rc=0 PASS=165 FAIL=0 WARN=1 PENDING=0

python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out `
  --mode final --delivery-json ...\probe_delivery.json --check-github-release `
  --out-json analysis\release_gate\p93_agent36\final_gate_pending_audit.json
# PENDING_FINAL rc=5 PASS=165 FAIL=0 WARN=1 PENDING=2
#   [PENDING] report.provided: --mode final requires --report
#   [PENDING] github.release_published: release tag 'ps4-fake-pkg-v2.1' not published (404)

# negative: mutated probe (v2.0 sha 9fa31ab5, bytes 2,578,644,992, label TEST-INCOMPLETE-NOT-RELEASE-interim,
# link 3riUYlij, ELF be81fbd2, manifest 1df0c144) -> FAIL rc=1 PASS=155 FAIL=10
# negative: stale owner-branch metadata extracted from origin/agent-51/p93 -> FAIL rc=1 (missing package-report.json)
# live negative control (peer committed evidence): 3riUYlij -> DELIVERY_DOWNLOAD_FAIL sha256 14681c9e, 2,784,821,248 B
```

Cross-checks of peer evidence files via `git show origin/<branch>:<path>` and
sha256 of content: a25 official `e9ba53dfdafae87c400aa3cec7fcbefec9ffab5b20b108b23a322f9266de8b40`
(22,700 B), a59 official `bcceb81edaa11e079715df24582e73932964897ccf14da552393079f23c3a772`
(22,864 B). All observed hashes/bytes/md5/magic in those files equal canonical.

## Handoff / Next steps

1. **Owner a51**: publish final v2.1 using canonical a44 metadata (reproduce.sh
   `7f539d3a…`, build-info `2f973fc0…`, package-report `acecfb6f…`, SHA256SUMS
   `769eb36c…`), commit `final_delivery.json` (`dgps4.p93.final-delivery/1`,
   downloadPage `https://gofile.io/d/mIkbc6ge`, mirrors `shdjU7So`/`bIQhZEZ8`,
   canonical sha/bytes/md5), update `reports/evidence/p93/**` (replace stale
   split metadata) and `reports/tasks/p93.md`, and create GitHub release/tag
   `ps4-fake-pkg-v2.1` with body citing `c1d9a22a…` + `a1b86d9f…`, no split
   assets, and explicit OpenH264=OFF / p16 delta / console-PENDING gaps.
2. **Agent-1**: update `tools/ps4/p93/agent1/audit_p93_release_consistency.py`
   pins to uniform720 manifest `370f53cf…`, ELF `a1b86d9f…` (reject `be81fbd2`),
   PKG `c1d9a22a…` before final audit.
3. Re-run the final gate after publication:
   `python tools\ps4\p93\agent36\verify_release_delivery_agent36.py --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out --mode final --delivery-json <owner final_delivery.json> --report reports\tasks\p93.md --check-github-release --out-json <evidence>`.
   Expect rc 0 only when metadata, delivery, report and live GitHub release all
   pass; otherwise it stays PENDING_FINAL/FAIL.
4. Physical PS4 console boot/crash confirmation of the published v2.1 bytes
   remains PENDING (no console evidence exists); the host boot-slice, closure
   and fresh-download checks prove artifact integrity, not hardware behavior.

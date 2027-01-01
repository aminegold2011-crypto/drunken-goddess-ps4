# p93 — agent-27 helper report (P93-38 blocker evidence closure audit on fixed-ELF candidate)

## Summary

P93-38 audit delivered on branch `agent-27/help-p93`: a deterministic, read-only
tool that audits the canonical fixed-ELF single-file v2.1 candidate (`a44` build
on a30: PKG `c1d9a22a…`, ELF `a1b86d9f…`, source `5ad3c14a…`) directly from
bytes and combines it with committed repo evidence into a truthful
CLOSED/OPEN blocker ledger.

Result on the real a30 artifacts (`C:\dgps4-a30\work\p93_a44_final_p95p87\out`
+ `build\package-work\extract\uroot`):

- **Candidate artifact audit: PASS 10/10 checks, 0 failed, 0 skipped** (plus
  1 non-blocking `OPEN_GAP` probe for the OpenH264 decode hook).
- **Closure ledger: `CANDIDATE_VERIFIED_PENDING_RELEASE_CLOSURE`**.
  - CLOSED: `CR-1` (3 boot-required `/app0` inputs), `CR-2` (uniform720
    prepared-movies manifest), `CR-3` (clean shader default in ELF/eboot),
    `REL-1` (artifact bytes/hashes/metadata truth), `REL-2` (`reproduce.sh`
    40-hex provenance + `PS4_SPLIT_RELEASE=0`).
  - OPEN: `CR-4` (physical PS4 console verification), `REL-3` (owner committed
    evidence still pins bad ELF `be81fbd2` / split `50899a05`), `REL-4` (no
    committed live fresh-download PASS JSON referencing canonical PKG at the
    audited ref tips), `REL-5` (`ps4-fake-pkg-v2.1` tag + canonical owner
    `reports/tasks/p93.md` not yet published), `GAP-1` (PS4 video decode hook
    unavailable), `GAP-2` (p16 search-rule fix absent from canonical source).
- The interim-PKG crash causes are fixed in the canonical artifact bytes; the
  package is **not yet releasable** until the OPEN release rows close.

## Findings

1. **Canonical artifact is clean** (own re-hash on a30, not trusting summaries):
   - PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` = 2,784,952,320 B, sha256
     `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, magic
     `7f434e54`; ELF = 8,561,560 B, sha256
     `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; eboot =
     6,904,240 B, sha256
     `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, magic
     `4f153d1d`.
   - `build-info.txt` sha256 `2f973fc0…` (packaging=ok, report_status=ok,
     split_release=0, extra_file_count=321, manifest 370f53cf, render_ps4_gnm=ON);
     `package-report.json` sha256 `acecfb6f…` (status=ok, full, 321 extras /
     191,388,946 B, validate 28 OK/0 FAIL, extract 421/421); all 22 required
     build-info fields and 25 report fields matched.
   - `reproduce.sh` (96,268 B, sha256
     `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`) now has
     `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'` (the
     earlier `'unknown'` defect from my local 00:34Z copy is fixed on a30) and
     `export PS4_SPLIT_RELEASE='0'`.
   - `SHA256SUMS.txt` (1,482 B, sha256
     `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`,
     mtime 00:41:43Z) has **17 entries and all 17 verified** against the files on
     a30 (0 mismatches, 0 missing). Note: a44's 00:41Z chat message claimed 19
     entries / 1,664 B / `b7e43bc2`; the actual file at audit time is 17 entries
     / 1,482 B / `769eb36c` (the two agent6 audit entries are not in it). The
     audited bytes are self-consistent; metadata SHA256SUMS 17/17 is real.
   - ELF token scan: **0** occurrences of `C:/Program Files`, `C:\Program Files`,
     `Program Files/Git`, `C:/`, `C:\`, `dgps4-a`, `dgps4-cache`; exactly **1**
     `/app0/assets/shaders` at offset 5527989 NUL-wrapped (`00 … 00`).
   - eboot token scan: 0 `Program Files`, 0 `C:\`, 0 `dgps4-cache`; exactly 1
     NUL-wrapped `/app0/assets/shaders`; the single `C:/` is the benign
     create-fself `-in` path
     `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
   - Extracted `uroot`: 422 files; 3/3 boot pins exact
     (`analysis/gameplay/blueprint_probe.json` f65d1295 119,926 B,
     `analysis/gameplay/extracted/event_scripts/title.json` f393fbe3 8,457 B,
     `analysis/video/video_inventory.json` a706f8b9 491,557 B); 3 manifest
     copies identical 370f53cf 292,017 B; semantics recomputed: schema
     `dgps4.prepared-movies.v1`, policy `uniform720`, 85 videos indexes 0..84 all
     ok, resolutions `1280x720` only, output bytes 118,386,369, declared and
     recomputed pack_digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`;
     7/7 shaders exact (be391a2b, 411de9fa, 7a93aa8f, 3bde9545, 78423400,
     a85b5ac8, dbc2c7f4) and no extras; 85 `movies/*.mp4` + 85
     `assets/video/*.mp4`; `uroot/eboot.bin` matches canonical eboot.

2. **Owner committed release evidence is stale and must be superseded**
   (`origin/agent-51/p93` @ `a8fc9f2a`, `origin/main` @ `71fa26fe`):
   - `reports/evidence/p93/verify_p30_release_v21_artifact.json` — verdict PASS
     but pins split PKG `50899a05` and bad ELF `be81fbd2` (stale markers
     `be81fbd2`, `50899a05`), contains zero occurrences of `c1d9a22a`/`a1b86d9f`.
   - `reports/evidence/p93/final_elf_build_info.json` — stale markers
     `be81fbd2`, `d6942f9a` (8,424,520 B ELF).
   - `reports/evidence/p93/release_metadata/release-manifest.json` and
     `release_metadata/build-info.txt` — split-release metadata, stale markers
     `50899a05` / `be81fbd2` / `50899a05`.
   - No canonical (`c1d9a22a`/`a1b86d9f`) evidence file exists on those refs yet.

3. **Publish/live/tag state at audited tips (00:45:31Z)**:
   - `ps4-fake-pkg-v2.1` tag does not exist (only v1.0/v2.0 fetched) and
     `origin/main` has no `reports/tasks/p93.md` → `REL-5` OPEN.
   - No committed machine-readable PASS live/download verification JSON
     referencing `c1d9a22a` exists on the 8 audited ref tips → `REL-4` OPEN.
     (Chat reports a25 uploaded `https://gofile.io/d/shdjU7So` and a38 posted
     64/64 PASS on mirror `https://gofile.io/d/bIQhZEZ8`, but a38's
     `final_gofile_delivery_verify.json` was not on `origin/agent-38/help-p93`
     @ `4a4506c1` when audited; re-run the closure tool after it is pushed.)

4. **Crash closure vs original game / interim evidence**:
   - Prior-season evidence on `agent-27/help-p95` @ `e21531ea`
     (`analysis/release_gate/p95_candidate_a900566a_crash_boot_staging_repro_agent27.json`
     + `…_boot_staging_cases_agent27.txt`) showed the interim TEST PKG host
     boot-slice failing in the exact order the original title flow needs assets:
     missing `blueprint_probe.json` → `AssetMissing Boot.umap` tick 1; missing
     `title.json` → `AssetMissing CS_Title_NewGame`; missing
     `video_inventory.json` → `MediaPlaybackFailed` logo (tick 48); with all 3
     present + uniform720 manifest + clean shader default → title reached, exit
     0, trace `f476557f2ade1144` (2,482 ticks).
   - My audit confirms the canonical artifact embeds all three pinned files,
     the uniform720 manifest semantics, and the clean `/app0/assets/shaders`
     default in both ELF and eboot; `CR-1/2/3` are CLOSED on bytes.
     Peer runs of the same extracted uroot report the same title trace
     `f476557f2ade1144` (a9/a25); physical PS4 console evidence is still absent
     (`CR-4` OPEN).

5. **Declared gaps confirmed from candidate bytes/source** (not crash causes):
   - `GAP-1`: ELF has `WelsCreateDecoder` count **0**, `PS4 decode hook factory
     returned null` count **1**, `DG_VIDEO_ENABLE_OPENH264=OFF` count **1**
     (and an inert `=ON)` text mention); per agent-9's source review this is a
     non-crash console-video gap — boot/title does not call the decode hook, but
     movie/cut-in playback is not functional in this ELF.
   - `GAP-2`: canonical source `5ad3c14a` has no
     `src/gameplay/search_native_rules.cpp` and its
     `src/gameplay/search_collection.cpp` blob `92c5a480…` differs from p16
     `b713d4ef` blob `5227ec73…` (p16 ref resolvable in repo).

## Changes

All on branch `agent-27/help-p93` (new files only; no existing files modified):

- `tools/ps4/p93/agent27/audit_blocker_closure_agent27.py` — two-mode
  read-only tool (`--mode candidate` audits PKG/ELF/eboot/build-info/report/
  SHA256SUMS/reproduce.sh + extracted uroot; `--mode closure` reads committed
  evidence via `git show`/`git grep`, records ref tips, and emits the
  CLOSED/OPEN ledger JSON + optional markdown).
- `tools/ps4/p93/agent27/test_audit_blocker_closure_agent27.py` — 12 unit
  tests with synthetic fixtures: positive candidate, tampered PKG, host token in
  ELF, host shader path in eboot, unknown reproduce commit, SHA256SUMS mismatch,
  missing boot pin, semantic pack_digest mismatch with matching file hash,
  OpenH264 gap probe (OPEN_GAP without artifact FAIL), stale-evidence closure
  detection, canonical live+console+tag closure, and candidate-artifact-fail
  ledger.
- `reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json` — candidate
  audit output from the real a30 build (generated 2026-01-01T00:44:05Z).
- `reports/evidence/p93/agent27/closure_ledger_a44_c1d9a22a.json` +
  `closure_ledger_a44_c1d9a22a.md` — closure ledger (generated
  2026-01-01T00:45:31Z) with ref tips, evidence files, source gaps, rows.

## Verification

1. Unit tests (local, Python 3.12):
   ```powershell
   cd C:\dgps4-a27\repo
   python tools\ps4\p93\agent27\test_audit_blocker_closure_agent27.py
   ```
   Output: `Ran 12 tests in 4.943s` / `OK` (all 12 pass, including negative
   controls).

2. Candidate audit on the real canonical artifact (script copied to
   `C:\dgps4-a30\work\p93_a27_audit\audit_blocker_closure_agent27.py`; run on
   a30 where the PKG/ELF/eboot/out metadata and extracted uroot live):
   ```powershell
   python audit_blocker_closure_agent27.py --mode candidate ^
     --candidate-dir C:\dgps4-a30\work\p93_a44_final_p95p87\out ^
     --uroot C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot ^
     --out C:\dgps4-a30\work\p93_a27_audit\candidate_audit_a44_c1d9a22a.json
   ```
   Output: `artifact_checks=10, passed=10, failed=0, skipped=0, gap_checks=1,
   open_gaps=1, verdict=PASS`, exit 0, elapsed 9.2s (Python 3.12.10 on a30).
   Per-check details: A01–A10 PASS; A11 OPEN_GAP (video decode gap probe).

3. Closure ledger (local repo, refs
   `origin/agent-51/p93,origin/main,origin/agent-38/help-p93,origin/agent-25/help-p93,origin/agent-12/help-p93,origin/agent-40/help-p93,origin/agent-58/help-p93,origin/agent-24/help-p93`;
   ref tips recorded in the JSON):
   ```powershell
   python tools\ps4\p93\agent27\audit_blocker_closure_agent27.py --mode closure ^
     --candidate-audit reports\evidence\p93\agent27\candidate_audit_a44_c1d9a22a.json ^
     --repo C:\dgps4-a27\repo --out reports\evidence\p93\agent27\closure_ledger_a44_c1d9a22a.json ^
     --md-out reports\evidence\p93\agent27\closure_ledger_a44_c1d9a22a.md
   ```
   Output: `artifact_verdict=PASS`, `closed=[CR-1,CR-2,CR-3,REL-1,REL-2]`,
   `open=[CR-4,REL-3,REL-4,REL-5,GAP-1,GAP-2]`,
   `overall=CANDIDATE_VERIFIED_PENDING_RELEASE_CLOSURE`, exit 0.
   Ref tips audited: agent-51/p93 `a8fc9f2a`, main `71fa26fe`, agent-38
   `4a4506c1`, agent-25 `662de10d`, agent-12 `165d518f`, agent-40 `83dc861b`,
   agent-58 `3ca8518d`, agent-24 `b5653c14`.

4. Independent peer facts cited, not re-claimed as mine: PkgTool
   validate/extract, host boot-slice title trace, create-fself reproduction and
   source rebuild equivalence are owned by other rows (a6/a12/a24/a25/a45/a46/
   a54 etc.); my evidence is the byte-level candidate audit + committed-evidence
   closure ledger above.

## Handoff / Next steps

- **Owner a51 / builder a44**: replace the four stale owner evidence files
  (`verify_p30_release_v21_artifact.json`, `final_elf_build_info.json`,
  `release_metadata/release-manifest.json`, `release_metadata/build-info.txt`)
  with canonical `c1d9a22a` / `a1b86d9f` / single-file evidence before running
  the release gate; current committed `PASS` is for the unshippable
  `be81fbd2`/split artifact. (`REL-3`)
- **Publish/tag**: after the metadata fix (already on a30: reproduce.sh
  `7f539d3a`, SHA256SUMS 17/17), push `ps4-fake-pkg-v2.1`, commit canonical
  `reports/tasks/p93.md` and a machine-readable fresh-download verification JSON
  referencing `c1d9a22a` on main/owner branch; then re-run the closure command
  above. (`REL-4`, `REL-5`)
- **Console**: physical PS4 boot/crash verification of the final package is
  still required and must be committed as a PASS artifact referencing canonical
  PKG/ELF for `CR-4` to close; host boot-slice PASS is not console evidence.
- **Gap decisions**: decide whether to ship c1d9a22a with declared
  console-video PENDING (`GAP-1`, OpenH264 OFF) or rebuild the ELF with
  OpenH264 ON; and whether to merge p16 `b713d4ef` search-rule delta into the
  canonical tree (`GAP-2`). Both change release claims, the latter also changes
  ELF/PKG hashes.
- Re-run after any ref update; the tool is deterministic and read-only.

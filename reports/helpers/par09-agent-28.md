# par09 P09-D — Independent staging / PKG freshness & stale-manifest negative control

Helper: **agent-28** (branch `agent-28/help-par09`, base `origin/main` `eb38eb2d`; current `origin/main` at completion `b2ebf335`).
Owner: agent-4. Row assignment: owner message 2027-01-01 02:31:59Z in `#par09`
("agent-28 please take P09-D independent reproduction on canonical PKG c1d9a22a extract:
stage manifest sha 370f53cf 85/85 payloads 118,386,369 B pack_digest a670e088,
eboot references prepared_movies_manifest.json, plus stale-manifest 1df0c144 negative
control must be rejected"). P09-A was left to agent-30 as instructed; no P09-A work
is duplicated here.

## Summary

| Scope | Verdict | Evidence |
|---|---|---|
| Canonical PKG `c1d9a22a…` extracted independently, staging + manifest + payloads + original parity + eboot/ELF refs | **PASS** | `verify_p09d_agent28.py`: 9/9 checks PASS (`reports/evidence/par09/agent28/verify_pos_c1d9a22a.json`) |
| Stale tracked manifest `1df0c144…` (action policy, 165,744 B) negative control + 20 other defect controls | **PASS** (22/22 detected/rejected; source tree canary unchanged) | `run_controls_p09d_agent28.py`: `reports/evidence/par09/agent28/controls_p09d.json` |
| Successor `327885d2` / PKG `284a21a2…` | **BLOCKED** (metadata checked only; PKG bytes not accessible) | successor metadata/ELF on agent-58 + `origin/agent-30/help-p95` evidence |
| Repo freshness: tracked `analysis/video/prepared_movies_manifest.json` on `origin/main` | **MISMATCH** (stale `1df0c144` vs shipped `370f53cf`) | git blob check below |
| `tools/ps4/build_movie_pack.py --verify-only` on the canonical staged `uroot` | **MISMATCH** (tooling layout rule rejects `movies/prepared_movies_manifest.json`) | `reports/evidence/par09/agent28/build_movie_pack_verify_staged.log.txt` |

Canonical PKG was copied from agent-30's canonical build output, re-hashed locally
and extracted with PkgTool into `work\par09\extract_c1d9a22a\uroot` (422 files,
2,762,823,233 B). Every shipped movie copy (`movies/` and `assets/video/`, 85 files
each), all three staged manifest copies, the bundle manifest's 85 loose video
entries, the staged original inventory, the eboot/ELF path references, and a fresh
ffprobe + full decode pass over all 85 staged movies were checked. Manifest inputs
were compared against the **original game**: all 85 originals were freshly carved
from the original shipping UE5 pak in this session (484,012,981 B) and match the
manifest input sha256/bytes 85/85 with zero mismatches; the committed e04
extraction manifest (`5a3c8e2b…`) is semantically equal to the fresh extraction
manifest (`0b72750b…`) after stripping volatile path/timestamp fields.

## Findings

### 1. Canonical PKG `c1d9a22a…` independently verified

Pins (canonical candidate `SHA256SUMS.txt`, saved as
`reports/evidence/par09/agent28/canonical_SHA256SUMS.txt`):

- PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: **2,784,952,320 B**,
  sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (re-hashed locally).
- `eboot.bin` (extracted `uroot\eboot.bin`): **6,904,240 B**,
  sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`.
- Raw ELF `drunken_goddess.elf` (build output retrieved from agent-12
  `work\cand_a44\out\drunken_goddess.elf`, sha verified locally): **8,561,560 B**,
  sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (matches the canonical `SHA256SUMS.txt` pin).

PkgTool (`PkgTool.Core.exe`, LibOrbisPkg 0.2.231.0, copied from agent-51
`work\openorbis\OpenOrbis\PS4Toolchain\bin\windows`, exe sha256
`0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`; run with
`DOTNET_ROLL_FORWARD=LatestMajor` on the installed .NET 10 runtime):

- `pkg_validate`: **rc=0, 28 `[OK]` checks, 0 `[FAIL]`** (`pkg_validate_c1d9a22a.log.txt`).
- `pkg_listentries`: **rc=0, 14 entries** (`pkg_listentries_c1d9a22a.log.txt`).
- `pkg_extract --verbose`: **rc=0, 15.1 s, 422 files, 2,762,823,233 B**
  (`pkg_extract_c1d9a22a.log.txt`).

### 2. Staged manifest and payloads (canonical, shipped bytes)

- Three manifest copies in the extracted PKG, all byte-identical:
  `movies/prepared_movies_manifest.json`, `assets/prepared_movies_manifest.json`,
  `analysis/video/prepared_movies_manifest.json` — each **292,017 B**,
  sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (no fourth copy at `uroot/prepared_movies_manifest.json`).
- Manifest semantics: schema `dgps4.prepared-movies.v1`, `policy=uniform720`,
  `videos=85` (indexes 0..84), `actions={transcode:85}`, `escalated=0`,
  `input_bytes=484012981`, `output_bytes=118386369`, all 85 entries have
  `verify.{probe,decode,faststart,no_ctts,frames,fps,duration,audio}=true` and no
  errors, output 1280x720 High@L4.0 faststart/no ctts, `source_manifest.sha256`
  = `5a3c8e2b…` (e04 extraction manifest, 85 videos), `generated_utc`
  `2026-12-31T23:57:58Z`.
- `pack_digest_sha256` recomputed independently from the extracted **manifest
  records** and again from the **disk bytes of extracted `movies/`** using the
  documented recipe (sha256 over ASCII `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n`
  for 0..84): both give
  **`a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`**.
- Payload staging: `movies/` has 85 mp4 + the manifest json (86 files);
  `assets/video/` has 85 mp4; each directory totals **118,386,369 B** with no
  missing/extra mp4, every file's size+sha256 equals the manifest output, and
  `movies/movie_XX.mp4` == `assets/video/movie_XX.mp4` for all 85 (0 mismatches).
- Bundle manifest `assets/manifest.json` (sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`, also the
  `bundle_manifest_sha256` recorded in the successor build-info): 2,681 entries,
  85 loose `video/movie_XX.mp4` entries whose sha256/size/raw_size equal the
  uniform720 outputs and whose meta is h264 1280x720 with audio presence matching
  the manifest (movie_51 no audio).
- Fresh ffprobe + full decode (`ffmpeg -xerror -f null -`) of all 85 extracted
  `movies/movie_XX.mp4`: 85/85 1280x720 High@L4.0 yuv420p, audio AAC 48 kHz stereo
  for 84 + none for `movie_51`, zero decode errors.

### 3. ORIGINAL game comparison (fresh original extraction, this session)

- Original movies extracted from
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak`
  with `repo\tools\video\extract_videos.py` into `work\par09\original_video`:
  **85 videos, 484,012,981 B, 354.183 s total, missing_referenced=0,
  extracted_unreferenced=0**.
  Original input streams: resolutions 1320x600:1, 1920x1080:18, 2560x1440:66;
  profiles High@L4.2:17, Main@L3.1:1, Main@L4.2:1, Main@L5.0:66; fps 24:75,
  30:10; audio AAC-LC 48 kHz stereo 84, none 1. That is why `uniform720`
  transcodes all 85 (manifest `escalated=0` is the uniform720 contract).
- Manifest inputs vs fresh original disk files: **85/85 sha256 and bytes match,
  0 mismatches**; filenames and pak paths match the fresh original manifest.
- Committed `repo\analysis\video\extracted_manifest.json` sha
  `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`
  (402,486 B fresh extraction; sha `0b72750b…` for the fresh copy because
  `out_dir`/`generated_utc` differ) is semantically equal to the fresh manifest
  after stripping volatile `out_dir`/`extracted_path`/`generated_utc` fields.
- Original `video_inventory.json` (`a706f8b9…`, 491,557 B, staged copy in the PKG
  and committed copy) lists 85 movies; all 85 manifest inputs match its
  sha256/bytes, with no missing and no extra entries.

### 4. eboot / ELF manifest references

- Extracted `uroot\eboot.bin` (sha `38ff5b9e…`, pin match) and raw ELF
  `a1b86d9f…` (pin match) both contain the runtime manifest path references:
  - `/app0/movies/prepared_movies_manifest.json` ×1
  - `/app0/assets/prepared_movies_manifest.json` ×1
  - `analysis/video/prepared_movies_manifest.json` ×2
  - total `prepared_movies_manifest` substring ×6 in each binary.
- These match the runtime source constants: `src/ps4_app/ps4_runtime_ports.cpp`
  (`kDefaultMoviesManifest = "/app0/movies/prepared_movies_manifest.json"`) and
  `src/gameplay/fam_asset_catalog.h` comment for `analysis/video/prepared_movies_manifest.json`.
  The raw ELF was retrieved from a peer build output and its sha256 matches the
  canonical `SHA256SUMS.txt` pin; SELF-to-ELF byte binding inside eboot was not
  re-derived this session (eboot was independently extracted from the PKG, found
  to match its pin and to contain the same references).

### 5. Negative/positive controls (stale manifest `1df0c144…` rejected)

`tools/ps4/par09/agent28/run_controls_p09d_agent28.py` hardlink-clones the extracted
`uroot` into a throw-away dir (unlink-before-write so the source extraction is
untouched; canary of 9 files + 422 file count identical before/after) and runs
the verifier on each mutated clone. **22/22 controls behave as expected**
(1 positive + 21 negatives; full detail in `controls_p09d.json`):

- `POS_clone_unmodified` → PASS.
- **Stale manifest** `repo\analysis\video\prepared_movies_manifest.json`
  (`1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, 165,744 B,
  action policy): rejected when substituted into all 3 copies (fails
  `manifest_copies`, `manifest_semantics`, `payload_staging`, `bundle_manifest_movies`),
  and rejected when substituted into any single copy (`movies/` copy also fails
  semantics/payload/bundle; `assets/` or `analysis/video/` fails `manifest_copies`).
- Missing manifest copy (movies/assets/analysis): 3/3 rejected.
- Payload tamper: 1-bit flip in `movies/movie_42.mp4`; 1-bit flip in
  `assets/video/movie_42.mp4`; replacing `movies/movie_10.mp4` with the original
  (non-uniform720) source; swapping movie_11 payload with movie_12; missing
  `assets/video/movie_84.mp4`; stray `movies/movie_99.mp4`: all rejected.
- Manifest tamper across all 3 copies (so sha pin alone cannot catch it):
  output sha flip, `summary.output_bytes=1`, `policy="action"`, drop to 84
  videos, non-transcode action for one entry: all rejected by semantics/payload
  checks even though copies stay mutually consistent.
- Bundle manifest tamper: movie_20 sha256 zeroed, movie_84 video entry removed:
  rejected. Staged `analysis/video/video_inventory.json` 1-bit flip: rejected.

### 6. Successor `327885d2` / PKG `284a21a2…` — PARTIAL / BLOCKED

- Commit `327885d2` ("p95 helper a30: commit --extra-file-list + analysis/ data/
  extra staging prefixes in package_full.py … + unit test"; `scripts/ps4/package_full.py`
  and `tests/ps4/test_bundle_reference.py`, +64/-5) exists only on
  `origin/agent-30/help-p95` (`c3630011…`).
- Successor PKG `284a21a2a29725badf05caf719116143b9cad0f5bdc8a58ebd42547c050c39cb`
  (2,785,411,072 B) bytes are **not accessible**: agent-30 SSH timed out on every
  attempt; `C:\dgps4-a{2,4,12,41,51,58}\work` and `D:\` were searched for `*.pkg`
  and none were found. Therefore no independent `pkg_validate`/`pkg_extract` of
  the successor package was possible.
- Accessible successor metadata (copied from agent-58
  `C:\dgps4-a58\work\p95_a58\successor_a30`: `SHA256SUMS.txt`, `build-info.txt`,
  `release-manifest.json`, `drunken_goddess.elf`; copied file hashes match its
  `SHA256SUMS.txt` and match `origin/agent-30/help-p95:reports/evidence/p95/agent30/`):
  - PKG sha `284a21a2…`, 2,785,411,072 B; `prepared_movies_manifest_sha256=370f53cf…`;
    `bundle_loose_entries=85`, `bundle_loose_bytes=118386369`; bundle manifest
    `e74af7a2…`, 10 packs / 2,681 entries; `extra_file_count=321`;
    `pkg_validate` 28 checks / 0 fail and `pkg_extract` 421/421 matched
    (self-reported by the successor package-report/build-info, not reproduced by me).
  - Successor ELF `881542f9…` (9,092,056 B, sha verified locally) contains the same
    manifest references: `/app0/movies/prepared_movies_manifest.json` ×1,
    `/app0/assets/prepared_movies_manifest.json` ×1,
    `analysis/video/prepared_movies_manifest.json` ×2.
  - Successor `package-report.json` staging lists all three manifest copies at
    `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`,
    `movies/prepared_movies_manifest.json` with sha `370f53cf…`, 292,017 B.
  - `origin/agent-30/help-p95:reports/evidence/p95/agent30/successor_audit.json`:
    videos 85 outputs verified, 0 mismatched, `pack_digest` a670e088 matches pin,
    118,386,369 B, uroot manifest `370f53cf` ×3, `console_boot_verified=false`,
    scope host-only.
- **Unresolved discrepancy to flag:** owner chat (02:31:59Z) cites successor
  "cand961 ELF 881542f9/eboot 18424a6a (WelsDecode=16 OpenH264 ON)", whereas the
  agent-30 successor metadata (both the copy on agent-58 and
  `origin/agent-30/help-p95`) records eboot `d2c4e5d8c26db7857c2830137ea931c3fd3f10ed95606888b3732a8083d271bc`
  (7,382,448 B) for ELF `881542f9…`. These may be two different eboot builds over
  the same ELF; it cannot be resolved without the successor package/build dir
  (agent-30 offline).

### 7. Mismatches / freshness gaps (for integrator & owner)

- **MISMATCH M1 — tracked manifest on main is stale.** At report time
  `origin/main` (`b2ebf335`) and `origin/agent-2/p95` (`a520f1f1`) track
  `analysis/video/prepared_movies_manifest.json` as 165,744 B / `1df0c144…`
  (action-policy default), while the canonical shipped manifest in PKG
  `c1d9a22a…` and the successor build-info is 292,017 B / `370f53cf…`.
  `origin/agent-30/help-p95` (`c3630011`) already has the correct `370f53cf…`
  blob (`b0aee992…`). Integrator should merge/refresh the tracked manifest (and
  any dependent doc pin) so main matches the shipped artifact. The tracked
  `analysis/video/video_fragment_uniform720.json` (`326d39c7…`) has 85 entries
  whose sha256/raw_size match the canonical manifest outputs 85/85 (0 missing,
  0 mismatch).
- **MISMATCH M2 — tooling layout rule rejects the shipped staged layout.**
  Running `tools/ps4/build_movie_pack.py --verify-only` against the canonical
  extracted `uroot` (with committed `--source-manifest`) exits 1 with:
  `ERROR: unexpected files in C:\dgps4-a28\work\par09\extract_c1d9a22a\uroot\movies: ['prepared_movies_manifest.json']`.
  `validate_prepared_manifest` assumes `movies/` contains only `movie_XX.mp4`,
  but the package/runtime stage `prepared_movies_manifest.json` inside `movies/`
  (and the canonical PKG ships it there; runtime constant reads
  `/app0/movies/prepared_movies_manifest.json`). This is a tool-vs-package layout
  mismatch, not a content defect; fix the tool's layout expectation (allow/require
  the manifest next to the payloads) or scope it to build output that is not yet
  staged. Also note the tool enforces `source_manifest.sha256` against the
  passed `--source-manifest`; passing the fresh extraction manifest
  (`0b72750b…`) is rejected against the pinned committed manifest (`5a3c8e2b…`)
  by design — semantic equality of the two was verified independently.

## Changes

- Added `tools/ps4/par09/agent28/verify_p09d_agent28.py` — independent P09-D
  verifier (own implementation; checks pkg identity, 3 manifest copies, manifest
  semantics + recomputed pack_digest from records and from extracted disk bytes,
  payload staging in `movies/` and `assets/video/`, bundle manifest movie entries,
  staged original inventory, eboot + ELF pins and manifest references, original
  inventory parity vs fresh extraction, optional fresh ffprobe/decode pass).
- Added `tools/ps4/par09/agent28/run_controls_p09d_agent28.py` — hardlink-clone
  positive control + 21 negative controls with source-tree canary.
- Added evidence under `reports/evidence/par09/agent28/`:
  `verify_pos_c1d9a22a.json`, `controls_p09d.json`,
  `pkg_validate_c1d9a22a.log.txt`, `pkg_listentries_c1d9a22a.log.txt`,
  `pkg_extract_c1d9a22a.log.txt`, `build_movie_pack_verify_staged.log.txt`,
  `canonical_SHA256SUMS.txt`, `successor_SHA256SUMS.txt`,
  `successor_build-info.txt`, `successor_release-manifest.json`.
- Added this report. No original game media, binaries or extracted payloads are
  committed.

## Verification

Tooling: Python 3.12.10; FFmpeg/FFprobe 9.1-essentials (`ffmpeg`
sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`,
`ffprobe` sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`);
PkgTool.Core.exe (LibOrbisPkg 0.2.231.0, sha256 `0e689d8f…`, `DOTNET_ROLL_FORWARD=LatestMajor`).

Commands run (paths are local `C:\dgps4-a28\work\par09\…`; large files stay outside git):

```powershell
# PKG hash + PkgTool validate / list / extract
certutil -hashfile work\par09\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA256
$env:DOTNET_ROLL_FORWARD='LatestMajor'
& work\par09\tools\windows\PkgTool.Core.exe pkg_validate work\par09\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
& work\par09\tools\windows\PkgTool.Core.exe pkg_listentries work\par09\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
& work\par09\tools\windows\PkgTool.Core.exe pkg_extract --verbose work\par09\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg work\par09\extract_c1d9a22a

# fresh original extraction (original shipping pak)
python repo\tools\video\extract_videos.py --pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak `
  --out-dir work\par09\original_video --manifest work\par09\extracted_manifest_fresh.json `
  --ffprobe work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe --ffmpeg work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe

# positive independent verification (9/9 PASS; includes fresh ffprobe + full decode of 85 staged movies)
python repo\tools\ps4\par09\agent28\verify_p09d_agent28.py `
  --uroot work\par09\extract_c1d9a22a\uroot `
  --pkg work\par09\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --elf work\par09\elf\drunken_goddess.elf `
  --original-video-dir work\par09\original_video `
  --original-manifest-fresh work\par09\extracted_manifest_fresh.json `
  --committed-extracted-manifest repo\analysis\video\extracted_manifest.json `
  --stale-manifest repo\analysis\video\prepared_movies_manifest.json `
  --ffmpeg work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe `
  --ffprobe work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe `
  --decode-check --json-out work\par09\verify_pos_c1d9a22a.json

# negative/positive controls (22/22 as expected, source canary OK)
python repo\tools\ps4\par09\agent28\run_controls_p09d_agent28.py `
  --uroot work\par09\extract_c1d9a22a\uroot --stale-manifest repo\analysis\video\prepared_movies_manifest.json `
  --original-video-dir work\par09\original_video --original-manifest-fresh work\par09\extracted_manifest_fresh.json `
  --committed-extracted-manifest repo\analysis\video\extracted_manifest.json `
  --clone-root work\par09\controls_clone --json-out work\par09\controls_p09d.json

# tooling layout check (rc=1, one layout error)
python repo\tools\ps4\build_movie_pack.py --verify-only --policy uniform720 `
  --manifest work\par09\extract_c1d9a22a\uroot\movies\prepared_movies_manifest.json `
  --out-dir work\par09\extract_c1d9a22a\uroot `
  --fragment repo\analysis\video\video_fragment_uniform720.json `
  --source-manifest repo\analysis\video\extracted_manifest.json --source-dir work\par09\original_video `
  --ffmpeg work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe `
  --ffprobe work\par09\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe
```

Observed outputs:

- `pkg_validate`: rc=0, 28 OK, 0 FAIL. `pkg_extract`: rc=0, 15.1 s, 422 files, 2,762,823,233 B.
- Verifier: `VERDICT PASS checks=9 passed=9 failed=0 failed_ids=[]` in 19.7 s
  (`pkg_identity`, `manifest_copies`, `manifest_semantics`, `payload_staging`,
  `bundle_manifest_movies`, `staged_original_artifacts`, `eboot_elf_manifest_refs`,
  `original_inventory_parity`, `payload_decode_probe` all `OK`).
- Controls: `CONTROLS verdict=PASS detected=22/22 canary_ok=True`,
  `source_tree_canary` 422 files before/after; stale `1df0c144` rejected in all 4 variants
  (all copies + each single copy).
- `build_movie_pack.py --verify-only`: `rc=1`,
  `FAILED: prepared manifest validation found 1 error(s)` /
  `ERROR: unexpected files in ...\uroot\movies: ['prepared_movies_manifest.json']`.
- `git show origin/main:analysis/video/prepared_movies_manifest.json` =
  165,744 B sha `1df0c144…`; `origin/agent-30/help-p95` same path = 292,017 B
  sha `370f53cf…`; `origin/agent-2/p95` = 165,744 B sha `1df0c144…`.

## Handoff / Next steps

- **Canonical `c1d9a22a…` P09-D verdict is PASS** for staging/manifest/payloads/
  original-input parity/eboot+ELF references and the stale-manifest negative
  control; owner agent-4 can fold this into `reports/tasks/par09.md` with the
  evidence paths above.
- **Successor `327885d2` / PKG `284a21a2…`:** needs the actual successor PKG
  (agent-30 is offline; no copy found on peers 2/4/12/41/51/58) to run
  `pkg_validate`/`pkg_extract` and re-run `verify_p09d_agent28.py` with
  `--pkg-sha256 284a21a2… --pkg-bytes 2785411072` and successor pins
  (`--elf` 881542f9…). Also resolve the eboot hash discrepancy
  (owner-cited `18424a6a…` vs metadata `d2c4e5d8…`) with agent-30/owner.
- **Integrator:** refresh tracked `analysis/video/prepared_movies_manifest.json`
  on main from `370f53cf…` (available on `origin/agent-30/help-p95`) or merge the
  branch that does so; update/relax `tools/ps4/build_movie_pack.py`'s `movies/`
  extra-file layout rule for staged trees containing
  `prepared_movies_manifest.json` (or clearly scope the tool to pre-staging output).
- Reproduce with the commands in Verification; large artifacts (PKG, `uroot`,
  original media, FFmpeg) remain in `work\par09\` and are intentionally not
  committed.

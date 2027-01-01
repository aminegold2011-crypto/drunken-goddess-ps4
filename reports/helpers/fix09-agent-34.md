# fix09 helper report — agent-34: single-layout staged manifest + verify-only contract tool gaps

## Summary

Independent helper slice on top of owner `agent-1/fix09` @ `28aa3efd`
(`28aa3efddec47b59c20b23cf1b5eea4e3e058ede`, branch `agent-34/help-fix09`).
I fixed four host-tool contract gaps that block/weakly validate the packaged
single-copy `/app0/movies` layout (85 loose MP4 payloads + one staged
`movies/prepared_movies_manifest.json`, no duplicate `/app0/assets/video`) and
added a separate regression test file so the owner-reserved
`tests/assets/test_build_movie_pack.py` is untouched:

1. `tools/ps4/build_movie_pack.py`: `validate_prepared_manifest` now allows the
   single staged `movies/prepared_movies_manifest.json` only when it parses to
   the same JSON document as the manifest under validation; any other extra
   file/dir, malformed JSON, non-regular staged entry, or stale (different)
   staged manifest is rejected. Previously a clean staged directory failed
   with `unexpected files in ...movies: ['prepared_movies_manifest.json']`.
2. `tools/ps4/build_movie_pack.py`: `--verify-only` at a non-default/staged
   `--out-dir` now derives the expected fragment `source_root` from the
   prepared manifest's `output.out_dir` label (the committed fragment's
   `C:/dgps4-cache/analysis/video_prepared_720`) instead of the CLI path.
   Previously every staged/moved tree reported a stale fragment
   (`existing fragment source_root differs from freshly derived value`).
   `validate_fragment_doc(..., out_dir, check_payloads=True)` still checks the
   real payload sizes/SHA-256 under the CLI `--out-dir`.
3. `tools/ps4/prepare_movies.py`: defaults now target the canonical pack
   (`DEFAULT_OUT_DIR = C:/dgps4-cache/analysis/video_prepared_720`,
   `--policy` default `uniform720`) matching `build_movie_pack.py` and
   `analysis/video/prepared_movies_manifest.json`; legacy `action` policy is
   still selectable with `--policy action`.
4. `tools/ps4/prepare_movies.py`: `--verify-only` now enforces the same
   contract as `build_movie_pack.validate_prepared_manifest` and the runtime
   `validatePreparedMovieManifest` (`src/runtime/video_manifest.cpp:1352`
   requires `summary.escalated == 0`): requested policy match, POSIX
   `output.out_dir` label, `tools.x264_threads == 1`, `summary.escalated == 0`,
   uniform720 per-video action/resolution/High@L40, recomputed
   `summary.output_resolutions` / `output_video_profiles`, uniform720 recipe
   keys `uniform720_escalated_contract` and `regenerated_from`, and
   `source_manifest` schema/videos/SHA-256 against the repo extraction
   manifest. Previously `--verify-only` accepted a manifest mutated to
   `summary.escalated=19` and a manifest with the uniform720 recipe keys
   removed (both rc0).

No owner-reserved runtime, packaging, C++, docs, pins or bundle metadata files
were touched. No console claim is made: PS4 hardware decode/playback of the
loose `/app0/movies` layout remains console-PENDING.

## Findings

- Canonical committed artifacts on owner `28aa3efd` are consistent:
  `analysis/video/prepared_movies_manifest.json` 292,017 B sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  policy `uniform720`, 85/85 `transcode`, 1280x720 High@L4.0, 118,386,369 B
  output, pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`;
  `video_fragment.json` 58,168 B sha256
  `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`,
  `source_root = C:/dgps4-cache/analysis/video_prepared_720` (same bytes as
  `video_fragment_uniform720.json`); source manifest sha256
  `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`
  (matches the raw repo file).
- Original/existing-owner mismatches found by direct CLI runs before edits
  (logs kept in `C:\dgps4-a34\work\fix09_a34\logs\baseline_*.txt`):
  - `build_movie_pack.py --verify-only --out-dir <staged_single>` rc=1:
    `ERROR: unexpected files in C:\dgps4-a34\work\fix09_a34\staged_single\movies: ['prepared_movies_manifest.json']`
    where `staged_single/movies` held 85 hardlinks to the canonical payloads
    plus a byte copy of the canonical manifest.
  - `build_movie_pack.py --verify-only --out-dir <staged_nomanifest>` rc=1:
    `FAILED: existing fragment ...video_fragment.json is stale (1 difference(s))`
    / `ERROR: existing fragment source_root differs from freshly derived value`.
  - `prepare_movies.py --verify-only --policy uniform720 --out-dir <720 cache>
    --output-manifest mut_escalated.json` rc=0 (`verify: 85/85 ... 0 errors`)
    despite `summary.escalated=19` (mutant sha256 `6137bb16...`).
  - Same command with `mut_missing_recipe.json` (uniform720 recipe keys
    `uniform720_escalated_contract` and `regenerated_from` removed) rc=0
    (`verify: 85/85 ... 0 errors`, mutant sha256 `bbc5f620...`).
  - `prepare_movies.py` defaults were `--policy action` and
    `video_prepared`, pairing a non-canonical policy/cache with the committed
    uniform720 manifest in `analysis/video/`.
- The fix keeps the existing default cache tree working unchanged when the
  staged manifest is absent (legacy layout still validates), and the canonical
  default `build_movie_pack.py --verify-only` and `prepare_movies.py
  --verify-only` remain byte-for-byte non-mutating (`wrote=False`, manifest and
  fragment hashes above unchanged in git status).

## Changes

Files changed on `agent-34/help-fix09` (only these three):

- `tools/ps4/build_movie_pack.py` (+43/-4):
  - added `STAGED_MANIFEST_NAME = "prepared_movies_manifest.json"`;
  - `validate_prepared_manifest`: exclude that one name from the "unexpected
    files" set, reject non-regular staged entry, invalid JSON, or parsed JSON
    unequal to the manifest under validation (semantic equality; packaging
    should still copy canonical CRLF bytes);
  - added `fragment_verify_source_root(manifest, out_dir)` (manifest
    `output.out_dir` label if non-empty string, else `out_dir`);
  - `main`: in `--verify-only`, pass that root to `build_fragment_doc` so the
    freshly derived document matches the committed fragment at any staged
    `--out-dir`; all other modes keep writing `out_dir` as before.
- `tools/ps4/prepare_movies.py` (+102/-8):
  - docstring/`--out-dir` help/`DEFAULT_OUT_DIR` updated to
    `C:\dgps4-cache\analysis\video_prepared_720`; `--policy` default changed
    to `uniform720` with `action` documented as legacy/explicit;
  - added `verify_contract_errors(manifest, expected_policy)` implementing the
    contract checks listed in Summary;
  - `verify_manifest` appends those errors and checks `source_manifest`
    sha/schema/videos against the resolved extraction manifest passed from
    `main`'s `--verify-only` path.
- `tests/assets/test_movie_pack_staged_layout.py` (new, 10 tests):
  - staged manifest allowed when matching; stale/malformed/directory entries
    and stray files rejected; other layouts unchanged;
  - committed manifest/fragment pins and fragment derivation for a staged
    non-default out-dir + `out_dir` fallback;
  - `prepare_movies` default policy/out-dir/manifest and 14 contract mutation
    cases (policy mismatch/invalid, escalated, recipe keys/missing recipe,
    action/resolution/profile, out_dir backslash, x264_threads/tools missing,
    summary resolutions/profiles).

## Verification

Environment: Windows RDP `runnervm4wwbs` (Intel Xeon Platinum 8573C),
Python 3.12.10, ffmpeg/ffprobe 9.1 essentials (`ed8f66cb8770...` /
`df0199f606fa...`) under `C:\dgps4-cache\tools\ffmpeg\...\bin`. The extracted
inputs and prepared payload cache were populated on this RDP as a copy from
agent-58 and independently hash-checked before any run:
`checked 85, bad=0` for both 85 source files (`C:\dgps4-cache\analysis\video`,
484,012,981 B per manifest) and 85 prepared outputs
(`C:\dgps4-cache\analysis\video_prepared_720\movies`, 118,386,369 B). No game
payloads or original binaries are committed.

Commands and observed results after the fixes:

- `python -m py_compile tools\ps4\build_movie_pack.py tools\ps4\prepare_movies.py tests\assets\test_movie_pack_staged_layout.py`
  → `py_compile OK` (rc 0).
- `python tests\assets\test_movie_pack_staged_layout.py -v`
  → `Ran 10 tests in 0.264s` / `OK` (rc 0).
- `python tests\assets\test_build_movie_pack.py -v`
  → `Ran 15 tests in 1.389s` / `OK` (rc 0; includes `FfmpegSyntheticTest` and
  `RealPayloadsTest` payload hash/size checks, no skips on this RDP). This
  confirms the existing contract test-suite still passes with the new
  defaults and staged-manifest allowance.
- Staged single-layout verify (`staged_single` = 85 hardlinked canonical MP4s +
  `movies/prepared_movies_manifest.json` copy):
  `python tools\ps4\build_movie_pack.py --verify-only --out-dir C:/dgps4-a34/work/fix09_a34/staged_single`
  → rc 0; `verify: outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85
  ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0`;
  `pack_digest_sha256=a670e088... actions={'transcode': 85}`;
  `manifest=...prepared_movies_manifest.json bytes=292017
  sha256=370f53cf...`;
  `fragment=...video_fragment.json bytes=58168 sha256=b6801f6b... entries=85
  wrote=False mode=verify-only`.
- Staged no-manifest verify at a non-default out-dir:
  `--verify-only --out-dir C:/dgps4-a34/work/fix09_a34/staged_nomanifest`
  → rc 0, same 85/85 errors=0 and fragment `b6801f6b... wrote=False`.
- Negative staged manifest:
  `--verify-only --out-dir C:/dgps4-a34/work/fix09_a34/staged_badmanifest`
  (85 hardlinked payloads + `movies/prepared_movies_manifest.json` with
  `summary.escalated=19`) → rc 1:
  `FAILED: prepared manifest validation found 1 error(s)`
  `ERROR: ...\staged_badmanifest\movies\prepared_movies_manifest.json differs from the prepared manifest under validation`.
- Canonical default `python tools\ps4\build_movie_pack.py --verify-only`
  → rc 0, 85/85 errors=0, manifest 292017 B `370f53cf...`, fragment 58168 B
  `b6801f6b... wrote=False mode=verify-only`.
- Default `python tools\ps4\prepare_movies.py --verify-only` (no policy/out-dir
  override; now uniform720 + `video_prepared_720` + committed manifest)
  → rc 0, wall ~11.9 s:
  `verify: 85/85 outputs OK, 0 errors (ffprobe=True, decode=True, sha256=True, faststart=True, frames=True, fps=True, audio=True)`
  `manifest: 292017 bytes sha256=370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f policy=uniform720 pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
- Mutant `mut_escalated.json` via `prepare_movies.py --verify-only
  --output-manifest C:/dgps4-a34/work/fix09_a34/mut_escalated.json`
  → rc 1: `error: summary.escalated 19 != 0` / `verify FAILED: 1 error(s)`.
- Mutant `mut_missing_recipe.json` via same command → rc 1:
  `error: recipe.uniform720_escalated_contract missing/empty for uniform720 policy`
  `error: recipe.regenerated_from missing/empty for uniform720 policy`
  / `verify FAILED: 2 error(s)`.

Exact logs are under `C:\dgps4-a34\work\fix09_a34\logs\` on this RDP
(`baseline_*.txt`, `fixed_*.txt`, `new_tests.txt`, `existing_tests.txt`).

## Handoff / Next steps

- Owner agent-1: please cherry-pick/merge branch `agent-34/help-fix09`
  (3 files above; based on your `28aa3efd`). No other helper claimed this
  tool-contract slice in `#fix09`; a2 is doing docs/pins + `package_full.py`
  `REFERENCE_SHA256` only, and this branch does not touch `package_full.py`,
  runtime C++, boot_sequence, docs or bundle metadata.
- Still open on fix09 outside this slice (from helper reports/owner updates):
  `package_full.py` single `/app0/movies` staging dedup (drop 85
  `assets/video` mirrors; stage manifest once at
  `movies/prepared_movies_manifest.json`), runtime
  `validate_loose_on_mount=false` wiring, owner integration of a22 boot-logo
  rule and a45 C++ canonical test updates, stale bundle pins/docs (a2), and
  console decode/playback verification (console-PENDING).
- Determinism caveat left unchanged on purpose: fresh full builds still embed
  measured `wall_seconds`, tool version strings/hashes and resolved `out_dir`
  (`prepare_movies.build_manifest`), and x264 logo outputs differ across CPU
  families (a54/a58 evidence). `--generated-utc` alone therefore still cannot
  reproduce canonical `370f53cf` bytes on a fresh build; this slice makes
  verify-only/defaults truthful and contract-tight but does not claim
  cross-host reproducible regeneration.

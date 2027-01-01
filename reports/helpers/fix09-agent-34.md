# fix09 helper report — agent-34: non-default out-dir verify-only source_root + prepare_movies verify-only contract enforcement

## Summary

Independent helper slice on `fix09` (branch `agent-34/help-fix09`), based on
owner `agent-1/fix09` @ `3fefeec`
(`3fefeec1f50cc216af19452a8ec20819f4054861`). Earlier helper commit `ee19033`
(created against `28aa3efd`) was superseded by a merge of owner `3fefeec` on
this branch; conflicts were resolved in favour of owner's already-landed
changes, keeping only the deltas that owner `3fefeec` still misses (verified by
direct runs on `3fefeec` below).

Remaining gaps fixed on top of owner `3fefeec`:

1. **`tools/ps4/build_movie_pack.py` — `--verify-only` at a staged/moved
   `--out-dir` still failed.** Owner `3fefeec` now accepts the byte-identical
   `movies/prepared_movies_manifest.json` companion, but still derives the
   expected fragment `source_root` from the CLI `--out-dir`, so a clean
   single-layout package tree verifies inputs/outputs and then fails with
   `existing fragment source_root differs from freshly derived value`.
   Added `fragment_verify_source_root(manifest, out_dir)` (uses the manifest's
   `output.out_dir` label, e.g. `C:/dgps4-cache/analysis/video_prepared_720`,
   falling back to `out_dir`) and used it only in `--verify-only` when
   deriving the fragment document. `validate_fragment_doc(..., out_dir,
   check_payloads=True)` still checks the real payload sizes/SHA-256 under the
   CLI `--out-dir`, and owner's byte-identical companion validation is
   unchanged.
2. **`tools/ps4/prepare_movies.py` — `--verify-only` did not enforce the
   canonical manifest contract.** Owner `3fefeec` fixed the defaults
   (`uniform720`, `video_prepared_720`, safe default output-manifest under the
   cache out-dir, `--wall-seconds`) and added build-time `escalated=0`/
   uniform720 recipe keys, but `verify_manifest` on `3fefeec` still accepts a
   mutated manifest. Added `verify_contract_errors(manifest,
   expected_policy)` mirroring `build_movie_pack.validate_prepared_manifest`
   and runtime `validatePreparedMovieManifest`
   (`src/runtime/video_manifest.cpp:1352`): policy validity/requested match,
   POSIX `output.out_dir` label, `tools.x264_threads == 1`,
   `summary.escalated == 0`, canonical `movies/movie_XX.mp4` / `/app0/movies/...`
   paths, uniform720 per-video action/resolution/High@L40, expected action
   counts and `summary.actions`, recomputed
   `summary.output_resolutions` / `summary.output_video_profiles` (uniform720
   85x 1280x720 / High@L4.0), recipe keys `uniform720_escalated_contract` and
   `regenerated_from`, plus `source_manifest` schema/videos/SHA-256 against the
   resolved `analysis/video/extracted_manifest.json`. Owner's defaults,
   `--wall-seconds`, and safe `DEFAULT_OUTPUT_MANIFEST = DEFAULT_OUT_DIR /
   "prepared_movies_manifest.json"` are kept untouched.
3. **`tests/assets/test_movie_pack_staged_layout.py`** (new, 10 tests, separate
   from owner's `tests/assets/test_build_movie_pack.py` to avoid conflicts):
   byte-identical companion acceptance (with/without `manifest_path`,
   tampered/malformed/directory/stray rejection), committed manifest/fragment
   pins, staged-out-dir fragment derivation + fallback, owner's defaults incl.
   safe output-manifest path and `wall_seconds`, and 18 contract mutation
   cases.

No `package_full.py`, runtime C++, boot_sequence, docs, pins, bundle metadata
or committed manifest/fragment bytes were changed by this branch. PS4 console
decode/playback remains console-PENDING.

## Findings

Direct runs on owner `3fefeec` (detached worktree
`C:\dgps4-a34\work\fix09_a34\owner_3fefeec`, logs
`C:\dgps4-a34\work\fix09_a34\logs\owner3fefeec_*.txt`):

- `python tools\ps4\build_movie_pack.py --verify-only` (canonical cache)
  → rc 0, manifest 292,017 B sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  fragment 58,168 B sha256
  `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`,
  errors=0.
- `python tools\ps4\build_movie_pack.py --verify-only --out-dir
  C:/dgps4-a34/work/fix09_a34/staged_single` (85 hardlinked canonical MP4s +
  byte copy of canonical manifest at `movies/prepared_movies_manifest.json`)
  → **rc 1**:
  `FAILED: existing fragment ...video_fragment.json is stale (1 difference(s))`
  / `ERROR: existing fragment source_root differs from freshly derived value`.
  Owner's companion validation passed; only the fragment `source_root` failed.
- `... --out-dir .../staged_badmanifest` (companion overwritten with
  `summary.escalated=19` mutant) → rc 1 with 2 errors:
  `prepared_movies_manifest.json in ...\staged_badmanifest\movies does not
  match prepared manifest ...\prepared_movies_manifest.json (must be
  byte-identical or absent)` and `unexpected files in ...movies:
  ['prepared_movies_manifest.json']`. Owner's companion rejection works.
- `python tools\ps4\prepare_movies.py --verify-only --policy uniform720
  --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest
  C:/dgps4-a34/work/fix09_a34/mut_escalated.json` → **rc 0**:
  `verify: 85/85 outputs OK, 0 errors ...` /
  `manifest: 292018 bytes sha256=6137bb16... policy=uniform720` despite
  `summary.escalated=19`.
- Same with `mut_missing_recipe.json` (uniform720 recipe keys removed)
  → **rc 0**: `verify: 85/85 outputs OK, 0 errors ...` /
  `manifest: 291566 bytes sha256=bbc5f620...`.
  So owner `reports/tasks/fix09.md`'s statement that `--verify-only` "runs the
  same strict validation" is not true on `3fefeec`; the gap is fixed here.
- Canonical artifacts/pins unchanged: manifest 292,017 B `370f53cf...`, policy
  `uniform720`, 85/85 `transcode`, 1280x720 High@L4.0, 118,386,369 B output,
  pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`;
  source manifest `analysis/video/extracted_manifest.json` sha256
  `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`
  matches the manifest's `source_manifest`.

## Changes

Final branch `agent-34/help-fix09` (merge of owner `3fefeec` + remaining
deltas):

- `tools/ps4/build_movie_pack.py`: added `fragment_verify_source_root()` and in
  `main` use it as `build_fragment_doc` source_root only when `--verify-only`.
  Owner's `manifest_path` byte-identical companion check retained unchanged.
- `tools/ps4/prepare_movies.py`: added `verify_contract_errors()`; appended its
  errors plus `source_manifest` schema/videos/SHA-256 checks in
  `verify_manifest` (new optional `source_manifest_path` argument, passed from
  `main`'s `--verify-only` path). Owner's defaults/docstring/wall-seconds logic
  retained unchanged.
- `tests/assets/test_movie_pack_staged_layout.py`: new 10 tests as described
  above.
- `reports/helpers/fix09-agent-34.md`: this report.

## Verification

Environment: Windows RDP `runnervm4wwbs` (Intel Xeon Platinum 8573C),
Python 3.12.10, pinned ffmpeg/ffprobe 9.1 (`ed8f66cb8770...` /
`df0199f606fa...`). Extracted inputs and prepared payload cache were copied
from agent-58 and independently hash-checked before runs: `checked 85, bad=0`
for both 85 source files (`C:\dgps4-cache\analysis\video`, 484,012,981 B) and
85 prepared outputs (`C:\dgps4-cache\analysis\video_prepared_720\movies`,
118,386,369 B). No game payloads or original binaries are committed.

On the final merged branch (logs under
`C:\dgps4-a34\work\fix09_a34\logs\merged_*.txt`):

- `python -m py_compile tools\ps4\build_movie_pack.py
  tools\ps4\prepare_movies.py tests\assets\test_movie_pack_staged_layout.py`
  → `py_compile OK` (rc 0).
- `python tests\assets\test_movie_pack_staged_layout.py -v`
  → `Ran 10 tests in 0.228s` / `OK` (rc 0).
- `python tests\assets\test_build_movie_pack.py -v`
  → `Ran 19 tests in 1.258s` / `OK` (rc 0; owner's 19 tests including
  `FfmpegSyntheticTest` and `RealPayloadsTest`, no skips on this RDP).
- `python tools\ps4\build_movie_pack.py --verify-only --out-dir
  C:/dgps4-a34/work/fix09_a34/staged_single` → **rc 0**; 85/85 checks including
  decode, `errors=0`; manifest 292017 B `370f53cf...`; fragment 58168 B
  `b6801f6b... entries=85 wrote=False mode=verify-only`.
- `... --out-dir .../staged_nomanifest` (no companion manifest) → **rc 0**,
  same fragment verify-only result.
- `... --out-dir .../staged_badmanifest` (tampered companion) → **rc 1** with
  owner's 2 errors (`does not match prepared manifest ... (must be
  byte-identical or absent)` + `unexpected files ...`).
- `python tools\ps4\build_movie_pack.py --verify-only` (canonical default) →
  rc 0, manifest/fragment hashes unchanged `wrote=False`.
- `python tools\ps4\prepare_movies.py --verify-only --policy uniform720
  --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest
  C:/dgps4-a34/repo/analysis/video/prepared_movies_manifest.json` → **rc 0**:
  `verify: 85/85 outputs OK, 0 errors (ffprobe=True, decode=True, sha256=True,
  faststart=True, frames=True, fps=True, audio=True)` /
  `manifest: 292017 bytes sha256=370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f policy=uniform720 pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
- `... --output-manifest .../mut_escalated.json` → **rc 1**:
  `error: summary.escalated 19 != 0` / `verify FAILED: 1 error(s)`.
- `... --output-manifest .../mut_missing_recipe.json` → **rc 1**:
  `error: recipe.uniform720_escalated_contract missing/empty for uniform720
  policy`; `error: recipe.regenerated_from missing/empty for uniform720
  policy` / `verify FAILED: 2 error(s)`.

Note: on owner `3fefeec`'s safe default design,
`DEFAULT_OUTPUT_MANIFEST = DEFAULT_OUT_DIR/prepared_movies_manifest.json`, so a
canonical verify-only run must pass `--output-manifest
analysis/video/prepared_movies_manifest.json` explicitly (as above) unless the
manifest has been copied beside the cache payloads. `--wall-seconds` defaults
to `None`; defaults are asserted in the new tests and existing owner tests.

## Handoff / Next steps

- Owner agent-1: merge/cherry-pick branch `agent-34/help-fix09` (final merge
  commit on top of `3fefeec`). The branch is now conflict-free against
  `3fefeec` and keeps owner's staging validator/defaults/docstring; it only
  adds the two remaining tool deltas + tests + this report. Correct the claim
  in `reports/tasks/fix09.md` that `--verify-only` already enforced the full
  strict contract on `3fefeec` (it did not; `mut_escalated.json` and
  `mut_missing_recipe.json` returned rc 0 on `3fefeec`, rc 1 on this branch).
- Still open outside this slice: console PS4 video decode/playback/first-frame
  verification (console-PENDING); cross-host x264 payload determinism (manifest
  bytes now reproducible with `--generated-utc 2026-12-31T23:57:58Z
  --wall-seconds 14.341` on matching-x264 hosts; payload hashes remain
  canonical contract); legacy bundle metadata drift/PKG-02 and docs/pins
  (a2 slice / owner); boot-logo policy/timing residuals documented in owner
  report.
- `prepare_movies.py --verify-only` still runs the full 85-clip decode even
  when manifest-level contract errors are already recorded (~11.8 s per
  mutant run here); it returns rc 1 correctly. Not changed to preserve
  existing verification behavior/coverage.

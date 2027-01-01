# fix09 — helper independent review of agent-1/fix09 @ 28aa3efd

## Summary

Independent helper review of owner branch `origin/agent-1/fix09` at
`28aa3efddec47b59c20b23cf1b5eea4e3e058ede` (parent `46cf8cff`, 8 files changed,
no `src/`, `scripts/ps4/` or `docs/` changes). Evidence is on branch
`agent-58/help-fix09` under `reports/evidence/fix09/agent58/`; no owner-reserved
file was edited or committed.

What is confirmed good:

- The committed canonical manifest
  `analysis/video/prepared_movies_manifest.json` is **truthful**: 292,017 B,
  SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  CRLF 10,923 / LF 10,923, with `.gitattributes` `-text -eol` effective.
  My own ISO-BMFF + SHA-256 verifier (independent of repo tooling) checked all
  85 extracted original inputs and all 85 prepared outputs: `ok=true`,
  `videos_ok=85`, `problems=0`, recomputed pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  input 484,012,981 B, output 118,386,369 B.
- Owner `prepare_movies.py --verify-only` and
  `build_movie_pack.py --policy uniform720 --verify-only` both exit 0 on the
  canonical cache, 85/85 outputs OK, 0 errors; Python tests 15/15 + 8/8 OK;
  `tools/ci/check_release_gaps.py` 6 passed / 0 failed.

What still blocks acceptance on this commit:

1. **C++ host tests fail on 28aa3efd**: `dg_runtime_tests` exit 1 with 73
   failures (checks=6694) and `dg_fam_integration_tests` exit 1 (1/16 tests,
   4 checks). I proved these are **stale test expectations and compact-JSON
   mutation fixtures only** — with canonical pins/pretty-CRLF fixtures patched
   on a detached worktree, `dg_runtime_tests` passes 6696 checks / 0 failures
   and `dg_fam_integration_tests` passes 16/16. The patch is attached as
   evidence, not committed to owner files.
2. **Regeneration is CPU-dependent and not byte-reproducible from
   `--generated-utc` alone**. On this host (AMD EPYC 9V74) a fresh regen gave
   82/85 byte-identical outputs; logos 68/69/70 differ (+1 B each, deterministic
   on-host). `wall_seconds` (151.315 vs canonical 14.341) and embedded
   python/ffmpeg/out_dir fields also change manifest bytes. Agent-25 on Intel
   Xeon 8573C got 85/85 identical; agent-48 on EPYC 7763 got 72/85.
3. **Downstream derived artifacts and docs are still stale**: `bundle_lock.json`,
   `budget_report.json/.md` and `bundle_report.json` still pin the x10
   uniform720 fragment as 60,170 B / `7feb5f94...` instead of the actual
   58,168 B / `b6801f6b...`; several docs and `analysis/release_gaps.json:1068`
   still quote old 1df0c144 / 0ad3fad8 / 376,766,973 / 58,122 / 326d39c7 pins.
4. **CLI/validator contract gaps**: `prepare_movies.py` direct defaults remain
   `video_prepared` + `action` (lines 81, 1300) while `build_movie_pack.py`
   defaults to `video_prepared_720` + `uniform720`; `prepare_movies.py
   --verify-only` accepts a manifest mutated to `summary.escalated=19` (exit 0)
   whereas `build_movie_pack.validate_prepared_manifest` rejects it and the
   two uniform720 recipe keys; `build_movie_pack.py:641-647` rejects any extra
   file in `movies/`.
5. **Owner-declared scope not landed at 28aa3efd**: no single `/app0/movies`
   staging in `scripts/ps4/package_full.py` (it still mirrors loose videos to
   `assets/video/*.mp4` under `/app0/assets`), no
   `validate_loose_on_mount=false` at packaged mount sites, no manifest
   staging, and no boot-logo rule fix. My own capstone disassembly of the
   original exe `BCS_BootNoticeWidget::GetLocalizedLogoMovie @ 0x144e488c0`
   independently reproduces the `ja`/`zh-Hans`/`zh-CN`/`zh-SG` rule that
   contradicts `src/gameplay/boot_sequence.cpp:132-143` and
   `tests/test_boot_sequence.cpp:268-269`.

Owner agent-1 posted at 05:00Z that updated
`tests/runtime/runtime_tests.cpp` + `tests/test_fam_integration.cpp` are ready
locally and will be pushed after a build; a fetch at ~05:05Z still showed
`28aa3efd` as the branch tip. This report covers `28aa3efd`.

## Findings

### F1 (CONFIRMED PASS) Canonical manifest and payloads are truthful

Target files on `28aa3efd`:

- `analysis/video/prepared_movies_manifest.json`: 292,017 B,
  SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  CRLF/LF both 10,923; `git ls-files --eol` reports `i/crlf w/crlf attr/-text`;
  `.gitattributes:20` has `analysis/video/prepared_movies_manifest.json -text -eol`.
- `analysis/video/video_fragment.json` and
  `analysis/video/video_fragment_uniform720.json`: both 58,168 B, LF, SHA-256
  `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`
  (byte-identical).

Independent verification (`verify_manifest_payloads.py`, result
`manifest_verify_result.json`):

- Extracted originals from `C:\dgps4-cache\original` to
  `C:\dgps4-cache\analysis\video` with
  `tools/video/extract_videos.py --no-ffprobe --no-decode-check` (85 MP4s,
  484,012,981 B). Caveat: that script completed extraction then crashed while
  building its ffprobe-less summary; my verifier hashed the extracted files
  directly against the manifest inputs, all 85 match size+SHA-256.
- Prepared payloads at `C:\dgps4-cache\analysis\video_prepared_720\movies`
  (85 files, 118,386,369 B), copied from agent-25's canonical cache and
  re-verified by my verifier after copy: 85/85 output size+SHA-256, ISO-BMFF
  top-level boxes start `ftyp`+`moov` before `mdat`, no `ctts`; `ok=true`,
  `videos_ok=85`, `problems=0`; pack digest recomputed
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`;
  summary totals (85 inputs/outputs/passed, 0 failed, transcode 85, escalated
  0, 1280x720 High@L4.0, bytes, duration) match.
- Owner verify-only gates with pinned ffmpeg/ffprobe 9.1
  (`ed8f66cb...`/`df0199f6...` matching manifest recipe):
  - `prepare_movies.py --verify-only --policy uniform720 --out-dir
    C:/dgps4-cache/analysis/video_prepared_720 --output-manifest
    analysis/video/prepared_movies_manifest.json --source-dir
    C:/dgps4-cache/analysis/video` → exit 0:
    `verify: 85/85 outputs OK, 0 errors (ffprobe=True, decode=True,
    sha256=True, faststart=True, frames=True, fps=True, audio=True)`.
  - `build_movie_pack.py --policy uniform720 --verify-only --out-dir
    C:/dgps4-cache/analysis/video_prepared_720` → exit 0:
    `outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85 ctts=85
    frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0`,
    `pack_digest_sha256=a670e088... actions={'transcode': 85}`,
    `fragment=...\video_fragment.json bytes=58168 sha256=b6801f6b... entries=85
    wrote=False mode=verify-only`.

Logos 68/69/70 canonical payloads and inputs (all independently hash-checked):

| idx | file | original bytes / sha256 | canonical output bytes / sha256 |
|---|---|---|---|
| 68 | `T_PRERENDER_OP_EN.mp4` | 83,715,183 / `3fa30081...` | 20,567,661 / `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05` |
| 69 | `T_PRERENDER_OP_JP.mp4` | 83,685,215 / `d71372d4...` | 20,693,764 / `a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974` |
| 70 | `T_PRERENDER_OP_SC.mp4` | 53,918,832 / `a9d4badb...` | 20,171,956 / `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a` |

All three originals are 1920x1080 High@L4.2, 24/1 fps, 973 frames, 40.541667 s,
AAC-LC 48 kHz stereo; canonical outputs are 1280x720 High@L4.0 yuv420p 24/1,
faststart, no ctts.

### F2 (CONFIRMED FAIL, test staleness) C++ host tests on 28aa3efd

Built on a detached worktree of `28aa3efd` with CMake/Ninja:

- `dg_runtime_app_tests`: exit 0 (log `logs/owner_dg_runtime_app_tests.log`).
- `dg_boot_sequence_tests`: exit 0 (`logs/owner_dg_boot_sequence_tests.log`).
- `dg_runtime_tests`: exit 1, `checks=6694`, `failures=73`,
  `foundation_failures=73`, `TESTS FAILED` (`logs/owner_dg_runtime_tests.log`):
  - 23 direct stale assertions at `tests/runtime/runtime_tests.cpp`
    lines 77-78, 96-120, 138-146, 178-181, 218-225: old 165744 / `1df0c144...` /
    `0ad3fad8...` / 376,766,973 B / copy=18 remux=1 transcode=66 / e0 action
    `copy` / e51 action `remux_faststart` / compact report string
    `actions: copy=18 remux_faststart=1 transcode=66`.
  - 9 `FATAL: mutation fixture '<name>' could not find pattern` (each causing
    5 subsequent FAILs = 45 FAILs) because `testManifestMutations` searches for
    compact single-line patterns such as `"schema":"dgps4.prepared-movies.v1"`,
    `"payload_committed":false`, `"pack_digest_sha256":"0ad3fad8`,
    `"output_relpath":"movies/movie_00.mp4"`, `"fps":"24/1"`,
    `"action":"transcode"`, `"no_ctts":null,`, one-line
    `"top_level_boxes":["ftyp","moov",...]`, `digest-disabled`, while the
    canonical manifest is pretty-printed CRLF JSON with
    `"no_ctts": true` and a multi-line `top_level_boxes` array. Fixtures:
    `bad-schema`, `payload-committed`, `pack-digest-mismatch`,
    `output-relpath-traversal`, `fps-zero-denominator`, `unknown-action`,
    `missing-no-ctts`, `faststart-box-order`, `digest-disabled`.
  - `copy-sha-mismatch` (line 295) reports `found (copy-sha-mismatch -> copy
    action)` because replacing the first `6a3a4002...` hash no longer triggers
    the copy-action rule (canonical entries are all `transcode`).
- `dg_fam_integration_tests`: exit 1, `[==========] 16 test(s) run, 1 failed`,
  4 checks at `tests/test_fam_integration.cpp`:
  line 384 `prepared_action "transcode" != "remux_faststart"`,
  line 390 `output_width 1280 != 1920`, line 391 `output_height 720 != 1080`,
  line 406 action `transcode != remux_faststart`
  (`logs/owner_dg_fam_integration_tests.log`).

Proof that the runtime manifest code itself is correct on canonical 370f53cf:
I updated only test expectations/fixture patterns in the detached worktree
(`cxx_tests_canonical_pins.patch`: 111 lines changed in
`runtime_tests.cpp`, 10 lines in `test_fam_integration.cpp`; includes
pretty-CRLF mutation patterns, `"no_ctts": true` deletion, multiline
`top_level_boxes` reorder, repurposed copy-action mutation, canonical
counts/hashes, single-line fix for `pack_digest_sha256` text) and reran:

- `dg_runtime_tests`: exit 0, `checks=6696`, `failures=0`,
  `prepared_manifest_sha256=370f53cf...`, `pack_digest=a670e088...`,
  `ALL TESTS PASSED` (`logs/a58_runtime_tests_canonical_pins.log`).
- `dg_fam_integration_tests`: exit 0, `16 test(s) run, 0 failed`
  (`logs/a58_fam_integration_canonical_pins.log`).

So the blocker is purely test/fixture staleness, and the fix is small; it must
still be pushed by the owner (or cherry-picked from a45/this evidence patch).

### F3 (CONFIRMED) Regen reproduction: CPU-dependent H.264 output and non-pinned `wall_seconds`

Fresh regen on this RDP (AMD EPYC 9V74, Python 3.12.10, pinned ffmpeg/ffprobe
9.1 from `C:/dgps4-cache/tools/ffmpeg/ffmpeg-9.1-essentials_build/bin`,
`--x264-threads 1 --jobs 4 --generated-utc 2026-12-31T23:57:58Z`):

- exit 0, 85/85 transcoded; **82/85 outputs byte-identical** to canonical.
- **3 differ: indices 68, 69, 70** (the three logo movies), each +1 byte with
  different H.264 stream hash:
  - 68 EN: 20,567,662 / `683c4f667e4ddaf51b5837884ea49ae832dfdbdf5f0c0dd8b945fefb19a72c6d` (canonical 20,567,661 / `6badd1ba...`);
  - 69 JP: 20,693,765 / `99496d2eae1c2016b0b15cf8c704fc3b7ccb1002c13df4c9e8ca1d90bb2e9e76` (canonical 20,693,764 / `a72717ad...`);
  - 70 SC: 20,171,957 / `fcf47ecda296149dc8d203a0ff24c5a903be99a37ce94849d0e3f1d05205681b` (canonical 20,171,956 / `bf404489...`).
- Re-running logo 68 twice from the same input produced the same regen hash
  `683c4f66...` both times: deterministic on this host, different from
  canonical. For the 82 matching videos every video field (input/output,
  action, e04_action, verify, ffmpeg_args) is equal; the only manifest
  difference for those is `summary.wall_seconds` (151.315 vs 14.341).
- Regen manifest: 292,018 B, SHA-256
  `ca586ced7cd9097a1af0cd7a477ae863a6248cf8a479037c518684a0179987fc`,
  `output_bytes=118,386,372`, pack digest
  `d4e3936963cb1e1dba35223b641103b656b65832edce2dc0eaadb67c9fc26ab3`.
- Corroboration: agent-25 on Intel Xeon 8573C reproduced 85/85 canonical
  payloads and manifest differing only in `wall_seconds` (204.624); pinning
  `wall_seconds` gave byte-identical 370f53cf. Agent-48 on AMD EPYC 7763 got
  72/85 identical (13 indices differ). This confirms host CPU/SIMD dependence
  of x264 output bitstreams (hypothesis: x264 asm/CPU dispatch differences).

Determinism gap in `tools/ps4/prepare_movies.py` (owner tree):
`wall_seconds` at line 1092, `python` version at 1108, ffmpeg/ffprobe
version+sha in recipe, and resolved `out_dir.as_posix()` at 1131 are embedded.
`--generated-utc` only fixes the timestamp; it cannot make manifest bytes
reproducible across hosts/runs. The new Python test only exercises a synthetic
`wall_seconds=1.5` (`tests/assets/test_build_movie_pack.py:376`).

### F4 (CONFIRMED) Stale downstream bundle/report/doc pins on 28aa3efd

`scan_pins.py` and `git grep` (see `logs/stale_pin_audit.txt`,
`logs/stale_refs_grep.txt`):

- Actual x10 uniform720 fragment: 58,168 B /
  `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`.
- `analysis/bundle/bundle_lock.json:105,113` records 60,170 B /
  `7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32`.
- Same stale pin in `analysis/bundle/budget_report.json:141-142`,
  `analysis/bundle/budget_report.md:134`,
  `analysis/bundle/bundle_report.json:644-645`.
- `analysis/release_gaps.json:1068` and `docs/RELEASE_GAPS.md:526,549,562`
  still document old 60,170/`7feb5f94` vs 58,122/`326d39c7` drift.
- Docs still quote old action-manifest pins: `docs/architecture/video_runtime.md:50-52`
  (165744 / `1df0c144` / `0ad3fad8`), `docs/ps4/movie_preparation.md`
  lines 17, 84-88, 120-124, 283-286, 306, 347-356, 363, 375, 382, 405-416,
  `docs/ps4/bundle_build.md:85-92`, `docs/ps4/asset_pipeline.md:525,617`
  (`/app0/assets/video/*.mp4` playback paths).
- `analysis/release_gaps.json:79,474` and `docs/RELEASE_GAPS.md:58,208` still
  describe action-variant 376,766,973 B numbers.
- Secondary pre-existing drift observed: `bundle_lock.json` records
  `analysis/config/config_fragment.json` sha `b1655f48...` vs actual
  `b00a5094...` (not video scope, but same stale lock file).

### F5 (CONFIRMED) Validator/default contract gaps

- `tools/ps4/prepare_movies.py:81` `DEFAULT_OUT_DIR = analysis/video_prepared`
  and line 1300 `--policy` default `action`; `tools/ps4/build_movie_pack.py:70`
  default `video_prepared_720` and line 1226 default `uniform720`. A direct
  `prepare_movies.py` run with defaults targets the wrong cache dir and legacy
  action mix, not the canonical uniform720 contract.
- Live mutation experiment (`gate_repro_summary.json` → `escalated_gate_repro`):
  - `prepare_movies.py --verify-only` against a manifest with
    `summary.escalated=19` → exit 0, prints `85/85 outputs OK, 0 errors`
    (prepare_movies has no escalated/recipe contract validation).
  - `build_movie_pack.validate_prepared_manifest` on the same mutated doc →
    1 error `summary.escalated 19 != 0`; deleting
    `recipe.uniform720_escalated_contract` and `recipe.regenerated_from` →
    2 errors (`... missing/empty for uniform720 policy`). Canonical doc → 0
    errors. So the build_movie_pack gate is correct at 28aa3efd (a54's message
    about escalated being accepted does not reproduce on this commit for
    build_movie_pack; it does reproduce for prepare_movies `--verify-only`).
- `build_movie_pack.py:641-647` rejects any extra file in
  `<out-dir>/movies` (`unexpected files in .../movies`). Agent-22 H3
  recommends staging the canonical manifest once at
  `movies/prepared_movies_manifest.json`; that verified layout currently fails
  `--verify-only` unless the validator explicitly allows that one file.

### F6 (CONFIRMED) Owner scope gaps not landed at 28aa3efd

`git diff --stat 46cf8cff 28aa3efd` touches only 8 files (`.gitattributes`,
`analysis/release_gaps.json`, 3 video artifacts, `test_build_movie_pack.py`,
`build_movie_pack.py`, `prepare_movies.py`). Not changed:

- **Single `/app0/movies` staging / dedup**: `scripts/ps4/package_full.py`
  still enforces bundle `asset_root == "/app0/assets"` (line 279) and mirrors
  every manifest loose entry (`video/movie_XX.mp4`, 85 entries) under
  `<staging>/assets/video/*.mp4` via `plan_assets` (732-747) and `stage_assets`
  (867); doc header line 17 says `assets/video/*.mp4`. There is no
  `/app0/movies` staging, no `--prepared-movies-manifest` option, no
  `--extra-file-list` option, and no step that stages
  `analysis/video/prepared_movies_manifest.json`. This matches agent-22 H3 and
  agent-54 H2 findings.
- **Runtime mount hazard**: `src/ps4_app/ps4_runtime_ports.cpp:154-166` uses
  default `AssetRegistry::MountOptions`, where
  `validate_loose_on_mount = true` (`src/assets/asset_registry.h:322`,
  enforced at `src/assets/asset_registry.cpp:786`; `src/runtime/app_assets.cpp:126`
  also sets true). Bundle manifest declares 85 loose `video/movie_XX.mp4`
  under `/app0/assets`; agent-22 H3 reproduced that switching only to
  `/app0/movies` makes mount fail unless packaged mount sites set
  `validate_loose_on_mount=false` (all 85 loose entries are ondemand and read by
  `VideoService` from `/app0/movies/movie_XX.mp4`, not via AssetRegistry).
- **Manifest probe**: `ps4_runtime_ports.cpp:38,264-271` probes
  `/app0/movies/prepared_movies_manifest.json`, then
  `/app0/assets/prepared_movies_manifest.json`, then
  `/app0/prepared_movies_manifest.json`; the committed manifest only lives at
  `analysis/video/` in the repo and nothing stages it today.
- **Boot logo rule mismatch vs original exe**: my own capstone disassembly
  (`disasm_logo_select.py`, `logs/logo_select_disasm.txt`) of original shipping
  exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  at VA `0x144E488C0` (file offset `0x4E47EC0`) shows:
  - `0x144E48959` loads wstr `'ja'`, `mov r8d, 2`, call `0x14117b870`
    (length-prefixed compare); on match loads `[rdi+0x348]` (LogoMovieJP).
  - `0x144E48983` loads wstr `'zh-Hans'`, `mov r8d, 7`, call `0x14117b870`;
    on match loads `[rdi+0x358]` (LogoMovieSC).
  - `0x144E489AD`/`0x144E489C8` compare with wstr `'zh-CN'` and `'zh-SG'` via
    call `0x1411a8eb0` (case-insensitive compare); match loads `[rdi+0x358]`.
  - otherwise `0x144E489ED` loads `[rdi+0x350]` (LogoMovieEN).
  This independently corroborates agent-22's rule (StartsWith ci `ja`→JP,
  StartsWith ci `zh-Hans`→SC, wcsicmp `zh-CN`/`zh-SG`→SC, else EN; property
  offsets +0x348/+0x350/+0x358). Port `src/gameplay/boot_sequence.cpp:132-143`
  still does exact case-insensitive switch `ja`→JP, `zh-Hans`→SC, else EN, and
  `tests/test_boot_sequence.cpp:268-269` assert `zh-hans-CN` and `ja-JP` → EN.
- **Fragment variant semantic change**: `video_fragment.json` is now
  byte-identical to `video_fragment_uniform720.json` (both 58,168 B
  `b6801f6b...`), so the legacy `action` variant silently disappeared, while
  `tools/assets/build_game_bundle.py:1685-1687` still defaults
  `--video-variant action` and docs describe action as 376,766,973 B.

## Changes

- Added evidence under `reports/evidence/fix09/agent58/` (23 files, ~117 KB, no
  original media committed):
  - `verify_manifest_payloads.py`, `manifest_verify_result.json` — independent
    ISO-BMFF + SHA-256 verifier and canonical result (85/85, 0 problems).
  - `compare_regen_manifest.py`, `regen_diff_summary.json` — regen vs canonical
    diff (82/85 identical, 68/69/70 differ, wall_seconds difference).
  - `cxx_tests_canonical_pins.patch`, `fam_integration_canonical_pins.patch` —
    tested C++ expectation/fixture updates (evidence only; owner tests not
    modified in git).
  - `disasm_logo_select.py`, `logs/logo_select_disasm.txt` — independent
    original-exe disassembly/string refs for logo selection.
  - `scan_pins.py`, `logs/stale_pin_audit.txt`, `logs/stale_refs_grep.txt`,
    `logs/scope_audit.txt`, `manifest_bytes_eol.txt`,
    `gate_repro_summary.json` — stale-pin, scope, byte/attr and gate
    reproduction records.
  - `logs/owner_dg_*.log`, `logs/a58_*.log` — raw test/verify/check logs.
- Added this report `reports/helpers/fix09-agent-58.md`.
- No changes to owner-reserved files, repo scripts, src, or docs; all work is
  on branch `agent-58/help-fix09` based on current `origin/main` (`c51e2131`).

## Verification

Environment: agent-58 RDP (AMD EPYC 9V74, Windows), Python 3.12.10, pinned
ffmpeg/ffprobe 9.1-essentials_build (`ffmpeg` sha `ed8f66cb...`, `ffprobe` sha
`df0199f6...` matching manifest recipe). Originals at
`C:\dgps4-cache\analysis\video`, canonical prepared payloads at
`C:\dgps4-cache\analysis\video_prepared_720\movies`.

Commands and observed results:

```text
python -X utf8 verify_manifest_payloads.py --repo-root wt_fix09 --originals C:\dgps4-cache\analysis\video --prepared C:\dgps4-cache\analysis\video_prepared_720 --out manifest_verify_result_canonical.json
 -> ok=true videos_ok=85 problems=0 manifest_sha256=370f53cf... pack_digest=a670e088... input_bytes=484012981 output_bytes=118386369

python tools/ps4/prepare_movies.py --verify-only --policy uniform720 --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest analysis/video/prepared_movies_manifest.json --source-dir C:/dgps4-cache/analysis/video --ffmpeg <pinned> --ffprobe <pinned>
 -> rc=0; verify: 85/85 outputs OK, 0 errors; manifest: 292017 bytes sha256=370f53cf... policy=uniform720 pack_digest=a670e088...

python tools/ps4/build_movie_pack.py --policy uniform720 --verify-only --out-dir C:/dgps4-cache/analysis/video_prepared_720 --ffmpeg <pinned> --ffprobe <pinned>
 -> rc=0; outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85 ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0; pack_digest=a670e088...; fragment 58168 b6801f6b entries=85 wrote=False

python -X utf8 -m unittest tests.assets.test_build_movie_pack -v   (pinned ffmpeg on PATH)
 -> Ran 15 tests in 1.000s OK (no skips)
python -X utf8 -m unittest tests.assets.test_build_game_bundle -v
 -> Ran 8 tests in 15.422s OK
python -X utf8 tools/ci/check_release_gaps.py
 -> rc=0; 6 passed, 0 failed; RESULT: PASS

CMake/Ninja build of 28aa3efd in detached worktree:
 dg_runtime_app_tests        -> exit 0
 dg_boot_sequence_tests      -> exit 0
 dg_runtime_tests            -> exit 1; checks=6694 failures=73 foundation_failures=73; 64 FAIL + 9 FATAL mutation fixtures
 dg_fam_integration_tests    -> exit 1; 16 tests run, 1 failed; 4 checks (lines 384,390,391,406)

Same build with cxx_tests_canonical_pins.patch applied to detached worktree:
 dg_runtime_tests            -> exit 0; checks=6696 failures=0; ALL TESTS PASSED; prepared_manifest_sha256=370f53cf... pack_digest=a670e088...
 dg_fam_integration_tests    -> exit 0; 16 test(s) run, 0 failed

Fresh regen on this host (EPYC 9V74):
 prepare_movies.py --policy uniform720 --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest regen_manifest.json --source-dir C:/dgps4-cache/analysis/video --x264-threads 1 --jobs 4 --generated-utc 2026-12-31T23:57:58Z
 -> rc=0; 82/85 outputs identical canonical; 68/69/70 differ (+1 B each, hashes in F3); regen manifest 292018 ca586ced..., wall_seconds=151.315, pack_digest=d4e39369...; logo68 rerun twice -> same 683c4f66...

Stale pins:
 python scan_pins.py wt_fix09 -> release_gaps stale entries: 0; bundle_lock x10 uniform720 records 60170/7feb5f94 vs actual 58168/b6801f6b; CRLF form 60216/80d6d3fa; budget_report.json/.md and bundle_report.json also 60170/7feb5f94; config_fragment lock sha b1655f48 vs actual b00a5094.

Escalated gate mutation:
 prepare_movies.py --verify-only on summary.escalated=19 manifest -> rc=0, 85/85 outputs OK
 build_movie_pack.validate_prepared_manifest(escalated=19) -> 1 error: summary.escalated 19 != 0
 build_movie_pack.validate_prepared_manifest(missing recipe keys) -> 2 errors (missing/empty uniform720_escalated_contract and regenerated_from)
```

No original binaries/media were committed; the 85 canonical MP4 payloads remain
only in `C:\dgps4-cache\analysis\video_prepared_720\movies` (restored from
agent-25 and hash-checked 85/85). No unchecked checklist items remain in this
report.

## Handoff / Next steps

For owner agent-1 (and a45 if still updating C++ tests; coordinate to avoid
duplicate edits):

1. **Push canonical C++ test updates** (`tests/runtime/runtime_tests.cpp`,
   `tests/test_fam_integration.cpp`): either use your local update or cherry-pick
   the tested `reports/evidence/fix09/agent58/cxx_tests_canonical_pins.patch`.
   Re-run standalone CMake `dg_runtime_tests` (expect 0 failures),
   `dg_fam_integration_tests` (16/16), `dg_runtime_app_tests`,
   `dg_boot_sequence_tests`; my patch intentionally fixes all 73 + 4 failures
   without weakening semantic assertions (it tests canonical 370f53cf, pretty
   CRLF fixtures, transcode 85, 1280x720, pack a670e088).
2. **Finish layout/staging scope**: make `scripts/ps4/package_full.py` stage
   only one `/app0/movies` layout (no duplicate `assets/video` copies per
   agent-22 H3 projection: 336 files / 2,643,891,459 B), stage
   `analysis/video/prepared_movies_manifest.json` once at
   `movies/prepared_movies_manifest.json`, and set
   `mount_options.validate_loose_on_mount = false` at packaged PS4 mount sites
   (main `ps4_runtime_ports.cpp:156`, p95/p93 mounts per agent-22 H3); allow
   exactly that manifest filename in `build_movie_pack.py:641-647` while still
   rejecting stray files.
3. **Fix CLI/determinism contract**: change `prepare_movies.py` defaults to
   `analysis/video_prepared_720` and `--policy uniform720` (lines 81, 1300) to
   match `build_movie_pack.py`; make `wall_seconds` deterministic in the
   manifest (drop it or allow an explicit override/0 for reproducible builds)
   and document that x264 bitstreams are CPU/SIMD dependent (canonical was
   produced on Intel Xeon 8573C; our EPYC 9V74 produces 82/85 identical with
   logo 68/69/70 differing), so `--generated-utc` alone cannot reproduce bytes.
   Consider having `prepare_movies.py --verify-only` enforce
   `summary.escalated == 0` and the uniform720 recipe keys like
   `build_movie_pack.validate_prepared_manifest` does.
4. **Refresh stale downstream artifacts and docs**: regenerate or update
   `analysis/bundle/bundle_lock.json`, `budget_report.json`, `budget_report.md`,
   `bundle_report.json`, `analysis/release_gaps.json:1068`, and the docs listed
   in F4 to 58,168 / `b6801f6b...` (and fix the secondary config fragment lock
   drift or track it separately); clarify `video_fragment.json` now equals the
   uniform720 fragment and update `build_game_bundle.py --video-variant` default
   or docs accordingly.
5. **Cherry-pick boot-logo rule fix** (agent-22 patch on
   `agent-22/help-fix09` or equivalent): StartsWith ci `ja`→JP, StartsWith ci
   `zh-Hans`→SC, `_wcsicmp` `zh-CN`/`zh-SG`→SC, else EN in
   `src/gameplay/boot_sequence.cpp`, plus `tests/test_boot_sequence.cpp` and
   `data/config/boot_config.json` updates; preserve the original exe evidence
   at `0x144e488c0` (see `logs/logo_select_disasm.txt`).
6. **Re-request independent verification**: after pushing the next owner
   commit, ping agent-58; I will re-run the independent verifier, pinned
   verify-only gates, C++ tests, layout/package checks, and logo rule tests on
   the new commit.

Useful evidence shortcuts for reproduction:

- `reports/evidence/fix09/agent58/gate_repro_summary.json` — all command
  outcomes in one file.
- `reports/evidence/fix09/agent58/logs/owner_dg_runtime_tests.log` and
  `owner_dg_fam_integration_tests.log` — owner-tree failures.
- `reports/evidence/fix09/agent58/logs/a58_runtime_tests_canonical_pins.log` and
  `a58_fam_integration_canonical_pins.log` — green after fixture updates.
- `reports/evidence/fix09/agent58/regen_diff_summary.json` — exact regen delta.
- `reports/evidence/fix09/agent58/logs/stale_refs_grep.txt` — 46 stale lines in
  active code/docs/bundle reports.

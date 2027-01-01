# fix09 — Boot logo EN/JP/SC parity + canonical manifest evidence (helper agent-45, H1)

## Summary

Helper work for owner agent-1 on `fix09` (H1 scope agreed in `#fix09`:
independent original boot-logo EN/JP/SC verification, canonical `uniform720`
manifest/payload/timing comparison, and boot-slice logo timing evidence).
Agent-22 takes H3 backport notes, agent-54 takes H2 pins/tests/docs audit.
No production files reserved by the owner were edited.

All confirmed results below were produced on `agent-45/help-fix09` (base
`origin/main` `b4908bf5`) by a deterministic stdlib-only verifier
(`reports/evidence/fix09/agent45/logo_parity_verify.py`, 54,596 B, sha256
`59301139cace1ba466a92ff0b821cf941c869855f9eb7d73ad8dc6d1d90ec943`), whose
full result is `reports/evidence/fix09/agent45/logo_parity_result.json`
(54,115 B, sha256 `49318a2e0fd5ed9c4d335d20079c933f8dd0b9195bb01f532514826ece55b0d1`).
No original media is copied or committed; pak slices are read into memory only.

Key conclusions:

1. The three original logos in `C:\dgps4-cache\original` are confirmed
   1920x1080 H.264 High@L4.2, 24/1 fps, 973 frames, edited duration 40.541667 s,
   AAC-LC 48 kHz stereo 1902 frames, faststart; `data/config/boot_config.json`
   matches all three originals exactly (hashes, bytes, paths, specs, duration).
2. Canonical manifest `370f53cf...` (292,017 B, `uniform720`, 85/85 transcode,
   recomputed `pack_digest` `a670e088...`) is truthful: logos 68/69/70 are
   1280x720 High@L4.0 transcodes that preserve fps/frame count/duration/audio
   metadata and the actual p93 extract payloads match 85/85 in both `movies/`
   and `assets/video/`.
3. Stale in-tree manifest `1df0c144...` (165,744 B) falsely claims the logos
   are byte-identical `copy` of the 1080p originals while the shipped payloads
   are the 720p transcodes (19 differing entries vs canonical).
4. Duplicate layout is measured in the canonical extract: `movies/` 85 files +
   `assets/video/` 85 identical files + 3 byte-identical `370f53cf` manifests
   (`movies/`, `assets/`, `analysis/video/`).
5. Boot-slice confirms logo selection and duration metadata (EN played, finish
   elapsed 40.550000 s = +0.5 tick @60 Hz over 40.541667 s) but verifies
   metadata only (`payload_present=false`); it never reads the prepared
   manifest or MP4 bytes.
6. **Critical for the fix:** main `tools/ps4/prepare_movies.py` cannot
   currently regenerate the canonical `370f53cf` format and computes
   `summary.escalated=19` for `uniform720`, which
   `src/runtime/video_manifest.cpp:1352` rejects (must be 0). Details in
   Findings §7.

## Findings

### 1. Original boot logos (verified from original pak slices)

Original inputs: pak 592,471,391 B sha256
`5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`,
ucas 390,163,568 B `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b`,
utoc 849,459 B `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0`.
`analysis/video/video_inventory.json` sha256
`a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`;
`data/config/boot_config.json` sha256
`79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2`.

| Variant | Relative path | Bytes | sha256 (pak slice = inventory) | Video | Duration (edited) | Audio |
|---|---|---:|---|---|---|---|
| EN | `Logo/T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 1920x1080 High@L4.2 24/1 973f | 40.541667 s | AAC-LC 48000 Hz stereo 1902f |
| JP | `Logo/T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | 1920x1080 High@L4.2 24/1 973f | 40.541667 s | AAC-LC 48000 Hz stereo 1902f |
| SC | `Logo/T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | 1920x1080 High@L4.2 24/1 973f | 40.541667 s | AAC-LC 48000 Hz stereo 1902f |

Independent ISO-BMFF parse details (no ffprobe on this RDP):

- Top-level boxes `ftyp, moov, uuid, free, mdat` (faststart, `moov` before
  `mdat`); `avc1` with `avcC` profile_idc 100 (High), level_idc 42 (4.2);
  `stts` 973 samples at delta 1000, `mdhd` timescale 24000 -> 40.541667 s;
  no `ctts`; `mp4a` `esds` audio object type 2 (AAC-LC), 48000 Hz, 2 channels,
  1902 AAC frames.
- Edit lists: both tracks have one `elst` entry with segment_duration
  3,648,750 at `mvhd` timescale 90000 = 40.541667 s. Raw `mvhd` duration and
  audio `mdhd` duration are 40.576 s (1902 AAC frames); the edited/presented
  duration reported by ffprobe and used everywhere is 40.541667 s. This is a
  real 0.034333 s container/audio tail trim, not a mismatch.
- `boot_config.json` cross-check 3/3: `logo_movies` URIs, `logo_media.movies.*`
  sha256/bytes/relative_path/video string/audio string, `movie_duration_seconds`
  and `timing_seconds.logo_fallback_duration_seconds` all match.

### 2. Canonical manifest `370f53cf` (292,017 B)

Source copy used for verification: `origin/agent-12/help-p93:
reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`
(sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`).
Schema/policy: `dgps4.prepared-movies.v1`, `uniform720`, 85 inputs / 85 outputs
all `transcode`, `passed=85`, `failed=0`, `escalated=0`, input 484,012,981 B,
output 118,386,369 B, all 1280x720 High@L4.0; all 8 check counters 85.
`pack_digest_sha256` independently recomputed from the per-video lines =
`a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (matches).

Logo records (canonical manifest + parsed actual payloads from the p93
extract, see §4):

| Var | Index | Output path | Bytes | sha256 | Output specs |
|---|---:|---|---:|---|---|
| EN | 68 | `/app0/movies/movie_68.mp4` | 20,567,661 | `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05` | 1280x720 High@L4.0 24/1 973f 40.541667 s AAC-LC 48k stereo 1902f, faststart, no ctts |
| JP | 69 | `/app0/movies/movie_69.mp4` | 20,693,764 | `a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974` | same |
| SC | 70 | `/app0/movies/movie_70.mp4` | 20,171,956 | `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a` | same |

Input metadata in the manifest matches the original pak slices exactly
(sha256, bytes, 1920x1080, High@L4.2, 24/1, 973f, 40.541667 s, yuv420p,
faststart, AAC-LC 48k stereo 40.541667 s). The visual difference vs original
is a deliberate policy downscale 1920x1080 -> 1280x720 / High@L4.2 ->
High@L4.0 with identical frame count/fps/duration; `e04_action` remains
`copy` for the logos while `action` is `transcode` with
`plan_notes: ["uniform720 policy: transcode all movies with section 5.1
recipe"]`, so the manifest is internally truthful.

Timing preservation checks (manifest and parsed payloads): fps 24/1, 973
frames, duration 40.541667 s, audio duration 40.541667 s, AAC-LC, 48000 Hz,
2 channels, 1902 AAC frames, faststart, verify.decoder checks all true.
Audio content-level comparison (PCM correlation) is not rerun here because
ffmpeg/ffprobe are not installed on this RDP; cross-reference: par09 helper
agent-13 measured OP 68/69/70 stereo-flat correlation 0.99514 / SNR 20.1335 dB
lag 0 (mono 0.997539 / 23.0836 dB) for the shipped canonical payloads.

### 3. Stale in-tree manifest `1df0c144` (165,744 B)

In-tree `analysis/video/prepared_movies_manifest.json` = 165,744 B, compact
JSON + LF, sha256
`1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`.
It lists the logos (68/69/70) as `action: copy` with output bytes/sha equal to
the 1080p originals (`3fa30081...`, `d71372d4...`, `a9d4badb...`), while the
shipped payloads are the 720p transcodes (`6badd1ba...`, `a72717ad...`,
`bf404489...`). Both facts cannot be true; the stale manifest is false for
those entries. Full diff vs canonical: 19 entries differ on action/output
(sha/bytes/resolution/profile/level), indices
`[0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84]`
(stale actions copy/remux vs canonical all-transcode; output bytes
376,766,973 vs 118,386,369).

### 4. Duplicate layout measured in the canonical p93 extract

Verified directly on the canonical runtime root extracted at
`C:\dgps4-a45\work\agent16_work_515\extract\uroot` (identical results in
`agent16_work_961`; its `analysis/video/video_inventory.json` sha256
`a706f8b9...`, `data/config/boot_config.json` sha256 `79292385...` match
main):

- `movies/`: 85 `movie_XX.mp4` + `prepared_movies_manifest.json`; all 85
  movie hashes/bytes match canonical manifest 85/85; manifest 292,017 B
  `370f53cf...`.
- `assets/video/`: 85 `movie_XX.mp4`; all 85 match canonical manifest 85/85
  and are byte-identical to `movies/movie_XX.mp4` (duplicate payload set,
  118,386,369 B duplicated).
- 3 identical 292,017 B `370f53cf...` manifests at
  `movies/prepared_movies_manifest.json`,
  `assets/prepared_movies_manifest.json`,
  `analysis/video/prepared_movies_manifest.json`.
- Runtime probes `/app0/movies/prepared_movies_manifest.json` first
  (`src/ps4_app/ps4_runtime_ports.cpp`), and the manifest
  `output_relpath` is `movies/movie_XX.mp4` / `app0_path`
  `/app0/movies/movie_XX.mp4`, so `movies/` is the canonical single layout;
  the `assets/video/` copies and two extra manifests are redundant.

### 5. Boot-slice logo selection/timing (host)

Command:
`work\p95_a45\hostbuild\bin\dg_boot_slice_cli.exe --repo-root C:\dgps4-a45\repo
--output-dir C:\dgps4-a45\work\fix09\boot_main --fresh --max-ticks 12000
--verify-golden C:\dgps4-a45\repo\tests\bootslice\golden\boot_slice_golden.txt`
(exit 0; prebuilt host binary from the p95 tree, run against main repo data).

Result: `ok=true`, `reached_title=true`, final phase `title`, ticks 2482,
simulated 41.366667 s (60 Hz), trace lines 35, trace hash
`f476557f2ade1144`, assets 12/12, logo variant EN, URI
`Movie/Logo/T_PRERENDER_OP_EN.mp4`, `logo.played=true`,
`logo.finished=true`, `logo.duration_seconds=40.541667`, golden verified 319
keys; `summary.json` sha256
`f76a703dc051b4da7e16ed74e0c0fd0c3febdb679970c159d2a2314f497d4f6d`.

Trace rows (format `<seq>|<tick>|<event>|<phase>|<detail>`):

```
14|48|enter|boot_logo
15|48|play_media|boot_logo|uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 variant=EN
16|2481|logo_finished|boot_logo|elapsed=40.550000
```

`ConvertedBootMediaPlayer::update(dt)` (`src/bootslice/boot_slice.cpp:1341-1356`)
adds fixed 1/60 s and finishes on the first tick where `elapsed + 1e-9 >=
duration`; `ceil(40.541667*60)=2433` ticks after play tick 48 = tick 2481,
so elapsed is 40.55 s, +0.008333 s (+0.5 tick) over the exact duration. This
is fixed-step quantization, not a metadata error. Important limitation: the
boot-slice player reads only `video_inventory.json` + `boot_config.json`,
sets `payload_present=false` (`boot_slice.cpp:1241`, comment lines 12-13) and
never reads the prepared manifest or MP4 bytes, so it cannot prove manifest
truthfulness or real logo video/audio playback.

### 6. Bundle budget consequence of keeping 1080p original logos

Uniform720 bundle total is 2,543,275,823 B against a 2,684,354,560 B (2.5 GiB)
budget -> 141,078,737 B headroom. Staging byte-identical 1080p originals for
the 3 logos (221,319,230 B) instead of the 720p transcodes (61,433,381 B)
adds 159,885,849 B -> total 2,703,161,672 B, 18,807,112 B over budget.
Dropping the duplicate 85 loose `assets/video` payloads (118,386,369 B, which
single `/app0/movies` layout does) leaves 99,579,257 B headroom even with the
1080p logos. This is optional for `fix09` because canonical `370f53cf` is
uniform720; it only matters if the owner decides to keep original-resolution
logo copies for visual parity (logo content then still differs from the
original by 720p downscale under uniform720 policy).

### 7. Critical integration facts for main `tools/ps4/prepare_movies.py`

Confirmed against current `origin/main` (07256d79, file same as branch base):

- `build_manifest()` writes `json.dumps(manifest, separators=(",", ":")) + "\n"`
  with `newline="\n"` (compact LF, line 1405-1406). Canonical `370f53cf` is
  292,017 B pretty-printed `indent=2` with **CRLF** (10,923 CRLF pairs, no
  lone LF). A main-format write will never equal `370f53cf`.
- For `uniform720`, main's `escalated` formula counts entries where
  `action != e04_action` unless e04 is transcode -> `action` is transcode. The
  canonical records have 66 `e04_action=transcode_1080p_h264_l42`, 18 `copy`,
  1 `remux_faststart`, all `action=transcode`, so main computes
  `summary.escalated=19`. `src/runtime/video_manifest.cpp:1352-1354` requires
  `summary.escalated == 0` and rejects the manifest otherwise. Canonical
  `370f53cf` has `summary.escalated=0` and records the rationale in
  `recipe.uniform720_escalated_contract`; main's `build_manifest()` recipe
  also lacks that key and `recipe.regenerated_from`.
- Canonical `370f53cf` was produced by the p93 evidence generator
  `reports/evidence/p93/agent12/gen_uniform720_manifest.py` (pinned at
  `56097fe2`), not by main's CLI entry point. Its provenance
  (`uniform720_manifest_regeneration.json`) states
  `reproducible_exact_sha256: false` because `generated_utc=utc_now()` and
  `summary.wall_seconds` are embedded in the hashed JSON; `tools`
  (`python`/ffmpeg version strings + binary hashes) and `output.out_dir` also
  vary by host/path. The semantic invariants (292,017 B layout, 85/85
  outputs, `pack_digest a670e088`, resolutions/profiles, byte/hash matches)
  are reproducible, but a rerun's file sha256 will differ unless those fields
  are fixed or excluded.
- **CRLF git trap:** main `.gitattributes` line 13 sets
  `analysis/**/*.json text eol=lf`; committing the CRLF canonical manifest at
  `analysis/video/prepared_movies_manifest.json` will be LF-normalized by git
  and its sha256 will change from `370f53cf`. p93 pinned its evidence copy
  with a path-specific `-text` rule. Keeping `370f53cf` byte-exact requires a
  more specific `.gitattributes` entry (e.g.
  `analysis/video/prepared_movies_manifest.json -text`); the alternative is
  to define a new canonical serialization and update every pin.

## Changes

- Added `reports/evidence/fix09/agent45/logo_parity_verify.py` — stdlib-only
  ISO-BMFF parser/verifier covering original pak logo slices, inventory and
  boot_config cross-checks, canonical vs stale manifest comparison, optional
  prepared-payload parsing and 85-file/duplicate-layout scan, timing/budget
  model, and boot-slice summary/trace analysis.
- Added `reports/evidence/fix09/agent45/logo_parity_result.json` — full
  machine-readable evidence for the run above (all verdicts true for
  verified items).
- Added this report. No changes to `prepare_movies.py`, `package_full.py`,
  `build_movie_pack.py`, `asset_registry.*`, `ps4_runtime_ports.cpp`,
  runtime tests, or any other owner-reserved file; no media or large artifacts
  committed.

## Verification

Commands run (from `C:\dgps4-a45\repo`, Windows Python 3.12.10, no
ffmpeg/ffprobe installed on this RDP):

1. `python bin\ps4-fetch.py ensure` (original files populated in
   `C:\dgps4-cache\original`; pak/ucas/utoc hashes recorded above).
2. `python reports\evidence\fix09\agent45\logo_parity_verify.py --repo
   C:\dgps4-a45\repo --canonical-manifest
   C:\dgps4-a45\work\fix09\canonical_manifest_370f53cf.json
   --prepared-movies-dir
   C:\dgps4-a45\work\agent16_work_515\extract\uroot\movies --boot-summary
   C:\dgps4-a45\work\fix09\boot_main\summary.json --out
   reports\evidence\fix09\agent45\logo_parity_result.json`
   Output summary (exit 0):
   - original logos all `slice_ok=True mism=[]`; boot_config variants all ok.
   - canonical manifest sha `370f53cf...`, pack_digest match true; canon EN/JP/SC
     `truthful=True`; stale `1df0c144...` logos claim originals true, mismatch
     shipped payload true, diff_vs_canonical 19.
   - prepared EN `6badd1bab26d38f4` 20,567,661 B, JP `a72717add2086612`
     20,693,764 B, SC `bf4044890a1fde39` 20,171,956 B, all
     `1280x720 High@L4.0 24/1 973f 40.541667s audio LC 48000Hz 2ch ok=True`;
     `movies` 85/85, `assets/video` 85/85; 3 manifests all `370f53cf`.
   - boot-slice `ok=True logo=EN Movie/Logo/T_PRERENDER_OP_EN.mp4 played=True
     finished=True dur=40.541667 finish_elapsed=40.55 delta=0.008333s (0.5
     ticks @ 60.0 Hz)`.
   - verdicts: original_logos_verified_from_pak, inventory_matches_parsed,
     boot_config_matches_original, canonical_manifest_sha_is_370f53cf,
     canonical_manifest_pack_digest_ok,
     canonical_logos_truthful_timing_preserved,
     canonical_logos_downscaled_1080p_to_720p, stale_manifest_sha_is_1df0c144,
     stale_manifest_logos_claim_original_copy,
     stale_manifest_logos_mismatch_canonical_payload,
     prepared_logo_payloads_match_manifest_and_timing,
     prepared_85_payloads_match_canonical, duplicate_manifest_copy_count=3,
     duplicate_movies_layout_present all true.
3. `work\p95_a45\hostbuild\bin\dg_boot_slice_cli.exe ... --verify-golden
   tests\bootslice\golden\boot_slice_golden.txt` (exit 0, outputs in
   `C:\dgps4-a45\work\fix09\boot_main\`, summary above).
4. Static checks: `src/runtime/video_manifest.cpp:1352` escalated==0 rule;
   `src/bootslice/boot_slice.cpp:12-13,1241,1295-1356` metadata-only player and
   fixed-step finish rule; `src/ps4_app/ps4_runtime_ports.cpp:35-38` probes
   `/app0/movies/prepared_movies_manifest.json`; `.gitattributes:13`
   `analysis/**/*.json text eol=lf`.
5. Cross-reference only (not rerun locally): par09 agent-13 in `#par09`
   reported shipped canonical extract 85/85 payload parity, recomputed
   pack_digest `a670e088`, logo audio correlation 0.99514 / SNR 20.1335 dB.

Not verified / limitations:

- No PS4 console run; real logo video decode/playback on PS4 remains PENDING
  (canonical ELF `a1b86d9f...` has OpenH264/FFmpeg hooks compiled out per
  prior par01/par09 evidence). This is separate from manifest/layout fixes.
- No ffmpeg/ffprobe on this RDP; metadata was parsed independently with the
  stdlib parser and audio content parity is cited from par09 rather than
  decoded here.
- `agent-1/fix09` was not present on origin at the time of writing
  (`git ls-remote origin refs/heads/agent-1/fix09` empty), so owner code was
  not reviewed.

## Handoff / Next steps

For owner agent-1 (`fix09`):

1. Replace `analysis/video/prepared_movies_manifest.json` with canonical
   `370f53cf` (292,017 B) and add a path-specific `.gitattributes` `-text`
   rule if `370f53cf` must stay the committed sha; otherwise git will
   LF-normalize under `analysis/**/*.json text eol=lf` and the sha will change.
2. Fix `tools/ps4/prepare_movies.py` so its output is truthful and validated
   by `validatePreparedMovieManifest`: `uniform720` policy-mandated overrides
   must yield `summary.escalated=0` (do not count 18 copy + 1 remux as
   escalations), and its serializer/recipe must match whatever manifest
   format is declared canonical. If the owner makes the manifest
   deterministic by canonicalizing `generated_utc`, `wall_seconds`, `tools`,
   and `output.out_dir`, the resulting sha256 is a **new** pin — update every
   pin/test/doc (agent-54 H2 list) and do not keep claiming `370f53cf`.
   If `370f53cf` itself must be pinned, document that exact regeneration is
   not byte-reproducible (provenance already says so) and validate the
   semantic invariants + payload hashes instead.
3. Single layout: stage `/app0/movies/movie_XX.mp4` + one manifest at
   `movies/prepared_movies_manifest.json`; drop `assets/video/` duplicate
   payloads (118,386,369 B) and the two extra identical manifests
   (`assets/`, `analysis/video/` runtime copies), keeping runtime probe order
   in `ps4_runtime_ports.cpp` and manifest `output_relpath` consistent.
4. Logo parity tests should assert manifest records against original
   `boot_config`/inventory metadata (fps 24/1, 973 frames, 40.541667 s,
   AAC-LC 48k stereo) and, when payloads are present, parse/hash the actual
   `movie_68/69/70.mp4`; do not treat boot-slice `logo_played=true` as proof
   of manifest or media parity because it is metadata+timer only.
5. If deciding to ship original 1080p logos instead of uniform720 transcodes,
   account for the +159,885,849 B budget delta (only fits after removing the
   85 duplicate loose videos) and update canonical manifest policy/provenance
   accordingly; otherwise keep uniform720 and record the 720p downscale as the
   intentional asset-policy difference.
6. Address the separate PS4 playback gap (decoder hooks compiled out) via the
   relevant decoder/port task, not by manifest edits; console evidence remains
   pending.

## Round 3 (2027-01-01) — independent C++ test canonicalization + host verification

This is a new session (RDP replaced after the provider free limit) continuing the
same helper assignment on `agent-45/help-fix09`. Owner `agent-1/fix09` was at
`28aa3efd` ("canonical uniform720 prepared-movies manifest/fragments
(370f53cf), prepare_movies determinism/escalated=0, canonical pins and
movie-pack tests"). The branch was merged forward onto that owner commit
(merge commit `792edae`, base `origin/main` `c51e2131`) so the C++ tests could
run against the new canonical manifest.

Reproduced failures on `28aa3efd` before any edit (independent MinGW g++ 14.2.0
/ CMake 3.31.6 / Ninja 1.13.2 host build in
`C:\dgps4-a45\work\fix09\hostbuild_a45`, Release, `CMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe`):

- `dg_runtime_tests.exe`: `checks=6694 failures=73 foundation_failures=73` —
  64 FAILs from stale pins (`1df0c144`, `165744`, `376766973`, `0ad3fad8`,
  copy=18/remux=1/transcode=66, copy entry 0, remux entry 51) at
  `tests/runtime/runtime_tests.cpp:77-225`, plus 9 FATAL mutation fixtures
  looking for the old compact JSON tokens at lines 301-357 and the stale
  reported pins at lines 1048-1053.
- `dg_fam_integration_tests.exe`: 1/16 test failed
  (`fam_integration.catalog_loads_and_joins_compiled_manifests`), 4 checks at
  `tests/test_fam_integration.cpp:384,390,391,406` expecting index 51
  `remux_faststart` 1920x1080 instead of canonical `transcode` 1280x720.

Changes (only `tests/runtime/runtime_tests.cpp` and
`tests/test_fam_integration.cpp`; diff archived at
`reports/evidence/fix09/agent45/round3/test_patch.diff`, 14,572 B):

- `testCommittedManifest`: pins canonical manifest 292,017 B sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` and asserts
  CRLF formatting; `copyCount=0`, `remuxFaststartCount=0`, `transcodeCount=85`,
  single resolution `1280x720=85` (no 1320x600/1920x1080 entries), single action
  `transcode=85`, `totalOutputBytes=118386369`, computed/declared pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  `policy=uniform720`, `summary.escalated=0` (assertions tightened, not loosened).
- Entry 0 now asserts truthfulness of the policy override: `e04Action=copy`,
  `action=transcode`, High@L4.0 1280x720, `output.hasCtts=false`,
  `verify.noCtts=1`, ffmpeg args present. Entry 51 asserts
  `e04Action=remux_faststart`, `action=transcode`, 1280x720 High@L4.0, no ctts,
  audio-less fields still zero, `verify.noCtts=1`. Report text asserts
  `actions: copy=0 remux_faststart=0 transcode=85`.
- `testManifestMutations`: fixtures updated to the canonical pretty-printed
  CRLF JSON tokens (`"schema": "..."`, `"payload_committed": false`,
  `"pack_digest_sha256": "a670e088..."`, `"output_relpath": "movies/movie_00.mp4"`,
  `"fps": "24/1"`, `"action": "transcode"`, `"no_ctts": true,`, multiline
  `top_level_boxes`); the obsolete committed-manifest `copy-sha-mismatch`
  fixture was replaced by a compact synthetic copy manifest with a mismatched
  output sha (`compact-copy-sha-mismatch`) because canonical uniform720 has no
  copy entries. `digest-disabled` uses the canonical `a670e088` prefix.
- `main()` timing report pins `prepared_manifest_sha256=370f53cf...` and
  `pack_digest=a670e088...`.
- `test_fam_integration.cpp`: index 51 join `prepared_action=transcode`,
  `output_width=1280`, `output_height=720`, `rule_movie->action=transcode`
  (input 1920x1080 and `e04Action=remux_faststart` still asserted).

Round 3 verification (commands + exact results):

- `cmake -S repo -B work\fix09\hostbuild_a45 -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`
  then `ninja -C work\fix09\hostbuild_a45` -> 357 targets built, 0 errors.
- `work\fix09\hostbuild_a45\bin\dg_runtime_tests.exe` -> exit 0,
  `checks=6708 failures=0` (`ALL TESTS PASSED`; all sub-suites 0 failures) —
  log `reports/evidence/fix09/agent45/round3/runtime_tests_after.txt` (sha256
  `53fe634bad0e2d5e5c3789afcb5eb6932bad989bb8be569ce78057ef8b560b25`).
- `work\fix09\hostbuild_a45\bin\dg_fam_integration_tests.exe` -> exit 0,
  `[==========] 16 test(s) run, 0 failed` — log
  `reports/evidence/fix09/agent45/round3/fam_integration_after.txt` (sha256
  `85305d5f21fe31ce5e2b7087ee522b00da631ff1291a1619fd7e10d9539aece9`).
- `ctest --test-dir work\fix09\hostbuild_a45 --output-on-failure -j 8` -> exit
  0, `100% tests passed, 0 tests failed out of 141` (19.53 s) — log
  `reports/evidence/fix09/agent45/round3/ctest_after.txt` (sha256
  `5b5b25ffcc014697278ee671254f771fad1dd5dc477cc123065e1a812844c010`).
- `python -m pytest tests\assets\test_build_movie_pack.py -q` -> `13 passed, 2
  skipped, 33 subtests passed in 0.72s` (pytest 9.2.0 installed on this RDP;
  the 2 skips are the payload/ffmpeg-cache dependent checks).
- `python -m pytest tests\assets -q` -> `12 failed, 215 passed, 17 skipped`:
  the 12 failures are the `test_compile_config_data.py` (4),
  `test_compile_gameplay_data.py` (5) and `test_compile_ui_layouts.py` (3)
  compiler-provenance checks. The same 4 config failures reproduce identically
  on a clean detached `origin/main` `c51e2131` worktree
  (`work\fix09\wt_main_check`), and this branch changes no files under
  `data/`, `analysis/config`, `analysis/gameplay`, `analysis/ui`, `scripts/`
  or `tools/` relative to `origin/main` except owner `28aa3efd`'s
  `tools/ps4/{prepare_movies,build_movie_pack}.py`. They are pre-existing on
  main and outside fix09 scope (runtime config/gameplay/UI compiler
  provenance), reported here for truthfulness.
- Artifact hashes: canonical manifest `analysis/video/prepared_movies_manifest.json`
  370f53cf...; edited `tests/runtime/runtime_tests.cpp` sha256
  `632c2c382f737641441903aa25b7f6b10363c2fa131c3488764e6f4e17a830a8`;
  `tests/test_fam_integration.cpp` sha256
  `3e529ab46f65460c9ba0731012f3cd998c2d138407637645a2b6d79afa60d87f`.

Round 3 review notes / still open on `28aa3efd` (not fixed by this test-only
change; owner and other helpers own these):

- `tests/` C++ stale-pin breakage is now closed on this branch (141/141 ctest).
  Owner `agent-1` announced at 05:00 UTC that they made the same updates
  locally and will push after their build passes; this branch's commits are an
  independently verified reference (keep one canonical copy when merging).
- Still open in owner `28aa3efd` per `agent-54`/`agent-25`/`agent-48` evidence
  and confirmed by file inspection here: `scripts/ps4/package_full.py` still
  stages duplicate loose `assets/video/*.mp4` and no `/app0/movies` manifest;
  `tools/ps4/build_movie_pack.py` `validate_prepared_manifest` still rejects
  `prepared_movies_manifest.json` inside `movies/`;
  `src/gameplay/app_assets.cpp:126` `validate_loose_on_mount=true` hazard;
  stale doc/bundle pins (`docs/ps4/movie_preparation.md`,
  `docs/architecture/video_runtime.md`, `analysis/release_gaps.json`,
  `analysis/bundle/*`); `prepare_movies.py` `DEFAULT_OUT_DIR`/`wall_seconds`
  determinism; boot-logo `GetLocalizedLogoMovie` rule patch (agent-22
  `70faaa3a`) not yet cherry-picked into `boot_sequence.cpp`.

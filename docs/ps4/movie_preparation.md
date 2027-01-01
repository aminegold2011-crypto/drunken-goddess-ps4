# PS4 movie preparation pipeline (tasks e10 + x10)

Status: implemented and verified on the host, 2026-12-29, agent-3 (`e10`);
hardened build/verification and `dg.asset-fragment/1` video fragment added by
agent-5 (`x10`). Consumes `analysis/video/extracted_manifest.json` (e04) and
follows the playback design in
[`docs/ps4/video_playback.md`](video_playback.md) section 5.1.
No movie payload is committed to git; all output `.mp4` files live only in the
cache directory.

> **Current committed manifest (2027-01-01, fix11):** the repository tracks the
> wave-5 **uniform720** prepared manifest
> (`analysis/video/prepared_movies_manifest.json`, 292,017 B, SHA-256
> `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, policy
> `uniform720`: 85 outputs at 1280x720 High@L4.0, 85 `transcode`, output
> 118,386,369 B, pack digest
> `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`), with
> fragment `analysis/video/video_fragment_uniform720.json` (58,122 B, SHA-256
> `326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972`, 85
> entries). Sections 1-7 below document the historical e10/x10 `action`
> pipeline and its 165,744 B / `1df0c144...` manifest (18 copy, 1 remux_faststart,
> 66 transcode, 376,766,973 B output), retained for provenance; the uniform720
> manifest/fragment are what the v2 release stages (see
> `docs/assets/bundle_v2_plan.md`).

Companion files:

| File | Purpose |
|---|---|
| `tools/ps4/prepare_movies.py` | Host pipeline: plan action per movie, copy / remux / transcode with FFmpeg, verify with ffprobe + pure-Python ISO-BMFF scan + full strict decode, write compact manifest; `--verify-only` re-verifies an existing build. |
| `tools/ps4/build_movie_pack.py` | x10 build hardening: optionally runs `prepare_movies.py`, independently validates the prepared manifest, re-verifies all 85 inputs/outputs (hashes, box scan, fresh ffprobe, strict full decode), and emits the video fragment; `--verify-only` checks payloads + fragment without writing. |
| `analysis/video/prepared_movies_manifest.json` | Committed compact manifest (`dgps4.prepared-movies.v1`) for the 85 prepared outputs (input/output metadata, sizes, sha256, action, verification flags); current **uniform720** manifest is 292,017 B SHA-256 `370f53cf...` (historical e10 action manifest: 165,744 B `1df0c144...`). |
| `analysis/video/video_fragment_uniform720.json` | Committed `dg.asset-fragment/1` video fragment for the current uniform720 bundle: 85 loose `video/movie_XX.mp4` entries with real `videoMeta`, sha256 and raw_size (58,122 B SHA-256 `326d39c7...`); validated through `tools/assets/build_manifest.py` with real payloads. |
| `analysis/video/video_fragment.json` | Historical e10 action-policy video fragment (57,973 B, 85 entries), retained for provenance; the v2 release uses `video_fragment_uniform720.json`. |
| `tests/assets/test_build_movie_pack.py` | 12 unit/integration tests for the x10 script, committed artifacts, path/meta rules, ISO-BMFF scanner, negative fragment mutations and optional synthetic-ffmpeg verifier. |
| `reports/tasks/e10.md` | Task report for the original pipeline with commands, timings, pass counts and findings. |
| `reports/tasks/x10.md` | Task report for the hardened pack build, uniform720 comparison, fragment validation and reproduction commands. |

## 1. Inputs and prerequisites

- Original movies extracted by e04:
  `python tools/video/extract_videos.py` writes the 85 MP4s under
  `C:\dgps4-cache\analysis\video\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\...`
  and regenerates `analysis/video/extracted_manifest.json`
  (SHA-256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`).
  The prepared manifest records the source manifest hash so a stale/mutated
  e04 manifest is detectable.
- Host `ffmpeg` / `ffprobe`. `prepare_movies.py` searches, in order:
  `--ffmpeg` / `--ffprobe`, `DGPS4_FFMPEG` / `FFMPEG_PATH` (same for `FFPROBE`),
  `PATH`, then `C:\dgps4-cache\tools\ffmpeg\**` (or `DGPS4_CACHE/tools/ffmpeg`).
  Verified with FFmpeg 9.1-essentials (gyan.dev) at
  `C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\`
  (`ffmpeg.exe` SHA-256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`,
  `ffprobe.exe` SHA-256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`).
- Python 3.12 standard library only (no third-party packages).

## 2. Decision policy and recipes

Each source file must match the e04 manifest's `bytes` and `sha256` before it is
processed. The default policy is `action` (follow e04 `ps4.action`; escalate
only if the manifest metadata is internally inconsistent):

| e04 `ps4.action` | Files | Pipeline `action` | Transform | Output bytes (run) |
|---|---:|---|---|---:|
| `copy` | 18 | `copy` | Byte-identical copy (`shutil.copyfile` + atomic replace); no FFmpeg invocation. Input is already faststart, H.264 Main/High <= L4.2, <= 1920x1080, yuv420p, AAC-LC 48 kHz stereo (or no audio). | 357,295,496 (= input) |
| `remux_faststart` | 1 | `remux_faststart` | Stream-copy remux, no re-encode: `-map 0 -c copy -movflags +faststart` | 653,777 (from 653,707) |
| `transcode_1080p_h264_l42` | 66 | `transcode` | Exact section 5.1 720p recipe (below) | 18,817,700 (from 126,063,778) |

Transcode command (section 5.1 recipe; `{src}`/`{dst}` are substituted per file):

```text
ffmpeg -hide_banner -nostdin -y -loglevel error -i {src} -map 0:v:0 -map 0:a:0 \
  -vf scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black \
  -c:v libx264 -preset fast -crf 23 -profile:v high -level 4.0 -pix_fmt yuv420p -g 48 -bf 0 \
  -threads 1 \
  -c:a aac -b:a 128k -ar 48000 -ac 2 \
  -movflags +faststart {dst}
```

- When the source has no audio (index 51 `T_FAM_RULE_CUTIN.mp4`), `-map 0:a:0`
  and the audio codec options are replaced by `-an`.
- `-threads 1` is added by default (`--x264-threads`, `0` omits it) so each
  transcode is bit-reproducible across hosts with different CPU counts; the
  codec/quality/GOP flags are exactly the section 5.1 recipe. Outputs were
  verified to be bit-identical across two runs.
- Remux command: `ffmpeg -hide_banner -nostdin -y -loglevel error -i {src}
  -map 0 -c copy -movflags +faststart {dst}`.
- The committed manifest was generated with the `action` policy. The optional
  `--policy uniform720` policy transcodes all 85 movies with the same section
  5.1 recipe (index 0 letterboxed on the 1280x720 canvas, index 51 `-an`),
  matching c09's uniform 720p derived pack; see section 5.

### 2.1 Policy decision: `action` vs `uniform720` (x10)

x10 reproduced both policies end to end and committed the **`action`** pack and
fragment:

| Metric | `action` (committed) | `uniform720` (optional, measured) |
|---|---:|---:|
| Output bytes (MiB) | 376,766,973 (359.31) | 118,386,369 (112.90) |
| Actions | 18 copy, 1 remux_faststart, 66 transcode | 85 transcode |
| Resolutions | 66x 1280x720 High@L4.0, 18x 1920x1080 (17 High@L4.2 + 1 Main@L4.2), 1x 1320x600 Main@L3.1 | 85x 1280x720 High@L4.0 |
| `pack_digest_sha256` | `0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d` | `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` |
| Manifest bytes / SHA-256 | 165,744 / `1df0c144...a7fab` | 180,483 / `5ffc4d59...db92b` (temp run) |
| Re-verify (85 outputs, strict decode) | 85/85, 0 errors | 85/85, 0 errors |

Why `action` is committed: the task brief asks for e10's action plan per clip;
18 already-compliant originals stay byte-identical (including the only three
audible openings, indices 68-70, kept at original AAC bitrate); every output is
inside the documented PS4 envelope (H.264 Main/High <= L4.2, <= 1920x1080,
yuv420p, faststart, AAC-LC 48 kHz stereo or none); and 359.31 MiB is well below
the 2.5 GiB asset budget. `uniform720` is the smaller all-720p fallback for the
c09 software-decoder envelope (1080p software decode not guaranteed on PS4):
regenerate with `--policy uniform720` (see 4.1) and swap the fragment if
on-device profiling requires it. Both policies are bit-reproducible with
`--x264-threads 1`.

## 3. Output layout and manifest

Default output directory (never committed; `.mp4` is ignored by `.gitignore`
and the directory is outside the repo):

```text
C:\dgps4-cache\analysis\video_prepared\
  movies\
    movie_00.mp4    # Event/T_EVENT_010_090.mp4  (copy)
    movie_01.mp4    # Event/T_EVENT_030_030.mp4  (transcode 1280x720)
    ...
    movie_51.mp4    # Fam/T_FAM_RULE_CUTIN.mp4   (remux_faststart, video only)
    ...
    movie_84.mp4    # Player/T_PRERENDER_PUNISHMENT.mp4 (copy)
```

Stable package path: `/app0/movies/movie_XX.mp4` (`output_relpath`
`movies/movie_XX.mp4`). Packaging may instead map the same files under
`/app0/assets/video/` if the asset-manifest loose-video convention is used.

`analysis/video/prepared_movies_manifest.json` schema
`dgps4.prepared-movies.v1` (compact single-line JSON, 165,744 bytes, SHA-256
`1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`):

| Field | Contents |
|---|---|
| `schema`, `task`, `generated_utc`, `generator`, `policy` | `dgps4.prepared-movies.v1`, `e10`, UTC timestamp, script path, `action`. |
| `source_manifest` | e04 manifest schema/path/SHA-256 and video count (85). |
| `tools` | Python/FFmpeg/ffprobe versions, ffmpeg/ffprobe binary SHA-256, `x264_threads`. |
| `recipe` | Documented section 5.1 recipe: filter, x264 args, audio args, `-an`, movflags, remux args, policy descriptions. |
| `output` | `out_dir`, `movies_subdir`, `name_pattern`, `app0_prefix`, `payload_committed: false`. |
| `summary` | Counts (`inputs`, `outputs`, `passed`, `failed`, `actions`, `escalated`), byte/duration totals, output resolutions and profiles, per-check pass counts, `pack_digest_sha256` + recipe, `wall_seconds`. |
| `videos[]` (85, index order) | `index`, `filename`, `category`, `source_relpath` (pak-relative), `output_relpath`, `app0_path`, `e04_action`, `action`, `e04_reasons`, `input{...}`, `output{...}`, `ffmpeg_args` (template list or `null` for copy), `verify{...}`, `ok`, `errors`. |

- `input{...}`: `bytes`, `sha256`, width/height, video codec/profile/level,
  pix_fmt, fps, `nb_frames`, duration, video bitrate, `faststart`, `has_audio`,
  and audio codec/profile/sample_rate/channels/duration/bitrate when audio
  exists.
- `output{...}`: the same fields measured by ffprobe on the output, plus
  `has_ctts`, `top_level_boxes`, `sync_samples` from the pure-Python box scan.
- `verify{...}`: `probe`, `decode`, `faststart`, `no_ctts` (true for transcodes,
  `null` where B-frames are allowed in preserved originals), `frames`, `fps`,
  `duration`, `audio`, `duration_delta_ms`, `decode_errors`, `errors`.
- `pack_digest_sha256` = SHA-256 over ASCII lines
  `index<TAB>action<TAB>input_sha256<TAB>output_sha256<TAB>output_bytes<LF>`
  for index 0..84. It is deterministic for the same inputs, script and FFmpeg
  build; only `generated_utc` and `summary.wall_seconds` vary between runs.

## 4. Usage

```powershell
# 0) one-time: extract the 85 originals (task e04) and fetch a host ffmpeg if needed
python tools\video\extract_videos.py

# 1) build the default action-driven pack + write the committed manifest
python tools\ps4\prepare_movies.py

# 2) re-verify inputs/outputs against the committed manifest (no transcode)
python tools\ps4\prepare_movies.py --verify-only

# 3) optional uniform 720p derived pack (all 85 transcoded, c09 software target)
python tools\ps4\prepare_movies.py --policy uniform720 `
  --out-dir C:\dgps4-cache\analysis\video_prepared_720 `
  --output-manifest C:\Users\...\prepared_movies_720_manifest.json
```

Useful options: `--jobs N` (default `min(4, cpu_count)`), `--x264-threads N`
(default 1), `--ffmpeg PATH`, `--ffprobe PATH`, `--source-dir DIR`,
`--out-dir DIR`, `--output-manifest FILE`, `--no-decode-check` (debug only;
decode counts drop to 0 in the manifest).

Every build runs three verification layers per output:

1. **ffprobe**: container `mp4`, exactly one H.264 yuv420p Main/High video
   stream, level <= 4.2 (<= 4.0 and 1280x720 High for transcodes), frame count,
   fps, duration within one frame of the source, audio AAC-LC 48 kHz stereo or
   none, no extra streams.
2. **Pure-Python ISO-BMFF scan**: `moov` before `mdat` (faststart), `ctts`
   absent on transcodes (`-bf 0`), top-level box list, `stss` sync-sample count.
3. **Full strict decode**: `ffmpeg -v error -xerror -nostdin -i out -f null -`
   must return 0 with empty stderr.

Additionally, `copy` outputs must have SHA-256 equal to the source and all input
files are checked against the e04 manifest before any work.

### 4.1 x10 hardening build + video fragment

`tools/ps4/build_movie_pack.py` wraps the pipeline with an independent
verification pass and emits the committed video fragment. It needs only the
Python standard library plus host ffmpeg/ffprobe (the same discovery order as
`prepare_movies.py`: flags, `DGPS4_FFMPEG`/`FFMPEG_PATH`, `PATH`, then
`C:\dgps4-cache\tools\ffmpeg\**`).

```powershell
# full fresh build (runs prepare_movies.py + verify + emit fragment)
python tools\ps4\build_movie_pack.py

# verify existing action payloads/manifest, refresh fragment (no ffmpeg encode)
python tools\ps4\build_movie_pack.py --skip-prepare

# verify payloads + committed fragment with no writes (used after deliver)
python tools\ps4\build_movie_pack.py --verify-only

# verify optional uniform720 build/payloads and write a temp fragment
python tools\ps4\build_movie_pack.py --policy uniform720 --skip-prepare `
  --out-dir C:\dgps4-cache\analysis\video_prepared_720 `
  --manifest C:\Users\...\prepared_uniform720_manifest.json `
  --fragment C:\Users\...\video_fragment_720.json

# x10 unit/integration tests (12 tests; synthetic ffmpeg test self-skips if absent)
python tests\assets\test_build_movie_pack.py -v
```

The script (a) validates the prepared manifest itself: schema, policy, source
manifest hash/count, pinned ffmpeg/ffprobe binary hashes, `x264_threads=1`,
contiguous indices 0..84, canonical `output_relpath`/`app0_path`, action counts,
summary totals/resolutions/profiles, per-check pass counts and the recomputed
`pack_digest_sha256`; (b) independently re-verifies every output from disk:
input size/sha256 vs manifest, output size/sha256, copy-output hash equality,
pure-Python ISO-BMFF box scan (`moov` before `mdat`, `ctts` rules, sync sample
count), fresh ffprobe metadata and envelope/recipe rules (codec/profile/level/
pix_fmt/field_order, 1280x720 High@L4.0 for transcodes, preserved source
resolution/profile for copy/remux, frame count/fps/duration, audio AAC-LC 48 kHz
stereo or none, one video stream, no other streams) and a full strict decode
(`ffmpeg -v error -xerror -nostdin -i out -f null -`); (c) derives the fragment
from the prepared manifest and checks it against the videoMeta schema rules,
canonical `idpath` syntax, unique paths, `sha256`/`raw_size` and payload files.
All 85 per-output checks run in a thread pool (`--jobs`, default 4).

Fragment shape (`analysis/video/video_fragment.json`, `dg.asset-fragment/1`,
producer `x10-video/1.0`): 85 entries, one per movie in index order:

- `path: "video/movie_XX.mp4"` (canonical lowercase, logical asset path and
  loose-file install path under the asset root, i.e. `/app0/assets/video/`);
- `type: "video"`, `format: "mp4"`, `storage: "loose"`, `residency: "ondemand"`,
  `priority: 128`, `align: 4096`, `codec: "none"`;
- `source: "movies/movie_XX.mp4"` relative to `source_root`
  (`C:/dgps4-cache/analysis/video_prepared`), overridable on another machine
  with `build_manifest.py --source-root <prepared-dir>`;
- `meta: {container: "mp4", video_codec: "h264", width, height, duration_ms,
  fps, has_audio, audio_codec}` with `audio_codec: "aac"` only on the 84 entries
  that have audio (index 51 omits it); `duration_ms` is
  `max(1, round(duration*1000))`, `fps` is a number (24.0 or 30.0);
- `sha256` and `raw_size` self-checks matching `videos[i].output`; a `note`
  records index/category/filename/action.

Validate the fragment through the builder with real payloads (use a fresh
scratch directory; the builder copies all 85 payloads there and does not prune
stale files). A fragment with only loose video is rejected because the manifest
schema requires at least one pack, so combine it with any packed fragment; the
committed synthetic shader fixture is enough:

```powershell
$scratch = "C:\Users\RDP\AppData\Local\Temp\opencode\x10_manifest_build"
if (Test-Path $scratch) { Remove-Item -Recurse -Force $scratch }
python tools\assets\build_manifest.py `
  --fragment analysis\video\video_fragment.json `
  --fragment tests\fixtures\manifest_builder\fragments\core.json `
  --out "$scratch\manifest.json" `
  --generated-utc 2026-12-29T00:00:00Z --build-id x10-verify --verify --json
```

That build stages the 85 loose files at `<scratch>/video/movie_XX.mp4`, builds
one tiny `packs/core.dgpack`, and validates the resulting `dg.asset-manifest/1`
with `--verify` (schema + semantic validator + dgpack cross-checks + payload
re-hash). `--verify-only` on the pack script checks the committed fragment
matches the manifest and payloads byte-for-byte (ignoring informational
`generated_utc`). Use `--generated-utc <iso>` when byte-identical fragment
output is needed.

## 5. Verified results (agent-3, 2026-12-29)

Environment: Windows, CPython 3.12.10, 2 cores / 4 logical CPUs, FFmpeg 9.1
essentials, 4 parallel jobs, `x264_threads=1`.

### 5.1 Committed manifest: `action` policy

Command: `python tools\ps4\prepare_movies.py`

```text
summary: inputs=85 outputs=85 passed=85 failed=0 actions={'copy': 18, 'remux_faststart': 1, 'transcode': 66} escalated=0
bytes: input=484012981 (461.59 MiB) output=376766973 (359.31 MiB) ratio=0.7784
verify: probe=85 faststart=85 decode=85 frames=85 fps=85 duration=85 audio=85 no_ctts=66
pack_digest_sha256=0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d wall_seconds=38.762
manifest=analysis\video\prepared_movies_manifest.json bytes=165744 sha256=1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab
```

- Actions: 18 byte-identical copies (340.74 MiB), 1 faststart remux
  (`T_FAM_RULE_CUTIN.mp4`: 653,707 -> 653,777 bytes; `ftyp,moov,free,mdat`, 42
  frames, video only), 66 transcodes 2560x1440 Main@L5.0 -> 1280x720 High@L4.0
  (126,063,778 -> 18,817,700 bytes, 17.95 MiB, ratio 0.1493).
- Outputs: 66 x 1280x720 High@L4.0, 17 x 1920x1080 High@L4.2, 1 x 1920x1080
  Main@L4.2 (index 51), 1 x 1320x600 Main@L3.1 (index 0, preserved with its
  original 14-entry `ctts`/B-frames). All 85 are faststart; all 66 transcodes
  have no `ctts`; all 84 audio tracks are AAC-LC 48 kHz stereo; index 51 has no
  audio.
- Frame counts, fps and audio durations match the e04 source for 85/85; maximum
  video duration delta is 0.042 ms (index 51 remux). All 85 outputs pass the
  full strict decode.
- `--verify-only` re-run: `verify: 85/85 outputs OK, 0 errors` in 15.9 s.

### 5.2 Reproducibility

A second full run into a separate directory produced identical output hashes:
same `pack_digest_sha256` (`0ad3fad8...`) and an identical manifest after
excluding `generated_utc`, `summary.wall_seconds` and `output.out_dir`.

### 5.3 Optional `uniform720` policy (c09 uniform derived pack)

Command: `python tools\ps4\prepare_movies.py --policy uniform720 --out-dir
C:\dgps4-cache\analysis\video_prepared_720 --output-manifest
C:\Users\RDP\AppData\Local\Temp\opencode\prepared_movies_720_manifest.json`

```text
summary: inputs=85 outputs=85 passed=85 failed=0 actions={'transcode': 85} escalated=19
bytes: input=484012981 (461.59 MiB) output=118386369 (112.90 MiB) ratio=0.2446
verify: probe=85 faststart=85 decode=85 frames=85 fps=85 duration=85 audio=85 no_ctts=85
pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa wall_seconds=91.484
```

- All 85 outputs are 1280x720 High@L4.0, faststart, `ctts`-free, 112.90 MiB.
  For comparison, c09's host probe (`scale=-2:720`, preset fast, crf 23 AAC
  128k, faststart, default B-frames) measured 110,387,179 B (105.27 MiB) and
  c09 asked e10 to regenerate the derived pack with `-bf 0` and record its
  final size/hash. The section 5.1 recipe adds the 1280x720 pad canvas and
  `-bf 0`, so 118,386,369 B (112.90 MiB, +7.2% over c09's probe) is the
  recorded final size; the c09 full-pack figure should use this number
  (`pack_digest_sha256=a670e088...`) for the uniform 720p variant.
- Index 0 (1320x600, 2.2:1) is letterboxed on the 1280x720 canvas: cropdetect
  on the output reports content rows y=70..638 with black bars top/bottom;
  index 1 (16:9) fills 1280x720.
- Index 51 output has no audio stream; indices 68-70 audio encodes at
  126,537 bps AAC-LC.

### 5.4 x10 hardened build, fragment and builder validation (agent-5, 2026-12-29)

Environment: fresh `C:\dgps4-cache` rehydrated with `python bin\ps4-fetch.py
ensure`, FFmpeg 9.1-essentials installed under
`C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\` (binary SHA-256
matches section 1), 4 logical CPUs. Both policies were rebuilt from the e04
extraction (`extract_videos.py` reproduced 85 files / 484,012,981 bytes and
`analysis/video/extracted_manifest.json` SHA-256 `5a3c8e2b...`).

**Action pack (committed).** `prepare_movies.py` rerun reproduced
`passed=85 failed=0`, actions `copy=18 / remux_faststart=1 / transcode=66`,
`pack_digest_sha256=0ad3fad8...` in 58.024 s wall; the regenerated manifest is
identical to the committed one except `generated_utc` and
`summary.wall_seconds`. `build_movie_pack.py --skip-prepare` then reported:

```text
build_movie_pack: policy=action videos=85 prepare_wall=0.000s verify_wall=25.096s total_wall=26.068s
verify: outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85 ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0
bytes: input=484012981 (461.59 MiB) output=376766973 (359.31 MiB) ratio=0.7784
pack_digest_sha256=0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d actions={'copy': 18, 'remux_faststart': 1, 'transcode': 66}
manifest=analysis\video\prepared_movies_manifest.json bytes=165744 sha256=1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab
fragment=analysis\video\video_fragment.json bytes=57973 sha256=2c5655b46757bd0107a22dcd3c867b297e04267b0f2242be2577687bc7ca1772 entries=85 wrote=True mode=skip-prepare
```

**Uniform720 (optional, not committed).** `prepare_movies.py --policy
uniform720` reproduced e10's size and digest (`118,386,369` bytes / 112.90 MiB,
`85` transcodes, `pack_digest_sha256=a670e088...`, 146.088 s wall; manifest
SHA-256 `5ffc4d594c910d855f9014a678ecad405349762e5778ad4d2dedfa93facdb92b`).
Re-verifying that payload set with `build_movie_pack.py --policy uniform720
--skip-prepare` passed all 85 checks (`errors=0`, 12.067 s total; temp fragment
85 entries, 58,031 bytes, SHA-256 `cf1c14a5...`). `escalated=19` in the manifest
summary is expected: the 18 copies and 1 remux became transcodes under this
policy.

**Asset-manifest builder validation (real payloads).** The 4.1
`build_manifest.py` command returned exit code 0 with `verified: true`:

```text
entries=86 (85 loose video + 1 packed synthetic core shader)
loose staged: 85 files under <scratch>/video/, 376,766,973 bytes
packs: core.dgpack 224 bytes, sha256 d96277f5c606737fcf41ad5a503f2fefb0b7ece6783ca8542e7295d5bd0bd78a
total_bytes=376,767,197  manifest=34,376 bytes sha256=88001b77ae9bd0304f92204184aa0297949e369d94c49e7ddc27622be2768150
```

All 85 video entries were emitted with `storage: "loose"`, `codec: "none"`,
`align: 4096`, `residency: "ondemand"`, `size == raw_size` matching each
individual payload (total 376,766,973 bytes) and no pack/offset/block fields;
metadata counts: 66x 1280x720, 18x 1920x1080, 1x 1320x600; 24.0 fps x75 /
30.0 fps x10; audio AAC x84 / absent x1; `duration_ms` 83..40542.

**Tests.** `python tests\assets\test_build_movie_pack.py -v` ran 12 tests in
1.686 s: all OK (no skips on this host).

## 6. Audio finding

`volumedetect` over the 84 source audio tracks shows **81 tracks are digital
silence (max_volume -91.0 dB)**; only the three opening movies (indices 68, 69,
70: `T_PRERENDER_OP_{EN,JP,SC}.mp4`, max_volume 0.0 dB) contain audible audio,
and index 51 has no track. In the `action` policy those three audible files are
`copy` outputs and are preserved bit-for-bit (~317 kbps AAC); the 66 transcoded
clips carry silent AAC tracks that re-encode to tiny valid AAC-LC 48 kHz stereo
frames (~2.3 kbps). This is expected (gameplay movies appear to pair with
separate audio/SFX playback) and does not indicate an encoding failure; the
`uniform720` policy encodes the three audible openings at ~126.5 kbps.

## 7. Integration notes / handoff

- **Packaging (c04/dgpack)**: include `movies/movie_XX.mp4` from
  `C:\dgps4-cache\analysis\video_prepared\` as loose PKG data (never from git)
  at `/app0/movies/movie_XX.mp4`, or remap to `/app0/assets/video/` if the
  asset-manifest loose-file root is preferred. Payloads total 359.31 MiB
  (`action`) or 112.90 MiB (`uniform720`), both far below the 2.5 GiB ceiling.
- **Asset manifest builder (c08/d12)**: `analysis/video/video_fragment.json`
  is the ready-to-merge `dg.asset-fragment/1` input for this converter: 85
  loose `video/movie_XX.mp4` entries with real `videoMeta`, `sha256` and
  `raw_size` (validated through `build_manifest.py --verify` with real
  payloads; see 4.1). Merge it with the other converter fragments; pass
  `--source-root C:\dgps4-cache\analysis\video_prepared` (or the cache's
  `analysis/video_prepared` directory) on hosts where the payloads do not
  live at the committed `source_root`. After staging, the loose files sit at
  `<assets-root>/video/movie_XX.mp4` (= `/app0/assets/video/movie_XX.mp4`).
  The original per-output fields remain in `prepared_movies_manifest.json` for
  consumers that prefer the compact manifest directly.
- **Player/engine (c09/d11/r21/Phase 3-4)**: `videos[i]` maps extraction index
  and original filename to `movie_XX.mp4`; e04 `filename`/category/pak path
  remain available for the later UE asset/trigger mapping. The committed pack
  and fragment use `action` (359.31 MiB, 18 originals preserved including the
  three audible openings; 66 720p transcodes). If the c09 software decoder
  cannot sustain 1080p on PS4, regenerate the optional `uniform720` pack (all
  720p, 112.90 MiB, reproducible digest `a670e088...`) with
  `build_movie_pack.py --policy uniform720 --out-dir <cache720> --manifest
  <720-manifest.json> --fragment <720-fragment.json>` and swap the fragment;
  both variants pass the same 85-output verification.
- **Not done in e10/x10**: no on-device PS4 playback test (host-only tasks), no
  packaged PKG output, no movie-index-to-UE-asset trigger mapping. The x10
  script/tests are host-side only; CI without the cache or ffmpeg runs the pure
  Python tests (real-payload tests skip automatically).

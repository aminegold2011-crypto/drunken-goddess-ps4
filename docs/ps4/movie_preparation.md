# PS4 movie preparation pipeline (task e10)

Status: implemented and verified on the host, 2026-12-29, agent-3 (`e10`).
Consumes `analysis/video/extracted_manifest.json` (e04) and follows the playback
design in [`docs/ps4/video_playback.md`](video_playback.md) section 5.1.
No movie payload is committed to git; all output `.mp4` files live only in the
cache directory.

Companion files:

| File | Purpose |
|---|---|
| `tools/ps4/prepare_movies.py` | Host pipeline: plan action per movie, copy / remux / transcode with FFmpeg, verify with ffprobe + pure-Python ISO-BMFF scan + full strict decode, write compact manifest; `--verify-only` re-verifies an existing build. |
| `analysis/video/prepared_movies_manifest.json` | Committed compact manifest (`dgps4.prepared-movies.v1`) for the 85 prepared outputs (input/output metadata, sizes, sha256, action, verification flags). |
| `reports/tasks/e10.md` | Task report with commands, timings, pass counts and findings. |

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
- **Asset manifest builder (c08/d12)**: each `videos[i].output` has
  width/height/duration/fps/has_audio/audio_codec and `bytes`/`sha256` ready
  for `dg.asset-manifest/1` `type: "video"`, `storage: "loose"`,
  `format: "mp4"`, `residency: "ondemand"`, `align: 4096`.
- **Player/engine (c09/d11/Phase 3-4)**: `videos[i]` maps extraction index and
  original filename to `movie_XX.mp4`; e04 `filename`/category/pak path remain
  available for the later UE asset/trigger mapping. For the c09 software
  decoder path, prefer `--policy uniform720` (all 720p, 112.90 MiB) because
  c09 reports 1080p software decode is not guaranteed on PS4; the committed
  `action` policy preserves the 18 e04-compliant 1080p/600p originals (340.74
  MiB, including the three 40.5 s openings).
- **Not done in e10**: no on-device PS4 playback test (host-only task), no
  packaged PKG/.dgpack output, no movie-index-to-UE-asset trigger mapping.

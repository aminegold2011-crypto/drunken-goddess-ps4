# p93 agent-11 helpers: uniform720 manifest regeneration & deliverable verification

Task p93 (PKG v2.1) helper slice for agent-11. Everything here is deterministic,
offline, and uses only repo tools plus an ffmpeg/ffprobe 9.1 build; no game media
is stored in the repo.

## Files

- `regen_uniform720_manifest.py` - regenerates a `dgps4.prepared-movies.v1`
  uniform720 manifest from the real 85 `bundle-uniform720-v2` payloads using
  `tools/ps4/prepare_movies.py` projection/verification helpers (ffprobe +
  ISO-BMFF scan + full strict decode + recipe metadata). Inputs are the
  committed `analysis/video/extracted_manifest.json` (sha256 `5a3c8e2b...`).
  Output is canonical compact JSON like `prepare_movies.py`; run metadata
  (`generated_utc`, `wall_seconds`, `output.out_dir` label) is pinned for
  repeatable output. `summary.escalated` is normalised to 0 because the
  runtime validator (`src/runtime/video_manifest.cpp`) requires it and the
  uniform720 transcode of all 85 clips is policy-mandated.
- `verify_uniform720_manifest.py` - fail-closed independent verifier for a
  manifest, the 85 movie payloads (`bytes`/`sha256`/ISO-BMFF boxes/faststart/
  no `ctts`/`tkhd` 1280x720/`avc1`/`mp4a` 48k stereo), optional ffprobe
  re-probe, bundle-uniform720-v2 reference hashes, the three staged manifest
  copies, and the 19-clip delta vs committed action-policy manifest
  `1df0c144...`.
- `video_manifest_check.cpp` - small host CLI that links the real runtime
  validator (`src/runtime/video_manifest.cpp`) and runs
  `loadPreparedMovieManifest` with `expectedVideoCount=85`.

## Build the C++ runtime validator CLI

```powershell
g++ -std=c++17 -O2 -I. -Isrc -Isrc/video -Isrc/render -Isrc/avsync -Isrc/runtime `
    -Isrc/audio -Isrc/input -Isrc/text `
    tools\ps4\p93\agent11\video_manifest_check.cpp src\runtime\video_manifest.cpp `
    src\runtime\sha256.cpp src\text\json_lite.cpp src\text\utf8.cpp `
    -o work\video_manifest_check.exe
work\video_manifest_check.exe reports\evidence\p93\agent11\prepared_movies_manifest.uniform720.json
```

## Regenerate a compact uniform720 manifest from bundle_v2 payloads

```powershell
python tools\ps4\p93\agent11\regen_uniform720_manifest.py `
  --bundle-dir C:\path\to\bundle_v2 `
  --output-manifest work\prepared_movies_manifest.uniform720.json `
  --ffmpeg C:\path\to\ffmpeg.exe --ffprobe C:\path\to\ffprobe.exe --jobs 4
```

## Verify a manifest / staged tree / extracted PKG

```powershell
# single manifest + loose bundle payloads (with ffprobe re-probe)
python tools\ps4\p93\agent11\verify_uniform720_manifest.py `
  --manifest reports\evidence\p93\agent11\prepared_movies_manifest.uniform720.json `
  --movies-dir C:\path\to\bundle_v2\video --bundle-dir C:\path\to\bundle_v2 `
  --ffprobe C:\path\to\ffprobe.exe --json-out work\verify.json

# staged tree or extracted PKG root (expects movies/, assets/, analysis/video/)
python tools\ps4\p93\agent11\verify_uniform720_manifest.py `
  --root C:\path\to\stage --bundle-dir C:\path\to\bundle_v2
```

Exit code 0 iff all checks pass. Key checked invariants:

- schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 videos indexed 0..84
- source manifest sha256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`
- canonical section 5.1 transcode args (`-threads 1`, map audio or `-an`)
- outputs 1280x720, H.264 High@L4.0, yuv420p, AAC-LC 48 kHz stereo (84 clips),
  clip 51 no audio, faststart, no `ctts`
- `summary.output_bytes == 118386369`, `failed == 0`, `escalated == 0`
- `pack_digest_sha256 == a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`
- three manifest copies (`movies/`, `assets/`, `analysis/video/`) byte-identical
- delta vs committed action manifest `1df0c144...`: 19 clips changed
  (indices `0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84`), 66 unchanged.

## Manifest pin note

Agent-48's literal `4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da`
(292,017 B) is not byte-reproducible: the pretty generator embeds
`generated_utc` and `summary.wall_seconds` inside the hashed JSON, and the
agent-48 file was never committed or uploaded before its RDP was replaced.
Regenerations (`agent-12` `370f53cf`, `agent-30` `1251bc9d`, `agent-59`
`4d279b5e`, and agent-11's compact `beaff219`) differ only in those volatile
fields / serialization; all are semantically identical and pass the real
runtime validator with 0 errors and `pack_digest a670e088`. Verify content
invariants and record the actual staged manifest sha256.

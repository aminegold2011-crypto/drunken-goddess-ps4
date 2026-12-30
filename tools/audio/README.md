# Audio extraction pipeline (task e03)

Clean-room pipeline that extracts and decodes every audio SoundWave shipped in
the original Windows UE5 build (`PUKEY_GODDESS_SHOT_TRICK-Windows.{utoc,ucas}`)
and emits a deterministic WAV tree plus `analysis/audio/extracted_manifest.json`.

## Source format (confirmed on the original build)

- Game audio lives in `/Game/Bacchus/Audio/` (`BGM`, `SE`, `Voice`, `ME`,
  `VoiceEffect`, `Attenuation` and root `SC_*`/`SMix_*` assets).
- Every audio-bearing SoundWave has a `.uasset` (with an `ABEU` v1 header:
  channels, sample rate, frame count, max packet bytes, and a chunk table) and a
  `.ubulk` containing `SEEK` chunks (15-byte header + `entries` x u16 packet-size
  table + `0x9999`-sync BINKA packets, with optional `0xFFFF` extended final
  packet header carrying `payload_size, valid_samples`).
- Codec is Unreal's **BINKA** (Bink Audio 2) variant; there are no WEM/CRI,
  OGG, OPUS, ADPCM, RADA or PCM audio assets in the game tree.
- 16 `/Game/Bacchus/Audio/` `.uasset`s are metadata-only (SoundCues,
  SoundClasses, SoundMix, SoundAttenuation, VoiceEffect) and carry no audio.
- 8 `Engine/Content/VREditor/Sounds/UI` SoundWaves are editor-only; they are
  decoded too and labelled `EditorUI` / `in_game_audio: false` in the manifest.
- `SE/Footstep_Outside` ships its identical SEEK chunk twice in the `.ubulk`
  (two exports); the pipeline decodes the chunk once and trims to the `ABEU`
  frame count.

## Prerequisites

1. **Oodle decompressor DLL** (not committed; no proprietary binary is
   redistributed). Pass either:
   - a full Oodle runtime DLL exporting `OodleLZ_Decompress`, or
   - an open-source [powzix/ooz](https://github.com/powzix/ooz) build exporting
     `ooz_decompress` (used for this task's run).
   Supply it via `--oodle-dll PATH`, or env `DG_OODLE_DLL` / `DG_OOZ_DLL`.
2. **BINKA decoder DLL**: build from the vendored vgmstream sources in
   `tools/audio/binka/`:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File tools\audio\build_binka.ps1
   ```
   (or `sh tools/audio/build_binka.sh`). Output: `tools/audio/_build/binka.dll`.
3. Original game files extracted at `C:\dgps4-cache\original\...` (override with
   `--utoc`/`--ucas`).

## Run

```powershell
python tools\audio\extract_audio.py ^
    --oodle-dll C:\path\to\ooz.dll ^
    --binka-dll tools\audio\_build\binka.dll ^
    --out-dir C:\dgps4-cache\analysis\audio\decoded ^
    --manifest analysis\audio\extracted_manifest.json
```

- Output WAVs: `C:\dgps4-cache\analysis\audio\decoded\<Category>\<asset>.wav`
  (RIFF/WAVE, PCM signed 16-bit little-endian, native sample rate/channels,
  44-byte header). WAVs are git-ignored and never committed.
- Manifest: `analysis/audio/extracted_manifest.json` (schema
  `dgps4.audio-extraction.v1`) with per-asset `path`, `source_asset`,
  `output_name`, `duration`, `sha256`, `frames`, `sample_rate`, `channels`,
  `bytes` and BINKA chunk/packet metadata; plus summary/category counts,
  source hashes and metadata-only asset list.
- The script is deterministic: two runs produce byte-identical WAVs.
- `--verify-source-hashes` additionally verifies IoStore BLAKE3 meta hashes
  (slow pure-Python hashing; off by default).
- `--clean` removes old `*.wav` under `--out-dir` before writing; without it,
  unexpected existing WAVs are listed in `extraction.stale_wav_files_in_out_dir`.

## Verify outputs

```powershell
python tools\audio\verify_audio.py --stats
```

Checks manifest schema/summary consistency, every WAV's header/size/sha256,
missing/extra files, and (with `--stats`) peak/RMS/clipping/all-zero waveform
statistics.

## Runtime format recommendation

The PS4 target has no Bink Audio decoder. Ship the decoded **PCM16 WAV** files
directly (PS4 audio out is natively 48 kHz; only `SE/YourMemoOpen` is 44.1 kHz)
or transcode offline to OGG Vorbis/Opus/AT9 if the ~990 MB PCM footprint matters
(BGM accounts for ~567 MB). Do not plan on decoding BINKA at runtime.

Runtime packaging (task `x02`) strips the WAV headers into raw PCM s16le
payloads under `C:\dgps4-cache\analysis\audio\runtime` and emits
`analysis/audio/audio_fragment.json`; see
[`docs/audio/audio_conversion.md`](../../docs/audio/audio_conversion.md) and
`tools/assets/convert_audio.py`.

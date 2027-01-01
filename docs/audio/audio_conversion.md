# Runtime audio conversion (task x02)

Status: implemented and verified on the decoded game audio inventory
(890 / 890 in-game SoundWaves), with the resulting fragment validated
end-to-end by `tools/assets/build_manifest.py --verify` on real PCM payloads.
No PS4 hardware playback was performed in this task.

- Converter: `tools/assets/convert_audio.py`
- Committed fragment: `analysis/audio/audio_fragment.json`
  (`dg.asset-fragment/1`, 509,104 bytes, SHA-256
  `aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85`)
- Committed tests: `tests/assets/test_convert_audio.py`
- Runtime payloads (cache only, never committed):
  `C:\dgps4-cache\analysis\audio\runtime\audio\<cat>\<name>.pcm`
  (890 raw PCM s16le files, 988,820,236 bytes). This path is the fragment's
  `source_root`; the builder can point elsewhere with `--source-root DIR`.

## 1. Inputs

| Input | Location | SHA-256 / notes |
| --- | --- | --- |
| e03 extraction manifest | `analysis/audio/extracted_manifest.json` | 1,373,649 B, `98be0fcbc164a33def8f56c90825a4c98d49283e7be71932db16ae6b793446d0`; schema `dgps4.audio-extraction.v1`; 898 decoded WAV records (890 in-game + 8 editor-only `EditorUI`), 16 metadata-only uassets |
| Decoded WAVs | `C:\dgps4-cache\analysis\audio\decoded\<Category>\<asset>.wav` | 898 files, 990,381,320 B; verified 898/898 SHA-256 against the e03 manifest with `python tools\audio\verify_audio.py --stats` |
| Cue manifest (g05, default) | `data/audio/audio_cue_manifest.json` | 125,487 B, `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3`; schema `dgps4.audio_cue_manifest/v1`; 890 playable wave asset IDs with `cat`, `fam`, `prio`, `flags` |
| Cue table (b12, also accepted via `--cue-manifest`/`--cues`) | `analysis/audio/audio_cues.json` | 1,830,326 B, `33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa`; schema `dgps4.audio_cues/v1`; 890 `kind: "sound_wave"` assets + sound cues/controls |

The converter joins the two manifests by asset ID
`<lowercase category>/<original asset name>` (for example `bgm/bgm010`,
`se/ExpGauge_Loop`, `voice/BATTLE_TRICK_PUKEYKISS_000`). All 890 in-game WAVs
map 1:1 to the 890 playable assets in both cue inputs; there are 0 missing and
0 extra assets. Both cue inputs produce identical fragment entries and notes
(verified on the real inventory).

## 2. Conversion rules

1. **Validation before conversion.** For every in-game asset the converter
   reads the decoded WAV path from the e03 manifest (`path`, including the four
   nested `SE/Footstep/...` files), checks file size and SHA-256 against the
   manifest, parses the RIFF/WAVE chunks, and verifies that the header's sample
   rate, channel count and frame count match the manifest. Normalized duration,
   `frames * 1000 / sample_rate`, is also cross-checked when present.
2. **WAV requirements.** RIFF/WAVE, PCM format tag 1, signed 16-bit little
   endian, `block_align = channels * 2`, `byte_rate = sample_rate * block_align`,
   8,000..192,000 Hz, 1..8 channels, non-empty data, data size a multiple of
   `block_align`. Unknown chunks are skipped (including odd-size padding);
   duplicate `fmt `/`data` chunks, truncated files and non-PCM/non-16-bit files
   are rejected.
3. **Payload format.** The `data` chunk is copied verbatim (no resampling,
   sample-format conversion, normalization, trimming, gain or fades) to
   `<out-dir>/audio/<cat>/<name>.pcm`. For the canonical 44-byte e03 WAVs this
   strips exactly the 44-byte header: 890 WAVs of 988,859,396 bytes become
   988,820,236 raw PCM bytes (39,160 header bytes removed).
4. **Native sample rate and channels are preserved** as required by x02:
   - 889 game assets are 48,000 Hz; 1 asset is 44,100 Hz stereo:
     `SE/YourMemoOpen` (23,800 frames, 2 channels, 95,200 PCM bytes,
     `duration_ms: 540`).
   - 191 game assets are stereo (all 31 BGM, all 144 SE, 10 Voice, all 6 ME);
     699 Voice assets are mono. Total 890.
   - `SE/YourMemoOpen` keeps `sample_rate: 44100` / `channels: 2` in the
     fragment so the runtime loader must handle 44.1 kHz on that one SE (or a
     future offline resample task can normalize it to 48 kHz). See section 8.
5. **Deterministic output.** Entries are sorted by logical path; JSON is
   pretty-printed with `indent=2`, `ensure_ascii=True` and a trailing newline.
   `generated_utc` is omitted unless passed explicitly. Payload files are
   written atomically (temp file + replace). Two full runs over the real
   inventory produced a byte-identical fragment and payload tree
   (`ed7ae03839d0b7e5cb2bdb1ea36406a220e6d98536c7823853d701f27bc23076`
   over sorted `path + NUL + sha256(payload)` records). Re-running leaves no
   stale PCM files; `--clean` removes stale `*.pcm` paths not in the current
   plan and prunes empty directories.
6. **Hard budget guard.** The converter refuses to emit a fragment when total
   raw PCM exceeds `--total-budget-bytes` (default 2,684,354,560 = 2.5 GiB) or
   any entry exceeds the dgpack 1 GiB per-entry raw cap.

## 3. Logical paths, cue mapping and loop flags

- **Path scheme:** `audio/<category>/<asset name lowercased>`, for example:

  | g05/b12 asset ID | Fragment logical path | Payload under `runtime/` |
  | --- | --- | --- |
  | `bgm/bgm010` | `audio/bgm/bgm010` | `audio/bgm/bgm010.pcm` |
  | `bgm/bgm020-1` | `audio/bgm/bgm020-1` | `audio/bgm/bgm020-1.pcm` |
  | `se/ExpGauge_Loop` | `audio/se/expgauge_loop` | `audio/se/expgauge_loop.pcm` |
  | `se/YourMemoOpen` | `audio/se/yourmemoopen` | `audio/se/yourmemoopen.pcm` |
  | `se/Footstep_Bar_L` | `audio/se/footstep_bar_l` | `audio/se/footstep_bar_l.pcm` |
  | `se/BATTLE_TRICK_PUKEYKISS_000` | `audio/se/battle_trick_pukeykiss_000` | `audio/se/battle_trick_pukeykiss_000.pcm` |
  | `voice/BATTLE_TRICK_PUKEYKISS_000` | `audio/voice/battle_trick_pukeykiss_000` | `audio/voice/battle_trick_pukeykiss_000.pcm` |
  | `voice/PAST_000_020` | `audio/voice/past_000_020` | `audio/voice/past_000_020.pcm` |
  | `me/me001` | `audio/me/me001` | `audio/me/me001.pcm` |

  All paths satisfy the `dg.asset-manifest/1` canonical rules: 890 unique
  lowercase paths, max path length 42 characters
  (`audio/voice/battle_trick_demonblessing_030`), max segment 31 characters.
- **Name collisions:** four waves share a name between `SE/` and `Voice/`
  (`BATTLE_TRICK_PUKEYKISS_000/010/020/030`). Category-qualified asset IDs and
  paths keep them distinct (`audio/se/battle_trick_pukeykiss_*` vs
  `audio/voice/battle_trick_pukeykiss_*`). Case-insensitive duplicates within
  one category are rejected.
- **Reverse mapping / cue IDs:** the fragment `note` field stores
  `asset_id=<category>/<original case name>` for every entry. Note that the
  manifest builder does not copy fragment `note` into `dg.asset-manifest/1`;
  runtimes can reconstruct the exact original asset ID by looking up the
  path against `data/audio/audio_cue_manifest.json` keys lowercased, or by
  keeping a small runtime map generated from the cue manifest. `SC_*`/`CS_*`
  cue graphs remain in g05/b12; no cue data was modified by x02.
- **Loop flags:** `meta.loop` is `true` for exactly 33 assets: all 31 BGM
  tracks plus `se/ExpGauge_Loop` and `se/SoulAura_Loop`. ME, Voice and all
  other SE are `false`. Loops are whole-clip loops (the schema has no loop
  point fields); the runtime wraps at end of clip in the mixer/stream cursor.
  All 33 loop assets are one of: 31 BGM (stream) + 2 SE (ondemand).
- **Priorities:** g05/b12 extraction tiers map to the manifest 0..255 scale
  (lower = more urgent; boot 0-31, menu 32-127, gameplay 128-255):

  | Tier | Priority | Assets | Raw PCM bytes |
  | --- | --- | --- | --- |
  | P0 | 16 | 108 | 452,742,900 |
  | P1 | 64 | 73 | 178,667,444 |
  | P2 | 160 | 698 | 351,621,278 |
  | P3 | 224 | 11 | 5,788,614 |

- **Fragment entry shape** (fields accepted by `build_manifest.py`):
  `path`, `type: "audio"`, `format: "pcm_s16le"`, `source` (relative payload
  path), `residency`, `priority`, `chunk_size` (stream entries only,
  65,536), `codec: "none"`, `sha256` and `raw_size` of the raw PCM payload
  (verified by the builder), `meta` with `sample_rate`, `channels`,
  `sample_format: "s16le"`, `duration_ms` (rounded half-up to nearest ms,
  minimum 1), `loop`, and `note`. Alignment is left to builder defaults:
  4,096 for stream entries and 256 for ondemand entries.

## 4. Residency and BGM streaming plan

Policy implemented in `residency_for()` and documented in
`tools/assets/convert_audio.py`:

| Class | Rule | Entries | Raw PCM bytes | Residency |
| --- | --- | --- | --- | --- |
| BGM | always stream | 31 | 566,938,200 | `stream` |
| Voice | `duration > 10 s` OR `raw_size > 1.5 MiB` (1,572,864 B) | 42 | 52,580,650 | `stream` |
| Voice | remainder | 667 | 304,829,242 | `ondemand` |
| SE | all | 144 | 59,413,116 | `ondemand` |
| ME | all | 6 | 5,059,028 | `ondemand` |
| **Total** | | **890** | **988,820,236** | 73 stream / 817 ondemand |

- **BGM (31 tracks, 566,938,200 B = 94.7% of stream bytes, 57.3% of all raw
  PCM):** all 31 are 48 kHz stereo, 141,734,550 frames total (2,952.803 s =
  49 min 12.8 s), track durations 60.923 s (`bgm150_2`) to 141.818 s
  (`bgm160`, also the largest entry at 27,229,092 B). Every BGM entry is
  `residency: "stream"` with `chunk_size: 65536` (64 KiB) and never requires a
  whole-clip allocation: at 48 kHz stereo, 65,536 B is 16,384 frames
  (341.3 ms), for example 32 mixer blocks of 512 frames / 2,048 B.
- **Long Voice (42 entries, 52,580,650 B, 488.93 s, 5 stereo):** streamed with
  the same `chunk_size: 65536` so a single long line never needs a whole-clip
  on-demand buffer. This follows `docs/ps4/audio_backend.md` section 5.4
  ("long voice lines above a configurable threshold (e.g. > 10 s or > 1.5 MiB)
  use the same streaming slot mechanism"). Boundary is strict `>`: exactly
  10 s and/or exactly 1.5 MiB stays ondemand. The largest ondemand Voice clip
  is 9,998 ms / 1,077,912 B.
- **Short Voice, SE, ME (817 entries, 369,301,386 B):** `ondemand`; loaded
  whole from the pack on first use. Largest SE entry is 2,352,000 B
  (`BATTLE_TRICK_PUKEYKISS_*`, 12.25 s stereo) and the smallest is 9,180 B;
  ME entries are 576,000..960,000 B.
- **Chunk-size rationale:** 65,536 B is a 4096-aligned power of two within the
  builder/schema range (4,096..16,777,216), larger than the 8,192-byte loader
  read unit in `docs/ps4/audio_backend.md` section 5.4 (one pack chunk feeds
  eight ring chunks; the 4-chunk ring holds 32 KiB per stream slot, 128 KiB for
  2 BGM + 2 Voice slots), and small enough that double-buffered pack reads need
  only 128 KiB per active stream (512 KiB worst case for four stream slots).
  The runtime ring/sub-chunking is independent of this manifest read-ahead
  hint; adjust `STREAM_CHUNK_SIZE` in the converter and rebuild the fragment
  if hardware profiling (`c12`) favors 131,072 B.

## 5. Pack layout and size budgets (measured via builder `--verify`)

Command used (scratch output, payloads from cache):

```powershell
python tools\assets\build_manifest.py `
  --fragment analysis\audio\audio_fragment.json `
  --out C:\Users\RDP\AppData\Local\Temp\opencode\x02_frag_check\manifest.json `
  --build-id x02-check --generated-utc 2026-12-29T00:00:00Z --verify --json
```

Result: `verified: true`, 890 entries, 0 duplicates removed, 4 packs,
`total_bytes: 990,267,132`, manifest 363,542 B, manifest SHA-256
`b4f3b28f049f70c05efe9153bc4fd5a0e6f4c7ff4f373da4244446ed594c9533`.
`tools/ps4/validate_asset_manifest.py ... --root ... --verify-payloads`
also passed (`payloads=verified`, `validator=builtin-only`; the optional
`jsonschema` package is not installed in this environment).

| Pack | Entries | Pack bytes (stored = raw) | Alignment | Padding | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `audio` (ME) | 6 | 5,059,540 | 256 | 60 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` |
| `audio_bgm` | 31 | 566,989,288 | 4,096 | 48,992 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` |
| `audio_se` | 144 | 59,436,256 | 256 | 12,791 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` |
| `audio_voice` | 709 | 358,782,048 | 4,096 | 1,314,565 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` |
| **Total** | **890** | **990,267,132** | | **1,376,408** | |

- **Raw budget:** 988,820,236 B = 943.01 MiB (988.82 MB) raw PCM from
  890 WAVs (988,859,396 B source; 39,160 header bytes stripped). One entry is
  27,229,092 B (`audio/bgm/bgm160`), far below the 1 GiB per-entry cap.
- **Stored / "compressed" budget:** all 890 entries use `codec: "none"` and
  are stored verbatim (audio is not zlib-eligible in the builder, and stream
  entries require `codec: "none"`). Stored payload bytes therefore equal raw
  PCM bytes; pack alignment, index and header overhead adds 1,446,896 B
  (+0.146%). Total pack bytes 990,267,132 B = 944.39 MiB.
- **Budget ceiling:** total 990,267,132 B against the 2.5 GiB
  (2,684,354,560 B) pipeline budget leaves 1,694,087,428 B (~1.58 GiB)
  headroom; raw headroom is 1,695,534,324 B. No pack group exceeds the
  1.5 GiB split threshold (largest is `audio_bgm` at 566,989,288 B), so no
  split is needed and only the 4 packs above are produced.
- **Compression option (not used):** `docs/ps4/audio_backend.md` section 6.2
  notes Ogg Vorbis via `stb_vorbis` for BGM/long voice if package size matters
  (BGM alone is ~567 MB raw). The current pipeline has no Ogg encoder and x02
  targets the d06-primary PCM s16le format for deterministic bit-exact mixing
  with zero runtime codec risk; the measured 944 MiB total is well inside the
  budget. If a later task adds Ogg, it should update the fragment entries to
  `format: "ogg_vorbis"`, `sample_format: "vorbis"` (plus optional
  `bitrate_kbps`) and re-pack; no schema change would be needed.

## 6. Excluded assets

- **8 editor-only `EditorUI` WAVs** (`in_game_audio: false` in the e03
  manifest, from `Engine/Content/VREditor/Sounds/UI` in the original build)
  are not converted, not written as PCM payloads and not listed in the
  fragment. Their decoded WAVs remain untouched in the cache.

  | WAV | WAV bytes | Frames (48 kHz stereo) |
  | --- | --- | --- |
  | `UI_Drop_Item_From_ContentBrowser.wav` | 196,820 | 49,194 |
  | `UI_Gizmo_Handle_Clicked.wav` | 194,620 | 48,644 |
  | `UI_Object_PickUp.wav` | 163,288 | 40,811 |
  | `UI_Object_Snaps_To_Another_Actor.wav` | 205,632 | 51,397 |
  | `UI_Object_Snaps_To_Grid.wav` | 219,908 | 54,966 |
  | `UI_Scaling_Down.wav` | 180,896 | 45,213 |
  | `UI_Scaling_Up.wav` | 166,140 | 41,524 |
  | `UI_Selection_Changes.wav` | 194,620 | 48,644 |
  | **Total: 8** | **1,521,924** | **380,393 (7.925 s)** |

  Excluded raw PCM would have been 1,521,572 B (8 x 44 B headers); it is not
  part of the 988,820,236 B runtime total or the fragment.
- **16 metadata-only uassets** (SoundClass `SC_Master`/`SC_BGM`/`SC_SE`/
  `SC_Voice`, `SMix_UserSettings`, two BGM SoundCues, three SE SoundCues,
  `SA_Seach_Soul`, five VoiceEffect presets) carry no decodable waveform;
  `converted: 0` payloads from them, only counted in summary
  (`metadata_only_assets: 16`).

## 7. Reproduce commands

Prerequisite: e03 decoded WAVs + `analysis/audio/extracted_manifest.json`
(extract with `tools/audio/extract_audio.py` using the Oodle/BINKA DLLs from
the original cache if `C:\dgps4-cache\analysis\audio\decoded` is empty; the
existing tree was verified 898/898 SHA-256 against the manifest with
`python tools\audio\verify_audio.py --stats`).

```powershell
# 1. Convert all 890 in-game WAVs -> raw PCM + committed fragment (defaults)
python tools\assets\convert_audio.py

# Explicit paths (any host; override source_root for a non-Windows cache path)
python tools\assets\convert_audio.py `
  --decoded-dir C:\dgps4-cache\analysis\audio\decoded `
  --out-dir C:\dgps4-cache\analysis\audio\runtime `
  --manifest analysis\audio\extracted_manifest.json `
  --cue-manifest data\audio\audio_cue_manifest.json `
  --fragment analysis\audio\audio_fragment.json --clean --json

# b12 raw cue table is accepted identically (auto-detected by schema)
python tools\assets\convert_audio.py --cues analysis\audio\audio_cues.json --json

# 2. Unit + synthetic build_manifest integration tests
python tests\assets\test_convert_audio.py -v
python -m unittest discover -s tests/assets -p "test_convert_audio.py" -v

# 3. Validate the committed fragment end-to-end on the real cache payloads
python tools\assets\build_manifest.py `
  --fragment analysis\audio\audio_fragment.json `
  --out C:\Users\RDP\AppData\Local\Temp\opencode\x02_frag_check\manifest.json `
  --verify --json

# Optional standalone validator on the same tree
python tools\ps4\validate_asset_manifest.py `
  C:\Users\RDP\AppData\Local\Temp\opencode\x02_frag_check\manifest.json `
  --root C:\Users\RDP\AppData\Local\Temp\opencode\x02_frag_check --verify-payloads
```

Cross-host note: the committed fragment's `source_root` is
`C:/dgps4-cache/analysis/audio/runtime`. On Linux/CI where payloads live under
another path, pass `--source-root /path/to/runtime` to
`build_manifest.py`, or regenerate the fragment with
`convert_audio.py --out-dir /path/to/runtime`.

## 8. Handoff / integration notes

- **Runtime lookup:** use `analysis/audio/audio_fragment.json` as metadata
  input to the combined manifest build; payloads are raw interleaved s16le
  with no header, so frame count is
  `raw_size / (channels * 2)` and playback uses `meta.sample_rate`,
  `meta.channels`, `meta.duration_ms`, `meta.loop`. The manifest builder copies
  `meta`, `residency`, `priority`, `chunk_size`, `codec`, `size`, `raw_size`,
  `offset` and `sha256` into `dg.asset-manifest/1` (fragment `note` is
  informational only).
- **44.1 kHz exception:** `audio/se/yourmemoopen` (95,200 B, stereo, 540 ms)
  is the only non-48 kHz asset. The converter preserved its native rate per
  the x02 brief; the runtime audio loader should resample this single clip to
  48 kHz when loading (or a follow-up conversion change can resample it
  offline if the runtime cannot accept 44.1 kHz SE).
- **g05 snapshot note:** `data/audio/audio_cue_manifest.json` still carries
  g05's `unresolved.pending_conversion` block (`converted: 0, pending: 890`)
  from before x02 existed. x02 did not edit g05's generated file; all 890
  assets are now converted and present in the fragment/payload tree. Cue
  playlists and `SC_*`/`CS_*` mapping remain consumed from g05/b12.
- **PS4 hardware verification:** none performed here; the manifest-specified
  chunk size/alignment and budgets are host-validated. Hardware streaming
  behavior and decode/mix memory remain `c12` test items per
  `docs/ps4/audio_backend.md`.
- **Possible follow-ups:** refresh g05 pending-conversion status; offline
  resample `SE/YourMemoOpen` if required by the runtime; optional Ogg Vorbis
  transcode for BGM/long Voice if distribution size needs shrinking.

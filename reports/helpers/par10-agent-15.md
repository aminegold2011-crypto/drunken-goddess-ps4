# par10 / P10-B — Decode/playback tests (14-cue trace) vs original decoded audio

Helper: agent-15 (row P10-B). Candidate pinned: `agent-2/p95` @
`2c594427ecd8ce812937b0572227aa940326d69` (`p95 owner: refreshed final evidence
bundle from candidate 4bf6eace ...`, 2027-01-01 01:51:16 +0000), detached
worktree `C:\dgps4-a15\work\wt_par10` (clean at pin).

## Summary

**Verdict: HOST PASS for original-decode/catalog/pack parity and host
decode/playback tests; MISMATCH/GAP for EventScript→AudioService wiring and
PlayBGM fade-time mapping; BLOCKED for movie AAC audio sync on this RDP
(FFmpeg absent) and for all PS4 hardware audio (console-PENDING).**

What was proven with real commands and original files:

- Re-extracted all original audio directly from the shipped IoStore pair
  (`PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas`) with BLAKE3 source-hash
  verification: **898/898 assets decoded, 0 failures, 990,381,320 WAV bytes**
  (890 in-game + 8 EditorUI). All 898 per-asset records
  (`sha256`, `bytes`, `frames`, `sample_rate`, `channels`, `duration`,
  `source_asset`, BINKA metadata) are **identical** to committed
  `analysis/audio/extracted_manifest.json` (0 field mismatches).
- All **890/890** in-game WAV PCM payloads have sha256 **equal** to
  `data/audio/audio_catalog.json` and to the `bundle-uniform720-v1` release
  pack manifest (`C:\dgps4-cache\host_av\manifest.json` audio entries):
  **0 mismatches, 988,820,236 PCM bytes**. The port's packed audio is the
  original decoded PCM bit-for-bit.
- Re-ran the x02 converter (`tools/assets/convert_audio.py`) on the fresh
  decode: produced 890-entry fragment with **0 entry diffs** vs committed
  `analysis/audio/audio_fragment.json` (`aa328659…`), only `source_root`
  differs (scratch output dir).
- The p20 **14 audio cue records** (5 `play` BGM + 9 `one_shot` SE/ME, 5
  scripts, 11 distinct cues) are **identical** in the committed trace and in a
  fresh `dg_playthrough` run of the pinned candidate, and every cue resolves
  to a real original-identical stereo 48 kHz s16le asset present in the staged
  packs (metadata: frames/duration/channels/rate/loop all consistent).
- Built and ran host audio/AV tests at the pin: 7 executables, **all exit 0**
  (`dg_audio_tests` 147,751 checks, `dg_audio_cue_tests` 6,351,
  `dg_audio_service_tests` 3,265, `dg_avsync_tests` 2,268,
  `dg_ps4_audio_runtime_tests` 5,730, `dg_ps4_audio_out_tests` 26,867,
  `dg_host_av_tests` 91 with 3 FFmpeg-only SKIPs; 0 failures everywhere) plus
  real-pack CLI runs (`cues`: 10/10 commands applied, 5/5 plays, 0 failures,
  duck 0.398→1.0, deterministic WAV `d249bd0c…`; `bgm-loop`: 62 s over a
  60.923 s track, still active, tail peak 0.151952).

Open gaps (details in Findings §4): (M1) EventScript `play_bgm`/`play_se`
events are recorded by `RuntimeAudioService` but never bridged to
`dg::audio::AudioService`/`AppAudio`; (M2) recovered PlayBGM
`FadeInTime`/`FadeOutTime` (1.0 s default, 1.0 s and 2.0 s in the trace
scripts) are not mapped — the port mix defaults are 100 ms fade-in / 400 ms
crossfade; (M3) committed p20 golden trace (`8b579471…`, 732 records) is stale
vs the pinned candidate (fresh `47417b66…`, 733 records) although the 14 audio
records are unchanged; (B1) FFmpeg/FFprobe are not installed on this RDP, so
movie AAC decode and A/V sync tests skipped; (B2) no PS4 hardware audio run
(host-side fake/PS4 API tests only) — **console-PENDING**.

## Findings

### 1. Original decode → WAV → port pack parity (P10-B format/output)

Original inputs observed on disk (hashes recomputed):

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| `...\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `...\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `...\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |

Fresh extraction (local DLLs built this session, not committed):

- `tools\audio\_build\binka.dll` 154,112 B sha256
  `e4d53525ae87c06d9dba6a546b7d231644fa58981a8da70e3f7d6a417b0601e1`
- `ooz.dll` (powzix/ooz Kraken `ooz_decompress`, built at
  `work\ooz_src\ooz.dll`) 275,525 B sha256
  `e383a42dd5da0c61693d965dc82da8bccc6d361bf41aee62e15a58ec15025376`
- Command:
  `python tools\audio\extract_audio.py --oodle-dll
  C:\dgps4-a15\work\ooz_src\ooz.dll --binka-dll
  C:\dgps4-a15\work\wt_par10\tools\audio\_build\binka.dll --out-dir
  C:\dgps4-cache\analysis\audio\decoded --manifest
  C:\dgps4-a15\work\par10_a15_extracted_manifest.json --verify-source-hashes
  --clean` → exit 0, 898/898 in 335.3 s (slow pure-Python BLAKE3 source
  verification), `6937.062 s audio, 990381320 WAV bytes, 0 failures`; per
  category: BGM 31, EditorUI 8, ME 6, SE 144 (143 @48k + 1 @44.1k), Voice 709
  (699 mono + 10 stereo).
- Fresh manifest bytes: working tree 1,373,650 B (CRLF) sha256
  `4f3e864e3c0f7fc3692c78a4fba68fbe25e746131608d3672a4e4a72b11d2f90`;
  LF-normalized 1,339,187 B sha256
  `d242a201f1c4a5b34bff0d1086e39167f23cea04faaa916136aa14676dead3a0`.
  Committed candidate `analysis/audio/extracted_manifest.json` is LF
  1,339,186 B sha256 `3405774243b7f710d3a3422bc79e74a9ed5ad9f09a00537a8181a75a3eb905ab`
  (the e03 report's `98be0fcb…` is the CRLF working-tree form of the same
  file, reproduced as 1,373,649 B sha
  `98be0fcbc164a33def8f56c90825a4c98d49283e7be71932db16ae6b793446d0`).
  Fresh vs committed differ only in `generated_utc`, `elapsed_seconds`, and
  `tool_versions` DLL hashes (all 898 asset records, `summary`,
  `metadata_only_assets`, `source` are byte-equal as JSON data; 0 field
  diffs).
- `python tools\audio\verify_audio.py --decoded-dir
  C:\dgps4-cache\analysis\audio\decoded --manifest
  C:\dgps4-a15\work\par10_a15_extracted_manifest.json --stats` → exit 0:
  `sha256 matched: 898/898`, 0 missing/extra, `peak=32768, global RMS=3043.323
  LSB, clipped samples=834 in 248 files, all-zero files=0`.

Cross-check original decoded PCM vs port artifacts (custom Python over all
890 in-game assets, output log
`C:\dgps4-a15\work\par10_a15_pcm_vs_catalog.txt`):

- Strip 44-byte WAV header, sha256 the `data` chunk: `game assets checked 890
  payload bytes 988820236 mismatches 0 catalog_uncovered 0`.
- Every record satisfies `payload_sha256 == audio_catalog[asset].sha256 ==
  host_av/manifest.json[registry_path].sha256`, `payload_len == raw_size ==
  pack_entry.size`, `frames*channels*2 == payload_len`, and catalog `meta`
  equals pack-entry `meta`.
- `catalog entries 890 pack audio entries 890 catalog vs pack manifest
  mismatches: 0 []`.
- `convert_audio.py` rerun against the fresh decoded tree + fresh manifest
  (`--out-dir C:\dgps4-a15\work\par10_a15_runtime --fragment
  C:\dgps4-a15\work\par10_a15_audio_fragment.json --clean --json`): exit 0,
  890 entries, raw 988,820,236 B, packs audio 5 / audio_se 144 / audio_bgm 31 /
  audio_voice 709; fragment entries identical to committed
  `analysis/audio/audio_fragment.json` (`aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85`,
  509,104 B) with 0 entry/path diffs (only `source_root` differs).

Staged release packs (`tools/host_av/prepare_host_av_cache.py --cache-dir
C:\dgps4-cache\host_av --release bundle-uniform720-v1 ...`, JSON `verified:
true, errors: []`):

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `packs/audio.dgpack` | 5,059,540 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` |
| `packs/audio_se.dgpack` | 59,436,256 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` |
| `packs/audio_bgm.dgpack` | 566,989,288 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` |
| `packs/audio_voice.dgpack` | 358,782,048 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` |
| `video/movie_00.mp4` (staged only so `hostAvCacheLooksUsable` accepts the cache; not played) | 129,552 | `2d677fa41f4a842f33502b3148766037e22ea1be4867f6e41b6a7b8b89925275` |

### 2. 14-cue trace verification

- `python tools\parity\p20_build_av_cue_table.py --check` → `OK
  analysis\parity\p20_av_cue_table.json sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052
  bytes=25213` (50 scripts, 109 entries: 27 PlayBGM + 82 PlaySE, 0 unresolved
  skipped).
- Committed `analysis\parity\p20_full_playthrough.trace.jsonl`: 99,102 B
  sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  732 records, **14 `audio` records**; matches committed golden
  `p20_trace_golden.json` (`48d78693…`) — `p20_trace_tool.py validate` exit 0,
  `check-golden` PASS (`trace_sha256=8b579471… bytes=99102 records=732`).
- Fresh candidate run (`dg_playthrough.exe --repo-root ... --out
  C:\dgps4-a15\work\par10_a15_pt ...`) → exit 0, `ok=1 records=733
  body_records=731 final_tick=2674 sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`;
  counters `audio_cue_records=14, audio_cue_bgm=5, audio_cue_one_shot=9,
  audio_cue_scripts=5`. `p20_trace_tool.py validate` exit 0.
- **All 14 audio records are identical** between committed and fresh traces
  (same tick/action/channel/cue/loop/volume, same order). Fresh trace has one
  additional `event` record (`level_runtime` tick 2571; 558 vs 557 events);
  all other type counts equal. `check-golden` against the fresh trace fails
  (`ERROR trace_sha256/bytes/records/record_counts/save_load`) because the
  committed golden pins the older trace — recorded as M3 (p20 freshness, not
  an audio-content difference).
- The 14 records map to 11 distinct real cues (all resolve in
  `audio_cue_manifest.json` assets, `audio_catalog.json`, and staged pack
  manifest; `action=play`↔BGM loop true/`flags:["loop"]`,
  `action=one_shot`↔SE/ME loop false; category==channel):

| Cue (asset_id) | Trace tick / action (count) | Frames | Duration | Raw bytes | Payload SHA-256 | Pack |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `bgm/bgm010` | 2571 play | 5,760,000 | 120.000 s | 23,040,000 | `0080e422e130bf2fd0c516f878ba4f75faa77f2e414422226f98e226150371cc` | audio_bgm |
| `bgm/bgm070` | 2571 play | 5,026,910 | 104.727 s | 20,107,640 | `399dc2060bd14c8ba6cf75fcc14d0029bc4e3d01abd61dbbb7655a1187504692` | audio_bgm |
| `se/ArtNext` | 2571 one_shot ×2 | 25,301 | 0.527 s | 101,204 | `e07032f2b4f43c3a1d74caced35ec6c3df59e39222cdb4cc25f41bc0f418001a` | audio_se |
| `se/CloseBarDoor` | 2571 one_shot | 147,000 | 3.063 s | 588,000 | `5ffcdf27812f524d9c9204d463f0129cc7c8e9e1318e8e049205724927a2502d` | audio_se |
| `se/JustLocked` | 2571 one_shot | 59,535 | 1.240 s | 238,140 | `45635ae54750632e36ad6dbbad82d90628c9bcb1b0a3e9a19b84e2ce7a73258d` | audio_se |
| `me/me002` | 2590 one_shot | 184,320 | 3.840 s | 737,280 | `e847e44959c67acdea7e2363c2407b2f559124a80e2916e7020247198e3664ce` | audio |
| `bgm/bgm130` | 2590 play ×2 | 5,214,316 | 108.632 s | 20,857,264 | `e045e5032e8ca1dc33e6e11b41089163a08a9aefa5383c617dd4174d873ca986` | audio_bgm |
| `me/me004` | 2596, 2601 one_shot ×2 | 230,400 | 4.800 s | 921,600 | `180287633989bb8adfbcafcf96af5c3c1df156bc017d06044c8bc375f4e0fcd3` | audio |
| `se/Blackout` | 2596 one_shot | 86,047 | 1.793 s | 344,188 | `48b9a7f1c7042699190a9e0f75acb7383e4206c5e0127a68390660ed4af74357` | audio_se |
| `se/Playerlimit` | 2601 one_shot | 81,000 | 1.688 s | 324,000 | `0659275a6cd834e92cce042a6e8533b069d80e061ac397afebc283a856deb53a` | audio_se |
| `bgm/bgm200` | 2601 play | 4,608,000 | 96.000 s | 18,432,000 | `f7728633b65c7c86ad54da213c848e90d5baee79649c988a539555bef0b55ee3` | audio_bgm |

All 11 are 48,000 Hz / 2 ch / s16le; `frames/rate` matches catalog
`duration_ms` within ±0.5 ms (e.g. `se/ArtNext` 25301/48000 = 527.10 ms →
527; `se/CloseBarDoor` 147000/48000 = 3062.5 ms → 3063).

### 3. Port decode/playback tests and real-pack rendering

Build (clean CMake configure at worktree root):
`cmake -S C:\dgps4-a15\work\wt_par10 -B
C:\dgps4-a15\work\build_par10_a15 -G Ninja -DCMAKE_BUILD_TYPE=Release
-DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++` (exit 0) and `cmake --build ...
--target ...` (exit 0). Tools: g++ 14.2.0 (MinGW-w64), CMake 3.31.6, Ninja
1.13.2, Python 3.12.10.

| Executable | Result | Checks | Failures | Notes |
| --- | --- | ---: | ---: | --- |
| `dg_audio_tests` | 11/11 tests | 147,751 | 0 | format conversion, WAV roundtrip, oneshot/pan, loop & streaming, sample-rate conversion (54), bus routing, int16/clipping, block invariance, offline WAV backend |
| `dg_audio_cue_tests` | 17/17 tests | 6,351 | 0 | CueController manifest/provider/BGM/SE/voice/duck/mixing semantics |
| `dg_audio_service_tests` | 12/12 suites ALL PASS | 3,265 | 0 | includes `real_data` (manifest 890 assets/100 cues, catalog 890, sha pins, mix 48k/2ch, duck 0.398/50/250), catalog validation, provider, rings, BGM/SE/voice suites, PS4 runtime bridge, threaded SPSC |
| `dg_avsync_tests` | pass | 2,268 | 0 | clock, timeline, scheduler, integration, r01 scenario |
| `dg_ps4_audio_runtime_tests` | 10/10 suites | 5,730 | 0 | negotiation, command ring, blocking thread/clock/lifecycle, gain/mute, close-while-blocked, overrun drops, mixer/controller integration, paused start & seek clock |
| `dg_ps4_audio_out_tests` | 10/10 tests | 26,867 | 0 | AudioOut backend stop/close/restart, block-size matrix (18,544 checks), host-side fake backend |
| `dg_host_av_tests` | pass with 3 SKIP | 91 | 0 | cleanly skips synthetic MP4, synthetic tone movie and real-asset A/V tests because FFmpeg/FFprobe are absent on this RDP |

Real-pack CLI (`dg_host_av_cli.exe`, `--repo C:\dgps4-a15\work\wt_par10`,
cache `C:/dgps4-cache/host_av`, pack-sha verification on by default):

- `cues --wav C:\dgps4-a15\work\par10_a15_cues_mix.wav` → exit 0:
  `cue_audio_service=1 total_steps=222 bgm_play_ok=1 bgm_resolved_asset=bgm/bgm150_2
  bgm_active_after_start=1 bgm_active_after_pause=1 peak_bgm_start=0.048784
  peak_bgm_paused=0.000000 peak_bgm_resumed=0.142338 se_play_ok=1
  se_resolved_asset=se/ClickButton peak_se=0.369335 active_se_after_finish=0
  se_loop_play_ok=1 se_loop_active_after_1_1s=1 peak_se_loop_tail=0.366985
  voice_play_ok=1 voice_resolved_asset=voice/BAR_F_NEXTBATTLE_PHASE000_000
  duck_factor_during_voice=0.398000 duck_factor_after_voice=1.000000
  peak_voice_duck=0.149995 bgm2_play_ok=1 bgm2_resolved_asset=bgm/bgm140
  bgm2_slot=B peak_bgm_crossfade=0.155795 bgm_active_after_crossfade=1
  peak_after_stop=0.000000 bgm_active_after_stop=0 max_cue_peak=0.369335
  clipped_output_samples=0 result_ok=10 result_failed=0 events_total=10
  cue_play_ok=5 cue_play_failures=0 cue_asset_unavailable=0
  cue_commands_enqueued=10 cue_commands_applied=10 cue_commands_dropped=0
  cue_render_exceptions=0 wav_frames=177600` (3.700 s stereo 48 kHz; WAV
  710,444 B sha256 `d249bd0c44b06065dab457af4dfb3bb2e3ce59f73170ee8a17d0d5a0b3adead0`).
  Second identical run produced the **same WAV sha256** (`d249bd0c…`), so the
  cue render path is deterministic.
- `bgm-loop --seconds 62` → exit 0: `bgm_asset=bgm/bgm150_2
  seconds_stepped=62.000000 steps=3720 play_started=1
  active_bgm_after_duration=1 tail_peak=0.151952 bgm_started_events=1
  bgm_finished_events=0 bgm_stopped_events=0 cue_play_ok=1
  cue_play_failures=0 cue_render_exceptions=0 peak_cue_audio=0.153142` —
  seamless loop past the 60,923 ms clip; original decoded `BGM/bgm150_2.wav`
  sample peak is 5018/32768 = 0.153137 (rendered 0.153142 is the same peak
  under the port's /32767 int16→float normalization, `src/audio/src/audio_types.cpp:36`,
  +0.003% relative; benign).
- `info` after staging reports `cache_usable=1`, all four packs present,
  `ffmpeg=unavailable`, `ffprobe=unavailable`.

### 4. Mismatches, gaps and blockers (truthful)

- **M1 — MISMATCH/GAP (audio cue wiring):** EventScript audio is not wired to
  the real audio backend. `src/story` VM emits `play_se`/`play_bgm`/
  `stop_se`/`stop_bgm` `OutputEvent`s; `RuntimeAudioService::on_audio_event`
  (`src/event_runtime/src/event_router.cpp:223-231`) only appends the event
  and handles `set_challenge_bgm_level`; there is no `play_bgm`/`play_se`
  dispatch to `dg::audio::AudioService`. `src/runtime/runtime_app.cpp` creates
  `AppAudio` (line 732) but only calls `playUiConfirm()`/`playUiCancel()`
  (lines 1074/1082) on input; `src/audio` is a separate module. Consequently
  the 14 p20 trace `audio` records are a deterministic projection of
  `p20_av_cue_table.json` in `playthrough.cpp:689-713` (as the p20 report
  states: EventScript VM not executed in p20), not live playback from the 5
  scripts. Real playback is proven separately through the AudioService tests
  and `dg_host_av_cli cues/bgm-loop` (which use a fixed cue set, not the 14
  trace cues).
- **M2 — MISMATCH/GAP (PlayBGM fade timing mapping):** Original p13 recovered
  properties (`analysis/gameplay/av_cues_recovered.json`, rendered in
  `docs/gameplay/av_cues_recovered.md`): PlayBGM ctor defaults
  `FadeInTime=1.0 s, FadeOutTime=1.0 s`; the trace scripts use `bgm010`
  FadeIn 1.0 s, `bgm070` FadeIn 2.0 s, `bgm130` FadeIn 1.0 s, `bgm200` FadeIn
  1.0 s (all FadeOut 1.0 s); PlaySE uses Volume 1.0 / FadeIn 0.0. Port manifest
  mix defaults are `bgm_fade_in_ms=100.0`, `bgm_crossfade_ms=400.0`
  (`data/audio/audio_cue_manifest.json`); `PlayOptions.fadeInMs`/`fadeOutMs`
  can override per request, but no code maps recovered EventScript
  PlayBGM/StopBGM fade properties to those options and the host CLI calls
  `playBgm` with defaults. No timing comparison against original runtime
  audio was possible (no original capture); this is a static code/manifest
  mismatch to close in P10-C/handler wiring.
- **M3 — STALE GOLDEN (trace pin, outside audio content):** fresh pinned
  candidate trace is 733 records / `47417b66…` vs committed golden 732 /
  `8b579471…` (check-golden fails on fresh: trace_sha256, trace_bytes,
  records, record_counts, save_load); all 14 audio records are identical and
  `audio` count remains 14. Needs p20 owner golden refresh; does not change
  P10-B audio conclusions.
- **B1 — BLOCKED (movie AAC audio decode/A-V sync):** FFmpeg/FFprobe are not
  installed on this RDP (`CreateProcess failed ... win32 error 2`); the three
  FFmpeg-dependent `dg_host_av_tests` cases skipped. Movie audio stream decode,
  `MovieAudioStream` seek/offset against real AAC and movie+cue A/V sync are
  not re-verified here (P09/P10-C).
- **B2 — BLOCKED / console-PENDING:** no PS4 hardware execution was performed.
  `dg_ps4_audio_out_tests`, `dg_ps4_audio_runtime_tests` and the
  `ps4_runtime_integration` service suite run on the Windows host (fake
  AudioOut backend); PS4 AudioOut/GNM runtime audio remains console-PENDING.
- **Note (coverage):** the only 44.1 kHz asset `SE/YourMemoOpen` is not among
  the 14 cues and was not played through a real pack in this run; sample-rate
  conversion is covered by `dg_audio_tests` `sample_rate_conversion` (54
  checks). Also `se/ExpGauge_Loop` (625 ms) in the CLI test is force-looped by
  option, not a trace cue.

## Changes

- No port source, data or manifest changes were made.
- Added only this helper report:
  `reports/helpers/par10-agent-15.md` on branch `agent-15/help-par10`.
- Scratch/uncommitted local work (never committed): `work\wt_par10` detached
  worktree, `work\build_par10_a15`, `work\ooz_src\ooz.dll`,
  `work\wt_par10\tools\audio\_build\binka.dll`,
  `C:\dgps4-cache\analysis\audio\decoded` (898 WAVs),
  `C:\dgps4-cache\host_av` (release packs + movie_00), and logs/outputs
  `C:\dgps4-a15\work\par10_a15_*.txt|json|log` plus `work\par10_a15_pt\`.

## Verification

Commands run and observed results (all from pinned worktree
`C:\dgps4-a15\work\wt_par10` unless noted; logs under
`C:\dgps4-a15\work\par10_a15_*`):

1. `git rev-parse HEAD` → `2c594427ecd8ce812937b0572227aa940326d69`;
   `git status --porcelain` → empty.
2. Original input hashes: `Get-FileHash -Algorithm SHA256` on utoc/ucas/exe →
   `6a4290fe…`, `03a5b87e…`, `9c657b78…` (bytes 849,459 / 390,163,568 /
   151,393,064).
3. `python tools\audio\extract_audio.py ... --verify-source-hashes --clean` →
   exit 0, `decoded 898/898 assets in 335.3s: 6937.062s audio, 990381320 WAV
   bytes, 0 failures`.
4. `python tools\audio\verify_audio.py ... --stats` → exit 0, `sha256 matched:
   898/898`, `OK: manifest and decoded WAV tree verified`.
5. Manifest field compare (script) → `asset field mismatches: {}`,
   `binka metadata mismatches: 0`, `metadata_only equal: True`, summary equal.
6. PCM/catalog/pack compare → `game assets checked 890 payload bytes 988820236
   mismatches 0 catalog_uncovered 0`; `catalog vs pack manifest mismatches:
   0 []`.
7. `python tools\assets\convert_audio.py ... --clean --json` → exit 0; fragment
   entries diff vs committed = 0 (only `source_root`).
8. `python tools\host_av\prepare_host_av_cache.py ... --packs
   audio,audio_se,audio_bgm,audio_voice --movies none --json` then `--packs
   none --movies 00 --json` → both exit 0, `"verified": true, "errors": []`.
9. `python tools\parity\p20_build_av_cue_table.py --check` → `OK ... sha256=5c38fa85… bytes=25213`.
10. `dg_playthrough.exe --repo-root ... --out C:\dgps4-a15\work\par10_a15_pt
    --save-dir ... --trace ...\trace.jsonl --summary ...\summary.json` → exit
    0, `records=733 ... sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`,
    `audio_cue_records=14 audio_cue_bgm=5 audio_cue_one_shot=9 audio_cue_scripts=5`.
11. Trace compare → committed 732 rec / `8b579471…` / 14 audio vs fresh 733 /
    `47417b66…` / 14 audio; `audio records identical: True`;
    `ALL_14_CUES_RESOLVE_AND_CONSISTENT= True`.
    `p20_trace_tool.py validate` committed exit 0, fresh exit 0;
    `check-golden` committed PASS exit 0, fresh exit 1 (stale golden errors).
12. CMake configure exit 0; build of 8 targets exit 0; test runs:
    `dg_audio_tests` exit 0 `Summary: 11/11 tests passed, 147751 checks, 0
    failures`; `dg_ps4_audio_out_tests` exit 0 `10/10 tests passed, 26867
    checks, 0 failures`; `dg_ps4_audio_runtime_tests` exit 0 `Total: 5730
    checks, 0 failures`; `dg_audio_cue_tests` exit 0 `Summary: 17/17 tests
    passed, 6351 checks, 0 failures`; `dg_audio_service_tests` exit 0 `ALL
    PASS checks=3265 failures=0`; `dg_avsync_tests` exit 0 `2268 checks, 0
    failures`; `dg_host_av_tests` exit 0 `checks=91 failures=0` with 3 FFmpeg
    SKIP lines.
13. `dg_host_av_cli.exe cues --repo ... --wav ...` (twice) → exit 0 both;
    outputs above; WAV 710,444 B sha256 `d249bd0c…` identical both runs.
14. `dg_host_av_cli.exe bgm-loop --repo ... --seconds 62` → exit 0; outputs
    above (3720 steps, active, tail peak 0.151952, 0 failures).
15. `dg_host_av_cli.exe info --repo ...` → `cache_usable=1`, all four packs
    listed with byte sizes, movie_00 present, ffmpeg/ffprobe unavailable.

## Handoff / Next steps

- Owner agent-53: P10-B can be consolidated as **HOST PASS** for decode/format
  parity (original→WAV→catalog→pack bit-identical, 890/890), host mixer/cue
  decode/playback tests (all pass) and 14-cue trace asset/metadata resolution,
  with **M1** (EventScript→AudioService bridge missing), **M2** (PlayBGM
  FadeInTime/FadeOutTime not mapped; port defaults 100/400 ms vs original 1.0 s
  default / 1.0–2.0 s in trace scripts), **M3** (stale p20 golden), **B1**
  (FFmpeg absent → movie AAC/sync untested here) and **B2** (PS4 hardware
  audio console-PENDING) listed as open items rather than PASS.
- Concrete next commands/work:
  1. Bridge `RuntimeAudioService::on_audio_event` (or an audio-sink adapter) to
     `dg::audio::AudioService::playBgm/playSe/stopBgm/stopSe` mapping recovered
     properties (`Sound`→asset/cue, `Volume`, `FadeInTime`/`FadeOutTime`,
     `Name`, `bKeepAfterScriptEnd`) into `PlayOptions`; add a host test that
     executes `CS_EVENT_000_00` through the story VM and asserts the resolved
     assets (`bgm/bgm010` 1.0 s fade, `bgm/bgm070` 2.0 s fade, `se/ArtNext`,
     `se/CloseBarDoor`, `se/JustLocked`) reach `AudioService` and render
     non-zero audio.
  2. Refresh `analysis/parity/p20_trace_golden.json` (and trace if re-pinned)
     for the pinned candidate (`733` records / `47417b66…`), confirming the 14
     audio records stay unchanged; coordinate with p20/par06 owners.
  3. Install FFmpeg/FFprobe (e.g. `choco install ffmpeg -y`) and rerun
     `dg_host_av_tests` (expect FFmpeg-dependent real-asset cases enabled)
     plus `dg_host_av_cli movie 00/01/04` for movie AAC decode and A/V sync
     (P10-C/P09-C); then verify on PS4 hardware for console audio.
- Evidence for cross-check at the pin: JSON/hashes above;
  `C:\dgps4-a15\work\par10_a15_extract.log`,
  `par10_a15_verify_audio.txt`, `par10_a15_pcm_vs_catalog.txt`,
  `par10_a15_convert.txt`, `par10_a15_14cue_check.txt`,
  `par10_a15_trace_validate_{committed,fresh}.json`, `par10_a15_cues.txt`,
  `par10_a15_cues_2.txt`, `par10_a15_bgmloop.txt`, `par10_a15_dg_*.txt`.

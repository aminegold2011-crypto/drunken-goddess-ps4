# fix05 agent-12 media probe summary (original vs prepared pack)

Generated from `original_movies_probe.json` (1,016,277 B) and `prepared_pack_probe.json` (1,028,923 B) produced by `tools/ps4/fix05/agent12/probe_video_media.py`. Raw per-movie data, per-frame hashes and comparison details are in the JSON files; this page is a concise index for reviewers.

## Tools and inputs

- Probe tool: `tools/ps4/fix05/agent12/probe_video_media.py` (originals run tool_sha256 `dac2fcc4f8cd5dd6533acf7461ac29f879ba89070c1e844890ea838fe9e9f7a6`; prepared run tool_sha256 `77e6a98e8102af4f80de51bdfb6d524e1ea85a932fdfc85d26f979c5b4824f04`). The only edit between the two runs was a sort-key fix in the summary aggregator for None-vs-string fields; movie measurements were not touched (see provenance.json).
- ffmpeg: ffmpeg version 9.1-essentials_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`
- ffprobe: ffprobe version 9.1-essentials_build-www.gyan.dev Copyright (c) 2007-2026 the FFmpeg developers sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`
- Originals: `C:\dgps4-a12\work\fix05_orig_video` (UE5 pak); extracted manifest `C:\dgps4-a12\work\fix05_orig_video\extracted_manifest.json`
- Prepared pack: `C:\dgps4-a12\work\bundle_v2\video` (85 `movie_XX.mp4`), uniform720 manifest `C:\dgps4-a12\work\uniform720\prepared_movies_manifest.uniform720.json` (sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`), bundle `C:\dgps4-a12\work\bundle_v2`, fragment `C:\dgps4-a12\work\fix05_p95_wt\analysis\video\video_fragment_uniform720.json`

## Originals (85 movies from the original UE5 pak)

- Movies: 85; total bytes: 484,012,981; total decoded video frames: 8,811; total decoded audio PCM frames: 16,916,800
- Resolutions: {'1320x600': 1, '2560x1440': 66, '1920x1080': 18}
- H.264 profile@level: {'Main@L3.1': 1, 'Main@L5.0': 66, 'High@L4.2': 17, 'Main@L4.2': 1}
- FPS: {'24/1': 75, '30/1': 10}
- Audio: {'aac LC 48000Hz 2ch': 84, 'none': 1}
- Colour tags (colour_space / transfer / primaries / range): {'bt709': 2, 'None': 83} / {'bt709': 1, 'None': 84} / {'bt709': 1, 'None': 84} / {'tv': 2, 'None': 83}
- Decoded frames == manifest nb_frames: 85/85; decode errors: 0; all sync samples IDR: 85; decoded vs track audio duration max delta ms: 41.667
- ctts/B-frame movies: [0] (nonzero ctts samples: 9; packets with pts!=dts: 9; decoded output frames with pts!=dts: 0)
- Movies with video elst: 84; with audio elst: 84; original video elst media_time values: [0, 1000]; original audio elst media_time values: [0]
- Only ctts movie: index 0 `T_EVENT_010_090.mp4` 1320x600 Main@L3.1 26 frames 24/1 fps; video timescale 24000, stts total delta 26000; elst v0 1 entry segment_duration 97500 media_time 1000; 9/26 samples pts!=dts; audio PCM frames 52000, pcm sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`

### Original probe comparisons (all 0 mismatches)

| comparison | checks | mismatches | movies with mismatch |
| --- | ---: | ---: | ---: |
| vs_extracted_manifest | 4827 | 0 | 0 |
| vs_committed_extracted_manifest | 510 | 0 | 0 |
| vs_prepared_manifest_input | 1610 | 0 | 0 |
| vs_uniform720_manifest_input | 1695 | 0 | 0 |

### Original boot logos (T_PRERENDER_OP_EN / JP / SC)

| file | bytes | sha256 | checks | failed | framehash sequence sha256 | first frame md5 | audio PCM sha256 |
| --- | ---: | --- | ---: | ---: | --- | --- | --- |
| T_PRERENDER_OP_EN.mp4 | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 22 | 0 | `6bae4007a181c6fc676d52bfa0a8836718db3e14c4a80c9eb1b68c137786b30e` | `d3fb152d5cd13d98a3a422dad76ad4b5` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| T_PRERENDER_OP_JP.mp4 | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | 22 | 0 | `b6cbd3b117c923b77aed7cc59cd288191553b9e42c0d56ea8380f480aa1a3b9f` | `92a77989cc7c871229bec691ea663f40` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| T_PRERENDER_OP_SC.mp4 | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | 22 | 0 | `56db26f57d277c6dd04b3f20f23aa5ef86cc64a2f27bfeeb7ee0a6e8cb7a9082` | `665fb4564b836aff7885c4af600ebe27` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |

All three: 1920x1080 High@L4.2, 24/1 fps, 973 frames, video timescale 24000 / 973000 ticks = 40.541667 s, elst media_time 0, no ctts, colr none, AAC-LC 48 kHz stereo 40.576 s (1,946,000 PCM frames, identical PCM sha256 for EN/JP/SC); the three files are distinct (3 unique sha256) and the last frame md5 is identical across the three localizations.

## Prepared pack (bundle_v2/video, uniform720 85/85 transcode -bf 0)

- Movies: 85; total bytes: 118,386,369; decoded video frames: 8,811; decoded audio PCM frames: 16,916,800
- Resolutions: {'1280x720': 85}; H.264 profile@level: {'High@L4.0': 85}; fps: {'24/1': 75, '30/1': 10}; video timescales: {'12288': 75, '15360': 10}; stts distinct deltas: {'[512]': 85}
- Audio: {'aac LC 48000Hz 2ch': 84, 'none': 1}; avcC NAL length sizes: {'4': 85}; SPS counts: {'1': 85}; PPS counts: {'1': 85}
- ctts/B-frame movies: []; packets with pts!=dts: 0; decoded frames == manifest: 85/85; decode errors: 0; sync IDR all: 85
- Video elst: 85 movies (all media_time 0); audio elst: 84 movies (media_time values [1024], AAC priming trim = 1024/48000 = 21.333 ms; original audio elst media_time is 0 for all 84)
- Prepared boot logos all_ok: True; movie_68/69/70 are 1280x720 High@L4.0 973 frames 40.541667 s 24/1 fps (transcoded, not byte copies of the 1920x1080 originals)

### Prepared probe comparisons

| comparison | checks | mismatches | movies with mismatch | detail |
| --- | ---: | ---: | ---: | --- |
| vs_uniform720_manifest_output | 1695 | 0 | 0 |  |
| vs_bundle_v2_manifest_lock_fragment | 850 | 0 | 0 |  |
| vs_originals_decoded_parity | 1014 | 1 | 1 | movie 51 `T_FAM_RULE_CUTIN.mp4` video_duration_seconds: original=1.7499583333333333 prepared=1.75 (tol 1e-06) |
| uniform_input_consistency | 170 | 0 | 0 |  |

The single mismatch is metadata-only: original `T_FAM_RULE_CUTIN.mp4` (index 51) has mdhd duration 41,999 ticks at timescale 24,000 (1.749958333 s) while its stts sums to 42,000 ticks (42 frames => 1.75 s); the uniform720 transcode has exact 42x512=21,504 ticks at 12,288 (1.75 s). Decoded frame count, fps, audio PCM (no audio track) are identical; difference is 41.67 microseconds in the original container metadata and is not a port defect.


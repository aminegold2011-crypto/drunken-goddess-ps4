# fix05 agent-21 evidence index

Branch: `agent-21/help-fix05` (base owner `58eb89f8`). Report: `reports/helpers/fix05-agent-21.md`.

| File | Content |
|---|---|
| `orbis_builds.txt` | Exact Orbis CMake/Ninja commands and results (GNM=OFF + GNM=ON), ELF hashes, closure gate summaries, GNM=OFF dead-code proof, agent-50 ELF comparison |
| `closure_gnm_off.json` | `check_elf_decode_closure.py` JSON for integrated GNM=OFF ELF (`1a716930…`) |
| `closure_gnm_on.json` | `check_elf_decode_closure.py` JSON for integrated GNM=ON ELF (`30c7db23…`) |
| `orbis_symbols.txt` | Defined symbol excerpts for both integrated Orbis ELFs (undefined aac/Wels = 0) |
| `merge_resolution.md` | Scratch integration commits (`a6703a26`, `3da2e1d4`), conflict resolutions, cross-review notes |
| `original_media.txt` | 85 original movies extracted (484,012,981 B) + hashes + original-mode decode results |
| `orbis_build_gnm_off.log.txt` | Full Orbis GNM=OFF build log (248 steps) |
| `orbis_build_gnm_on.log.txt` | Full Orbis GNM=ON build log (248 steps) |
| `host_tests_initial_misconfig.log.txt` | First host ctest run with `DG_VIDEO_MOVIE_DIR` mis-pointed at originals (12/15 pass; 3 prepared-fixture failures; all original-mode output) |
| `host_tests_original_only.log.txt` | Corrected ctest run with only `DG_VIDEO_ORIGINAL_DIR` set: 3/3 passed (80.39 s) |
| `clean_direct.log.txt` | Direct execution of `dg_video_ps4_tests.exe`, `dg_movie_audio_source_tests.exe`, `dg_movie_audio_playback_tests.exe` with original-only env |

Reproduce (paths on agent-21 RDP):
- Integrated scratch tree: `C:\dgps4-a21\work\integ` (branch `agent-21/fix05-integ`).
- Orbis builds: `C:\dgps4-a21\work\orbis-integ-build` (GNM=OFF), `C:\dgps4-a21\work\orbis-integ-gnm` (GNM=ON).
- Host build: `C:\dgps4-a21\work\integ-build-host`.
- Original movies: `C:\dgps4-a21\work\orig_video` (extract from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` with `python tools/video/extract_videos.py --no-ffprobe --no-decode-check --out-dir C:/dgps4-a21/work/orig_video --manifest C:/dgps4-a21/work/orig_video_manifest.json`).

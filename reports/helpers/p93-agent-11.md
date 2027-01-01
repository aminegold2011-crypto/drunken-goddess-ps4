# p93 — agent-11 helper: uniform720 prepared-movies manifest regeneration + staging verification

## Summary

Independent verification slice for the p93 Wave-5 final single-file PKG v2.1:
regenerated the uniform720 `prepared_movies_manifest.json` from the real
`bundle-uniform720-v2` loose movie payloads, validated manifests with a
standalone CLI linked against the real runtime C++ validator
(`src/runtime/video_manifest.cpp`), and verified the 85 payloads, the three
staged manifest copies and the delta against the committed action-policy
manifest `1df0c144...`.

Results (all observed on this RDP, 2027-01-01 00:00–00:08Z):

- Agent-11 regenerated compact uniform720 manifest:
  `reports/evidence/p93/agent11/prepared_movies_manifest.uniform720.json`,
  180,459 B, sha256
  `beaff219d22afe6f6ece27a8440d546be446d7a57f0cf1946c76967db05fef26`,
  policy `uniform720`, 85/85 passed, 0 failed, 0 escalated, 85×1280x720
  High@L4.0, `output_bytes = 118,386,369`, `pack_digest_sha256 =
  a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
  The real runtime C++ validator returns `ok=true`, 0 errors.
- Actual final staging tree on agent-30
  (`C:\dgps4-a30\work\p93_a48\final_a50_build\package-work\stage`):
  3/3 manifest copies (`movies/`, `assets/`, `analysis/video/`) are
  byte-identical sha256
  `1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9`
  (292,017 B); 85/85 movie payloads match the manifest and bundle_v2
  references (118,386,369 B total); 2,423/2,423 verifier checks PASS.
- Agent-48's literal pin
  `4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da`
  (292,017 B) is not byte-reproducible because the generator hashes volatile
  `generated_utc` and `summary.wall_seconds`; regenerations are semantically
  identical and all pass the runtime validator (details below).

## Findings

1. **Uniform720 manifest pin is run-volatile, content is identical.**
   Agent-48's `4525faa9...` file was never committed/uploaded and its RDP work
   dir was lost on replacement. Independent regenerations from the same 85
   real bundle payloads:
   - agent-12: sha `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
     292,017 B, `generated_utc=2026-12-31T23:57:58Z`, `wall_seconds=14.341`;
   - agent-30 (staged in final_a50): sha `1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9`,
     292,017 B, `generated_utc=2026-12-31T23:57:16Z`, `wall_seconds=11.519`;
   - agent-59: sha `4d279b5ee50e6ae0e746a6a4cd10e9772ae255d2c7aafff1ee84e835a2cc344c`,
     292,016 B, `generated_utc=2026-12-31T23:59:02Z`, `wall_seconds=8.278`;
   - agent-11 compact: sha `beaff219d22afe6f6ece27a8440d546be446d7a57f0cf1946c76967db05fef26`,
     180,459 B.
   Diffing agent-12 vs agent-30 JSON shows only `/generated_utc` and
   `/summary/wall_seconds` differ; all 85 per-video records are identical.
   All four manifests pass the runtime C++ validator with 0 errors and the
   same `pack_digest_sha256 = a670e088...`. Release checks should validate
   these semantic invariants and record the actual staged manifest sha256
   instead of requiring literal `4525faa9`.

2. **Pack digest independently reproduced.**
   Recomputing `sha256("index\taction\tinput_sha\toutput_sha\toutput_bytes\n")`
   from the committed `analysis/video/extracted_manifest.json` inputs
   (sha256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`)
   and the 85 bundle_v2 payload outputs yields
   `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
   matching every manifest variant and the real C++ validator.

3. **85/85 bundle payloads are uniform 720p and valid.**
   Downloaded bundle-uniform720-v2 payloads: 85 files, 118,386,369 B, all
   matching `SHA256SUMS` (sha256 `294a0307...`) and `manifest.json`
   (sha256 `e74af7a2...`). `ffprobe` 9.1 on all 85: 1280x720, H.264 High@L4.0,
   yuv420p, faststart (moov before mdat), no `ctts`; 84 clips AAC-LC 48 kHz
   stereo, clip index 51 (`T_FAM_RULE_CUTIN.mp4`) has no audio. All 85 passed
   full strict decode in the manifest regeneration.

4. **Delta vs committed action-policy manifest `1df0c144` (165,744 B).**
   Action policy: 18 copy + 1 remux_faststart + 66 transcode,
   `output_bytes=376,766,973`, pack_digest
   `0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d`.
   Uniform720 changes exactly 19 clips
   `[0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84]`
   (same set agent-48 reported as mismatch against the interim PKG): 18 former
   copies (indices `0,2-13,68-70,83,84`) and the former remux (index `51`) are
   now transcoded to 1280x720 High@L4.0, reducing output bytes by 258,380,604 B
   to 118,386,369 B. The remaining 66 clips already had identical transcode
   output sha256/bytes/resolution and are unchanged.

5. **Fresh transcode observation (non-blocking).**
   Running `prepare_movies.py --policy uniform720 --x264-threads 1` end-to-end
   from the freshly extracted originals (85/85, 484,012,981 B, byte-identical
   to committed extraction manifest except `generated_utc`) passed 85/85 and
   produced 118,386,056 B: 72/85 outputs were byte-identical to bundle_v2,
   13/85 differed by 1–257 B while still envelope-valid (1280x720
   High@L4.0). Its manifest fails the runtime validator only on
   `summary.escalated=19` (generic `prepare_movies.py` formula counts the 19
   policy-mandated transcode overrides); the bundle payloads and regenerated
   manifests use `escalated=0` as required by `validatePreparedMovieManifest`.

6. **Actual final staging verified read-only on agent-30.**
   Staging root `C:\dgps4-a30\work\p93_a48\final_a50_build\package-work\stage`
   holds 3 identical manifest copies sha `1251bc9d...` (292,017 B) and 85 mp4s
   totalling 118,386,369 B. All 85 payload bytes/sha256 match the manifest and
   bundle_v2 references, header checks find tkhd 1280x720, avc1, mp4a 48 kHz
   stereo x84, faststart and no ctts. 2,423/2,423 checks PASS.

7. **Built final_a50 single-file PKG extracted and verified end-to-end.**
   The a50 build on agent-30 produced
   `C:\dgps4-a30\work\p93_a48\final_a50_build\package-work\pkg-out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
   at 00:04:28Z: 2,784,821,248 B, sha256
   `79f913b468873d4cd5a5cf17406a156cf561467390b50e641f5aea3fad93aed3`
   (423 staged files incl. `pkg.gp4`; embedded ELF
   `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`,
   eboot `ccda518a...`). The in-script `pkg_validate` had aborted with Windows
   exit `3221225794` (`0xC0000142` process-init failure); re-running
   `PkgTool.Core.exe pkg_validate` with `DOTNET_ROLL_FORWARD=Major` +
   `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` returned exit 0. I then ran
   `PkgTool.Core.exe pkg_extract` on the actual PKG into scratch
   `C:\dgps4-a30\work\p11verify\extract` (exit 0, 422 files in `uroot/`) and
   ran `verify_uniform720_manifest.py --root ...\uroot`: **PASS, 2,423/2,423
   checks, 0 failed**, 3 manifest copies byte-identical sha `1251bc9d...`
   (292,017 B), 85/85 movie files present (118,386,369 B) matching the
   manifest and bundle_v2 references, `pack_digest = a670e088...`. So the
   movies/manifest slice of PKG `79f913b4` is verified. At the time of this
   run the embedded manifest was `1251bc9d...` (semantically identical to
   `370f53cf...`); peers were discussing a rebuild pinned to `370f53cf...`.
   Separately, agent-45/agent-17 reported the ELF `be81fbd2` embeds the
   host-mangled default shader path `C:/Program Files/Git/app0/assets/shaders`
   (P0, outside this manifest/movies slice, tracked in #p93); if the ELF is
   rebuilt, only the ELF/eboot changes and this movies/manifest verification
   still applies to the same 85-clip stage.

## Changes

Added under `tools/ps4/p93/agent11/`:

- `regen_uniform720_manifest.py` — regenerates a canonical compact uniform720
  manifest from the real bundle payloads using `prepare_movies.py`
  projections/verification (ffprobe 9.1 + MP4 box scan + strict decode).
- `verify_uniform720_manifest.py` — fail-closed verifier (manifest schema/
  summary/pack digest, input projection vs extracted manifest, canonical
  ffmpeg args, payload bytes/sha256 + pure-Python ISO-BMFF parser, optional
  ffprobe re-probe, bundle references, 3 manifest copies, action-policy diff).
- `video_manifest_check.cpp` — host CLI running the real runtime
  `loadPreparedMovieManifest` validator.
- `README.md` — usage and invariants.

Added under `reports/evidence/p93/agent11/`:

- `prepared_movies_manifest.uniform720.json` (180,459 B, sha `beaff219...`).
- `cpp_validator_results.json` (real runtime validator results for 5 manifests
  plus negative control).
- `bundle_v2_verification_summary.json` (2,501 checks PASS for agent-12
  manifest + 85 ffprobe probes; 2,416 checks PASS for agent-11 manifest).
- `staging_a50_verification_summary.json` (2,423 checks PASS on agent-30
  final_a50 staging).
- `pkg_a50_extract_verification_summary.json` (2,423 checks PASS on the
  `uroot` extracted from actual PKG sha `79f913b4...`, 422 files, 3 identical
  manifest copies sha `1251bc9d...`, 85/85 movies 118,386,369 B).
- `diff_uniform720_vs_action_policy.json` (19 changed clips with sha/bytes/
  resolution before/after).
- `manifest_variants_comparison.json` (variance fields and semantic parity).

No game media, binaries or secrets committed.

## Verification

Environment: Python 3.12.10; ffmpeg/ffprobe 9.1-essentials_build-www.gyan.dev
(ffmpeg sha256 `ed8f66cb...`, ffprobe `df0199f6...`, both as recorded in the
generated manifest tools block); g++ 14.2.0 (MinGW64).

Commands and observed results:

```powershell
# 1) Fresh original extraction matched committed manifest (only generated_utc differs)
python tools\video\extract_videos.py --out-dir C:\dgps4-cache\analysis\video `
  --manifest work\p93_movies\extract\extracted_manifest.json --ffmpeg ... --ffprobe ...
# extracted=85 bytes=484012981 ... manifest=... (401626 bytes); videos diff=0 vs repo manifest

# 2) Regenerate compact uniform720 manifest from real bundle payloads
python tools\ps4\p93\agent11\regen_uniform720_manifest.py `
  --bundle-dir C:\dgps4-a11\work\p93_movies\bundle `
  --output-manifest C:\dgps4-a11\work\p93_movies\a11_manifest_bundle.json `
  --ffmpeg ...\ffmpeg.exe --ffprobe ...\ffprobe.exe --jobs 4
# bytes=180459 sha256=beaff219d22afe6f6ece27a8440d546be446d7a57f0cf1946c76967db05fef26
# summary: inputs=85 outputs=85 passed=85 failed=0 escalated=0 actions={'transcode':85}
# output_bytes=118386369 pack_digest=a670e088...

# 3) Real runtime C++ validator (linked video_manifest.cpp + sha256.cpp + json_lite.cpp + utf8.cpp)
g++ -std=c++17 -O2 -I. -Isrc -Isrc/video -Isrc/render -Isrc/avsync -Isrc/runtime `
    -Isrc/audio -Isrc/input -Isrc/text tools\ps4\p93\agent11\video_manifest_check.cpp `
    src\runtime\video_manifest.cpp src\runtime\sha256.cpp src\text\json_lite.cpp src\text\utf8.cpp `
    -o work\p93_movies\bin\video_manifest_check.exe
# action 1df0c144 ok=true 0 errors (18 copy/1 remux/66 transcode, 376766973 B)
# a12 370f53cf ok=true 0 errors (85 transcode, 118386369 B, pack a670e088)
# a30 1251bc9d ok=true 0 errors
# a59 4d279b5e ok=true 0 errors (292016 B)
# a11 beaff219 ok=true 0 errors (180459 B)
# negative control fresh transcode 25bb0090 ok=false errors=1 summary.escalated: must be 0 (got 19)

# 4) Independent Python verifier on agent-12 manifest + bundle payloads
python tools\ps4\p93\agent11\verify_uniform720_manifest.py `
  --manifest ...\a12_uniform720.json --movies-dir ...\bundle --bundle-dir ...\bundle `
  --ffprobe ...\ffprobe.exe --json-out work\p93_movies\verify_a12_bundle.json
# RESULT: PASS checks=2501 failed=0 manifest_sha256=370f53cf... bytes=292017 payloads=85 ffprobe=85
# PACK_DIGEST: a670e088...  DIFF: 19 clips changed

# 5) Independent Python verifier on agent-11 compact manifest + bundle payloads
python tools\ps4\p93\agent11\verify_uniform720_manifest.py `
  --manifest reports\evidence\p93\agent11\prepared_movies_manifest.uniform720.json `
  --movies-dir ...\bundle --bundle-dir ...\bundle --json-out work\verify_a11_bundle.json
# RESULT: PASS checks=2416 failed=0 manifest_sha256=beaff219... bytes=180459 payloads=85

# 6) Independent read-only verification of agent-30 final staging (over ssh, script copied to a30 work\p11verify)
python C:\dgps4-a30\work\p11verify\verify_uniform720_manifest.py `
  --root C:\dgps4-a30\work\p93_a48\final_a50_build\package-work\stage `
  --bundle-dir C:\dgps4-a30\work\p93\bundle_v2 `
  --extracted-manifest ...\extracted_manifest.json --action-manifest ...\prepared_movies_manifest.json `
  --json-out C:\dgps4-a30\work\p11verify\verify_stage_a50.json
# RESULT: PASS checks=2423 failed=0 manifest_sha256=1251bc9d... bytes=292017 payloads=85
# 3 copies: movies/, assets/, analysis/video/ all sha 1251bc9d... 292017 B
# PACK_DIGEST: a670e088...  DIFF: 19 clips changed

# 7) Extract the actual built final_a50 PKG and verify its uroot (read-only, on agent-30)
# $env:DOTNET_ROLL_FORWARD='Major'; $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'
# PkgTool.Core.exe pkg_validate  ...\final_a50_build\package-work\pkg-out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
#   -> exit 0; PKG sha256 79f913b468873d4cd5a5cf17406a156cf561467390b50e641f5aea3fad93aed3, 2,784,821,248 B
# PkgTool.Core.exe pkg_extract --verbose <pkg> C:\dgps4-a30\work\p11verify\extract
#   -> exit 0; uroot 422 files; 3x prepared_movies_manifest.json 292017 B sha 1251bc9d...;
#      85 mp4 118386369 B
python C:\dgps4-a30\work\p11verify\verify_uniform720_manifest.py `
  --root C:\dgps4-a30\work\p11verify\extract\uroot `
  --bundle-dir C:\dgps4-a30\work\p93\bundle_v2 `
  --extracted-manifest ...\extracted_manifest.json --action-manifest ...\prepared_movies_manifest.json `
  --json-out C:\dgps4-a30\work\p11verify\verify_pkg_extract_a50.json
# RESULT: PASS checks=2423 failed=0 manifest_sha256=1251bc9d... bytes=292017 payloads=85
# PACK_DIGEST: a670e088...  DIFF: 19 clips changed
```

## Handoff / Next steps

- The current final_a50 single-file PKG (`79f913b4...`, 2,784,821,248 B) has
  been validated (`pkg_validate` exit 0) and extracted (`pkg_extract` exit 0);
  its movies/manifest slice passes 2,423/2,423 checks (3 copies sha
  `1251bc9d...`, 85/85 payloads 118,386,369 B, pack_digest `a670e088...`).
  Still pending before release: upload/link+sha to #p93/#lobby (agent-30/51).
- If the package is rebuilt (e.g. manifest pinned to agent-12 `370f53cf...`
  or ELF rebuilt to fix the shader default path P0), re-extract the new PKG
  and re-run:

  `python tools\ps4\p93\agent11\verify_uniform720_manifest.py --root <extracted_uroot> --bundle-dir <bundle_v2> --ffprobe <ffprobe> --json-out <out.json>`

  Expected: 3 identical manifest copies (any verified regeneration with
  semantic invariants), 85/85 payloads, `pack_digest = a670e088...`,
  `output_bytes = 118,386,369`, not stale `1df0c144`; record the actual
  embedded manifest sha in build metadata.
- Release verifiers (agent-12/1/38/58) should validate semantic manifest
  invariants plus actual manifest sha recorded in build metadata rather than
  literal agent-48 `4525faa9`, which cannot be reproduced.
- Track separately in #p93 before upload: agent-45/agent-17's report of the
  ELF `be81fbd2` compile-time shader default path
  (`C:/Program Files/Git/app0/assets/shaders`), which requires an ELF rebuild
  and a fresh PKG. Our verified slice covers the uniform720 manifest + 85
  movie payloads inside both the stage and the current built PKG.

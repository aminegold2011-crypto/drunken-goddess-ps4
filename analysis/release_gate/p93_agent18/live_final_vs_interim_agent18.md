# p93 helper agent-18 - live-downloaded final vs interim crash-fix audit

- Generated: 2027-01-01T00:57:07Z
- Tool: `tools/ps4/p93/agent18/verify_live_crashfix_agent18.py`
- Verdict: **PASS** (35/35 required checks passed)

## Artifacts (freshly downloaded by this helper)

| Artifact | bytes | sha256 | md5 | magic |
|---|---:|---|---|---|
| final `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2784952320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | `2ff15c6578807a96f54cb398f18ca41a` | `7f434e54` |
| interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` | 2783248384 | `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` | `b969116a7c79717b5c768f4bb501d628` | `7f434e54` |

## Executed host boot slice (clean 5ad3c14a build)

| Extracted uroot | exit | ok | reached_title | phase | ticks | trace_hash | error |
|---|---:|---|---|---|---:|---|---|
| final | 0 | true | true | title | 2482 | `f476557f2ade1144` |  |
| interim | 1 | false | false | error | 1 | `8aa089cfd8f274bd` | AssetMissing: missing asset: Boot.umap |
| final minus 3 boot pins | 1 | false | false | error | 1 | `8aa089cfd8f274bd` | AssetMissing: missing asset: Boot.umap |

- Committed golden `C:\dgps4-a18\work\p95-cand-a1\tests\bootslice\golden\boot_slice_golden.txt`: ok=true ticks=2482 trace_hash=f476557f2ade1144 -> match=True

## Differential final vs interim extracted payloads

- identical files: 415; only-in-final: 3; only-in-interim: 0; differing: 4
  - `analysis/video/prepared_movies_manifest.json`: interim 165744 B `1df0c14414401366...` -> final 292017 B `370f53cf05afeefb...`
  - `assets/prepared_movies_manifest.json`: interim 165744 B `1df0c14414401366...` -> final 292017 B `370f53cf05afeefb...`
  - `eboot.bin`: interim 6372928 B `7922a2a2d695c710...` -> final 6904240 B `38ff5b9ef7352b13...`
  - `movies/prepared_movies_manifest.json`: interim 165744 B `1df0c14414401366...` -> final 292017 B `370f53cf05afeefb...`

## Checks

- [x] `final_pkg.bytes` 2784952320
- [x] `final_pkg.sha256` c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
- [x] `final_pkg.md5` 2ff15c6578807a96f54cb398f18ca41a
- [x] `final_pkg.magic` 7f434e54
- [x] `final_pkg.single_file_clean_name` tokens=[]
- [x] `interim_pkg.is_interim` 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191 tokens=['TEST', 'INTERIM', 'INCOMPLETE']
- [x] `interim_pkg.magic` 7f434e54
- [x] `final_pkgtool.validate_28_ok_0_fail` {"ok_lines": 28, "fail_lines": 0, "ok_types": {"Limit": 1, "Hash": 25, "Signature": 2}, "log_sha256": "852ad579492d1cfa31b92f90dbb646bacb35d1da9696cd269d55085e987542bf"}
- [x] `final_pkgtool.listentries_14` 14
- [x] `interim_pkgtool.validate_28_ok_0_fail` {"ok_lines": 28, "fail_lines": 0, "ok_types": {"Limit": 1, "Hash": 25, "Signature": 2}, "log_sha256": "d0eab0b2bee5f8a86e3703d855cb362c8df1f29c18955793656d2defb032b169"}
- [x] `final_extract.file_count_422` 422 files, 2762823233 B
- [x] `interim_extract.file_count_419` 419 files, 2761293162 B
- [x] `final.boot_pins_3_of_3` [["analysis/gameplay/blueprint_probe.json", true], ["analysis/gameplay/extracted/event_scripts/title.json", true], ["analysis/video/video_inventory.json", true]]
- [x] `interim.boot_pins_missing_3_of_3` [["analysis/gameplay/blueprint_probe.json", false], ["analysis/gameplay/extracted/event_scripts/title.json", false], ["analysis/video/video_inventory.json", false]]
- [x] `final.movie_manifest_3_copies_pin` [["analysis/video/prepared_movies_manifest.json", true], ["assets/prepared_movies_manifest.json", true], ["movies/prepared_movies_manifest.json", true]]
- [x] `interim.movie_manifest_stale_action_policy` [["analysis/video/prepared_movies_manifest.json", "1df0c14414401366"], ["assets/prepared_movies_manifest.json", "1df0c14414401366"], ["movies/prepared_movies_manifest.json", "1df0c14414401366"]]
- [x] `final.manifest_semantic_uniform720` policy=uniform720 videos=85 digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa
- [x] `final.movie_payloads_85_of_85_match_manifest` {"matched": 85, "mismatched": 0, "mismatch_sample": []}
- [x] `interim.movie_payloads_mismatch_manifest` {"matched": 66, "mismatched": 19, "mismatch_sample": ["movies/movie_00.mp4", "movies/movie_02.mp4", "movies/movie_03.mp4", "movies/movie_04.mp4", "movies/movie_05.mp4", "movies/movie_06.mp4"]}
- [x] `final.shaders_7_valid_gnm` rc=0 lines=8
- [x] `shaders_identical_final_vs_interim` 7/7 identical
- [x] `final.elf_sha256_a1b86d9f` a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7
- [x] `final.elf_clean_shader_token_no_host_paths` nul_token=1
- [x] `final.elf_p87_markers_present` {"p87_agent43": 42, "get_reroll_cost": 1, "MultiplyGlassAlcohol": 4, "refresh_recovered_level_state": 1}
- [x] `final.eboot_sha256_38ff5b9e` 38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70
- [x] `final.eboot_clean_shader_token_and_no_host_path` {"/app0/assets/shaders": 1, "Program Files": 0, "C:/Program Files": 0, "Git/app0": 0, "C:/": 1, "dgps4-a": 1}
- [x] `final.eboot_embedded_elf_is_a1b86d9f_slice` e_type=0xfe10 slice_equal=True
- [x] `interim.eboot_sha256_7922a2a2_and_host_mangled_shader` host_tokens=1 clean_nul=0
- [x] `final.boot_slice_reaches_title_and_matches_golden` rc=0 ticks=2482 trace=f476557f2ade1144 golden_match=True
- [x] `interim.boot_slice_reproduces_crash_class` rc=1 error=AssetMissing: missing asset: Boot.umap
- [x] `negative_control.minus_3_boot_pins_fails_same_class` rc=1 error=AssetMissing: missing asset: Boot.umap linked=419
- [x] `diff.exactly_3_boot_pins_added` only_final=['analysis/gameplay/blueprint_probe.json', 'analysis/gameplay/extracted/event_scripts/title.json', 'analysis/video/video_inventory.json'] only_interim=[]
- [x] `diff.exactly_4_files_changed_3manifest_eboot` differing=['analysis/video/prepared_movies_manifest.json', 'assets/prepared_movies_manifest.json', 'eboot.bin', 'movies/prepared_movies_manifest.json'] identical=415
- [x] `source.boot_pins_equal_5ad3c14a_tree` [["analysis/gameplay/blueprint_probe.json", true], ["analysis/gameplay/extracted/event_scripts/title.json", true], ["analysis/video/video_inventory.json", true]]
- [x] `source.extracted_tracked_files_identical_except_repo_manifest_drift` present=180 equal=179 diff=['analysis/video/prepared_movies_manifest.json']

## Advisory residual gaps (not hidden)

- **OPENH264_DECODE_OFF**: ELF a1b86d9f / eboot 38ff5b9e contain 0 WelsCreateDecoder and 0 ISVCDecoder; the decode hook factory returns null. Boot/title/boot-slice pass, but PS4 movie/cut-in decode playback is non-functional in this canonical artifact (peer agent-29 built OPENH264=ON ELF 8a3b199b; owner decision pending).
- **REPO_MANIFEST_DRIFT**: canonical source tree 5ad3c14a still commits analysis/video/prepared_movies_manifest.json sha 1df0c144 (165,744 B action policy) while the PKG payload carries uniform720 370f53cf (292,017 B). 179/180 tracked extracted files match; only this manifest differs and the packaged copy is the verified one.
- **CONSOLE_PS4_TEST_PENDING**: No PS4 hardware console is attached to the fleet; the crash fix is verified on host (executed boot slice + payload pins on live-downloaded bytes). Console boot/title/GNM first-light remains PENDING and must be confirmed by a user/console test of the final PKG.


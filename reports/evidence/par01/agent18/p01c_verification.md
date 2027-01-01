# par01 P01-C helper verification (agent-18)

- generated_utc: `2027-01-01T02:23:25Z`
- overall: **PASS_WITH_CAVEATS**

| check | status | detail |
|---|---|---|
| `pins.repo_final_match` | PASS | repo/ and final payload carry the 3 boot pins at expected sha256/bytes |
| `pins.interim_missing_three` | PASS | interim crash package payload lacks all 3 boot pins |
| `pins.boot_config` | PASS | boot_config.json 79292385/43321 identical in repo, final and interim |
| `pins.final_manifest_uniform720` | PASS | final payload carries uniform720 manifest 370f53cf/292017 in movies/, assets/ and analysis/video/ |
| `stale.repo_and_interim_manifest` | MISMATCH | interim payload and stale repo analysis/video/prepared_movies_manifest.json both carry action-policy manifest 1df0c144/165744 (residual repo drift, not in final package) |
| `diff.final_vs_interim` | PASS | final has 3 extra pins; 415 common files identical; 4 changed (3 manifests + eboot) |
| `staging.extras_321` | PASS | 321/321 extras match package-report hashes/bytes (191388946 B) |
| `staging.staged_files_423` | PASS | 421/423 staged files present in extracted payload and hash-clean; only FPKG header files icon0.png/param.sfo absent (extracted tree has keystone) |
| `staging.reproduce_313_plus_8_overrides` | PASS | reproduce.sh extra TSV lists 313 unique extras; remaining 8 are the 7 shader overrides from PS4_SHADER_DIR + uniform720 prepared manifest override |
| `staging.repo_tracked_consistency` | MISMATCH | 176 extras exist as repo files: 175 byte-identical, only analysis/video/prepared_movies_manifest.json differs (repo stale 1df0c144 vs payload 370f53cf); 145 derived extras are not tracked in repo |
| `negctl.baseline_golden` | PASS | clean 5ad3c14a boot slice on final payload reaches title and verifies 319-key golden |
| `negctl.missing_blueprint_probe` | PASS | removing blueprint_probe.json yields AssetMissing Boot.umap, ticks=1, trace 8aa089cfd8f274bd |
| `negctl.missing_title` | PASS | removing title.json yields AssetMissing CS_Title_NewGame, ticks=1, trace 7a16c07247bdba74 |
| `negctl.missing_video_inventory` | PASS | removing video_inventory.json yields MediaPlaybackFailed when the logo payload loads, ticks=48, 12/12 assets loaded, trace lines=26 entries=17; note: the error string embeds the absolute scratch tree path so the trace hash is work-dir dependent (7f2b9c82065f8870); it differs from baseline f476557f2ade1144 |
| `negctl.missing_all_three` | PASS | removing all 3 pins reproduces interim crash fingerprint (AssetMissing Boot.umap, trace 8aa089cfd8f274bd) |
| `negctl.stale_manifest_boot_slice_blind` | INFO | boot slice does NOT read prepared_movies_manifest.json: swapping 370f53cf for 1df0c144 still passes; stale detection must use the movie manifest verifier |
| `manifest.final_manifest_consistent` | PASS | uniform720 manifest 370f53cf matches all 85 packaged movies, summary totals, pack digest a670e088 and all 85 original input sha/bytes |
| `manifest.stale_manifest_detected` | PASS | stale action manifest 1df0c144 is rejected against packaged uniform720 movies: policy mismatch, 19/85 output payload mismatches, output_bytes 376766973 vs 118386369 and pack digest 0ad3fad8 vs actual-payload digest |
| `original.files_and_metadata` | PASS | 6 original cache files match expected sha256/bytes and all repo metadata pins |
| `original.video_inventory_payloads` | PASS | 85/85 original movie payloads read from the original pak at recorded offsets match video_inventory sha256/size (484012981 B); pak index sha1 and footer valid |
| `original.iostore_index` | PASS | iostore package index lists 4201 packages and matches original utoc/ucas hashes |
| `original.blueprint_probe` | PASS | blueprint_probe.json is the 4201-package original probe (0 failed, 275 entries) with Boot.umap/BP_GameMode_Boot/BP_PlayerController_Boot records; fresh rerun from original paks reproduced f65d1295 byte-for-byte |
| `original.title_and_extracted` | PASS | title.json f393fbe3/8457 matches extracted index, contains 4 CS_Title_* assets all present in original iostore; fresh GameplayExtractor rerun reproduces title.json and 58 other data files byte-for-byte; validate_extracted 11778 checks OK |
| `original.boot_config_required_assets` | PASS | boot_config requires 12 assets: all 12 packages exist in original iostore; 3 map to blueprint_probe, 4 to title.json, 5 widget layout JSONs present identical in repo and final payload |
| `artifact.pins` | PASS | final/interim PKG sha256/bytes and md5, final eboot 38ff5b9e (6,904,240 B) vs interim eboot, canonical ELF a1b86d9f all match pins |

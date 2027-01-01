# p95 crash-gate evidence - user PS4 crash on interim TEST package (agent-21)

- Verdict: **ROOT_CAUSE_PROVEN_FINAL_PKG_PENDING**
- Checks: 12/15 passed; failed: ['final_pkg_boot_files_pinned', 'final_pkg_uniform720_manifests', 'final_pkg_closure_passes']
- Crash root cause proven: **True**; fix verified in final package: **False**

Interim package: `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256 `6c411665...3191`, https://gofile.io/d/izfkEH6A

| Check | OK | Detail |
| --- | --- | --- |
| interim_missing_three_boot_files | PASS | `{"fixed_files":413,"interim_files":415,"required":["analysis/gameplay/blueprint_probe.json","analysis/gameplay/extracted/event_scripts/title.json","analysis/video/video_inventory.json"]}` |
| root_vs_interim_diff_exact | PASS | `{"expected_interim_only":["eboot.bin","sce_module/libSceFios2.prx","sce_module/libc.prx","sce_sys/about/right.sprx","sce_sys/keystone"],"fixed_only":["analysis/gameplay/blueprint_probe.json","analysis/gameplay/extract...` |
| interim_closure_fails_boot_umap | PASS | `{"assets_mounted_entries":2681,"boot_phase":"error","boot_reached_title":false,"boot_slice_ok":false,"boot_ticks":1,"checks_passed":14,"checks_total":20,"init_error":"","passed":false,"renders":0,"stages":0,"start_err...` |
| no_title_control_fails_cs_title_newgame | PASS | `{"assets_mounted_entries":2681,"boot_phase":"error","boot_reached_title":false,"boot_slice_ok":false,"boot_ticks":1,"checks_passed":14,"checks_total":20,"init_error":"","passed":false,"renders":0,"stages":0,"start_err...` |
| no_video_inventory_control_fails_mediaplayback | PASS | `{"assets_mounted_entries":2681,"boot_phase":"error","boot_reached_title":false,"boot_slice_ok":false,"boot_ticks":48,"checks_passed":14,"checks_total":20,"init_error":"","passed":false,"renders":0,"stages":0,"start_er...` |
| fixed_root_closure_passes | PASS | `{"assets_mounted_entries":2681,"boot_phase":"title","boot_reached_title":true,"boot_slice_ok":true,"boot_ticks":2482,"checks_passed":50,"checks_total":50,"init_error":"","passed":true,"renders":16,"stages":8,"start_er...` |
| interim_elf_identity | PASS | `{"bytes":7950664,"path":"work\\round4_agent21\\elfs\\interim_d6942f9a.elf","sha256":"d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35","strings":{"/analysis/video/prepared_movies_manifest.json":0,"Boot...` |
| final_elf_identity | PASS | `{"bytes":8424520,"path":"work\\round4_agent21\\elfs\\drunken_goddess_final_be81fbd2.elf","sha256":"be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8","strings":{"/analysis/video/prepared_movies_manifest...` |
| both_elfs_embed_three_boot_paths | PASS | `{"final":{"/analysis/video/prepared_movies_manifest.json":1,"Boot.umap":8,"CS_Title_NewGame":1,"analysis/gameplay/blueprint_probe.json":1,"analysis/gameplay/extracted/event_scripts/title.json":1,"analysis/video/video_...` |
| final_elf_adds_analysis_manifest_path | PASS | `{"final":1,"interim":0}` |
| shader_manifest_pin_8cfd506e | PASS | `{"bytes":3059,"sha256":"8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2","shaders":7}` |
| candidate_tree_boot_pins_match | PASS | `{"boot_pins":{"analysis/gameplay/blueprint_probe.json":{"matches_pin":true,"sha256":"f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"},"analysis/gameplay/extracted/event_scripts/title.json":{"matches_...` |
| final_pkg_boot_files_pinned | FAIL | `{"error":"no --final-pkg-root-dir supplied; no published final package extract verified"}` |
| final_pkg_uniform720_manifests | FAIL | `{"error":"no --final-pkg-root-dir supplied"}` |
| final_pkg_closure_passes | FAIL | `{"error":"no --final-closure supplied"}` |

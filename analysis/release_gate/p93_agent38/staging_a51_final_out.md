# p93 /app0 staging audit (agent-38)

- package-report: `package-report.json` sha256 `00e33bdb7fb504f2205b4a0158286336c9d40bdbb3721d46829845692a404465` (generated 2026-12-30T18:17:21Z)
- package: 2,578,644,992 bytes sha256 `e68992e05c0b95a3ca3de0af6e5371b7cebc229b7ce2dd889c88f848557f7bf6`
- result: **2/7 checks passed**

| Check | Result | Detail |
|---|---|---|
| `report_full_ok` | PASS | mode=full status=ok pkg_bytes=2578644992 pkg_sha256=e68992e05c0b95a3... generated_utc=2026-12-30T18:17:21Z |
| `staging_counts` | FAIL | staged_files=110 assets=96 extras=8 extra_bytes=167796 |
| `gnm_shaders_7_staged` | PASS | staged_shader_entries=['assets/shaders/clear.frag.sb', 'assets/shaders/dg_2d.frag.sb', 'assets/shaders/dg_2d.vert.sb', 'assets/shaders/dg_scene3d.frag.sb', 'assets/shaders/dg_scene3d.vert.sb', 'assets/shaders/tri_static.frag.sb', 'assets/shaders/tri_static.vert.sb'] bad=[] |
| `hard_required_boot_inputs_present` | FAIL | missing_or_mismatch={'analysis/gameplay/blueprint_probe.json': 'missing', 'analysis/gameplay/extracted/event_scripts/title.json': 'missing', 'analysis/video/video_inventory.json': 'missing'} |
| `prepared_movies_manifest_staged_consistent` | FAIL | present=1/3 shas=['1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab'] |
| `prepared_movies_manifest_matches_payloads` | FAIL | manifest_sha256=1df0c14414401366... policy=action videos=85 staged_payloads=0 missing=85 sha_mismatch=0 bytes_mismatch=0 non_1280x720_in_manifest=0 |
| `embedded_elf_is_input_driven_p92_candidate` | FAIL | elf_bytes=8424032 elf_sha256=931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db render_ps4_gnm=ON allowed=['277b75e1', 'be81fbd2'] |

## Observations


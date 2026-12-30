| mode | runs | median mount ms | min..max ms | WS after mount MiB | peak WS MiB | private after mount MiB |
|---|---:|---:|---:|---:|---:|---:|
| base_eager_verify | 3 | 10587.535 | 10514.773..10691.526 | 2209.50 | 2217.91 | 2211.38 |
| base_eager_noverify | 3 | 1304.900 | 1300.964..1313.365 | 2209.59 | 2218.00 | 2211.64 |
| opt_eager_noverify | 3 | 1301.107 | 1300.426..1302.999 | 2209.59 | 2217.96 | 2212.00 |
| opt_lazy_verify | 3 | 9766.496 | 9743.926..9852.355 | 8.31 | 19.18 | 5.71 |
| opt_lazy_noverify | 3 | 42.705 | 41.754..44.306 | 8.58 | 19.21 | 6.26 |

Parity: `{"all_runs_mount_ok": true, "load_hash_identical": true, "load_hashes": ["8502aa7a0f663f53"], "stats_identical": true, "stream_hash_identical": true, "stream_hashes": ["06ea0f08002d0383"]}`

Derived: `{"default_noverify_mount_ms_speedup_vs_base_verify": 247.923, "default_noverify_vs_base_noverify_mount_ms_speedup": 30.556, "default_noverify_ws_mount_mib_reduction_vs_base_verify": 2200.92, "ps4_hdd_20mbs_projection_sec": {"eager_full_read_sec": 110.06, "lazy_boot_read_bytes": 1169828, "lazy_boot_read_sec": 0.0558, "lazy_header_index_bytes": 254393, "lazy_header_index_sec": 0.0121, "note": "PENDING-HARDWARE projection at runtime_constraints.md 20 MB/s HDD sequential read; ignores seeks, decompression, catalog validation and CPU time; bundle is the synthetic manifest whose total bytes are 95.19% of the real bundle and whose index section is byte-identical in size", "synthetic_manifest_total_bytes": 2308228829, "real_manifest_total_bytes": 2424889454, "real_bundle_full_read_sec": 115.63, "resident_raw_bytes_loaded_at_mount": 915435}, "verify_keep_mount_ms_speedup": 1.084, "verify_keep_peak_mib_reduction": 2198.73, "verify_keep_ws_mount_mib_reduction": 2201.19}`

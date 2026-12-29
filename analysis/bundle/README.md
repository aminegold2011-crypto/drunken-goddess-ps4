# Reference game bundle metadata (`analysis/bundle/`)

Metadata-only copy of the reference `x12` full game bundle build produced by
`tools/assets/build_game_bundle.py` (see `docs/ps4/bundle_build.md`). No
payloads are committed here: the 10 `.dgpack` packs (2,424,889,454 bytes) and
85 loose videos (118,386,369 bytes) stay in the gitignored build output /
agent cache; `SHA256SUMS`, `sha256_index.json` and `bundle_lock.json` pin every
byte.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `bundle_lock.json` | 21,241 | `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5` |
| `sha256_index.json` | 15,061 | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| `SHA256SUMS` | 8,165 | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |
| `budget_report.json` | 22,408 | `b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701` |
| `budget_report.md` | 12,939 | `1d54afa8cd36f13a70783ec2f3b2e612288c587d2279a54f110a5d321525e2f0` |
| `bundle_report.json` | 60,932 | `079315377c7abcca139fb5e1a7700f047e9185d3baa7badc65d25bba9be1ca71` |

## Reference build facts

- Build ID `game-bundle-v1`, generated UTC `2026-01-01T00:00:00Z`, video
  variant `uniform720` (`analysis/video/video_fragment_uniform720.json`).
- 11/11 registry fragments (x01-x11), 2,633/2,633 entries, 0 gaps.
- 10 packs / 2,548 packed entries / 2,424,889,454 bytes; 85 loose videos /
  118,386,369 bytes; total payload 2,543,275,823 bytes of the 2.5 GiB
  (2,684,354,560 byte) ceiling; headroom 141,078,737 bytes.
- Verification: `build_manifest.py --verify`, independent
  `validate_asset_manifest.py --verify-payloads`, `dgpack.py verify` on all 10
  packs, and the C++ `dgpack_probe` reader on all 10 packs / 2,548 entries all
  passed; `--check-determinism` compared 101/101 artifacts with 0 mismatches.

## Reproduce

On the current tree `x01`/`x04`/`x05` are merged, so the canonical command takes
no overlay (payload roots staged under `C:\dgps4-cache\analysis\`):

```powershell
python tools\assets\build_game_bundle.py `
  --video-variant uniform720 `
  --out build\assets\bundle_uniform720 `
  --clean --check-determinism --json
```

The original reference build was produced before those three branches merged
with `--fragment-overlay C:\dgps4-cache\analysis\x12_overlay\repo` (supplying
the x01/x04/x05 fragments and x04/x05 `data/` payloads); `--fragment-overlay`
remains available to reproduce that historical input set. Pack sizes, entry
counts and per-pack hashes are tabulated in `budget_report.md`;
convert/reconstruct payloads never belong in git.

**Cross-check (`q07`):** the committed fragments match `bundle_lock.json` for
`x01`-`x09`; `x10` (CRLF vs LF hash/size: lock 60,170 B `7feb5f94...`, current
58,122 B `326d39c7...`) and `x11` (lock `b1655f48...` pre-`b18`, current
`b00a5094...` after `b18` `91a5edb`) differ. See
[`../../docs/project_status.md`](../../docs/project_status.md) section 2.2.

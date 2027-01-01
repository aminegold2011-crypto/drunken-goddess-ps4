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
| `bundle_lock.json` | 21,241 | `796a2fa3856ea90a7df7178b2115a72933250ac849410f2abd43b53d99540246` |
| `sha256_index.json` | 15,061 | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| `SHA256SUMS` | 8,165 | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |
| `budget_report.json` | 22,408 | `efc2de94094a03ab7fb9c25e8ae59cdc99faa1e1b4b7fbf1b637b445ffca6d1c` |
| `budget_report.md` | 12,939 | `7bcc9bda182663ef614ec8c6c471a854d54763569da6973f409596842317a011` |
| `bundle_report.json` | 60,932 | `4e0e2071cf22abb6e54a236991b339b3d7c5565f9355005b71219522427c28d8` |

## Reference build facts

- Build ID `game-bundle-v1`, generated UTC `2026-01-01T00:00:00Z`, video
  variant `uniform720` (`analysis/video/video_fragment_uniform720.json`).
- fix09 (2027-01-01) refreshed the x10/x11 fragment pins in `bundle_lock.json`,
  `budget_report.json`, `budget_report.md` and `bundle_report.json` to match the
  canonical committed fragments: x10 = 58,168 B / `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`
  (identical to `video_fragment.json`), x11 = 2,993 B /
  `af8d1689d59af8ef4a7c9d955f0c138863e3d45219ae0236aa2e9bc1cb59ab3c`. Manifest,
  pack, loose-video hashes and totals are unchanged; `budget_report.json` keeps
  `resolution: overlay` provenance for x01/x04/x05 from the original overlay build,
  and `package_full.py` `REFERENCE_SHA256["bundle_lock.json"]` was refreshed to
  the new lock hash; `tools/assets/check_movie_pins.py` verifies all of these pins.
- 11/11 registry fragments (x01-x11), 2,633/2,633 entries, 0 gaps.
- 10 packs / 2,548 packed entries / 2,424,889,454 bytes; 85 loose videos /
  118,386,369 bytes; total payload 2,543,275,823 bytes of the 2.5 GiB
  (2,684,354,560 byte) ceiling; headroom 141,078,737 bytes.
- Verification: `build_manifest.py --verify`, independent
  `validate_asset_manifest.py --verify-payloads`, `dgpack.py verify` on all 10
  packs, and the C++ `dgpack_probe` reader on all 10 packs / 2,548 entries all
  passed; `--check-determinism` compared 101/101 artifacts with 0 mismatches.

## Reproduce

```powershell
python tools\assets\build_game_bundle.py `
  --fragment-overlay C:\dgps4-cache\analysis\x12_overlay\repo `
  --video-variant uniform720 `
  --out build\assets\bundle_uniform720 `
  --clean --check-determinism --json
```

The overlay holds the x01/x04/x05 fragments (and x04/x05 `data/` payloads)
from branches `agent-39/x01`, `agent-42/x04` and `agent-26/x05` until those
branches merge into `main`. Pack sizes, entry counts and per-pack hashes are
tabulated in `budget_report.md`; convert/reconstruct payloads never belong in
git.

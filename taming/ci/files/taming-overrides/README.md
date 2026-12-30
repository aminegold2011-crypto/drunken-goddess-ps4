# Taming repair overlay (tam01-tam05 fixes)

This directory mirrors the prepared `UnityProject/` layout. The CI workflow runs
`scripts/taming/apply_taming_overlay.py taming-overrides UnityProject` after
extracting the AssetRipper export and before importing with Unity.

Rules enforced by `apply_taming_overlay.py`:

- Only top-level `Assets/`, `Packages/` and `ProjectSettings/` directories are
  copied. `README.md` and `manifest.json` at the overlay root are ignored so
  this README can live here.
- Every file must be a text fix (no `.dll`, `.exe`, `.png`, `.wav`, `.ipa`,
  archives or other binary assets; files with NUL bytes are rejected).
- Symlinks are rejected and paths must be relative to the overlay root.
- At least one overlay file is required; an empty overlay fails the CI job with
  a clear error instead of building the raw, non-compiling export.

Populate this directory from the tam01-tam05 deliverables, for example:

- `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/*.cs` — clean DOTween
  module fixes from tam02 (raw export has 2 parse errors and 236 semantic
  errors in `Assembly-CSharp-firstpass`).
- `Assets/Scripts/Assembly-CSharp/*.cs` — recovered `Assembly-CSharp` fixes
  from tam02 (raw export has 16 files with 217 IL-recovery marker matches and
  142 Roslyn syntax errors).
- `Packages/manifest.json`, `ProjectSettings/*` and any URP/shader/text/scene
  fixes from tam01/tam03/tam04/tam05 that are text files.

After changing overlay contents, bump the `overlay_revision` workflow input
(or the `OVERLAY_REVISION` default) so the `UnityProject/Library` cache key
changes.

# tam12 helper slice agent-2 — wave-2 MDRG candidate scripts

Turnkey tooling and independently rebuilt candidate bundle for the tam12
Taming wave-2 MDRG push/CI slice. No token, binary or game asset is stored here.

## Contents

- `candidate/` — 452 files, 3,950,071 B (447 payload files, 3,777,935 B):
  `.github/workflows/taming-ios.yml` (overlay revision 3, export run
  52770793666), `scripts/taming/apply_taming_overlay.py` (deletions.json-aware),
  `taming-overrides/**` (tam02 233 + tam04 94 + tam05 89 + tam05-scene 1 +
  tam09 2 + tam10 12 + tam11 10 + tam12-shaders 2 + tam12-markers-partial 4;
  add 95, replace 352, deletions 6), `manifest.json`, `deletions.json`,
  `README.md`.
- `make_marker_overrides.py` — generates the 4 IL-faithful hard-marker overrides
  (5 markers -> 0) from a base script tree (`--base` raw export or wip_partial);
  HStatusPage false path uses `return;` per a30 IL audit. Remaining raw Cpp2IL
  markers stay and are labelled PARTIAL/UNRECOVERED (not full 0/0).
- `build_wave2_candidate.py` — rebuilds `candidate/` from the tam07 candidate +
  wave-2 clean overrides + marker overrides + a52 fixed UI shaders; regenerates
  manifest/deletions/README and bumps overlay_revision 3.
- `install_candidate.py` — installs/verifies `candidate/` into an MDRG checkout
  (`--check-only`, hash/forbidden-extension/NUL guards).
- `audit_candidate.py` — audits candidate manifest, workflow defaults, payload
  hashes, labels, effective-tree hard markers, optional `--applied` project and
  `--preflight-json`.
- `publish_and_dispatch.py` — REST-only branch publish (no local git push) +
  `taming-ios.yml` workflow_dispatch mode=compile + poll + logs using
  `MDRG_FLEET2_TOKEN` (fleet2 admin token). `--probe-only`/`--dry-run` report
  token permissions without printing the token.
- `evidence/` — verified outputs (build, marker overrides, audit, preflight,
  overlay apply idempotency, tam05 verify 15/15, install check, token probe,
  owner a38 candidate comparison, SHA-256 list).

## Rebuild

```powershell
python make_marker_overrides.py --base <prepared-run707-project> --out <markers> --labels-out labels_markers.json
python build_wave2_candidate.py --tam07-candidate <tam07 candidate> --pristine <prepared-run707-project> `
  --out candidate --wave2 tam09=<tam09 overrides> --wave2 tam10=<tam10 overrides> --wave2 tam11=<tam11 overrides> `
  --marker-dir <markers> --marker-source tam12-markers-partial --labels labels.json `
  --extra-overlay tam12-shaders=<a52 candidate_fix/taming-overrides> --overlay-revision 3 --export-run-id 52770793666
```

## Publish + dispatch (fleet2 admin token required; never commit it)

```powershell
$env:MDRG_FLEET2_TOKEN = "<aminegold1970-bot admin token>"
python publish_and_dispatch.py --candidate candidate --all --branch tam12/candidate `
  --export-run-id 52770793666 --overlay-revision 3 --logs-dir evidence/ci-logs --json-out evidence/publish_dispatch.json
```

On agent-2 the only token is `PROJECT_TOKEN` (aminegold2011-crypto, `push=false`,
`admin=false` on `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`), so
push + dispatch are blocked there; see `evidence/token_probe_readonly.json`.
The owner bundle at `origin/agent-38/tam12` (`taming/tam12/candidate`,
commit 83a54ad0562a26aae901f3d87c52789dc6d1f52b) has the same 452 paths and is
byte-identical on 446/447 payload files (HStatusPage.cs differs only in comment
wording; same `return;` code).

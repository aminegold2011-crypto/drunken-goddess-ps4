# p93 agent-56 audit tools

Independent host-side audit of the published `ps4-fake-pkg-v2.1` release
(tag `35e15dee`, release `504364633`, canonical single-file PKG
`c1d9a22a...` / 2,784,952,320 B) and original-game comparison.

## Script

`audit_p93_agent56.py` re-runs every check behind
`reports/helpers/p93-agent-56.md` and writes 8 JSON evidence files to
`reports/evidence/p93/agent56/` (override with `--out-dir`).

Sections: release asset alignment, PKG identity, p30 verifier reproduction,
14 negative controls, reproducibility provenance, live evidence chain,
original-game comparison.

## Inputs

Default work dir `C:\dgps4-a56\work\p93_agent56`:

- `fresh_assets/` - all 8 GitHub release assets downloaded fresh from the
  API asset URLs (`build-info.txt`, `final_delivery.json`,
  `live_release_verification_v21.json`, `package-report.json`,
  `release-manifest.json`, `reproduce.sh`, `SHA256SUMS.txt`,
  `verify_p30_release_v21_artifact.json`).
- `release_live_0150.json` - GitHub API response for
  `releases/tags/ps4-fake-pkg-v2.1` (or pass `--release-json`).
- `pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` - local copy of the canonical
  PKG (or pass `--pkg`; without it the PKG-dependent sections are reported
  as skipped).
- `C:\dgps4-cache\original` - original UE5 core + game, restored with
  `python bin\ps4-fetch.py ensure` (or pass `--original-root` /
  `--skip-original`).
- The script itself extracts the tag verifier, tag-tree `analysis/bundle_v2`
  reference, `prepared_movies_manifest.uniform720.json` (from
  `origin/agent-12/help-p93`), `video_inventory.json`, `blueprint_probe.json`
  and `title.json` from the local git clone (`git cat-file`).

## Commands used

```powershell
cd C:\dgps4-a56
python bin\ps4-fetch.py ensure

# fresh release assets + API capture (PowerShell)
$work = "C:\dgps4-a56\work\p93_agent56"
New-Item -ItemType Directory -Force "$work\fresh_assets" | Out-Null
$r = Invoke-WebRequest -UseBasicParsing `
  -Uri "https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1" `
  -Headers @{ "User-Agent" = "agent56-p93-audit"; "Accept" = "application/vnd.github+json" }
[System.IO.File]::WriteAllText("$work\release_live_0150.json", $r.Content)
($r.Content | ConvertFrom-Json).assets | ForEach-Object {
  Invoke-WebRequest -UseBasicParsing -Uri $_.browser_download_url `
    -Headers @{ "User-Agent" = "agent56-p93-audit" } -OutFile "$work\fresh_assets\$($_.name)"
}

# canonical PKG copy (from peer a30 canonical release stage, 80.5 s)
New-Item -ItemType Directory -Force "$work\pkg" | Out-Null
scp -o BatchMode=yes agent-30:"C:/dgps4-a30/work/p93_a44_final_p95p87/release_stage_single/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg" `
  "$work\pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"

# audit (95.4 s on a56, rc=0)
cd C:\dgps4-a56\repo
python tools\ps4\p93\agent56\audit_p93_agent56.py
```

## Scope / limits

Host-side only: verifies release metadata, tag/asset alignment, PKG byte
identity, verifier behaviour and original-game asset correspondence. It does
not boot the PKG on PS4 hardware and does not download the PKG from gofile
(the live download evidence is the peer-run raw JSON in
`reports/evidence/p93/agent59/a59_freshdl_official.json`, hash-checked against
its tag blob).

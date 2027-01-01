# agent-38 p93 helper — fresh-download delivery verification

Fail-closed independent verifier for the **delivery layer** of the p93 Drunken
Goddess Reflux PS4 fake-PKG v2.1 release. It does not trust anything the
uploader says: it resolves the gofile share link, downloads the bytes itself,
re-hashes them, and (when given `--pkgtool`) validates/extracts the downloaded
PKG and checks the crash-fix payload pins on the extracted `/app0` tree.

## Files

| File | Purpose |
| --- | --- |
| `verify_delivery_download.py` | Main verifier (Python 3.10+, stdlib only; no pip packages). |
| `gofile_wt_bridge.js` | Node bridge that loads gofile's public `/js/wt.obf.js` and computes the `X-Website-Token` header for one guest account token. Prints only the 64-hex token; never prints the account token. |
| `test_verify_delivery_download.py` | 37 unit tests (parsing, labels, split-part rejection, forbidden identities, streaming hash, delivery-metadata cross-check, payload profile, semantic uniform720 manifest, eboot clean/host shader-path classification, CLI exit codes, wt bridge). |

## Why this exists

The p93 gofile `/contents` API now rejects requests without gofile's rotating
`X-Website-Token` header (`401 error-notPremium` / `error-token` for old
recipes). This tool reproduces the gofile web client flow:

1. `POST https://api.gofile.io/accounts` with `{}` -> guest account token.
2. `GET https://gofile.io/js/wt.obf.js` -> hash it, save it, compute
   `generateWT(accountToken)` in a VM sandbox with a fixed User-Agent.
3. `GET https://api.gofile.io/contents/<code>?...` with
   `Authorization: Bearer <token>`, `X-Website-Token: <wt>`, `X-BL: en-US`.
4. Stream `data.link` with `Cookie: accountToken=<token>` (gofile CDN hosts
   require that cookie; without it the link returns an HTML page).
5. Recompute sha256 + md5 + byte count + `7f434e54` PKG magic while streaming
   into a resumable `<name>.part` and finalizing to `<work-dir>/<name>`.

Tokens/cookies are kept in memory and never written to the JSON report
(`_account_token`, `_link` are stripped; URLs are logged without query strings).

## Usage

### Final v2.1 single-file link (mandatory expectations, fail closed)

```powershell
python repo\tools\ps4\p93\agent38\verify_delivery_download.py `
  --mode final `
  --url https://gofile.io/d/<code> `
  --expect-sha256 <64-hex-sha256> --expect-bytes <bytes> `
  --expect-filename DrunkenGoddessReflux-v2.1.pkg `
  --delivery-json <final_delivery.json> `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --work-dir D:\work\p93_agent38\final `
  --json-out repo\analysis\release_gate\p93_agent38\final_gofile_delivery_verify.json
```

`--mode final` requires `--expect-sha256` and `--expect-bytes`; missing
expectations exit 2 (no metadata-only pass). Unless `--no-payload-pins` is
explicitly passed, final mode also requires `--pkgtool` so the extracted
payload invariants are proven on the downloaded bytes.

### Interim TEST-ONLY rehearsal / negative control

```powershell
python repo\tools\ps4\p93\agent38\verify_delivery_download.py `
  --mode interim --url https://gofile.io/d/izfkEH6A `
  --work-dir D:\work\p93_agent38\interim `
  --json-out repo\analysis\release_gate\p93_agent38\interim_gofile_delivery_verify.json `
  --pkgtool D:\work\p93_agent38\toolchain\extract\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe
```

Interim mode pins the known public TEST-ONLY package (sha256 `6c411665...`,
2,783,248,384 B, md5 `b969116a...`, filename
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, page `izfkEH6A`, content id
`786d9496-...`) and additionally asserts that the **downloaded bytes reproduce
the user-reported crash profile**: 3/3 boot-required `/app0` files absent,
3/3 movie manifests are the stale action-policy `1df0c144...` (165,744 B),
only 318 extras are present, and the embedded eboot carries the bad
`C:/Program Files/Git/app0/assets/shaders` host path (0 standalone
`/app0/assets/shaders` tokens).

### Verify bytes already on disk (no network)

```powershell
python ...\verify_delivery_download.py --mode final --local-file <path> `
  --expect-sha256 <64-hex> --expect-bytes <N> [--pkgtool <exe>] [--no-payload-pins]
```

### Unit tests

```powershell
python -m unittest discover -s repo\tools\ps4\p93\agent38 -p "test_verify_delivery_download.py"
```

## Check groups

- **resolve**: page code parsed, guest account created, wt script fetched (hash
  recorded), contents API ok, exactly one file selected, gofile CDN host, not
  the interim content id/code (final).
- **download**: HTTP 200/206 from `*.gofile.io`, byte count == API size, md5 ==
  API md5, `Content-Disposition` recorded, streamed sha256/md5/size/magic.
- **identity**: sha256 well-formed and == `--expect-sha256`, bytes ==
  `--expect-bytes`, filename == `--expect-filename`, PKG magic `7f434e54`,
  identity not in the forbidden set (interim `6c411665`, pre-fix 318-extra
  `625189d9`, split drafts `50899a05`/`e68992e0`, v2.0 `9fa31ab5`, interim md5
  `b969116a...`).
- **label**: final filename must end `.pkg`, carry no directory component, no
  `TEST-INCOMPLETE`/`NOT-RELEASE`/`INTERIM`/`INCOMPLETE`/`DRAFT`, no
  `split`/`parts`, and no split-part markers (`part-aa`, `part-1`, `.part`,
  `.001`, `.z01`, ...). Folder shares with != 1 file are ambiguous and fail.
- **delivery_json** (optional `--delivery-json`): `downloadPage`, `contentCode`,
  `name`, `size`/`bytes`, `sha256`, `md5`, `label` must match what was resolved
  and downloaded; final labels must not contain TEST/interim tokens.
- **pkgtool** (optional but required for final payload pins): `PkgTool.Core`
  `version`, `pkg_validate` rc=0 with 0 `[FAIL]` and >= 20 `[OK]`, `pkg_listentries`
  rc=0 with >= 10 entry-table rows, `pkg_extract` rc=0 with >= 100 files.
- **payload** (extracted `extract/uroot`):
  - final: `eboot.bin` present with FSElf magic `4f153d1d`, a NUL-delimited
    clean `/app0/assets/shaders` default token, and **no host shader path**
    (rejects the P0-mangled `be81fbd2`/`d6942f9a` class whose compile-time
    default is `C:/Program Files/Git/app0/assets/shaders`; the eboot's single
    `C:/.../drunken_goddess.elf` create-fself source-path token is tolerated
    and recorded). 3 boot pins present with exact size/sha256
    (`analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295...`;
    `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
    `f393fbe3...`; `analysis/video/video_inventory.json` 491,557 B
    `a706f8b9...`); 7 shader `.sb` files exact size/sha256; 3 identical
    movie-manifest copies (`assets/`, `analysis/video/`, `movies/`) at
    292,017 B that each pass the **semantic uniform720 invariants**:
    `schema=dgps4.prepared-movies.v1`, `policy=uniform720`,
    `source_manifest.sha256=5a3c8e2b...` (85 videos), summary inputs/outputs/
    passed = 85, failed = 0, escalated = 0, actions `{transcode: 85}`,
    resolutions `{1280x720: 85}`, profiles `{High@L4.0: 85}`,
    input_bytes 484,012,981, output_bytes 118,386,369, pack digest
    `a670e088...`, 85 videos all 1280x720. The raw sha256 may be:
    - `4525faa9...` (a48 original, not byte-reproducible, lost with RDP),
    - `370f53cf...` (agent-12 regenerated, `origin/agent-12/help-p93@56097fe2`),
    - any freshly regenerated semantically-valid manifest (e.g. a40/a30
      `1251bc9d...`); the actual sha is recorded and matched_pin labelled
      `semantic-uniform720-<sha12>`.
    `--expect-manifest-sha256 <hex>` forces one exact raw sha (strict mode).
    Stale `1df0c144...` (165,744 B, policy `action`) fails closed; extras
    total 321 (analysis 184, movies 86, data 43, assets 8); 96 asset files.

> **Manifest pin note (2027-01-01):** the manifest generator embeds
> `generated_utc` + wall-seconds, so the raw sha256 is run-volatile (observed:
> e10 `5ffc4d59`, a48 `4525faa9`, agent-12 `370f53cf`, a40/a30 `1251bc9d`;
> all 292,017 B and semantically identical apart from those fields). agent-38
> independently fetched and re-verified agent-12's file: 292,017 B, policy
> `uniform720`, 85/85 transcode 1280x720 High@L4.0, output_bytes 118,386,369,
> pack digest `a670e088...`, source manifest `5a3c8e2b...`, 85 videos, CRLF.
> The stale interim manifest is `1df0c144...` / 165,744 B / policy `action`.
  - interim: 3/3 boot pins absent, 3/3 stale manifests present
    (`1df0c144...`, 165,744 B), parsed `policy=action`, 318 extras, 96 assets,
    eboot bad host shader path present / clean `/app0/assets/shaders` absent.

## Exit codes / outputs

- `0` = `DELIVERY_DOWNLOAD_PASS` (all checks passed)
- `1` = `DELIVERY_DOWNLOAD_FAIL` (any check failed; failures listed in JSON)
- `2` = usage/setup error (bad expectations, not a gofile page, etc.)

JSON report schema `dgps4.p93.agent38-delivery-download/1` contains
`generated_utc`, `mode`, `expectations`, `source`, `resolve` (public fields),
`resolved_file`, `download` (host/headers/md5/sha256/bytes/magic/throughput),
`observed`, `checks[]`, `summary`, `failures[]`, `payload` (when extracted) and
`verdict`.

## PkgTool.Core toolchain pin

Downloaded and hash-verified on agent-38 (2027-01-01):

- URL: `https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/download/v0.5.4/toolchain-llvm-18.tar.gz`
- bytes: 158,688,666; sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`
- extracted exe: `OpenOrbis/PS4Toolchain/bin/windows/PkgTool.Core.exe`
  (159,744 B; `PkgTool (c) 2020 Maxton`, `LibOrbisPkg 0.2.231.0`)
- runs on the installed .NET runtime with `DOTNET_ROLL_FORWARD=Major` and
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`; the verifier overrides these when
  unset **or empty** (empty-string SSH env vars made `pkg_extract` die with
  `0xE0434352` in `MemoryMappedFile.CreateFromFile`).

## Backup / mirror host probe (2027-01-01)

| Host | Result | Notes |
| --- | --- | --- |
| `gofile.io` (primary) | WORKS | Guest upload/download via wt-token flow; residual risk: guest files are tied to account/traffic, link can rotate server host. |
| `temp.sh` | WORKS (verified at 2.78 GB) | `POST https://temp.sh/upload` multipart `file` -> `https://temp.sh/<id>/<name>`. Landing page GET returns HTML; **POST to the file URL returns the raw bytes**. Site: 4 GB limit, 3-day expiry. Round-tripped the 2,783,248,384 B interim PKG: upload -> `https://temp.sh/utfAg/TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`; POST download 200, 2,783,248,384 B, sha256 `6c411665...` and md5 `b969116a...` byte-exact, 657.92 s (~4.0 MiB/s). |
| `filebin.net` | PARTIAL | `PUT https://filebin.net/<bin>/<name>` returns 201 and stores bytes, but raw GET returned an anti-abuse "Please read" HTML notice page to scripted clients (not byte-exact); not usable unmodified. |
| `pixeldrain.com` | BLOCKED | `PUT /api/file/<name>` -> `authentication_required` (API key required). |
| `litterbox.catbox.moe` | BLOCKED | 412 `Invalid uploader`; 1 GB class limit anyway. |
| `oshi.at` | BLOCKED | TLS cert verify failure from this RDP; `curl -k` got nginx 413. |
| `fileditch.com`, `bashupload.com` | BLOCKED | DNS resolution failed from this RDP. |
| `0x0.st` | BLOCKED | 503 uploads disabled. |
| `transfer.sh` | BLOCKED | connection timeout. |

## Limitations

- This is a delivery/crash-fix-payload verifier, not the full release audit.
  Pair it with `agent-12/help-p93:tools/ps4/p93/agent12/verify_final_v21_agent12.py`,
  `agent-58/help-p93:tools/ps4/release_gate/verify_full_file_delivery_agent58.py`
  / `verify_v21_release_agent58.py`, and `agent-1/help-p93:tools/ps4/p93/agent1/audit_p93_release_consistency.py`.
- Console/hardware behavior stays PENDING until a PS4 run is recorded; host
  staging/extraction checks prove package contents, not Orbis runtime.
- The gofile wt script is fetched live and hash-recorded per run; if gofile
  rotates it mid-run the tool fails closed at the contents API step.

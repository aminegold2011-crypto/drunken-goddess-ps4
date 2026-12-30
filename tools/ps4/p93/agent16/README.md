# p93 helper tools (agent-16)

Independent verification assets for the PKG v2.1 repack (task `p93`, split 4/6 of `p28`).

## `verify_v21_provenance.py`

Fail-closed provenance + artifact verifier for the published `ps4-fake-pkg-v2.1`
GitHub release. Stdlib only.

What it checks:

- GitHub release `ps4-fake-pkg-v2.1` exists, is not a draft, and carries exactly the
  7 expected assets (2 split PKG parts + 5 metadata files); each downloaded asset is
  checked against the GitHub API size + sha256 digest (cached re-runs re-hash).
- Split parts in `release-manifest.json` are re-hashed, joined in order, and the
  joined PKG magic (`7f434e54`), size and sha256 match the manifest.
- `SHA256SUMS.txt` covers every shipped part + metadata file and every digest matches.
- `package-report.json` is a full-mode `status=ok` report whose embedded ELF sha256 /
  bytes equal the expected final p92 GNM-ON ELF (and are not the old p21 ELF
  `796913c1...`), whose eboot is a valid fSELF record, whose `pkg_validate` is
  >= 28 OK / 0 FAIL, and whose `pkg_extract` checked/matched count equals the inner
  staged file count (>= 108).
- Staging extras are exactly 8: 7 GNM `.sb` shaders plus
  `assets/prepared_movies_manifest.json`; optional `--shader-manifest` pins each
  shader file's size + sha256 to the manifest produced by the final p92 build.
- Bundle reference invariants: `bundle-uniform720-v2` reference verified, 10 packs /
  2681 entries / 85 loose, 2,563,189,791 payload bytes, manifest.json sha256
  `e74af7a2...` bytes 1,131,680, lock complete.
- `build-info.txt`: flat ELF/eboot/PKG hashes+sizes, `package_mode=full`,
  `split_release=1`, `split_chunk_bytes=1992294400`, bundle reference verified,
  extract counts; `--require-render-gnm-on` additionally requires `render_ps4_gnm=ON`.
- Optional `--p30-verifier tools/ps4/release_gate/verify_p30_release.py` runs the
  p30 gate in artifact mode (`--release-dir --full-pkg --expected-sha256
  --expected-bytes --reference-dir --json-out`) against the re-downloaded assets and
  requires `verdict=PASS`.

Exit codes: `0` all checks passed, `2` verification failed, `1` usage error.

### Example (post-publish live re-download)

```bash
python tools/ps4/p93/agent16/verify_v21_provenance.py \
  --tag ps4-fake-pkg-v2.1 \
  --expected-elf-sha256 <final p92 ELF sha256> \
  --expected-elf-bytes <final p92 ELF bytes> \
  --require-render-gnm-on \
  --shader-manifest <p92 out>/shader-manifest.json \
  --prepared-manifest analysis/video/prepared_movies_manifest.json \
  --p30-verifier tools/ps4/release_gate/verify_p30_release.py \
  --reference-dir analysis/bundle_v2 \
  --work-dir <scratch>/p93-live \
  --json-out reports/evidence/p93-agent16/live_verification.json
```

`--release-dir <dir>` skips the GitHub API download and verifies an already-downloaded
release directory (parts + metadata files); the joined PKG is re-assembled under
`--work-dir`.

## `test_verify_v21_provenance.py`

13 unit + negative-control tests on synthetic release fixtures: well-formed v2.1
passes; old p21 ELF hash, wrong expected ELF, v2.0 five-shader/six-extra layout,
missing prepared manifest, `render_ps4_gnm=OFF`, wrong ELF bytes, tampered part hash,
missing/bad `SHA256SUMS.txt`, extract count mismatch, wrong bundle reference label,
shader manifest hash mismatch and a bad CLI hash argument all fail closed.

```bash
python tools/ps4/p93/agent16/test_verify_v21_provenance.py
```

## Strict entry audit (copied from `agent-16/help-p28`)

`tools/ps4/p28/agent16/entry_audit.py` audited the p28 runtime-entry slice on the
p91/p92 integrated tree and final ELF:

```bash
python tools/ps4/p28/agent16/entry_audit.py source --repo-root <integrated tree>
python tools/ps4/p28/agent16/entry_audit.py elf --elf <final p92 ELF>
```

See `tools/ps4/p28/agent16/README.md` for the full check list (10 source checks,
7 ELF checks, 5 runtime `STATE`/`STATE_SUMMARY` log checks).

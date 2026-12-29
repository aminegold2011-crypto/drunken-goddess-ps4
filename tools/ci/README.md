# CI repository hygiene audit (`tools/ci/audit_repo.py`)

`audit_repo.py` enforces the clean-room port's repository hygiene policy with
only the Python standard library. It audits the committed/working tree and git
history for:

- **Forbidden original game artifacts** — UE/IoStore packages, cooked assets,
  executables, audio/video/images/fonts, archives, raw frame containers, PS4
  packages and credential material (`.exe/.dll/.pak/.ucas/.utoc/.wav/.wem/
  .ogg/.mp3/.mp4/.png/.ttf/.otf/.uasset/.uexp/.ubulk/...`). A small explicit
  allowlist of deterministic synthetic fixtures/renderer goldens is permitted
  (pinned by SHA-256 and size cap).
- **Secret-like literals** — GitHub/AWS/Slack/Google/OpenAI/Anthropic/Tailscale/
  Stripe/GitLab/npm/PyPI/Docker tokens, private-key blocks, JWTs, URL-embedded
  credentials, literal bearer tokens, literal credential assignments and
  non-empty `password:` YAML input defaults. Reported values are always redacted.
- **Oversized files** — files/blobs larger than the configured threshold
  (default `5 MiB` = `5,242,880` bytes) are violations.
- **`.gitignore` coverage** — verifies that the root `.gitignore` actually
  ignores representative paths for every forbidden extension, original dump
  directory (`original/`, `dgps4-cache/`), runtime/build directory and
  credential filename pattern.

## Usage

Run from the repository root:

```sh
python tools/ci/audit_repo.py
```

Audit the tree and history of a specific ref without checking it out:

```sh
python tools/ci/audit_repo.py --ref origin/main --history-ref origin/main
```

Useful options:

```text
--root PATH                 repository root (default: parent of tools/ci)
--ref REF                   audit tree at git ref instead of working tree
--history-ref REF           history ref to audit (default: HEAD in a git repo)
--skip-history              audit only the tree
--max-file-bytes N          size threshold in bytes
--max-file-mib N            size threshold in MiB (overrides --max-file-bytes)
--strict-history-secrets    make historical secret warnings fatal
--show-allowlist            print allowlist paths with synthetic provenance
--json                      machine-readable output (secret values never included)
```

Exit codes: `0` = PASS, `1` = hygiene violations, `2` = usage/git error.

## CI usage

The check needs no third-party packages and no original game files. Checkout
full history so the history audit sees more than the synthetic shallow clone
(if the clone is shallow the tool prints a note and scans what is available):

```yaml
jobs:
  repo-hygiene:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Repository hygiene audit (system python3 3.8+; stdlib only)
        run: python3 tools/ci/audit_repo.py --ref origin/main --history-ref origin/main
```

Local pre-push check (fast; skips history):

```sh
python tools/ci/audit_repo.py --skip-history
python tools/ci/test_audit_repo.py
```

## Allowlist policy and current synthetic entries

The allowlist lives in `ALLOWED_FIXTURES` inside `audit_repo.py`. Every entry is
an explicit repository-relative path with:

- a pinned `sha256` of the exact fixture bytes (tampering/replacement fails),
- a `max_bytes` sanity cap,
- `reason` and `generator` fields documenting synthetic provenance.

There are currently **16 allowlisted paths** (15 in the current tree + 1
historical):

- `tests/fixtures/dgpack/sample.dgpack` — synthetic `.dgpack` v1.0 pack built
  by `tools/assets/make_fixture.py` from 13 synthetic payloads.
- `tests/fixtures/dgpack/source/**` (11 `.bin` files: audio `beep_pcm16.bin`,
  font atlas `synthetic_glyphs.bin`, misc `empty*.bin`, `mixed_8k_*.bin`,
  `random_2k.bin`, `repetitive_48k.bin`, textures `checker_rgba.bin`,
  `gradient_r8.bin`, video `intro_rgb24.bin`) — deterministic bytes emitted by
  `tools/assets/make_fixture.py` (DGFIX headers / SHA-256 counters / patterns).
- `tests/render/golden/{triangle_32x32,quad_64x48,textured_32x32}.ppm` —
  procedural CPU-renderer golden frames emitted by
  `dg_render_tests --emit-golden` from synthetic scenes in
  `tests/render/test_renderer.cpp`.
- `tests/assets/fixtures/synthetic.dgpack` (**historical only**, removed from
  the current tree) — superseded deterministic synthetic prototype fixture
  added in commit `31c7c56` by `tests/assets/synthetic_fixture.py`; allowlisted
  so the immutable history audit passes without a force-push.

Adding a new binary fixture/golden requires an explicit entry with its SHA-256,
size cap and synthetic generator rationale. Original game files are never
allowlisted.

## History secret warnings

Current-tree secret hits are always fatal. Historical blobs are immutable under
the fleet's no-force-push rule, so secret-like hits in historical blobs are
reported as advisory warnings by default (`--strict-history-secrets` makes them
fatal). Any current-tree occurrence must be removed/rotated immediately; the
baseline audit found and removed a committed default RDP password from
`.github/workflows/windows-rdp.yml` and its generator template.

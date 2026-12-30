# Evidence ledger schema and report citation contract (v1)

Task: **p76** (owner agent-60). Applies to wave 5 reverse-engineering and port
reports, the JSON evidence ledgers under `analysis/**`, and the CI gate in
`tools/ci/validate_repo.py`.

The contract has two halves:

1. **Evidence ledgers** are machine-readable JSON files (`schema:
   dgps4.evidence-ledger.v1`) that record falsifiable claims, the primary source
   for each claim (shipping exe address / pseudocode / xref, cooked data asset /
   field, or observed runtime trace), an explicit confidence level, and a
   reproducible verification command plus SHA-256 digest.
2. **Reports** cite claims with `[ev:...]` markers. The checker rejects broken
   or malformed markers as errors and warns on claim-like report lines that
   have no citation. Warnings are non-fatal by default so the existing report
   corpus does not block CI during migration; `--strict-reports` / `--strict`
   promotes them to failures.

Files:

| Path | Purpose |
| --- | --- |
| `docs/rev/evidence_ledger.schema.json` | JSON Schema draft 2020-12 definition of `dgps4.evidence-ledger.v1` |
| `docs/rev/evidence_schema.md` | This contract, discovery rules, CLI, CI wiring, legacy audit and migration plan |
| `tools/rev/validate_evidence.py` | Stdlib-only validator, report checker, analysis scanner and hash helper |
| `tools/rev/test_validate_evidence.py` | 39 stdlib unit/integration tests (one optional `jsonschema` cross-check skips when the package is absent) |
| `analysis/evidence/sample_p76.evidence.json` | Committed working example ledger citing fields in real cooked-data extracts |
| `analysis/evidence/lint_baseline.json` | Deterministic scan snapshot of the analysis tree and report corpus |
| `tools/ci/validate_repo.py` | Wires `evidence-validator-tests` and `evidence-ledgers` into the unified gate |

## 1. Ledger format (`dgps4.evidence-ledger.v1`)

The formal definition is `docs/rev/evidence_ledger.schema.json`
(JSON Schema draft 2020-12). The validator loads that file and evaluates it with
a built-in deterministic stdlib evaluator (the schema keywords used here are
`$ref`, `type`, `const`, `enum`, `required`, `properties`,
`additionalProperties`, `dependentRequired`, `items`, `minItems`, `maxItems`,
`uniqueItems`, `minLength`, `maxLength`, `pattern`, `minimum`, `maximum`,
`allOf`, `anyOf`, `oneOf`, `if`/`then`). `jsonschema` is optional; if installed,
the test suite cross-checks the committed sample against it.

### Top level

Required: `schema`, `ledger_id`, `claims`. No additional properties.

| Field | Type | Rules |
| --- | --- | --- |
| `$schema` | string | Optional self-reference, conventionally `docs/rev/evidence_ledger.schema.json`. |
| `schema` | string | Must equal `dgps4.evidence-ledger.v1`. Bump with a new schema file, never reuse v1 with different fields. |
| `ledger_id` | string | `^[a-z0-9][a-z0-9._-]{1,63}$`; unique across all discovered ledgers. Reports cite it as `[ev:<ledger_id>#<claim_id>]`. |
| `title` | string | Optional, 1-200 chars. |
| `task` | string | Optional board task id, `^[a-z][0-9]{2}$` (for example `p76`). |
| `agent` | integer | Optional agent number, 1-999. |
| `generated_by` | string | Optional tool/script name. |
| `notes` | string | Optional free text. |
| `metadata` | object | Optional free-form metadata (JSON validity only). |
| `claims` | array | At least one claim; every item must match `$defs/claim`. |

### Claim

Required: `id`, `statement`, `confidence`, `sources`, `verification`. No
additional properties.

| Field | Type | Rules |
| --- | --- | --- |
| `id` | string | `^[A-Za-z][A-Za-z0-9_.-]{1,63}$`; unique inside the ledger (duplicate ids are a validator error). |
| `statement` | string | One precise, falsifiable claim (min 3 chars). Empty/placeholder text (`TODO`, `TBD`, `<...>`, bare dashes) is rejected. |
| `confidence` | enum | `confirmed`, `probable`, `hypothesis`, `unresolved` (see below). |
| `status` | enum | Optional `resolved`, `open`, `blocked`. `resolved` requires `confidence` in `{confirmed, probable}`; `blocked` requires `next_probe`. |
| `sources` | array | **At least one** primary source (see source types). An empty or missing `sources` array is rejected as an uncited claim. |
| `verification` | object | Reproducible command plus at least one SHA-256 digest field (see below). |
| `next_probe` | string | Required when `confidence` is `hypothesis` or `unresolved`, or when `status` is `blocked` (or `confidence` is `unresolved` even without status). Must be the exact next command/probe, not a placeholder. |
| `tags` | array | Optional unique string tags (1-64 chars, max 32). |
| `report_refs` | array | Optional list of reports/docs citing the claim (max 32). Informational. |
| `notes` | string | Optional free text. |

**Confidence levels**

- `confirmed` - directly observed in the shipping exe, cooked data, or a
  captured runtime trace, with a reproducible verification command/hash.
- `probable` - strong direct evidence exists, but a stated residual gap keeps
  it short of confirmed (status `open` or `blocked`, or attach a `notes`/
  `next_probe` explanation).
- `hypothesis` - unproven inference being tracked; `next_probe` is mandatory
  and the claim cannot be `status: resolved`.
- `unresolved` - known gap or blocker; `next_probe` is mandatory and the claim
  cannot be `status: resolved`.

**Placeholder rejection:** in addition to schema `minLength`, the validator
rejects empty or placeholder values (`todo`, `tbd`, `fixme`, `xxx`, `???`,
`n/a`, `none`, `<...>`, bare `-`/`_`) in `statement`, `next_probe`, `function`,
`excerpt`, `asset`, `field`, `observation`, `trace`, `command`,
`expected_output`, `binary`, `from`, `to`, and `decompiler`. Do not submit a
claim with a placeholder verification command.

### Source types (`sources[]` items)

Exactly one source schema branch must match (`oneOf` on `type`); every branch
sets `additionalProperties: false`. All branches optionally accept `artifact`
(repo-relative path to a derived extract/trace screenshot/manifest, max 400
chars), `artifact_sha256` (lowercase 64-hex SHA-256), and `note`.
`artifact_sha256` requires `artifact`; when `artifact` is a committed
repository file the validator re-computes its SHA-256 and fails on mismatch or
missing file (see Hash verification).

| `type` | Required fields | Optional fields | Use for |
| --- | --- | --- | --- |
| `address` | `address` (`^0x[0-9a-fA-F]{4,16}$`), `binary` | `function`, `rva` (hex), `excerpt`, `sha256`, `artifact`, `artifact_sha256`, `note` | A virtual address in the shipping binary/module (for example `0x144d91840` in `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`). `excerpt` is a short asm/decompiled line; `sha256` is the optional binary digest. |
| `pseudocode` | `function`, `excerpt` | `address`, `decompiler`, `artifact`, `artifact_sha256`, `note` | Short decompiled pseudo-C / semantics excerpt (not a multi-megabyte dump). Include `address` when known. |
| `xref` | `from`, `to` | `kind`, `excerpt`, `artifact`, `artifact_sha256`, `note` | Cross-reference between addresses/symbols (`from` -> `to`), for example a call site to a function entry. |
| `data_asset` | `asset` | `class_name`, `value`, `artifact`, `artifact_sha256`, `note` | A cooked UE data asset/table row by object/package path (for example `/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010`). |
| `field` | `asset`, `field` | `value`, `offset`, `artifact`, `artifact_sha256`, `note` | A serialized property/field (dotted path allowed) with an optional observed JSON value and hex/integer offset. |
| `runtime_trace` | `trace`, `observation` | `timestamp`, `artifact`, `artifact_sha256`, `note` | An observed event/state/value in a named trace/capture plus the capture artifact path. |

### Verification object

Required: `command`. At least one of `sha256`, `artifact_sha256`,
`output_sha256` is required. No additional properties.

| Field | Type | Meaning |
| --- | --- | --- |
| `command` | string | Exact reproducible command (or command chain) that re-checks the claim. Minimum 3 chars, no placeholders. Recorded, **never auto-executed** by the validator. |
| `sha256` | 64 lowercase hex | SHA-256 of the primary artifact/input/output that the command checks (preferred single field; for example the committed extraction JSON hash). |
| `output_sha256` | 64 lowercase hex | SHA-256 of the captured stdout/output file produced by `command`. |
| `artifact` | string | Repo-relative path of the verified artifact (max 400 chars). |
| `artifact_sha256` | 64 lowercase hex | SHA-256 of `artifact`; re-computed by the validator for committed repository files. Requires `artifact`. |
| `expected_output` | string | Optional short expected stdout/assertion token (max 2000 chars). |
| `notes` | string | Optional free text. |

**Hash semantics**

- Hashes are lowercase hex SHA-256 only; uppercase, truncated or non-hex
  values are schema errors.
- When `artifact_sha256` is present with `artifact`, and `artifact` is relative
  to the repository (not absolute/Windows drive and no `..`), the validator
  hashes `<repo>/<artifact>`:
  - if the file exists and its digest differs: `artifact-hash-mismatch` error;
  - if the file is missing and starts with a known repo prefix (`analysis/`,
    `docs/`, `reports/`, `tools/`, `tests/`, `src/`, `scripts/`, `data/`,
    `agent-kit/`, `board/`): `artifact-missing` error.
- Absolute paths, paths escaping the repo, and paths outside those prefixes
  (for example `C:\dgps4-cache\original\...`) are format-checked only, so
  originals never need to be committed. Do not put tokens/secrets in ledgers.
- The same `artifact`/`artifact_sha256` cross-check applies to every source
  branch.
- `sha256` and `output_sha256` are recorded provenance; the validator does not
  execute `command` (ledger content is untrusted repository data, and commands
  may require originals or Windows tools unavailable in CI). Re-run trusted
  commands manually when reviewing a claim.
- `python tools/rev/validate_evidence.py hash <file>...` prints
  `<sha256>  <path>` lines for ledger authors.

### Example (abridged from `analysis/evidence/sample_p76.evidence.json`)

```json
{
  "$schema": "docs/rev/evidence_ledger.schema.json",
  "schema": "dgps4.evidence-ledger.v1",
  "ledger_id": "sample-p76",
  "title": "Evidence validator schema example: committed cooked-data extracts (p76)",
  "task": "p76",
  "agent": 60,
  "generated_by": "tools/rev/validate_evidence.py",
  "claims": [
    {
      "id": "DRINK-001",
      "statement": "The cooked drinks extract contains 12 BCS_DrinkDataAsset rows; DA_Drink_0010 has serialized DrinkID=10 and Alcohol=1.",
      "confidence": "confirmed",
      "status": "resolved",
      "sources": [
        {
          "type": "field",
          "asset": "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010",
          "field": "DrinkID",
          "value": 10,
          "artifact": "analysis/gameplay/extracted/data/drinks.json",
          "artifact_sha256": "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e"
        }
      ],
      "verification": {
        "command": "python tools/rev/validate_evidence.py hash analysis/gameplay/extracted/data/drinks.json",
        "sha256": "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e",
        "artifact": "analysis/gameplay/extracted/data/drinks.json",
        "artifact_sha256": "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e"
      }
    }
  ]
}
```

## 2. Ledger discovery and analysis classification

The scanner walks `analysis/**/*.json` (sorted deterministically by
repo-relative POSIX path) and classifies each file:

1. **Lint/scan reports are excluded** when the top-level `schema` starts with
   `dgps4.evidence-scan.` or `dgps4.evidence-lint-`. This is how
   `analysis/evidence/lint_baseline.json` (`dgps4.evidence-scan.v1`) avoids
   scanning itself.
2. **Evidence ledger** when any of:
   - path is `analysis/**/*.evidence.json`; or
   - path is under `analysis/evidence/`; or
   - top-level `schema` equals `dgps4.evidence-ledger.v1`; or
   - top-level `schema` or `$schema` contains `evidence_ledger.schema.json`.
   Ledgers are schema-validated, hash-checked and indexed by `ledger_id`.
   Malformed JSON under an expected ledger path is a `ledger-json-parse` error.
   Two files claiming the same `ledger_id` produce `duplicate-ledger-id`
   errors on both files.
3. **Legacy analysis artifact** otherwise. These are existing data extracts and
   prior analysis outputs. They are classified as:
   - `legacy-data` - no claim-like provenance keys found;
   - `migration-candidate` - contains at least one of `evidence`,
     `evidence_sources`, `claims`, `confidence`, `sources`, `verification`,
     `provenance`, `recovered`, `verified` within the first four object/list
     levels (list scanning samples the first 25 items);
   - `legacy-unparseable` - invalid JSON at a non-ledger path.

Legacy files never fail the evidence check; they are reported in the scan
baseline with byte size, SHA-256, schema and reasons so migration can be
tracked.

## 3. Report citation contract

### Citation markers

Reports cite ledger claims in one of two forms:

1. **Qualified (preferred, no directive needed):**

   ```markdown
   DA_Drink_0010 has DrinkID=10 and Alcohol=1. [ev:sample-p76#DRINK-001]
   ```

   `[ev:<ledger_id>#<claim_id>]` resolves against discovered ledgers. A
   repo-relative ledger path is also accepted as the ledger token, for example
   `[ev:analysis/evidence/sample_p76.evidence.json#DRINK-001]`.

2. **Shorthand with a ledger directive:**

   ```markdown
   <!-- evidence-ledger: analysis/evidence/sample_p76.evidence.json -->

   DA_Drink_0010 has DrinkID=10. [ev:DRINK-001]
   ```

   A shorthand `[ev:<claim_id>]` resolves against the ledger(s) named in
   `<!-- evidence-ledger: <path>[, <path>...] -->` directives anywhere in the
   report. Without a directive, shorthand citations are errors
   (`citation-unresolved-shorthand`). A directive naming a path that is not a
   discovered ledger is `directive-unresolved-ledger`.

Citation errors are **always fatal** (even without strict mode):

| Code | Meaning |
| --- | --- |
| `citation-malformed` | Marker matches `[ev:...]` but not either valid form (e.g. `[ev:]`, `[ev:ledger#]`, `[ev:ledger#1bad]`). |
| `citation-unresolved-ledger` | Qualified marker names an unknown ledger id/path. |
| `citation-unresolved-claim` | Ledger exists but has no claim with that id. |
| `citation-unresolved-shorthand` | Shorthand marker used without a ledger directive. |
| `directive-unresolved-ledger` | `<!-- evidence-ledger: ... -->` path is not a discovered ledger. |

Multiple markers on one line are each validated; a cited line counts once in
`cited_lines`. Markers inside fenced code blocks (` ``` ` / `~~~`) are ignored
because they are examples, not citations.

### Uncited-claim warnings (non-fatal by default)

Non-code, non-comment, non-heading lines without an `[ev:...]` marker are
scanned with two heuristics:

- **`strong-token` rule** - line contains a hex address (`0x` + 6..16 hex
  digits), a 64-hex SHA-256 token, or a claim word: `confirmed`, `verified`,
  `proven`, `recovered`, `exactly`, `exact`, `reproduced`, `reproduces`,
  `parity`, `passes`, `passed`, `matches`, `implements`, `PASS`.
- **`findings-section` rule** - any substantive line (>= 8 chars) under a
  `## Findings` heading (level <= 2 heading) without a citation marker.

Exemptions: lines in `## Verification` or `## Handoff / Next steps` that look
like shell/tool command lines (optionally wrapped in backticks or list bullets,
starting with `python`/`python3`/`pwsh`/`powershell`/`git`/`cmake`/`ctest`/
`ninja`/`bash`/`sh`/`curl`/`ffmpeg`/`./`/`.\`/`tools/`/`scripts/`/`src/`/`$`/`>`),
blank lines, headings, horizontal rules, table separator rows, standalone HTML
comments, and fenced code blocks. Tool output shown in fenced blocks is not
linted; write uncited design commentary in `## Changes`/`## Summary` without
strong-token claim words to keep reports clean.

Warnings are emitted as:

```text
[WARN] reports/tasks/foo.md:12: uncited-claim (strong-token): claim-like line lacks [ev:...] citation (tokens: address:0x144d91840) | ...
```

Default mode exits 0 when only warnings exist. `validate_evidence.py check
--strict-reports` or `validate_evidence.py report <path> --strict` exits 1 on
warnings. CI (`evidence-ledgers`) runs non-strict while the legacy report corpus
is migrated. New wave-5 reports are expected to be warning-free; see the
baseline for the per-report warning counts.

## 4. CLI reference (`tools/rev/validate_evidence.py`)

Stdlib only, Python 3.8+ compatible, offline, deterministic output. Run from
the repository root (paths resolve against the repo root by default; `--root
DIR` overrides for fixture trees).

```powershell
python tools\rev\validate_evidence.py check                     # validate all discovered ledgers + lint reports
python tools\rev\validate_evidence.py check --no-reports        # ledgers only (fast)
python tools\rev\validate_evidence.py check --strict-reports    # warnings become failures
python tools\rev\validate_evidence.py check --ledger path\to.evidence.json
python tools\rev\validate_evidence.py check --quiet --json-out build\evidence.json
python tools\rev\validate_evidence.py scan --json-out analysis\evidence\lint_baseline.json
python tools\rev\validate_evidence.py report reports\tasks\p76.md --strict --max-warnings 0
python tools\rev\validate_evidence.py hash analysis\gameplay\extracted\data\drinks.json
```

A bare invocation (no subcommand) defaults to `check`; unknown leading
arguments are also treated as `check` options. Options: `--root DIR`,
`--json-out FILE` (writes canonical sorted JSON with LF), `--ledger PATH`
(repeatable, check only), `--no-reports`, `--reports` (explicit default),
`--strict-reports` / `--strict`, `--max-warnings N` (`-1` = all), `--quiet`
(summary line only).

Summary lines:

```text
EVIDENCE-VALIDATOR: PASS ledgers=1 claims=3 errors=0 warnings=10233
EVIDENCE-SCAN: PASS ledgers=1 valid=1 claims=3 legacy=248 candidates=24 reports=140 report_errors=0 report_warnings=10233
EVIDENCE-REPORT: PASS reports=1 citations=3 errors=0 warnings=0
```

Exit codes: `0` = pass (warnings allowed unless strict), `1` = validation
errors (or warnings in strict mode), `2` = usage / missing schema / missing
file. `scan` exits 1 on ledger errors, report citation errors, or (with
`--strict-reports`) uncited warnings.

JSON payload schemas: `dgps4.evidence-check.v1` (check), `dgps4.evidence-scan.v1`
(scan), `dgps4.evidence-report.v1` (report). The scan JSON includes the summary,
per-ledger records (path, sha256, bytes, ledger_id, schema, claim count,
confidence counts, errors), legacy analysis inventory with per-file SHA-256 and
migration candidates, per-report citation stats, warning rule counts, error
list and up to 50 warning samples.

## 5. CI wiring

`.github/workflows/validate-repo.yml` runs `tools/ci/validate_repo.py` on
`ubuntu-latest` (system Python, no third-party requirements other than the
PyYAML venv used by the workflow validator). p76 adds two checks to
`build_checks()` in `tools/ci/validate_repo.py`:

| Check id | Category | Command | Fails when |
| --- | --- | --- | --- |
| `evidence-validator-tests` | `python` | `python tools/rev/test_validate_evidence.py -v` | Any unit/integration test fails (schema, hash checks, report citations, strict mode, scan determinism, committed sample/baseline checks). The optional `jsonschema` cross-check skips cleanly when the package is absent. |
| `evidence-ledgers` | `python` | `python tools/rev/validate_evidence.py check --quiet` | Any discovered ledger is malformed or fails schema/semantic/hash checks, duplicate ledger ids exist, or any report contains a malformed/unresolved `[ev:...]` citation. Uncited-claim warnings are counted and printed in the PASS detail line but do not fail the gate (legacy reports). |

Because the checks are registered inside `validate_repo.py`, they run in the
existing CI job without editing workflow files (p78 owns workflow additions).
Local equivalent:

```powershell
python tools\rev\test_validate_evidence.py -v
python tools\rev\validate_evidence.py check --quiet
python tools\ci\validate_repo.py --quick
```

CI behavior notes:

- Ledger `verification.command` strings are never executed in CI; only JSON
  schema, cross-field semantics and repo-relative artifact hashes are checked.
- The scan baseline (`analysis/evidence/lint_baseline.json`) is a snapshot for
  tracking legacy migration, not a freshness gate: adding a new report or
  ledger legitimately changes warning counts. Regenerate it when migrating
  files or adding ledgers, and review the diff.
- When the legacy report corpus reaches zero uncited warnings, switch
  `evidence-ledgers` to `validate_evidence.py check --quiet --strict-reports`.

## 6. Existing analysis samples: lint results and migration plan

Baseline captured by:

```powershell
python tools\rev\validate_evidence.py scan --json-out analysis\evidence\lint_baseline.json --max-warnings -1
```

Baseline snapshot (see `analysis/evidence/lint_baseline.json` for per-file
SHA-256 and full per-report stats):

- `analysis/**/*.json` total: 250 (248 legacy artifacts + 2 new p76 files:
  `sample_p76.evidence.json` and `lint_baseline.json`).
- Discovered evidence ledgers: **1** (`analysis/evidence/sample_p76.evidence.json`,
  ledger_id `sample-p76`, 3 claims, all `confirmed`), **0 errors**.
- Legacy analysis artifacts: **248**. Of those, **24** are migration candidates
  carrying claim-like keys; the remaining **224** are pure data extracts
  classified `legacy-data`.
- Reports scanned: **140** (139 task reports + 1 helper report), **0 citation
  errors**, **10,233 uncited-claim warnings** (all from 139 legacy pre-p76
  reports; the p76 report is warning-free with 3 citations). Warning rules:
  strong-token lines plus every substantive line in legacy `## Findings`
  sections.
- Validator-generated baseline is excluded from scanning via its
  `dgps4.evidence-scan.v1` schema.

### Migration candidates (24)

These existing files contain claim-like keys (`evidence`, `confidence`,
`sources`, `verification`, `provenance`, ...) but are not `dgps4.evidence-ledger.v1`
ledgers. They stay valid legacy data; do not rewrite them in place unless the
owning task chooses to. Preferred migration is a **companion ledger** under
`analysis/evidence/<task>_<topic>.evidence.json` that cites the existing
artifact path + SHA-256 as the source `artifact` (so the existing extract stays
byte-stable and hash-pinned) and records `verification` commands that
regenerate it.

| Existing artifact | Schema | Claim-like keys | Migration action |
| --- | --- | --- | --- |
| `analysis/audio/audio_cues.json` | `dgps4.audio_cues/v1` | evidence | Companion ledger for audio cue/count claims; keep cue table as data extract. |
| `analysis/bundle/bundle_report.json` | `dg.game-bundle-report/1` | verification | Companion ledger for bundle manifest/size verification claims. |
| `analysis/extraction/summary.json` | `dgps4-full-extraction-summary-v1` | verification | Companion ledger for extraction count/hash claims. |
| `analysis/fonts/font_inventory.json` | (none) | confidence, evidence | Add schema or companion ledger for font inventory provenance claims. |
| `analysis/gameplay/b20_token_evidence.json` | `dgps4.b20.token_evidence.v1` | confidence, evidence_sources, verification | Highest priority: already claim-shaped; convert claims to ledger claims with address/pseudocode/xref sources. |
| `analysis/gameplay/boot_b18_evidence.json` | `dg.analysis.boot_b18_evidence/1` | evidence | Convert boot evidence claims into a boot ledger; keep trace/extract as artifact. |
| `analysis/gameplay/boot_sequence.json` | `dgr.boot_sequence.v1` | confidence, evidence | Companion ledger for boot sequence claims. |
| `analysis/gameplay/classes.json` | `dgps4.gameplay.classes/1` | evidence | Cite recovered class/layout claims via a gameplay classes ledger; extract remains data. |
| `analysis/gameplay/data_assets.json` | `dgps4-gameplay-data-assets-v1` | evidence | Data asset inventory; companion ledger for any asserted defaults/field mappings. |
| `analysis/gameplay/event_command_handlers.json` | `dgps4.event_command_handlers/1` | evidence | Convert handler VA/vtable claims into an event-script ledger (address/xref sources). |
| `analysis/gameplay/event_scripts_decoded.json` | `dgps4.event_script_decoded/1` | verification | Companion ledger for decoded-script verification claims; script data stays extract. |
| `analysis/gameplay/fam_animations.json` | `dgps4.fam-animations.v1` | evidence, sources | Companion ledger for animation table provenance. |
| `analysis/gameplay/save_schema.json` | (none) | evidence | Add schema or companion ledger for save layout claims. |
| `analysis/gameplay/scoring.json` | `dgps4.scoring-analysis.v1` | confidence, evidence, evidence_sources | Convert recovered formula claims into a scoring ledger with address/pseudocode sources and command+hash. |
| `analysis/gameplay/state_machine.json` | `dgps4.gameplay.state_machine/1` | confidence, evidence, evidence_sources | Convert state-machine transition claims into a ledger. |
| `analysis/input/input_map.json` | `dgps4-input-map-v1` | confidence, evidence, provenance | Companion ledger for recovered input mapping claims. |
| `analysis/input/ps4_mapping.json` | `dg-ps4-input-mapping-v1` | confidence | Add ledger claims for PS4 mapping decisions and gaps (`hypothesis`/`unresolved` require `next_probe`). |
| `analysis/metadata/engine.json` | `dgps4.engine-metadata/1` | evidence | Companion ledger for engine/build metadata claims. |
| `analysis/release_gaps.json` | `dgps4.release-gaps/1` | evidence | Convert open gaps to `unresolved` claims with `next_probe` (status `blocked`/`open`). |
| `analysis/rendering/features.json` | `dg.rendering.features/1` | evidence | Companion ledger for rendering feature claims (shader/material evidence). |
| `analysis/text/extracted/manifest.json` | `dgps4.localization_extracts.manifest/1` | sources | Data extraction manifest; companion ledger only for asserted localization facts. |
| `analysis/text/localization_map.json` | `dgps4.localization_map/1` | evidence, sources | Companion ledger for localization mapping claims. |
| `analysis/ui/runtime/ui_layouts_bundle.json` | `dgps4.ui_runtime_bundle/1` | provenance | Companion ledger for UI runtime bundle provenance. |
| `analysis/ui/widget_inventory.json` | `dgps4.ui_inventory/1` | confidence, evidence, provenance | Convert widget inventory confidence claims into a UI ledger; keep inventory as data. |

Other analysis JSONs (224 `legacy-data` + newly added ledgers/baseline) are data
extracts already covered by `json-files` and their owning tool schemas; they do
not need to become evidence ledgers unless they start making claim-like
assertions.

### Migration sequence

1. **Done (p76):** schema, stdlib validator, 39 tests, sample ledger pinned to
   real committed extracts, deterministic baseline, CI checks, docs.
2. **Wave-5 owners:** new RE/port claims go directly into
   `analysis/evidence/<task>_<topic>.evidence.json`; reports cite them with
   `[ev:<ledger_id>#<claim_id>]`. Keep legacy artifacts untouched and hash-pin
   them from companion ledgers where needed.
3. **Priority conversions:** start with executable-anchor/claim-shaped files
   (`b20_token_evidence`, `boot_b18_evidence`, `event_command_handlers`,
   `scoring`, `state_machine`, `classes`) and gap lists (`release_gaps`).
4. **Report citations:** new reports should cite `[ev:...]` on every
   claim/evidence line (zero warnings under `report --strict`). Legacy reports
   are migrated incrementally; track progress in the regenerated scan baseline.
5. **Tighten CI:** once the legacy corpus has no uncited-claim warnings, flip
   `evidence-ledgers` to `--strict-reports`. p76 intentionally leaves warnings
   non-fatal because 10,233 legacy warnings span 139 pre-existing reports.

## 7. Compatibility and extension policy

- Additive optional fields can be added to a v1 schema only after updating
  both `docs/rev/evidence_ledger.schema.json` and `tools/rev/validate_evidence.py`
  (including its stdlib schema evaluator) and tests; otherwise bump to
  `dgps4.evidence-ledger.v2` with a new schema file.
- Source types are closed to the six primary types above. Do not add a generic
  `"other"` source; unsupported evidence needs a new typed branch and tests.
- Existing analysis JSON schemas (`dgps4.audio_cues/v1`, `dgps4.scoring-analysis.v1`,
  etc.) remain valid in place; a companion evidence ledger is the migration
  path of record.
- Report citation syntax is ASCII-only: `[ev:<ledger_id>#<claim_id>]` or
  `[ev:<claim_id>]` with the HTML directive. Keep markers outside code fences.

# Golden Trace Parity Harness (p14)

Shared trace schema, input replay runner, golden corpus loader and deterministic
diff tool used to compare the **original shipping Windows UE 5.8 game** against
the **PS4/host port runtime**. Everything in this document describes the
implemented p14 tooling under `tools/parity/` (standard-library Python 3, no
third-party packages).

- Schema constants: [`tools/parity/schema.py`](../tools/parity/schema.py)
- Diff + tolerance rules: [`tools/parity/diff.py`](../tools/parity/diff.py)
- Golden manifest loader/writer: [`tools/parity/goldens.py`](../tools/parity/goldens.py)
- Replay runner + trace producers: [`tools/parity/runner.py`](../tools/parity/runner.py)
- CLI: [`tools/parity/run_parity.py`](../tools/parity/run_parity.py)
- Committed seed corpus: [`tools/parity/goldens/manifest.json`](../tools/parity/goldens/manifest.json)
- Synthetic seed-vector generator: [`tools/parity/make_synthetic_goldens.py`](../tools/parity/make_synthetic_goldens.py)
- Unit/integration tests: [`tests/parity/test_parity.py`](../tests/parity/test_parity.py)

Status: harness, schema, loader, diff, gate and CI wiring are implemented and
tested. The committed unified corpus has **nine entries** (manifest SHA-256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`,
446 records): **three real original reference captures** (`source: "original"`,
`gate: false`, pinned to the shipping executable hash) plus **six synthetic
unit vectors** (`source: "synthetic"`, `provenance:
"synthetic-unit-vector"`) - clearly labelled harness fixtures, **not** game
evidence. See [section 3.1](#31-committed-golden-corpus-original-references--synthetic-seed-vectors).
The original captures are ingested from p02/p49 raw capture evidence via
`tools/parity/import_original_capture.py`; a fresh owner execution on agent-34
is recorded under `analysis/parity/p89_live_capture_a34/` and
`analysis/parity/p89_live_original_capture_a34.json` (semantic sequence match
to the committed p49 boot_title capture, PNG frames intentionally not
committed). Port-vs-original comparison is tracked in
`analysis/parity/p89_port_vs_original.json`: it is currently
`ORIGINAL_PARITY_GAP` (0/6 exact/runtime diffs, 0/6 semantic pairs) because the
host runtime reaches only boot/title/gameplay and emits no screenshots. See
[Capturing and adding goldens](#capturing-and-adding-goldens).

This harness is separate from the existing deterministic replay library
(`src/replay`, r07/r24, [`docs/replay_format.md`](replay_format.md),
[`docs/replay_regression_harness.md`](replay_regression_harness.md)), which
replays captured raw input against the port and checks C++ golden digests.
p14 compares **semantic JSONL traces** of the original game and the port, and
is the format p02 original captures, p51/p20 port replay emitters, p15–p20
implementation tasks and the p52 screenshot diff consume. Screenshot records
carry the expected pixel hash (`sha256`, `width`, `height`); actual image
comparison/tolerance remains p52's job.

---

## 1. Trace format `dg-parity-trace-v1`

A trace is UTF-8, LF-only JSONL: one canonical JSON object per line, no blank
lines, trailing newline required. Canonical encoding is compact JSON with
sorted keys, ASCII escapes and no NaN/Infinity
(`schema.dumps_record` / `schema.canonical_trace_text`). Validation rejects
CR, blank lines, duplicate JSON keys, non-finite numbers, unknown fields,
wrong scalar types and out-of-range enum values.

Time is logical: a non-negative integer 0-based `tick` at a fixed integer
`tick_rate` (Hz, 1–1000). No wall-clock timestamps, host names, absolute paths,
process ids or locale-dependent text are allowed. Tick values must be
non-decreasing in file order. Record order within one tick is significant.

The first record is `header`; the last record is exactly one `summary`. A
trace with only a header and summary is valid.

### 1.1 Header record

Required fields:

| field | type | meaning |
|---|---|---|
| `type` | `"header"` | record discriminator |
| `schema` | `"dg-parity-trace-v1"` | format version |
| `scenario` | id string (`[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}`) | scenario name, must match manifest entry |
| `source` | `"original"` \| `"port"` \| `"synthetic"` | who produced the trace |
| `provenance` | non-empty string ≤ 512 chars | short provenance label |
| `screens` | ordered non-empty list of screen ids | envelope screens; every screen referenced in the body/summary must be listed here; duplicates rejected |
| `tick_rate` | integer 1–1000 | ticks per second |

Optional metadata: `session` (non-empty string ≤ 256), `description`
(≤ 2000), `evidence` (≤ 4000), `capture_tool` (≤ 256), `capture_session`
(≤ 256), `original_exe_sha256` (64 lowercase hex).

Special rule for `source: "original"`: `original_exe_sha256` is **required**
and must equal the shipping executable SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(`PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes). This prevents captures from another build entering the
corpus.

**Diff comparison of the header:** only `schema`, `scenario`, `screens` and
`tick_rate` are compared (`schema.HEADER_COMPARED_FIELDS`). `source`,
`provenance`, `evidence`, `session`, `description`, `capture_tool`,
`capture_session` and `original_exe_sha256` are provenance metadata and are
ignored so an `original` golden can be diffed against a `port` trace.

### 1.2 Canonical screen ids

`boot`, `title`, `menu`, `bar_round`, `gameplay`, `search`, `result`, `save`,
`load`, `settings`, `pause`, `cutscene`, `video`, `error`, `other`.

Required gate coverage (`REQUIRED_COVERAGE_SCREENS`): `boot`, `title`, `menu`,
`bar_round`, `search`, `result`, `save`, `load`, `settings`.

### 1.3 Body record types

Every body and summary record has `type` and a non-negative integer `tick`.
`type` and `tick` can never be ignored by a tolerance policy.

| `type` | required fields | optional fields |
|---|---|---|
| `input` | `device` (`keyboard`\|`gamepad`\|`ds4`\|`script`\|`action`), `state` (`press`\|`release`\|`hold`\|`repeat`), plus at least one of `key`, `button`, `action` | `value` (finite number), `action_set` (id) |
| `state` | `screen` (canonical screen), `phase` (`enter`\|`exit`\|`push`\|`pop`\|`replace`\|`stay`) | `from` (screen), `raw` (≤ 128 chars, raw runtime state name), `stack_depth` (non-negative int) |
| `event` | `name` (id) | `data` (object ≤ 32 scalar keys), `detail` (≤ 2000 chars) |
| `rng` | `stream` (id), `draw` (non-negative int), `value` (non-negative int) | `bits` (int 1–64, default 32; `value` must fit) |
| `score` | `target` (id), `value` (finite number) | `delta` (finite number), `reason` (≤ 128 chars) |
| `ui` | `screen`, `widget` (name) | `visible` (bool), `focus` (bool), `text` (≤ 2000 chars), `value` (finite scalar or string), `tag` (name) |
| `audio` | `action` (`play`\|`stop`\|`pause`\|`resume`\|`one_shot`), `cue` (name) | `channel` (name), `volume` (finite number in [0, 2]), `loop` (bool) |
| `video` | `action` (`play`\|`stop`\|`pause`\|`resume`\|`end`\|`skip`), `asset` (name) | `loop` (bool), `duration_ticks` (non-negative int) |
| `save` | `action` (`save`\|`load`\|`delete`), `slot` (name), `result` (`ok`\|`missing`\|`corrupt`\|`error`) | `sha256` (64 lowercase hex), `size` (non-negative int) |
| `screenshot` | `id` (name), `sha256` (64 lowercase hex), `width`, `height` (ints 1–16384) | `path` (safe relative POSIX path, no `..`/drive/backslash), `screen` |
| `summary` | `result` (`ok`\|`error`\|`quit`\|`timeout`), `final_screen` (must be in header `screens`) | `counters` (object ≤ 128 scalar keys), `error` (≤ 500 chars) |

`id` strings match `[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}`; `name` strings match
`[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,127}`; `data`/`counters` keys match
`[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`. `data`/`counters` values must be finite
scalars (string, number, bool or null). `screenshot.path` is the relative path
of a captured image (pixels compared by p52); it is ignored by the `runtime`
tolerance profile because host output directories differ between the original
and the port.

Run `python tools/parity/run_parity.py schema` for the machine-readable
constants summary (`dg-parity-trace-v1` plus record field lists, profiles and
producer names).

---

## 2. Diff and tolerance rules `dg-parity-diff-v1`

`python tools/parity/run_parity.py diff --golden G --actual A [options]`
compares two validated traces and emits a deterministic `dg-parity-diff-v1`
report (JSON via `--json`/`--json-out`, human text by default). Exit codes:
`0` pass, `1` parity mismatch, `2` invalid trace or usage error.

### 2.1 Algorithm

1. Validate both traces (invalid trace ⇒ error, exit 2).
2. Compare header fields `schema`, `scenario`, `screens`, `tick_rate` exactly;
   any difference is a `header_mismatch` on `header.<field>`.
3. Drop body/summary records whose `type` is in `ignore_record_types`
   (`header` and `summary` can never be ignored). Normally only host-only
   record types such as `screenshot`/`audio` are ignored via policy.
4. Align remaining records by signature `(type, tick)` using Python's
   deterministic `difflib.SequenceMatcher` (no autojunk):
   - equal blocks compare 1:1 (`compare_record`);
   - deletions are `missing_record` errors, insertions are `extra_record`
     errors;
   - a replace block with equal lengths pairs records positionally (same tick
     but different `type` reports `missing_record` + `extra_record`); otherwise
     each golden record is `missing_record` and each actual record is
     `extra_record`.
5. Compare paired records:
   - `tick` and `type` must match exactly;
   - the key sets of the record (excluding `type`/`tick`) must match exactly
     unless paths are ignored: golden-only keys are `field_missing`, actual-only
     keys are `field_extra` (dotted paths are prefixed with the record type,
     e.g. `event.data.note`, `ui.widget`, `screenshot.path`);
   - strings/booleans/null/enums compare exactly; JSON type differences are
     `type_mismatch` (booleans are never treated as numbers);
   - **integer vs integer** values compare exactly under every profile (so
     ticks, rng values, dimensions, sizes, durations, `stack_depth`, `draw`
     and integer scores never tolerate drift);
   - **floats** (or an int compared with a float) use the policy rule below;
   - objects recurse by key; lists compare element-by-element in order
     (`list_length_mismatch` if lengths differ).
6. Mismatches are emitted in deterministic order with `kind`, `record_index`,
   `tick`, dotted `path`, `golden`, `actual`, `rule`, and for numeric
   mismatches `abs_delta` and `allowed_delta`. The report contains no
   timestamps, host paths or other non-deterministic data.

Mismatch kinds: `header_mismatch`, `missing_record`, `extra_record`,
`tick_mismatch`, `record_type_mismatch`, `field_missing`, `field_extra`,
`type_mismatch`, `list_length_mismatch`, `value_mismatch` (exact failure or
integer exact failure), `numeric_mismatch` (float outside a non-zero
tolerance policy).

### 2.2 Float tolerance formula

For two finite JSON numbers where at least one is a float:

```
pass  <=>  abs(golden - actual) <= float_abs + float_rel * max(abs(golden), abs(actual))
```

The boundary is inclusive. `float_abs`/`float_rel` are finite non-negative
numbers; `max(|golden|, |actual|)` makes the rule symmetric. Booleans are
never numbers. Int-vs-int comparisons never use this formula.

### 2.3 Profiles and overrides

| profile | `float_abs` | `float_rel` | extra ignores | intended use |
|---|---|---|---|---|
| `exact` (default) | 0.0 | 0.0 | — | semantic/state/rng/audio/ui traces where the port must match exactly; floats must be bit-equal numerically (`-0.0 == 0.0`) |
| `numeric` | 1e-6 | 1e-6 | — | derived scores/values where float formatting/rounding may differ in the last digits |
| `runtime` | 1e-4 | 1e-4 | `screenshot.path` | host runtime traces with engine float drift and host-specific screenshot output paths |

Per invocation or manifest entry, profiles may be overridden:

- `float_abs`, `float_rel` — replace the profile's values;
- `ignore_fields` — list of dotted paths relative to the record, prefixed with
  the record `type` as the first segment (e.g. `screenshot.path`,
  `event.data.note`, `ui.text`; nested map keys continue with dots:
  `event.data.some_key`). Ignoring a parent path (`event.data`) ignores its
  whole subtree. `type`, `tick`, `type.*`, `tick.*` are rejected; malformed
  paths are rejected;
- `ignore_record_types` — list of body record types to skip entirely; only
  non-`header`, non-`summary` types from the schema are accepted.

When an override list is supplied it replaces the profile's list (it is not
merged). Aliases are deduplicated preserving order. Manifest entries store the
profile in `tolerance_profile` and overrides in `tolerance`:

```json
"tolerance_profile": "runtime",
"tolerance": {"float_abs": 0.001, "ignore_fields": ["screenshot.path"]}
```

`tolerance.profile` may be omitted (defaults to the entry profile) and must
match `tolerance_profile` if present. CLI flags override nothing from a
manifest unless you run `diff` directly; `gate` always uses the entry's
profile/overrides.

### 2.4 Report shape

```json
{
  "schema": "dg-parity-diff-v1",
  "pass": false,
  "golden": {"path": "...", "sha256": "...", "source": "original", "scenario": "...", "provenance": "..."},
  "actual": {"path": "...", "sha256": "...", "source": "port", "scenario": "...", "provenance": "..."},
  "policy": {"profile": "runtime", "float_abs": 0.0001, "float_rel": 0.0001,
             "ignore_fields": ["screenshot.path"], "ignore_record_types": []},
  "counts": {"golden_records": 0, "actual_records": 0, "compared_record_pairs": 0,
             "ignored_records_golden": 0, "ignored_records_actual": 0,
             "missing_records": 0, "extra_records": 0,
             "numeric_fields_compared": 0, "float_fields_compared": 0 },
  "max_float_delta": 0.0,
  "mismatches": [{"kind": "numeric_mismatch", "record_index": 4, "tick": 2,
                  "path": "ui.value", "golden": 0.5, "actual": 0.504,
                  "rule": "abs(golden-actual) <= float_abs(0.0001) + float_rel(0.0001) * max(|golden|,|actual|)",
                  "abs_delta": 0.004, "allowed_delta": 0.0001504}]
}
```

---

## 3. Golden corpus `dg-parity-golden-index` v1

The corpus index is `tools/parity/goldens/manifest.json`. Paths inside the
manifest are relative to the manifest directory and may not escape it.

```json
{
  "schema": "dg-parity-golden-index",
  "version": 1,
  "description": "...",
  "entries": [
    {
      "id": "synthetic.boot_title_menu",
      "scenario": "boot_title_menu",
      "path": "synthetic/synthetic.boot_title_menu.jsonl",
      "source": "synthetic",
      "provenance": "synthetic-unit-vector",
      "screens": ["boot", "title", "menu"],
      "sha256": "<sha256 of the .jsonl file bytes>",
      "bytes": 2247,
      "records": 19,
      "tolerance_profile": "exact",
      "gate": true,
      "replay": "replays/synthetic.boot_title_menu.replay.json",
      "description": "SYNTHETIC fixture (not game evidence): ...",
      "added_by": "agent-17/p14"
    }
  ]
}
```

Entry fields: `id` (`[A-Za-z0-9][A-Za-z0-9_.-]{0,127}`, unique), `scenario`,
`path` (relative `.jsonl`), `source` (`original`\|`synthetic` only — a `port`
trace can never be a golden), `provenance`, `screens`, `sha256`, `bytes`,
`records`, `tolerance_profile`, `gate` (bool). Optional: `replay` (relative
`*.replay.json`), `tolerance`, `capture` (object of scalar capture metadata,
e.g. `game_build`, `session`, `warmup_ticks`), `description`, `gate_reason`
(required when `gate` is false), `added_by`.

Loading validates the entire manifest:
- structural fields, unique ids, enum/type/range checks;
- each trace file exists, its SHA-256, byte size and record count equal the
  manifest, and the trace parses/validates under `dg-parity-trace-v1`;
- header `scenario`, `source`, `provenance` and `screens` match the entry;
- `source: "original"` entries must have `original_exe_sha256` equal to the
  shipping exe hash;
- `gate: true` original entries require a `replay` spec; every listed replay
  spec must exist;
- `tolerance` must be valid and agree with `tolerance_profile`.

`gate: false` entries are still validated and counted as loaded references,
but the gate does not replay/diff them; `gate_reason` records why (for
example an original capture that is still reference-only until the port
emitter for its scenario is ready). The manifest is rewritten canonically
(sorted keys, entries sorted by `id`, 2-space indent, trailing newline).

### 3.1 Committed golden corpus (original references + synthetic seed vectors)

The unified manifest SHA-256 is
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
(9 entries, 446 records total):

**Real original reference captures** (`source: "original"`, `gate: false`,
`tolerance_profile: "exact"`, no replay spec yet, provenance transcribed from
the committed raw WARP/SendInput capture evidence; shipping exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

| id | path | screens | records | bytes | sha256 |
|---|---|---|---|---|---|
| `p02.full_flow` | `originals/p02/p02.full_flow.jsonl` | boot, title, menu, bar_round, search, result, load, settings, pause, cutscene | 178 | 27,434 | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` |
| `p49.boot_title` | `originals/p49/p49.boot_title.jsonl` | boot, title, menu, settings, cutscene | 32 | 6,920 | `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23` |
| `p49.late_flow` | `originals/p49/p49.late_flow.jsonl` | title, menu, bar_round, search, result, settings, pause, cutscene | 106 | 17,896 | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` |

These satisfy `--require-original` and count as `source: "original"` coverage,
but remain `gate: false` (reference-only) until the port can replay and emit
matching states/screenshots for each scenario.
`tools/parity/import_original_capture.py check` re-verifies the raw capture
evidence and round-trip hashes. A fresh real-original boot_title execution on
agent-34 is recorded in `analysis/parity/p89_live_original_capture_a34.json`
(13 shots, 218 trace lines, 110,529 ms; semantic input/step/screenshot sequences
equal to committed p49; PNG frames not committed).

**Synthetic unit vectors** (`source: "synthetic"`,
`provenance: "synthetic-unit-vector"`, `tolerance_profile: "exact"`,
`gate: true`, with a `synthetic-vector` replay spec):

| id | screens | records |
|---|---|---|
| `synthetic.boot_title_menu` | boot, title, menu | 19 |
| `synthetic.bar_round` | boot, title, menu, bar_round | 24 |
| `synthetic.search` | boot, title, menu, search | 25 |
| `synthetic.result` | bar_round, result | 14 |
| `synthetic.save_load` | boot, title, menu, save, load | 25 |
| `synthetic.settings` | boot, title, menu, settings | 23 |

These vectors cover boot/title/menu, bar rounds (score/rng/audio/input), search
(input/tabs/query/item), result, save/load/delete (including a missing slot),
and settings (slider/toggle/cancel), and together satisfy the required screen
coverage matrix. Their values, hashes (SHA-256 of
`synthetic-fixture:<label>`), cue names (`synthetic.*`) and `data` contents are
chosen fixtures — **not original-game values and not evidence of game
behaviour**. They exist so CI exercises load → replay → diff end to end and so
p02/p51/p52/p15–p20 have a working shared schema and harness.

Regenerate them deterministically with:

```powershell
python tools/parity/make_synthetic_goldens.py
```

The generator rewrites `goldens/replays/synthetic.*.replay.json`,
`goldens/synthetic/*.jsonl` and the synthetic entries of `manifest.json`; every
byte it writes is a pure function of its `build_specs()` fixtures. It preserves
non-synthetic `source: "original"` entries in the unified manifest.

---

## 4. Replay specs and producers `dg-parity-replay-v1`

A replay spec is a JSON document under `tools/parity/goldens/replays/`
(`*.replay.json`). Common fields: `schema` (`dg-parity-replay-v1`), `id`,
`scenario`, `producer`, `tick_rate`, `ticks`, `screens`, optional
`description`/`session`/`timeout_s`. Producer-specific fields:

### 4.1 `synthetic-vector`

Fixture emitter for the synthetic seed corpus. Extra fields: `provenance`
(must start with `synthetic`), `vector` (list of body records, no
header/summary), `summary` (summary record; `tick` defaults to the last body
tick), optional `evidence`. It expands header + vector + summary, validates
the result and returns it; it is **not** a game model.

### 4.2 `dg-runtime` (real port host runtime adapter)

Runs a built `dg_runtime` host executable with a generated input script and
transcribes its deterministic `dg_runtime_trace_v1` text trace into
`dg-parity-trace-v1` JSONL with `source: "port"`. Extra fields:
`script_lines` (non-empty list of `dg_runtime` input-script lines: `idle`,
`keys ...`, `hold ...`, `press ...`), `width`, `height` (default 160×90, must
be present), optional `extra_args` restricted by an allowlist
(`--skip-boot-flow`, `--skip-splash`, `--replay-boot-flow`,
`--backend=software|null`, `--width=N`, `--height=N`,
`--system-language=XX`).

The adapter invokes:

```
dg_runtime --ticks N --fixed-dt <repr(1.0/tick_rate)> --script <temp>/input.script
           --trace <temp>/runtime.trace --no-telemetry --data-root <repo>
           --width W --height H [extra_args]
```

Host binary resolution (`runner.resolve_host_binary`): explicit
`--host-binary PATH` if given, else the first existing candidate under the
repo root (`build/host/bin/dg_runtime[.exe]`,
`build/host/bin/Release/dg_runtime[.exe]`,
`build/host-msvc/bin/Release/dg_runtime.exe`), else `dg_runtime` on `PATH`.

Conversion (`runner.runtime_trace_to_records`) only transcribes what the
runtime trace actually reports — no expected values, cue names or screen
meanings are invented:

- `state`: emitted when the top state name changes; `screen` is mapped from
  the raw state (`title`→`title`, `gameplay`→`gameplay`, `pause`→`pause`,
  `settings`→`settings`; boot states `boot_checks`/`splash`/`loading`/
  `boot_notice`/`boot_logo`/`language_select`→`boot`; `error`→`error`;
  canonical screen names pass through; anything else→`other`), `raw` holds
  the runtime state name, `phase` is normalized to `enter`, `from` is the
  previous mapped screen when it differs. Per-tick `phase=`/`pushes=` counts
  are not state transitions and are carried through counters/events below;
- `event runtime.stack` when the `stack` string changes;
- `input` records (`hold`) for each physical key shown in the tick `input=`
  field (`pad` maps to `device: "gamepad", button: "pad"`);
- `score` records (target `score`) when the runtime `score` changes, with
  `delta` after the first observed value;
- `event input.dispatched` with `pushes` when the tick reports pushes > 0;
- `event title.action` when the tick reports an `action`;
- `event runtime.dispatch` when the cumulative `events`/`transitions` counters
  change;
- `event boot.<action>` for each `boot` trace line
  (`sequence`/`state` in `data`, optional `detail`);
- final `summary`: `result` is `quit` when the runtime `quit=1` else `ok`,
  `final_screen` mapped from `final_state`, `counters` prefixed from
  `config`, `assets`, `summary`, `summary_audio`, `summary_render`,
  `summary_save`, `summary_video` key/value fields (numbers parsed as ints or
  finite floats).
- `header`: `source: "port"`, `capture_tool: "dg_runtime"`, screens derived
  from observed states sorted in canonical schema order. `screens`/`description`
  from the replay spec are only fallbacks for the description and empty-screen
  case.

The runtime trace format is documented in
[`docs/architecture/runtime_app.md`](architecture/runtime_app.md) §5. Because
the adapter only maps states the current `dg_runtime` actually enters, a
scenario whose port states are not yet implemented will produce a trace with
fewer states/screens; such a replay cannot be compared against an `original`
golden with `exact` profile until the port emitters (p51/p20, p15–p20) emit
those records.

### 4.3 `command` (external JSONL producer contract for p51/p20)

Runs `argv` as a list (never a shell) with placeholders substituted
per argument: `{replay}` (absolute replay spec path), `{out}` (a temp output
file inside the adapter's temp work dir), `{repo}` (repo root). Working
directory is the repo root and `DG_PARITY=1` is set in the environment. If any
argument contained `{out}`, the producer must write a valid
`dg-parity-trace-v1` JSONL file there; otherwise stdout must be the trace.
Non-zero exit, timeout (default 120 s, `timeout_s` override), or invalid trace
is a `RunnerError`. Output is validated and returned as records.

This is the integration point for the p51/p20 port JSONL emitter and for
tooling that converts p02 raw captures into trace files.

---

## 5. CLI reference

Run from the repository root (`python tools/parity/run_parity.py ...`).
Exit codes: `0` success/pass, `1` validation or parity failure, `2` usage or
harness error.

| command | purpose |
|---|---|
| `schema [--out FILE]` | print canonical schema constants, profiles, producers |
| `validate --trace FILE [--json]` | validate one JSONL trace |
| `validate-manifest [--manifest M] [--json] [--allow-gaps]` | validate golden corpus and coverage |
| `add-golden --trace T --id ID [--manifest M] [--replay REL] [--gate\|--no-gate] [--gate-reason R] [--profile P] [--tolerance-json J] [--subdir DIR] [--expect-source S] [--capture K=V]... [--description D] [--added-by A] [--replace] [--dry-run]` | validate a trace, copy it into the corpus, compute SHA-256/size/records, insert deterministically into the manifest |
| `diff --golden G --actual A [--profile P] [--float-abs X] [--float-rel X] [--ignore-field PATH]... [--ignore-record-type TYPE]... [--json] [--json-out F]` | compare two traces |
| `replay --replay SPEC [--out FILE] [--force] [--session S] [--host-binary PATH]` | execute a replay spec and write/print canonical JSONL |
| `host-smoke [--host-binary PATH] [--ticks 24] [--json]` | run the reference predetermined input script on `dg_runtime` twice, convert both traces, diff them with the `runtime` profile and report the digest |
| `gate [--manifest M] [--report FILE] [--json] [--host-binary PATH] [--host-smoke] [--require-original] [--allow-coverage-gaps] [--repo-root DIR]` | validate the corpus, ensure required screen coverage, replay + diff every `gate: true` entry, optionally run host-smoke and/or require at least one original golden |

`gate` output is deterministic: the JSON report
(`dg-parity-gate-v1`) contains no timestamps or absolute host paths. Its
`entries[]` carry per-entry `status` (`replayed`, `self-checked`, `loaded`,
`error`), `pass`, `error`, `actual_sha256` and compact `diff` counts/first
mismatches. `coverage` is the screen→entry-id matrix; `coverage_gaps` lists
required screens without a gated entry. `--require-original` fails unless at least one real original capture is
ingested; default gate does not require it. The current unified manifest loads
`{"original": 3, "synthetic": 6}` entries: 6 synthetic entries are replayed and
diffed, 3 original entries are loaded-only references (`gate=false`), so
`gate --require-original --host-smoke` PASS proves corpus/schema/host-smoke
integrity, not original gameplay parity. The truthful port-vs-original delta
audit is `analysis/parity/p89_port_vs_original.json` (currently
`ORIGINAL_PARITY_GAP`).

---

## 6. CI wiring

- `tools/ci/validate_repo.py` registers two checks:
  - `parity-harness-tests`: `python -m unittest discover -s tests/parity -p "test_*.py" -v`
    (schema, diff/tolerance, manifest tamper detection, replay producers,
    runtime trace conversion, original-capture import, CLI exit codes, host
    smoke when a built binary is present);
  - `parity-gate`: `python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json`.
- `.github/workflows/build-host.yml` adds a "Parity harness tests and gate"
  step to both the Linux GCC and Windows MSVC jobs **after** the build:
  runs the unit tests and `gate --host-smoke` (the built `dg_runtime` is
  discovered from the build tree), so CI exercises both the synthetic corpus
  and the real host runtime adapter on both platforms.
- `.github/workflows/validate-repo.yml` runs `tools/ci/validate_repo.py`,
  which therefore runs both parity checks; its `json-files` check also
  validates every committed golden `.jsonl` as JSONL and `py-compile` checks
  the Python modules. All files are LF/UTF-8 to satisfy the repo audit.

Local verification performed for p14 on Windows (agent-17):

```
python tools/parity/make_synthetic_goldens.py
python -m unittest discover -s tests/parity -p "test_*.py" -v
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --host-smoke
```

`host-smoke` was verified with a locally built host runtime
(`cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=OFF`,
`cmake --build build/host --target dg_runtime`): `HOST SMOKE PASS ticks=24
records=41 sha256=e9210538688b4df64787c0d92b2ce69df92f77c9038c4243c88ae25aa7f44460
deterministic=True`, screens `boot,title,gameplay`, final screen `gameplay`.
This verifies the port host adapter plumbing and determinism only; it is not
parity against an original golden.

Local verification performed for p89 on Windows (agent-34, unified 9-entry
corpus):

```powershell
python tools/parity/run_parity.py validate-manifest
python tools/parity/import_original_capture.py check
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original --host-smoke --report analysis/parity/p89_gate_report.json
python -m unittest discover -s tests/parity -p "test_*.py"
```

Result: manifest VALID (9 entries, 3 original + 6 synthetic, 446 records,
`coverage_gaps=[]`, sha256 `accc66b5...f3f8400`); import check PASS; gate PASS
with `entries=9 gate_passed=6 gate_failed=0 loaded_only=3`, host-smoke PASS
(`ticks=24 records=41 sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`
deterministic=True); parity test suite PASS (175 tests, 2 skipped on Windows
for host-only capture cases at delivery; 180/180 CTest in the same build tree).
Port-vs-original comparison is 0/6 exact, 0/6 runtime, 0/6 semantic
(`ORIGINAL_PARITY_GAP`); see `analysis/parity/p89_port_vs_original.json`.

---

## 7. Capturing and adding goldens

### 7.1 Rules (non-negotiable)

- Original goldens must come from a **real capture** of
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
- Never fabricate, extrapolate, decode by guess, or copy port/synthetic values
  into a `source: "original"` trace. If a field was not observed, omit it and
  record the gap in the task report/docs; never mark unobserved values as
  observed.
- Never label synthetic fixtures as original. `synthetic` traces use
  `provenance` starting `synthetic`; add-golden rejects a trace whose header
  disagrees with the manifest and rejects `source: "port"` goldens.
- No raw game binaries, media, save files or large captures are committed
  under `tools/parity/goldens/`; only small derived JSONL and JSON metadata.
  Screenshots belong to p52's artifact policy; traces only carry
  `screenshot` metadata records (`sha256`, `width`, `height`, optional safe
  relative `path`).

### 7.2 Adding an original capture (p02 / p49 / p50 → p14)

1. Obtain the captured session artifacts and their provenance: capture
   session id/tool, original executable hash, scenario, ticks/tick rate,
   warm-up/seed inputs, and evidence pointers (dumps, logs, screenshots).
2. Convert the capture into `dg-parity-trace-v1` JSONL using a deterministic
   converter script under `tools/` (keep the converter with the capture task
   so the conversion is reproducible). The header must contain
   `"source": "original"`, `"provenance"` describing the capture session,
   `"original_exe_sha256": "9c657b...a082"`, ordered `screens`, `tick_rate`,
   and optionally `session`, `evidence`, `capture_tool`, `capture_session`.
   Time must be logical ticks, never wall-clock timestamps. Validate:
   `python tools/parity/run_parity.py validate --trace <file>`.
3. Add it to the corpus with `add-golden` (default subdir `p02` for
   `original`; use e.g. `--subdir p02` explicitly). Original entries default
   to `gate: false` with an explanatory `gate_reason` until the port can
   replay that scenario; pass `--gate --replay replays/<id>.replay.json` once
   a real port producer/replay spec exists:
   ```powershell
   python tools/parity/run_parity.py add-golden `
     --trace C:\dgps4-cache\captures\p02\boot_title.jsonl `
     --id p02.boot_title `
     --expect-source original `
     --capture session=p02-2026-12-30 --capture tool=warp-introspect `
     --description "p02 original boot->title capture" `
     --added-by agent-6/p02
   ```
   The tool validates the trace, copies it to
   `tools/parity/goldens/p02/<id>.jsonl`, computes `sha256`/`bytes`/`records`,
   and rewrites `manifest.json`.
4. Once port emitters exist, create a replay spec using `dg-runtime` (host
   scripted inputs) or `command` (p51/p20 JSONL emitter) and run:
   ```powershell
   python tools/parity/run_parity.py add-golden --replace `
     --manifest tools/parity/goldens/manifest.json `
     --trace <same original jsonl> --id p02.boot_title `
     --replay replays/p02.boot_title.replay.json --gate `
     --profile runtime --tolerance-json '{"float_abs":0.0001,"float_rel":0.0001}' `
     --gate-reason "..."   # only needed if you choose --no-gate
   python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original
   ```
   Every tolerance override must be justified in the report/docs; start at
   `exact` and only widen specific fields/values with evidence.
5. Update `tools/parity/goldens/` docs/manifest provenance, run the full test
   suite and gate, and record exact commands/outputs/hashes in your task
   report.

### 7.3 Wiring a port trace (p51/p20 → p14)

Two supported paths:

- **Host runtime replay (`dg-runtime`)**: write a replay spec with
  `script_lines` (predetermined inputs), `ticks`, `width`, `height`, optional
  allowlisted `extra_args`. `gate` runs `dg_runtime`, converts the trace and
  diffs it against the golden with the entry's policy. Add `producer:
  "dg-runtime"` scenarios as `source: "port"` replay specs; they are not
  goldens themselves.
- **External emitter (`command`)**: expose a deterministic CLI that accepts the
  replay spec metadata and emits `dg-parity-trace-v1` JSONL
  (`source: "port"`), reading inputs from the replay spec or repo. Point the
  replay spec's `argv` at it (`{replay}`, `{out}`, `{repo}` placeholders),
  then gate replays/diffs it. If p51/p20 chooses a different JSON record
  vocabulary, send it to p14 so `schema.py`/`runner.py` can be extended
  without breaking existing goldens (schema version bump + migration).

### 7.4 Sandbox / hidden-state notes

- Golden files are plain JSONL under `tools/parity/goldens/`; no originals or
  binaries are stored there.
- Synthetic fixtures are marked in header `source`/`provenance`, manifest
  `source`/`provenance`/`description`, replay spec `provenance`/`description`
  and generator code; `gate` reports `loaded_by_source` so the synthetic seed
  can never be mistaken for original coverage.
- The gate's `--require-original` switch is the explicit readiness check for
  "real original capture present"; the unified manifest has 3 original entries
  (reference-only `gate=false`), so it passes while the gate replay count is
  still the 6 synthetic vectors. Original gameplay parity is tracked separately
  in `analysis/parity/p89_port_vs_original.json`.

### 7.5 Recovered gameplay vector corpus (p15)

`tools/gameplay/p15_bar_parity.py` encodes the recovered p04 bar-rule vectors
(472 cases / 66 functions) and p05 state-machine trace vectors (46 vectors /
42 transitions) as `dg-parity-trace-v1` JSONL under
`tools/parity/goldens/p15/` with a separate manifest (2 gated entries). Both
entries use `source: "synthetic"` with explicit provenance
`synthetic-p04-recovered-vectors` / `synthetic-p05-recovered-vectors` because
they are recovered reference vectors, not raw runtime captures, and the schema
has no "recovered" source category; they must never be cited as original
captures. The `command` producer runs the committed Python recovered models,
not the C++ runtime, so this is a vector-drift + harness regression gate; the
C++ p04 parity test is `bar_rules_p04_vector_parity` in `dg_bar_rules_tests`.
Gate it with `--allow-coverage-gaps` (bar gameplay envelope only). Full
encoding, tolerance justification, drift check and commands are in
[`gameplay/bar_parity_p15.md`](gameplay/bar_parity_p15.md).

---

## 8. Known gaps / handoff

- **Original captures are ingested but reference-only (`gate: false`).** The
  unified manifest has 3 `source: "original"` traces (p02.full_flow,
  p49.boot_title, p49.late_flow; 446 total records with the 6 synthetic
  vectors). They validate schema/provenance and satisfy `--require-original`,
  but have no port replay spec yet and are loaded-only in the gate. Port host
  replays reach only boot/title/gameplay and emit no screenshot records, so
  port-vs-original diffs are 0/6 exact/runtime and 0/6 semantic
  (`ORIGINAL_PARITY_GAP`, `analysis/parity/p89_port_vs_original.json`). Required
  next step: add a port emitter/shim that records recovered state/event/UI/
  screenshot semantics for menu, settings, bar_round, search, result, load,
  pause, cutscene, then attach replay specs with `gate: true` and justified
  tolerances.
- **p51/p20 emitter contract not yet received.** `command` producer adapter and
  schema are documented and tested; if p51/p20 emit a different record
  vocabulary, extend `tools/parity/schema.py` + `runner.py` as above.
- **Port runtime state coverage is currently partial.** `dg_runtime` r11
  enters `boot`, `title`, `gameplay` (and `pause`/`settings` only if reached);
  in the p89 audit replays driven by original input timing it reaches only
  boot -> title -> gameplay. Bar/search/result/load/pause/cutscene screens are
  not yet reachable in the host runtime trace; the synthetic vectors covering
  them are harness exercises only, and original goldens for those screens must
  remain `gate: false` until the corresponding port states/emitters land
  (p15-p20/p51). The runner's replay tick cap (`ticks <= 1,000,000`) also
  prevents tick-faithful replay of the 3,532,767 ms p02.full_flow capture; the
  p89 p02 probe is truncated to 300,000 ms.
- **Original PNG frames are animation-phase dependent and not committed.**
  Fresh real-original runs match the committed p49 capture semantically
  (inputs/steps/shot tags/states) but are not pixel-identical (agent-38 audit:
  diff pixels 0.03%-50.6%, MAD 0.007-3.28 under animation/video timing); keep
  original goldens reference-only and use tolerant pixel comparison (p52).
- **Synthetic vectors are not gameplay evidence.** Values, hashes, cues and
  event names prefixed `synthetic.`/`fixture_` are arbitrary fixtures chosen to
  exercise every schema field; they carry no claim about the original game.
- **Console parity is PENDING.** p14 runs on the host/CI Python; no PS4
  hardware execution or console trace capture has been performed or claimed.

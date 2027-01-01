# Wave-5 no-placeholder gate

Task: `p77` (core). Tool: `tools/qa/placeholder_scan.py`.
Baseline: `analysis/placeholder_scan.json` (schema `dgps4.placeholder-scan.v1`).
Tests: `tools/qa/test_placeholder_scan.py`.

Wave 5 replaces the wave 1-4 clean-room prototype with recovered original game
logic, real assets, real font/texture rendering and real video decode
(`docs/ps4/real_port_plan.md` section 1.3). This gate makes the remaining
placeholders, stubs and clean-room hooks visible as a deterministic baseline and
blocks any *new* one from entering the runtime/UI/renderer source tree.

The scanner is standard-library-only Python 3.8+ and deterministic: no
timestamps, sorted paths/lines/rules, stable JSON.

## Scope

Scanned roots (repo-relative): `src/**` and `scripts/ps4/**`.

Scanned extensions: `.c`, `.cc`, `.cpp`, `.cxx`, `.h`, `.hh`, `.hpp`, `.hxx`,
`.inc`, `.inl`, `.cmake`, `.sh`, `.py`, `.ps1`, and `CMakeLists.txt`.

Excluded directory segments: `.git`, `.hg`, `.svn`, `.agent`, `.venv`, `venv`,
`build`, `out`, `dist`, `node_modules`, `__pycache__`, `.pytest_cache`,
`.mypy_cache`, `tests`, `third_party`; files named `test_*`, `*_test.cpp`,
`*_test.py`; and all non-source files (docs, JSON, binary assets).

Rationale: test fixtures and `third_party` code legitimately contain words such
as `placeholder`, `stub` and `RuleHooks`; the gate targets shipping runtime
paths. Scanner self-tests live in `tools/qa/test_placeholder_scan.py`, outside
the scanned roots. Build flags that pin the PS4 renderer to a stub are scanned
through `scripts/ps4/**` and `src/render/**/CMakeLists.txt`.

## Rule catalog

15 rules, 3 severities (`blocker`, `high`, `medium`). Rule IDs are stable gating
identifiers; gap IDs refer to `analysis/release_gaps.json`.

| Rule | Severity | Category | Detects | Release gaps |
| --- | --- | --- | --- | --- |
| `PH-HASHED-BLOCK` | high | hashed-placeholder-block | FNV-1a hash-derived placeholder image blocks (`placeholder_color/min/max/alpha/quads`, `placeholder_quads`, `fnv1a64`) in `src/ui/runtime/ui_screen_renderer.*` and `src/ui/demo/screen_demo.cpp` | LOC-04, UI-01 |
| `PH-5X7-FALLBACK-GLYPH` | high | fallback-glyph | Embedded 5x7 bitmap fallback font path (`bitmap_fallback_font.*`, `bitmap_font::`, `via_bitmap`, `bitmap_fallback_count`, `5x7` under `src/ui/`) | LOC-04, UI-01 |
| `PH-PLACEHOLDER-STATE` | blocker | placeholder-flow | Clean-room d08 Boot -> Title -> Gameplay placeholder state machine, `dg::core::placeholder`, placeholder replay demo (`placeholder_states`, `core::placeholder`, `placeholder::*`, `default_placeholder_script`, `record_placeholder_demo`, `kPlaceholderDemoScenario`) | BOOT-01, INPUT-01, UI-01 |
| `PH-GENERIC-PLACEHOLDER` | medium | placeholder | Catch-all for remaining `placeholder` markers in `src/` not already classified by a specific rule (cleared `+28` deck bonus, unresolved Base FText tokens, runtime-supplied button labels, etc.); evaluated only when no specific rule matched the line | derived from context |
| `STUB-DECODE-HOOK` | blocker | decode-stub | Host-build `Ps4DecodeHookStub`, `ps4-decode-hook-stub`, `ps4-decode-hook-unavailable`, OpenOrbis AvPlayer/Videodec2 empty void stubs, hardware/software decode hooks disabled or unproven (`src/video/`) | VID-01 |
| `STUB-VIDEO-FFMPEG-DEFAULT-OFF` | high | decode-stub | `DG_VIDEO_ENABLE_FFMPEG` default `OFF` in `src/video/CMakeLists.txt` or `scripts/ps4/` | VID-01 |
| `STUB-RENDER-BACKEND` | high | renderer-stub | Host-build GNM/Vulkan stub renderers (`GnmStubRenderer`, `VulkanStubRenderer`), nullptr GCM/Vulkan hooks (`TODO(ps4-gcm)`, `TODO(ps4-vulkan)`), `not implemented` renderer messages, PS4 window/platform boundary stubs and host-stub CMake defaults (`src/render/`, `src/platform/`) | REND-01, REND-02, REND-03, INPUT-03 |
| `STUB-TODO-MARKER` | medium | todo-placeholder | `TODO`/`FIXME`/`XXX`/`HACK` markers in `src/` not already classified by a specific rule (e.g. `window_ps4.cpp` video/pad TODOs) | derived from context |
| `STUB-BLACK-FRAME-SHELL` | blocker | runtime-shell-stub | PS4 `RuntimeFacade`/`Ps4RuntimePorts` service shell that only clears `Color::black()` (`src/ps4_app/`) | BOOT-01 |
| `STUB-PS4-BUILD-GNM-OFF` | high | renderer-stub | PS4 build/package scripts that pin `-DDG_RENDER_PS4_GNM=OFF`, default `PS4_RENDER_PS4_GNM:-OFF`, or describe the nullptr GCM hook stub (`scripts/ps4/`) | REND-02, PKG-05 |
| `GAME-RULEHOOK` | high | clean-room-rulehook | Clean-room gameplay isolation: `RuleHooks`, `ScoringHooks`, `UnresolvedMechanic`, `unresolved_mechanics`, `find_unresolved`, `HypothesisRef`, `find_hypothesis`, `SessionPolicies` | GAME-01, GAME-02, SEARCH-01, SCORE-01, SEARCH-03 |
| `GAME-HYPOTHESIS` | high | hypothesis | Hypothesis-marked rules/transitions: `hypothesi*`, `[hypothesis...]`, `Confidence::Low\|Blocked`, `TransitionConfidence::Hypothesized\|ConfirmedCallHypothesizedCondition` (`src/gameplay/`, `src/event_runtime/`, `src/scoring_ui/`) | GAME-01, GAME-02, SCORE-01, EVT-03 |
| `GAME-CLEANROOM-MARKER` | high | clean-room-reimplementation | Gameplay sources declaring themselves a clean-room reimplementation (`clean-room` / `clean room` in `src/gameplay/`) | GAME-01, GAME-02, GAME-03 |
| `GAME-DIAGNOSTIC-CONTINUE` | high | diagnostic-continue | EventScript VM/router diagnostic-and-continue defaults: `add_diagnostic(...)`, `handle_generic(...)`, 4 generic `{"command","unknown"}` descriptors, `generic_command_events`/`unrouted_events`/`unclassified_events`/`unhandled_kinds`/`mark_unrouted(`, `RouteCategory::Unknown` (`src/story/`, `src/event_runtime/`) | EVT-01, EVT-02, EVT-03 |
| `CLAIM-UNVERIFIED` | medium | unchecked-claim | Source comments/strings explicitly marked `[ASSUMED]`, `[unverified]`, `[unproven]`, `unverified`, `unproven`, or `assumed` (negated forms such as "never assumed zero" do not match) | derived from context |

The catch-all rules (`PH-GENERIC-PLACEHOLDER`, `STUB-TODO-MARKER`) are evaluated
only on lines where no specific rule matched, so a line is never double-counted.
Multiple distinct specific rules on the same line are all reported.

## Genuine placeholders vs benign strings

A finding is **genuine** when the matched text marks the port's own runtime as a
placeholder/stub/unwired clean-room path, or explicitly records an unchecked
claim that still needs original-exe/data evidence. A match is **benign** only
when it is:

1. syntax or file-format terminology (`{0}`/`{name}` localization format tokens,
   `{index}` movie filename templates, WAV RIFF header sizes patched on
   `finish()`),
2. data-faithful naming of the original game's own entries (the original
   disabled legacy `DA_SkillItem_0006..0008` skill entries),
3. a comment comparing timing to (or describing) a historical clean-room
   piece rather than implementing it, or
4. an external SDK detail (OpenOrbis system stub libraries / `getcwd()` ENOSYS
   stub), or
5. evidence metadata describing the original game's placeholder layout literals
   (`ui_bindings.cpp`) or a dry-run tool name (`compile_shaders.py --print-only`).

Every benign exclusion is an explicit entry in the scanner allowlist: an ID, a
rule id, a path regex, a line regex and a written reason. Allowlisted matches
are still emitted in the JSON report under `suppressed` with their
`path:line`, `allowlist` id and `reason`, and their counts appear in
`summary.suppressed_by_allowlist`; they are never silently dropped.

Current allowlist (10 entries):

| ID | Rule | Path | Benign pattern | Reason |
| --- | --- | --- | --- | --- |
| AL-01 | `PH-GENERIC-PLACEHOLDER` | `src/(text/loc_(formatter\|validation\|runtime)\|loc_ui/loc_ui_(report\|runtime)).(cpp\|h)` | `placeholder` | Localization `{0}`/`{name}` format-string syntax and its audit/reporting code |
| AL-02 | `PH-GENERIC-PLACEHOLDER` | `src/audio/include/dg/audio/wav_io.hpp` | `placeholder sizes and patched on finish` | WAV RIFF header sizes, file-format detail |
| AL-03 | `PH-GENERIC-PLACEHOLDER` | `src/runtime/video_manifest.cpp` | `placeholder` | Movie filename `{index}` template token |
| AL-04 | `PH-GENERIC-PLACEHOLDER` | `src/gameplay/data/model.(cpp\|h)` | `DisabledPlaceholder\|disabled legacy placeholders` | Original disabled legacy skill entries (GAME-03 tracked separately) |
| AL-05 | `PH-GENERIC-PLACEHOLDER` | `src/gameplay/data/loader.cpp` | `Legacy disabled placeholders intentionally reuse numeric IDs` | Comment on original disabled skill IDs 6-8 |
| AL-06 | `PH-PLACEHOLDER-STATE` | `src/gameplay/boot_sequence.h` | `d08's placeholder boot` | Comment comparing recovered g06 boot timing to old d08 placeholder boot |
| AL-07 | `STUB-RENDER-BACKEND` | `src/platform/paths_ps4.cpp` | `ENOSYS stub in OpenOrbis` | PS4 libc `getcwd()` ENOSYS stub in external SDK |
| AL-08 | `PH-GENERIC-PLACEHOLDER` | `src/ui/screens/ui_bindings.cpp` | `layout literal\|placeholder literals` | Evidence metadata describing original WB_Choise layout literals overridden at runtime |
| AL-09 | `PH-GENERIC-PLACEHOLDER` | `src/render/ps4/scripts/compile_shaders.py` | `placeholder tool names` | `--print-only` dry-run placeholder compiler tool names |
| AL-10 | `STUB-DECODE-HOOK` | `src/video/CMakeLists.txt` | `OpenOrbis stub libraries` | OpenOrbis system stub import libraries (external SDK detail) |

Allowlist policy:

- Adding an allowlist entry requires a path regex, a line regex and a specific
  written reason; it changes `config_sha256`, so the baseline must be
  regenerated and reviewed in the same change.
- Do not allowlist a genuine stub while the runtime path is still a stub; fix
  the code and ratchet the baseline instead.
- `CLAIM-UNVERIFIED` findings are honest disclosures of unverified/assumed
  behavior, not placeholders. They are kept as low-noise `medium` findings so
  unchecked claims remain visible until backed by evidence (exe address, asset
  field, captured trace).

## Baseline and ratchet workflow

`analysis/placeholder_scan.json` is the committed baseline produced by:

```bash
python tools/qa/placeholder_scan.py --write-baseline analysis/placeholder_scan.json
```

It is a full deterministic scan report: `schema`, `scanner_version`,
`config_sha256` (digest of all rules + allowlist + scope), `scan_scope`,
`summary`, `findings` and `suppressed`. Each finding carries `rule`, `category`,
`severity`, `path`, `line`, `match`, `text`, `line_hash` (first 16 hex of
SHA-1 over the whitespace-normalized line) and `gaps`.

Finding identity for gating is the multiset key
`(rule, path, line_hash)`:

- Moving a marked line without changing its normalized text does **not** create
  a new finding (the baseline `line` is just the line at baseline time).
- Adding any new marked line, or editing a baselined marked line (including
  changing its rule match), fails the gate as `NEW [rule] path:line`.
- Removing or fixing a baselined line is reported as `STALE [rule] path:line`;
  by default this is a warning, with `--strict-stale` it fails until the
  baseline is regenerated (ratcheted down).
- If `config_sha256` in the baseline differs from the current rule catalog /
  allowlist, the gate fails with `config: MISMATCH`.
- `--fail-on-any` fails whenever any genuine finding remains, even if it is in
  the baseline. Use it only for final zero-placeholder sign-off; the ratchet
  uses `--strict-stale` while the baseline is non-empty.

Typical gate invocation:

```bash
python tools/qa/placeholder_scan.py --gate --strict-stale \
  --baseline analysis/placeholder_scan.json
```

Other CLI forms:

```bash
python tools/qa/placeholder_scan.py                      # full text report
python tools/qa/placeholder_scan.py --summary-only       # counts per rule only
python tools/qa/placeholder_scan.py --show-suppressed    # list allowlisted matches
python tools/qa/placeholder_scan.py --json               # JSON scan to stdout
python tools/qa/placeholder_scan.py --json-out build/placeholder_scan.json
python tools/qa/placeholder_scan.py --list-rules         # catalog + allowlist
python tools/qa/placeholder_scan.py --root <repo>        # scan another checkout
python tools/qa/placeholder_scan.py --gate --json-out build/placeholder_gate.json
python tools/qa/placeholder_scan.py --gate --fail-on-any # final sign-off
```

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | scan completed, or gate passed (possibly with stale warnings when `--strict-stale` is not set) |
| 1 | gate failed: new findings, config mismatch, stale entries with `--strict-stale`, or remaining findings with `--fail-on-any` |
| 2 | usage / root error, missing baseline, invalid JSON, unsupported baseline schema, or baseline without a `findings` array |

When `--gate` and `--json-out` are combined, the output file is the full current
scan report plus a `gate` object (`passed`, `exit_code`, baseline path/hash,
counts, `new`, `stale`, config match, flags). `--gate --json` prints that same
combined payload to stdout; text goes to stdout only when `--json` is absent.

### Refreshing the baseline

1. Fix/remove genuine placeholder code, or (only with written justification)
   add/update an allowlist entry in `tools/qa/placeholder_scan.py`.
2. Regenerate: `python tools/qa/placeholder_scan.py --write-baseline analysis/placeholder_scan.json`.
3. Verify: `python tools/qa/placeholder_scan.py --gate --strict-stale --baseline analysis/placeholder_scan.json`.
4. Run tests: `python tools/qa/test_placeholder_scan.py`.
5. In the change description, cite which rule/gap entries shrank; pair
   removals with evidence records described below. The baseline should only
   grow when a new finding is deliberately accepted and linked to a tracked
   gap/task; new placeholders are otherwise rejected by review.

## Current baseline (snapshot from p77)

- 520 source files scanned, 15 rules, 10 allowlist entries.
- 716 genuine findings (137 blocker, 525 high, 54 medium), 136 suppressed benign.
- `config_sha256`: `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`.

| Rule | Findings |
| --- | ---: |
| `GAME-RULEHOOK` | 245 |
| `PH-PLACEHOLDER-STATE` | 119 |
| `GAME-HYPOTHESIS` | 102 |
| `PH-5X7-FALLBACK-GLYPH` | 44 |
| `GAME-DIAGNOSTIC-CONTINUE` | 40 |
| `STUB-RENDER-BACKEND` | 39 |
| `PH-GENERIC-PLACEHOLDER` | 31 |
| `GAME-CLEANROOM-MARKER` | 25 |
| `PH-HASHED-BLOCK` | 20 |
| `CLAIM-UNVERIFIED` | 18 |
| `STUB-DECODE-HOOK` | 15 |
| `STUB-PS4-BUILD-GNM-OFF` | 8 |
| `STUB-TODO-MARKER` | 5 |
| `STUB-BLACK-FRAME-SHELL` | 3 |
| `STUB-VIDEO-FFMPEG-DEFAULT-OFF` | 2 |

Suppressed benign by allowlist: AL-01 115, AL-02 1, AL-03 6, AL-04 6, AL-05 1,
AL-06 1, AL-07 1, AL-08 3, AL-09 1, AL-10 1.

The largest clusters are the clean-room gameplay hook surface
(`GAME-RULEHOOK`/`GAME-HYPOTHESIS`/`GAME-CLEANROOM-MARKER` = 372 lines across
`src/gameplay` and `src/scoring_ui`), the d08 placeholder flow
(`PH-PLACEHOLDER-STATE` = 119 lines across `src/core`, `src/slice`, `src/replay`,
`src/host`, `src/CMakeLists.txt`), and UI placeholder blocks/5x7 font
(`PH-HASHED-BLOCK` + `PH-5X7-FALLBACK-GLYPH` = 64 lines in `src/ui`). Each
finding is listed with `path:line` in `analysis/placeholder_scan.json` and in
the text report.

## CI gate integration

`tools/ci/validate_repo.py` runs two checks (category `python`, so they run in
both full and `--quick` modes):

| Check id | Command |
| --- | --- |
| `placeholder-scan-tests` | `python tools/qa/test_placeholder_scan.py` |
| `placeholder-gate` | `python tools/qa/placeholder_scan.py --gate --strict-stale --baseline analysis/placeholder_scan.json` |

`.github/workflows/validate-repo.yml` already runs
`tools/ci/validate_repo.py` on push to `main` and on pull requests, so no
workflow edit is needed. Running `--quick` locally executes the same two
checks. The gate uses `--strict-stale` so the committed baseline always matches
the tree; fix or ratchet the baseline in the same change rather than leaving
stale entries.

Note: at p77 time `validate_repo.py --quick` still reports two pre-existing
failures in `repo-hygiene-tests` / `repo-hygiene-audit` due to an unrelated
secret-scanner hit in `agent-kit/bin/fleet-talk.py:109`
(`url-embedded-credentials`). That file is outside p77's scope and unchanged;
both placeholder checks pass.

## Usage by p32 / audit / release sign-off

- **p32 audit and release-gap audit**: call
  `python tools/qa/placeholder_scan.py --gate --strict-stale --json-out build/placeholder_gate.json`
  as the no-placeholder sub-gate. The JSON `findings[].gaps` array maps each
  hit to `analysis/release_gaps.json` IDs (`BOOT-01`, `LOC-04`, `VID-01`,
  `UI-01`, `GAME-01/02/03`, `SEARCH-01/03`, `SCORE-01`, `INPUT-01/03`,
  `REND-01/02/03`, `PKG-05`, `EVT-01/02/03`), so an audit can count open
  placeholder lines per gap without re-scanning text.
- **Final sign-off**: once the baseline is ratcheted to zero findings, run
  `--gate --fail-on-any`; it fails on any remaining genuine finding even if a
  stale baseline still lists it.
- **p76 evidence ledger coordination**: p76 delivered the evidence-ledger
  schema `dgps4.evidence-ledger.v1` (`docs/rev/evidence_schema.md`,
  `tools/rev/validate_evidence.py`, baseline `analysis/evidence/lint_baseline.json`)
  so recovered mechanics can cite exe addresses, asset fields or captured
  traces. p77 does not modify p76 files; instead, when a genuine finding is
  removed or reclassified, pair the baseline ratchet in
  `analysis/placeholder_scan.json` with a valid evidence-ledger record for the
  recovered behavior (and validate it with p76's tool). This keeps the
  no-placeholder gate and evidence ledger aligned: a placeholder line may only
  disappear because the real logic/asset landed, not because the keyword was
  reworded.
- **Reporting**: `python tools/qa/placeholder_scan.py --summary-only` prints the
  per-rule table and counts; `--show-suppressed` prints every benign allowlisted
  line with its reason; `--json` gives the full machine-readable report.

## Extending the scanner

1. Add a `Rule(...)` in `build_rules()` with a stable ID, category, severity,
   anchored include/exclude regexes, release gap IDs and a description; prefer
   a specific rule over widening `PH-GENERIC-PLACEHOLDER`.
2. Add a detection case and variants to `RuleDetectionTests` in
   `tools/qa/test_placeholder_scan.py`; add an allowlist fixture if benign
   strings are excluded.
3. If a benign string needs excluding, add an `Allowlist(...)` entry with a
   unique ID, path regex, line regex and written reason.
4. Regenerate the baseline (`--write-baseline`), run `--gate --strict-stale`,
   run the tests, and keep `docs/qa/no_placeholder_gate.md` in sync.

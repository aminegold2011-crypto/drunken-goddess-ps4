# p16 agent-51 — Independent search/collection conformance verification

Verification-only helper slice for owner `p16` (agent-60). It adds new
`p16_agent51_*` files and an additive guarded CMake hook; it does not edit the
search runtime (`src/gameplay/search_collection.*`), the p06 oracle/vectors,
the host parity layer, or result UI.

## What is verified

| Layer | Source | Count | Independent check |
|---|---|---:|---|
| p06 recovered rules corpus | `analysis/gameplay/p06_search_rules_vectors.json` | 311 vectors, 53 rules, 21 units | disk sha256 `bdecaa64…c1a88`, oracle `build_document` canonical re-derivation + evidence pins, and agent-51 model cross-check on 81 overlapping vectors / 142 assertions (0 failures). The 30 U07 input-modifier vectors (2 rules) are verified by the agent-52 probe/emulation evidence, not by this tool's independent model. U11 `has_escape_special_soul` was aligned to the exe all-entries AND loop by fix06-agent-52 (U11 still 5 vectors). |
| Frozen native Unicorn vectors | `analysis/gameplay/p16_agent51_native_vectors.json` (byte copy of agent-50 branch `002849f` artifact) | 40 (acquire 17, eligibility 14, draw 7, build 2) + 12 divergence cases | sha256 `37ca583c…12a55f`; agent-51 independent Python model 40/40; native LCG sequence/state reproduced |
| Spec-derived edge/tie/rounding supplement | `analysis/gameplay/p16_agent51_extra_vectors.json` | 160 across 9 groups | deterministic generator + agent-51 model 160/160 + p06 oracle cross-check 47/47 |
| C++ native API harness | `tests/gameplay/p16_agent51_search_conformance.cpp` | 200 total run vectors (40 native + 160 extra) | strict JSON comparator, negative controls, transcript replay |

Extra-vector groups: `required_coin` 19, `acquire` 28, `eligibility` 29,
`draw` 30, `build` 8, `on_update_alcohol` 18, `reduce_search_count` 10,
`clear_search_count` 8, `can_resume_from_save` 10. The extra-vector document
records the p06 corpus sha256 it was derived against (`bdecaa64…c1a88`); its
own file sha256 is `12816864…36a2b0e` (131,689 bytes, unchanged content length
after the fix06-agent-52 U11 oracle/vector alignment).

## Tool usage

```powershell
# Audits + independent model + comparator negative controls
python tools/gameplay/p16_agent51_search_conformance.py `
    --audit-corpus --audit-native --check-extra --selftest

# Regenerate the deterministic extra vector file
python tools/gameplay/p16_agent51_search_conformance.py --emit-extra

# Run the compiled C++ harness against native+extra vectors
python tools/gameplay/p16_agent51_search_conformance.py --harness <exe> --quiet

# Replay a captured JSONL transcript (negative/positive comparator check)
python tools/gameplay/p16_agent51_search_conformance.py --input-jsonl <file>
```

Exit codes: 0 pass, 1 mismatch/audit failure, 2 usage/IO error. `--json`
emits a machine-readable summary. Non-finite multipliers are encoded on the
wire as `"__Infinity__"`, `"__NegInfinity__"` or `"__NaN__"` so the strict
gameplay JSON reader accepts them; the harness maps them to IEEE values.

## CMake integration

`tests/gameplay/CMakeLists.txt` runs `check_cxx_source_compiles` (with
`CMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY` and the `src` include directory)
for the `native_*` search API. Only when the API exists and
`dg_search_collection` is a target does it add
`dg_p16_agent51_search_conformance`; ctest then runs
`gameplay.p16_agent51_search_conformance`. On branches without agent-1's
recovered API the probe fails cleanly and existing targets are unchanged.

## Context and boundaries

- Extra expected values come from a third independent Python model written
  from `docs/gameplay/search_rules_recovered.md` (U01/U02/U04/U09), not from
  agent-1's C++ code. It was verified to agree with the p06 oracle on all
  overlapping extra vectors and with agent-1's implementation on 200/200.
- The native Unicorn vectors remain authoritative for executable-observed
  behavior; this slice does not claim new exe probes.
- `on_update_alcohol` with `max_search_count < 1` and `denominator == 0` are
  excluded: the current native API clamps to `rule.max_search_count` (0 when
  max is 0) and skips on denominator 0, while the p06 oracle uses
  `max(1, max_204)` and would divide by zero. The exact exe boundary is not
  pinned by the recovered vectors; follow-up needed before asserting it.
- The acquire gate float tolerance epsilon is not extracted; vectors separate
  exact `1.0f` from far values (`0.5`, `0.0`, `-1.0`) and exercise the
  integer gate fields (`+4`, `+8`, `+0xc`, `+0x10 <= 0`, `+0x30`).
- Blocker B01 (`obj+0x124` challenge branch) is closed by agent-46's C02
  implementation: the extra vector asserts the recovered denial
  (`return_al: 0`, zero valid unlocked special drinks) and that the retired
  `challenge_gate_blocked` flag stays false. The 0x144e0c540
  final-level/challenge shortcut is exercised by the draw vectors (skip normal
  gates when `GrantKeyItems` is empty; reject when it is non-empty).
- This harness calls agent-1's `native_*` API directly; it does not exercise
  the clean-room host `DeterministicRng` or host runtime adapter paths. Those
  remain subject to owner alignment and parity tests (D01 etc.).

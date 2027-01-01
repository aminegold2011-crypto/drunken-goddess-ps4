# fix10 helper agent-51 — BCS/GVAS/INI differential tooling

Reproducible C++ vs Python save-codec differential probes and live-original
schema checks used for the `fix10` helper report
(`reports/helpers/fix10-agent-51.md`). No original game/save bytes are stored
in this directory; the four live captures are materialized at run time from
the sha256-pinned evidence JSON on branch `agent-43/help-fix10`.

## Files

| file | purpose |
|---|---|
| `fix10_agent51_codec_probe.cpp` | C++ probe: runs strict/tolerant GVAS, typed BCS load/save and INI parse/apply on a TSV manifest, prints status/code/len/fnv/detail. |
| `fix10_agent51_build_probe.sh` | Builds the probe with g++ C++17 against the current repo or an owner snapshot (`--save-root`). |
| `fix10_agent51_extract_live.py` | Verifies and writes the four live original captures from `original_live_captures.json` (a43 evidence). |
| `fix10_agent51_schema_analysis.py` | Live INI/GVAS schema vs port defaults, fresh INI comparison, valid base round-trip. |
| `fix10_agent51_differential_fuzz.py` | Deterministic corpus (valid/mutated/truncated/boundary GVAS+INI) differential against `tools/gameplay/bcs_save_codec.py`. |
| `fix10_agent51_typed_check.py` | Typed-loader mutation differential (live GameData/SystemData) with an optional analysis-only SDV-cap-raised probe. |
| `fix10_agent51_inspect_case.py` | Dumps C++ vs Python output/diff for named corpus cases. |

## Reproduction (from repo root, Git bash for the build)

```bash
# 1. Live captures (from a43 evidence JSON on origin/agent-43/help-fix10)
git show origin/agent-43/help-fix10:reports/evidence/fix10/agent43/original_live_captures.json \
  > ../work/fix10_agent51/original_live_captures.json
python tools/rev/fix10_agent51_extract_live.py \
  --captures-json ../work/fix10_agent51/original_live_captures.json \
  --out-dir ../work/fix10_agent51/live

# 2. Build probe.  The probe uses the tolerant entry points introduced by the
# fix10 owner, so it builds against the owner snapshot / fixed tree (not the
# unmodified baseline).  --save-root is the tree whose src/save files are used.
bash tools/rev/fix10_agent51_build_probe.sh \
  --save-root ../work/fix10_agent51/owner_snapshot \
  --out ../work/fix10_agent51/probe_owner

# 3. Schema analysis
python tools/rev/fix10_agent51_schema_analysis.py \
  --live-dir ../work/fix10_agent51/live \
  --json-out ../work/fix10_agent51/schema_analysis.json

# 4. Differential fuzz (2746 (case, mode) pairs, 1313 corpus files)
python tools/rev/fix10_agent51_differential_fuzz.py \
  --probe ../work/fix10_agent51/probe_owner/codec_probe.exe \
  --live-dir ../work/fix10_agent51/live \
  --cases-dir ../work/fix10_agent51/cases \
  --out ../work/fix10_agent51/differential_owner.json --label owner-snapshot

# 5. Typed mutation check.  The second probe is analysis-only: copy the owner
# snapshot to owner_snapshot_nocap, set kCurrentBcsSaveDataVersion to
# INT32_MAX (2147483647) in bcs_save.hpp, and build with --save-root:
#   cp -r ../work/fix10_agent51/owner_snapshot ../work/fix10_agent51/owner_snapshot_nocap
#   sed -i 's/kCurrentBcsSaveDataVersion = 3;/kCurrentBcsSaveDataVersion = 2147483647;/' \
#     ../work/fix10_agent51/owner_snapshot_nocap/src/save/include/dg/save/bcs_save.hpp
#   bash tools/rev/fix10_agent51_build_probe.sh \
#     --save-root ../work/fix10_agent51/owner_snapshot_nocap \
#     --out ../work/fix10_agent51/probe_nocap
python tools/rev/fix10_agent51_typed_check.py \
  --cases-json ../work/fix10_agent51/differential_owner_cases.json \
  --owner-probe ../work/fix10_agent51/probe_owner/codec_probe.exe \
  --nocap-probe ../work/fix10_agent51/probe_nocap/codec_probe.exe \
  --out ../work/fix10_agent51/typed_mutations_nocap.json
```

Once the owner lifts the SDV cap in the real branch, build that branch with
`--save-root <fixed-branch-root>` and omit `--nocap-probe` in step 5.

## Key results (owner snapshot 2026-01-01, g++ 14.2.0 MinGW64)

* Differential fuzz: 1313 corpus files, 2746 pairs, 0 crashes/hangs;
  `agree_ok=1830`, `agree_err=816`, `status_mismatch=41`, `bytes_mismatch=59`,
  `code_diff=34`. The 59 bytes mismatches are 54 GVAS (`gvas_strict` and
  `gvas_tolerant`, 27 each) caused by non-ASCII TypeTree node-name re-encoding
  via `GvasFString::from_text`, plus 5 `ini_apply` cases caused by missing-key
  insertion-order differences (2 fixture inputs duplicated as `base_`/`ini_`
  copies each, 1 synthetic EOF-no-EOL case). No unmutated `.sav` or live
  capture mismatched.
* Typed mutation (owner probe, SDV cap 3): live GameData v19 is rejected in
  all 402 live-GameData pairs; raising the cap only for analysis changes 804
  status results and exposes 42 status mismatches vs the Python reference
  (C++ missing property-tag validation, missing `/Script/CoreUObject` leaf
  check, and stricter missing-NUL FString rejection).
* Live schema: fresh Python INI is 464 B / 1 section / 16 keys vs live
  original 2232 B / 4 sections / 72 key lines (58 in the BCS section, 51
  unique, 7 duplicate benchmark-step lines); live GameData is SDV 19 vs port
  default 0, SystemData SDV 1 / culture `en` vs default 0 / `""`.

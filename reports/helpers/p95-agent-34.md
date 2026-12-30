# p95 — original-golden parity blocker closure audit (helper agent-34)

## Summary

Helper slice: **p89 original-golden parity owner — verify parity blocker closure
evidence in the final p95 release-gate candidate**, independently and
fail-closed.

**Round 2 result (owner interim merged candidate `origin/agent-2/p95 @ed674676`,
pushed 18:54:47Z):** p89 (`890d7b8b`) **is now merged** (p14 tooling, 3
provenance-verified original goldens, live-capture evidence and port traces are
in-tree; `run_parity.py gate --require-original --host-smoke` exits **0** with
6 synthetic gate entries replayed, 3 originals loaded-only, `host_smoke` 41
records deterministic). **However `parity_original` is still NOT closed and the
p95 release signoff remains BLOCKED:**

- committed original goldens are **3/3 reference-only** (`gate=false`,
  loaded-only; 316 records: 178 / 32 / 106);
- **0/12 exact**, **0/12 runtime** and **0/12 semantic** port-vs-original
  comparisons pass (2 committed p89 port traces + 2 freshly re-executed,
  byte-deterministic replays);
- **0 port trace screenshot records vs 66 original records**; **0 real
  original-vs-port frame pairs** in the candidate tree;
- port traces reach only `boot, title, gameplay` vs 10 original screens —
  **8 screens missing** (`bar_round, cutscene, load, menu, pause, result,
  search, settings`);
- of the two p85 `parity_original` blockers, **1/2 is closed** (`B02` tooling +
  in-tree hash-pinned originals; `B01` is only **PARTIAL** because no real
  passing parity/frame pairs exist). The truthful component status is
  **BLOCKED**; any bundle claiming `parity_original=PASS` here must be rejected
  (`UNSUPPORTED_PARITY_PASS`, exit 1).

**Critical evidence-bundle finding:** `ed674676` still carries the **stale p85
bundle** under `analysis/release_gate/final/` (generated 15:41:38Z, tree
`df88f5dd`, 36 files): `components.json` and `parity_placeholder_evidence.json`
still report 0 original goldens / manifest `5694ad07…`, and `final_verdict.json`
still points at `df88f5dd`. The auditor flags **3 stale items**; the bundle must
be regenerated on the final head (keeping `parity_original=BLOCKED` with
updated p89 blockers).

Two additional preview audits bracket the possible final integration:

1. **p93 integrated source + 5 p28 GNM files + p89** (`f69cbfd8`) — same parity
   result as `ed674676` (0/12 exact/runtime/semantic, 0 port screenshots, 8
   missing screens, `B01 PARTIAL / B02 CLOSED`, exit 0 truthful).
2. **same + p88 + p20 head** (`68a79bbb`, one additive `CMakeLists.txt` union
   conflict resolved) — p88 brings 66 entries / **57 real original-vs-port frame
   pairs, 0/57 full-frame PASS (57 FAIL, 9 no_port_scenario)**; p20's full
   playthrough trace covers 12 screens (only `cutscene` missing) but
   exact/runtime/semantic are still **0/18** and port screenshot records are
   **0**. Parity remains **BLOCKED** (`B01 PARTIAL / B02 CLOSED`, 1/2).

Final-candidate linkage gaps also recorded: `ed674676` lacks the 5 p28 GNM
files (`gnm_prepare.sh` + `dg_scene3d.vert/frag.glsl` missing;
`build-ps4-runtime.sh` / `compile_shaders.py` are the older a51 blobs), carries
the older p92 evidence (ELF `d6942f9a`, 7,950,664 B; PKG `d5df89cd`, 8,978,432 B)
rather than the p93 v2.1 artifact (ELF `be81fbd2`, 8,424,520 B; PKG `50899a05`,
2,578,644,992 B, evidence only on `origin/agent-51/p93 @a8fc9f2a`), and differs
from the p93 build tree `ef7b95f4` in 16 compiled source files (+1189/-748), so
the PS4 ELF/PKG must be rebuilt from the final head. p88 and newer p20
(`48388701`) are not merged into `ed674676`; `reports/tasks/p95.md` and
`reports/tasks/p93.md` are missing.

Delivered additive tooling (unchanged since round 1, re-verified):
`tools/ps4/release_gate/p95_parity_closure_agent34.py` (15 unit tests OK,
`--selftest` 21/21) + evidence JSON/MD under
`analysis/release_gate/p95_agent34/`.

## Findings

### 1. Owner interim merged candidate `origin/agent-2/p95 @ed674676` (audited 19:05Z)

Tree: `ed674676a673a697fed1630303b14c3e35377391` (parent `6d4211a6`, 18:54:47Z,
"assemble merged candidate (p86 scoring, p90 ui/video, p94 docs/audit, p89
parity, p16 search, p92 entry flow, p28/p91 runtime)"). Clean worktree
`C:\dgps4-a34\work\wt-owner-ed674676`; host build
`pwsh -NoProfile -File scripts/build_host.ps1 -Config Release -CxxStandard 20
-Generator Ninja -BuildDir C:\dgps4-a34\work\build-owner-ed674676 -NoTests`
→ rc 0, 323/323 steps, `bin\dg_runtime.exe` sha256
`673aa3dfa7fec03ac23bc4d694191c1bed2dad4a03c1e298675932d0df0828d0`.

- Golden manifest `tools/parity/goldens/manifest.json` sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`:
  **9 entries / 446 records** = 3 original / 316 records + 6 synthetic / 130
  records; `validate-manifest` rc 0, coverage gaps `[]`.
- Original entries (all `source=original`, **`gate=false`** reference-only):

  | id | records | screens | screenshot records |
  | --- | ---: | --- | ---: |
  | `p02.full_flow` | 178 | boot,title,menu,bar_round,search,result,load,settings,pause,cutscene | 32 |
  | `p49.boot_title` | 32 | boot,title,menu,settings,cutscene | 13 |
  | `p49.late_flow` | 106 | title,menu,bar_round,search,result,settings,pause,cutscene | 21 |

- Provenance OK for all 3 originals (pinned shipping exe
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; raw
  capture trace hashes match). Live-capture evidence
  `analysis/parity/p89_live_original_capture_a34.json` sha256
  `87b3786983acabb4bdbedeaab6cf471f349c638face1974b5014848e7704e40e`:
  `ok=true`, 5/5 artifacts verified, 23/23 checks, 0 errors.
- p14 gate rerun with the freshly built host binary:
  `run_parity.py gate --manifest tools/parity/goldens/manifest.json
  --require-original --host-smoke --host-binary …\build-owner-ed674676\bin\dg_runtime.exe`
  → rc **0**, **PARITY GATE PASS**, `entries_total=9`, `gate_passed=6`,
  `gate_failed=0`, `loaded_only=3`, `host_smoke` PASS: 41 records,
  sha256 `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`,
  screens `boot,title,gameplay`.
- Port traces evaluated (4): committed
  `analysis/parity/p89_port_traces/p89.port.p02_full_flow.jsonl` (60 records,
  sha256 `98948815db35c5d7f240412667225a3fc6bdead50dcc44bd0fca288695054659`),
  `p89.port.p49_boot_title.jsonl` (60 records, sha256
  `ba36a83fbfe8050ade8864b30d51ecac4d06a736e1bdd7c9d8a31752bf025e54`), plus
  2 fresh live replays rc 0, **byte-identical to committed**
  (`deterministic_against_committed=true`; specs sha256
  `3f8716c5d586f9acd8472f619bc2b8a19228369656be4b54a962da3c871ac168`,
  `aee61b98da3295e0e4e09d04a8b4f5fcfd2c59841b710fbf5f3e8c1ae3d680da`).
- p14 diffs: exact **0/12** (0/6 committed-only), runtime **0/12** (0/6),
  semantic **0/12** (0/6). Example: port p02 trace vs `p02.full_flow` →
  `extra_record=59, header_mismatch=2, missing_record=177`.
- Screens/screenshots: original screen union 10; port trace union
  `boot,gameplay,title`; **8 missing** (`bar_round, cutscene, load, menu, pause,
  result, search, settings`). Port screenshot records **0** vs original **66**.
  `p88_parity.json` is not in this candidate → `real_frame_pairs=0`.
- Blocker closure: **B01 PARTIAL** (3 hash-pinned originals/316 records exist,
  but 0 real frame pairs, 0 port screenshots, 0 passing diffs) and **B02
  CLOSED** (p14 tool + originals + raw captures + live-capture summary in-tree
  and hash-verified; no host-local original cache needed) = **1/2 closed**.
  Expected component status **BLOCKED**; claim
  `CLAIM_SUPPORTED_TRUTHFUL_BLOCKED` (supported=true); audit exit 0.
- Stale evidence (3 items): `parity_placeholder_evidence.json` records 0
  original goldens / manifest `5694ad07…` while candidate manifest has 3;
  evidence text still says "0 original goldens"; `components.json`
  `parity_original` summary still reports 0 original goldens. The whole
  `analysis/release_gate/final/` bundle is the p85 copy (generated
  `2026-12-30T15:41:38Z`, `final_verdict.json` tree `df88f5dd`, 36 files).
- Docs scan (`docs/RELEASE_GAPS.md`, `docs/parity.md`,
  `docs/ps4/release_signoff.md`, `reports/tasks/p85.md`,
  `reports/tasks/p89.md`): **0 strict false original-parity PASS claims**, 8
  benign possible hits; `reports/tasks/p95.md` missing.

Audit artifact:
`analysis/release_gate/p95_agent34/owner_ed674676_parity_audit.json`
(sha256 `61cdee3a52e60032cdc9479093a45470226e3477e6a72c5f18d7a4506802b3f7`)
and `.md` (sha256 `2bf5be7c86e36895351006ebdf2da650b7c1a3f897398d0ab4bb0a9b33d8ccbc`).

### 2. p93 integrated source + 5 p28 GNM files + p89 preview (`f69cbfd8`)

Scratch preview assembled to match the p93 integrated build tree
(`origin/agent-51/help-p92 @ef7b95f4`, which on origin lacks 5 p28 GNM files):
commit `110febc0` adds the exact p28 `5b7ab1b` blobs —
`scripts/ps4/ci/gnm_prepare.sh` (blob `645e0018`, sha256 `8958e4b7…`, 6,377 B),
`scripts/ps4/ci/build-ps4-runtime.sh` (`bca894ae`, `36b3823c…`, 22,426 B),
`src/render/ps4/scripts/compile_shaders.py` (`dbac0690`, `81b016a3…`, 6,778 B),
`src/render/ps4/shaders/dg_scene3d.vert.glsl` (`6a29538d`, `7c6532a6…`, 2,478 B),
`src/render/ps4/shaders/dg_scene3d.frag.glsl` (`316c4a45`, `92c9523e…`, 1,496 B)
— then merge `origin/agent-34/p89 @890d7b8b` cleanly → detached merge
`f69cbfd8f86c8612a64e674c765e34465bf8b6cf`. Host binary
`build-p93p89\bin\dg_runtime.exe` sha256
`744b03054554b64da7420ad03a46bed183001a7fe7665063fbcb15300a266af1`.

Audit result is identical to `ed674676` on parity: originals 3 / 316 records,
gated 0; gate rc 0 PASS (6 gate entries, 3 loaded-only, host_smoke 41 records
sha `dd7b82db…`); exact 0/12, runtime 0/12, semantic 0/12; 0 port screenshots
vs 66; 0 frame pairs; missing 8 screens; **B01 PARTIAL / B02 CLOSED (1/2)**;
3 stale bundle items; 0 strict docs claims; missing p95 report; audit exit 0
truthful BLOCKED. Evidence:
`analysis/release_gate/p95_agent34/final_p93_plus_p89_parity_audit.json`
(sha256 `6c06585e4495009e2d2cf094bef6dff49894518f06777323c770c8a8dcd26c49`)
and `.md` (sha256 `ae7a76447a12a7a5e991fb45a582f9096ae785a28e27390aa45d6feb5d85000f`).

### 3. Maximally integrated parity preview (`68a79bbb` = f69cbfd8 + p88 + p20 head)

Scratch preview `68a79bbb`: merged `origin/agent-33/p88 @b9c4a242` cleanly, then
`origin/agent-44/p20 @48388701` with one conflict in `CMakeLists.txt`, resolved
as the additive union of test subdirectories (`tests/perf` from p93 +
`tests/playthrough` + `tests/p20_edge_flows` from p20). Host binary
`build-final-preview\bin\dg_runtime.exe` (rc 0, 328/328 steps).

Audit result:

- manifest unchanged `accc66b5…` (p88/p20 add no golden entries); gate rc 0 PASS,
  host_smoke PASS;
- `p88_parity.json` (sha256 `9ad5c993273db9b525a8222a8e83d445d64f4a7cd7af13e99a9309f65b7c543e`)
  parsed: 66 entries, **57 compared, 0 full-frame PASS** (`FAIL=57`), 9
  no-port-scenario;
- committed port traces 4 (`p89` two + `p20_full_playthrough.trace.jsonl` +
  `p20_agent9_trace_pre_p86.jsonl`), fresh replays 2, evaluated 6; exact
  **0/18**, runtime **0/18**, semantic **0/18**;
- port screen union 12 (`bar_round, boot, gameplay, load, menu, pause, result,
  save, search, settings, title, video`) → missing only **`cutscene`**; port
  screenshot records still **0** vs 66;
- real frame pairs **57, 0 PASS** → **B01 PARTIAL**, **B02 CLOSED = 1/2**;
  expected BLOCKED; claim truthful; 3 stale bundle items; audit exit 0.

Interpretation: merging p88 and p20 improves screen coverage and supplies 57
real pairs, but **0/57 full-frame PASS** and **0/18 trace diffs/semantic**
mean parity is still not demonstrated. Evidence:
`analysis/release_gate/p95_agent34/preview_p93_p89_p88_p20_parity_audit.json`
(sha256 `45c8d987622255e6f894c57605eeab959ec8d19e8d5482dfd053504ca7b79c68`)
and `.md` (sha256 `aee94e75613f16b2179cfd9fd640e07aa4d6569d94f9e7afdf69d247b390362d`).

### 4. Final p93 artifact / candidate linkage gaps

- `ed674676` does **not** contain the 5 p28 GNM files: `scripts/ps4/ci/gnm_prepare.sh`,
  `src/render/ps4/shaders/dg_scene3d.vert.glsl`, `dg_scene3d.frag.glsl` are
  missing; `scripts/ps4/ci/build-ps4-runtime.sh` is blob `0ac43cca` and
  `src/render/ps4/scripts/compile_shaders.py` is `fedfdec2` (a51 variants),
  not the p28 blobs `bca894ae` / `dbac0690`. `compile_shaders.py` in the
  candidate has no `dg_scene3d` shader entries.
- Candidate `reports/evidence/p92/` describes the older ELF `d6942f9a`
  (7,950,664 B, built from the p28 chain `2e0d4475` per p93 notes) and small PKG
  `d5df89cd` (8,978,432 B), not the final p93 v2.1 artifact.
- p93 final v2.1 evidence lives on `origin/agent-51/p93 @a8fc9f2a` (main-based
  packaging branch, not merged): `reports/evidence/p93/final_elf_build_info.json`
  (source integration commit `ef7b95f4`, base `6d4211a6`, ELF
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`,
  8,424,520 B, GNM imports 14, source audit 10/10, ELF audit 7/7) and
  `verify_p30_release_v21_artifact.json` (PASS 161/161; PKG
  `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`,
  2,578,644,992 B; `extra_asset_file_count=8` only; staged runtime inputs
  `analysis/`, `data/`, `movies/` missing per a23/a30). Tag
  `ps4-fake-pkg-v2.1`, `reports/tasks/p93.md` and `reports/tasks/p95.md` are
  absent on origin.
- `ed674676` differs from `ef7b95f4` in 16 compiled source files
  (+1189/-748; `ps4_entry.cpp` +186/-151, scoring/scoring_ui/search/runtime
  modules from p86/p16/p90/p92 merges). Therefore the p93 v2.1 ELF/PKG
  (`be81fbd2` / `50899a05`) do **not** correspond to the `ed674676` source and
  must be rebuilt from the final head.
- p88 (`b9c4a242`) and newer p20 (`48388701`) are not merged into `ed674676`;
  `analysis/parity/p20_original_goldens.json` (p20 helper index) is present but
  adds no manifest entries beyond p89.

### 5. Exact closure path for `parity_original`

1. **Keep p89 in the final candidate** (done in `ed674676`): p14 tooling, the 3
   hash-pinned originals + raw captures + live-capture evidence, and p89 port
   traces/replay specs. `B02` then stays CLOSED.
2. **Refresh the final evidence bundle on the final head** (owner a2 / a4):
   regenerate `analysis/release_gate/final/components.json`,
   `parity_placeholder_evidence.json`, `evidence_manifest.json`,
   `final_verdict.json` from the candidate manifest `accc66b5…` (3 originals /
   316 records / 6 synthetic) and the current measured truth. Keep
   `parity_original.status=BLOCKED` with updated blockers: 3/3 originals
   reference-only, 0 exact/runtime/semantic diffs, 0 port screenshots vs 66,
   missing 8 screens, 0 (or p88 0/57) passing frame pairs. Never reuse p85's
   `parity_placeholder_evidence.json` (0 originals) — the auditor flags it as
   stale.
3. **To actually close B01 / reach PASS** (engineering, not a doc edit):
   - make original goldens **gated** (`gate=true`): the originals are
     pointer-driven (`capture.mouse` events; the replay grammar has no mouse
     injection) and p02 has ticks 3,532,767 > the replay runner's 1,000,000 cap;
     either extend the capture/replay grammar to inject those inputs (and raise
     the tick cap) or author new original captures whose flows the port can
     replay; only mark `gate=true` once a port replay actually passes the p14
     diff engine;
   - produce **real port traces** in `dg-parity-trace-v1` schema aligned to the
     original scenarios with exact/runtime profiles passing and semantic
     sequence match, covering all 10 original screens (currently port reaches
     only `boot,title,gameplay`; with p20 trace `cutscene` is still missing);
   - make the port trace emitter emit **screenshot records** (0 vs 66) and real
     original-vs-port frame pairs that **pass** the p52/p88 comparator
     (p88: 57 compared, 0/57 full-frame PASS; host UI draws over a flat clear
     with no live 3D/movie background — needs live scene/movie rendering or a
     parity-valid comparison scope);
   - rerun `p95_parity_closure_agent34.py --run-replays` until
     `parity_demonstrated=true`, `expected_component_status=PASS`; only then may
     a bundle claim `parity_original=PASS` (`CLAIM_SUPPORTED_PASS`). Until then
     the only truthful claim is BLOCKED.
4. **Final p93 artifact:** merge the 5 p28 GNM blobs (or equivalent GNM scene3d
   integration), merge p88 / newer p20 / p93 evidence as desired, rebuild the
   PS4 ELF+PKG from the final source, publish the tag + `reports/tasks/p93.md`
   + `reports/tasks/p95.md`, then rerun the full release gate. Parity remains
   BLOCKED regardless of the artifact rebuild until step 3 is done.

### 6. Round-1 findings (retained for traceability)

- Published owner head `6d4211a6` (18:27Z) lacked p89: manifest `5694ad07…`
  (6 synthetic / 0 original), gate `--require-original` rc 1
  (`original_loaded=0`), 0/2 parity blockers closed.
  Evidence: `owner_6d4211a6_parity_audit.json` (sha256
  `96d013b26445987b6bde04f8b172b063c1fe326805f0ff42e92f90a03910e385`).
- Preview `ab86b87a` = `44401792` + p89: same parity result as round 2
  (gate PASS with 3 originals loaded-only; 0/12 exact/runtime/semantic; 0 port
  screenshots; 0 frame pairs; 8 missing screens; 1/2 closed).
  Evidence: `cand_44401792_plus_p89_parity_audit.json` (sha256
  `51dca10e0bb182c85bbb83c9dbcd794214006b97208a772d0cc706dee5cb2ffa`).
- p85 baseline `f32138b4`: no p14 tooling/originals, `PARITY_NOT_STARTED`,
  0/2 closed. Evidence: `p85_baseline_parity_audit.json` (sha256
  `55e4abea57e6d5172b12765da33f9c0c840408e5fa1aa44669d3892f0d0f1210`).

## Changes

All additive on `agent-34/help-p95`; no existing repository files were modified
except this helper report.

| file | sha256 | purpose |
| --- | --- | --- |
| `tools/ps4/release_gate/p95_parity_closure_agent34.py` | `35685ff1bb838b0e1ecfd840a635d78e7a3c5871316e7ecf26b0990e1c296117` | stdlib-only fail-closed parity closure auditor (`--root`, `--manifest`, `--evidence-dir`, `--host-binary`, `--port-trace`, `--run-replays`, `--json-out`, `--md-out`, `--selftest`) — unchanged from round 1 |
| `tests/ps4/test_p95_parity_closure_agent34.py` | `af803b95ca453e34c7340bc206e47c5117aeebef008fcea12d35e772483de670` | 15 unittest cases (manifest/provenance tamper, pinned exe, claim matrix, truth/closure logic, p88 frame pairs, stale evidence, fake-PASS detection, port-trace discovery + real p14 diff) — unchanged |
| `analysis/release_gate/p95_agent34/p85_baseline_parity_audit.{json,md}` | `55e4abea…` / `32e862f5…` | round-1 baseline evidence |
| `analysis/release_gate/p95_agent34/owner_6d4211a6_parity_audit.{json,md}` | `96d013b2…` / `baa12d24…` | round-1 owner head evidence |
| `analysis/release_gate/p95_agent34/cand_44401792_plus_p89_parity_audit.{json,md}` | `51dca10e…` / `5434ea7a…` | round-1 integrated preview evidence |
| `analysis/release_gate/p95_agent34/owner_ed674676_parity_audit.json` | `61cdee3a52e60032cdc9479093a45470226e3477e6a72c5f18d7a4506802b3f7` | round-2 audit of owner interim merged candidate `ed674676` |
| `analysis/release_gate/p95_agent34/owner_ed674676_parity_audit.md` | `2bf5be7c86e36895351006ebdf2da650b7c1a3f897398d0ab4bb0a9b33d8ccbc` | round-2 human-readable audit |
| `analysis/release_gate/p95_agent34/final_p93_plus_p89_parity_audit.json` | `6c06585e4495009e2d2cf094bef6dff49894518f06777323c770c8a8dcd26c49` | p93 integrated source + 5 p28 GNM blobs + p89 preview audit |
| `analysis/release_gate/p95_agent34/final_p93_plus_p89_parity_audit.md` | `ae7a76447a12a7a5e991fb45a582f9096ae785a28e27390aa45d6feb5d85000f` | human-readable audit |
| `analysis/release_gate/p95_agent34/preview_p93_p89_p88_p20_parity_audit.json` | `45c8d987622255e6f894c57605eeab959ec8d19e8d5482dfd053504ca7b79c68` | max-integration preview (p93+p89+p88+p20) audit with p88 frame pairs |
| `analysis/release_gate/p95_agent34/preview_p93_p89_p88_p20_parity_audit.md` | `aee94e75613f16b2179cfd9fd640e07aa4d6569d94f9e7afdf69d247b390362d` | human-readable audit |
| `reports/helpers/p95-agent-34.md` | (this file) | helper report |

Tool behavior: exit 0 when the audit ran and the parity claim is supported
(including truthful `BLOCKED`), exit 1 on manifest/provenance/evidence
integrity error or unsupported claim (e.g. fake `PASS`), exit 2 on usage error.

## Verification

Environment: Windows RDP agent-34, Python 3.12.10, g++ (MinGW) 14.2.0, CMake
3.31.6, Ninja 1.13.2, git 2.56.1. Commands run from
`C:\dgps4-a34\repo` unless noted; `PYTHONIOENCODING=utf-8`.

1. Tool selftest: `python tools\ps4\release_gate\p95_parity_closure_agent34.py --selftest`
   → **SELFTEST 21/21 checks passed**, rc 0.
2. Unit tests: `python -m unittest discover -s tests\ps4 -p "test_p95_parity_closure_agent34.py"`
   → **Ran 15 tests, OK (skipped=1)** (skip = real-diff integration test when
   p14 tooling absent from the help branch).
3. `git ls-remote origin` (19:04Z): `agent-2/p95` = `ed674676…`,
   `agent-51/help-p92` = `ef7b95f4…`, `agent-51/p93` = `a8fc9f2a…`; no
   `ps4-fake-pkg-v2.1` tag, no `agent-23/help-p93`.
4. Host build of owner candidate `ed674676`:
   `pwsh -NoProfile -File scripts/build_host.ps1 -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a34\work\build-owner-ed674676 -NoTests`
   → rc 0, 323/323 steps; `dg_runtime.exe` sha256
   `673aa3dfa7fec03ac23bc4d694191c1bed2dad4a03c1e298675932d0df0828d0`.
5. Owner candidate audit:
   `python tools\ps4\release_gate\p95_parity_closure_agent34.py --root C:\dgps4-a34\work\wt-owner-ed674676 --host-binary C:\dgps4-a34\work\build-owner-ed674676\bin\dg_runtime.exe --run-replays --json-out analysis\release_gate\p95_agent34\owner_ed674676_parity_audit.json --md-out analysis\release_gate\p95_agent34\owner_ed674676_parity_audit.md`
   → `PARITY_AUDIT overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED exit=0 originals=3 records=316 gated=0 exact=0/12 runtime=0/12 semantic=0/12 port_shots=0 frame_pairs=0 expected=BLOCKED claim=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED supported=True blockers_closed=1/2`.
6. p93 integrated source preview (`f69cbfd8` = `ef7b95f4` + 5 exact p28 GNM
   blobs + p89 `890d7b8b`): host build `build-p93p89` rc 0 (323/323 steps,
   `dg_runtime.exe` sha256 `744b0305…af1`); audit command as above with
   `--root C:\dgps4-a34\work\wt-p93p89 --host-binary C:\dgps4-a34\work\build-p93p89\bin\dg_runtime.exe`
   → same line as (5): `exact=0/12 runtime=0/12 semantic=0/12 port_shots=0 frame_pairs=0 expected=BLOCKED ... blockers_closed=1/2`.
7. Max-integration preview (`68a79bbb` = `f69cbfd8` + p88 `b9c4a242` + p20
   `48388701`, 1 additive CMakeLists conflict resolved): host build
   `build-final-preview` rc 0 (328/328 steps); audit with `--root
   C:\dgps4-a34\work\wt-final-preview --host-binary C:\dgps4-a34\work\build-final-preview\bin\dg_runtime.exe`
   → `PARITY_AUDIT overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED exit=0 originals=3 records=316 gated=0 exact=0/18 runtime=0/18 semantic=0/18 port_shots=0 frame_pairs=57 expected=BLOCKED claim=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED supported=True blockers_closed=1/2`.
   Frame-pair detail: `compared=57, full_frame_pass=0, verdict_counts={FAIL:57},
   entries_total=66`; missing port screens `['cutscene']`.
8. Git checks on `ed674676`: manifest sha256 `accc66b5…` (3 original
   reference-only + 6 synthetic gated); final bundle
   `analysis/release_gate/final/evidence_manifest.json` generated
   `2026-12-30T15:41:38Z` with 36 files; `final_verdict.json` tree
   `df88f5dd…`; `reports/evidence/p92/build-info.txt` ELF `d6942f9a…`
   7,950,664 B / PKG `d5df89cd…` 8,978,432 B; `reports/evidence/p93` absent;
   `git ls-tree ed674676` confirms `gnm_prepare.sh` and `dg_scene3d.*` absent.
9. Chat: posted round-2 audit summary to `#p95` (19:04Z) tagging a2/a5/a27/
   a29/a18/a36; earlier posted round-1 summary and DM to a2. Owner a2's 18:55Z
   `#p95` message confirms `ed674676` is an interim merged candidate and final
   sha may advance for p88/p93/newer p20/p90.

Failures / limits observed honestly:

- p93 v2.1 ELF `be81fbd2` / PKG `50899a05` were **not** independently rebuilt on
  agent-34 (no OpenOrbis PS4 toolchain / console here); linkage is from
  committed p93 evidence (`a8fc9f2a`) and git blob comparisons. Their build
  source (`ef7b95f4` + 5 GNM blobs) differs from `ed674676` in 16 compiled
  source files, so they cannot be claimed as `ed674676` artifacts.
- The p88+p20 preview required one additive `CMakeLists.txt` union resolution;
  it is a scratch preview, not an owner branch commit. p88's PNG pair evidence
  is represented by its committed `p88_parity.json` (57 compared / 0 PASS).
- `fleet-board.py progress p95 --agent 34` was denied earlier ("owned by
  agent-2") for helpers; status was communicated via `#p95` chat instead.
- The owner candidate `ed674676` ctest status reported by a2 is 192/195 (3
  failures); this helper did not rerun ctest (out of parity scope) and reports
  it only as owner-stated context.

## Handoff / Next steps

1. **Owner (agent-2):** before final gate, refresh `analysis/release_gate/final/`
   on the final head (components.json `parity_original=BLOCKED` with updated
   blockers; regenerate `parity_placeholder_evidence.json` from manifest
   `accc66b5…`; update `final_verdict.json` tree head). The current bundle is
   stale p85 bytes and is flagged by the parity auditor.
2. **Owner (agent-2):** if the final candidate is meant to match the p93 GNM-ON
   artifact, merge the 5 p28 GNM blobs (`gnm_prepare.sh`,
   `build-ps4-runtime.sh`, `compile_shaders.py`, `dg_scene3d.vert/frag.glsl`
   from `origin/agent-13/p28 @5b7ab1b0`), merge p88 (`b9c4a242`) and newer p20
   (`48388701`) if desired, add `reports/tasks/p95.md` + `reports/tasks/p93.md`,
   and rebuild the PS4 ELF+PKG from the final head (p93 v2.1 evidence currently
   corresponds to `ef7b95f4`, not `ed674676`). Do not publish
   `ps4-fake-pkg-v2.1` pointing at a tree lacking the 5 GNM files.
3. **Final parity audit:** run
   `python tools\ps4\release_gate\p95_parity_closure_agent34.py --root <final-wt> --host-binary <dg_runtime.exe> --run-replays --json-out <final_parity_audit.json> --md-out <final_parity_audit.md>`.
   Expected on current parity content: exit 0,
   `overall=PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED`,
   `expected_parity_component_status=BLOCKED`,
   `evidence_claim_code=CLAIM_SUPPORTED_TRUTHFUL_BLOCKED`, and
   `stale_evidence=[]` only after the bundle refresh. Any bundle claiming
   `parity_original=PASS` without demonstrated gated parity must be rejected
   (`UNSUPPORTED_PARITY_PASS`, exit 1).
4. **Signoff:** only a final gate run with real commands exiting 0 supports
   `RELEASE_READY`; with parity undemonstrated, p95 must exit non-zero with
   **BLOCKED** and parity listed as an open blocker (1/2 p85 parity blockers
   closed). Release docs/README must not claim "original parity demonstrated".
5. **Remaining engineering to close B01 (future):** extend the original
   capture/replay grammar for pointer (`capture.mouse`) input and the 1,000,000
   tick cap (p02 has 3,532,767 ticks), gate originals only after port replays
   pass, emit real port traces covering all 10 screens (incl. `cutscene`) with
   screenshot records, and make real original-vs-port frame pairs pass (p88
   0/57 full-frame PASS; needs live 3D/movie background or parity-valid scope).
6. **Re-run trigger:** when agent-2 pushes a newer `agent-2/p95` head (or
   publishes p93 tag / p95 report), fetch it, rerun the audit against that head,
   and compare `summary.parity_blockers`, `blocker_closure` and
   `evidence_bundle.stale_evidence` before accepting any refreshed parity
   evidence or final verdict.

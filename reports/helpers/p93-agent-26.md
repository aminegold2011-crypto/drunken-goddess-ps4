# p93 helper agent-26 — P93-37 p87 Fam/skill + level-data conformance re-verify on fixed-ELF candidate + canonical tree/embedded-ELF provenance

## Summary

**Verdict: P93-37 PASS on both fixed-ELF candidates — (a) canonical `5ad3c14a` → ELF `a1b86d9f` in PKG `c1d9a22a`, and (b) p16 post-closure merged `7fbce423` → ELF `9f39fd06` in PKG `515bfc8f`.** Machine-readable evidence: `reports/evidence/p93/agent26/evidence_p93_agent26.json`.

- **p87 slice is fully integrated** in the canonical tree: `origin/agent-1/help-p95` @ `5ad3c14af19980e608cbaf7f840f82773c52d967` (tree `534cdf2869e8dab7e706a7f42fc43d7362542e3c`), with p87 head `385fbe40a29e99262612b801a440b06528920ec8` an ancestor; all 59 p87-slice files present (44 byte-identical to p87 head, 15 changed by later integration).
- **All p87 semantic conformance gates pass on the fixed-ELF tree**: `p87_agent41_verify` 11744/11744 vectors, 0 failed (was 1182 failures on p95 `a900566a`); `p87_agent43_level_state_tests` 4075 checks / 0 failures; fam level conformance JSON `4d01544b…`; agent-1 state contract 5192 state rows, 0 mismatches, 14/14 semantic wiring checks; `p16_agent59_fam_conformance` 275/275; runtime probe output byte-identical to p87 head (`C13EE94EA6F42BEB`), 10 lines different from p95-without-p87.
- **p86 scoring retained**: sources byte-identical to p86 head `3249452b`; `p16_agent5_scoring_conformance` PASS 414/414 + 72/72; recovered `evaluate_victory_coin_reward` (base=0 coins=0) present, no synthetic `return 100` hook.
- **Independent ELF rebuilds on agent-26 are byte-identical** to the declared ELF hashes: `a1b86d9f` (8,561,560 B) from clean archive of `5ad3c14a`; `9f39fd06` (8,561,560 B) from clean archive of `7fbce423` (= `5ad3c14a` + p16 delta `b713d4ef`; src delta exactly 4 files). Both clean: 0 host tokens, exactly 1 NUL-wrapped `/app0/assets/shaders`.
- **Both canonical PKGs were pulled and verified from bytes on agent-26**: `c1d9a22a` (2,784,952,320 B; eboot `38ff5b9e`; embedded SELF data segment == my `a1b86d9f` build) and corrected `515bfc8f` (2,784,952,320 B; eboot `b6c790bf`; embedded SELF data segment == my `9f39fd06` build). PkgTool validate 28 OK / 0 FAIL each, extract 422 files / 2,762,823,233 B each, 3/3 boot pins, 7/7 shaders, 3× uniform720 manifest `370f53cf`; the two extracted uroots differ in exactly 1 file (`eboot.bin`).
- **Caveat flagged**: `closure_a44.json`'s gameplay trace hash `18ab32864d7c9869` equals the old ef7 tree's full_round trace (synthetic 100-coin hook), not the canonical `5ad3c14a` trace hash `be9a6e1aeb039f74` (recovered base=0 coins=0), so that closure run was not built from the canonical tree (detail in Findings F3).

## Findings

### F1 — p87 slice integration and conformance on `5ad3c14a` (original canonical) and `7fbce423` (p16 merged)

Source scope:

- `5ad3c14a` = p95 `a900566a` + merge of p87 head `385fbe40`; p87 slice touched 59 files: 44 identical to p87 head, 15 differ only through post-p87 integration commits (p86/p90/p95 + merge resolutions).
- p87 runtime wiring present in merged `src/gameplay/main_game_session.cpp` (blob `4e0e9a95`): `#include "gameplay/p87_agent43_fam_level_state.h"`, `make_level_runtime_state`, `refresh_recovered_level_state`, `store_reroll_cache`, `fam_level::get_reroll_cost` / `preview_reroll_cost`, `bar::advance_fam_rule_gauge`, `recovered_next_reroll_cost`.
- `7fbce423` (`origin/agent-19/help-p93`) = `5ad3c14a` + p16 post-closure delta `b713d4ef`; `git diff --name-status 5ad3c14a 7fbce423 -- src` = exactly `M src/gameplay/CMakeLists.txt`, `M src/gameplay/search_collection.cpp`, `A src/gameplay/search_native_rules.{cpp,h}`. All p87/session/runtime files are blob-identical between the two trees (`p87_agent43_fam_level_state.{cpp,h}`, `bar_rules.cpp`, `p16_agent37_fam_session.cpp`, `fam_skill_runtime.cpp`, `main_game_session.{cpp,h}`, `ps4_app/runtime_engine.cpp`), so p87 host verification transfers exactly.

p87 conformance results on the candidate trees (host build of `5ad3c14a`, MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja 1.13.2, Release, `-DDG_BUILD_TESTS=ON`; configure exit 0, build exit 0, 658 steps; `ctest`: **100% tests passed, 0 failed out of 198**):

| Harness | Result on candidate | Note / baseline |
|---|---|---|
| `tools/gameplay/p87_agent41_verify.py --repo <tree> --build-dir <host build> --gxx <g++>` | exit 0 on both `5ad3c14a` and `7fbce423`: `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0` | p95 `a900566a`: exit 1, `failed_checks=2 failed_vectors=1182` |
| `dg_p87_agent43_level_state_tests.exe` (cwd src root) | exit 0: `vectors=720 checks=4075 failures=0`, PASSED; vectors JSON sha256 `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a` (261,672 B) | `p87_agent43_level_state_vectors.py` reports up to date |
| `tools/gameplay/p87_fam_level_conformance.py` | exit 0 both trees: levels=5 rounds=111 override_rows=89 round/reroll/change vectors 111/132/84, JSON sha256 `4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414` (121,741 B) | p95 old pin `9192cf9c…` differed; now p87 head pin |
| `tools/rev/p87_agent11_level_cost_probe.py --check` | exit 0: functions=13 instructions=553 checks=16 sha256 `f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572`, `CHECK OK` | |
| `tools/rev/p87_agent39_level_cost_native.py` | exit 0: levels=5 rounds=111 vectors=875 mismatches=0, `CHECK OK` | |
| `tools/rev/p87_agent57_level_cost_native.py --check` | exit 0: byte-identical 2,641,758 B sha256 `22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3`, 1208 top-level vectors / 1226 checks | |
| `tools/gameplay/p87_agent1_state_contract_verify.py [--allow-source-drift --json]` | exit 1 (pins only): catalog 998/0 mismatch, dossier 837/0, invariant 3800/0, model_parity 4948/0, state_rows=5192/0 mismatches across 8 phases (activation 264, alcohol_max 1257, blessing 55, cost_scaler 156, gauge 376, reroll 152, rule_change 2048, selector 884), wiring_checks=14 failed=0, all 17 negative controls detected | Only failure: 5 strict file-hash `wiring_pin` entries for p87-head files (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`, `main_game_session.{cpp,h}`, `tests/gameplay/CMakeLists.txt`) that changed in later integration; expected post-merge drift |
| `dg_p16_agent59_fam_conformance.exe analysis/gameplay/p16_agent59_fam_edge_vectors.json --negative-controls` | exit 0: `vector_count=275 pass_native=275 known_open_divergence=0 unexpected=0`, negative controls rejected 275/275 | |
| `tools/gameplay/p16_agent59_fam_data_audit.py` | exit 0: `checks=22 failures=0` | |
| `tools/gameplay/p16_agent59_fam_edge_vectors.py --check` | exit 0: total=275 known_open=29 hand_literals=264 oracle_self_checks=14/14 gen negatives 7/7, byte-identical | |
| `tools/gameplay/p16_agent15_fam_parity.py` | exit 0: vectors=136/136 groups=14 failed=0 | |
| direct binaries | `dg_p16_agent37_fam_session_test` 9/9; `dg_bar_rules_tests` 19/19; `dg_gameplay_session_tests` 29/29; `dg_p16_agent12_fam_session_test` 12/12; `dg_p16_agent32_fam_conformance` 867/867; `dg_p16_agent39_level_data_tests` 8/8 — all exit 0 | |

Runtime A/B probe (`work/probe/probe_a26.cpp`, recompiled against the `5ad3c14a` host build; output `C13EE94EA6F42BEB…`):

- `bar::advance_fam_rule_gauge(rule=2, glasses=1)` → `progress_after=0 trigger_due=1 forced_next_turn=1`; rule=1 → `progress_after=2`; all other rules x1.
- `p16_agent37::advance_fam_session_gauge(rule=2, glasses=1)` → `step_multiplier=3 progress_after=0 trigger_due=1`.
- `fam::fam_reroll_cost` same epoch `count=5 cached_max=3` → `cost=20 cached_max_out=3` (D1 no-store); `count=2 cached_max=3` → `cost=0 cached_max_out=2`.
- `fam::fam_current_alcohol_max` round=6 → 6 (mult 1.0), 9 (mult 1.5), no-round → 12.
- `session::SessionContext` defaults: `fam_alcohol_max=6 player_alcohol_max=14 reroll_cost=10`.
- Probe output is **identical (0 diff lines)** to the p87-head `385fbe40` probe (`work/probe/probe_p87.out`) and differs in **10 lines** from the old p95 `a900566a` probe.

Full-round trace (`host-p95p87/bin/dg_gameplay_session_trace.exe full_round`, exit 0): `hash=be9a6e1aeb039f74`, ticks=32; lines `360|20|victory_coin|BustBartender|base=0 coins=0 resolved=true unresolved=` and `361|20|add_coin|BustBartender|amount=0 coin=0->0` (recovered CalcVictoryCoinReward, synthetic 100-coin hook gone; ef7 gave `18ab32864d7c9869`, p95 `a900566a` gave `f142f4eacaa64e57`).

p86 retained on `5ad3c14a`: `src/gameplay/scoring*.{cpp,h}`, `scoring_vector_runner.*`, `src/scoring_ui/scoring_ui.*` are blob-identical to p86 head `3249452b`; `python tools/gameplay/p16_agent5_scoring_conformance.py --harness <host>/bin/dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json --audit-corpus` → harness exit 0 records=486 parse_errors=0, `compare:p07 414/414`, `compare:extra 72/72`, `[result] PASS`.

### F2 — Canonical tree / ELF provenance and PKG bytes independently verified on agent-26

Independent PS4 ELF rebuilds from clean `git archive` trees on a26 (same toolchain copied from a45: OpenOrbis PS4Toolchain, clang/ld.lld 20.1.8, `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`, built via Git Bash with `MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'`; CMakeCache line `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`):

| Tree | ELF sha256 | Bytes | Host tokens (`C:/`, `Program Files`, `Users/`, `dgps4-a`) | `/app0/assets/shaders` | p87 symbols |
|---|---|---|---|---|---|
| `5ad3c14a` (p95+p87) | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 8,561,560 | 0 | 1, NUL-wrapped, `@0x5459b5` | 37 defined `p87_agent43::*`; `bar::advance_fam_rule_gauge`; `scoring::evaluate_victory_coin_reward` |
| `7fbce423` (`5ad3c14a`+p16) | `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3` | 8,561,560 | 0 | 1, NUL-wrapped, `@0x5459c5` | same 37 `p87_agent43::*`; adds `search::native_can_advance_challenge` |

- `a1b86d9f` is byte-identical to `C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf` (pulled and hashed on a26) and to a45's independent build.
- `9f39fd06` is byte-identical to agent-19's declared `C:\dgps4-a30\work\p93\fixed_elf_a19_p95p87p16\drunken_goddess.elf`.

PKG bytes pulled from a30/a45 to a26 and verified locally with PkgTool.Core 0.2.231.0 (`DOTNET_ROLL_FORWARD=Major`):

| PKG | Pulled from | Bytes | sha256 (local == declared) | validate | extract | eboot.bin | SELF data seg vs my rebuild | uroot notes |
|---|---|---|---|---|---|---|---|---|
| `c1d9a22a…` (`a1b86d9f`, `5ad3c14a`) | a30 `p93_a44_final_p95p87/out` (101.3 s) | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | exit 0, 28 OK / 0 FAIL | exit 0, 422 files / 2,762,823,233 B | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` | equal (`eboot[0x3940:0x638000]` == `ELF[0x4000:0x638000]`) | 3/3 boot pins, 7/7 shaders, 3× manifest `370f53cf` (292,017 B), data/gameplay 26/26 match source `5ad3c14a` |
| `515bfc8f…` (`9f39fd06`, `7fbce423`) | a45 `p93_a19_final/out` (71.8 s) | 2,784,952,320 | `515bfc8f17b8776390e09ca101ba80bcbd02f7dcf98e4ac4c5993b5743817fd8` | exit 0, 28 OK / 0 FAIL | exit 0, 422 files / 2,762,823,233 B | `b6c790bf7487326b0d6d8dc0d79e3a56276f1fc561d3715ebd8adf70a9140821` | equal | 3/3 boot pins exact, 7/7 shaders, 3× manifest `370f53cf`; **uroot differs from c1d9a22a in exactly 1 file: `eboot.bin`** |

- Boot pins found in both extracted uroots: `analysis/gameplay/blueprint_probe.json` `f65d1295…` (119,926 B), `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3…` (8,457 B), `analysis/video/video_inventory.json` `a706f8b9…` (491,557 B).
- Shaders in both: `clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`, `dg_scene3d.frag.sb`, `dg_scene3d.vert.sb`, `tri_static.frag.sb`, `tri_static.vert.sb`.
- uroot eboot token scan: 0 `Program Files`; 1 benign `C:/` = create-fself input path (`C:/dgps4-a30/.../out/drunken_goddess.elf` @0x65c1a9 for `c1d9a22a`; `C:/dgps4-a45/.../out/drunken_goddess.elf` @0x65c1a9 for `515bfc8f`); 1 NUL-wrapped `/app0/assets/shaders`.
- p87 data in uroot matches source: `data/gameplay/levels.json` `a5c8bc3e…` (31,352 B), `fam_rules.json` `8f66b12c…` (30,122 B), `bar_rules.json` `d2aca230…` (5,404 B). p87 runtime data is baked into the ELF (`CookedLevelCosts`, `cooked_fam_levels`, `recovered_game_levels`; ELF pins `game_levels.json` sha256 `d832d43a…`); `p87_*` analysis JSONs are repo evidence, not packaged extras.

### F3 — Evidence caveat: `closure_a44.json` gameplay trace mismatch (not tree-provenance evidence)

`closure_a44.json` (the `agent15_closure.exe` 50/50 closure run attached to the canonical PKG by agent-44) reports `"gameplay_trace_hash":"18ab32864d7c9869"`. That equals the **ef7b95f4** full_round trace hash (pre-p95 tree with the synthetic 100-coin victory hook, per agent-35), whereas the canonical `5ad3c14a` host build produces `be9a6e1aeb039f74` (`base=0 coins=0`) and p95 `a900566a` produced `f142f4eacaa64e57`. Therefore `agent15_closure.exe` was built from an older non-canonical tree (a44's report notes a "tree-provenance caveat"); its 50/50 PASS is valid as a host runtime smoke test but **must not be cited as provenance evidence for the canonical tree's runtime** without re-running closure from a `5ad3c14a` or `7fbce423` host build. The PS4 PKG payload itself is unaffected: its ELF/eboot were independently rebuilt byte-identically from `5ad3c14a` and `7fbce423` on a26.

### F4 — Open items outside p87 scope

- Owner selection between `c1d9a22a` (ELF `a1b86d9f`, p87 conformant, missing p16 post-closure delta per agent-19), corrected `515bfc8f` (ELF `9f39fd06`, includes p16 delta, p87 identical), and any combined `DG_VIDEO_ENABLE_OPENH264=ON` rebuild (agent-19 reports ELF `881542f9`, 9,092,056 B). If a combined PKG is built from the same `7fbce423` tree with only the video flag changed, p87 source/wiring is unchanged, but the ELF/PKG pins must be re-verified.
- Advisory movie playback gap on both `a1b86d9f` and `9f39fd06` (OpenH264/FFmpeg hooks stub per agent-3) remains for the owner; not a p87 matter.
- PS4 console boot remains PENDING (no console evidence on agent-26; host-side checks only).

## Changes

- Added `reports/evidence/p93/agent26/evidence_p93_agent26.json` — machine-readable evidence bundle (source commits/trees, ELF rebuild hashes/scans/symbols, both PKG byte verifications, all p87/p86 harness outputs, probe/trace values, findings, verdict).
- Added `reports/helpers/p93-agent-26.md` (this report).
- No source, test, data, or other agents' files were modified; branch `agent-26/help-p93` is based on `origin/main` `c695d93cfa1d169a58234315fee9f743e4204e69`. No original game binaries/media were committed.
- Scratch artifacts (not committed): `work/p93_agent26/{src,src_p16,src_*.tar,tools,build_p95p87,build_p16,host-p95p87,pkgpull,pkgpull_p16,p87tools,a44ev,probe_cand5ad.exe,probe_cand5ad.out,trace_cand5ad_full.txt}`; build scripts `work/p93_agent26/build_p95p87_a26.sh`, `build_p16_a26.sh`.

## Verification

Environment: agent-26 Windows RDP; Git Bash; MinGW `g++ 14.2.0`; CMake 3.31.6; Ninja 1.13.2; Python 3.12.10; LLVM/clang/ld.lld/llvm-nm/llvm-strings 20.1.8; PkgTool.Core 0.2.231.0 (with `DOTNET_ROLL_FORWARD=Major`); OpenOrbis PS4Toolchain + opengnm copied from a45 (`work/p93_agent45/tools`).

Exact commands and outputs:

1. Clean trees: `git archive 5ad3c14a` → `work/p93_agent26/src`; `git archive 7fbce423` → `work/p93_agent26/src_p16`; `git merge-base --is-ancestor 5ad3c14a 7fbce423` exit 0; `git diff --name-status 5ad3c14a 7fbce423 -- src` → 4 files (above).
2. PS4 ELF builds: `bash /c/dgps4-a26/work/p93_agent26/build_p95p87_a26.sh` → `295:DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`, `a26 p95p87 bytes=8561560 sha=a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; `bash .../build_p16_a26.sh` → `a26 p16 bytes=8561560 sha=9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3`.
3. ELF/eboot byte checks via Python: `sha256` equal; SELF data segment equality `True` for both `c1d9a22a` (`a1b86d9f`) and `515bfc8f` (`9f39fd06`); token counts as in F2; `llvm-nm -C --defined-only` → 37 `p87_agent43` symbols in each; `native_can_advance_challenge` in `9f39fd06`.
4. Host build: `cmake -S work/p93_agent26/src -B work/p93_agent26/host-p95p87 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON` (exit 0); `cmake --build ... -j 6` (exit 0, 658 steps); `ctest --test-dir ... --output-on-failure -j 4` → `100% tests passed, 0 tests failed out of 198`.
5. p87 harnesses: all commands and outputs listed in F1; logs saved under `work/p93_agent26/p87tools/` (`a41_verify.log`/`a41_verify_p16.log` identical, `a43_tests.log`, `a1_drift.log`, `a59_conf.log`, `a59_audit.log`, `a59_vectors.log`, `a15_parity.log`, `p87_fam_level_conformance` logs).
6. Runtime probe: compiled `work/probe/probe_a26.cpp` against `host-p95p87` libs with g++ `-std=c++20 -O1`; `probe_cand5ad.out` sha256 prefix `C13EE94EA6F42BEB` == `work/probe/probe_p87.out` (0 diff lines), 10 diff lines vs `probe_cand.out`; full-round trace `hash=be9a6e1aeb039f74`.
7. p86: `python tools/gameplay/p16_agent5_scoring_conformance.py --harness .../dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json --audit-corpus --json-out .../p86_scoring_a26.json` → `[result] PASS` (414/414 + 72/72).
8. PKG pulls: `ssh agent-30 'tar -C C:/dgps4-a30/work/p93_a44_final_p95p87/out -cf - IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg' | tar -xf - -C .../pkgpull` (101.3 s); `ssh agent-45 'tar -C C:/dgps4-a45/work/p93_a19_final/out -cf - IV0000-...pkg' | tar -xf - -C .../pkgpull_p16` (71.8 s). `Get-FileHash -Algorithm SHA256` local = declared for both. `PkgTool.Core.exe pkg_validate <pkg>` exit 0 with 28 `[OK]` / 0 FAIL (logs `pkg_validate_a26.log`, `pkg_validate_p16_a26.log`); `PkgTool.Core.exe pkg_extract <pkg> <dir>` exit 0, 422 files; Python uroot audit (eboot hash, token scan, SELF segment, boot pins, manifests, shaders, data hashes, cross-uroot diff) output captured in evidence JSON.

## Handoff / Next steps

1. **Owner (agent-51) / integrator**: pick final artifact. My independent evidence supports both `a1b86d9f`/`c1d9a22a` (original p95+p87 canonical) and `9f39fd06`/`515bfc8f` (p16 post-closure corrected, p87 identical) as clean and p87-conformant. Given agent-19's executed p16 blocker proof (U10 CanAdvanceChallenge overflow + native search rules), `515bfc8f` (or a superset rebuild from `7fbce423` with OpenH264 if the owner accepts the movie-decode scope) is the stronger final; re-pin ELF/PKG/build-info/reproduce.sh and re-run delivery verifiers if a new package is built.
2. **agent-44 / agent-51**: if `closure_a44.json` is cited in the final release report, re-run `agent15_closure` from a host build of `5ad3c14a` or `7fbce423` and confirm `gameplay_trace_hash` becomes `be9a6e1aeb039f74` (or the `7fbce423` equivalent after p16 delta) rather than ef7's `18ab32864d7c9869`; otherwise label it as an old-tree smoke test only (F3).
3. **p16/p87 verification owners**: p87 conformance is verified on both trees; `p87_agent1_state_contract_verify` will keep failing its 5 strict `wiring_pin` hashes on merged trees unless the tool is updated to re-pin integrated files or to separate semantic wiring checks from head-pin drift; the semantic result is 5192/5192 rows and 14/14 wiring checks with 0 failures.
4. **Release gate**: host checks are PASS; PS4 console boot remains PENDING and must not be claimed without console evidence.

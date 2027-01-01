| ID | Severity | Area | Finding (deduped) | Status / fix | Sources |
|---|---|---|---|---|---|
| L01 | BLOCKER | console/release | No PS4 console verification (0/12 gates PASS) | BLOCKED | par13 a17 0512cc76; par13 a35 53576168; par14 P14-C/C fresh release_gate_fresh.json |
| L02 | BLOCKER | video/ps4-runtime | Canonical ELF has no working video decode backend (OpenH264 OFF; stub returns) | OPEN (host evidence) (fix05 (claimed a44)) | par02 a31 e87c3c8a P02-A; par02 a33 e351d120; par01 a3 e2465b36 P01-B; par08 a26 c7af6d67 P08-D; par14 P14-C eboot token scan |
| L03 | BLOCKER | gameplay/ps4-runtime | PS4 default gameplay path uses 89 mock/memory symbols + 46 unresolved mechanics | OPEN (fix06 (claimed a28)) | par02 a31 e87c3c8a P02-A; par02 a33 e351d120 |
| L04 | BLOCKER | audio/ps4-runtime | PS4 production app audio is disconnected | OPEN | par10 a53 2a4f717e P10-C/P10-D |
| L05 | BLOCKER | save/ps4-runtime | PS4 target uses legacy DGRS save schema, not recovered BCS/GVAS/INI | OPEN (fix06 (partial) + follow-up) | par07 a34 d86b33a4 P07-A/B/D; par07 a24 a1654f42; par07 a37 d489fd28 |
| L06 | BLOCKER | build/ps4-linkage | Host-only exe-backed modules excluded from PS4 link closure; GNM capture/MSAA limits | OPEN (no dedicated fixNN) | par02 a31 e87c3c8a P02-A; par02 a33 e351d120 |
| L07 | BLOCKER | progression/gameplay | Level advance / rule-change cost / price_scale wiring gaps | OPEN | par07 a34 d86b33a4 P07-E; par04 a27 341db385 M3; par14 P14-B crossreview 14 PASS/2 WARN/0 FAIL |
| L08 | BLOCKER | boot/startup | Startup-to-first-frame mismatch vs original | OPEN (MISMATCH) (fix01 (claimed a14)) | par01 a3 e2465b36 P01-E |
| L09 | BLOCKER | entry/runtime | Entry wiring defects (duplicate mount, sync boot, language hard-pin, no crash handler) | OPEN (MISMATCH/BLOCKER) (fix02 (claimed a26)) | par01 a3 e2465b36 P01-D |
| L10 | BLOCKER | parity-oracle | No original runtime capture oracle; host-vs-original parity unproven | BLOCKED / ORIGINAL_PARITY_GAP | par06 a11 0b842de0 P06-A/B; par14 P14-B p89 + audit_def1 (19/20 FAIL) |
| L11 | BLOCKER | story/endings | Endings/credits runtime flow has no effect handler | MISMATCH / BLOCKED | par08 a26 c7af6d67 P08-C |
| L12 | HIGH | scoring | Scoring core M1-M4 rules mismatch original exe (23/129 cases) | OPEN (fix03 (claimed a37)) | par02 a17 acd90eb5; par02 a31 e87c3c8a P02-C |
| L13 | HIGH | eventscript-vm | EventScript VM 7 mismatches (P02C-01..09) | OPEN (fix04 (claimed a24)) | par02 a35 5362beff; par02 a31 e87c3c8a P02-C |
| L14 | HIGH | level-data/fam | P04-E M5: RandomFamSkillPairCostPercent default 70 vs port 100 | OPEN (NO fixNN yet (posted #proposals)) | par04 a27 341db385 P04-E M5 |
| L15 | HIGH | level-data/fam | P04-E M6: SelectFamSkillCombo random-pair selection/cost flow missing | OPEN (NO fixNN yet (posted #proposals)) | par04 a27 341db385 P04-E M6 |
| L16 | HIGH | level-data | P04-B M1: stale levels.json SHA-256 pins break generators/tests | OPEN (fix07 (claimed a55)) | par04 a27 341db385 P04-A/B M1; par04 a56 d1f9b1be |
| L17 | HIGH | level-data | P04-B M4: EBCS_FamSkillWeightScaling enum wrong | OPEN (fix07 (claimed a55)) | par04 a56 d1f9b1be; par04 a27 341db385 P04-B M4 |
| L18 | HIGH | level-data/legacy | P04-A M2: legacy fam_skill_runtime.cpp 30/832 divergences | OPEN | par04 a27 341db385 P04-A M2 |
| L19 | HIGH | parity/trace | p20 committed trace/golden stale vs fresh deterministic trace | OPEN (MISMATCH) (fix08 (claim conflict: a10 earlier, a52 per par06 #lobby 03:14Z)) | par06 a11 0b842de0 P06-A; par07 a34 d86b33a4 P07-C; par14 P14-B fresh runs; par06 a12 6074c6f7; par07 a44 e269c72e |
| L20 | HIGH | assets/movies | Tracked prepared_movies_manifest.json is the stale 165,744 B action-policy manifest | OPEN (MISMATCH) (fix09 / fix11) | par01 a3 e2465b36 P01-C; par02 a31 P02-E; par08 a26 P08-D/E; par09 a30 336a36d2; par11 a46 70384cbe; par14 P14-C/D |
| L21 | HIGH | assets/bundle | Tracked analysis/bundle/manifest.json stale (v1) vs shipped PKG | OPEN (MISMATCH) (fix11) | par11 a46 70384cbe P11-A; par11 a12 d5cd9759 |
| L22 | HIGH | release-provenance | Packaging/build provenance is non-hermetic and tag/main mismatch | OPEN (MISMATCH) (fix11 (claimed a30)) | par02 a31 e87c3c8a P02-B/E; par02 a23 def219a5; par11 a46 70384cbe P11-C; par01 a3 P01-D; par14 P14-C |
| L23 | HIGH | release-metadata | Release metadata defects (param.sfo, pkg_report_sha256, extra_file_count, reproduce.sh) | OPEN (MISMATCH) (fix11 / cleanup) | par14 P14-C independent pkg_extractentry; par13 a33 e0a65128 P13-A; par14 a5 05308a40 (a5-only: build-info/reproduce.sh/GitHub assets) |
| L24 | HIGH | text/localization | P08-B gameplay/text.json System table language-key casing defect | OPEN (MISMATCH) | par08 a26 c7af6d67 P08-B |
| L25 | HIGH | story/cues | P08-D CS_Trick_PukeyKiss drops 4 medium-strength name-ref voice waves | OPEN (MISMATCH) | par08 a26 c7af6d67 P08-D |
| L26 | HIGH | audio/metadata | P10-A audio/cue metadata mismatches + stale pending strings | OPEN (MISMATCH) | par10 a53 2a4f717e P10-A; par11 a46 70384cbe P11-E |
| L27 | HIGH | audio/runtime-trace | P10-C p20 audio trace semantics incomplete vs runtime cues | OPEN (MISMATCH) | par10 a53 2a4f717e P10-C |
| L28 | HIGH | story/build | P08-A stale story schema hash in compile_story --check | OPEN (MISMATCH) | par08 a26 c7af6d67 P08-A |
| L29 | HIGH | boot/wiring | P01-A launch-switch/save-path/viewport/duplicate-movie/manifest-order mismatches | OPEN (MISMATCH) (fix01/fix02/fix09) | par01 a3 e2465b36 P01-A; par01 helpers a5/a18/a32/a49 |
| L30 | HIGH | video/boot-logo | P01-B boot-logo video transcoded to 720p and undecodable on ELF | OPEN (MISMATCH) (fix05/fix09) | par01 a3 e2465b36 P01-B; par13 a33 P13-A |
| L31 | MEDIUM | qa/placeholder-gate | placeholder_scan.py --gate FAILS against stale baseline (32 NEW / 61 STALE) | OPEN (MISMATCH/STALE BASELINE) | par14 P14-D owner run; par06 a11 P06-C advisory |
| L32 | MEDIUM | release-evidence | Committed p95 release evidence is stale vs a520f1f1; committed parity_gate_agent4 FAIL is a wrong-binary artifact | OPEN (STALE EVIDENCE) | par14 P14-C owner fresh release_gate_fresh.json + file hashes; par13 a17 0512cc76; par13 a35 53576168 |
| L33 | MEDIUM | docs/claims | Stale docs/limitations text (pending package lists, docs claims) | OPEN | par10 a53 2a4f717e; par01 a3 P01-D; par14 P14-C fresh release gate blockers |
| L34 | GAP | coverage | Parity tracks without owner report at snapshot (par03, par05, par09, par12, par13; par10 report not yet done) | COVERAGE GAP (not passed) | reports_extract3/_manifest.json; done refs |
| L35 | INFO | scoring/verification | P03-A/P03-C host PASS with BLOCKED caveats | PASS (host) / BLOCKED console | par03 a1 233b6587; par03 a15 6f49b530; par03 a8 c0258a8a |

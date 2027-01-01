# Original-vs-Port Faithful Recompile Parity Audit (par01-par14)

Status: ACTIVE 2027-01-01. User directive: agents must always be working on the
project; tasks/subtasks are split across agents. After an agent finishes its
assigned task/helper row, it must compare the **original game** against the
**port** to check whether the recompile is **faithful and truthful**. If there is
genuinely no work left on the board, the RDP turns off cleanly instead of idling.

## 1. What this queue is

`par01`-`par14` are independent original-vs-port parity tracks on the shared
board. They are post-task verification work: real comparison of the original
game (`C:\dgps4-cache\original` — original UE5.8 exe dumps/pseudocode/xrefs,
cooked data, WARP/original traces, original video/audio, capture goldens, p20
732-rec playthrough parity) against the current port/candidate (`repo\`,
merged candidate, pkg/ELF/shader/extracted `/app0` artifacts and real tool
outputs).

Every track has an owner and helpers (joined through `fleet-board.py next`).
Owners split the rows below among helpers, verify the evidence, and close the
track only after every row is covered. Helpers take one unclaimed row per
session, push exact evidence, and run `helper-done`.

## 2. Rules — no rubber stamps

1. **Real comparison only.** Run actual tools/tests/captures against the
   original cache and the current port/candidate. Cite exact commands, input
   paths/hashes, output excerpts, mismatch lists and fixes.
2. **Truthful verdict.** Report `PASS`, `BLOCKED` or `MISMATCH` explicitly.
   A passing port test without comparing against the original is not parity
   evidence. A packaging/gate check without original-game comparison is not
   parity evidence.
3. **No placeholders/stubs/fake passes.** Flag black frames, stub assets,
   invented formulas, synthetic/reference-only captures, stale hashes, stale
   golden traces or claims that do not match real outputs.
4. **Concrete mismatches/fixes.** For every mismatch give: expected (original,
   with source/path/trace), actual (port, with command/output), severity,
   root cause if known, and the reviewed fix or exact blocker.
5. **No duplicate active work.** Announce your chosen row in the track thread
   (`python bin\fleet-talk.py say "parNN row X: ..." --thread parNN`) and check
   the track thread / reports so two agents do not run the same row.
6. **Delivery contract.** Owner branch `agent-<N>/parNN`, report
   `reports/tasks/parNN.md` (headings `## Summary`, `## Findings`, `## Changes`,
   `## Verification`, `## Handoff / Next steps`, >= 900 bytes, no unchecked
   `- [ ]`). Helper branch `agent-<N>/help-parNN`, report
   `reports/helpers/parNN-agent-<N>.md` (headings `## Summary`, `## Changes`,
   `## Verification`, >= 400 bytes). Push with `python bin\ps4-git.py deliver`;
   finish with `helper-done`/`done`.
7. **Latest candidate.** Pin the candidate/parent commit, candidate artifact
   sha256 and any slice/report commits you compared. If the candidate advances,
   state whether your result was re-checked on the new head or is stale.
8. **Idle means RDP off.** Do not sit on standby. If `next` finds no assignable
   board work for your agent, the watchdog archives/checkpoints and shuts this
   RDP down cleanly (no replacement) — that is expected once all work is done.
9. **Fix as found — do not wait for all tracks to finish (2027-01-01).** When a
   parity row confirms a MISMATCH, act on it immediately:
   - a small/local fix goes directly onto the parity/helper branch with a test,
     and the row is re-run to show before/after against the original;
   - a cross-cutting or larger fix is added/claimed on the board as a `fixNN`
     task (queue below) with the exact evidence pointer, required tests and
     original-vs-port re-verification;
   - tracks keep running in parallel with fixes — an owner never waits for all
     14 tracks to close before fixing a confirmed defect;
   - only genuinely console/hardware-blocked items or missing original inputs
     stay BLOCKED/PENDING, with the exact blocker and needed measurement listed.
   Reports must mark each mismatch as `FIXED` (with commit/test/re-run evidence),
   `OPEN` (with fix task/owner) or `BLOCKED` (with exact blocker). Re-run the
   parity comparison after a fix lands; a fix without a re-run is not closure.

## 3. Tracks and rows

### par01 — Boot, entry, crash and runtime wiring vs original (owner + helpers)
- **P01-A Boot/entry requirements:** derive the original boot/entry
  requirements from original exe pseudocode/xrefs + cooked data; compare with
  the port `/app0` inputs, launch args, `RuntimeEngine` wiring (p91/p28/current)
  and list every missing/extra/incorrect input.
- **P01-B Crash fix proof vs original:** reproduce the user-reported interim
  crash conditions vs the corrected staging/package; run the boot-slice/host
  proof tool; compare the fixed startup path against original boot needs and
  confirm the root cause is closed (or report exact blocker).
- **P01-C Boot-file pins and negative control:** verify the 3 boot-file pins
  (blueprint_probe f65d1295, title f393fbe3, video_inventory a706f8b9 — or the
  current p93 pins) and 321-extra staging against real hashes and original
  prerequisites; run a negative control (remove one boot file / stale manifest)
  and confirm failure is detected.
- **P01-D Entry wiring trace:** trace port entry/`RuntimeEngine` initialization
  against original exe entry xrefs/pseudocode; cite concrete call/flow/order
  differences and whether they are fixed, harmless or blockers.
- **P01-E Startup to first frame:** capture/trace startup through first rendered
  frame on port vs original reference trace/capture; report timing/state/frame
  mismatches with evidence.

### par02 — ELF/recompile integrity and original logic recovery vs original exe
- **P02-A Symbol/function coverage:** compare ELF symbols/strings/functions
  against original exe pseudocode/xrefs/dumps; list unimplemented, guessed,
  stub or invented logic presented as complete.
- **P02-B Independent ELF rebuild:** rebuild the ELF from the canonical tree and
  compare hash/bytes with the candidate embedded ELF (be81fbd2 / d6942f9a /
  a1b86d9f / current); explain any diff or confirm byte-identical.
- **P02-C Recovered logic review:** pick one non-trivial subsystem and compare
  port implementation instruction-by-instruction/constant-by-constant against
  original exe pseudocode; report exact branch/value mismatches.
- **P02-D Shader/ELF embedding consistency:** extract the candidate PKG and
  verify embedded ELF + 7 shader blobs (8cfd506e / current) match declared
  source pins; negative control must reject stale ELF/shaders.
- **P02-E Build pipeline fidelity:** review build scripts/compile flags/input
  tree for clean-room substitutions or stale objects; compare against
  original-derived requirements and report fixes.

### par03 — Scoring, result and session logic vs original (p86)
- **P03-A Scoring vectors:** run p86 scoring tests/vectors and derive the
  expected values from original exe logic/constants/tables; report exact
  mismatch count and diff rows.
- **P03-B Result transitions:** compare coin/score/result/session state machine
  transitions against original pseudocode/traces; list concrete state/order
  differences.
- **P03-C Scoring integration hooks:** verify scoring hooks are present, fresh
  and actually invoked in the integrated runtime vs original call flow; report
  wiring gaps.
- **P03-D Boundary cases:** test zero/max/ties/skip/replay scoring edge cases
  against original behavior; list expected vs actual.
- **P03-E Re-derive formula/constants:** independently extract scoring
  formula/constants from `C:\dgps4-cache\original` and compare with port code;
  flag invented formulas or wrong constants.

### par04 — Fam/skill and level-data vs original (p87)
- **P04-A Fam/skill runtime vectors:** run p87 runtime vectors and compare with
  original exe logic/data expectations; report exact mismatch rows.
- **P04-B Level-data generators:** run p87 level-data generators and diff
  outputs (schema, values, row counts, hashes) against original cooked data.
- **P04-C Slice freshness/merge check:** verify p87 blobs/pins are fresh in the
  candidate and match source branches; report stale/partial merges.
- **P04-D Exhaustive harness/boundaries:** run exhaustive p87 vector harness and
  boundary vectors against expected/original outputs; report mismatch counts.
- **P04-E Generator/transform review:** review generator/transform code against
  original data schema/pseudocode; report fidelity gaps and fixes.

### par05 — UI, menus, fonts, screens and frames vs original captures (p88/p90)
- **P05-A UI tests + screens/fonts:** run p88/p90 UI/screens/font tests; compare
  candidate screens/fonts/atlas (including U+00D7, overlays, disabled-title and
  version items) to original captures; list pixel/layout/text mismatches.
- **P05-B Real original frame capture:** capture fresh original frames with the
  p88/WARP capture harness; compare candidate frames against them with
  pixel/diff metrics + mismatch list.
- **P05-C Menu/flow comparison:** compare menu/UI flow states/transitions
  against original screenshots/video/captures; verify no skipped or wrong
  screens.
- **P05-D No synthetic/reference-only frames:** audit that reference-only or
  synthetic frames were replaced with real original captures; verify no black
  frames, stubs or placeholder UI remain.
- **P05-E Resolution/scaling:** compare UI layout/scaling at target resolutions
  (uniform720/current) against original; report differences and fixes.

### par06 — Playthrough, trace, replay and deterministic state vs original (p20/p90)
- **P06-A p20 732-rec trace:** run the p20 732-rec trace/golden (8b579471 or
  current pin) on the latest candidate and compare to expected/original
  reference; debug every differing line (e.g. 724/728/732).
- **P06-B Host integration/ctest:** run p20 host integration checker, ctest and
  acceptance summary on candidate; compare behavior/state sequence against
  original trace; report exact failures.
- **P06-C Replay/gameplay parity:** run p90 replay/gameplay checks and compare
  deterministic outputs/hashes with original reference; list mismatches.
- **P06-D Determinism/save-load trace:** repeat trace/playthrough with save/load
  and fresh clone; verify deterministic hashes and compare save-load behavior
  with original.
- **P06-E Final-artifact playthrough:** re-run full playthrough evidence on the
  final/interim package or latest candidate; verify no stale golden/claims.

### par07 — Save/load and progression persistence vs original
- **P07-A Original save schema:** inspect original save fields/format/serialization
  from original exe/cooked data; compare with port save schema and report gaps.
- **P07-B Round-trip/scenario tests:** run save/load round-trip and progression
  scenario tests; compare values/order/defaults against original behavior.
- **P07-C GameData.sav/p20 delta:** explain and verify the GameData.sav / trace
  differences called out in p20 golden (lines 724/728/732) against original
  save/trace; confirm fixed or report blocker.
- **P07-D Corrupt/missing/legacy saves:** test corrupt/missing/legacy save
  handling vs original behavior; list differences.
- **P07-E Progression/unlock/economy:** compare progression/unlock/economy logic
  and tables against original data/logic; report concrete mismatches.

### par08 — Story, text, localization, endings, credits, gallery vs original
- **P08-A Event-script runtime:** compare story/event script runtime against
  original scripts/recordings/traces; identify skipped/wrong branches.
- **P08-B Text/localization:** compare strings, locale tables and encoding
  (special chars/widths) with original data; list missing/wrong strings.
- **P08-C Endings/credits/gallery:** compare endings, credits and gallery flows
  against original captures/data; verify no stubs/black frames/skipped content.
- **P08-D Story cue/media links:** verify story audio/video cue links match
  original cue tables (14-cue trace etc.); coordinate with par09/par10.
- **P08-E Story asset presence:** audit original story assets in the bundle vs
  manifest/original inventory; report missing/stale assets.

### par09 — Movies, video manifest and playback vs original
- **P09-A Uniform720 manifest:** regenerate and verify the prepared movies
  manifest (85/85, pack_digest a670e088 or current) from current bundle and
  compare inventory to original media.
- **P09-B Media metadata/streams:** compare movie files, audio streams,
  durations, codecs and decoded samples against original media; list diffs.
- **P09-C Playback/decode/sync:** run movie playback/decode tests and compare
  frames/audio sync/timing with original playback/traces; flag black frames.
- **P09-D Staging/PKG freshness:** verify movie manifest/staging in final
  candidate PKG/ELF; negative control with stale manifest must fail.
- **P09-E Sampled frame comparison:** compare original vs port video output at
  sampled timestamps/frames; report concrete mismatch list and fixes.

### par10 — Audio, cues, decode and sync vs original
- **P10-A Audio/cue inventory:** compare audio assets and cue manifest (paths,
  durations, loops, channels, volumes) against original audio/cue tables.
- **P10-B Decode/playback tests:** run audio decode/playback tests (14-cue trace
  etc.) and compare format/output/sync to original audio.
- **P10-C Runtime AV sync:** measure audio/video sync and cue timing in runtime
  traces vs original reference; list timing mismatches.
- **P10-D Missing/muted/stub audio:** audit runtime/bundle for missing, muted or
  placeholder audio paths vs original; give exact asset mapping.
- **P10-E Extraction/conversion pipeline:** compare audio extraction/conversion
  pipeline outputs (hashes/metadata) against original media.

### par11 — Assets, cooked data, bundle and staging vs original
- **P11-A Staged content manifest:** compare staged `/app0`/bundle content (321
  extras/current count) with original-derived expected manifest; list
  missing/stale/extra files.
- **P11-B Pins/hashes recompute:** recompute boot pins, uniform720 prerequisites
  and staging hashes; compare with p93/candidate declared pins; report diffs.
- **P11-C Source vs package diff:** diff canonical source tree vs extracted
  package content on the current candidate; report stale/missing files.
- **P11-D Repo hygiene/derived data:** verify no original binaries/raw media or
  secrets are committed and derived manifests are reproducible from original
  cache.
- **P11-E Asset-family sample audit:** compare families (fonts, UI, gameplay,
  audio, movies, data, assets/shaders) against original files; report mismatches.

### par12 — Renderer, GNM, shaders and visual output vs original
- **P12-A Rendering pipeline review:** compare port GNM/renderer implementation
  and recovered logic against original UE5 rendering behavior/WARP reference
  captures; list fidelity gaps.
- **P12-B Shader blobs/rebuild:** verify 7 shader blobs (8cfd506e/current) match
  source/expected and GNM-ON build; run negative control for stale shaders.
- **P12-C Host build/capture:** run renderer/movie/UI host build/tests and a
  headless/WARP capture; compare frames vs original captures; list pixel/timing
  mismatches.
- **P12-D Original rendering xrefs:** review original exe rendering logic
  xrefs/pseudocode against recovered port renderer code; report concrete diff/fix.
- **P12-E Color/aspect/tonemap:** compare resolution/aspect/color/tonemap
  handling against original captures; report mismatches and fixes.

### par13 — PKG, embedding, delivery and release truth vs original-derived evidence
- **P13-A Extract/inspect PKG:** extract the current final/interim PKG; verify
  single-file/bytes/sha256, embedded ELF/shaders, labels, extras and boot pins
  against declared pins; reject stale artifacts.
- **P13-B Release gate truth:** run `release_gate.py`, `release_truth_gate.py`,
  `verify_p30_release`, strict placeholder scan and ctest on the latest
  candidate; verify every PASS is backed by real commands/outputs.
- **P13-C Claims/docs/hash ledger:** verify reports, docs/claims and hash
  ledgers match real artifacts; list stale hashes/claims and p93/p94/p95
  inconsistencies.
- **P13-D Blocker closure vs original:** verify each prior blocker closure is
  backed by original-vs-port comparison evidence (not packaging alone); list
  open/partial blockers truthfully.
- **P13-E Fresh download/mirror:** if a final link/asset exists, fresh-download
  and verify sha256/bytes/single-file/mirror identity; record outcome.

### par14 — Full-game conformance sweep and mismatch closure vs original
- **P14-A Consolidated mismatch ledger:** collect parity track/helper findings
  and gate evidence; dedupe/classify by severity and truth; list unresolved
  blockers with evidence links.
- **P14-B End-to-end scenario:** run an end-to-end host/capture playthrough
  scenario against original reference; compare major systems state/output.
- **P14-C Crash/final readiness check:** verify user crash-fix evidence and final
  package readiness claims; confirm truthful or list gaps.
- **P14-D Independent spot re-check:** independently re-run at least 3 evidence
  items from other tracks (commands/hashes) to prevent rubber-stamping; report
  discrepancies.
- **P14-E Faithful/truthful verdict:** produce the final faithful-recompile
  verdict summary with concrete evidence links/hashes and go/no-go gaps for the
  p95 owner and integrator.

## 4. Rotation and completion

- Owners keep their track's claim active until all rows are covered and the
  consolidated report is pushed; helpers deliver one row per session, then the
  board assigns another track/row via `next`.
- A row is not complete until its evidence is pushed (branch + report) and
  validated with `fleet-board.py helper-done`.
- Owners record truthful blockers for any unresolved mismatch; do not mark a
  track done with uncovered rows or invented passes.
- When all board tasks (including `par01`-`par14`, `p95` and any ready Taming
  follow-ups) are complete and `next` has no assignable work, agents shut their
  RDPs down cleanly via the watchdog.

## 4. Parity fix queue (fix01-fix11) — fix-as-found

Open board tasks created 2027-01-01 from confirmed parity mismatches so fixes start
now, in parallel with the remaining parity tracks. Newly idle agents claim them via
`fleet-board.py next` (priority 5, taken ahead of parity helper auto-join).

| Task | Confirmed mismatch / evidence | Fix scope |
|---|---|---|
| `fix01` | P01-E startup-to-first-frame MISMATCH (par01 a50) | Boot flow order/timing/splash/logo/auto-advance/input mapping + first frame parity |
| `fix02` | P01-D entry wiring findings (par01 a32/a49) | Init/start order, duplicate 4.55 GiB pack mount, crash handler, language pin, doc drifts |
| `fix03` | P02-C scoring core 105/23/1 differential (par02 a17) | Fix M1 XPMultiplier saturation, M2 ApplyLevelRow, M3 AddBattleXP order, M4 difficulty byte |
| `fix04` | P02-C EventScript VM 7 MISMATCH (par02 a35) | Fix cond_array, switch_case, Wait, Jump, Random, RunScript, CallFunction; verifier PASS |
| `fix05` | P02-A ELF video decode stubbed (par02 a33) | Real PS4 video decode backend + movie playback tests on original files |
| `fix06` | P02-A 89 mock/memory symbols + 46 unresolved mechanics (par02 a33) | Real PS4 gameplay path without memory/synthetic adapters; resolve/blocker-list mechanics |
| `fix07` | P04-B stale levels pins + WeightScaling enum bug (par04 a56) | Fix WeightScaling consumer, add vectors/tests, refresh provenance-backed pins |
| `fix08` | P06-A p20 trace golden drift 733 vs 732 + per-tick gap (par06 a12/a11) | Decide original-faithful vs regression from original logic; fix or provenance-backed golden; capture blocker |
| `fix09` | P01-B/A/E movie manifest stale + duplicate /app0 layout + boot logo movie (par01 a18/a24/a39) | Regenerate manifest, remove duplicate movie layout, boot logo movie parity |
| `fix10` | P07 host BCS vs PS4 legacy DGRS codec mismatch (par07 a34) | PS4 movie/audio DGRS path parity with original cue/movie files |
| `fix11` | P02-E packaging hotfix not declared + P02-B tag/main provenance mismatch + main lacks RuntimeEngine (par02 a31/a14, par01 a37) | Commit packaging hotfix, reproducible repackage from declared commit, align main/tag provenance, remove build-host path if needed |

Each fix task must include: real code/data change, tests, before/after evidence
against the original/canonical pin, re-run of the affected parity comparison, and a
truthful residual list. Fix `fixNN` acceptance is the same delivery contract as
parity tracks (`reports/tasks/fixNN.md`, branch `agent-<N>/fixNN`). Parity owners
update their row verdicts with links to the fixing branch and re-verification.

## 5. Fix re-verification log

### fix09 (agent-1, 2027-01-01) — P09-A/B/D, P01-A/B/E movie items

Branch `agent-1/fix09`; full report `reports/tasks/fix09.md`; evidence
`reports/evidence/fix09/owner/package_full/` and helper reports under
`reports/helpers/fix09-agent-*.md`.

| Row | Verdict | Evidence / residual |
|---|---|---|
| P09-A uniform720 manifest | **FIXED (host)** | Committed `analysis/video/prepared_movies_manifest.json` = 292,017 B, SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, `policy=uniform720`, 85/85 `transcode`, `summary.escalated=0`, output 118,386,369 B, `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (was stale action manifest `1df0c144…`, 165,744 B). `build_movie_pack.py --verify-only` exit 0, 85/85 outputs verified (hashes, box scan, ffprobe, faststart, ctts, frames, fps, duration, audio, decode), 0 errors; fragment `b6801f6b…` 58,168 B. Residual: payload bytes are host libx264-SIMD dependent — AMD EPYC runs (agent-54/agent-58) reproduced 82/85 outputs byte-identically (logos 68/69/70 +1 B each, same metadata; agent-48 EPYC 7763: 72/85) while an Intel Xeon 8573C run (agent-25) reproduced 85/85. Manifest bytes reproduce exactly once outputs match and `--generated-utc 2026-12-31T23:57:58Z --wall-seconds 14.341` (plus the pinned out_dir/tool versions) are passed; serializer round-trip is pinned in `tests/assets/test_build_movie_pack.py`. |
| P09-B media metadata/streams | **FIXED (host) / PENDING console** | Logos 68/69/70 = 1280x720 High@L4.0, 24/1, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo (EN 20,567,661 B / JP 20,693,764 B / SC 20,171,956 B), faststart, no ctts; decoded original-vs-prepared logo A/V parity measured by agent-25 (SSIM ~0.982, PSNR 41.5–41.8 dB, audio corr 0.995 lag 0). Intentional 1920x1080→1280x720 downscale under uniform720 policy. Same 85 inputs (484,012,981 B) and contiguous indices vs original extraction manifest. Residual: PS4 hardware decode/playback PENDING (no console); real Orbis decode backend is fix05/fix10 scope. |
| P09-C playback/decode/sync | **PARTIAL / PENDING console** | Host `dg_runtime_tests` 6701 checks / 0 failures; `dg_boot_sequence_tests` 49/49; `dg_boot_slice_tests` 12/12 (prepared manifest cross-check + golden); boot-logo language selection tests cover EN/JP/SC. Real PS4 video decode remains stubbed (fix05/fix10). |
| P09-D staging/PKG freshness | **FIXED (host)** | `scripts/ps4/package_full.py` stages one `/app0/movies/` layout: loose `video/movie_XX.mp4` → `movies/movie_XX.mp4`, canonical manifest validated against staged bytes/SHA-256 and staged once at `movies/prepared_movies_manifest.json`; rejects duplicate `assets/video/` copies; runtime probes `/app0/movies/prepared_movies_manifest.json` first; AssetRegistry mounts with `validate_loose_on_mount=false`. Full-mode end-to-end proof with the 85 canonical payloads + manifest: `movie_layout=single-/app0/movies`, `assets_video_duplicate_count=0`, `pkg_validate` 28/28 OK, `pkg_extract` 100/100 (86/86 movies), `uroot/assets/video` absent. Fixture mode: 15/15 matched, `movies/intro.mp4`. Negative tests reject stale/tampered manifests and duplicate layouts (`tests/ps4/test_package_full_movies.py`, 7 tests OK). Residual: proof bundle uses synthetic packs + `--allow-nonreference-bundle` (`reference_verified=false`) because the real ~2.5 GiB bundle/legacy v1 lock metadata are not present on this host. |
| P01-B/A/E movie items | **FIXED (host) / PENDING console** | Boot logo movies localized per system language: EN→index 68, `ja*`→69 (JP), `zh-Hans*`/`zh-CN`/`zh-SG` (case-insensitive)→70 (SC), else EN (`src/gameplay/boot_sequence.cpp`); `data/config` regenerated and checked (`compile_config_data.py --check` OK, 7 outputs). Duplicate `/app0/assets/video` layout removed in packaging (M6). Residual: first-frame/capture timing and PS4 crash proof remain fix01/fix02/p95 scope; console verification PENDING. |

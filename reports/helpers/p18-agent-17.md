# p18 — independent font-atlas/text parity verifier + full pipeline/capture replay (agent-17 helper)

## Summary

Helper slice for task `p18` (owner `agent-32`, branch `agent-32/p18`, checkpoint
`ce45240`), delivered on branch `agent-17/help-p18` (base `main` `6ed57ab`).

Delivered **four new helper-prefixed files only** (no owner/helper files
modified):

| file | bytes | sha256 |
| --- | --- | --- |
| `tools/ui/p18_agent17_font_text_parity.py` | 101,667 | `336df240ff5edf9e9fcb74da2a621e733621ed6add109b28e90b73223ab3b168` |
| `tests/ui/test_p18_agent17_font_text_parity.py` | 18,694 | `df42f204bc8ba76a3fd1d437171cefe87ec8955c93ad1555bdfe5093fda6bb98` |
| `analysis/ui/runtime/p18_agent17_font_text_parity.json` | 42,002 | `8eb4f86494ceead7e91f78278830d46e6a185ecd8af7b175662f04f69275c534` |
| `reports/helpers/p18-agent-17.md` | this report | — |

The tool is an independent, stdlib-only verifier/replay audit with four
commands (`atlas`, `text`, `captures`, `replay`, default `all`). It does not
import `bake_font_atlas.py`, `p22_capture_evidence.py`, or any owner p18 module;
it recomputes expected results from committed inputs and compares against the
committed/cache artifacts and golden hashes:

1. **`atlas`** — verifies all 47 R8 pages on disk (size 1,048,576 B, per-page
   sha256 vs manifest, unique/non-zero), validates every manifest glyph and
   missing-box record (11-int glyph tuple, sorted codepoints, page bounds,
   empty vs placed, line metrics, `missing` 9-int box), checks all 92,156
   glyph/missing rects are disjoint and inked on the R8 pages (padding,
   packing), verifies the 48-entry asset fragment against the manifest, and
   **independently recomputes** all 15 languages x `main`/`heading` stack
   coverage plus single-face coverage from manifest glyph sets +
   `font_manifest.json` + corpus, diffing every field against
   `font_atlas_coverage.json`.
2. **`text`** — independently rescans the 101 widget layout JSONs, recomputes
   the atlas corpus (layout digest, composite/single literal codepoints, size
   histograms, stats), verifies all 21,705 localization records / 1,447 keys x
   15 languages against the corpus, checks the 91 distinct `StringTableEntry`
   UI keys resolve in `localization_long.json` and `localization_map.json`
   with non-empty translations, checks font wrapper references, and resolves
   every printable codepoint of real localized UI strings and of all 21,705
   localization strings through the real composite stacks.
3. **`captures`** — compares a freshly regenerated p22 capture evidence JSON
   with the committed golden evidence field-by-field (all 29 frames including
   `fnv1a64`, `png_sha256`, `json_sha256`, stats, library/font counters; 10
   p02 parity pairs; 3 quad-vs-d04 pairs), asserts runtime zero-failure
   invariants (placeholders/missing glyphs/missing boxes/glyph page failures/
   upload failures/unresolved/lookup/read/decode failures all zero, 54/54 atlas
   pages loaded), verifies quad-vs-d04 PASS + `changed_pixel_fraction == 0`,
   and hashes the 29 PNG/JSON frame files on disk against the evidence.
4. **`replay`** — checks fresh pipeline outputs against documented golden
   hashes/sizes/counts (texture inventory + semantic parity, font inventory,
   atlas manifest/fragment/coverage, corpus + manifest input bindings, texture
   fragment, UI texture index, bundle manifest/SHA256SUMS/5 packs, bundle
   manifest counts) and byte-parity of compact JSON artifacts against the
   reference repo.

The committed evidence `analysis/ui/runtime/p18_agent17_font_text_parity.json`
records a full `all` run authored on a17 against the fresh replay cache:
**38/38 checks pass, 0 failures** (13 atlas/text, 6 captures, 19 replay; plus
the corpus/input binding checks). Re-running the same command produces
byte-identical output (`8eb4f864…`). The evidence JSON contains no timestamps
or absolute workspace paths.

Independent a17 replay of the whole real-asset chain and the p22 capture
harness reproduced every documented hash/count (details below). **Blocker:**
the owner's new flow runtime and capture tool
(`src/ui/flow/ui_flow_runtime.*`, `tools/ui/build_p18_flow_bindings.py`,
`analysis/ui/runtime/p18_flow_bindings.json`, `real_flow_demo.cpp`,
`tools/ui/p18_capture_evidence.py`, owner golden flow frames) are **not on
`origin/agent-32/p18` yet** — origin stayed at `ce45240` throughout this
session (re-checked at delivery). The 29-frame p22 capture golden that *is* on
`ce45240` replayed identically; the owner's new flow-capture golden rerun
remains **BLOCKED** until owner pushes (not invented).

## Findings

### 1. Fresh asset pipeline replay on a17 (all documented hashes reproduced)

Environment: Windows RDP a17, 4 logical CPUs, Python 3.12.10, g++ 14.2.0
(MinGW-w64 posix-seh rev2), CMake 3.31.6, Ninja 1.13.2, dotnet 11.0.101,
fontTools 4.69.1, freetype-py/FreeType 2.13.2. Originals copied to
`C:\dgps4-cache\original` (1,195,382,739 B; never committed). Fresh outputs
were kept under `C:\dgps4-cache\replay\`, `C:\dgps4-cache\analysis\`
(cache side), logs under `C:\dgps4-cache\replay_logs\`.

| stage | result | key hashes/counts |
| --- | --- | --- |
| `python tools\textures\extract_textures.py` (with Oodle dll `cba19529…d9e82b`) | exit 0, 320 s (≈265 s extract) | 1,138 texture assets / 1,128 extracted / 10 skipped / 0 failed; 4,264 PNG files, 379,519,616 B; cache `texture_inventory.json` 2,391,037 B sha256 `27992b2a5d431bdc9f5511fd816b89619a650406902139d2a0b7ec300874047b` (matches `reports/tasks/e01.md`). The committed repo copy on `main` is the wave-3 re-serialized 2,333,902 B sha256 `d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f`; loaded JSON is **semantically identical** (verified recursively; tool check `replay.texture_inventory_semantic_parity`). Repo blob restored to HEAD with `git checkout -- analysis/textures/texture_inventory.json`. |
| `python tools\fonts\font_inventory.py --oodle-dll C:\dgps4-cache\tools\oodle\oodle-data-shared.dll --out-dir C:\dgps4-cache\analysis\fonts --inventory C:\dgps4-cache\analysis\fonts\font_inventory.json` | exit 0, 979 s (IoStore scan entries=5,970 indexed=5,365 blocks=24,930 uncompressed=1,314,360,749 B) | 48 font files (32 pak `.ufont` + 15 pak `.ttf/.otf` + 1 loose), 39 unique payloads, 7 duplicate groups, 3 tps metadata; fontTools parse ok 48/48, FreeType load ok 48/48, render ok 48/48; `.ufont` wrapper valid 32/32; inventory 860,361 B sha256 `df7f6d225f0a8952948135db3f73550f421ec6271389091d2e27fc82c760e123` (exact match to documented golden). |
| `python tools\assets\bake_font_atlas.py --fonts-root C:/dgps4-cache/analysis/fonts --pages-dir C:/dgps4-cache/analysis/fonts/atlas --manifest-out C:/dgps4-cache/replay/font_atlas_manifest.json --fragment-out C:/dgps4-cache/replay/font_atlas_fragment.json --coverage-out C:/dgps4-cache/replay/font_atlas_coverage.json` | exit 0, 13 s | 47 R8 1024x1024 pages (1,048,576 B each, 49,283,072 B / 46.999 MiB), 92,157 glyph records (92,011 non-empty, 146 empty), 0 misses, 15 baked faces / 145 size records / 11,595 kerning pairs; manifest 4,096,679 B sha256 `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`; fragment 32,509 B sha256 `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8`; coverage 51,827 B sha256 `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa` — all exact documented matches. |
| `python tools\assets\convert_textures.py --progress --inventory C:/dgps4-cache/analysis/textures/texture_inventory.json --semantics C:/dgps4-a17/repo/analysis/textures/texture_semantics.json --out-dir C:/dgps4-cache/analysis/textures/runtime --fragment C:/dgps4-cache/replay/texture_fragment.json --jobs 3` | exit 0, 84 s | 1,101 entries, 72,082,120 BCn blocks, `bc1_punchthrough=0`; formats bc1 169 / bc3 290 / bc5 75 / bc7 509 / bgra8 54 / r8 4; pool 1,059,831,930 B; fragment 843,707 B sha256 `13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80` (exact match). |
| `python tools\assets\build_game_bundle.py --out C:/dgps4-cache/replay/bundle --allow-missing --allow-missing-payloads --no-cpp --no-jsonschema --video-variant uniform720 --fragment x01=C:/dgps4-cache/replay/texture_fragment.json` | exit 0, 47 s | 1,152 entries, 1,104,336,215 entry bytes, packs total 1,104,574,270 B; manifest 514,361 B sha256 `03cb6a215c08a47df98f547d5820bacd19cd52b04ca8860881c0e54181d7d12f`; SHA256SUMS 503 B sha256 `ee223b88fdadfbc023089856a4f13fc43c6de708a39887146cbed79c81fada79`; packs (entries/bytes/sha256): core 6/952,163/`c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940`, data 30/1,766,737/`6a6d13a9fbf4934e18cbffc708e5c75e81469160a4b9a8e407bf2ddd199adcd1`, fonts 15/41,789,450/`fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e`, ui 118/71,370,880/`a5f9b3d3cb2b19307faa98d26edc2dfb871e6abd04df523375f1525fd3ce7c4b`, textures 983/988,695,040/`90916af91db816984b357bf1a75630cb16ebd208b1a147bc98e2c9a075306159`. Manifest and all 5 packs are byte-identical to the a49-copied `C:\dgps4-cache\bundle`. Only `bundle_report.json` (42,887 vs 42,874 B) / `budget_report.json` (38,249 vs 38,236 B) differ in the `--fragment x01` override provenance string (`fragment-override` vs `repo`, 13 B each); budget totals are identical (`budget_overage_bytes=0`). Validator + dgpack CLI both True (`cpp_probe=SKIP` as requested). Note: the committed `analysis/bundle/manifest.json` on `main` is a historical larger bundle (2,633 entries / 10 packs, 1,111,625 B) and is not comparable to this 1,152-entry bundle. |
| `python tools\assets\build_ui_texture_index.py --manifest C:/dgps4-cache/replay/bundle/manifest.json --out C:/dgps4-cache/replay/ui_texture_index.json --json` (run from `p18ref`, ce45240 tree) | exit 0 | 56,881 B sha256 `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694` (exact match); entries 91, layout_textures 93, resolved 93 (exact 62, inventory_fragment 10, trailing_underscore 6, ui_art_to_art 15), unresolved 0. |

### 2. Host configure/build/tests on ce45240 tree (`C:\dgps4-cache\work\p18ref`)

- `cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++` — exit 0, 14 s.
- `cmake --build build\host --parallel` — exit 0, 567 s, **466 targets** built
  (including `dg_ui_real_demo.exe`, `dg_ui_tests.exe`, `dg_render_tests.exe`,
  `dg_ps4_gnm_tests.exe`).
- `build\host\bin\dg_ui_tests.exe` — **passed=70 failed=0 skipped=0 total=70** (4 s).
- `build\host\bin\dg_render_tests.exe` — exit 0, **468 checks, 0 failures**.
- `build\host\bin\dg_ps4_gnm_tests.exe` — exit 0, **497 checks, 0 failures**.
- `ctest --test-dir build\host --output-on-failure` — **140/141 passed**
  (40.96 s). The single failure was `dg_test_thread` (platform unit) timing
  assertion `tests/platform/test_thread.cpp:77: elapsed >= 15000000ULL` under
  heavy parallel-load conditions; rerunning `ctest -R dg_test_thread
  --output-on-failure` alone **PASSED 1/1**. Logged as a timing flake under
  load, not a product failure; a full serial ctest rerun was not run.

### 3. p22 capture evidence replay (29 frames) — identical to committed golden

Command (from `p18ref`, using the ce45240 `tools/ui/p22_capture_evidence.py`
and a17 fresh bundle/atlas/build):

```powershell
python -X utf8 tools\ui\p22_capture_evidence.py --run --repo C:/dgps4-cache/work/p18ref `
  --demo C:/dgps4-cache/work/p18ref/build/host/bin/dg_ui_real_demo.exe `
  --bundle C:/dgps4-cache/replay/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --out-dir C:/dgps4-cache/replay/captures --p52tools C:/dgps4-cache/work/p52tools `
  --p02-shots C:/dgps4-cache/p02/analysis/rev/captures/shots `
  --evidence C:/dgps4-cache/replay/p22_capture_evidence_a17.json
```

Result: exit 0, 75 s; fresh evidence 83,742 B sha256
`33c2791c5d944e38532840bc43ddfb7fd02945ac075bf3069190a129b6cf5347`;
summary `{"captures": 29, "p02_parity_pairs": 10, "p02_parity_pass": 0,
"p02_parity_fail": 10, "quad_vs_d04_pairs": 3, "quad_vs_d04_pass": 3}`.

Field-by-field comparison by the helper tool against the committed golden
`analysis/ui/runtime/p22_capture_evidence.json` on `agent-32/p18@ce45240`
(81,057 B sha256 `f598c2490cbbef8d71b72914dfb38fd5c7ebcb134a4980bdc5a7d4a268bb2cf8`):

- **29/29 frames identical** on every field (`fnv1a64`, `png_sha256`,
  `json_sha256`, `png_bytes`, `stats`, `library`, `fonts`, viewport, nodes,
  drawn, focus, texture/brush lists) — **0 capture diffs**.
- Summary, generator, 10/10 p02 parity pair verdicts+metrics and 3/3
  quad-vs-d04 pair verdicts+metrics identical; the only input difference is
  the workspace `bundle` path (`C:\dgps4-cache\replay\bundle` vs
  `C:\dgps4-cache\bundle`) — recorded as `input_diff_keys: ["bundle"]`.
- Runtime invariants across all 29 frames: glyph_quads 2,091; text_blocks 283;
  visited 1,115; pages loaded/requested 54/54; **0** glyph_page_failures,
  text_missing_glyphs, text_missing_boxes, text_replacement_glyphs,
  placeholders, unresolved, upload_failures; library index_entries 91 and 0
  lookup/read/decode failures; stacks used `{main:18, heading:15,
  amarante_regular:6, mi_sans_demibold:3}` (all subset of manifest roles).
- quad-vs-d04: all 3 PASS, changed_pixel_fraction 0.0; max_abs_diff
  `[1, 16, 1]` (title/settings/bar_drink), e.g. title MAE 0.020093, PSNR
  65.10 dB, SSIM 0.999926.
- All 29 capture PNG/JSON file pairs on disk under
  `C:\dgps4-cache\replay\captures` match the evidence `png_bytes`,
  `png_sha256`, `json_sha256` (29/29 verified by the tool).

### 4. Font-atlas/text parity (`atlas` + `text`, 13/13 checks)

- Atlas pages: 47/47 present, each 1,048,576 B, 47 unique sha256 all matching
  manifest pages, all non-zero, total 49,283,072 B; metadata 1024x1024 R8,
  srgb=false, mip_count=1; bundle paths `textures/ui/font_atlas/font_atlas_000..046`.
- Glyph record schema: 15 baked faces (17 selected, 2 unbaked: noto_emoji /
  noto_serif_tibetan `no_required_codepoints`), 145 size records, 92,157 glyph
  records (92,011 placed + 146 empty `page=-1 w=h=0`), 11,595 kerning pairs,
  145 missing `.notdef` boxes; all tuples valid, codepoints strictly sorted,
  every placed rect in-bounds, line metrics consistent.
- Packing/ink: 92,156 rects (92,011 glyphs + 145 missing boxes), **0 overlaps**,
  **0 zero-ink rects** across all 47 used pages.
- Fragment parity: 48 entries (47 page entries + 1 `data/ui/font_atlas` entry)
  matching page metadata and manifest sha/size/schema; schema
  `dg.asset-fragment/1`, producer `x13-bake-font-atlas/1.0`.
- Independent coverage recomputation matches committed
  `font_atlas_coverage.json` with **0 mismatches**:
  - 15 languages x 2 roles: **16,064/16,064** required resolutions
    (`required_unique` per language ranges 279 en … 1,454 zh-Hans, both roles
    always complete; faces_used and atlas_pages lists reproduce golden).
  - Single faces: `amarante_regular` 95/95 (sizes 132,136,162,168,192,270,300,330,450),
    `mi_sans_demibold` 95/95 (sizes 64,72,112; its single role uses only the
    single sizes, while the same face also serves `main`), `promptfont`
    1,339/1,339 (full sfnt cmap, sizes 112,120). All 3 single faces ok.
  - Replacement codepoints present for all 15 baked faces (63 for 13 faces,
    65,533 for noto_serif_black, none for mi_sans_thai_demibold); replacement
    cp baked at every size; missing box valid at every size.
- Text corpus recomputation matches committed corpus (0 mismatches):
  101 layout files, digest (casefold-sorted `rel:sha256` records)
  `b37ac12641ac2bec40ad028b793f6481b2d380642d97f74bf65a97f55a6d7156`;
  1,028 widgets, 107 widgets with literal, 279 text rows (142
  StringTableEntry / 126 Base / 11 None), 129 rows with literal, 22 unmapped
  literals, 22 nested FText literals; composite UI codepoints 201; single-face
  literal codepoints `{amarante_regular:16, mi_sans_demibold:8, promptfont:10}`;
  single required codepoints 95/95 for amarante/mi_sans (non-full-cmap) and
  histogram/size-none rows exact.
- Localization parity: `localization_long.json` 21,705 records = 1,447 keys x
  15 languages, every language has all 1,447 keys; corpus per-language and
  smoke codepoint sets equal independent recomputation for all 15 languages.
  Table-code mapping is complete: `es-ES` maps from record language `es`
  (table code `es`, stack `default`) while `es-419` has its own variant;
  zh-Hans/zh-Hant/pt-BR table codes are lowercase forms of the record language
  codes — 0 unmapped record languages.
- UI keys: 142 StringTableEntry text rows + 43 embedded StringTableEntry
  widget texts → 91 distinct keys (all `DA_LocalizeTextData_UI/System/Trick`
  tables); all 91 exist in all 15 localization languages and in
  `localization_map.json.key_index` with non-empty translations.
- Font references: 5 distinct `FontObject` names in layouts (`Font_Main`,
  `Font_Heading`, plus 3 single wrappers) all map to manifest faces/roles;
  0 unmapped names.
- Real-string glyph resolution: 6,315 per-language UI strings (72,282 chars)
  resolved through the real stacks, and all 21,705 localization strings x 15
  languages checked through both main+heading composite stacks: **0
  missing glyphs**.
- Nuance: `g` (U+0067) is intentionally absent from
  `ui.composite_codepoints` (201 cps) because every UI literal containing `g`
  is attached to a single face — e.g. `WB_Ending_Kari` `TextBlock_EndingID`
  uses `Amarante-Regular_Font` size 48 → `g` is in
  `amarante_regular`'s 16 literal codepoints. The corpus note ("composite
  covers all printable characters in UI literal strings") is imprecise
  wording; coverage is unaffected because ASCII 32–126 is required for every
  language/role and the single face resolves all 16 literal cps + ASCII.

## Changes

New files only, all helper-prefixed, no edits to owner or other helper files,
no binaries/images/raw game payloads:

- `tools/ui/p18_agent17_font_text_parity.py` — stdlib-only CLI
  (`atlas|text|captures|replay|all`, `--repo`, `--atlas-dir`, `--pages-dir`,
  `--golden-evidence`, `--fresh-evidence`, `--captures-dir`, `--replay-dir`,
  `--reference-repo`, `--out`, `--json`, `--quiet`, `--strict`). Deterministic
  machine-independent JSON output; exits 1 with `--strict` on any failed
  check.
- `tests/ui/test_p18_agent17_font_text_parity.py` — 16 unittest cases: 11 pure
  unit tests on synthetic fixtures (rounding, literal precedence, printable
  filtering, glyph schema/order/bounds rejection, packing overlap & zero-ink
  detection, coverage resolution & missing-glyph reporting, UI literal
  classification, capture evidence diffing) + 5 integration/CLI tests
  (committed repo `text`, atlas when page cache present, CLI determinism,
  captures when env evidence paths supplied, replay when env replay dir
  supplied).
- `analysis/ui/runtime/p18_agent17_font_text_parity.json` — deterministic
  evidence of the full `all` run: 38/38 checks PASS, schema
  `dgps4.ui.p18_agent17_font_text_parity/1`.
- `reports/helpers/p18-agent-17.md` — this report.

Files intentionally **not** touched: `src/ui/**`, `ui_flow_runtime.*`,
`build_p18_flow_bindings.py`, `real_flow_demo.cpp`,
`tools/ui/p18_capture_evidence.py`, `analysis/ui/runtime/p18_*`, golden
captures, `analysis/ui/runtime/p22_capture_evidence.json`, `docs/ui/p18_*.md`,
`reports/tasks/p18.md`, and helper slices of agents 7/29/40/49/59.

## Verification

Commands run (from `C:\dgps4-a17\repo` on branch `agent-17/help-p18`):

```powershell
# full deterministic evidence run (writes committed evidence JSON)
python -X utf8 tools\ui\p18_agent17_font_text_parity.py all --repo . `
  --atlas-dir analysis/fonts --pages-dir C:\dgps4-cache\analysis\fonts\atlas `
  --replay-dir C:\dgps4-cache\replay --captures-dir C:\dgps4-cache\replay\captures `
  --fresh-evidence C:\dgps4-cache\replay\p22_capture_evidence_a17.json `
  --golden-evidence C:\dgps4-cache\work\p18ref\analysis\ui\runtime\p22_capture_evidence.json `
  --out analysis\ui\runtime\p18_agent17_font_text_parity.json --quiet --strict
```

Observed: exit 0, `summary: {"all_ok": true, "checks_failed": 0,
"checks_passed": 38, "checks_total": 38}`; saved evidence 42,002 B sha256
`8eb4f86494ceead7e91f78278830d46e6a185ecd8af7b175662f04f69275c534`; a second
independent run produced byte-identical output (same sha256), and the file
contains no `C:` paths/timestamps.

```powershell
# unit + integration tests, no cache env (CI-style)
python -X utf8 tests\ui\test_p18_agent17_font_text_parity.py -v
# -> Ran 16 tests in 9.456s, OK (skipped=2: captures/replay env-gated)

# full tests with replay/capture env supplied
$env:DGPS4_P18_REPLAY_DIR='C:\dgps4-cache\replay'
$env:DGPS4_P18_GOLDEN_EVIDENCE='C:\dgps4-cache\work\p18ref\analysis\ui\runtime\p22_capture_evidence.json'
$env:DGPS4_P18_FRESH_EVIDENCE='C:\dgps4-cache\replay\p22_capture_evidence_a17.json'
$env:DGPS4_P18_CAPTURES_DIR='C:\dgps4-cache\replay\captures'
python -X utf8 tests\ui\test_p18_agent17_font_text_parity.py -v
# -> Ran 16 tests in 10.861s, OK (16/16 passed, 0 skipped)
```

Logs: `C:\dgps4-cache\replay_logs\` (`extract_textures.log`,
`font_inventory.log`, `bake_font_atlas.log`, `convert_textures.log`,
`build_game_bundle.log`, `ui_texture_index.log`, `host_configure.log`,
`host_build.log`, `dg_ui_tests.log`, `ctest.log`, `render_gnm_tests.log`,
`p22_capture.log`, `p18_agent17_tests.log`, `p18_agent17_tests_full.log`).
Fresh replay outputs: `C:\dgps4-cache\replay\` (atlas JSONs, fragment,
bundle/, captures/, p22_capture_evidence_a17.json, ui_texture_index.json,
pipeline/ mirrors of the two inventories, p18_agent17_font_text_parity*.json);
atlas pages `C:\dgps4-cache\analysis\fonts\atlas\font_atlas_000..046.r8`.

Failure encountered during development and fixed (recorded for honesty, not
left in final files): an initial tool draft had 3 failing checks on first run
(packing rect expectation counted empty glyph records as rects; single-face
size list used all face sizes instead of single-role sizes for
`mi_sans_demibold`; text-key check treated Base/None GUID-like `key` fields as
localization keys). All three were tool-side bugs, fixed and covered by tests;
final run is 38/38. No product/runtime defects were found in the replayed
artifacts beyond the observations in Findings.

## Handoff / Next steps

- **Owner agent-32:** push the flow runtime / bindings / capture tool commit to
  `origin/agent-32/p18` (still `ce45240` as of delivery). Once pushed, rerun
  on a17:
  1. `python tools\ui\p18_capture_evidence.py --run ...` to generate the owner
     golden flow frames + evidence JSON;
  2. `python tools\ui\p18_agent17_font_text_parity.py all --repo <checkout> --atlas-dir analysis/fonts --pages-dir C:\dgps4-cache\analysis\fonts\atlas --replay-dir C:\dgps4-cache\replay --golden-evidence <owner p18 golden JSON> --fresh-evidence <fresh p18 JSON> --strict`
     — the `captures` command checks golden sha256/fnv1a64 determinism
     field-by-field; alternatively use the owner's own determinism check.
  - If the owner capture tool's evidence JSON schema differs from the p22
    schema, extend `compare_capture_evidence()`/`cmd_captures()` (helper file)
    with the new frame list; do not edit owner files.
- **Integrator:** merge/cherry-pick `agent-17/help-p18` (4 new files only).
  Once the p18 branch tree is merged, `analysis/ui/runtime/p22_capture_evidence.json`
  is present at the default `--golden-evidence` path, so the captures command
  needs only `--fresh-evidence` + `--captures-dir`. `tests/ui/` has no conflict
  with existing tests; CI without cache runs 14 tests and skips the 2
  cache/env-gated ones.
- **agent-29:** canonical fresh frames/evidence are at
  `C:\dgps4-cache\replay\captures` and
  `C:\dgps4-cache\replay\p22_capture_evidence_a17.json` (29 frames, identical
  to p22 golden); the helper `captures` command can check any frame dir
  against recorded sha256s. The p02 parity residual analysis and pairing
  corrections remain agent-29's owned slice.
- **Not done / console-PENDING:** PS4 hardware/console build and GNM capture
  were not run on a17 (host x86-64 software quad/d04 capture only); owner
  flow-golden cross-check is BLOCKED on the missing push; optional full serial
  ctest rerun not performed (140/141 + standalone `dg_test_thread` pass
  recorded).

# par14 — agent-36 P14-D helper: independent spot re-check of four other parity tracks

## Summary

HELPER contribution to row **P14-D (Independent spot re-check)** on the pinned candidate
**`origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`**. Owner agent-21 already
covered P14-D with five items (movies 85/85, cross-review, shaders + boot pins,
`verify_boot_evidence`, placeholder scan) in `reports/tasks/par14.md`. To avoid rubber-stamping
and duplication, this helper independently re-ran **other tracks/rows not covered by the
owner's P14-D list**: **par10** (audio inventory), **par04** (Fam/level-data), **par08**
(story/localization), **par12** (shader manifest pins), plus a fresh **par07** cross-review on
`a520f1f1`.

Result of the deterministic script (`reports/evidence/par14/agent-36/verify_p14d_spot_agent36.py`,
JSON `spot_rechecks.json` sha256 `3dcb127366b2f259a557776fe473ca7dd7b7c5eac6c1e21e8e3437aa81c206cc`):
**28 checks — 24 PASS / 4 MISMATCH / 0 FAIL** (output sha256
`ddcbcf171908d7e054ca1ba2619b9d7563e23e4286d86341b048af454d374f6d`). Substantive findings:

- **par04, par08, par07 evidence reproduces** against the candidate and original exe (probes,
  Unicorn vectors, selector probe, story regen/semantic diff, localization counts, cross-review
  hash) including the mismatches those tracks reported (P04 M1/M5/M6, P08 stale schema + text
  casing).
- **par10 substance reproduces** (catalog OK 890 entries; original loop flags 37 vs port 33,
  4 missing SE loops) **but its committed evidence-pin hashes are not reproducible from the
  committed blobs**: the report's `pins.json` sha256 `4f444f93…` is the CRLF working-tree copy,
  not committed LF blob `78141f5e…`; 7/15 evidence pins match only after CRLF normalisation and
  3 text logs still differ by 3–7 bytes. **New discrepancy, OPEN** (evidence hygiene, not a game
  claim failure).
- **par12 substantive pins reproduce** (LF `456d857f…` 2,954 B; CRLF `8cfd506e…` 3,059 B =
  `final_delivery.shader_manifest_sha256`; 7/7 shader records). **New minor discrepancy**: the
  report cites git blob `aa35beeb…` but actual `git hash-object` is `aa35beee…` (8th hex char
  typo). Canonical `.sb` binaries were not locally available, so shader body validation against
  the PKG is **BLOCKED** here (already covered by par12 owner/agent-5 evidence on the PKG).

No production source or asset was modified. Console-side verification remains **BLOCKED /
PENDING** (no PS4 hardware run; host/static evidence only).

## Findings

### F1 — par10 (agent-53, `2a4f717e`) audio inventory + evidence-pin discrepancy

Commands on candidate `a520f1f1` worktree (`work\par14-a36-cand`):

- `python -X utf8 tools\audio\build_audio_catalog.py --check` → rc 0:
  `AUDIO_CATALOG_OK entries=890 stream=73 ondemand=817 sha256=847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92`
  (matches `data/audio/audio_catalog.json`, 532,255 B, same sha256).
- Independent loop comparison (`analysis/gameplay/extracted/audio/cues.json` 890 assets,
  666,166 B sha256 `85fbebfa17fdcd92491606c4ad59623aa232b61f1535b349238b67e29eed1964` vs
  `data/audio/audio_catalog.json` 890 entries): original `bLooping=true` **37** (31 BGM + 6 SE)
  vs port `loop=true` **33** (31 BGM + 2 SE). Mismatch = 4 SE waves:
  `se/EVE_END09_SE_NOISE`, `se/Footstep_Outside`, `se/T_PRERENDER_PAINFUL`, `se/TextType_SOUL`.
  This independently confirms **P10-A MISMATCH** in `reports/tasks/par10.md` (agent-53).
- **Discrepancy — evidence pin reproducibility** (`pins.json` as committed on
  `origin/agent-53/par10` @ `2a4f717efa73c33c1ef7ba01906f9accc400e86b`):
  - `reports/evidence/par10/pins.json`: committed LF blob 8,766 B sha256
    `78141f5ea3c95b979a66b08bb50ce1c15f74e01437453f2abfaaeab2ba72bf96`; the CRLF-normalised
    bytes hash to `4f444f9396bd80796de2ffa1c21a6bc6545b147b5f1a8bd8e86df472193272ec`,
    which is exactly the sha256 quoted in the par10 report. The quoted hash is therefore of the
    Windows worktree copy, not the committed git blob.
  - `pins.json` lists 15 `evidence_files`; verified against committed blobs: **5 exact**
    (`p20_summary_rerun.json`, `p20_trace_rerun.jsonl`, `scripts/audit_p10a.py`,
    `scripts/audit_p10cd.py`, `scripts/assemble_evidence.py`), **7 match only after LF→CRLF**
    (`p10a_audit.json`, `p10a_summary_extract.txt`, `p10cd_audit.json`, `build_audio_packs.json`,
    `convert_audio_regen.json`, `verify_audio_stats.txt`, `p20_check_golden_rerun.json`),
    **3 still differ after CRLF normalisation** (`p10b_host_av.txt` declared 2,827 B
    `220b1203…` / blob 2,732 B `b8ff4cdc…` / CRLF 2,830 B `1949d56d…`;
    `pipeline_outputs.txt` declared 3,139 B `4abb2fae…` / blob 3,104 B `06564d56…` / CRLF
    3,142 B `d8b5039d…`; `test_outputs.txt` declared 5,955 B `ffcd483f…` / blob 5,808 B
    `14b9284a…` / CRLF 5,962 B `c06cf4ec…`). Likely regenerated/trimmed after `pins.json`
    was assembled.
  - Report-pinned `p20_trace_rerun.jsonl` (99,258 B sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`)
    **does** match exactly.
  - Status: **OPEN (evidence hygiene, par10 / docs)** — no effect on the reproduced audio counts;
    fix by generating `pins.json` from committed LF blobs (or pinning CRLF-normalised hashes) and
    re-assembling the three text logs.

### F2 — par04 (agent-27, `341db385`) — all re-run results reproduce the report

Candidate `a520f1f1`, original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`:

| Check | Command | Result |
|---|---|---|
| Static probe | `python tools\rev\p87_agent11_level_cost_probe.py --check` | rc 0, `CHECK OK`; `functions=13 instructions=553 getrerollcost_e8_callers=1 getrerollcost_e9_tail_jumpers=0 getrerollcost_abs64_refs=0 wrapper_abs64_refs=2 checks=16 sha256=f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572 bytes=101826` — matches report |
| Stale pin (conformance) | `python tools\gameplay\p87_fam_level_conformance.py` | rc 1 expected: `expected a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c, got 51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e` on `data/gameplay/levels.json` (31,352 B) — P04 M1 reproduced |
| Stale pin (vectors) | `python tools\gameplay\p87_agent43_level_state_vectors.py` | rc 1, same `51dc316c… != a5c8bc3e…` pin mismatch |
| Non-native harness | `python tools\gameplay\p87_agent41_verify.py --no-native` | rc 0, `check_calls=7 equal_assertions=118 failed_checks=0` (report's 9/140 is the built native harness; non-native mode is a subset) |
| Real-exe Unicorn | `python tools\rev\p87_agent39_level_cost_native.py --exe <original exe>` | rc 0, `CHECK OK`: `levels=5 rounds=111 vectors=875 mismatches=0` (cost_scaler=26, free_reroll_accessor=6, get_current_fam_alcohol_max=279, get_current_fam_table_level=11, get_fam_rule_change_cost=47, get_reroll_base_cost=146, get_reroll_cost=44, get_round_cost_base=158, get_round_data=158) sha256 `8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515` bytes=258555 — matches report (uncertainty: tool docstring says it checks committed vectors while running the native bodies; rc 0 with 875/0) |
| Level-selector probe | `python par04_agent27_original_level_selector_probe.py --exe <exe> --candidate . --out a27_selector_probe.json` (script from `origin/agent-27/par04:tools/rev/...`) | rc 0; 6/6 original checks PASS (exe sha, cdo defaults, property offsets, selector random-pair flow+cost, predicate overlap, single-change cost); 5 candidate mismatch findings C1–C5 (selector random-pair branch, pair-percent default 70 vs 100, generator model, a59 vector expectation, session header defaults); JSON 29,238 B sha256 `a30a2947988b78e3c169a0fe24566d05ffa663b83f4510746c778a14fb8e6ddc` — matches report and confirms P04-E M5/M6 OPEN |

No new discrepancy in par04.

### F3 — par08 (agent-26, `c7af6d67`) — story/localization reproduced; one wording clarification

- Candidate file pins (8/8 sha256 match report):
  `analysis/gameplay/event_scripts.json` `8ddfa40b…` (4,889,228 B);
  `event_scripts_decoded.json` `4033434e…` (3,447,156 B);
  `event_command_schema.json` `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`
  (689,679 B); `story_bundle.json` `07185bc0…` (3,475,630 B);
  `data/localization/localization.json` `ce6fbc26…` (1,489,004 B);
  `data/localization/index.json` `476c8019…` (24,281 B);
  `data/gameplay/text.json` `fdbfbb21c193823472b4d1da4310ccfa7744bb2154ffcdcc882b3ecec7f5600c`
  (1,500,726 B); `data/gameplay/levels.json` `51dc316c…` (31,352 B).
- Independent counts: decoded assets 126, total exports 6,547, non-root exports 6,421,
  properties 6,541; raw extracted `event_scripts/*.json` 127 assets of which 126
  `CBS_ScriptAsset` scripts (the 127th is the related `BP_EventScriptCommand_Camera_…` asset);
  localization entries 1,447, languages 15, values 21,705, chars 863,185.
- `python tools\assets\compile_story.py --check` → rc 1, output lists **two** file mismatches:
  `story_bundle.json` (expected 3,475,630 B `1292aaaa…`, got `07185bc0…`) and
  `story_index.json` (expected 262,850 B `b90cff5c…`, got `b587603b…`). The report's phrase
  "fails rc=1 on that single hash" refers to the root cause, not the tool's two-line output:
  regenerating to temp with default filenames gives rc 0, bundle
  `1292aaaacbbabaf3e603d487d46e1733ceef5126f79f1679a396d8a8879f8257` (3,475,630 B), index
  `b90cff5c3375bf5ba866f3840e73c236c0176d93fbc6d0fade897971c6e59d4a` (262,850 B), fragment
  `fff14f14cae0b33b1b7161e15e5513f711909276b171a288a414fa7bb0afd3ce` (629 B). Recursive
  semantic diff committed vs regenerated bundle is exactly one path:
  `/source/command_schema_sha256` `553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`
  → `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`. **P08-A stale-hash
  MISMATCH confirmed (OPEN).**
- `python tools\assets\compile_localization.py --check` → rc 0 (`ce6fbc26…`, `476c8019…`,
  `d3033aea…`); `python tools\text\verify_localization_extracts.py` → rc 0, 10 artifacts,
  `21705 records, 1447 keys, 15 languages, 863185 chars, 3023 glyph codepoints`, 48 fonts /
  302,905 cmap, 49 locres / 863,621 entries, 21 refs;
  `python tools\parity\p20_build_av_cue_table.py --check` → rc 0, `5c38fa85…` 25,213 B.
- Independent `data/gameplay/text.json` System table check: 33 entries, all 33 keys differ from
  original `analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json` because port
  languages are lowercase (`zh-hans`, `zh-hant`, `pt-br` vs original `zh-Hans`, `zh-Hant`,
  `pt-BR`): 99 `(key,lang)` lookups missing (`33 × 3`), 0 differences after case-normalising
  language tags. **P08-B MISMATCH confirmed (OPEN).**

### F4 — par12 (agent-47, `dc0310e6`) shader manifest pins + report typo

- `reports/evidence/p92/shader-manifest.json` and
  `reports/evidence/p92-agent54/final/shader-manifest.json` are identical: 2,954 B LF, sha256
  `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`; CRLF conversion is
  3,059 B, sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` = value of
  `shader_manifest_sha256` in `reports/evidence/p93/final_delivery.json` (2,331 B sha256
  `4bdaa760aa33062f362061b4599c3cce8b50b00b70cb47b1ff0be5024092620a`). All 7 shader records
  match report: `clear.frag.sb` be391a2b, `dg_2d.frag.sb` 411de9fa, `dg_2d.vert.sb` 7a93aa8f,
  `dg_scene3d.frag.sb` 3bde9545, `dg_scene3d.vert.sb` 78423400, `tri_static.frag.sb` a85b5ac8,
  `tri_static.vert.sb` dbc2c7f4.
- **New minor discrepancy**: par12 report says git blob `aa35beeb…`; actual
  `git hash-object` (and SHA-1 blob computation) is
  `aa35beeebebe04d46a52792973b3bd05d1489f1f` (`aa35beee…`). Single hex-digit citation typo only;
  content sha256 and CRLF hashes are correct. Status: **OPEN (report citation typo, par12)**.
- Canonical `.sb` binaries / PKG extraction are not present on this RDP; validating the 7 `.sb`
  bodies against the canonical package was not re-run here — **BLOCKED** on this host (already
  covered by par12 owner and par14 owner/agent-5 PKG evidence).

### F5 — par07 cross-review on `a520f1f1` — reproduced

`python -X utf8 tools\gameplay\p95_agent1_original_crossreview.py --root . --exe <original exe>
--json-out reports\evidence\par14\agent-36\par07_crossreview_a520f1f1.json` → rc 0, 16 checks
**14 PASS / 2 WARN / 0 FAIL**, verdict PASS; JSON 6,124 B sha256
`11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab` — identical to the owner's
run on `2c594d42` and to my P07-E helper reproduction (`agent-36/help-par07` @ `96135b7c`,
`analysis/parity/par07_agent36/`). Warnings remain
`code.level_advance_and_rule_change_cost_wiring` and `code.reroll_cost_rule_multiplier_layer`
(see my `reports/helpers/par07-agent-36.md`: WARN1 confirmed OPEN; WARN2 refined — native
priceScale `+0x39c` is a `BCS_MainGameSubsystem` field written only as 1.0f by ctor/reset;
session `fam_session_spend_cost` x2/x3 stacking is unbacked).

## Changes

Added only helper evidence/report files on `agent-36/help-par14` (no product source or asset
changes):

- `reports/evidence/par14/agent-36/verify_p14d_spot_agent36.py` — deterministic 28-check script:
  re-runs par10 catalog/inventory + pin audit from git, par04 probes/vectors/Unicorn/selector,
  par08 story/localization/text checks, par12 manifest pins, with `--skip-heavy` option.
- `reports/evidence/par14/agent-36/verify_output.txt` — full script output (sha256
  `ddcbcf171908d7e054ca1ba2619b9d7563e23e4286d86341b048af454d374f6d`, 4,395 B).
- `reports/evidence/par14/agent-36/spot_rechecks.json` — structured results (sha256
  `3dcb127366b2f259a557776fe473ca7dd7b7c5eac6c1e21e8e3437aa81c206cc`): 28 checks, 24 PASS /
  4 MISMATCH / 0 FAIL.
- `reports/evidence/par14/agent-36/par07_crossreview_a520f1f1.json` + `.log` — par07
  cross-review reproduction (JSON sha256 `11c9fa0b…`).
- `reports/helpers/par14-agent-36.md` — this report.

## Verification

Environment: Windows `C:\dgps4-a36`; Python 3.12.10; pefile 2024.8.26 and unicorn 2.1.4
installed with pip for the par04 probes; capstone 5.0.9 present. Candidate worktree
`C:\dgps4-a36\work\par14-a36-cand` detached at
`a520f1f10b4615923f5560f90e2937974afea171` (clean). Original exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Main commands:

```text
python reports\evidence\par14\agent-36\verify_p14d_spot_agent36.py ^
  --candidate C:\dgps4-a36\work\par14-a36-cand ^
  --repo C:\dgps4-a36\repo ^
  --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe ^
  --json-out spot_rechecks.json > verify_output.txt 2>&1
  -> exit 0; SUMMARY: 28 checks, PASS=24 MISMATCH=4 FAIL=0
```

Independent ad-hoc commands also run during the audit (outputs folded into the script):
`git hash-object reports/evidence/p92/shader-manifest.json` →
`aa35beeebebe04d46a52792973b3bd05d1489f1f`; `Get-FileHash ...Win64-Shipping.exe -Algorithm SHA256`
→ `9C657B78…A082`; direct Python loop/inventory and text-table comparisons. Git refs pinned:
`origin/agent-53/par10` `2a4f717efa73c33c1ef7ba01906f9accc400e86b`, `origin/agent-27/par04`
`341db3859be049005a444b928a0fe8a05f914768`, `origin/agent-26/par08`
`c7af6d672354c42e0c58afc665ce947c6e4fc3f5`, `origin/agent-47/par12`
`dc0310e68349bc7c76f67dde4b53b9b5360329fa`, `origin/agent-2/p95`
`a520f1f10b4615923f5560f90e2937974afea171`.

Console verification: **BLOCKED / PENDING** (no PS4 hardware run in this helper pass).

## Handoff / Next steps

1. **par14 owner (agent-21)**: incorporate as a second independent P14-D pass; it adds four
   track/row re-checks (par10, par04, par08, par12) distinct from the owner's five items. The
   owner's P14-D verdict stands; add the par10 evidence-pin discrepancy and par12 git-blob typo
   to the ledger as evidence-hygiene notes (not product blockers).
2. **par10 owner (agent-53) / docs**: regenerate `pins.json` from committed LF blobs (or use
   CRLF-normalised hashes and state the convention), and reconcile the 3 residual text logs
   (`p10b_host_av.txt`, `pipeline_outputs.txt`, `test_outputs.txt`); the audio loop mismatch
   (4 SE loops) itself remains OPEN as already reported.
3. **par12 owner (agent-47)**: fix report citation `aa35beeb…` → `aa35beee…`; shader manifest
   content/pins otherwise verified. Canonical `.sb` binary validation stays covered by the
   PKG-side evidence (not re-run here — BLOCKED without extraction).
4. **par04 owner (agent-27) / fix07**: M1 stale levels pin (`a5c8bc3e…` vs actual `51dc316c…`)
   and M5/M6 (pair-percent 70 vs 100, selector random-pair flow) remain OPEN; reproduced
   independently. **par08 owner (agent-26)**: stale story `command_schema_sha256` and `text.json`
   System language-casing mismatches remain OPEN; reproduced independently.
5. **Console**: all PS4 hardware parity claims remain **BLOCKED / PENDING**; no console PASS is
   claimed by this helper work.

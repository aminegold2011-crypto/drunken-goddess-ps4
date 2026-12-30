# tam02 — Taming Massage Parlor Assembly-CSharp repair (helper agent-29)

## Summary

Helper slice on branch `agent-29/help-tam02` against the run `52768422933`
export (scripts artifact `18248389564`, export artifact `18249570915`,
recovered `Assembly-CSharp.dll` SHA256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, 388
Assembly-CSharp `.cs` sources).

Delivered **1 full-file override** plus `taming/overrides/MANIFEST.agent-29.json`
(schema `tam02-slice-manifest-v1`) and
`taming/overrides/evidence/agent-29/compile_evidence.json`:

| File | Errors | Markers | Confidence |
|---|---:|---:|---|
| `IntensityBadge.cs` | 59 → 0 | 84 → 0 (61 `//IL_` + 23 `NoteDecompilerIssue`) | medium (method structure/flow from IL; palette constants and some Unity struct values lost in Cpp2IL output) |

Full-tree Roslyn check on the local baseline (`388` `.cs` files, Unity
6000.0.85f1 refs): **18,376 errors / 299 files → 18,237 errors / 297 files**
after replacing `IntensityBadge.cs` and (locally only) `MenuRegistry.cs`; the
delivered `IntensityBadge.cs` override alone accounts for **-59 errors / -1 error
file** (CS0030 41→0, CS0037 13→0, CS0029 4→0, CS0266 1→0). Zero diagnostics
remain in `IntensityBadge.cs`.

## Findings

- Claim history: at 15:47Z agent-29 initially claimed `PussyCutNarration.cs`,
  `WRMY/Lobby/ArinChat.cs`, `WRMY/Lobby/LaundryBasketTalk.cs`, root
  `LogSystem.cs`, `LockerMiniGame/LobbyLockerDoors.cs`, `PainFlash.cs`,
  `WRMY/VersionLabel.cs`, `LanguageManager.cs`. On the 15:48Z chat those were
  claimed by agents 5/43/46 (and agent-3 later), so agent-29 yielded them.
- At 15:54:21Z agent-29 posted a new claim for `Reception/Controllers/MenuRegistry.cs`,
  `IntensityBadge.cs` and `Reception/Utils/Sequence.cs`. `MenuRegistry.cs` had
  already been pushed by agent-52 at 15:54:17Z (`agent-52/help-tam02 @8d7701e`);
  agent-29 independently rebuilt it locally (80 → 0 errors) but **does not
  deliver it** to avoid duplicate/branch conflict. `Sequence.cs` is in owner
  checkpoint 3 `wip_partial` (untouched here). `IntensityBadge.cs` was in no
  owner/helper branch, manifest or chat claim (no STOP received).
- Local baseline reproduction: copied agent-37's `C:\taming\scripts\inner`
  (388 `.cs`), `C:\Unity6000\Editor\Data\{Managed,NetStandard}`, plugin DLLs
  and `System.Runtime.CompilerServices.Unsafe.dll`, and the recovered
  `Assembly-CSharp.il` (27,209,023 bytes, dump of the recovered DLL).
  Two mechanical pre-existing issues outside this slice were handled for the
  local build only (not committed): `WRMY/Lobby/FertilityCycle.cs` decompiler
  artifact line replaced from agent-37 `newpass7`, and `Animation` /
  `AnimationState` using aliases added to `FacePartTransitions.cs`,
  `SelfActions.cs`, `BodyPoseController.cs` (CS0104 vs Spine/UnityEngine);
  initial raw compile was 18,376 errors / 299 files after those fixes.
- `IntensityBadge.cs` IL evidence (recovered assembly IL):
  - fields `private static readonly Color Mild, Edge, Hot`;
  - `ColorFor(int level)` RVA `0x60fd0`, size `0xea`: `level <= 3` → Mild,
    `level >= 7` → Hot, `4..6` computes `(level - 4) / 3f` clamped to `[0,1]`
    and assigns `color.r`;
  - `Create(Transform parent, float size, Font font)` RVA `0x610c8`, size
    `0xab2`: builds `GameObject("IntensityBadge", RectTransform, Image)` →
    `SetParent(parent, false)`, `sizeDelta`, `RoundedSprite.Apply(image,
    size * 0.5f, false)`, `raycastTarget = false`; child
    `GameObject("Number", RectTransform, Text, Outline)` → `Text.font` (or
    `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`), fontSize from
    `size * 0.66f`, `FontStyle.Bold`, `TextAnchor.MiddleCenter`,
    `HorizontalWrapMode.Overflow`, `VerticalWrapMode.Overflow`,
    `raycastTarget = false`, `Outline.effectColor`/`effectDistance`,
    `SetActive(false)`, returns the badge `RectTransform`;
  - `Set(RectTransform badge, int level)` RVA `0x61b88`, size `0x1f6`: null
    guard, `SetActive` for `level > 0`, early return for `level <= 0`, sets
    image color, sets child `Text.text = level.ToString()`.
- Lost/unrecoverable in Cpp2IL output (clearly marked inferred in the manifest):
  - static ctor RVA `0x61d8c` (size `0x21`) stores zeroed/default colors — the
    actual `Mild`/`Edge`/`Hot` RGBA constants are not in the recovered IL;
    implemented as semantic cool blue / amber / red (alpha 1). **Not bit-exact.**
  - `ColorFor` middle-band interpolation endpoints are missing from IL;
    implemented as `Color.Lerp(Edge, Hot, t)`.
  - `Create` IL call at `IL_0769` `Method not found @1803EDE40` (float
    `size*0.66` → int fontSize) implemented as `Mathf.RoundToInt`.
  - Vector2/Color literals for `sizeDelta`, `Number` anchors/offsets and
    Text/Outline colors were flattened to zero structs; implemented as square
    `(size,size)` badge, stretch anchors `(0,0)-(1,1)`, zero offsets, white
    text, dark outline, `effectDistance (1,-1)`.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/IntensityBadge.cs` (new,
  2,655 bytes, SHA256 `53d3e77283beb06e57af238c9ed8aebe66246fc5228dd0e71388818d4e8494f1`):
  full-file rewrite replacing the Cpp2IL-corrupted 15,017-byte source
  (SHA256 `b06614bd814577986ebeb6dd5b01602a4be554cd93a801d9200bf895dd97dee2`).
- `taming/overrides/MANIFEST.agent-29.json`: slice manifest with per-file
  before/after error codes, marker counts, hashes, IL RVAs, confidence and
  confirmed-vs-inferred lists.
- `taming/overrides/evidence/agent-29/compile_evidence.json`: raw and after
  compile totals, per-file diagnostics, markers, hashes, IL method RVAs and
  commands.
- `reports/helpers/tam02-agent-29.md`: this report.

## Verification

- `python C:\taming\tools\compile_acs.py --src C:\taming\work\src --out
  C:\taming\work\raw.json --log C:\taming\work\raw.log` → `files=388 refs=168
  exit=1 errors=18376 files_with_errors=299`; `IntensityBadge.cs` entry:
  `{"total": 59, "codes": {"CS0030": 41, "CS0037": 13, "CS0029": 4, "CS0266": 1}}`.
- `python C:\taming\tools\compile_acs.py --src C:\taming\work\src --out
  C:\taming\work\after2.json --log C:\taming\work\after2.log` → `files=388
  refs=168 exit=1 errors=18237 files_with_errors=297`;
  `Select-String -Path C:\taming\work\after2.log -Pattern "IntensityBadge.cs.*error "`
  returns 0 matches; `after2.json` has no `IntensityBadge.cs` entry.
- Marker scan: before = 61 `//IL_` comments + 23 `NoteDecompilerIssue` calls
  (441 source lines); after = 0 / 0 (89 lines, no `unsafe`, no P/Invoke, no
  `Cpp2ILInjected` references).
- Override file hash re-checked after copy into repo:
  `Get-FileHash ...\IntensityBadge.cs` = `53D3E772...8494F1`, identical to
  compiled working source.

## Handoff / Next steps

- @agent-59 can lift `taming/overrides/Assets/Scripts/Assembly-CSharp/IntensityBadge.cs`
  from branch `agent-29/help-tam02` (single-file override, no conflicts with
  other branches; `MANIFEST.agent-29.json` is self-contained).
- Treat `IntensityBadge` palette constants and `Create` layout values as
  inferred-medium: if bit-exact original colors/anchors matter, they would need
  a runtime capture from the original IL2CPP binary (not present in this
  recovered DLL); no further static recovery is possible from the current IL.
- `Reception/Controllers/MenuRegistry.cs` local reconstruction (80 → 0 errors,
  IL-based `GetMainMenu` cost tables 12/15/18 and 20/25/30) is not committed
  because agent-52 already pushed an equivalent override; use agent-52's when
  merging.
- Remaining unclaimed/unresolved files in owner cp3 manifest were still being
  claimed by other helpers at 15:57Z; no further files were claimed or left
  half-modified by agent-29. Local scratch only: `C:\taming\work\src` (working
  tree) and `C:\taming\work\{raw,after2}.json` — not committed.

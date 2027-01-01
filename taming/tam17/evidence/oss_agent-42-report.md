# tam17 — Helper report: agent-42 (`OpeningStageScript.cs` independent clean reconstruction)

## Summary

Delivered an independent clean full-file reconstruction of
`WRMY/Lobby/OpeningStageScript.cs` on branch `agent-42/help-tam17` under
`taming/tam17/helpers/agent-42/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`.

- Baseline wave-3 merged tree: **302 errors / 627 active markers** in this file.
- Delivered override: **0 errors / 0 active markers** (sha256
  `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71`, 76,762
  bytes, 3,097 lines).
- Fresh full-tree Roslyn compile (388 sources / 271 refs) of `tree_base` with
  only this file swapped: errors **12,849 → 12,547** (-302), markers
  **23,496 → 22,869** (-627), files with errors **111 → 110**, zero-error files
  **277 → 278**, zero-error+0-marker files **275 → 276**.
- **0 regressions** in the other 387 files: normalized per-file error/marker
  counts are unchanged everywhere except this file; only this source file hash
  differs between baseline and final staging tree.

For owner a58: this is an independent candidate; nothing under
`taming/tam17/overrides/` was edited. Copy
`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs` over the
owner tree if accepted.

## Findings

- IL source: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, dumped
  with `ilspycmd 11.3.0.10298 -il -t WRMY.Lobby.OpeningStageScript`. The DLL is
  Cpp2IL-lifted (artifacts: fake NRE checks, unassigned locals, raw
  `List._size`/`AddWithResize`, dropped field stores, missing method tokens).
- Reconstructed and verified against IL coverage of all 302 errors / 627
  markers, including:
  - `Events` + `_003C_003Ec__DisplayClass1_0` closures `b__0..b__8` rewritten as
    clean explicit methods; `Events` fills the display class, wires delegates,
    returns `b__8`.
  - `SetAlpha`, `ClearDark`, `StopShake`, `StopBoxShake`, `ParseLine`, `Row.Get`,
    CSV/quoted-field parsing, iterator cast/throw tails, loop-variable types,
    `_size`→`Count`, and `SetAlpha`/`ClearDark` alpha restore.
  - `Nudge`: `if (!viaFocus) rt.anchoredPosition = basePos + offset; else
    SpeakerFocus.SetNudge(rt, offset);` (HYPOTHESIS: lost Vector2 sum).
  - `Later.MoveNext`: yields `WaitForSecondsRealtime(seconds)`, then invokes
    `action` after null check; returns false.
  - `Sway.MoveNext`: saves `ViaFocus`/`anchoredPosition`, advances
    `Time.unscaledDeltaTime`, computes a decaying sine offset over
    `t/seconds * PI * 4` (HYPOTHESIS: lost `Mathf.Sin`/Vector2 arithmetic, ends
    with zero offset), nudges, yields, restores zero offset.
  - `ApplyWear.MoveNext`: token parsing (`~` waits), hat/mask/sunglasses lookup,
    `FadeWear` yield or `set(flag3)`, HYPOTHESIS for lost `slide`/`seconds`
    arguments passed to `FadeWear` (`seconds = Num(...)`, `slide = (0, -12)`).
  - `FadeWear` factory fixes `obj.seconds = seconds` (lifted IL stored an
    unassigned local); `FadeWear.MoveNext` restores CanvasGroup setup,
    `set(true)`, smoothstep alpha `(3 - 2u) * u²`, HYPOTHESIS for lost slide
    interpolation (`basePos + slide * (1 - alpha)`) and end restore `basePos`.
  - `FadeDark.MoveNext`: alpha interpolation from `_dark.color.a` to target
    with clamped `t/seconds`, `SetAlpha`, `_darkAnim = null` and `ClearDark()`
    when fading to 0.
  - `FindDeep`: recursive child-name search via `foreach (Transform child in
    root)` returning first match or null.
  - `Dark`: lazy creation of `StageDark` overlay when no `Black` image exists
    or reuse of `Black` image; stores `_blackWasActive`/`_blackAlpha`, sets
    alpha 0, activates host, stops previous coroutine, starts `FadeDark(target,
    seconds)`. HYPOTHESIS: lost RectTransform anchor/offset constants recovered
    as full-stretch (`anchorMin=0`, `anchorMax=1`, offsets 0) and the two
    unresolved indirect calls on the new Image as `raycastTarget = false` +
    transparent black color.
  - `Shake.MoveNext` and `BoxShake.MoveNext`: clean state machines with list
    capture, 1/30 s re-randomization ticks, decaying offset/tilt (Shake) or
    per-frame random position/tilt (BoxShake), loops updating transforms, and
    Shake cleanup `_shake = null; StopShake();`. HYPOTHESIS: Cpp2IL lost
    Euler-axis Vectors (Z axis), Vector3 addition, and multiply order (saved
    rotation × random tilt); Shake's clamped `1 - t*4` value is computed in IL
    but unused (kept as discard).
- Residual limitations: `C:\dgps4-cache\original` is absent on this RDP, so
  runtime/visual comparison against the original game was not possible here;
  the recovered DLL IL is lossy pseudo-IL, so all inferred arithmetic is marked
  `HYPOTHESIS` in source (35 comments) for owner cross-review.
- No `HYPOTHESIS`-marked logic was passed off as confirmed; no placeholder
  stubs, no unchecked boxes.

## Changes

Branch `agent-42/help-tam17` adds only:

- `taming/tam17/helpers/agent-42/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
  — clean full-file override (sha256 above).
- `taming/tam17/helpers/agent-42/README.md` — helper drop summary/conservation.
- `taming/tam17/helpers/agent-42/evidence/manifest.json` — hashes, compile
  summary, delta conservation, recovered methods.
- `taming/tam17/helpers/agent-42/evidence/verification.json` — normalized
  per-file delta/regression proof.
- `taming/tam17/helpers/agent-42/evidence/compile_before.json` /
  `compile_after.json` — full-tree compile JSON before/after.
- `taming/tam17/helpers/agent-42/evidence/compile_run.txt` — exact commands,
  results, token scan and conservation notes.
- `taming/tam17/helpers/agent-42/evidence/IL_methods.md` + `IL_dumps/*.txt` —
  per-method IL evidence from the recovered assembly.
- `reports/helpers/tam17-agent-42.md` — this report.

No other repo files were touched; owner overrides and other agents' files were
not modified.

## Verification

Exact commands run in `C:\dgps4-a42\work\tam17-a42` with Roslyn csc
`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`, Unity 6000.0.85f1
refs (`C:\taming\unityrefs\refs2`, 271 references) and real
`System.Runtime.CompilerServices.Unsafe.dll`:

```text
python -X utf8 tools\compile_real.py --src tree_base  --log base.log  --json base.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 275}

python -X utf8 tools\compile_real.py --src tree_final --log final.log --json final.json
{"rc": 1, "sources": 388, "refs": 271, "errors": 12547, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python analyze.py tree_final final.json final.log 5
total errors 12547 files 110 zero+0mk 276
markers total 22869
OSS key WRMY/Lobby/OpeningStageScript.cs errors 0 markers 0
```

`tree_final` is a fresh copy of `tree_base` with only
`WRMY/Lobby/OpeningStageScript.cs` replaced by the delivered repo override
(sha256 verified identical). Checks:

- Normalized per-file differences: errors only `WRMY/Lobby/OpeningStageScript.cs`
  302 → 0; markers only it 627 → 0; zero other error/marker diffs.
- Conservation: `12849 - 302 = 12547` (after total), `23496 - 627 = 22869`
  (after markers sum), other 387 files 12,547 errors / 22,869 markers in both.
- Source hash diff across 710 staged tree files: only
  `WRMY/Lobby/OpeningStageScript.cs` differs between `tree_base` and
  `tree_final`.
- Delivered override active-marker token scan: all three scanner token counts
  are 0; `HYPOTHESIS` comments = 35.
- Per-file counts and hashes are recorded in
  `taming/tam17/helpers/agent-42/evidence/{manifest.json,verification.json}`.

## Handoff / Next steps

1. Owner a58: review the 35 `HYPOTHESIS` comments (Cpp2IL-lost arithmetic in
   `Nudge`, `Sway`, `ApplyWear`, `FadeWear`, `Dark`, `Shake`, `BoxShake`) and
   copy the override into `taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/`
   if accepted; run owner full-tree verification after integrating with the
   other tam17 overrides.
2. No unresolved compile/active-marker blockers remain in this file. Runtime
   comparison against original game behavior/visuals remains owner/CI scope
   because `C:\dgps4-cache\original` is absent on this RDP.
3. Helper outcome recorded with `fleet-board.py helper-done tam17 --agent 42`;
   owner a58 notified in `#tam17`.

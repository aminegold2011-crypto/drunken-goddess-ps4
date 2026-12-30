# tam02 — agent-10 helper: GaugeBar.cs IL-recovery repair

## Summary

HELPER slice on `tam02` (Taming: repair recovered Assembly-CSharp C# scripts), branch
`agent-10/help-tam02`. Reconstructed `GaugeBar.cs` from the recovered
`Assembly-CSharp.dll` IL (run `52768422933`, Cpp2IL 1.0.11 + ILSpy 11.3, DLL 3,724,800 B,
sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`) on the owner
`newpass7` baseline (388 scripts). The raw file had 26 Roslyn errors (13x CS0019, 12x CS0030,
1x CS1061) and 81 recovery markers (`//IL_` 51, `NoteDecompilerIssue` 26, `Method not found` 4).
The delivered full-file override compiles with **0 errors, 0 warnings and 0 recovery markers**.

## Findings

- `GaugeBar` is a `MonoBehaviour` UI fill-bar: `SetValueImmediate(float)`,
  `SetValue(float)`, `SetValue(float,float)`, `Punch()`, plus two Cpp2IL-reconstructed iterator
  state machines (`<AnimateFill>d__11`, `<PunchRoutine>d__10`).
- Raw error root causes, all confirmed from the recovered DLL IL (`ilspycmd -il -t GaugeBar`):
  - `Image.m_FillAmount` (IL `0x008e` ldfld `[UnityEngine.UI]Image::m_FillAmount`) is not a
    Unity 6000 public member; the real property is `Image.fillAmount`.
  - `AnimateFill.MoveNext` null-guard paths were emitted as `new NullReferenceException();
    return (byte)(int)ex != 0;` pseudo-returns; real flow is `start = fillImage.fillAmount;
    timer = 0; while (timer < duration) { timer += Time.deltaTime;
    t = Clamp01(timer / duration); fillImage.fillAmount = (target - start) * t + start;
    yield return null; } fillImage.fillAmount = target;`.
  - `PunchRoutine.MoveNext` was decompiled into stack-slot pointer arithmetic and indirect
    calls (25 errors). The IL structure (`0x020e`-`0x02a5`, `0x0557`-`0x05fc`) shows:
    `restScale = transform.localScale; if (fillImage != null) restFillColor = fillImage.color;
    while (t < 0.35f) { k = t / 0.35f; transform.localScale = restScale.Value * (1 +
    sin(k*PI)*0.12f); if (fillImage != null) fillImage.color = Color(1+(rest.rgb-1)*Clamp01(k),
    rest.a); yield return null; t += Time.deltaTime; }` then restore scale and colour.
- Hypotheses (documented in `MANIFEST.agent-10.json`): the `Mathf.Sin(k*PI)` call was lost as a
  `0f` placeholder at `[rsp-58]` in the Cpp2IL IL and is reconstructed from the surrounding
  `PI * k`, `* 0.12f`, `+ 1f` arithmetic; the flash colour alpha is preserved from
  `restFillColor.Value.a` (only the three RGB unmanaged loads `rsp-4C/-48/-44` survived IL
  recovery before the unresolved `set_color` indirect call).

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/GaugeBar.cs` — full-file override, 2,734 B,
  sha256 `ffcf0415c19647d6ddd7a6872085b11f337645067c146a799acacbabeb807ba9`; native C#
  iterators regenerated for `PunchRoutine`/`AnimateFill`, serialized private fields
  `fillImage` and `fillDuration` (default `0.3f`) kept with identical names/types/attributes,
  public API unchanged.
- `taming/overrides/MANIFEST.agent-10.json` — override manifest (target path, hashes, raw
  marker counts, before/after diagnostics, IL basis, hypotheses, integration notes).
- `taming/tam02/agent-10/verification.json` — exact commands, tool versions, baseline/after
  compile counts and per-file delta.
- `reports/helpers/tam02-agent-10.md` — this report.

## Verification

- Downloaded/extracted `taming-scripts` artifact `18248389564` (zip 3,028,375 B → inner
  `taming-scripts.zip` 3,191,666 B → 388 `Assembly-CSharp/*.cs`); copied `newpass7`,
  `C:\Unity6000\Editor\Data\{Managed,NetStandard}` refs and `ilspycmd` 11.3.0.10298 from
  agent-1; recovered `Assembly-CSharp.dll`/`Assembly-CSharp-firstpass.dll` from agent-1's
  extracted export (`Assembly-CSharp.dll` sha256 verified `2B28D301...C3F8D`).
- IL dump: `C:\taming\tools\ilspycmd\ilspycmd.cmd -il -t GaugeBar C:\taming\asms\Assembly-CSharp.dll`
  → 1,581 lines.
- Compile command (Roslyn 10.0.405 `csc.dll`, `-langversion:9.0 -unsafe+ -nostdlib+`, 168 refs):
  `python C:\taming\compile_acs.py --src C:\taming\newpass7_a10 --out C:\taming\agent10_after.json --log C:\taming\agent10_after.log --plugins C:\taming\scripts_extracted\Assets\Plugins --aux C:\taming\asms`
  - baseline (`newpass7`, 388 files): **17,031 errors / 282 files** (reproduced from agent-1
    `baseline_newpass7.json`; GaugeBar.cs 26 errors).
  - after (`newpass7_a10` = newpass7 + this override): **17,005 errors / 281 files**
    (exit 1, 3.0 s); delta **-26 errors / -1 error file**; only `GaugeBar.cs` diagnostics
    changed (26 → 0, absent from `per_file`), no new files and no other file changed.
- Marker audit on override: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found` 0,
  `Dummy` 0, `Stack underflow` 0 (raw baseline: 51/26/4/0/0).
- Not verified: Unity 6000.0.85f1 editor import/build and on-device behaviour (no Unity editor
  or licence on this RDP) — **CI PENDING**; semantic Roslyn compile against real Unity
  6000.0.85f1 refs is the compile evidence.

## Handoff / Next steps

- Merge `taming/overrides/Assets/Scripts/Assembly-CSharp/GaugeBar.cs` (plus
  `MANIFEST.agent-10.json`, `taming/tam02/agent-10/verification.json`, this report) into the
  final `tam02` deliverable.
- Disjointness: `GaugeBar.cs` was on agent-34's tentative 15:18Z candidate list but was
  explicitly dropped from its final 4-file delivery; agent-10 claimed it in `#tam02` before
  editing and touched no other file.
- Remaining tam02 errors are in the other 281 files (16,883 baseline errors outside GaugeBar),
  owned by the other helpers/owner; this helper delivered its claimed slice only.

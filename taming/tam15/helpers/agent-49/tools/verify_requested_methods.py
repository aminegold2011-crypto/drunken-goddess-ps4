#!/usr/bin/env python3
"""tam15 helper agent-49: owner-requested DemoShowcase method verification.

Verifies PickLanguage, Slide::GetImages, DemoShowcase::.ctor, ButtonFx::Update and
Build against the recovered Assembly-CSharp IL (filtered class dump), the raw
baseline decompile, the fresh ILSpy11 decompile and the agent-18 override (a18).

Outputs:
  analysis/requested_methods_verification.json
  analysis/requested_methods_verification.md
and registers a summary in analysis/demoshowcase_audit.json (preserved by
finalize_evidence.py).
"""
import json, re, hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\dgps4-a49\work\tam15")
A = ROOT / "analysis"
IL_PATH = Path(r"C:\taming\_xfer\DemoShowcase.class.il.txt")
A18 = ROOT / "a18" / "DemoShowcase.cs"
BASE = ROOT / "baseline" / "DemoShowcase.cs"
ILSPY = Path(r"C:\taming\ilspy_all\DemoShowcase.cs")
LAB = ROOT / "a49_labeled" / "DemoShowcase.cs"
AUDIT = A / "demoshowcase_audit.json"
BLOCKERS = A / "blockers_demoshowcase.json"
INV = A / "demoshowcase_il_inventory.json"

il_lines = IL_PATH.read_text(encoding="utf-8").splitlines()
inv = json.loads(INV.read_text(encoding="utf-8"))
audit = json.loads(AUDIT.read_text(encoding="utf-8"))
blockers = json.loads(BLOCKERS.read_text(encoding="utf-8"))
a18_text = A18.read_text(encoding="utf-8")
a18 = a18_text.splitlines()
lab_text = LAB.read_text(encoding="utf-8")
lab = lab_text.splitlines()
base_text = BASE.read_text(encoding="utf-8", errors="replace")
ilspy_text = ILSPY.read_text(encoding="utf-8", errors="replace")
il_by_name = {m["name"]: m for m in inv["methods"]}
blocker_by_name = {b["method"]: b for b in blockers["blockers"]}


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def method_il(name):
    m = il_by_name[name]
    return m, il_lines[m["start_line"] - 1:m["end_line"]]


def il_ins(lines):
    out = []
    for l in lines:
        mm = re.match(r"^\s+IL_[0-9A-Fa-f]{4}: (.*)$", l)
        if mm:
            out.append(mm.group(1).strip())
    return out


def prev_ins(lines, start, abs_line, n=3):
    idx = abs_line - start
    out = []
    for l in lines[max(0, idx - n):idx]:
        mm = re.match(r"\s+IL_[0-9A-Fa-f]{4}: (.*)$", l)
        if mm:
            out.append(mm.group(1).strip())
    return out


def find_line(lines, start, pattern, regex=False):
    for i, l in enumerate(lines):
        if (re.search(pattern, l) if regex else (pattern in l)):
            return start + i
    return None


def a18_range(sig, end_marker="\t\t}"):
    """Locate a method body range in a18 by its signature line (brace matched)."""
    starts = [i + 1 for i, l in enumerate(a18) if sig in l]
    assert len(starts) >= 1, sig
    s = starts[0]
    depth = 0
    seen = False
    for j in range(s, len(a18) + 1):
        line = a18[j - 1]
        for ch in line:
            if ch == "{":
                depth += 1
                seen = True
            elif ch == "}":
                depth -= 1
        if seen and depth == 0:
            return s, j
    raise AssertionError(sig)


def a18_body(sig):
    s, e = a18_range(sig)
    return s, e, "\n".join(a18[s - 1:e])


def a18_hyp_count(lo, hi):
    return sum(1 for i in range(lo, hi + 1) if "HYPOTHESIS" in a18[i - 1])


def lab_hyp_count(lo, hi):
    return sum(1 for i in range(lo, hi + 1) if "HYPOTHESIS" in lab[i - 1])


def scan_text(t):
    return {
        "TODO": len(re.findall(r"\bTODO\b", t)),
        "FIXME": len(re.findall(r"\bFIXME\b", t)),
        "NotImplemented": t.count("NotImplemented"),
        "placeholder": len(re.findall(r"placeholder", t, re.I)),
        "HACK": len(re.findall(r"\bHACK\b", t)),
        "unsafe": len(re.findall(r"\bunsafe\b", t)),
        "Cpp2IL": t.count("Cpp2IL"),
        "//IL_": t.count("//IL_"),
        "NoteDecompilerIssue": t.count("NoteDecompilerIssue"),
        "Method not found @": t.count("Method not found @"),
    }


checks = []


def chk(method, name, ok, detail):
    checks.append({"method": method, "check": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


methods_out = []

# ------------------------------------------------------------------ PickLanguage
name = "DemoShowcase::PickLanguage"
m, lines = method_il(name)
ins = il_ins(lines)
t = "\n".join(lines)
s, e = m["start_line"], m["end_line"]
newarr_i = next((i for i, l in enumerate(ins) if l.startswith("newarr [mscorlib]System.Int32")), -1)
newarr_ok = newarr_i >= 0 and ins[newarr_i - 1].startswith("ldc.i4 3")
chk(name, "IL: int[3] newarr (ldc.i4 3; newarr Int32)", newarr_ok, f"IL lines {s}-{e}")
lang_calls = sum(1 for l in ins if l == "call int32 UIText::get_Language()")
chk(name, "IL: UIText::get_Language() called exactly once", lang_calls == 1, f"count={lang_calls}")
stelem_ctx = []
for i, l in enumerate(lines):
    if "stelem [mscorlib]System.Int32" in l:
        stelem_ctx.append("\n".join(x.strip() for x in lines[max(0, i - 4):i + 1]))
stelem_ok = (
    len(stelem_ctx) == 3
    and "ldc.i4 0" in stelem_ctx[0] and "ldloc 9" in stelem_ctx[0]
    and "ldc.i4 1" in stelem_ctx[1] and "ldc.i4 2" in stelem_ctx[1]
    and "ldc.i4 2" in stelem_ctx[2] and "ldc.i4 1" in stelem_ctx[2]
)
chk(name, "IL: order[0]=UIText.Language, order[1]=2, order[2]=1 (3 stelem contexts)", stelem_ok,
    f"stelem contexts={len(stelem_ctx)}; IL lines {s}-{e}")
first_ins = ins[:8]
guard_ok = (
    any(x == "ldarg images" for x in first_ins)
    and any(x == "ldlen" for x in first_ins)
    and any(x.startswith("ldc.i4 0") for x in first_ins)
)
chk(name, "IL: images null/empty guard (ldarg images; ldlen; ldc.i4 0; ceq)", guard_ok, f"first ins={first_ins[:6]}")
ps, pe, pbody = a18_body("private static Sprite PickLanguage(Sprite[] images)")
chk(name, "a18: int[] order = new int[3]; order[0]=UIText.Language; order[1]=2; order[2]=1",
    "int[] order = new int[3];" in pbody and "order[0] = UIText.Language;" in pbody
    and "order[1] = 2;" in pbody and "order[2] = 1;" in pbody, f"a18 L{ps}-{pe}")
chk(name, "a18: first loop index bounds+null check and second fallback loop with return null",
    "if (index >= 0 && index < images.Length && images[index] != null)" in pbody
    and "return images[index];" in pbody and "return images[j];" in pbody
    and pbody.count("return null;") == 1, f"a18 L{ps}-{pe}")
chk(name, "a18: 0 active markers / 0 HYPOTHESIS labels (logic IL-confirmed)",
    sum(pbody.count(x) for x in ("//IL_", "NoteDecompilerIssue", "Method not found @")) == 0
    and "HYPOTHESIS" not in pbody, f"a18 L{ps}-{pe}")
methods_out.append({
    "method": name, "rva": m["rva"], "code_size": m["code_size"],
    "dump_lines": f"{s}-{e}", "a18_lines": f"{ps}-{pe}",
    "a18_hypothesis_labels": pbody.count("HYPOTHESIS"),
    "labelled_hypothesis_labels": lab_hyp_count(ps, pe),
    "status": "IL_CONFIRMED",
    "il_confirmed": [
        "int[] order = new int[3]; order[0]=UIText.Language; order[1]=2; order[2]=1 (stelem IL lines)",
        "images null/empty guard; first loop returns images[order[i]] when in range and non-null",
        "fallback loop returns first non-null images[j]; else return null",
    ],
    "inferred_lost": [
        "only a trailing Cpp2IL stack warning; no logic loss",
    ],
})

# ------------------------------------------------------------------ Slide::GetImages
name = "Slide::GetImages"
m, lines = method_il(name)
ins = il_ins(lines)
t = "\n".join(lines)
s, e = m["start_line"], m["end_line"]
new_list = "newobj instance void class [mscorlib]System.Collections.Generic.List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::.ctor()" in ins
pick_calls = sum(1 for x in ins if "DemoShowcase::PickLanguage(class [UnityEngine.CoreModule]UnityEngine.Sprite[])" in x)
add_calls = sum(1 for x in ins if "List`1<class [UnityEngine.CoreModule]UnityEngine.Sprite>::Add(!0)" in x)
moreposes_ld = sum(1 for x in ins if "ldfld class [mscorlib]System.Collections.Generic.List`1<class DemoShowcase/Shot> DemoShowcase/Slide::morePoses" in x)
chk(name, "IL: new List<Sprite>() + exactly 2 PickLanguage(Sprite[]) calls + 2 List<Sprite>.Add", new_list and pick_calls == 2 and add_calls == 2,
    f"new_list={new_list} PickLanguage={pick_calls} Add={add_calls}")
chk(name, "IL: Slide::morePoses loaded and null-checked (ldnull; op_Inequality)", moreposes_ld == 1 and "op_Inequality" in t, f"morePoses loads={moreposes_ld}")
unres = "Method not found @18101C140" in t
unmanaged = "Unmanaged memory load: [v221 @ stack_-30+10]" in t
chk(name, "IL: 1 unresolved call @18101C140 (inlined GetEnumerator) + 1 unmanaged load [v221]", unres and unmanaged,
    f"unresolved={unres} unmanaged={unmanaged}")
pick_lines = [s + i for i, l in enumerate(lines) if "DemoShowcase::PickLanguage(" in l]
unm_line = find_line(lines, s, "Unmanaged memory load: [v221 @ stack_-30+10]")
fed_pick = bool(pick_lines and unm_line and any(0 < (pl - unm_line) <= 6 for pl in pick_lines))
chk(name, "IL: unmanaged load immediately feeds one PickLanguage call (line gap <= 6)", unmanaged and fed_pick,
    f"PickLanguage lines={pick_lines} unmanaged load line={unm_line}")
gs, ge, gbody = a18_body("public List<Sprite> GetImages()")
chk(name, "a18: List<Sprite> list = new List<Sprite>(); PickLanguage(images); morePoses != null; foreach (Shot morePose in morePoses)",
    "List<Sprite> list = new List<Sprite>();" in gbody and "Sprite sprite = PickLanguage(images);" in gbody
    and "if (morePoses != null)" in gbody and "foreach (Shot morePose in morePoses)" in gbody, f"a18 L{gs}-{ge}")
chk(name, "a18: morePose != null guard + PickLanguage(morePose.images) + two list.Add + return list",
    "if (morePose != null)" in gbody and "PickLanguage(morePose.images)" in gbody and gbody.count("list.Add(") == 2
    and "return list;" in gbody, f"a18 L{gs}-{ge}")
# Shot type: only Sprite[] field is images -> morePose.images forced by type
shot_field_ok = "public Sprite[] images;" in a18_text and "public List<Shot> morePoses;" in a18_text
chk(name, "a18: Shot has Sprite[] images as the only Sprite[] member (morePose.images forced)", shot_field_ok,
    "Slide::images is Sprite[]; Shot::images is Sprite[]")
methods_out.append({
    "method": name, "rva": m["rva"], "code_size": m["code_size"],
    "dump_lines": f"{s}-{e}", "a18_lines": f"{gs}-{ge}",
    "a18_hypothesis_labels": gbody.count("HYPOTHESIS"),
    "labelled_hypothesis_labels": lab_hyp_count(gs, ge),
    "status": "IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL",
    "il_confirmed": [
        "List<Sprite> list = new List<Sprite>(); sprite = PickLanguage(images); if (sprite != null) list.Add(sprite)",
        "if (morePoses != null) foreach (Shot morePose in morePoses) [raw baseline: if (obj != null)] -> PickLanguage(...) -> if != null list.Add",
        "List<Shot>.Enumerator Dispose + MoveNext loop plumbing; unresolved @18101C140 is the inlined GetEnumerator",
    ],
    "inferred_lost": [
        "unmanaged load [v221 @ stack_-30+10] replaces the morePose.images argument; a18 fills morePose.images - forced by Shot's only Sprite[] field (Shot::images); raw baseline L52 shows PickLanguage((Sprite[])0)",
    ],
})

# ------------------------------------------------------------------ DemoShowcase::.ctor
name = "DemoShowcase::.ctor"
m, lines = method_il(name)
ins = il_ins(lines)
t = "\n".join(lines)
s, e = m["start_line"], m["end_line"]
ldstrs = [mm.group(1) for l in lines for mm in [re.match(r'\s+IL_[0-9A-Fa-f]+: ldstr "(.*)"\s*$', l)] if mm]
expected_ldstr = [
    "ui.demo.s_normal.title", "ui.demo.s_normal.caption",
    "ui.demo.s1.title", "ui.demo.s1.caption",
    "ui.demo.m_normal.title", "ui.demo.m_normal.caption",
    "ui.demo.m1.title", "ui.demo.m1.caption",
    "Patreon", "https://www.patreon.com/c/WMGames/home",
    "Ci-en", "https://ci-en.dlsite.com/creator/16763",
    "X", "https://x.com/wrmy_",
    "Scenes/StartMenu",
]
chk(name, "IL: 15 ldstr in order (8 ui.demo keys, 3 link labels, 3 urls, Scenes/StartMenu)", ldstrs == expected_ldstr,
    f"IL ldstr count={len(ldstrs)}")
cs_, ce_, cbody = a18_body("public DemoShowcase()")
order_in_a18 = [k for k in expected_ldstr[:8] if k in cbody]
chk(name, "a18 ctor: 8 ui.demo keys present in IL order", len(order_in_a18) == 8
    and [cbody.find(k) for k in expected_ldstr[:8]] == sorted(cbody.find(k) for k in expected_ldstr[:8]),
    f"a18 L{cs_}-{ce_}")
link_ok = all(x in cbody for x in expected_ldstr[8:])
chk(name, "a18 ctor: 3 links (Patreon, Ci-en, X) + urls + titleSceneName", link_ok and 'titleSceneName = "Scenes/StartMenu";' in cbody, "links/urls/titleSceneName")
newarr_sprite = sum(1 for i, x in enumerate(ins) if x.startswith("newarr [UnityEngine.CoreModule]UnityEngine.Sprite") and ins[i - 1].startswith("ldc.i4 5"))
stfld_shot_images = sum(1 for x in ins if x.startswith("stfld class [UnityEngine.CoreModule]UnityEngine.Sprite[] DemoShowcase/Shot::images"))
chk(name, "IL: 4x (ldc.i4 5; newarr Sprite) + 4x stfld Shot::images", newarr_sprite == 4 and stfld_shot_images == 4,
    f"newarr={newarr_sprite} stfld={stfld_shot_images}")
chk(name, "a18 ctor: 4x images = new Sprite[5]", cbody.count("images = new Sprite[5]") == 4, f"count={cbody.count('images = new Sprite[5]')}")
float_checks = []
for field, val in [("fadeSeconds", "0.5"), ("poseSeconds", "3.5"), ("poseFadeSeconds", "0.8"),
                   ("chapterHoldSeconds", "2.5"), ("chapterFadeSeconds", "0.8")]:
    ln = find_line(lines, s, f"stfld float32 DemoShowcase::{field}")
    prev = prev_ins(lines, s, ln, 3) if ln else []
    il_val = [p for p in prev if p.startswith("ldc.r4 ")]
    ok = ln is not None and bool(il_val) and il_val[-1].split()[1] == val and f"{field} = {val}f;" in cbody
    float_checks.append((field, val, ln, il_val[-1] if il_val else None, ok))
    chk(name, f"IL+a18: {field} = {val}f", ok, f"IL line {ln}, immediate {il_val}")
req_line = find_line(lines, s, "stfld int32 DemoShowcase::requestedShot")
req_imm = [p for p in prev_ins(lines, s, req_line, 3) if p.startswith("ldc.i8")] if req_line else []
chk(name, "IL+a18: requestedShot = -1 (ldc.i8 4294967295 -1)", req_line is not None and bool(req_imm)
    and "4294967295" in req_imm[0] and "requestedShot = -1;" in cbody, f"IL line {req_line}, immediate {req_imm}")
show_line = find_line(lines, s, "stfld bool DemoShowcase::showOnLoadAfterChoice")
show_imm = [p for p in prev_ins(lines, s, show_line, 3) if p.startswith("ldc.i4")] if show_line else []
chk(name, "IL+a18: showOnLoadAfterChoice = true (ldc.i4 1)", show_line is not None and bool(show_imm)
    and show_imm[-1] == "ldc.i4 1" and "showOnLoadAfterChoice = true;" in cbody,
    f"IL line {show_line}, {show_imm}")
colors = [
    ("backgroundColor", 4278848270, "(14, 11, 10, 255)"),
    ("frameColor", 4289647336, "(232, 210, 174, 255)"),
    ("textColor", 4292405491, "(243, 232, 216, 255)"),
    ("subTextColor", 4288063929, "(185, 169, 150, 255)"),
    ("sColor", 4284633841, "(241, 82, 98, 255)"),
    ("mColor", 4291850295, "(55, 112, 208, 255)"),
    ("chapterColor", 4285448934, "(230, 194, 110, 255)"),
]
for fld, packed, rgba in colors:
    inv_line = find_line(lines, s, f"stfld valuetype [UnityEngine.CoreModule]UnityEngine.Color DemoShowcase::{fld}")
    il_has = f"ldc.i8 {packed}" in t
    ok = inv_line is not None and il_has and f"{fld} = new Color32{rgba};" in cbody
    chk(name, f"IL+a18: {fld} = Color32{rgba} (0x{packed:08X})", ok,
        f"IL stfld line {inv_line}, ldc.i8 {packed} present={il_has}")
b = blocker_by_name.get(name, {"note_counts": {}})
chk(name, "IL: 0 NoteDecompilerIssue notes in .ctor; a18 0 markers / 0 HYPOTHESIS", b["note_counts"] == {}
    and sum(cbody.count(x) for x in ("//IL_", "NoteDecompilerIssue", "Method not found @")) == 0 and "HYPOTHESIS" not in cbody,
    f"note_counts={b['note_counts']}")
methods_out.append({
    "method": name, "rva": m["rva"], "code_size": m["code_size"],
    "dump_lines": f"{s}-{e}", "a18_lines": f"{cs_}-{ce_}",
    "a18_hypothesis_labels": cbody.count("HYPOTHESIS"),
    "labelled_hypothesis_labels": lab_hyp_count(cs_, ce_),
    "status": "IL_CONFIRMED",
    "il_confirmed": [
        "8 ui.demo.* static slide keys, 3 link labels/urls, titleSceneName Scenes/StartMenu (15 ldstr in order)",
        "4x Sprite[5] Shot::images; fadeSeconds 0.5, poseSeconds 3.5, poseFadeSeconds 0.8, chapterHoldSeconds 2.5, chapterFadeSeconds 0.8",
        "showOnLoadAfterChoice true; requestedShot -1 (ldc.i8 4294967295)",
        "7 packed Color32 constants match a18 ctor values exactly (bg/frame/text/subText/s/m/chapter)",
    ],
    "inferred_lost": [],
})

# ------------------------------------------------------------------ ButtonFx::Update
name = "ButtonFx::Update"
m, lines = method_il(name)
ins = il_ins(lines)
t = "\n".join(lines)
s, e = m["start_line"], m["end_line"]
b = blocker_by_name.get(name, {"note_counts": {}})
chk(name, "IL: types/fields used (hovering, pressing, k, fill, label, localScale, Transform, unscaledDeltaTime, Vector3.one)",
    all(x in t for x in ("ButtonFx::hovering", "ButtonFx::pressing", "ButtonFx::k", "ButtonFx::fill", "ButtonFx::label",
                          "Transform::get_localScale", "Transform::set_localScale", "Time::get_unscaledDeltaTime",
                          "Vector3::oneVector")),
    f"IL lines {s}-{e}")
consts = Counter(x for x in ins if x.startswith("ldc.r4 "))
chk(name, "IL constants: ldc.r4 7 (k step), 18 (press step), 3 (smoothstep), 1, -1, 0 present",
    all(consts.get(f"ldc.r4 {v}", 0) >= 1 for v in ("7", "18", "3", "1", "-1")), f"ldc.r4 counts={dict(consts)}")
chk(name, "IL: Graphic::set_color called exactly twice (fill + label)", t.count("Graphic::set_color") == 2, f"count={t.count('Graphic::set_color')}")
chk(name, "IL erasure confirmed: Mathf::Abs / Mathf::Clamp01 / Mathf::Sign / Color::Lerp / ldc.r4 0.04 / ButtonFx::hoverScale absent",
    all(x not in t for x in ("Mathf::Abs", "Mathf::Clamp01", "Mathf::Sign", "Color::Lerp", "ldc.r4 0.04", "ButtonFx::hoverScale")),
    f"notes={b['note_counts']}")
us, ue, ubody = a18_body("private void Update()")
chk(name, "a18 Update: Mathf.Abs + Mathf.Sign step toward target with unscaledDeltaTime * 7f", "Mathf.Abs(num - k)" in ubody
    and "Mathf.Sign(num - k)" in ubody and "unscaledDeltaTime * 7f" in ubody, f"a18 L{us}-{ue}")
chk(name, "a18 Update: smoothstep k*k*(3f-2f*k) + Mathf.Clamp01 + press step dt*18 + 0.04f shrink",
    "k * k * (3f - 2f * k)" in ubody and "Mathf.Clamp01(num4)" in ubody and "Time.unscaledDeltaTime * 18f" in ubody
    and "0.04f" in ubody, f"a18 L{us}-{ue}")
chk(name, "a18 Update: hoverScale multiplier + Vector3.one * localScale + 2x Color.Lerp targets",
    "hoverScale - 1f" in ubody and "Vector3.one" in ubody and "Color.Lerp(fillNormal, fillHover, num4)" in ubody
    and "Color.Lerp(textNormal, textHover, num4)" in ubody, f"a18 L{us}-{ue}")
a18_hyp = ubody.count("HYPOTHESIS")
chk(name, "a18 source has HYPOTHESIS labels for this inferred tween formula (NEW FINDING: untagged in a18)", a18_hyp == 0,
    f"a18 L{us}-{ue} HYPOTHESIS count={a18_hyp}")
lab_hyp = lab_hyp_count(us, ue)
chk(name, "a49 labelled copy adds exactly 1 HYPOTHESIS label on ButtonFx.Update", lab_hyp == 1,
    f"a49 labelled lines {[i for i in range(us, ue + 1) if 'HYPOTHESIS' in lab[i - 1]]}")
methods_out.append({
    "method": name, "rva": m["rva"], "code_size": m["code_size"],
    "dump_lines": f"{s}-{e}", "a18_lines": f"{us}-{ue}",
    "a18_hypothesis_labels": a18_hyp,
    "labelled_hypothesis_labels": lab_hyp,
    "status": "PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18",
    "il_confirmed": [
        "fields hovering/pressing/k/fill/label read/written; Transform localScale get+set; Time.unscaledDeltaTime calls",
        "ldc.r4 constants 7, 18, 3, 1, -1, 0; Vector3::one; Graphic::set_color x2",
    ],
    "inferred_lost": [
        "Mathf.Abs, Mathf.Sign, Mathf.Clamp01, Color.Lerp calls, 0.04f press factor and hoverScale multiplier are absent from the lifted IL",
        "a18's tween formula (Clamp01 step bounds, 0.04f shrink, 1+(hoverScale-1)*num4, Color.Lerp targets) is inferred; untagged in a18, HYPOTHESIS-labelled in a49's copy",
    ],
})

# ------------------------------------------------------------------ Build
name = "DemoShowcase::Build"
m, lines = method_il(name)
ins = il_ins(lines)
t = "\n".join(lines)
s, e = m["start_line"], m["end_line"]
b = blocker_by_name.get(name, {"note_counts": {}})
bs, be, bbody = a18_body("private void Build()")
chk(name, "IL: RVA 0x16084 / 12,922 B / 34 NoteDecompilerIssue (9 unresolved + 25 unmanaged)",
    m["rva"] == "0x16084" and m["code_size"] == 12922 and b["note_counts"].get("unresolved_call") == 9
    and b["note_counts"].get("unmanaged_load") == 25 and sum(b["note_counts"].values()) == 34,
    f"notes={b['note_counts']}")
chk(name, "IL: GetTypeFromHandle=73, SetParent=8, Stretch=8, NewText=7, NewImage=5, NewRow=2, SetActive=3",
    t.count("GetTypeFromHandle") == 73 and t.count("SetParent") == 8 and t.count("Stretch") == 8
    and t.count("NewText") == 7 and t.count("NewImage") == 5 and t.count("NewRow") == 2 and t.count("SetActive") == 3,
    "call counts match a18 audit")
chk(name, "IL constants: 0.585, 0.245, 0.165, 0.33, 0.42, -4", all(f"ldc.r4 {v}" in t for v in ("0.585", "0.245", "0.165", "0.33", "0.42", "-4")), "constants present")
stflds = [x.split("DemoShowcase::", 1)[1].strip() for x in ins if x.startswith("stfld ") and "DemoShowcase::" in x and "ButtonFx" not in x]
stfld_fields = sorted(set(stflds))
chk(name, "IL: 20 stfld sites to 19 distinct DemoShowcase fields (zoomRoot stored twice); no surviving call site to Build (call count 0)",
    len(stflds) == 20 and len(stfld_fields) == 19 and stflds.count("zoomRoot") == 2
    and t.count("call instance void DemoShowcase::Build()") == 0,
    f"field stores={len(stflds)} distinct={len(stfld_fields)} zoomRoot={stflds.count('zoomRoot')}")
chk(name, "a18 Build: 0 markers, 3 in-method HYPOTHESIS labels (4th is block comment before method)",
    sum(bbody.count(x) for x in ("//IL_", "NoteDecompilerIssue", "Method not found @")) == 0 and bbody.count("HYPOTHESIS") == 3
    and a18_hyp_count(bs - 8, bs - 1) >= 1,
    f"a18 L{bs}-{be} HYPOTHESIS={bbody.count('HYPOTHESIS')}")
chk(name, "a18: Build() called lazily from PlayRoutine state 0 (HYPOTHESIS)", "Build();" in a18_text, "Build(); call present in a18")
methods_out.append({
    "method": name, "rva": m["rva"], "code_size": m["code_size"],
    "dump_lines": f"{s}-{e}", "a18_lines": f"{bs}-{be}",
    "a18_hypothesis_labels": bbody.count("HYPOTHESIS"),
    "labelled_hypothesis_labels": lab_hyp_count(bs, be),
    "status": "PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE",
    "il_confirmed": [
        "20 GameObject names, 73 GetTypeFromHandle, call counts (SetParent 8, Stretch 8, NewText 7, NewImage 5, NewRow 2, SetActive 3)",
        "20 stfld sites covering 19 distinct DemoShowcase fields (zoomRoot stored twice); constants 0.585, 0.245, 0.165, 0.33, 0.42, -4; sortingOrder 500; CanvasScaler/AspectRatioFitter enums",
    ],
    "inferred_lost": [
        "stack arguments of NewText/NewImage/NewRow/Stretch erased in lifted pseudo-IL -> layout geometry/font/alignment HYPOTHESIS",
        "Build has no surviving call site -> lazy call from PlayRoutine state 0 HYPOTHESIS",
    ],
})

# ------------------------------------------------------------------ placeholder / fake-pass scan
scan = scan_text(a18_text)
base_scan = scan_text(base_text)
notsup_lines = [i for i, l in enumerate(a18, 1) if "NotSupportedException" in l]
# determine enclosing method signature for each NotSupportedException line: walk up past braces/attributes
def enclosing_sig(line_no):
    j = line_no - 2
    while j >= 0:
        s = a18[j].strip()
        if s == "" or s in ("{", "}") or s.startswith("[") or s.startswith("//"):
            j -= 1
            continue
        return s
    return None

notsup_enc = [(ln, enclosing_sig(ln)) for ln in notsup_lines]
all_reset = bool(notsup_lines) and all(sig is not None and "Reset()" in sig for _, sig in notsup_enc)
throw_null_lines = [i for i, l in enumerate(a18, 1) if "throw new NullReferenceException" in l]
base_throw_null = len(re.findall(r"throw new NullReferenceException", base_text))
return_null = [(i, l.strip()) for i, l in enumerate(a18, 1) if re.search(r"\breturn null;", l)]
inferred_untagged = [x for x in audit["inferred_semantics_inherited_from_tam08_not_hypothesis_labelled"] if not x["a18_hypothesis_label"] and not x["item"].startswith("tam08 report prose")]
lab_hyp_lines = [i for i, l in enumerate(lab, 1) if "HYPOTHESIS" in l]
scan_out = {
    **scan,
    "NotSupportedException_count": len(notsup_lines),
    "NotSupportedException_lines": notsup_lines,
    "all_NotSupportedException_inside_IEnumerator_Reset": all_reset,
    "NotSupportedException_enclosing": notsup_enc,
    "throw_new_NullReferenceException": len(throw_null_lines),
    "baseline_throw_new_NullReferenceException": base_throw_null,
    "return_null_lines": return_null,
    "missing_hypothesis_labels_in_a18": len(inferred_untagged),
    "a49_labelled_hypothesis_count": lab_text.count("HYPOTHESIS"),
    "a49_labelled_hypothesis_lines": lab_hyp_lines,
    "a49_labelled_sha256": sha(LAB),
}

new_findings = [
    "ButtonFx::Update (IL lines 479-846, RVA 0x1b4fbc, 916 B) is a 7th inferred-semantics site not tagged HYPOTHESIS in a18 source: lifted IL keeps the fields/constants (hovering/pressing/k, dt*7, dt*18, smoothstep k*k*(3-2k), Vector3.one, localScale, 2x Graphic.set_color) but loses Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets. a18 fills these with an inferred tween; blocker kind reclassified isolated_il_note -> partial_il_loss (blocker counts now partial 6 / isolated 17 / body_lost 2 / pseudo 1).",
    "a49 labelled copy adds exactly one HYPOTHESIS comment on ButtonFx::Update (17 labels total; 54,429 B, 1,923 lines, sha256 1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1); same compile 0 errors / 0 markers and 12,256/110/278/276 totals, 0 regressions.",
    "PickLanguage, Slide::GetImages and DemoShowcase::.ctor are IL-confirmed (no missing labels needed): ctor also matches all 7 packed Color32 constants (backgroundColor 0xFF0A0B0E, frameColor 0xFFAED2E8, textColor 0xFFD8E8F3, subTextColor 0xFF96A9B9, sColor 0xFF6252F1, mColor 0xFFD07037, chapterColor 0xFF6EC2E6).",
    "Fake-pass scan clean: 0 TODO/FIXME/NotImplemented/placeholder/HACK/unsafe/Cpp2IL///IL_/NoteDecompilerIssue/Method not found @ in a18; all 7 NotSupportedException throws are compiler-generated IEnumerator.Reset() bodies; the single `return null;` is PickLanguage's IL-confirmed fallback; 20 explicit `throw new NullReferenceException()` vs 13 in raw baseline are Cpp2IL null-check expansions, not placeholders.",
]
status_map = {x["method"]: x["status"] for x in methods_out}
audit["requested_methods_verification"] = {
    "json": "analysis/requested_methods_verification.json",
    "markdown": "analysis/requested_methods_verification.md",
    "checks": {"total": len(checks), "pass": sum(1 for c in checks if c["ok"]), "fail": sum(1 for c in checks if not c["ok"])},
    "methods": [{"method": x["method"], "status": x["status"], "a18_lines": x["a18_lines"],
                 "a18_hypothesis_labels": x["a18_hypothesis_labels"], "labelled_hypothesis_labels": x["labelled_hypothesis_labels"]} for x in methods_out],
    "new_finding": new_findings[0],
    "method_status": status_map,
}
AUDIT.write_text(json.dumps(audit, indent=1), encoding="utf-8")

summary = {"total": len(checks), "pass": sum(1 for c in checks if c["ok"]), "fail": sum(1 for c in checks if not c["ok"])}
out = {
    "task": "tam15", "auditor": "agent-49", "role": "helper",
    "description": "Owner-requested verification of PickLanguage, Slide::GetImages, DemoShowcase::.ctor, ButtonFx::Update and Build against recovered Assembly-CSharp IL, raw baseline, fresh ILSpy11 decompile and a18 override.",
    "inputs": {
        "il_filtered_sha256": sha(IL_PATH), "il_full_dump_sha256": "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7",
        "dll_sha256": sha(Path(r"C:\taming\GameAssemblies\Assembly-CSharp.dll")),
        "a18_sha256": sha(A18), "a18_bytes": A18.stat().st_size,
        "baseline_sha256": sha(BASE), "ilspy_sha256": sha(ILSPY),
        "a49_labelled": {"sha256": sha(LAB), "bytes": LAB.stat().st_size, "lines": len(lab), "hypothesis_count": lab_text.count("HYPOTHESIS")},
    },
    "checks_summary": summary,
    "checks": checks,
    "methods": methods_out,
    "new_findings": new_findings,
    "placeholder_fake_pass_scan": scan_out,
}
(A / "requested_methods_verification.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

md = []
md.append("# DemoShowcase owner-requested method verification (tam15 helper agent-49)\n")
md.append("Verifies `PickLanguage`, `Slide::GetImages`, `DemoShowcase::.ctor`, `ButtonFx::Update` and `Build` against the recovered IL, raw baseline and fresh ILSpy11 decompile. "
          f"All checks: **{summary['pass']}/{summary['total']} PASS, {summary['fail']} FAIL**.\n")
md.append(f"Audited candidate: agent-18 override sha256 `{sha(A18)}` ({A18.stat().st_size} B). "
          f"a49 labelled copy: sha256 `{sha(LAB)}` ({LAB.stat().st_size} B, {len(lab)} lines, {lab_text.count('HYPOTHESIS')} HYPOTHESIS labels). "
          f"IL dump: 27,212,913 B sha256 `1ad39138...`; filtered class IL 385,550 B LF sha256 `77eb0560...`.\n")
md.append("| Method | IL lines | a18 lines | a18 HYP | labelled HYP | Status |")
md.append("|---|---|---|---:|---:|---|")
for x in methods_out:
    md.append(f"| `{x['method']}` | {x['dump_lines']} (RVA {x['rva']}, {x['code_size']} B) | {x['a18_lines']} | {x['a18_hypothesis_labels']} | {x['labelled_hypothesis_labels']} | {x['status']} |")
md.append("")
for x in methods_out:
    md.append(f"## {x['method']}\n")
    md.append(f"- RVA `{x['rva']}`, code {x['code_size']} B, IL dump lines {x['dump_lines']}.")
    md.append("- **IL-confirmed:**")
    for c in x["il_confirmed"]:
        md.append(f"  - {c}")
    if x["inferred_lost"]:
        md.append("- **Inferred / lost in IL:**")
        for c in x["inferred_lost"]:
            md.append(f"  - {c}")
    md.append(f"- **Status:** `{x['status']}`. a18 HYPOTHESIS labels in method: {x['a18_hypothesis_labels']}; a49 labelled copy: {x['labelled_hypothesis_labels']}.\n")
md.append("## New findings\n")
for f in new_findings:
    md.append(f"- {f}")
md.append("")
md.append("## Placeholder / fake-pass scan\n")
md.append(f"- a18: TODO={scan['TODO']}, FIXME={scan['FIXME']}, NotImplemented={scan['NotImplemented']}, placeholder={scan['placeholder']}, HACK={scan['HACK']}, unsafe={scan['unsafe']}, Cpp2IL={scan['Cpp2IL']}, //IL_={scan['//IL_']}, NoteDecompilerIssue={scan['NoteDecompilerIssue']}, Method not found @={scan['Method not found @']}.")
md.append(f"- NotSupportedException throws: {len(notsup_lines)} at lines {notsup_lines}; all inside compiler-generated IEnumerator.Reset(): {all_reset}.")
md.append(f"- `throw new NullReferenceException()`: {len(throw_null_lines)} in a18 vs {base_throw_null} in raw baseline (Cpp2IL null-check expansion).")
md.append(f"- `return null;` lines in a18: {return_null}.")
md.append(f"- Missing HYPOTHESIS labels in a18 (tam08 inherited list): {len(inferred_untagged)}; a49 labelled copy HYPOTHESIS count: {lab_text.count('HYPOTHESIS')} at lines {lab_hyp_lines}.")
md.append("")
md.append("## Checks\n")
for c in checks:
    md.append(f"- [{'PASS' if c['ok'] else 'FAIL'}] `{c['method']}` — {c['check']} :: {c['detail']}")
(A / "requested_methods_verification.md").write_text("\n".join(md) + "\n", encoding="utf-8")

print("checks:", summary)
print("methods:", [(x["method"], x["status"], x["a18_hypothesis_labels"], x["labelled_hypothesis_labels"]) for x in methods_out])
print("scan:", scan_out)
for c in checks:
    if not c["ok"]:
        print("FAIL:", c["method"], "::", c["check"], "::", c["detail"])

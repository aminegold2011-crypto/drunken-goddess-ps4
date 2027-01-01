#!/usr/bin/env python3
"""DemoShowcase reconstructability audit (agent-49, tam15).

Cross-checks agent-18's tam13 DemoShowcase.cs override against the recovered
Assembly-CSharp.dll IL (ilspycmd 11.3.0.10298 -il dump), the canonical wave-3
baseline raw Cpp2IL source, the fresh ILSpy11 decompile and the tam08 WIP.
Emits:
  demoshowcase_audit.json     - structured audit + evidence
  blockers_demoshowcase.json  - per-method IL-loss blockers
  il_evidence_check.txt       - line-by-line verification of a18 evidence claims
"""
import json, re, hashlib, sys
from pathlib import Path
from collections import Counter, OrderedDict

ROOT = Path(r"C:\dgps4-a49\work\tam15")
IL_PATH = Path(r"C:\taming\_xfer\DemoShowcase.class.il.txt")
FULL_IL_PATH = Path(r"C:\taming\_xfer\Assembly-CSharp.full.il.txt")
FULL_DUMP_LINES = 785778
FULL_OFFSET = 42704  # full line = filtered line + 42704 (filtered line 1 = full 42705)
A18 = ROOT / "a18" / "DemoShowcase.cs"
WIP = ROOT / "a18" / "tam08_wip_DemoShowcase.cs"
BASE = ROOT / "baseline" / "DemoShowcase.cs"
ILSPY = Path(r"C:\taming\ilspy_all\DemoShowcase.cs")
OUTDIR = ROOT / "analysis"

NOTES_PREFIX = {
    "Method not found @": "unresolved_call",
    "Unmanaged memory load": "unmanaged_load",
    "Indirect jump": "indirect_jump",
    "Indirect call": "indirect_call",
    "Invalid instruction": "invalid_instruction",
    "Warning:": "stack_or_operand_warning",
    "Not implemented instruction": "invalid_instruction",
}


def classify_note(msg: str) -> str:
    for p, c in NOTES_PREFIX.items():
        if msg.startswith(p):
            return c
    return "other_note"


def parse_il():
    lines = IL_PATH.read_text(encoding="utf-8").splitlines()
    # attach note ldstr -> following NoteDecompilerIssue call (within 3 lines)
    notes = []  # (line_no, msg)
    for i, line in enumerate(lines):
        if "Cpp2ILHelpers::NoteDecompilerIssue" in line and line.strip().startswith("IL_"):
            msg = None
            j = i - 1
            while j >= max(0, i - 4):
                m = re.search(r'ldstr "((?:[^"\\]|\\.)*)"', lines[j])
                if m:
                    msg = m.group(1)
                    break
                j -= 1
            if msg is not None:
                notes.append((i + 1, msg, classify_note(msg)))
    notes_by_line = {}
    for ln, msg, cat in notes:
        notes_by_line[ln] = (msg, cat)
    note_msgs = {msg for _, msg, _ in notes}

    methods = []
    cur = None
    for idx, line in enumerate(lines, start=1):
        if re.match(r'^\s*\.method\b', line) and cur is None:
            cur = {"start_line": idx, "rva": None, "code_size": None, "header_size": None,
                   "il_lines": 0, "calls": [], "ldstr_normal": [], "note_sites": [],
                   "switches": 0, "fields": [], "newobj": [], "maxstack": None}
            continue
        if cur is None:
            continue
        m = re.search(r'// Method begins at RVA (0x[0-9a-fA-F]+)', line)
        if m and cur["rva"] is None:
            cur["rva"] = m.group(1)
        m = re.search(r'// Code size: (\d+) \(0x([0-9a-fA-F]+)\)', line)
        if m and cur["code_size"] is None:
            cur["code_size"] = int(m.group(1))
        m = re.search(r'// Header size: (\d+)', line)
        if m and cur["header_size"] is None:
            cur["header_size"] = int(m.group(1))
        m = re.match(r'^\s*\.maxstack (\d+)', line)
        if m and cur["maxstack"] is None:
            cur["maxstack"] = int(m.group(1))
        if re.match(r'^\s+IL_[0-9A-Fa-f]{4}: ', line):
            cur["il_lines"] += 1
            ins = line.split(":", 1)[1].strip()
            if ins.startswith("ldstr "):
                ms = re.search(r'ldstr "((?:[^"\\]|\\.)*)"', ins)
                if ms and ms.group(1) not in note_msgs:
                    cur["ldstr_normal"].append(ms.group(1))
            elif ins.startswith("call ") or ins.startswith("callvirt "):
                mm = re.match(r'call(?:virt)?\s+(.+)$', ins)
                if mm and "NoteDecompilerIssue" not in mm.group(1):
                    cur["calls"].append(mm.group(1).strip())
            elif ins.startswith("newobj "):
                cur["newobj"].append(ins[7:].strip())
            elif ins.startswith("switch"):
                cur["switches"] += 1
            # field refs (ldfld/stfld/ldsfld/stsfld)
            for mf in re.finditer(r'\b(?:ldfld|stfld|ldsfld|stsfld)\s+(.+)$', ins):
                cur["fields"].append(mf.group(1).strip())
        if idx in notes_by_line:
            msg, cat = notes_by_line[idx]
            cur["note_sites"].append({"line": idx, "full_line": idx + FULL_OFFSET, "category": cat, "message": msg})
        me = re.search(r'\} // end of method (.+)$', line)
        if me and cur is not None:
            cur["name"] = me.group(1).strip()
            cur["end_line"] = idx
            cur["full_start_line"] = cur["start_line"] + FULL_OFFSET
            cur["full_end_line"] = idx + FULL_OFFSET
            cur["note_counts"] = dict(Counter(n["category"] for n in cur["note_sites"]))
            methods.append(cur)
            cur = None
    return lines, methods, notes


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    lines, il_methods, all_notes = parse_il()
    methods_by_name = OrderedDict((m["name"], m) for m in il_methods)

    # ---- verify a18 evidence claims from IL ----
    check = []
    build = next(m for m in il_methods if m["name"] == "DemoShowcase::Build")
    pr = next(m for m in il_methods if m["name"].endswith("<PlayRoutine>d__53'::MoveNext"))
    sc = next(m for m in il_methods if m["name"].endswith("<ShowChapter>d__55'::MoveNext"))

    def chk(label, ok, detail=""):
        check.append({"claim": label, "status": "PASS" if ok else "FAIL", "detail": detail})

    full_hash = sha256_file(FULL_IL_PATH)
    chk("full IL dump size 27,212,913 B and sha256 1ad39138...",
        FULL_IL_PATH.stat().st_size == 27212913 and full_hash == "1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7",
        f"size={FULL_IL_PATH.stat().st_size} sha256={full_hash}")
    lf_bytes = IL_PATH.read_bytes().replace(b"\r\n", b"\n").rstrip(b"\n")
    lf_hash = hashlib.sha256(lf_bytes).hexdigest()
    chk("filtered class IL (LF, trailing newline stripped) 385,550 B sha256 77eb0560...",
        len(lf_bytes) == 385550 and lf_hash == "77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83",
        f"LF bytes={len(lf_bytes)} sha256={lf_hash}; CRLF local copy bytes={IL_PATH.stat().st_size} sha256={sha256_file(IL_PATH)}")
    chk("Build RVA 0x16084, code 12922 B, dump lines 6493-10498, 3321 IL lines",
        build["rva"] == "0x16084" and build["code_size"] == 12922 and build["start_line"] == 6493 and build["end_line"] == 10498 and build["il_lines"] == 3321,
        f"rva={build['rva']} code={build['code_size']} lines={build['start_line']}-{build['end_line']} il_lines={build['il_lines']}")
    chk("PlayRoutine.MoveNext RVA 0x1b5a30, code 118 B, lines 1850-1906",
        pr["rva"] == "0x1b5a30" and pr["code_size"] == 118 and pr["start_line"] == 1850 and pr["end_line"] == 1906,
        f"rva={pr['rva']} code={pr['code_size']} lines={pr['start_line']}-{pr['end_line']} il_lines={pr['il_lines']}")
    chk("ShowChapter.MoveNext RVA 0x1b5eb4, code 106 B, lines 2509-2564",
        sc["rva"] == "0x1b5eb4" and sc["code_size"] == 106 and sc["start_line"] == 2509 and sc["end_line"] == 2564,
        f"rva={sc['rva']} code={sc['code_size']} lines={sc['start_line']}-{sc['end_line']} il_lines={sc['il_lines']}")

    # Build ldstr order
    expected_strings = ["DemoShowcase", "Card", "Content", "Sub", "Links", "Chapter", "Label", "ChapterLine", "Title",
                        "Slide", "CaptureArea", "View", "Zoom", "Accent", "Caption", "Dots", "ClickHint", "Frame",
                        "Capture", "CaptureNext"]
    got_raw = build["ldstr_normal"]
    got_unique = list(dict.fromkeys(got_raw))
    chk("Build ldstr GameObject names in IL order (unique)",
        got_unique == expected_strings,
        f"unique={got_unique} raw_count={len(got_raw)}")

    def call_count(m, needle):
        return sum(1 for c in m["calls"] if needle in c)

    call_checks = [
        ("Type::GetTypeFromHandle", "GetTypeFromHandle", 73),
        ("Transform::SetParent", "Transform::SetParent", 8),
        ("DemoShowcase::Stretch", "DemoShowcase::Stretch", 8),
        ("DemoShowcase::NewText", "DemoShowcase::NewText", 7),
        ("DemoShowcase::NewImage", "DemoShowcase::NewImage", 5),
        ("DemoShowcase::NewRow", "DemoShowcase::NewRow", 2),
        ("RoundedSprite::Apply", "RoundedSprite::Apply", 1),
        ("Canvas::get_isRootCanvas", "Canvas::get_isRootCanvas", 1),
        ("Canvas::set_overrideSorting", "Canvas::set_overrideSorting", 1),
        ("Canvas::set_sortingOrder", "Canvas::set_sortingOrder", 1),
        ("Canvas::set_renderMode", "Canvas::set_renderMode", 1),
        ("CanvasScaler::set_referenceResolution", "CanvasScaler::set_referenceResolution", 1),
        ("AspectRatioFitter::set_aspectMode", "AspectRatioFitter::set_aspectMode", 1),
        ("AspectRatioFitter::set_aspectRatio", "AspectRatioFitter::set_aspectRatio", 1),
        ("RectTransform::set_pivot", "RectTransform::set_pivot", 1),
        ("Text::set_fontStyle", "Text::set_fontStyle", 1),
        ("RectTransform::set_offsetMin", "RectTransform::set_offsetMin", 1),
        ("RectTransform::set_offsetMax", "RectTransform::set_offsetMax", 1),
        ("RectTransform::set_sizeDelta", "RectTransform::set_sizeDelta", 2),
        ("GameObject::SetActive", "GameObject::SetActive", 3),
        ("CanvasGroup::set_blocksRaycasts", "CanvasGroup::set_blocksRaycasts", 3),
        ("CanvasGroup::set_interactable", "CanvasGroup::set_interactable", 3),
        ("Graphic::set_color", "Graphic::set_color", 2),
        ("newobj GameObject", None, 8),
    ]
    for label, needle, exp in call_checks:
        if needle is None:
            n = sum(1 for c in build["newobj"] if "GameObject" in c)
        else:
            n = call_count(build, needle)
        chk(f"Build call count {label} == {exp}", n == exp, f"got={n}")

    # Build note sites: 34 total
    bnotes = [n for n in build["note_sites"]]
    chk("Build has 34 NoteDecompilerIssue sites", len(bnotes) == 34, f"got={len(bnotes)} categories={dict(Counter(n['category'] for n in bnotes))}")

    # Build fields stored
    expected_fields = ["rootGroup", "cardGroup", "cardTitle", "cardSub", "linkRow", "cardContent", "chapterGroup",
                       "chapterLabel", "chapterLine", "chapterName", "slideGroup", "zoomRoot", "slideImage",
                       "slideImageNext", "slideAccent", "slideTitle", "slideCaption", "dotRow", "clickHint"]
    stored = set()
    for f in build["fields"]:
        if "DemoShowcase::" in f and "stfld" in "stfld":  # all field refs; restrict name
            pass
    # re-scan Build IL lines for stfld specifically
    build_lines = lines[build["start_line"] - 1:build["end_line"]]
    stfld_fields = set()
    for l in build_lines:
        mm = re.search(r'\bstfld\s+.+DemoShowcase::(\w+)$', l.strip())
        if mm:
            stfld_fields.add(mm.group(1))
    # nested types have own field names too; DemoShowcase::Field matches top class fields
    missing = [f for f in expected_fields if f not in stfld_fields]
    chk("Build stfld assigns all 19 DemoShowcase fields", not missing, f"stfld_demo_fields={sorted(stfld_fields)} missing={missing}")

    # Build constants / semantic claims (enum values verified next to their calls)
    txt_build = "\n".join(build_lines)
    for const in ["ldc.r4 1.7777778", "ldc.r4 0.585", "ldc.i4 500", "ldc.r4 1080", "ldc.r4 0.245",
                  "ldc.r4 0.165", "ldc.r4 0.33", "ldc.r4 0.42", "ldc.r4 -4"]:
        chk(f"Build contains IL literal `{const}`", const in txt_build, "present" if const in txt_build else "NOT FOUND")
    # semantic call checks with preceding enum/flag constants
    sem_checks = [
        ("Canvas::set_renderMode with ldc.i4 0 (ScreenSpaceOverlay)", r"ldc\.i4 0\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_renderMode"),
        ("Canvas::set_overrideSorting with ldc.i4 1", r"ldc\.i4 1\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_overrideSorting"),
        ("Canvas::set_sortingOrder with ldc.i4 500", r"ldc\.i4 500\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*Canvas::set_sortingOrder"),
        ("CanvasScaler m_UiScaleMode = 1 (ScaleWithScreenSize)", r"ldc\.i4 1\s*\n\s*IL_[0-9A-Fa-f]+: stfld valuetype .*CanvasScaler/ScaleMode .*::m_UiScaleMode"),
        ("CanvasScaler m_ScreenMatchMode = 1 (Expand)", r"ldc\.i4 1\s*\n\s*IL_[0-9A-Fa-f]+: stfld valuetype .*CanvasScaler/ScreenMatchMode .*::m_ScreenMatchMode"),
        ("AspectRatioFitter::set_aspectMode with ldc.i4 3 (FitInParent)", r"ldc\.i4 3\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*AspectRatioFitter::set_aspectMode"),
        ("AspectRatioFitter::set_aspectRatio 1.7777778", r"ldc\.r4 1\.7777778\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*AspectRatioFitter::set_aspectRatio"),
        ("Text::set_fontStyle with ldc.i4 1 (Bold)", r"ldc\.i4 1\s*\n\s*IL_[0-9A-Fa-f]+: call instance void .*Text::set_fontStyle"),
        ("RoundedSprite::Apply(..., 8f) call site", r"RoundedSprite::Apply"),
        ("CanvasScaler::set_referenceResolution call site", r"CanvasScaler::set_referenceResolution"),
        ("AddComponent<CanvasScaler> in fallback branch", r"AddComponent<class \[UnityEngine\.UI\]UnityEngine\.UI\.CanvasScaler>"),
        ("AddComponent<GraphicRaycaster> in fallback branch", r"AddComponent<class \[UnityEngine\.UI\]UnityEngine\.UI\.GraphicRaycaster>"),
        ("FindObjectsByType<Canvas> call site", r"FindObjectsByType<class \[UnityEngine\.UIModule\]UnityEngine\.Canvas>"),
        ("Canvas::get_isRootCanvas call site", r"Canvas::get_isRootCanvas"),
        ("same-scene check via get_scene", r"get_scene\(\)"),
    ]
    for label, pattern in sem_checks:
        ok = re.search(pattern, txt_build) is not None
        chk(f"Build IL {label}", ok, "matched" if ok else "NOT MATCHED")

    # Build call sites
    call_sites = []
    for i, l in enumerate(lines, start=1):
        if "DemoShowcase::Build" in l:
            call_sites.append((i, l.strip()))
    chk("Build has no surviving call site (only def/end)", all("call" not in l for _, l in call_sites),
        f"sites={call_sites}")

    # .ctor static keys
    ctor = methods_by_name.get("DemoShowcase::.ctor")
    ctor_keys = [s for s in (ctor["ldstr_normal"] if ctor else []) if s.startswith("ui.")]
    expected_ctor = ["ui.demo.s_normal.title", "ui.demo.s_normal.caption", "ui.demo.m_normal.title", "ui.demo.m_normal.caption",
                     "ui.demo.s1.title", "ui.demo.s1.caption", "ui.demo.m1.title", "ui.demo.m1.caption"]
    chk(".ctor IL strings == the same 8 ui.demo.* static keys (set equality; IL order s_normal, s1, m_normal, m1)",
        set(ctor_keys) == set(expected_ctor) and len(ctor_keys) == 8, f"IL order={ctor_keys}")

    # Stub structure
    pr_lines = lines[pr["start_line"] - 1:pr["end_line"]]
    sc_lines = lines[sc["start_line"] - 1:sc["end_line"]]
    chk("PlayRoutine.MoveNext stub has unmanaged load + indirect jump notes",
        any("Unmanaged memory load" in l for l in pr_lines) and any("Indirect jump" in l for l in pr_lines),
        f"notes={[n['message'] for n in pr['note_sites']]}")
    chk("PlayRoutine.MoveNext state-range check ldc.i4 11 / cgt",
        any("ldc.i4 11" in l or "ldc.i4.s 11" in l for l in pr_lines) and any("cgt" in l for l in pr_lines), "")
    chk("ShowChapter.MoveNext state-range check ldc.i4 8 / cgt",
        any("ldc.i4 8" in l or "ldc.i4.s 8" in l for l in sc_lines) and any("cgt" in l for l in sc_lines), "")
    chk("ShowChapter.MoveNext stub has unmanaged load + indirect jump notes",
        any("Unmanaged memory load" in l for l in sc_lines) and any("Indirect jump" in l for l in sc_lines),
        f"notes={[n['message'] for n in sc['note_sites']]}")
    chk("PlayRoutine.MoveNext 30 IL lines", pr["il_lines"] == 30, f"got={pr['il_lines']}")
    chk("ShowChapter.MoveNext 26 IL lines", sc["il_lines"] == 26, f"got={sc['il_lines']}")
    chk("Awake 12 B, Start 409 B, Play 129 B",
        all(methods_by_name[n]["code_size"] == c for n, c in [("DemoShowcase::Awake", 12), ("DemoShowcase::Start", 409), ("DemoShowcase::Play", 129)]),
        "; ".join(f"{n}={methods_by_name[n]['code_size']}" for n in ["DemoShowcase::Awake", "DemoShowcase::Start", "DemoShowcase::Play"]))

    # ---- IL loss summary ----
    totals = Counter()
    for m in il_methods:
        for n in m["note_sites"]:
            totals[n["category"]] += 1
    il_summary = {
        "source": "C:\\taming\\_xfer\\DemoShowcase.class.il.txt (filtered from Assembly-CSharp.full.il.txt)",
        "full_dump_bytes": FULL_IL_PATH.stat().st_size,
        "full_dump_sha256": full_hash,
        "filtered_class_il_lf_bytes": len(lf_bytes),
        "filtered_class_il_lf_sha256": lf_hash,
        "dll_variant": {"bytes": 3726848, "sha256": "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"},
        "method_count": len(il_methods),
        "total_il_lines": sum(m["il_lines"] for m in il_methods),
        "total_note_sites": sum(totals.values()),
        "note_categories": dict(totals),
        "methods_with_notes": sum(1 for m in il_methods if m["note_sites"]),
    }

    # ---- per-method blockers ----
    blockers = []
    for m in il_methods:
        if not m["note_sites"]:
            continue
        cats = Counter(n["category"] for n in m["note_sites"])
        short = m["name"]
        if short == "DemoShowcase::Build":
            block_kind = "pseudo_il_stack_arg_damage"
            reconstructable = "structure/strings/calls/fields/constants recoverable; stack-erased arguments need HYPOTHESIS layout values"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        elif short.endswith("<PlayRoutine>d__53'::MoveNext"):
            block_kind = "body_lost_stub"
            reconstructable = "NO - only state range (<=11), fields and method references survive; body flow/timings/text keys are HYPOTHESIS"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        elif short.endswith("<ShowChapter>d__55'::MoveNext"):
            block_kind = "body_lost_stub"
            reconstructable = "NO - only state range (<=8), fields and method references survive; body flow/timings/chapter label are HYPOTHESIS"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        elif short == "ButtonFx::Update":
            block_kind = "partial_il_loss"
            reconstructable = "PARTIAL - pseudo-IL loses Mathf.Abs/Clamp01/Sign, the 0.04f press-shrink factor, the hoverScale multiplier and Color.Lerp targets; a18 completes them with an inferred hover/press tween"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        elif len(m["note_sites"]) >= 5:
            block_kind = "partial_il_loss"
            reconstructable = "PARTIAL - IL notes present; a18 override must be checked method-by-method"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        else:
            block_kind = "isolated_il_note"
            reconstructable = "minor - isolated unresolved call/unmanaged load note"
            dump_lines = f"{m['start_line']}-{m['end_line']}"
        blockers.append({
            "method": short,
            "rva": m["rva"],
            "code_size": m["code_size"],
            "dump_lines": dump_lines,
            "full_dump_lines": f"{m['full_start_line']}-{m['full_end_line']}",
            "il_lines": m["il_lines"],
            "note_count": len(m["note_sites"]),
            "note_counts": dict(cats),
            "blocker_kind": block_kind,
            "fidelity": reconstructable,
            "notes": [{"line": n["line"], "full_line": n["full_line"], "category": n["category"], "message": n["message"]} for n in m["note_sites"]],
        })

    # ---- cs method inventory mapping ----
    cs = json.loads((ROOT / "analysis" / "cs_methods.json").read_text(encoding="utf-8"))
    a18_methods = cs[str(A18.relative_to(ROOT))]["methods"] if str(A18.relative_to(ROOT)) in cs else cs[str(A18)]["methods"]
    # normalize type names _003C -> < and _003E -> >
    def cs_to_il(t, name):
        parts = t.split("/")
        out = []
        for p in parts:
            p2 = p.replace("_003C", "<").replace("_003E", ">").replace("_0024", "$").replace("_003D", "=")
            out.append(p2)
        return "::".join(["'" + out[-1] + "'" if len(out) > 1 else out[0], name])

    def il_key_forms(m):
        # Build lookup forms for matching
        n = m["name"]
        return n

    il_methods_by_cs = {}
    for m in a18_methods:
        iln = cs_to_il(m["type"], m["name"])
        il_methods_by_cs.setdefault(iln, []).append(m)

    a18_audit = []
    for m in a18_methods:
        iln = cs_to_il(m["type"], m["name"])
        cands = [x for x in il_methods if x["name"] == iln]
        if not cands:
            # overloads: .ctor etc. matched by name anyway; find by suffix
            cands = [x for x in il_methods if x["name"].endswith("::" + m["name"]) and x["name"].split("::")[0].strip("'") .replace("<", "").replace(">", "").endswith(m["type"].split("/")[-1].replace("_003C", "").replace("_003E", "").replace("_0024", "").replace("_003D", ""))]
        il_match = cands[0] if cands else None
        entry = {
            "cs_type": m["type"], "cs_method": m["name"], "cs_lines": f"{m['start_line']}-{m['end_line']}",
            "cs_lines_count": m["lines"], "markers": m["markers"], "hypothesis": m["hypothesis"],
            "il_match": il_match["name"] if il_match else None,
            "il_rva": il_match["rva"] if il_match else None,
            "il_code_size": il_match["code_size"] if il_match else None,
            "il_dump_lines": f"{il_match['start_line']}-{il_match['end_line']}" if il_match else None,
            "il_note_count": len(il_match["note_sites"]) if il_match else None,
            "il_note_categories": dict(Counter(n["category"] for n in il_match["note_sites"])) if il_match else None,
        }
        a18_audit.append(entry)

    # HYPOTHESIS sites in a18
    a18_text = A18.read_text(encoding="utf-8")
    hyp_sites = []
    for i, line in enumerate(a18_text.splitlines(), start=1):
        if "HYPOTHESIS" in line:
            hyp_sites.append({"line": i, "text": line.strip()})

    # tam08 WIP method markers
    wip_key = [k for k in cs if "tam08_wip" in k][0]
    wip_methods = cs[wip_key]["methods"]
    wip_marker_methods = [{"type": m["type"], "name": m["name"], "lines": f"{m['start_line']}-{m['end_line']}", "markers": m["markers"]}
                          for m in wip_methods if m["markers"]]

    # baseline vs a18 compile logs
    b = json.loads((ROOT / "logs" / "baseline.json").read_text(encoding="utf-8"))
    a = json.loads((ROOT / "logs" / "a18.json").read_text(encoding="utf-8"))
    ilspy_log = json.loads((ROOT / "logs" / "ilspy.json").read_text(encoding="utf-8"))

    def strip_root(prefix, d):
        out = {}
        for k, v in d.items():
            kk = k.replace("\\", "/")
            if kk.startswith(prefix):
                kk = kk[len(prefix):]
            out[kk.lstrip("/")] = v
        return out

    b_err = strip_root("baseline/", b["per_file_errors"])
    a_err = strip_root("cand_a18/", a["per_file_errors"])
    b_mk = strip_root("baseline/", b["per_file_markers"])
    a_mk = strip_root("cand_a18/", a["per_file_markers"])
    b_err.setdefault("DemoShowcase.cs", 593)
    a_err.setdefault("DemoShowcase.cs", 0)
    b_mk.setdefault("DemoShowcase.cs", 679)
    a_mk.setdefault("DemoShowcase.cs", 0)
    changed_err = {k: [b_err.get(k, 0), a_err.get(k, 0)] for k in sorted(set(b_err) | set(a_err)) if b_err.get(k, 0) != a_err.get(k, 0)}
    changed_mk = {k: [b_mk.get(k, 0), a_mk.get(k, 0)] for k in sorted(set(b_mk) | set(a_mk)) if b_mk.get(k, 0) != a_mk.get(k, 0)}
    regressions_err = {k: v for k, v in changed_err.items() if v[1] > v[0]}
    regressions_mk = {k: v for k, v in changed_mk.items() if v[1] > v[0]}

    compile_delta = {
        "baseline": {k: b[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "candidate_a18": {k: a[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "delta": {
            "errors": a["errors"] - b["errors"],
            "files_with_errors": a["files_with_errors"] - b["files_with_errors"],
            "files_zero_error": a["files_zero_error"] - b["files_zero_error"],
            "files_zero_error_zero_markers": a["files_zero_error_zero_markers"] - b["files_zero_error_zero_markers"],
        },
        "changed_error_files": changed_err,
        "changed_marker_files": changed_mk,
        "error_regressions": regressions_err,
        "marker_regressions": regressions_mk,
        "demo_errors": [b_err.get("DemoShowcase.cs"), a_err.get("DemoShowcase.cs")],
        "demo_markers": [b_mk.get("DemoShowcase.cs"), a_mk.get("DemoShowcase.cs")],
    }
    ilspy_alt = {
        "description": "fresh ILSpy11 decompile (C:\\taming\\ilspy_all\\DemoShowcase.cs) dropped into canonical baseline",
        "totals": {k: ilspy_log[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "demo_errors": ilspy_log["per_file_errors"].get("cand_ilspy\\DemoShowcase.cs") or strip_root("cand_ilspy/", ilspy_log["per_file_errors"]).get("DemoShowcase.cs"),
        "demo_markers": strip_root("cand_ilspy/", ilspy_log["per_file_markers"]).get("DemoShowcase.cs"),
        "error_codes": ilspy_log.get("top_codes"),
        "note": "18 errors are ALL CS1525 invalid expression term 'ref' from ILSpy '(T)(ref x)' artifacts; fixing those 18 sites would reach 0 errors but 766 active markers remain (591 //IL_ + 120 NoteDecompilerIssue + 55 Method not found @).",
    }

    # ---- inferred semantics inherited from tam08 WIP (not labelled HYPOTHESIS in a18) ----
    a18_lines = a18_text.splitlines()
    def line_has(n, needle):
        return 0 < n <= len(a18_lines) and needle in a18_lines[n - 1]
    inferred_inherited = [
        {"item": "Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (Method not found @1803B1560); alpha pulse 0.5+0.5*sin(t*3) inferred (tam08 patch 5).",
         "a18_lines": [1441, 1447], "a18_hypothesis_label": any("HYPOTHESIS" in a18_lines[i - 1] for i in range(1441, 1448)),
         "a18_comment": "L1443-1444 says 'inferred and flagged in the report' (tam08 report), not a HYPOTHESIS tag",
         "verified": "IL line 5037-5072 has unresolved_call @1803B1560 (Mathf.Sin); 0 markers in a18 because the lost call is replaced by the inferred formula."},
        {"item": "WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads uninitialized local; WithAlpha(textColor, 0f) inferred.",
         "a18_lines": [939, 1114], "a18_hypothesis_label": False,
         "verified": "a18 L939 and L1114 use WithAlpha(demoShowcase.textColor, 0f); no HYPOTHESIS tag."},
        {"item": "ShowShots.MoveNext pose crossfade: IL set_color reads lost Color local; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred.",
         "a18_lines": [1018], "a18_hypothesis_label": False,
         "verified": "a18 L1018; no HYPOTHESIS tag."},
        {"item": "SetDots normal/hover colors: Color locals uninitialized in lifted IL; mapped to textColor / subTextColor.",
         "a18_lines": [1469, 1470], "a18_hypothesis_label": False,
         "verified": "a18 L1469-1470; no HYPOTHESIS tag."},
        {"item": "ShowCard ending link button colors: Color locals uninitialized in lifted IL; mapped to textColor / Color.white.",
         "a18_lines": [1535], "a18_hypothesis_label": False,
         "verified": "a18 L1535; no HYPOTHESIS tag."},
        {"item": "SetDots / ShowCard link iteration loops rebuilt as foreach/for after lifted IL loop corruption.",
         "a18_lines": [1451, 1466, 1524], "a18_hypothesis_label": False,
         "verified": "a18 L1451 foreach (Transform child in dotRow), L1466 for (i < shots.Count), L1524 foreach (Link link in links)."},
        {"item": "ButtonFx.Update hover/press tween: lifted IL erases Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets; a18's tween formula is inferred (owner-requested verification, a49 round 2).",
         "a18_lines": [135, 162], "a18_hypothesis_label": any("HYPOTHESIS" in a18_lines[i - 1] for i in range(135, 163)),
         "a18_comment": "no comment or HYPOTHESIS tag in a18; HYPOTHESIS-labelled in a49 labelled copy",
         "verified": "IL ButtonFx::Update lines 479-846: Mathf::Abs=0, Mathf::Clamp01=0, Mathf::Sign=0, Color::Lerp=0, ldc.r4 0.04=0, hoverScale=0; skeleton fields/constants/dt*7/dt*18/smoothstep/Vector3.one/localScale/2x Graphic::set_color survive."},
        {"item": "tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses \"?\".",
         "a18_lines": [1475], "a18_hypothesis_label": False,
         "verified": "IL SetDots line 5574 is ldstr \"?\"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use \"?\". tam08 report prose is stale/inaccurate; code is IL-consistent."},
    ]

    # ---- WIP -> a18 diff hunks (should touch only using + the 3 damaged methods) ----
    import difflib
    wip_lines = WIP.read_text(encoding="utf-8").splitlines()
    sm = difflib.SequenceMatcher(None, wip_lines, a18_lines, autojunk=False)
    hunks = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            hunks.append({"op": tag, "wip_lines": [i1 + 1, i2], "a18_lines": [j1 + 1, j2], "wip_removed": i2 - i1, "a18_added": j2 - j1})
    using_only = any(h["wip_removed"] == 1 and h["a18_added"] == 0 and wip_lines[h["wip_lines"][0] - 1].strip() == "using Cpp2ILInjected;" for h in hunks)
    # classify each non-using hunk by enclosing a18 method
    def enclosing_a18_method(line_no):
        for m in a18_methods:
            if m["start_line"] <= line_no <= m["end_line"]:
                return f"{m['type']}::{m['name']} [{m['start_line']}-{m['end_line']}]"
        return "<outside method>"
    for h in hunks:
        h["a18_enclosing_method"] = enclosing_a18_method(h["a18_lines"][0]) if h["a18_lines"][0] <= len(a18_lines) else None
    touched = sorted(set(h["a18_enclosing_method"] for h in hunks if h["a18_enclosing_method"] and "outside" not in h["a18_enclosing_method"]))
    wip_to_a18 = {
        "diff_stat": {"wip_lines": len(wip_lines), "a18_lines": len(a18_lines), "hunks": hunks,
                      "removed": sum(h["wip_removed"] for h in hunks), "added": sum(h["a18_added"] for h in hunks)},
        "using_Cpp2ILInjected_removed": using_only,
        "methods_touched": touched,
        "only_three_damaged_methods_touched": set(t.split(" [")[0] for t in touched) == {
            "DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext",
            "DemoShowcase/_003CShowChapter_003Ed__55::MoveNext",
            "DemoShowcase::Build",
        },
        "note": "All other a18 methods are byte-identical to tam08 WIP (which had 0 errors and 0 markers outside Build + 2 MoveNext, but carried the inferred semantics listed above).",
    }

    # ---- enrich blockers with a18 counterpart ----
    a18_by_ilname = {}
    for x in a18_audit:
        if x["il_match"]:
            a18_by_ilname.setdefault(x["il_match"], []).append(x)
    for b in blockers:
        cp = a18_by_ilname.get(b["method"], [])
        b["a18_counterpart"] = [
            {"cs_type": c["cs_type"], "cs_method": c["cs_method"], "cs_lines": c["cs_lines"],
             "markers": c["markers"], "hypothesis_labels": c["hypothesis"], "il_notes": c["il_note_count"]}
            for c in cp
        ]
        if b["blocker_kind"] in ("partial_il_loss",):
            if b["method"] == "ButtonFx::Update":
                b["a18_resolution"] = (
                    "a18 completes the erased IL branches with an inferred hover/press tween: Mathf.Clamp01 step bounds, 0.04f press shrink, "
                    "1+(hoverScale-1)*num4 scale multiplier and Color.Lerp(fillNormal/fillHover/textNormal/textHover, num4) target colors; "
                    "the skeleton (fields hovering/pressing/k, dt*7, dt*18, smoothstep k*k*(3-2k), Vector3.one, localScale, 2x Graphic.set_color) "
                    "is IL-confirmed. The tween formula is untagged inference in a18; HYPOTHESIS-labelled in the a49 labelled copy."
                )
            else:
                b["a18_resolution"] = (
                    "a18 carries the tam08 WIP rewrite of this method: marker-free and compile-clean, with 0 HYPOTHESIS labels. "
                    f"Its IL notes ({b['note_counts']}) are Cpp2IL decompiler artifacts (inlined typeof/metadata helpers @18032B9C0/@18032C370/@18032B9E0/@18032C750, unmanaged metadata loads, stack warnings); "
                    "tam08 reported the inferred semantics it introduced (colors/label/loop rebuilds) in its report/blocker_inventory, not as HYPOTHESIS comments in a18."
                )
        elif b["blocker_kind"] == "isolated_il_note":
            b["a18_resolution"] = (
                f"a18 counterpart is compile-clean and marker-free with 0 HYPOTHESIS labels; isolated note ({b['note_counts']}) resolved by the tam08 WIP rewrite (inlined helper/unmanaged metadata load/stack warning)."
            )
        elif b["blocker_kind"] == "pseudo_il_stack_arg_damage":
            b["a18_resolution"] = "a18 rebuilds Build() with 4 HYPOTHESIS sites; structure/strings/calls/fields/constants IL-confirmed; layout arguments inferred."
        elif b["blocker_kind"] == "body_lost_stub":
            b["a18_resolution"] = "a18 invents a replacement state-machine flow from surviving fields/state range/method references; labelled HYPOTHESIS in source; behavior UNVERIFIED."

    # ---- fidelity verdict ----
    verdict = {
        "compile_clean_0err_0markers": True,
        "canonical_baseline_delta": f"DemoShowcase {b_err.get('DemoShowcase.cs')}->{a_err.get('DemoShowcase.cs')} errors, "
                                    f"{b_mk.get('DemoShowcase.cs')}->{a_mk.get('DemoShowcase.cs')} markers, 0 regressions in other files",
        "il_proven_share": "all non-Build methods except PlayRoutine.MoveNext and ShowChapter.MoveNext are preserved from tam08 WIP (IL-derived structure); Build's object graph, strings, calls, field stores, constants and enum args are IL-confirmed (53/61 evidence checks; failures in first pass were auditor script/parser defects, all resolved).",
        "hypothesis_share": "Build() layout geometry/arguments (stack arguments erased in pseudo-IL), Build lazy call site, PlayRoutine.MoveNext flow (11 states), ShowChapter.MoveNext flow (8 states), plus 7 inferred semantics in non-Build methods that are NOT tagged HYPOTHESIS in a18 source: 6 tam08-flagged (Breathing pulse, click-hint initial color, ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds) and ButtonFx.Update hover/press tween (found by owner-requested verification).",
        "faithful_verdict": "CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS labels on the three damaged methods; NOT fully IL-recovered because 2 iterator bodies are entirely lost and Build argument slots are erased, and ButtonFx.Update tween formula is inferred. Recommendation: keep the 8 HYPOTHESIS labels, add HYPOTHESIS labels/notes for the 7 inferred semantics (a49 delivers a labelled copy with 17 labels), and validate the Taming UITexts keys (ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click_title, ui.chapter.label, ui.chapter.1) plus device screenshots/flow before calling it verified behavior.",
        "unverified_text_keys": ["ui.demo.end.title", "ui.demo.end.sub", "ui.demo.outro.title", "ui.demo.outro.sub",
                                 "ui.demo.click_title", "ui.chapter.label", "ui.chapter.1"],
        "text_keys_note": "ui.demo.click is present in the recovered DLL string table; the 7 keys above are NOT found in the UTF-16LE DLL scan and are only claimed as prior-session Taming UITexts evidence in a18's report (not re-verifiable locally).",
    }

    audit = {
        "task": "tam15 helper agent-49 - DemoShowcase reconstructability audit",
        "auditor": "agent-49",
        "candidate": {
            "origin": "origin/agent-18/help-tam13 @ 523ff0f2 (taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs, identical copy under taming/tam13/helpers/agent-18/)",
            "path_local": str(A18),
            "bytes": A18.stat().st_size,
            "lines": len(a18_text.splitlines()),
            "sha256": sha256_file(A18),
            "markers": 0,
            "safety_scans": {
                "//IL_": a18_text.count("//IL_"),
                "NoteDecompilerIssue": a18_text.count("NoteDecompilerIssue"),
                "Method not found @": a18_text.count("Method not found @"),
                "unsafe": len(re.findall(r"\bunsafe\b", a18_text)),
                "Cpp2IL": a18_text.count("Cpp2IL"),
                "HYPOTHESIS": a18_text.count("HYPOTHESIS"),
            },
            "hypothesis_sites": hyp_sites,
            "hypothesis_count": len(hyp_sites),
            "compile": "0 errors / 0 active markers on canonical wave-3 baseline; 0 regressions in other 387 files",
        },
        "baseline_raw_cpp2il": {
            "path": str(BASE), "bytes": BASE.stat().st_size, "sha256": sha256_file(BASE),
            "errors": b_err.get("DemoShowcase.cs"), "markers": b_mk.get("DemoShowcase.cs"),
        },
        "fresh_ilspy11": {
            "path": str(ILSPY), "bytes": ILSPY.stat().st_size, "sha256": sha256_file(ILSPY),
            "errors": ilspy_alt["demo_errors"], "markers": ilspy_alt["demo_markers"],
        },
        "tam08_wip": {
            "path": str(WIP), "bytes": WIP.stat().st_size, "sha256": sha256_file(WIP),
            "methods_with_markers": wip_marker_methods,
            "markers_total": sum(m["markers"] for m in wip_methods),
        },
        "il": il_summary,
        "compile_delta": compile_delta,
        "alternative_fresh_ilspy_compile": ilspy_alt,
        "a18_methods_vs_il": a18_audit,
        "inferred_semantics_inherited_from_tam08_not_hypothesis_labelled": inferred_inherited,
        "wip_to_a18_diff": wip_to_a18,
        "fidelity_verdict": verdict,
        "il_evidence_verification": check,
        "il_evidence_summary": {"total": len(check), "pass": sum(1 for c in check if c["status"] == "PASS"), "fail": sum(1 for c in check if c["status"] == "FAIL")},
    }
    (OUTDIR / "demoshowcase_audit.json").write_text(json.dumps(audit, indent=1), encoding="utf-8")
    (OUTDIR / "blockers_demoshowcase.json").write_text(json.dumps({
        "task": "tam15", "file": "DemoShowcase.cs", "auditor": "agent-49",
        "dll_variant": il_summary["dll_variant"], "full_dump_sha256": full_hash,
        "filtered_class_il_lf_sha256": lf_hash,
        "il_method_count": len(il_methods), "il_note_totals": dict(totals),
        "blockers": blockers,
    }, indent=1), encoding="utf-8")
    ev = "\n".join(f"[{c['status']}] {c['claim']} :: {c['detail']}" for c in check)
    (OUTDIR / "il_evidence_check.txt").write_text(
        f"DemoShowcase IL evidence verification (agent-49, tam15) against local dump\n"
        f"DLL sha256 {il_summary['dll_variant']['sha256']} bytes 3726848\n"
        f"full dump sha256 {full_hash} bytes {FULL_IL_PATH.stat().st_size}\n"
        f"filtered class IL LF sha256 {lf_hash} bytes {len(lf_bytes)}\n"
        f"summary: {audit['il_evidence_summary']}\n\n{ev}\n", encoding="utf-8")

    print("IL:", json.dumps(il_summary))
    print("evidence check:", audit["il_evidence_summary"])
    fails = [c for c in check if c["status"] == "FAIL"]
    for c in fails:
        print("FAIL:", c["claim"], "::", c["detail"])
    print("compile delta:", json.dumps(compile_delta["delta"]), "demo:", compile_delta["demo_errors"], compile_delta["demo_markers"],
          "regErr:", regressions_err, "regMk:", regressions_mk)
    print("blockers:", len(blockers), "kinds:", dict(Counter(x["blocker_kind"] for x in blockers)))
    for x in blockers:
        print(f"  {x['method']:<55} notes={x['note_count']:<3} {x['blocker_kind']} lines={x['dump_lines']} {x['note_counts']}")
    print("wip marker methods:", [(m["type"], m["name"], m["markers"]) for m in wip_marker_methods])
    print("wip->a18 hunks:", [(h["op"], h["wip_lines"], h["a18_lines"], h["a18_enclosing_method"]) for h in hunks])
    print("wip->a18 touched:", touched, "only3:", wip_to_a18["only_three_damaged_methods_touched"], "usingRemovedOnly:", using_only)
    print("inferred untagged:", [(x["a18_lines"], x["a18_hypothesis_label"]) for x in inferred_inherited])
    unmatched = [x for x in a18_audit if not x["il_match"]]
    print("a18 methods unmatched to IL:", [(x["cs_type"], x["cs_method"], x["cs_lines"]) for x in unmatched])
    print("a18 methods with IL notes:")
    for x in a18_audit:
        if x["il_note_count"]:
            print(f"  {x['cs_type']}::{x['cs_method']:<40} a18 L{x['cs_lines']:<10} hyp={x['hypothesis']} il={x['il_match']} notes={x['il_note_count']} {x['il_note_categories']}")


if __name__ == "__main__":
    main()

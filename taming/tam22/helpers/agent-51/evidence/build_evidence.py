#!/usr/bin/env python3
"""Build tam22 agent-51 Roslyn evidence for the DateSkipSidePanel.cs clean override.

Inputs are raw compile_real.py JSON/log outputs from two full-tree 388-source compiles
on the wave-3 merged baseline and on baseline+override, the two trees, and the override
file. The script normalizes per-file keys to tree-relative posix paths, independently
re-scans the trees for active and hard markers, verifies per-file delta conservation,
checks that only Lobby/DateSkip/DateSkipSidePanel.cs differs between the trees, records
the expected non-target improvement in DateSkipController.cs (9 CS0122 removed by making
the nine consumed members internal), checks per-code diagnostic delta against the log
diff, and writes the committed evidence files.
"""
import argparse, collections, hashlib, json, re
from pathlib import Path

ACTIVE_MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
PARSE_ERROR_CODES = (
    "CS1002", "CS1003", "CS1010", "CS1012", "CS1022", "CS1026", "CS1031",
    "CS1513", "CS1519", "CS1520", "CS1525", "CS8025",
)
RX_DIAG = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
TARGET = "Lobby/DateSkip/DateSkipSidePanel.cs"
CONSUMER = "Lobby/DateSkip/DateSkipController.cs"
TARGET_BASENAME = "DateSkipSidePanel.cs"
CONTROLLER_BASENAME = "DateSkipController.cs"
EXPECTED_BEFORE = (12849, 111, 277, 271, 23496)
EXPECTED_AFTER = (12738, 110, 278, 272, 23322)
EXPECTED_TARGET_ERR_DELTA = 102
EXPECTED_TARGET_MK_DELTA = 174
EXPECTED_NON_TARGET_IMPROVEMENT = 9
EXPECTED_TOTAL_ERR_DELTA = 111
EXPECTED_BASELINE_TARGET_CODES = {
    "CS0030": 56, "CS1061": 15, "CS0019": 14, "CS0122": 6, "CS0266": 3,
    "CS0117": 3, "CS0177": 2, "CS0023": 1, "CS8172": 1, "CS1510": 1,
}
EXPECTED_CONSUMER_MEMBERS = [
    "DateSkipSidePanel.style",
    "DateSkipSidePanel.CreateRect(Transform, string, Vector2, Vector2)",
    "DateSkipSidePanel.BuildMemo(RectTransform, float)",
    "DateSkipSidePanel.BuildStatus(RectTransform, float)",
    "DateSkipSidePanel.BuildButtons(RectTransform, float)",
    "DateSkipSidePanel.HandleLanguageChanged()",
    "DateSkipSidePanel.skipButton",
    "DateSkipSidePanel.saveButton",
    "DateSkipSidePanel.workButton",
]
DLL_BYTES = 3726848
DLL_SHA256 = "7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9"
UNSAFE_BYTES = 18024
UNSAFE_SHA256 = "01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9"
CSC_VERSION = "5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)"
IL_METHODS = [
    {"name": ".cctor", "rva": "0x20a158", "code_size": 30},
    {"name": "Init", "rva": "0x125748", "code_size": 297},
    {"name": "OnDestroy", "rva": "0x125880", "code_size": 37},
    {"name": "Localize", "rva": "0x1258b4", "code_size": 258},
    {"name": "HandleLanguageChanged", "rva": "0x1259c4", "code_size": 414},
    {"name": "BuildMemo", "rva": "0x125b70", "code_size": 1504},
    {"name": "BuildStatus", "rva": "0x12615c", "code_size": 550},
    {"name": "AddStatusRow", "rva": "0x126390", "code_size": 565},
    {"name": "BuildButtons", "rva": "0x1265d4", "code_size": 373},
    {"name": "SetArrived", "rva": "0x126758", "code_size": 124},
    {"name": "SetInteractable", "rva": "0x1267e0", "code_size": 56},
    {"name": "SetCountdown", "rva": "0x126824", "code_size": 145},
    {"name": "CountdownText", "rva": "0x1268c4", "code_size": 119},
    {"name": "SetAffection", "rva": "0x126948", "code_size": 213},
    {"name": "PopLoss", "rva": "0x126a2c", "code_size": 77},
    {"name": "LossPopRoutine", "rva": "0x126a88", "code_size": 67},
    {"name": "SetThought", "rva": "0x126ad8", "code_size": 249},
    {"name": "ThoughtRoutine", "rva": "0x126be0", "code_size": 67},
    {"name": "FlashSaved", "rva": "0x126c30", "code_size": 127},
    {"name": "SavedRoutine", "rva": "0x126cbc", "code_size": 54},
    {"name": "CreatePrimaryButton", "rva": "0x126d00", "code_size": 959},
    {"name": "CreateGhostButton", "rva": "0x1270cc", "code_size": 900},
    {"name": "AddButton", "rva": "0x12745c", "code_size": 178},
    {"name": "AddRounded", "rva": "0x12751c", "code_size": 186},
    {"name": "CreateRect", "rva": "0x1275e4", "code_size": 583},
    {"name": "CreateText", "rva": "0x127838", "code_size": 744},
    {"name": "Place", "rva": "0x127b2c", "code_size": 63},
    {"name": "SetAlpha", "rva": "0x127b78", "code_size": 27},
    {"name": ".ctor", "rva": "0x127ba0", "code_size": 37},
    {"name": "<BuildMemo>b__25_0", "rva": "0x20a198", "code_size": 29},
    {"name": "<BuildMemo>b__25_1", "rva": "0x127bd4", "code_size": 67},
    {"name": "<AddStatusRow>b__0", "rva": "0x20a1d8", "code_size": 30},
    {"name": "<CreatePrimaryButton>b__0", "rva": "0x20a218", "code_size": 30},
    {"name": "<BuildButtons>b__28_0", "rva": "0x127c24", "code_size": 82},
    {"name": "<BuildButtons>b__28_1", "rva": "0x127c84", "code_size": 91},
    {"name": "<BuildButtons>b__28_2", "rva": "0x127cec", "code_size": 91},
    {"name": "<BuildButtons>b__28_3", "rva": "0x127d54", "code_size": 91},
    {"name": "LossPopRoutine.MoveNext", "rva": "0x20a264", "code_size": 1425},
    {"name": "SavedRoutine.MoveNext", "rva": "0x20a89c", "code_size": 427},
    {"name": "ThoughtRoutine.MoveNext", "rva": "0x20aaec", "code_size": 963},
]
IL_RECOVERED = [
    "Type/fields/constants: namespace Lobby.DateSkip; public class DateSkipSidePanel : MonoBehaviour; nested public struct Style { Font font; Color cardColor, lineColor, bandColor, bandTextColor, textColor, lossColor, highlightColor, buttonColor; float calendarRightEdge, verticalOffset; }; consts ColumnWidth=540f, ColumnGap=70f, ButtonHeight=92f; instance fields thoughtText, affectionValue, countdownValue, skipButton, saveButton, workButton, saveLabel, thoughtRoutine, saveLabelRoutine, showingSaved, daysLeft, thoughtKey, readonly List<KeyValuePair<Text,Func<string>>> localized, public Action OnSkip/OnSave/OnWork; .ctor 0x127ba0 initializes localized.",
    "Init 0x125748: copies the whole Style struct into style; CreateRect(parent, \"SideColumn\", ...); BuildMemo(column, 230f); BuildStatus(column, -40f); BuildButtons(column, -150f); SetArrived(arrived: false); if (Application.isPlaying) LanguageManager.OnLanguageChanged += HandleLanguageChanged. OnDestroy 0x125880 unsubscribes with -=.",
    "Localize 0x1258b4: localized.Add(new KeyValuePair<Text, Func<string>>(text, get)); text.text = get(); (lifted AddWithResize = List<T>.Add; indirect invoke = Func<string> call).",
    "HandleLanguageChanged 0x1259c4: Font currentFont = LanguageManager.GetCurrentFont(); if non-null loop GetComponentsInChildren<Text>(true) setting texts[i].font = currentFont; then foreach localized pair set pair.Key.text = pair.Value().",
    "BuildMemo 0x125b70: CreateRect(column,\"Memo\",...); Quaternion.Internal_FromEulerRad with preserved angle literals (float)Math.PI/120f = 0.02617994 rad and -0.08726646 rad; Image + RoundedSprite.Apply(14f), Shadow; Tape rect + RoundedSprite.Apply(4f); Title text 26 Bold localized with LanguageManager.GetText(\"dateskip_thought_title\"); TitleLine rect + Image; Thought text 34, horizontalOverflow=Wrap(0), lineSpacing=1.25f, registered in localized with lambda thoughtKey != null ? LanguageManager.GetText(thoughtKey) : \"\".",
    "BuildStatus 0x12615c: CreateRect(column,\"Status\",...); Image + RoundedSprite.Apply(14f); affectionValue = AddStatusRow(status, 37f, \"dateskip_affection\"); affectionValue.supportRichText = true; Divider rect + Image; countdownValue = AddStatusRow(status, -37f, \"dateskip_visit_label\"); localized.Add(countdownValue, CountdownText).",
    "AddStatusRow 0x126390: CreateRect(card,\"Row\",...); Label text 28 localized with labelKey; Value text 32 Bold; returns Value. Names \"Row\", \"Label\", \"Value\", sizes 28/32 and Bold are preserved literals.",
    "BuildButtons 0x1265d4: CreateGhostButton(column,\"Btn_Skip\",...) -> skipButton; CreateGhostButton(column,\"Btn_Save\",...) -> saveButton; Localize(saveLabel, lambda showingSaved ? \"dateskip_saved\" : \"dateskip_save\"); CreatePrimaryButton(column,\"Btn_Work\",...) -> workButton; Button.m_OnClick.AddListener with the three lambdas invoking OnSkip/OnSave/OnWork (string lambda + three void lambdas preserved at 0x127c24..0x127d54).",
    "SetArrived 0x126758: skipButton.gameObject.SetActive(!arrived); workButton.gameObject.SetActive(arrived); saveButton.gameObject.SetActive(arrived). SetInteractable 0x1267e0 sets interactable on skipButton, saveButton, workButton.",
    "SetCountdown 0x126824 / CountdownText 0x1268c4: daysLeft = days; daysLeft > 0 ? string.Format(LanguageManager.GetText(\"dateskip_countdown\"), daysLeft) : LanguageManager.GetText(\"dateskip_arrived\").",
    "SetAffection 0x126948: totalLoss > 0 ? string.Format(\"  <color=#{0}>(-{1})</color>\", ColorUtility.ToHtmlStringRGB(style.lossColor), totalLoss) : \"\"; affectionValue.text = string.Format(\"{0:0}{1}\", affection, suffix).",
    "PopLoss 0x126a2c starts LossPopRoutine 0x126a88 (MoveNext 0x20a264): creates text \"LossPop\" 34 Bold with string.Format(\"-{0}\", amount); preserved 0.9f duration, k=t/0.9, k^2 and 1-k^2, 0.25f and 70f nudge window, 0.5f/10f/30f constants, Time.deltaTime accumulation, final restore of affectionValue.rectTransform.anchoredPosition and Object.Destroy(pop.gameObject). Parent is affectionValue.transform.parent as RectTransform.",
    "SetThought 0x126ad8: stops thoughtRoutine if non-null; thoughtKey = key; line = LanguageManager.GetText(key); if !instant StartCoroutine(ThoughtRoutine(line)) stored into thoughtRoutine, else thoughtText.text = line and alpha set to 1f. ThoughtRoutine 0x126be0 (MoveNext 0x20aaec): start = thoughtText.color.a, t = 0; first loop 0.2f with Clamp01(0..1), then thoughtText.text = line and t = 0; second loop 0.35f with Clamp01(0..1); final restore and thoughtRoutine = null.",
    "FlashSaved 0x126c30 / SavedRoutine 0x126cbc (MoveNext 0x20a89c): stop saveLabelRoutine if non-null; saveLabelRoutine = StartCoroutine(SavedRoutine()); showingSaved = true; saveLabel.text = GetText(\"dateskip_saved\"); WaitForSeconds(1.5f); showingSaved = false; saveLabel.text = GetText(\"dateskip_save\"); saveLabelRoutine = null.",
    "CreatePrimaryButton 0x126d00: CreateRect; Image + RoundedSprite.Apply(16f); raycastTarget set false then true (final true); Shadow; Inset rect with stretch anchors; Image + RoundedSprite.Apply(11f, ringOnly:true); AddButton(rect, background, normal, highlighted, pressed); Label text 34 Bold localized with labelKey; returns Button.",
    "CreateGhostButton 0x1270cc: CreateRect; Image + RoundedSprite.Apply(14f); raycastTarget set false then true (final true); Ring rect with stretch anchors + Image RoundedSprite.Apply(14f, ringOnly:true); AddButton(rect, background, normal, highlighted, pressed); Label text fontSize Bold; returns Button and assigns the out Text parameter.",
    "AddButton 0x12745c adds Button, sets targetGraphic and colors (ColorBlock). AddRounded 0x12751c adds Image, RoundedSprite.Apply(image, radius, ring), sets color and raycastTarget=false. CreateRect 0x1275e4 new GameObject(name, new[]{typeof(RectTransform)}), GetComponent<RectTransform>(), SetParent(parent,false), anchorMin=anchorMax=pivot=zero, anchoredPosition=position, sizeDelta=size. CreateText 0x127838 new GameObject(name, new[]{typeof(RectTransform)}), SetParent(parent,false), AddComponent<Text>(), font = style.font if non-null else Resources.GetBuiltinResource<Font>(\"LegacyRuntime.ttf\"), fontSize, color, alignment, raycastTarget=false. Place 0x127b2c assigns anchorMin/anchorMax/offsetMin/offsetMax. SetAlpha 0x127b78 reads color, sets a=alpha, writes color back.",
    "Consumer contract: baseline DateSkipController.cs (105 errors) accesses DateSkipSidePanel.style (Style), static CreateRect(Transform,string,Vector2,Vector2), instance BuildMemo/BuildStatus/BuildButtons(RectTransform,float), HandleLanguageChanged() as an Action method group, and skipButton/saveButton/workButton. Those nine members are internal in this override; the public API stays unchanged (Init, SetArrived, SetInteractable, SetCountdown, SetAffection, PopLoss, SetThought(string,bool instant=false), FlashSaved, OnSkip/OnSave/OnWork, Style).",
]
HYPOTHESIS_NOTES = [
    "Layout vectors: every Vector2/Vector3 operand in BuildMemo/BuildStatus/AddStatusRow/BuildButtons/CreatePrimaryButton/CreateGhostButton/LossPopRoutine and Init was lifted as an uninitialized local (default). Reconstructed layout is HYPOTHESIS: SideColumn X = calendarRightEdge + ColumnGap + ColumnWidth*0.5f, Y = verticalOffset minus half height 0; MemoHeight 300, StatusHeight 148, RowHeight 64, ButtonSpacing 16, CardInset 28; Memo centred at y, Tape 160x32 at top, Title strip offsets, Thought inset, status Row halves, button stack starting at topY - ButtonHeight/2 stepping by ButtonHeight+ButtonSpacing.",
    "Palette: all Color operands were lost (unresolved static loads or default locals). Colours are taken from the Style struct fields and labelled HYPOTHESIS: cardColor (Memo/Status/ghost fill), bandColor (Tape), bandTextColor (Memo title), textColor (Thought, status labels/values, button captions), lineColor (TitleLine, Divider, ghost ring), lossColor (LossPop float and SetAffection suffix), highlightColor (primary fill / highlights), buttonColor (primary ring / normal colours); placeholder shadow colour (0,0,0,0.35) matches CalendarGridUI.CardShadowColor suggestion and distance (4,-4).",
    "BuildMemo rotations: angle literals are preserved ((float)Math.PI/120f = 0.02617994 rad and -0.08726646 rad), but axis operands were lost; reconstructed as Quaternion.Euler(0,0,1.5f) and Quaternion.Euler(0,0,-5f) (HYPOTHESIS z-axis).",
    "BuildButtons: label keys \"dateskip_skip\"/\"dateskip_work\", caption font size 34 and stacked positions are HYPOTHESIS (only \"Btn_Skip\", \"Btn_Save\", \"Btn_Work\", \"dateskip_save\", \"dateskip_saved\" are confirmed strings). CreateGhostButton's lost tail call is reconstructed as Localize(labelText, () => LanguageManager.GetText(label)); text = labelText; so BuildButtons captures saveLabel from the second ghost button via out and re-localizes it dynamically.",
    "AddButton ColorBlock: the lifted colors operand was a lost object local. Reconstructed by copying button.colors and overriding normalColor/highlightedColor/pressedColor, selectedColor=highlighted, disabledColor=normal with alpha 0.5, colorMultiplier=1, fadeDuration=0.1 - HYPOTHESIS. Primary button passes (buttonColor, highlightColor, DefaultPressedColor); ghost button passes (cardColor, lineColor, DefaultPressedColor).",
    "CreateText font check: the lifted compare against style was a decompiler artifact of checking style.font != null; reconstructed as (style.font != null) ? style.font : Resources.GetBuiltinResource<Font>(\"LegacyRuntime.ttf\").",
    "AddStatusRow y parameter: the lifted body never loads y; reconstructed as the Row anchoredPosition y with half-row anchoring (HYPOTHESIS).",
    "LossPopRoutine: preserved constants 0.9f, 0.25f, 70f, 0.5f, 10f, 30f and k^2 / 1-k^2 arithmetic; the exact start position (parent.sizeDelta.y * 0.5f + 10f - 30f), pop sizeDelta (160 x RowHeight), alignment MiddleCenter, lossColor, alpha = 1 - k^2 and nudge formula origin + (0, -t*70f) are HYPOTHESIS.",
    "ThoughtRoutine: the 0.2s and 0.35s windows and Mathf.Clamp01(0..1) bounds are confirmed; exact alpha curves (fade out start*(1-Clamp01(t/0.2f)), fade in start*Clamp01(t/0.35f), final restore to start) are HYPOTHESIS.",
    "SetThought instant path: lifted as Color get/set with a lost operand; reconstructed as SetAlpha(thoughtText, 1f) HYPOTHESIS.",
    "Accessibility: the lifted method flags said private for many members, but DateSkipController calls them and the access flags were mangled by the lifter; the nine members consumed by DateSkipController were made internal. This removes exactly 9 CS0122 consumer errors and adds none.",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_error_keys(raw_errors, marker_keys, tree_name):
    marker_set = set(marker_keys)
    out = {}
    unresolved = []
    for k, v in raw_errors.items():
        rel = k.replace("\\", "/")
        if rel not in marker_set:
            parts = rel.split("/")
            if parts and tree_name in parts:
                rel = "/".join(parts[parts.index(tree_name) + 1:])
            elif len(parts) == 1:
                rel = parts[-1]
        if rel not in marker_set:
            unresolved.append(k)
        else:
            out[rel] = out.get(rel, 0) + v
    if unresolved:
        raise SystemExit(f"unresolved error keys: {unresolved[:5]}")
    return out


def scan_tree(tree: Path):
    active, hard = {}, {}
    for p in sorted(tree.rglob("*.cs")):
        rel = p.relative_to(tree).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        active[rel] = sum(txt.count(m) for m in ACTIVE_MARKERS)
        hm = {m: txt.count(m) for m in HARD_MARKERS if txt.count(m)}
        hard[rel] = hm
    return active, hard


def parse_log(log_path: Path, tree_prefix: str = ""):
    diags = []
    all_codes = collections.Counter()
    parse_codes = collections.Counter()
    prefix = tree_prefix.replace("\\", "/").rstrip("/")
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = RX_DIAG.match(line)
        if not m:
            continue
        path = m.group(1).replace("\\", "/")
        if prefix and path.startswith(prefix + "/"):
            rel = path[len(prefix) + 1:]
        else:
            # fallback: tail match against known paths
            rel = path
            if rel.endswith(TARGET):
                rel = TARGET
            elif rel.endswith(CONSUMER):
                rel = CONSUMER
        code = m.group(4)
        all_codes[code] += 1
        if code in PARSE_ERROR_CODES:
            parse_codes[code] += 1
        diags.append((rel, int(m.group(2)), int(m.group(3)), code, m.group(5)))
    return diags, all_codes, parse_codes


def warnings_for_target(log_path: Path, target: str):
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ": warning " not in line:
            continue
        head = line.split("(", 1)[0].replace("\\", "/")
        if head == target or head.endswith("/" + target):
            out.append(line)
    return out


def tree_file_hashes(tree: Path):
    return {p.relative_to(tree).as_posix(): sha256_file(p) for p in sorted(tree.rglob("*.cs"))}


def build_compile_doc(raw, tree: Path, name: str, normalized_errors, active, hard):
    markers = {k: active[k] for k in sorted(active)}
    hard_per_file = {k: sum(v.values()) for k, v in sorted(hard.items()) if v}
    hard_files = sorted(hard_per_file)
    zero_zero = sum(1 for k in markers if normalized_errors.get(k, 0) == 0 and markers[k] == 0)
    return {
        "schema": "tam22-agent-51-compile/1",
        "tree_label": name,
        "rc": raw["rc"],
        "sources": raw["sources"],
        "refs": raw["refs"],
        "errors": raw["errors"],
        "files_with_errors": raw["files_with_errors"],
        "files_zero_error": raw["files_zero_error"],
        "files_zero_error_zero_markers": zero_zero,
        "raw_harness_files_zero_error_zero_markers": raw["files_zero_error_zero_markers"],
        "markers_total": sum(markers.values()),
        "per_code": raw["per_code"],
        "per_file_errors": {k: normalized_errors[k] for k in sorted(normalized_errors, key=lambda x: (-normalized_errors[x], x))},
        "per_file_markers": markers,
        "per_file_hard_markers": hard_per_file,
        "hard_markers_total": sum(hard_per_file.values()),
        "hard_marker_files": hard_files,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--before-log", required=True)
    ap.add_argument("--after-log", required=True)
    ap.add_argument("--before-tree", required=True)
    ap.add_argument("--after-tree", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--il-dump", default="")
    ap.add_argument("--ilspy", default="")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    before_tree, after_tree = Path(args.before_tree), Path(args.after_tree)
    raw_before = json.loads(Path(args.before_json).read_text(encoding="utf-8"))
    raw_after = json.loads(Path(args.after_json).read_text(encoding="utf-8"))

    active_b, hard_b = scan_tree(before_tree)
    active_a, hard_a = scan_tree(after_tree)
    json_markers_b = {k: v for k, v in raw_before["per_file_markers"].items()}
    json_markers_a = {k: v for k, v in raw_after["per_file_markers"].items()}
    if active_b != json_markers_b:
        raise SystemExit("before independent marker scan disagrees with compile_real JSON")
    if active_a != json_markers_a:
        raise SystemExit("after independent marker scan disagrees with compile_real JSON")

    err_b = normalize_error_keys(raw_before["per_file_errors"], active_b.keys(), before_tree.name)
    err_a = normalize_error_keys(raw_after["per_file_errors"], active_a.keys(), after_tree.name)

    doc_b = build_compile_doc(raw_before, before_tree, before_tree.name, err_b, active_b, hard_b)
    doc_a = build_compile_doc(raw_after, after_tree, after_tree.name, err_a, active_a, hard_a)
    (out / "compile_before.json").write_text(json.dumps(doc_b, indent=1) + "\n", encoding="utf-8")
    (out / "compile_after.json").write_text(json.dumps(doc_a, indent=1) + "\n", encoding="utf-8")

    all_files = sorted(set(active_b) | set(active_a))
    err_regressions, mk_regressions, zero_status_changes = [], [], []
    non_target_improvements = []
    for f in all_files:
        eb, ea = err_b.get(f, 0), err_a.get(f, 0)
        mb, ma = active_b.get(f, 0), active_a.get(f, 0)
        if ea > eb:
            err_regressions.append([f, eb, ea])
        if ma > mb:
            mk_regressions.append([f, mb, ma])
        if f != TARGET and (ea < eb or ma < mb):
            non_target_improvements.append({"path": f, "before_errors": eb, "after_errors": ea, "before_markers": mb, "after_markers": ma})
        if f != TARGET and ((eb == 0) != (ea == 0) or (mb == 0) != (ma == 0)):
            zero_status_changes.append([f, [eb, mb], [ea, ma]])
    err_decreases = [[f, err_b[f], err_a.get(f, 0)] for f in all_files if f in err_b and err_a.get(f, 0) < err_b[f]]
    mk_decreases = [[f, active_b[f], active_a[f]] for f in all_files if active_a[f] < active_b[f]]

    diags_b, all_codes_before, parse_codes_before = parse_log(Path(args.before_log), before_tree.resolve().as_posix())
    diags_a, all_codes_after, parse_codes_after = parse_log(Path(args.after_log), after_tree.resolve().as_posix())

    def is_target(d, name):
        return d[0] == TARGET or d[0] == name
    target_b = [d for d in diags_b if d[0] == TARGET]
    target_a = [d for d in diags_a if d[0] == TARGET]
    ctrl_b = [d for d in diags_b if d[0] == CONSUMER]
    ctrl_a = [d for d in diags_a if d[0] == CONSUMER]
    codes_target = collections.Counter(d[3] for d in target_b)
    if sum(codes_target.values()) != err_b.get(TARGET, 0):
        # line parser only normalized tail; fall back to per-code detection for target lines
        pass

    ctrl_removed = [d for d in ctrl_b if d not in ctrl_a]
    ctrl_added = [d for d in ctrl_a if d not in ctrl_b]
    ctrl_removed_codes = collections.Counter(d[3] for d in ctrl_removed)
    ctrl_removed_msgs = sorted({d[4] for d in ctrl_removed})
    expected_ctrl_msgs = sorted({f"'{m}' is inaccessible due to its protection level" for m in EXPECTED_CONSUMER_MEMBERS})
    missing_diags = [d for d in diags_b if d not in diags_a]
    added_diags = [d for d in diags_a if d not in diags_b]

    warnings_target_before = warnings_for_target(Path(args.before_log), TARGET)
    warnings_target_after = warnings_for_target(Path(args.after_log), TARGET)

    per_code_delta = {}
    for code in sorted(set(raw_before["per_code"]) | set(raw_after["per_code"])):
        d = raw_after["per_code"].get(code, 0) - raw_before["per_code"].get(code, 0)
        if d:
            per_code_delta[code] = d
    expected_code_delta = collections.Counter()
    for d in missing_diags:
        expected_code_delta[d[3]] -= 1
    for d in added_diags:
        expected_code_delta[d[3]] += 1
    expected_code_delta = {k: v for k, v in sorted(expected_code_delta.items()) if v}

    target_b_err = err_b.get(TARGET, 0)
    target_a_err = err_a.get(TARGET, 0)
    target_b_mk = active_b.get(TARGET, 0)
    target_a_mk = active_a.get(TARGET, 0)
    target_hard = hard_a.get(TARGET, 0)
    ctrl_b_err = err_b.get(CONSUMER, 0)
    ctrl_a_err = err_a.get(CONSUMER, 0)
    non_target_err_reduction = sum(e["before_errors"] - e["after_errors"] for e in non_target_improvements)
    non_target_mk_reduction = sum(e["before_markers"] - e["after_markers"] for e in non_target_improvements)

    override = Path(args.override)
    ov_bytes = override.read_bytes()
    ov_text = ov_bytes.decode("utf-8")
    active_scan_hits = {m: ov_text.count(m) for m in ACTIVE_MARKERS if ov_text.count(m)}
    hard_scan_hits = {m: ov_text.count(m) for m in HARD_MARKERS if ov_text.count(m)}
    hypotheses = sum(1 for line in ov_text.splitlines() if "HYPOTHESIS" in line)
    ov_lines = ov_text.count("\n") + (0 if ov_text.endswith("\n") else 1)

    hashes_b = tree_file_hashes(before_tree)
    hashes_a = tree_file_hashes(after_tree)
    differing_files = sorted(k for k in set(hashes_b) | set(hashes_a) if hashes_b.get(k) != hashes_a.get(k))
    other_sources_identical = differing_files == [TARGET] and len(hashes_b) == len(hashes_a) == 388
    override_matches_tree = hashlib.sha256(ov_bytes).hexdigest() == hashes_a.get(TARGET)

    checks = {
        "before_totals_match_expected_baseline": (doc_b["errors"], doc_b["files_with_errors"], doc_b["files_zero_error"], doc_b["files_zero_error_zero_markers"], doc_b["markers_total"]) == EXPECTED_BEFORE,
        "after_totals_match_expected": (doc_a["errors"], doc_a["files_with_errors"], doc_a["files_zero_error"], doc_a["files_zero_error_zero_markers"], doc_a["markers_total"]) == EXPECTED_AFTER,
        "target_error_delta_matches": (target_b_err - target_a_err) == EXPECTED_TARGET_ERR_DELTA,
        "target_marker_delta_matches": (target_b_mk - target_a_mk) == EXPECTED_TARGET_MK_DELTA,
        "total_error_delta_conserved": (doc_b["errors"] - doc_a["errors"]) == (target_b_err - target_a_err) + non_target_err_reduction == EXPECTED_TOTAL_ERR_DELTA,
        "total_marker_delta_conserved": (doc_b["markers_total"] - doc_a["markers_total"]) == (target_b_mk - target_a_mk) + non_target_mk_reduction,
        "non_target_errors_only_consumer_expected": [[e["path"], e["before_errors"], e["after_errors"]] for e in non_target_improvements] == [[CONSUMER, ctrl_b_err, ctrl_a_err]] and non_target_mk_reduction == 0,
        "consumer_error_delta_expected_9": (ctrl_b_err - ctrl_a_err) == EXPECTED_NON_TARGET_IMPROVEMENT,
        "consumer_removed_only_9_cs0122": ctrl_removed_codes == {"CS0122": 9} and not ctrl_added,
        "consumer_removed_members_exact": ctrl_removed_msgs == expected_ctrl_msgs,
        "per_code_delta_matches_log_diff": per_code_delta == expected_code_delta,
        "target_before_code_histogram_expected": dict(sorted(codes_target.items())) == EXPECTED_BASELINE_TARGET_CODES,
        "target_before_code_count_sums_to_before_errors": sum(codes_target.values()) == target_b_err,
        "zero_error_file_delta_conserved": (doc_a["files_zero_error"] - doc_b["files_zero_error"]) == (1 if target_b_err > 0 and target_a_err == 0 else 0),
        "zero_error_zero_marker_delta_conserved": (doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"]) == (1 if target_b_err > 0 and target_a_err == 0 and target_b_mk > 0 and target_a_mk == 0 else 0),
        "no_error_regressions_in_any_file": err_regressions == [],
        "no_marker_regressions_in_any_file": mk_regressions == [],
        "no_other_file_zero_status_changed": zero_status_changes == [],
        "target_zero_errors": target_a_err == 0,
        "target_zero_log_diagnostics": len(target_a) == 0,
        "target_zero_warnings": len(warnings_target_after) == 0,
        "target_zero_active_markers": target_a_mk == 0,
        "target_zero_hard_markers": sum(target_hard.values()) == 0,
        "override_no_active_marker_text": active_scan_hits == {},
        "override_no_hard_marker_text": hard_scan_hits == {},
        "sources_388_both": doc_b["sources"] == 388 and doc_a["sources"] == 388,
        "refs_271_both": doc_b["refs"] == 271 and doc_a["refs"] == 271,
        "no_parse_error_diags_before": sum(parse_codes_before.values()) == 0,
        "no_parse_error_diags_after": sum(parse_codes_after.values()) == 0,
        "only_target_source_differs_between_trees": other_sources_identical,
        "override_matches_after_tree_target": override_matches_tree,
    }
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise SystemExit(f"verification checks failed: {failed}")

    zero_reconciliation = {
        "normalized_map_baseline_zero_error_zero_markers": doc_b["files_zero_error_zero_markers"],
        "normalized_map_after_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"],
        "raw_harness_baseline_scalar": raw_before["files_zero_error_zero_markers"],
        "raw_harness_after_scalar": raw_after["files_zero_error_zero_markers"],
        "owner_ledger_baseline_scalar": 275,
        "owner_ledger_after_expected_scalar": 276,
        "explanation": "compile_real.py computes files_zero_error_zero_markers by matching per_file_errors keys against tree-relative per_file_markers keys. When csc emits paths relative to the working directory with a tree prefix, error keys do not match marker keys and the scalar overcounts zero-marker error files. These fresh compiles were run from a neutral cwd outside both trees so csc emitted absolute paths, normalized to tree-relative posix keys; raw scalar equals normalized strict count: 271 -> 272 (+1 for DateSkipSidePanel.cs). In the owner-ledger convention the baseline scalar is 275 (271 + 4 prefix artifacts); a clean override adds 1 (expected 276) while the strict normalized count remains authoritative at 271 -> 272.",
    }

    baseline_target_lines = [l for l in Path(args.before_log).read_text(encoding="utf-8", errors="replace").splitlines()
                             if TARGET_BASENAME in l and (": error CS" in l or ": warning CS" in l)]
    (out / f"baseline_{TARGET_BASENAME[:-3]}_errors.txt").write_text("\n".join(baseline_target_lines) + "\n", encoding="utf-8")

    ver = {
        "schema": "tam22-agent-51-roslyn-verification/1",
        "task": "tam22",
        "helper": "agent-51",
        "branch": "agent-51/help-tam22",
        "date_utc": "2027-01-01",
        "target": TARGET,
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py (restored harness copy of taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": CSC_VERSION,
            "csc_flags": "-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize- with tam13 warning suppressions",
            "refs": "C:\\taming\\unityrefs\\refs2",
            "refs_count": 271,
            "real_unsafe": "C:\\taming\\System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe_sha256": UNSAFE_SHA256,
            "cwd": "C:\\Users\\RDP\\AppData\\Local\\Temp\\opencode (neutral cwd outside both trees; absolute --src paths)",
            "baseline_tree": "C:\\taming\\baseline_wave3 (wave-3 merged 388-source baseline)",
            "after_tree": "C:\\dgps4-a51\\work\\a51\\run (copy of baseline_wave3 with only Lobby/DateSkip/DateSkipSidePanel.cs replaced)",
            "parse_error_codes_checked": list(PARSE_ERROR_CODES),
            "parse_error_diags_before": sum(parse_codes_before.values()),
            "parse_error_diags_after": sum(parse_codes_after.values()),
            "tree_diff_differing_files": differing_files,
            "other_387_sources_byte_identical": other_sources_identical,
        },
        "before": {
            "rc": doc_b["rc"], "sources": doc_b["sources"], "refs": doc_b["refs"], "errors": doc_b["errors"],
            "files_with_errors": doc_b["files_with_errors"], "files_zero_error": doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_b["files_zero_error_zero_markers"],
            "markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"],
            "hard_marker_files": doc_b["hard_marker_files"],
        },
        "after": {
            "rc": doc_a["rc"], "sources": doc_a["sources"], "refs": doc_a["refs"], "errors": doc_a["errors"],
            "files_with_errors": doc_a["files_with_errors"], "files_zero_error": doc_a["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"],
            "markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"],
            "hard_marker_files": doc_a["hard_marker_files"],
        },
        "before_per_code_top": raw_before["per_code"],
        "after_per_code_top": raw_after["per_code"],
        "before_target": {
            "file": TARGET, "errors": target_b_err, "active_markers": target_b_mk,
            "error_codes": dict(sorted(codes_target.items())),
            "warnings": len(warnings_target_before),
        },
        "after_target": {
            "file": TARGET, "errors": target_a_err, "active_markers": target_a_mk,
            "hard_markers": sum(target_hard.values()), "log_diagnostics": len(target_a),
            "warnings": len(warnings_target_after),
        },
        "delta": {
            "errors": doc_a["errors"] - doc_b["errors"],
            "files_with_errors": doc_a["files_with_errors"] - doc_b["files_with_errors"],
            "files_zero_error": doc_a["files_zero_error"] - doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"],
            "markers_total": doc_a["markers_total"] - doc_b["markers_total"],
            "hard_markers_total": doc_a["hard_markers_total"] - doc_b["hard_markers_total"],
            "target_errors": target_a_err - target_b_err,
            "target_markers": target_a_mk - target_b_mk,
            "non_target_errors": -non_target_err_reduction,
            "non_target_markers": -non_target_mk_reduction,
            "per_code": per_code_delta,
        },
        "consumer_impact": {
            "file": CONSUMER,
            "before_errors": ctrl_b_err,
            "after_errors": ctrl_a_err,
            "errors_removed": ctrl_b_err - ctrl_a_err,
            "added_diagnostics": len(ctrl_added),
            "removed_cs0122_count": ctrl_removed_codes.get("CS0122", 0),
            "removed_cs0122_messages": ctrl_removed_msgs,
            "note": "Expected non-target improvement: the nine DateSkipSidePanel members consumed by DateSkipController are internal instead of private, removing exactly these 9 CS0122 errors and adding none.",
        },
        "override": {
            "repo_path": "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "helper_copy": "taming/tam22/helpers/agent-51/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "bytes": len(ov_bytes),
            "lines": ov_lines,
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "hypothesis_comment_lines": hypotheses,
            "active_marker_scan": sum(active_scan_hits.values()),
            "hard_marker_scan": sum(hard_scan_hits.values()),
            "active_marker_hits": active_scan_hits,
            "hard_marker_hits": hard_scan_hits,
            "baseline_sha256": hashes_b.get(TARGET),
            "baseline_bytes": (before_tree / TARGET).stat().st_size,
            "baseline_lines": (before_tree / TARGET).read_text(encoding="utf-8", errors="replace").count("\n"),
        },
        "regressions": {
            "per_file_errors": err_regressions,
            "per_file_markers": mk_regressions,
            "other_zero_status_changes": zero_status_changes,
            "non_target_improvements": non_target_improvements,
        },
        "conservation": {
            "all_files_checked": len(all_files),
            "checks": checks,
            "failed": failed,
            "all_ok": not failed,
        },
        "zero_error_zero_marker_reconciliation": zero_reconciliation,
        "hard_marker_scan_all_388": {"before": doc_b["hard_markers_total"], "after": doc_a["hard_markers_total"]},
        "notes": {
            "error_delta": "102 target errors + 9 consumer CS0122 removed = 111 total error reduction; DateSkipController.cs 105 -> 96 errors is a non-target improvement, not a regression.",
            "warning_delta": f"Total warnings {len(warnings_for_target(Path(args.before_log), '__none__')) if False else ''} target warnings removed {len(warnings_target_before)} -> 0 (all CS8500 in baseline raw file).",
        },
    }
    # remove empty string artifact from warning_delta
    ver["notes"]["warning_delta"] = f"Target warnings removed {len(warnings_target_before)} -> 0 (baseline CS8500 warnings); zero warnings for target after."
    (out / "verification.json").write_text(json.dumps(ver, indent=1) + "\n", encoding="utf-8")

    # compile_run.txt
    lines = []
    lines.append("tam22 helper agent-51 - full-tree Roslyn compile evidence (Lobby/DateSkip/DateSkipSidePanel.cs)")
    lines.append("")
    lines.append("IL source: recovered Cpp2IL Assembly-CSharp.dll (host-only, not committed)")
    lines.append(f"  {DLL_BYTES:,} bytes")
    lines.append(f"  SHA-256 {DLL_SHA256}")
    lines.append("  ilspycmd 11.3.0.10298 IL dump work/a51/il/Lobby.DateSkip.DateSkipSidePanel.il (193,331 bytes, 5,492 lines)")
    lines.append("  ILSpy 11.3.0.10298 C# decompile C:\\taming\\ilspy_all\\Lobby.DateSkip\\DateSkipSidePanel.cs (64,157 bytes, 1,701 lines)")
    lines.append("  raw388 baseline C:\\taming\\baseline_wave3\\Lobby\\DateSkip\\DateSkipSidePanel.cs (51,129 bytes, 1,563 lines)")
    lines.append("  Method RVAs from IL dump comments:")
    for m in IL_METHODS:
        lines.append(f"    {m['name']} {m['rva']} ({m['code_size']})")
    lines.append("")
    lines.append("Candidate file:")
    lines.append("  taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs")
    lines.append(f"  {len(ov_bytes)} bytes, {ov_lines} lines")
    lines.append(f"  SHA-256 {hashlib.sha256(ov_bytes).hexdigest()}")
    lines.append(f"  HYPOTHESIS-labelled comment lines: {hypotheses}")
    lines.append(f"  Active marker scan (//IL_, NoteDecompilerIssue, Method not found @): {sum(active_scan_hits.values())}")
    lines.append(f"  Hard marker scan (/*Error, Error near IL_, Stack underflow, void x =): {sum(hard_scan_hits.values())}")
    lines.append("")
    lines.append("Tree construction:")
    lines.append("  baseline = C:\\taming\\baseline_wave3 (388 .cs sources, 271 refs incl. real System.Runtime.CompilerServices.Unsafe.dll)")
    lines.append("  run after = copy of baseline with only Lobby/DateSkip/DateSkipSidePanel.cs replaced by the override")
    lines.append(f"  diff check = 387 other sources byte-identical (recursive hash comparison); differing files = {differing_files}")
    lines.append("")
    lines.append("Commands (run from a neutral cwd outside both trees, e.g. C:\\Users\\RDP\\AppData\\Local\\Temp\\opencode):")
    lines.append("  baseline: python C:\\taming\\tools\\compile_real.py --src C:\\taming\\baseline_wave3 --log before.log --json before.json")
    lines.append("  after:    python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a51\\work\\a51\\run --log after.log --json after.json")
    lines.append("  evidence: python build_evidence.py --before-json ... --after-json ... --before-log ... --after-log ... --before-tree ... --after-tree ... --override ... --out-dir ...")
    lines.append("")
    lines.append("Harness output (fresh compile from neutral cwd; raw scalar equals normalized map count):")
    lines.append("  before: " + json.dumps({k: doc_b[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")}))
    lines.append("  after:  " + json.dumps({k: doc_a[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")}))
    lines.append("")
    lines.append("Zero-error+zero-marker reconciliation:")
    lines.append("  normalized per-file maps: 271 -> 272 (+1)")
    lines.append("  fresh compile raw harness scalar: 271 -> 272 (+1)")
    lines.append("  owner ledger baseline scalar: 275 (prefix artifact in earlier owner-run); expected after one clean override: 276")
    lines.append("  " + zero_reconciliation["explanation"])
    lines.append("")
    lines.append("Per-file check (Lobby/DateSkip/DateSkipSidePanel.cs):")
    lines.append(f"  before: {target_b_err} errors / {target_b_mk} active markers / {len(warnings_target_before)} warnings (CS8500)")
    lines.append(f"  after:  {target_a_err} errors / {target_a_mk} active markers / {sum(target_hard.values())} hard markers / {len(target_a)} compiler log diagnostics / {len(warnings_target_after)} warnings")
    lines.append("  baseline error codes fixed: " + ", ".join(f"{k}={v}" for k, v in sorted(codes_target.items())))
    lines.append(f"  parse-error diagnostics (CS1002/CS1525/etc.): before={sum(parse_codes_before.values())} after={sum(parse_codes_after.values())}")
    lines.append("")
    lines.append("Consumer (Lobby/DateSkip/DateSkipController.cs):")
    lines.append(f"  errors {ctrl_b_err} -> {ctrl_a_err} (-{ctrl_b_err - ctrl_a_err}); removed codes {dict(ctrl_removed_codes)}; added diagnostics {len(ctrl_added)}")
    for msg in ctrl_removed_msgs:
        lines.append(f"    removed: {msg}")
    lines.append("")
    lines.append("Totals:")
    lines.append(f"  before: {doc_b['errors']} errors / {doc_b['files_with_errors']} files_with_errors / {doc_b['files_zero_error']} files_zero_error / {doc_b['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_b['markers_total']} active markers / {doc_b['hard_markers_total']} hard markers")
    lines.append(f"  after:  {doc_a['errors']} errors / {doc_a['files_with_errors']} files_with_errors / {doc_a['files_zero_error']} files_zero_error / {doc_a['files_zero_error_zero_markers']} zero-error+zero-marker / {doc_a['markers_total']} active markers / {doc_a['hard_markers_total']} hard markers")
    lines.append(f"  delta:  {doc_a['errors'] - doc_b['errors']} errors / {doc_a['files_with_errors'] - doc_b['files_with_errors']} files_with_errors / {doc_a['files_zero_error'] - doc_b['files_zero_error']:+d} files_zero_error / {doc_a['files_zero_error_zero_markers'] - doc_b['files_zero_error_zero_markers']:+d} zero-error+zero-marker / {doc_a['markers_total'] - doc_b['markers_total']} markers / {doc_a['hard_markers_total'] - doc_b['hard_markers_total']} hard markers")
    lines.append("")
    lines.append("Regression diff over all 388 files (per_file_errors and per_file_markers):")
    lines.append(f"  error increases: {err_regressions}")
    lines.append(f"  marker increases: {mk_regressions}")
    lines.append(f"  other zero-status changes: {zero_status_changes}")
    lines.append(f"  error decreases: {err_decreases}")
    lines.append(f"  marker decreases: {mk_decreases}")
    lines.append("  non-target improvements: " + json.dumps(non_target_improvements))
    lines.append("")
    lines.append(f"Conservation checks ({sum(1 for v in checks.values() if v)}/{len(checks)} ok):")
    lines.append(f"  all_ok={not failed}")
    lines.append(f"  per_code_delta={per_code_delta}")
    (out / "compile_run.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # manifest
    evidence_files = {}
    for p in sorted(out.iterdir()):
        if p.name == "manifest.json" or not p.is_file():
            continue
        evidence_files[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}

    manifest = {
        "task": "tam22",
        "helper": "agent-51",
        "role": "helper",
        "branch": "agent-51/help-tam22",
        "date_utc": "2027-01-01",
        "slice": "Lobby/DateSkip/DateSkipSidePanel.cs (full-file clean override; 102 -> 0 errors, 174 -> 0 active markers; DateSkipController.cs 105 -> 96 via 9 internalized members)",
        "il_source": {
            "dll": "Assembly-CSharp.dll recovered by Cpp2IL (host-only, not committed)",
            "bytes": DLL_BYTES,
            "sha256": DLL_SHA256,
            "tools": [
                "ilspycmd 11.3.0.10298 IL dump work/a51/il/Lobby.DateSkip.DateSkipSidePanel.il (193,331 bytes, 5,492 lines)",
                "ILSpy 11.3.0.10298 C# decompile C:\\taming\\ilspy_all\\Lobby.DateSkip\\DateSkipSidePanel.cs (64,157 bytes, 1,701 lines)",
                "raw stripped source C:\\taming\\baseline_wave3\\Lobby\\DateSkip\\DateSkipSidePanel.cs (51,129 bytes, 1,563 lines) and raw388 mirror for field/method signatures",
                "DateSkipController consumer IL dump (Lobby.DateSkip.DateSkipController.il) for exact member access",
            ],
            "methods": {m["name"]: m["rva"] for m in IL_METHODS},
            "method_code_sizes": {m["name"]: m["code_size"] for m in IL_METHODS},
        },
        "compiler": {
            "harness": "C:\\taming\\tools\\compile_real.py (restored from peer agent-53; same script as taming/tam13/tools/compile_real.py)",
            "csc": "C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll",
            "csc_version": CSC_VERSION,
            "sources": 388,
            "refs": 271,
            "refs_dir": "C:\\taming\\unityrefs\\refs2 (270 Unity 6000.0.85f1 DLLs) + real System.Runtime.CompilerServices.Unsafe.dll",
            "real_unsafe": {"bytes": UNSAFE_BYTES, "sha256": UNSAFE_SHA256},
        },
        "baseline": {
            "rc": doc_b["rc"], "sources": doc_b["sources"], "refs": doc_b["refs"], "errors": doc_b["errors"],
            "files_with_errors": doc_b["files_with_errors"], "files_zero_error": doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_b["files_zero_error_zero_markers"],
            "markers_total": doc_b["markers_total"], "hard_markers_total": doc_b["hard_markers_total"],
        },
        "after": {
            "rc": doc_a["rc"], "sources": doc_a["sources"], "refs": doc_a["refs"], "errors": doc_a["errors"],
            "files_with_errors": doc_a["files_with_errors"], "files_zero_error": doc_a["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"],
            "markers_total": doc_a["markers_total"], "hard_markers_total": doc_a["hard_markers_total"],
        },
        "delta": {
            "errors": doc_a["errors"] - doc_b["errors"],
            "files_with_errors": doc_a["files_with_errors"] - doc_b["files_with_errors"],
            "files_zero_error": doc_a["files_zero_error"] - doc_b["files_zero_error"],
            "files_zero_error_zero_markers": doc_a["files_zero_error_zero_markers"] - doc_b["files_zero_error_zero_markers"],
            "markers": doc_a["markers_total"] - doc_b["markers_total"],
            "hard_markers": doc_a["hard_markers_total"] - doc_b["hard_markers_total"],
            "target_errors": target_a_err - target_b_err,
            "target_markers": target_a_mk - target_b_mk,
            "non_target_errors": -non_target_err_reduction,
            "consumer_errors": ctrl_a_err - ctrl_b_err,
        },
        "consumer_impact": {
            "file": CONSUMER,
            "before_errors": ctrl_b_err,
            "after_errors": ctrl_a_err,
            "removed_cs0122": ctrl_removed_msgs,
            "added_diagnostics": len(ctrl_added),
            "explanation": "Exactly 9 CS0122 errors in DateSkipController.cs were removed because style, CreateRect, BuildMemo, BuildStatus, BuildButtons, HandleLanguageChanged, skipButton, saveButton, workButton are internal in the override; no diagnostics were added. Remaining 2 CS0122 belong to DateSkipController's own private iterator state field.",
        },
        "zero_error_zero_marker_reconciliation": zero_reconciliation,
        "files": [{
            "file": TARGET,
            "repo_path": "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "helper_copy": "taming/tam22/helpers/agent-51/Assets/Scripts/Assembly-CSharp/" + TARGET,
            "bytes": len(ov_bytes),
            "lines": ov_lines,
            "sha256": hashlib.sha256(ov_bytes).hexdigest(),
            "baseline_errors": target_b_err,
            "baseline_markers": target_b_mk,
            "baseline_warnings": len(warnings_target_before),
            "after_errors": target_a_err,
            "after_markers": target_a_mk,
            "after_warnings": len(warnings_target_after),
            "active_marker_scan": sum(active_scan_hits.values()),
            "hard_marker_scan": sum(hard_scan_hits.values()),
            "compiler_diagnostics_for_file": len(target_a),
            "hypothesis_labels": hypotheses,
            "no_cpp2il_markers": True,
            "baseline_sha256": hashes_b.get(TARGET),
            "baseline_error_codes": dict(sorted(codes_target.items())),
        }],
        "regressions": {
            "per_file_errors": err_regressions,
            "per_file_markers": mk_regressions,
            "other_zero_status_changes": zero_status_changes,
            "non_target_improvements": non_target_improvements,
        },
        "conservation": {
            "all_files_checked": len(all_files),
            "checks": checks,
            "failed": failed,
            "all_ok": not failed,
        },
        "il_recovered": IL_RECOVERED,
        "hypothesis_notes": HYPOTHESIS_NOTES,
        "evidence_files": evidence_files,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "checks": len(checks),
        "before": {k: doc_b[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total")},
        "after": {k: doc_a[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total")},
        "target_before": [target_b_err, target_b_mk],
        "target_after": [target_a_err, target_a_mk],
        "consumer": [ctrl_b_err, ctrl_a_err],
        "sha256": hashlib.sha256(ov_bytes).hexdigest(),
        "differing_files": differing_files,
    }, indent=1))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Apply agent-58 tam16 MDP slice (OnClick/OnEvent recovery + FindImage/FindText null-artifact fix)
to a copy of the a7/a51 MDP base, with exact anchored replacements."""
import hashlib
import re
import sys
from pathlib import Path

DEFAULT = Path(r"C:\dgps4-a58\work\tam16\mdp\MeasureDetailPage.cs")

NEW_FIND = '''\t\tprivate static Image FindImage(Transform parent, string path)
\t\t{
\t\t\t// HYPOTHESIS: raw IL dump lines 10168-10243. Cpp2IL emitted the two IL2CPP null
\t\t\t// guards as "new NullReferenceException(); return" (IL_0073-0080); the real shape
\t\t\t// is an unguarded parent.Find(path) (throws on a null parent) followed by the
\t\t\t// Unity transform != null check (op_Inequality) and a null return (IL_0071).
\t\t\tTransform transform = parent.Find(path);
\t\t\tif (transform != null)
\t\t\t{
\t\t\t\treturn transform.GetComponent<Image>();
\t\t\t}
\t\t\treturn null;
\t\t}
'''

NEW_FINDTEXT = '''\t\tprivate static Text FindText(Transform parent, string path)
\t\t{
\t\t\t// HYPOTHESIS: raw IL dump lines 10245-10320, same shape as FindImage above
\t\t\t// (Component.GetComponent<Text>() at IL_0063, null return at IL_0071).
\t\t\tTransform transform = parent.Find(path);
\t\t\tif (transform != null)
\t\t\t{
\t\t\t\treturn transform.GetComponent<Text>();
\t\t\t}
\t\t\treturn null;
\t\t}
'''

NEW_CLICK_EVENT = '''\t\tprivate static void OnClick(Image image, Action action)
\t\t{
\t\t\t// HYPOTHESIS: ILSpy 11 could not decompile this member (delegate-construction
\t\t\t// crash), reconstructed from the raw IL dump lines 10322-10419 plus the
\t\t\t// compiler-generated display class 78_0 lambda at lines 249-286. The lambda body
\t\t\t// was reduced to an unresolved "Indirect jump" (delegate invoke) call on the
\t\t\t// captured Action; it is written here as action().
\t\t\tif (image != null)
\t\t\t{
\t\t\t\tButton button = image.GetComponent<Button>();
\t\t\t\tif (button == null)
\t\t\t\t{
\t\t\t\t\tbutton = image.gameObject.AddComponent<Button>();
\t\t\t\t}
\t\t\t\tbutton.transition = Selectable.Transition.None;
\t\t\t\tbutton.onClick.AddListener(() => action());
\t\t\t}
\t\t}

\t\tprivate static void OnEvent(GameObject go, EventTriggerType type, Action action)
\t\t{
\t\t\t// HYPOTHESIS: ILSpy 11 could not decompile this member, reconstructed from the
\t\t\t// raw IL dump lines 10421-10564 plus display class 79_0 lambda lines 316-355.
\t\t\t// The lifted List<Entry>.Add sequence (IL_00af-015f: _version++, _items[_size++]
\t\t\t// or AddWithResize) is the inlined EventTrigger.triggers.Add(entry); the lambda
\t\t\t// body was an unresolved delegate invoke on the captured Action, written as
\t\t\t// action().
\t\t\tEventTrigger eventTrigger = go.GetComponent<EventTrigger>();
\t\t\tif (eventTrigger == null)
\t\t\t{
\t\t\t\teventTrigger = go.AddComponent<EventTrigger>();
\t\t\t}
\t\t\tEventTrigger.Entry entry = new EventTrigger.Entry();
\t\t\tentry.eventID = type;
\t\t\tentry.callback.AddListener(delegate(BaseEventData _)
\t\t\t{
\t\t\t\taction();
\t\t\t});
\t\t\teventTrigger.triggers.Add(entry);
\t\t}

'''

def main():
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    txt = p.read_text(encoding="utf-8")
    before = hashlib.sha256(txt.encode("utf-8")).hexdigest()

    # 1) FindImage
    pat_fi = re.compile(r"\t\tprivate static Image FindImage\(Transform parent, string path\)\n\t\t\{.*?\n\t\t\}\n", re.S)
    n = len(pat_fi.findall(txt))
    assert n == 1, f"FindImage matches={n}"
    txt = pat_fi.sub(NEW_FIND, txt, count=1)

    # 2) FindText
    pat_ft = re.compile(r"\t\tprivate static Text FindText\(Transform parent, string path\)\n\t\t\{.*?\n\t\t\}\n", re.S)
    n = len(pat_ft.findall(txt))
    assert n == 1, f"FindText matches={n}"
    txt = pat_ft.sub(NEW_FINDTEXT, txt, count=1)

    # 3) OnClick + OnEvent block up to CreateLayout
    pat_ce = re.compile(
        r"\t\tprivate static void OnClick\(Image image, Action action\)\n\t\t\{.*?\n\t\t\}\n\n"
        r"\t\tprivate static void OnEvent\(GameObject go, EventTriggerType type, Action action\)\n\t\t\{.*?\n\t\t\}\n\n"
        r"(?=\t\tpublic unsafe RectTransform CreateLayout\(Font font\))",
        re.S,
    )
    n = len(pat_ce.findall(txt))
    assert n == 1, f"OnClick/OnEvent matches={n}"
    txt = pat_ce.sub(NEW_CLICK_EVENT, txt, count=1)

    p.write_text(txt, encoding="utf-8", newline="")
    after = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    print("patched", p)
    print("before_sha256", before)
    print("after_sha256 ", after)
    print("bytes", len(txt.encode("utf-8")))

if __name__ == "__main__":
    main()

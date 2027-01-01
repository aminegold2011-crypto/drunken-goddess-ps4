import pathlib, re

P = pathlib.Path(__import__("os").environ.get("TAM08_DEMO_FILE", r"C:\taming\combined\DemoShowcase.cs"))
s = P.read_text(encoding="utf-8")

def replace_between(start, end, new):
    global s
    i = s.find(start)
    assert i >= 0, ("start not found", start[:60])
    assert s.find(start, i + 1) == -1, ("start not unique", start[:60])
    j = s.find(end, i)
    assert j > i, ("end not found", end[:60])
    s = s[:i] + new + s[j:]

# ---------------- ShowShots.MoveNext ----------------
replace_between(
    "\t\tprivate unsafe bool MoveNext()\n\t\t{\n\t\t\tDemoShowcase demoShowcase = _003C_003E4__this;\n\t\t\tbool flag = _003C_003E1__state == 0;\n\t\t\tobject obj3 = default;",
    "\n\t\tbool IEnumerator.MoveNext()",
    """\t\tprivate bool MoveNext()
\t\t{
\t\t\tDemoShowcase demoShowcase = _003C_003E4__this;
\t\t\tif (_003C_003E1__state == 0)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\tif (demoShowcase == null || demoShowcase.clickHint == null || shots == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tstring text = UIText.Get("ui.demo.click");
\t\t\t\tdemoShowcase.clickHint.text = text;
\t\t\t\t_003Cindex_003E5__2 = 0;
\t\t\t\t_003Ctimer_003E5__4 = 0f;
\t\t\t\t_003Clast_003E5__3 = shots.Count - 1;
\t\t\t\t_003Cshown_003E5__5 = 0f;
\t\t\t\t_003Ct_003E5__6 = 0f;
\t\t\t\tdemoShowcase.requestedShot = -1;
\t\t\t\tdemoShowcase.SetDots(shots, _003Cindex_003E5__2);
\t\t\t\tif (demoShowcase.clickHint == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
\t\t\t\t_003C_003E2__current = null;
\t\t\t\t_003C_003E1__state = 1;
\t\t\t\treturn true;
\t\t\t}
\t\t\tif (_003C_003E1__state == 2)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\t_003Ct_003E5__6 += Time.unscaledDeltaTime;
\t\t\t\tgoto IL_FADE;
\t\t\t}
\t\t\tif (_003C_003E1__state != 1 && _003C_003E1__state != 3)
\t\t\t{
\t\t\t\treturn false;
\t\t\t}
\t\t\t_003C_003E1__state = -1;
\t\t\t_003Ctimer_003E5__4 += Time.unscaledDeltaTime;
\t\t\t_003Cshown_003E5__5 += Time.unscaledDeltaTime;
\t\t\tbool showHint = _003Cshown_003E5__5 >= 3f;
\t\t\tif (demoShowcase == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tif (showHint)
\t\t\t{
\t\t\t\tdemoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);
\t\t\t}
\t\t\tif (demoShowcase.clickHint == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tif (showHint && ClickedOutside(demoShowcase.dotRow))
\t\t\t{
\t\t\t\treturn false;
\t\t\t}
\t\t\tint nextShot;
\t\t\tif (demoShowcase.requestedShot >= 0)
\t\t\t{
\t\t\t\tnextShot = demoShowcase.requestedShot;
\t\t\t\tdemoShowcase.requestedShot = -1;
\t\t\t}
\t\t\telse
\t\t\t{
\t\t\t\tif (_003Cindex_003E5__2 >= _003Clast_003E5__3 || _003Ctimer_003E5__4 < demoShowcase.poseSeconds)
\t\t\t\t{
\t\t\t\t\tgoto IL_NEXT_FRAME;
\t\t\t\t}
\t\t\t\tnextShot = _003Cindex_003E5__2 + 1;
\t\t\t}
\t\t\tif (nextShot != _003Cindex_003E5__2)
\t\t\t{
\t\t\t\t_003Cindex_003E5__2 = nextShot;
\t\t\t\tdemoShowcase.SetDots(shots, nextShot);
\t\t\t\tSprite sprite = shots[_003Cindex_003E5__2];
\t\t\t\tif (demoShowcase.slideImageNext == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tdemoShowcase.slideImageNext.sprite = sprite;
\t\t\t\tGameObject nextObject = demoShowcase.slideImageNext.gameObject;
\t\t\t\tif (nextObject == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tnextObject.SetActive(value: true);
\t\t\t\t_003Ct_003E5__6 = 0f;
\t\t\t\tgoto IL_FADE;
\t\t\t}
\t\tIL_NEXT_FRAME:
\t\t\t_003C_003E2__current = null;
\t\t\t_003C_003E1__state = 3;
\t\t\treturn true;
\t\tIL_FADE:
\t\t\tif (demoShowcase.poseFadeSeconds > _003Ct_003E5__6)
\t\t\t{
\t\t\t\tif (demoShowcase.slideImageNext == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tdemoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
\t\t\t\t_003C_003E2__current = null;
\t\t\t\t_003C_003E1__state = 2;
\t\t\t\treturn true;
\t\t\t}
\t\t\tSprite currentSprite = shots[_003Cindex_003E5__2];
\t\t\tif (demoShowcase.slideImage == null || demoShowcase.slideImageNext == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tdemoShowcase.slideImage.sprite = currentSprite;
\t\t\tGameObject nextObject2 = demoShowcase.slideImageNext.gameObject;
\t\t\tif (nextObject2 == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tnextObject2.SetActive(value: false);
\t\t\t_003Ctimer_003E5__4 = 0f;
\t\t\tgoto IL_NEXT_FRAME;
\t\t}
"""
)

# ---------------- WaitClick.MoveNext ----------------
replace_between(
    "\t\tprivate unsafe bool MoveNext()\n\t\t{\n\t\t\tDemoShowcase demoShowcase = _003C_003E4__this;\n\t\t\tbool flag = _003C_003E1__state == 0;\n\t\t\tif (!flag)",
    "\n\t\tbool IEnumerator.MoveNext()",
    """\t\tprivate bool MoveNext()
\t\t{
\t\t\tDemoShowcase demoShowcase = _003C_003E4__this;
\t\t\tif (_003C_003E1__state == 0)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\tif (demoShowcase == null || demoShowcase.clickHint == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tstring text = UIText.Get(hintKey);
\t\t\t\tdemoShowcase.clickHint.text = text;
\t\t\t\tdemoShowcase.SetFont(demoShowcase.clickHint);
\t\t\t\tdemoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
\t\t\t\t_003Ct_003E5__3 = 0f;
\t\t\t}
\t\t\telse if (_003C_003E1__state == 1)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\t_003Ct_003E5__3 += Time.unscaledDeltaTime;
\t\t\t}
\t\t\telse if (_003C_003E1__state == 2)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\tgoto IL_WAIT_CLICK;
\t\t\t}
\t\t\telse
\t\t\t{
\t\t\t\treturn false;
\t\t\t}
\t\t\tif (lockSeconds > _003Ct_003E5__3)
\t\t\t{
\t\t\t\t_003C_003E2__current = null;
\t\t\t\t_003C_003E1__state = 1;
\t\t\t\treturn true;
\t\t\t}
\t\t\t_003Cshown_003E5__2 = 0f;
\t\tIL_WAIT_CLICK:
\t\t\tif (ClickedOutside(except))
\t\t\t{
\t\t\t\treturn false;
\t\t\t}
\t\t\t_003Cshown_003E5__2 += Time.unscaledDeltaTime;
\t\t\tif (demoShowcase == null || demoShowcase.clickHint == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tdemoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
\t\t\t_003C_003E2__current = null;
\t\t\t_003C_003E1__state = 2;
\t\t\treturn true;
\t\t}
"""
)

# ---------------- ClickedOutside + Breathing ----------------
replace_between(
    "\tprivate static bool ClickedOutside(RectTransform except)",
    "\tprivate unsafe Color Breathing(float t)",
    """\tprivate static bool ClickedOutside(RectTransform except)
\t{
\t\tif (!Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
\t\t{
\t\t\tif (!Input.GetMouseButtonDown(0))
\t\t\t{
\t\t\t\treturn false;
\t\t\t}
\t\t\tif (except != null)
\t\t\t{
\t\t\t\tGameObject gameObject = except.gameObject;
\t\t\t\tif (gameObject != null && gameObject.activeInHierarchy)
\t\t\t\t{
\t\t\t\t\tCanvas componentInParent = except.GetComponentInParent<Canvas>();
\t\t\t\t\tif (componentInParent != null)
\t\t\t\t\t{
\t\t\t\t\t\tCanvas rootCanvas = componentInParent.rootCanvas;
\t\t\t\t\t\tif (rootCanvas != null)
\t\t\t\t\t\t{
\t\t\t\t\t\t\tCamera cam = ((rootCanvas.renderMode == RenderMode.ScreenSpaceOverlay) ? null : rootCanvas.worldCamera);
\t\t\t\t\t\t\tVector3 mousePosition = Input.mousePosition;
\t\t\t\t\t\t\tbool inside = RectTransformUtility.RectangleContainsScreenPoint(except, mousePosition, cam);
\t\t\t\t\t\t\treturn !inside;
\t\t\t\t\t\t}
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t}
\t\treturn true;
\t}

"""
)

# ---------------- Breathing ----------------
replace_between(
    "\tprivate unsafe Color Breathing(float t)",
    "\n\tprivate unsafe void SetDots(List<Sprite> shots, int index)",
    """\tprivate Color Breathing(float t)
\t{
\t\tfloat wave = (Mathf.Sin(t * 3f) + 1f) * 0.5f;
\t\treturn WithAlpha(textColor, 0.35f + 0.65f * wave);
\t}
"""
)

# ---------------- SetDots ----------------
replace_between(
    "\tprivate unsafe void SetDots(List<Sprite> shots, int index)",
    "\n\t[IteratorStateMachine(typeof(_003CWaitClick_003Ed__63))]",
    """\tprivate void SetDots(List<Sprite> shots, int index)
\t{
\t\tforeach (Transform child in dotRow)
\t\t{
\t\t\tif (child == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tGameObject childObject = child.gameObject;
\t\t\tif (childObject == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tchildObject.SetActive(value: false);
\t\t\tUnityEngine.Object.Destroy(child.gameObject);
\t\t}
\t\tdotRow.gameObject.SetActive(shots.Count > 1);
\t\tfor (int i = 0; i < shots.Count; i++)
\t\t{
\t\t\tint shot = i;
\t\t\tColor normal = ((i == index) ? textColor : subTextColor);
\t\t\tColor hover = textColor;
\t\t\tAction onClick = delegate
\t\t\t{
\t\t\t\trequestedShot = shot;
\t\t\t};
\t\t\tText text = NewTextButton(dotRow, "●", 22, normal, hover, onClick);
\t\t\tGameObject dotObject = text.gameObject;
\t\t\tLayoutElement layoutElement = dotObject.AddComponent<LayoutElement>();
\t\t\tlayoutElement.minHeight = 36f;
\t\t\tlayoutElement.minWidth = 36f;
\t\t}
\t}
"""
)

# ---------------- ShowCard ----------------
replace_between(
    "\tprivate unsafe void ShowCard(string title, string sub, bool ending)",
    "\n\tprivate unsafe void ShowSlide(Slide slide, Color accent, List<Sprite> shots)",
    """\tprivate void ShowCard(string title, string sub, bool ending)
\t{
\t\tslideGroup.gameObject.SetActive(value: false);
\t\tcardGroup.gameObject.SetActive(value: true);
\t\tcardTitle.text = title;
\t\tcardSub.text = sub;
\t\tSetFont(cardTitle);
\t\tSetFont(cardSub);
\t\tclickHint.gameObject.SetActive(value: true);
\t\tdotRow.gameObject.SetActive(value: false);
\t\tcardGroup.blocksRaycasts = ending;
\t\tcardGroup.interactable = ending;
\t\tfloat offsetY = (ending ? 52f : 0f);
\t\tcardContent.anchoredPosition = new Vector2(0f, offsetY);
\t\tforeach (Transform child in linkRow)
\t\t{
\t\t\tGameObject childObject = child.gameObject;
\t\t\tif (childObject == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tchildObject.SetActive(value: false);
\t\t\tUnityEngine.Object.Destroy(child.gameObject);
\t\t}
\t\tlinkRow.gameObject.SetActive(ending);
\t\tif (!ending)
\t\t{
\t\t\treturn;
\t\t}
\t\tforeach (Link link in links)
\t\t{
\t\t\tif (link == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\t_003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();
\t\t\tCS_0024_003C_003E8__locals4.url = link.url;
\t\t\tif (!string.IsNullOrEmpty(CS_0024_003C_003E8__locals4.url))
\t\t\t{
\t\t\t\tAction onClick = CS_0024_003C_003E8__locals4._003CShowCard_003Eb__0;
\t\t\t\tNewTextButton(linkRow, link.label, 32, textColor, Color.white, onClick);
\t\t\t}
\t\t}
\t}
"""
)

# ---------------- ShowSlide ----------------
replace_between(
    "\tprivate unsafe void ShowSlide(Slide slide, Color accent, List<Sprite> shots)",
    "\n\tprivate void GoToTitle()",
    """\tprivate void ShowSlide(Slide slide, Color accent, List<Sprite> shots)
\t{
\t\tcardGroup.gameObject.SetActive(value: false);
\t\tslideGroup.gameObject.SetActive(value: true);
\t\tclickHint.gameObject.SetActive(value: true);
\t\tSprite sprite = ((shots.Count > 0) ? shots[0] : null);
\t\tslideImage.sprite = sprite;
\t\tslideImage.color = Color.white;
\t\tslideImageNext.gameObject.SetActive(value: false);
\t\tzoomRoot.localScale = Vector3.one;
\t\tslideAccent.color = accent;
\t\tstring title = UIText.Get(slide.titleKey);
\t\tslideTitle.text = title;
\t\tslideTitle.color = textColor;
\t\tstring caption = UIText.Get(slide.captionKey);
\t\tslideCaption.text = caption;
\t\tSetFont(slideTitle);
\t\tSetFont(slideCaption);
\t}
"""
)

# ---------------- NewTextButton ----------------
replace_between(
    "\tprivate Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)",
    "\n\tprivate Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)",
    """\tprivate Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
\t{
\t\tText text = NewText("Button", parent, Vector2.zero, Vector2.zero, size, normal, TextAnchor.MiddleCenter);
\t\ttext.horizontalOverflow = HorizontalWrapMode.Overflow;
\t\ttext.raycastTarget = true;
\t\ttext.text = label;
\t\tButton button = text.gameObject.AddComponent<Button>();
\t\tbutton.transition = Selectable.Transition.None;
\t\tbutton.onClick.AddListener(delegate
\t\t{
\t\t\tonClick();
\t\t});
\t\tButtonFx buttonFx = text.gameObject.AddComponent<ButtonFx>();
\t\tbuttonFx.Setup(1.05f, null, default(Color), default(Color), text, normal, hover);
\t\treturn text;
\t}
"""
)

P.write_text(s, encoding="utf-8")
print("patched DemoShowcase.cs", len(s))

import pathlib

P = pathlib.Path(__import__("os").environ.get("TAM08_DEMO_FILE", r"C:\taming\combined\DemoShowcase.cs"))
src = P.read_text(encoding="utf-8")
marker = "\tprivate static RectTransform NewRow("
i = src.index(marker)
head = src[:i]

tail = '''\tprivate static RectTransform NewRow(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, float spacing)
\t{
\t\tGameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(HorizontalLayoutGroup));
\t\tRectTransform rectTransform = (RectTransform)gameObject.transform;
\t\trectTransform.SetParent(parent, false);
\t\tStretch(rectTransform, anchorMin, anchorMax);
\t\tHorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
\t\tcomponent.spacing = spacing;
\t\tcomponent.childAlignment = TextAnchor.MiddleCenter;
\t\tcomponent.childControlHeight = true;
\t\tcomponent.childControlWidth = true;
\t\tcomponent.childForceExpandHeight = false;
\t\tcomponent.childForceExpandWidth = false;
\t\treturn rectTransform;
\t}

\tprivate Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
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
\t\tbuttonFx.hoverScale = 1.05f;
\t\tbuttonFx.fill = null;
\t\tbuttonFx.label = text;
\t\tbuttonFx.fillNormal = default(Color);
\t\tbuttonFx.fillHover = default(Color);
\t\tbuttonFx.textNormal = normal;
\t\tbuttonFx.textHover = hover;
\t\treturn text;
\t}

\tprivate Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)
\t{
\t\tGameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Text));
\t\tRectTransform rectTransform = (RectTransform)gameObject.transform;
\t\trectTransform.SetParent(parent, false);
\t\tStretch(rectTransform, anchorMin, anchorMax);
\t\tText component = gameObject.GetComponent<Text>();
\t\tcomponent.fontSize = size;
\t\tcomponent.color = color;
\t\tcomponent.alignment = alignment;
\t\tcomponent.supportRichText = true;
\t\tcomponent.horizontalOverflow = HorizontalWrapMode.Wrap;
\t\tcomponent.verticalOverflow = VerticalWrapMode.Overflow;
\t\tcomponent.raycastTarget = false;
\t\tSetFont(component);
\t\treturn component;
\t}

\tprivate static Image NewImage(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Color color)
\t{
\t\tGameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Image));
\t\tRectTransform rectTransform = (RectTransform)gameObject.transform;
\t\trectTransform.SetParent(parent, false);
\t\tStretch(rectTransform, anchorMin, anchorMax);
\t\tImage component = gameObject.GetComponent<Image>();
\t\tcomponent.color = color;
\t\tcomponent.raycastTarget = false;
\t\treturn component;
\t}

\tprivate void SetFont(Text text)
\t{
\t\tif (font == null)
\t\t{
\t\t\tFont builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
\t\t\tfont = builtinResource;
\t\t}
\t\ttext.font = font;
\t}

\tprivate static void Stretch(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax)
\t{
\t\trect.anchorMin = anchorMin;
\t\trect.anchorMax = anchorMax;
\t\trect.offsetMin = Vector2.zero;
\t\trect.offsetMax = Vector2.zero;
\t}

\tprivate static Color WithAlpha(Color color, float alpha)
\t{
\t\tcolor.a = alpha;
\t\treturn color;
\t}

\tpublic DemoShowcase()
\t{
\t\tsSlides = new List<Slide>
\t\t{
\t\t\tnew Slide
\t\t\t{
\t\t\t\ttitleKey = "ui.demo.s_normal.title",
\t\t\t\tcaptionKey = "ui.demo.s_normal.caption"
\t\t\t},
\t\t\tnew Slide
\t\t\t{
\t\t\t\ttitleKey = "ui.demo.s1.title",
\t\t\t\tcaptionKey = "ui.demo.s1.caption",
\t\t\t\tmorePoses = new List<Shot>
\t\t\t\t{
\t\t\t\t\tnew Shot
\t\t\t\t\t{
\t\t\t\t\t\timages = new Sprite[5]
\t\t\t\t\t},
\t\t\t\t\tnew Shot
\t\t\t\t\t{
\t\t\t\t\t\timages = new Sprite[5]
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t};
\t\tmSlides = new List<Slide>
\t\t{
\t\t\tnew Slide
\t\t\t{
\t\t\t\ttitleKey = "ui.demo.m_normal.title",
\t\t\t\tcaptionKey = "ui.demo.m_normal.caption"
\t\t\t},
\t\t\tnew Slide
\t\t\t{
\t\t\t\ttitleKey = "ui.demo.m1.title",
\t\t\t\tcaptionKey = "ui.demo.m1.caption",
\t\t\t\tmorePoses = new List<Shot>
\t\t\t\t{
\t\t\t\t\tnew Shot
\t\t\t\t\t{
\t\t\t\t\t\timages = new Sprite[5]
\t\t\t\t\t},
\t\t\t\t\tnew Shot
\t\t\t\t\t{
\t\t\t\t\t\timages = new Sprite[5]
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t};
\t\tlinks = new List<Link>
\t\t{
\t\t\tnew Link
\t\t\t{
\t\t\t\tlabel = "Patreon",
\t\t\t\turl = "https://www.patreon.com/c/WMGames/home"
\t\t\t},
\t\t\tnew Link
\t\t\t{
\t\t\t\tlabel = "Ci-en",
\t\t\t\turl = "https://ci-en.dlsite.com/creator/16763"
\t\t\t},
\t\t\tnew Link
\t\t\t{
\t\t\t\tlabel = "X",
\t\t\t\turl = "https://x.com/wrmy_"
\t\t\t}
\t\t};
\t\ttitleSceneName = "Scenes/StartMenu";
\t\tshowOnLoadAfterChoice = true;
\t\tfadeSeconds = 0.5f;
\t\tposeSeconds = 3.5f;
\t\tposeFadeSeconds = 0.8f;
\t\tbackgroundColor = new Color32(14, 11, 10, 255);
\t\tframeColor = new Color32(232, 210, 174, 255);
\t\ttextColor = new Color32(243, 232, 216, 255);
\t\tsubTextColor = new Color32(185, 169, 150, 255);
\t\tsColor = new Color32(241, 82, 98, 255);
\t\tmColor = new Color32(55, 112, 208, 255);
\t\tchapterHoldSeconds = 2.5f;
\t\tchapterFadeSeconds = 0.8f;
\t\trequestedShot = -1;
\t\tchapterColor = new Color32(230, 194, 110, 255);
\t}
}
'''
P.write_text(head + tail, encoding="utf-8", newline="\n")
print("written", len(head) + len(tail))
